"""Manual Blender 5.3 Eevee per-face Shader AOV isolation probe.

Run this script from Blender's Scripting workspace. It creates its own
temporary scene and one combined mesh containing a receiver polygon plus
blocker polygons. It does not modify the user's current scene.

The probe renders three comparisons:
  1. Baseline Combined pass with the combined receiver/blocker mesh.
  2. Combined + QSS_TargetFace Value AOV, after AOV nodes are installed.
  3. Receiver-only reference pass, with the combined mesh hidden.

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
COMBINED_PATH = os.path.join(OUTPUT_DIR, "qss_eevee_face_aov_combined.png")
MASK_PATH = os.path.join(OUTPUT_DIR, "qss_eevee_face_aov_mask.png")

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
    scene.render.use_compositing = False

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
    value_input = node.inputs.get("Value")
    if value_input is None:
        raise RuntimeError("Shader AOV Output node has no Value input.")
    value_input.default_value = float(value)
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


def build_probe_scene(resolution, combined_path):
    scene = bpy.data.scenes.new("QSS Eevee Face AOV Probe [Temporary]")
    meshes = []
    materials = []
    lights = []
    cameras = []
    worlds = []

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
        aov.type = "VALUE"
        return (
            scene,
            view_layer,
            combined_obj,
            meshes,
            materials,
            lights,
            cameras,
            worlds,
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

    bpy.data.scenes.remove(scene)


def render_scene(scene, write_still=False):
    """Render the probe scene in its own context and snapshot pass buffers.

    Blender's Render Result is context-sensitive. Rendering a non-active scene
    by name can produce a valid render file while leaving the UI's global
    Render Result without that scene's layers. Temporarily activate/override
    the probe scene, copy the pass data while it is active, then restore the
    user's original scene before returning.
    """
    window = bpy.context.window
    previous_scene = window.scene if window is not None else None
    view_layer = scene.view_layers[0]

    try:
        if window is not None:
            window.scene = scene
            with bpy.context.temp_override(
                window=window,
                scene=scene,
                view_layer=view_layer,
            ):
                bpy.ops.render.render(write_still=write_still)
                return snapshot_render_passes(scene)
        else:
            with bpy.context.temp_override(
                scene=scene,
                view_layer=view_layer,
            ):
                bpy.ops.render.render(write_still=write_still)
                return snapshot_render_passes(scene)
    finally:
        if window is not None and previous_scene is not None:
            window.scene = previous_scene


def snapshot_render_passes(scene):
    """Copy render dimensions and pass buffers before leaving scene context."""
    result_image = bpy.data.images.get("Render Result")
    if result_image is None:
        raise RuntimeError(
            f"Blender did not provide a Render Result image for {scene.name!r}."
        )

    render_layers = getattr(result_image, "layers", None)
    if render_layers is None or len(render_layers) == 0:
        context_scene = bpy.context.scene
        context_name = context_scene.name if context_scene is not None else "<none>"
        raise RuntimeError(
            "Render Result has no layers for probe scene "
            f"{scene.name!r} (current context scene: {context_name!r})."
        )

    render_layer = render_layers[0]
    pass_buffers = {}
    for render_pass in render_layer.passes:
        pass_buffers[render_pass.name] = (
            tuple(render_pass.rect),
            int(render_pass.channels),
        )

    return {
        "size": (int(result_image.size[0]), int(result_image.size[1])),
        "passes": pass_buffers,
    }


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


def render_receiver_only_reference(scene, combined_obj, receiver_material):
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
        render_capture = render_scene(scene, write_still=False)
        values, channels = read_pass(render_capture, "Combined")
        return tuple(values), channels
    finally:
        combined_obj.hide_render = previous_hide_render
        bpy.data.objects.remove(obj, do_unlink=True)
        if mesh.users == 0:
            bpy.data.meshes.remove(mesh)


def run_probe(resolution, output_dir):
    combined_path = os.path.join(
        output_dir, os.path.basename(COMBINED_PATH)
    )
    mask_path = os.path.join(output_dir, os.path.basename(MASK_PATH))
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
        ) = build_probe_scene(resolution, combined_path)

        # Baseline Combined pass: same mesh, materials, lights and camera,
        # before adding the AOV writer nodes.
        started = time.perf_counter()
        baseline_capture = render_scene(scene, write_still=False)
        baseline_combined, baseline_channels = read_pass(
            baseline_capture, "Combined"
        )
        baseline_combined = tuple(baseline_combined)
        baseline_seconds = time.perf_counter() - started

        receiver_material, blocker_material = materials
        add_aov_output(receiver_material, 1.0)
        add_aov_output(blocker_material, 0.0)
        view_layer.update()

        # AOV render: write the Combined pass to disk as well as the AOV pass.
        started = time.perf_counter()
        aov_capture = render_scene(scene, write_still=True)
        aov_render_seconds = time.perf_counter() - started

        width, height = aov_capture["size"]
        pixel_count = width * height

        combined_values, combined_channels = read_pass(
            aov_capture, "Combined"
        )
        aov_values, aov_channels = read_pass(
            aov_capture, AOV_NAME, expected_channels=1
        )

        expected_combined_size = pixel_count * combined_channels
        expected_aov_size = pixel_count * aov_channels
        if len(combined_values) != expected_combined_size:
            raise RuntimeError(
                "Combined pass buffer size does not match the render resolution."
            )
        if len(aov_values) != expected_aov_size:
            raise RuntimeError(
                "AOV pass buffer size does not match the render resolution."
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
                scene, combined_obj, receiver_material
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
        mask_image = make_mask_image(
            width, height, aov_values, mask_path
        )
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
            f"AOV render: {aov_render_seconds:.4f} seconds",
            f"AOV: {AOV_NAME} (Value)",
            f"Receiver-tagged pixels: {len(target_pixels)}",
            f"Non-target visible pixels: {non_target_visible_pixels}",
            f"AOV min / mean / max: {aov_min:.4f} / {aov_mean:.4f} / {aov_max:.4f}",
            f"Antialiased AOV edge pixels: {mask_edge_pixels}",
            f"Combined max abs delta: {max_delta:.8f}",
            f"Combined mean abs delta: {mean_delta:.8f}",
            f"Shadowed receiver samples vs receiver-only: {shadowed_target_pixels} ({shadow_fraction:.1%})",
            f"Median receiver shadow attenuation: {median_shadow_attenuation:.1%}",
            f"Combined PNG: {combined_path}",
            f"AOV mask PNG: {mask_path}",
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
