"""Manual Blender 5.3 Eevee per-face Shader AOV isolation probe.

Run this script from Blender's Scripting workspace. It creates its own
temporary scene and one combined mesh containing a receiver polygon plus
blocker polygons. It does not modify the user's current scene.

The probe renders four comparisons:
  1. Baseline Combined image before AOV writer nodes are installed.
  2. Combined image after AOV writer nodes are installed.
  3. QSS_TargetFace Color AOV as a standalone compositor output image.
  4. Receiver-only Combined reference image, with the combined mesh hidden.

The third render quantifies actual shadow attenuation on AOV-tagged receiver
pixels, rather than merely counting dark pixels.

It then verifies that:
  - The receiver material writes 1.0 to the target-face AOV.
  - Blocker material writes 0.0 but remains visible and casts shadows.
  - The AOV instrumentation does not materially change the Combined pass.

IMPORTANT: This is a visibility/mask feasibility probe, not a production
lightmap baker. A camera-facing AOV cannot reveal receiver texels hidden
behind a blocker; that limitation is deliberately measured and reported.
"""

import argparse
import math
import os
import sys
import tempfile
import time
import traceback

import bpy
from mathutils import Vector


MIN_BLENDER_VERSION = (5, 3, 0)
DEFAULT_RESOLUTION = 256
AOV_NAME = "QSS_TargetFace"

OUTPUT_DIR = bpy.app.tempdir or tempfile.gettempdir()
BASELINE_PATH = os.path.join(OUTPUT_DIR, "qss_eevee_face_aov_baseline.png")
COMBINED_PATH = os.path.join(OUTPUT_DIR, "qss_eevee_face_aov_combined.png")
MASK_PATH = os.path.join(OUTPUT_DIR, "qss_eevee_face_aov_mask.png")
RECEIVER_ONLY_PATH = os.path.join(
    OUTPUT_DIR, "qss_eevee_face_aov_receiver_only.png"
)

REPORT_NAME = "QSS Eevee Face AOV Report"
COMBINED_IMAGE_NAME = "QSS Eevee Face AOV Combined"
MASK_IMAGE_NAME = "QSS Eevee Face AOV Mask"


def arguments():
    """Read optional command-line overrides; Text Editor runs use defaults."""
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--resolution", type=int, default=DEFAULT_RESOLUTION)
    parser.add_argument("--output-dir", default=OUTPUT_DIR)
    return parser.parse_args(argv)


def choose_eevee_engine(scene):
    """Use the Eevee engine identifier actually exposed by this Blender build."""
    engine_items = scene.render.bl_rna.properties["engine"].enum_items
    engine_ids = {item.identifier for item in engine_items}
    if "BLENDER_EEVEE" in engine_ids:
        return "BLENDER_EEVEE"
    if "BLENDER_EEVEE_NEXT" in engine_ids:
        return "BLENDER_EEVEE_NEXT"
    raise RuntimeError(
        "No supported Eevee engine was found. Available engines: "
        + ", ".join(sorted(engine_ids))
    )


def configure_scene(scene, resolution, combined_path):
    scene.render.engine = choose_eevee_engine(scene)
    scene.render.resolution_x = resolution
    scene.render.resolution_y = resolution
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = False
    scene.render.filepath = combined_path
    scene.render.use_file_extension = False
    scene.render.image_settings.color_depth = "16"
    scene.render.use_compositing = True

    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0


def make_material(name, color):
    material = bpy.data.materials.new(name)
    material.diffuse_color = (*color, 1.0)
    material.use_nodes = True

    nodes = material.node_tree.nodes
    principled = nodes.get("Principled BSDF")
    if principled is None:
        raise RuntimeError("Could not find Principled BSDF in " + name)

    principled.inputs["Base Color"].default_value = (*color, 1.0)
    principled.inputs["Roughness"].default_value = 1.0
    return material


def add_aov_output(material, value):
    """Add an auxiliary AOV writer without changing the material surface path."""
    node = material.node_tree.nodes.new("ShaderNodeOutputAOV")
    node.name = "QSS Target Face AOV"
    node.label = "QSS target face tag"
    node.aov_name = AOV_NAME
    color_input = node.inputs.get("Color")
    if color_input is None:
        raise RuntimeError("Shader AOV Output node has no Color input.")
    scalar = float(value)
    color_input.default_value = (scalar, scalar, scalar, 1.0)
    material.node_tree.update_tag()


def create_combined_mesh(scene, receiver_material, blocker_material):
    """Create receiver and blocker polygons inside one mesh datablock."""
    receiver_vertices = [
        (-4.0, -4.0, 0.0),
        (4.0, -4.0, 0.0),
        (4.0, 4.0, 0.0),
        (-4.0, 4.0, 0.0),
    ]

    half = 0.75
    z_bottom = 1.2 - half
    z_top = 1.2 + half
    blocker_vertices = [
        (-half, -half, z_bottom),
        (half, -half, z_bottom),
        (half, half, z_bottom),
        (-half, half, z_bottom),
        (-half, -half, z_top),
        (half, -half, z_top),
        (half, half, z_top),
        (-half, half, z_top),
    ]

    vertices = receiver_vertices + blocker_vertices
    # Plane face first, then the six cube faces. All are polygons in one mesh.
    faces = [
        (0, 1, 2, 3),
        (4, 7, 6, 5),
        (8, 9, 10, 11),
        (4, 5, 9, 8),
        (5, 6, 10, 9),
        (6, 7, 11, 10),
        (7, 4, 8, 11),
    ]

    mesh = bpy.data.meshes.new("QSS Combined Receiver and Blocker Mesh")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    mesh.materials.append(receiver_material)
    mesh.materials.append(blocker_material)

    for polygon_index, polygon in enumerate(mesh.polygons):
        polygon.material_index = 0 if polygon_index == 0 else 1

    obj = bpy.data.objects.new("QSS Combined BSP Test Mesh", mesh)
    scene.collection.objects.link(obj)
    return obj, mesh


def build_compositor(scene, view_layer):
    """Create Blender 5.x compositor nodes for explicit pass output.

    Shader AOV passes are read from the Render Layers compositor node, not
    from bpy.data.images['Render Result']. The compositor Group Output is
    switched between Combined and the custom AOV for separate file renders.
    """
    tree = bpy.data.node_groups.new(
        "QSS Eevee Face AOV Compositor [Temporary]",
        "CompositorNodeTree",
    )
    tree.interface.new_socket(
        name="Image",
        in_out="OUTPUT",
        socket_type="NodeSocketColor",
    )

    render_layers = tree.nodes.new("CompositorNodeRLayers")
    render_layers.scene = scene
    render_layers.layer = view_layer.name
    render_layers.location = (-300.0, 0.0)

    group_output = tree.nodes.new("NodeGroupOutput")
    group_output.location = (100.0, 0.0)

    scene.compositing_node_group = tree
    scene.render.use_compositing = True
    tree.links.new(
        render_layers.outputs["Image"],
        group_output.inputs["Image"],
    )
    return tree, render_layers, group_output


def set_compositor_output(tree, group_output, source_socket):
    """Route one Render Layers pass to the compositor's final Image output."""
    output_socket = group_output.inputs.get("Image")
    if output_socket is None:
        raise RuntimeError("Compositor Group Output has no Image input.")

    for link in list(tree.links):
        if link.to_node == group_output and link.to_socket == output_socket:
            tree.links.remove(link)

    tree.links.new(source_socket, output_socket)
    tree.update_tag()


def build_probe_scene(resolution, combined_path):
    scene = bpy.data.scenes.new("QSS Eevee Face AOV Probe [Temporary]")
    meshes = []
    materials = []
    lights = []
    cameras = []
    worlds = []
    compositor_tree = None

    try:
        configure_scene(scene, resolution, combined_path)

        world = bpy.data.worlds.new("QSS Face AOV Probe World")
        worlds.append(world)
        world.use_nodes = True
        background = world.node_tree.nodes.get("Background")
        if background is None:
            raise RuntimeError("Could not find World Background node.")
        background.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
        background.inputs["Strength"].default_value = 0.0
        scene.world = world

        receiver_material = make_material(
            "QSS Face AOV Receiver Material", (0.8, 0.8, 0.8)
        )
        blocker_material = make_material(
            "QSS Face AOV Blocker Material", (0.5, 0.5, 0.5)
        )
        materials.extend((receiver_material, blocker_material))

        combined_obj, combined_mesh = create_combined_mesh(
            scene, receiver_material, blocker_material
        )
        meshes.append(combined_mesh)

        light_data = bpy.data.lights.new("QSS Face AOV Area Light", type="AREA")
        lights.append(light_data)
        light_data.energy = 1800.0
        light_data.shape = "DISK"
        light_data.size = 1.0
        light_obj = bpy.data.objects.new("QSS Face AOV Area Light", light_data)
        scene.collection.objects.link(light_obj)
        light_obj.location = (-2.5, -2.0, 4.0)
        direction = Vector((0.0, 0.0, 0.0)) - light_obj.location
        light_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

        camera_data = bpy.data.cameras.new("QSS Face AOV Chart Camera")
        cameras.append(camera_data)
        camera_data.type = "ORTHO"
        camera_data.ortho_scale = 8.0
        camera_obj = bpy.data.objects.new(
            "QSS Face AOV Chart Camera", camera_data
        )
        scene.collection.objects.link(camera_obj)
        camera_obj.location = (0.0, 0.0, 10.0)
        camera_obj.rotation_euler = (0.0, 0.0, 0.0)
        scene.camera = camera_obj

        view_layer = scene.view_layers[0]
        aov = view_layer.aovs.add()
        aov.name = AOV_NAME
        aov.type = "COLOR"

        compositor_tree, render_layers, group_output = build_compositor(
            scene, view_layer
        )
        return (
            scene,
            view_layer,
            combined_obj,
            meshes,
            materials,
            lights,
            cameras,
            worlds,
            compositor_tree,
            render_layers,
            group_output,
        )

    except Exception:
        cleanup_scene(scene, meshes, materials, lights, cameras, worlds)
        raise


def cleanup_scene(scene, meshes, materials, lights, cameras, worlds):
    """Remove only probe-owned datablocks."""
    if scene is None or scene.name not in bpy.data.scenes:
        return

    for obj in list(scene.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

    for collection, datablocks in (
        (bpy.data.meshes, meshes),
        (bpy.data.materials, materials),
        (bpy.data.lights, lights),
        (bpy.data.cameras, cameras),
        (bpy.data.worlds, worlds),
    ):
        for datablock in datablocks:
            if datablock is not None and datablock.users == 0:
                collection.remove(datablock)

    compositor_tree = getattr(scene, "compositing_node_group", None)
    scene.compositing_node_group = None
    if compositor_tree is not None and compositor_tree.users == 0:
        bpy.data.node_groups.remove(compositor_tree)

    bpy.data.scenes.remove(scene)


def capture_image_file(path, pass_name):
    """Load a rendered image from disk and snapshot its ordinary pixel buffer."""
    if not os.path.isfile(path):
        raise RuntimeError(
            "Expected compositor render output was not written: " + path
        )

    image = bpy.data.images.load(path, check_existing=False)
    try:
        width = int(image.size[0])
        height = int(image.size[1])
        channels = int(image.channels)
        if width <= 0 or height <= 0:
            raise RuntimeError(
                f"Rendered image has invalid dimensions: {width} x {height}."
            )
        values = tuple(image.pixels[:])
        expected = width * height * channels
        if len(values) != expected:
            raise RuntimeError(
                f"Image pixel count mismatch for {path!r}: "
                f"got {len(values)}, expected {expected}."
            )
        return {
            "size": (width, height),
            "passes": {pass_name: (values, channels)},
        }
    finally:
        bpy.data.images.remove(image)


def render_scene(scene, output_path):
    """Render the active probe scene through its compositor to an image file."""
    window = bpy.context.window
    previous_scene = window.scene if window is not None else None
    previous_path = scene.render.filepath
    previous_extension = scene.render.use_file_extension
    view_layer = scene.view_layers[0]

    try:
        scene.render.filepath = output_path
        scene.render.use_file_extension = False
        if window is not None:
            window.scene = scene
            with bpy.context.temp_override(
                window=window,
                scene=scene,
                view_layer=view_layer,
            ):
                bpy.ops.render.render(write_still=True)
        else:
            with bpy.context.temp_override(
                scene=scene,
                view_layer=view_layer,
            ):
                bpy.ops.render.render(write_still=True)

        return capture_image_file(output_path, "Image")
    finally:
        scene.render.filepath = previous_path
        scene.render.use_file_extension = previous_extension
        if window is not None and previous_scene is not None:
            window.scene = previous_scene


def read_pass(render_capture, pass_name, expected_channels=None):
    pass_data = render_capture["passes"].get(pass_name)
    if pass_data is None:
        available = sorted(render_capture["passes"])
        raise RuntimeError(
            f"Render pass '{pass_name}' was not produced. "
            f"Available passes: {', '.join(available)}"
        )

    values, channels = pass_data
    values = list(values)
    if expected_channels is not None and channels != expected_channels:
        raise RuntimeError(
            f"Pass '{pass_name}' has {channels} channels; "
            f"expected {expected_channels}."
        )
    return values, channels


def extract_luminances(combined_values, channels, pixel_count):
    luminances = []
    for pixel_index in range(pixel_count):
        offset = pixel_index * channels
        red = combined_values[offset]
        green = combined_values[offset + 1] if channels > 1 else red
        blue = combined_values[offset + 2] if channels > 2 else red
        luminances.append(
            0.2126 * red + 0.7152 * green + 0.0722 * blue
        )
    return luminances


def extract_aov_values(pixel_values, channels, pixel_count):
    """Read the red component of the Color AOV image as a scalar mask."""
    if channels < 3:
        raise RuntimeError(
            f"Color AOV output image has {channels} channels; expected RGB or RGBA."
        )
    expected_size = pixel_count * channels
    if len(pixel_values) != expected_size:
        raise RuntimeError(
            "AOV image buffer size does not match its resolution."
        )
    return [
        float(pixel_values[index * channels])
        for index in range(pixel_count)
    ]


def percentile(sorted_values, fraction):
    if not sorted_values:
        return 0.0
    index = min(
        len(sorted_values) - 1,
        max(0, int(round((len(sorted_values) - 1) * fraction))),
    )
    return sorted_values[index]


def make_mask_image(width, height, mask_values, output_path):
    rgba = []
    for value in mask_values:
        value = max(0.0, min(1.0, float(value)))
        rgba.extend((value, value, value, 1.0))

    image = bpy.data.images.new(
        MASK_IMAGE_NAME,
        width=width,
        height=height,
        alpha=True,
        float_buffer=True,
    )
    image.pixels.foreach_set(rgba)
    image.update()
    image.filepath_raw = output_path
    image.file_format = "PNG"
    image.save()
    return image


def load_result_image(path, name):
    image = bpy.data.images.load(path, check_existing=False)
    image.name = name
    return image


def compare_buffers(before, after):
    if len(before) != len(after):
        raise RuntimeError(
            "Combined pass size changed when AOV outputs were added."
        )

    if not before:
        return 0.0, 0.0

    total_delta = 0.0
    max_delta = 0.0
    for first, second in zip(before, after):
        delta = abs(first - second)
        total_delta += delta
        if delta > max_delta:
            max_delta = delta

    return max_delta, total_delta / len(before)


def render_receiver_only_reference(
    scene, combined_obj, receiver_material, compositor_tree,
    render_layers, group_output, output_path
):
    """Render a receiver-only comparison while the combined mesh is hidden."""
    mesh = bpy.data.meshes.new("QSS Receiver-Only Reference Mesh")
    mesh.from_pydata(
        [
            (-4.0, -4.0, 0.0),
            (4.0, -4.0, 0.0),
            (4.0, 4.0, 0.0),
            (-4.0, 4.0, 0.0),
        ],
        [],
        [(0, 1, 2, 3)],
    )
    mesh.materials.append(receiver_material)
    mesh.update()

    obj = bpy.data.objects.new("QSS Receiver-Only Reference", mesh)
    scene.collection.objects.link(obj)
    previous_hide_render = combined_obj.hide_render

    try:
        combined_obj.hide_render = True
        set_compositor_output(
            compositor_tree,
            group_output,
            render_layers.outputs["Image"],
        )
        render_capture = render_scene(scene, output_path)
        values, channels = read_pass(render_capture, "Image")
        return tuple(values), channels
    finally:
        combined_obj.hide_render = previous_hide_render
        bpy.data.objects.remove(obj, do_unlink=True)
        if mesh.users == 0:
            bpy.data.meshes.remove(mesh)


def run_probe(resolution, output_dir):
    baseline_path = os.path.join(
        output_dir, os.path.basename(BASELINE_PATH)
    )
    combined_path = os.path.join(
        output_dir, os.path.basename(COMBINED_PATH)
    )
    mask_path = os.path.join(output_dir, os.path.basename(MASK_PATH))
    receiver_only_path = os.path.join(
        output_dir, os.path.basename(RECEIVER_ONLY_PATH)
    )
    for stale_path in (
        baseline_path, combined_path, mask_path, receiver_only_path
    ):
        if os.path.exists(stale_path):
            os.remove(stale_path)
    os.makedirs(output_dir, exist_ok=True)

    scene = None
    meshes = []
    materials = []
    lights = []
    cameras = []
    worlds = []
    report_lines = []
    loaded_images = []

    try:
        (
            scene,
            view_layer,
            combined_obj,
            meshes,
            materials,
            lights,
            cameras,
            worlds,
            compositor_tree,
            render_layers_node,
            group_output,
        ) = build_probe_scene(resolution, baseline_path)

        # Baseline Combined output before AOV writer nodes are installed.
        set_compositor_output(
            compositor_tree,
            group_output,
            render_layers_node.outputs["Image"],
        )
        started = time.perf_counter()
        baseline_capture = render_scene(scene, baseline_path)
        baseline_combined, baseline_channels = read_pass(
            baseline_capture, "Image"
        )
        baseline_combined = tuple(baseline_combined)
        baseline_seconds = time.perf_counter() - started

        receiver_material, blocker_material = materials
        add_aov_output(receiver_material, 1.0)
        add_aov_output(blocker_material, 0.0)
        view_layer.update()

        # First render the beauty/Combined output again with AOV writers enabled.
        set_compositor_output(
            compositor_tree,
            group_output,
            render_layers_node.outputs["Image"],
        )
        started = time.perf_counter()
        combined_capture = render_scene(scene, combined_path)
        aov_render_seconds = time.perf_counter() - started
        combined_values, combined_channels = read_pass(
            combined_capture, "Image"
        )

        # Then route the custom Color AOV through the Render Layers node and
        # compositor Group Output into a separate image file.
        aov_socket = render_layers_node.outputs.get(AOV_NAME)
        if aov_socket is None:
            available = [socket.name for socket in render_layers_node.outputs]
            raise RuntimeError(
                f"Render Layers node has no {AOV_NAME!r} output. "
                f"Available outputs: {', '.join(available)}"
            )
        set_compositor_output(
            compositor_tree, group_output, aov_socket
        )
        started = time.perf_counter()
        mask_capture = render_scene(scene, mask_path)
        aov_pass_seconds = time.perf_counter() - started

        width, height = mask_capture["size"]
        pixel_count = width * height
        aov_pixels, aov_channels = read_pass(mask_capture, "Image")
        aov_values = extract_aov_values(
            aov_pixels, aov_channels, pixel_count
        )

        expected_combined_size = pixel_count * combined_channels
        expected_aov_size = pixel_count
        if len(combined_values) != expected_combined_size:
            raise RuntimeError(
                "Combined image pixel buffer size does not match the render resolution."
            )
        if len(aov_values) != expected_aov_size:
            raise RuntimeError(
                "AOV image pixel buffer size does not match the render resolution."
            )

        max_delta, mean_delta = compare_buffers(
            baseline_combined, combined_values
        )

        luminances = extract_luminances(
            combined_values, combined_channels, pixel_count
        )

        target_pixels = []
        non_target_visible_pixels = 0
        for index, value in enumerate(aov_values):
            if value >= 0.5:
                target_pixels.append(index)
            elif luminances[index] > 0.05:
                non_target_visible_pixels += 1

        # A true shadow-retention check: render the same receiver plane with
        # the combined mesh hidden, then compare the AOV-tagged receiver pixels.
        receiver_only_values, receiver_only_channels = (
            render_receiver_only_reference(
                scene,
                combined_obj,
                receiver_material,
                compositor_tree,
                render_layers_node,
                group_output,
                receiver_only_path,
            )
        )
        if receiver_only_channels != combined_channels:
            raise RuntimeError(
                "Receiver-only Combined pass channel count changed."
            )
        if len(receiver_only_values) != len(combined_values):
            raise RuntimeError(
                "Receiver-only Combined pass size changed."
            )
        receiver_only_luminances = extract_luminances(
            receiver_only_values, receiver_only_channels, pixel_count
        )

        shadowed_target_pixels = 0
        relative_attenuations = []
        for index in target_pixels:
            reference_value = receiver_only_luminances[index]
            combined_value = luminances[index]
            if reference_value > 0.05:
                attenuation = max(
                    0.0,
                    (reference_value - combined_value) / reference_value,
                )
                relative_attenuations.append(attenuation)
                if attenuation >= 0.20:
                    shadowed_target_pixels += 1

        shadow_fraction = (
            shadowed_target_pixels / len(target_pixels)
            if target_pixels else 0.0
        )
        sorted_attenuations = sorted(relative_attenuations)
        median_shadow_attenuation = percentile(sorted_attenuations, 0.50)

        aov_min = min(aov_values) if aov_values else 0.0
        aov_max = max(aov_values) if aov_values else 0.0
        aov_mean = sum(aov_values) / len(aov_values) if aov_values else 0.0

        mask_edge_pixels = sum(
            0.01 < value < 0.99 for value in aov_values
        )
        combined_delta_pass = max_delta <= 1.0e-4
        receiver_tag_pass = len(target_pixels) > 100
        blocker_visible_pass = non_target_visible_pixels > 20
        shadow_sample_pass = shadowed_target_pixels > 5

        image = load_result_image(combined_path, COMBINED_IMAGE_NAME)
        loaded_images.append(image)
        mask_image = load_result_image(mask_path, MASK_IMAGE_NAME)
        loaded_images.append(mask_image)

        checks = [
            ("AOV pass exists and contains receiver pixels",
             receiver_tag_pass),
            ("Non-target geometry remains visible in Combined",
             blocker_visible_pass),
            ("Combined lighting unchanged by AOV nodes",
             combined_delta_pass),
            ("Blocker shadows remain on AOV-tagged receiver pixels",
             shadow_sample_pass),
        ]
        all_core_checks = all(
            passed for label, passed in checks
            if label != "Blocker shadows remain on AOV-tagged receiver pixels"
        )

        report_lines = [
            "SLOPGATE Eevee Face AOV Probe",
            f"Blender: {bpy.app.version_string}",
            f"Engine: {scene.render.engine}",
            f"Resolution: {width} x {height}",
            "Geometry: one mesh; 1 receiver polygon + 6 blocker polygons",
            f"Baseline render: {baseline_seconds:.4f} seconds",
            f"Combined + AOV instrumentation render: {aov_render_seconds:.4f} seconds",
            f"AOV-only compositor render: {aov_pass_seconds:.4f} seconds",
            f"AOV: {AOV_NAME} (Color via Render Layers compositor output)",
            f"Receiver-tagged pixels: {len(target_pixels)}",
            f"Non-target visible pixels: {non_target_visible_pixels}",
            f"AOV min / mean / max: {aov_min:.4f} / {aov_mean:.4f} / {aov_max:.4f}",
            f"Antialiased AOV edge pixels: {mask_edge_pixels}",
            f"Combined max abs delta: {max_delta:.8f}",
            f"Combined mean abs delta: {mean_delta:.8f}",
            f"Shadowed receiver samples vs receiver-only: {shadowed_target_pixels} ({shadow_fraction:.1%})",
            f"Median receiver shadow attenuation: {median_shadow_attenuation:.1%}",
            f"Baseline Combined PNG: {baseline_path}",
            f"Instrumented Combined PNG: {combined_path}",
            f"AOV mask PNG: {mask_path}",
            f"Receiver-only PNG: {receiver_only_path}",
            "Note: camera-occluded receiver texels are not reconstructed by this mask.",
        ]

        if all_core_checks and shadow_sample_pass:
            report_lines.insert(1, "RESULT: MASK, BEAUTY, AND SHADOW CHECKS PASSED")
        elif all_core_checks:
            report_lines.insert(1, "RESULT: MASK / BEAUTY PASSED; SHADOW CHECK NEEDS REVIEW")
        else:
            report_lines.insert(1, "RESULT: ONE OR MORE CORE CHECKS FAILED")
        if not shadow_sample_pass:
            report_lines.append(
                "WARNING: fewer than six receiver pixels were at least 20% darker than the receiver-only reference."
            )

        report_lines.extend(
            f"{'PASS' if passed else 'FAIL'}: {label}"
            for label, passed in checks
        )

    except Exception as exc:
        report_lines = [
            "SLOPGATE Eevee Face AOV Probe",
            "RESULT: FAILED",
            f"Blender: {bpy.app.version_string}",
            f"Error: {type(exc).__name__}: {exc}",
            "See Blender system console for the traceback.",
        ]
        traceback.print_exc()

    finally:
        if scene is not None:
            cleanup_scene(scene, meshes, materials, lights, cameras, worlds)

    # Results stay inside Blender; do not change the active editor area.
    if report_lines:
        report_text = bpy.data.texts.get(REPORT_NAME)
        if report_text is None:
            report_text = bpy.data.texts.new(REPORT_NAME)
        else:
            report_text.clear()
        report_text.write("\n".join(report_lines))
        print("\n".join(report_lines))

        window_manager = bpy.context.window_manager
        if window_manager is not None and bpy.context.window is not None:
            popup_lines = report_lines[:9]

            def draw_report(self, context):
                for line in popup_lines:
                    self.layout.label(text=line)
                self.layout.separator()
                self.layout.label(text="Full report: Text datablock")
                self.layout.label(text=REPORT_NAME)

            window_manager.popup_menu(
                draw_report,
                title="SLOPGATE Eevee Face AOV Probe",
                icon="INFO",
            )

    return report_lines


def main():
    if bpy.app.version < MIN_BLENDER_VERSION:
        raise RuntimeError(
            "This probe targets Blender 5.3 or newer; found "
            + bpy.app.version_string
        )

    args = arguments()
    if args.resolution < 32 or args.resolution > 2048:
        raise ValueError("Resolution must be between 32 and 2048.")

    output_dir = os.path.abspath(os.path.expanduser(args.output_dir))
    run_probe(args.resolution, output_dir)


if __name__ == "__main__":
    main()

