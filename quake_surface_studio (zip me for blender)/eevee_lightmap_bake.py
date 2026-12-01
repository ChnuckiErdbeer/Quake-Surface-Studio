"""Experimental Eevee world-chart capture adapter for SLOPGATE.

This module is intentionally not wired into the production bake operator yet.
It duplicates only the active map collection into a disposable render scene,
adds per-face Shader AOV writers to temporary material copies, and captures
one or more world-aligned charts to linear OpenEXR files. The production atlas
is never modified.
"""
from __future__ import annotations

import json
import math
import os
import tempfile
import time

import bpy
from mathutils import Matrix, Vector

from . import bsp, lightmap_export


AOV_NAME = "QSS_ChartTarget"
REPORT_NAME = "QSS Eevee Chart Capture Report"


def _collection_objects(collection):
    result = set()

    def visit(item):
        result.update(item.objects)
        for child in item.children:
            visit(child)

    if collection is not None:
        visit(collection)
    return result


def _active_map_objects(obj):
    collection_name = str(obj.get("qss_map_collection", "") or "")
    collection = bpy.data.collections.get(collection_name) if collection_name else None
    if collection is None:
        raise RuntimeError(
            "The selected BSP object has no valid SLOPGATE map collection. "
            "Re-import or repair the map collection before probing."
        )
    return _collection_objects(collection)


def collect_world_charts(obj):
    """Group receiver polygons by their persisted SLOPGATE world-chart metadata."""
    mesh = obj.data
    source_path = str(obj.get("qss_source_path", "") or "")
    if not source_path or not os.path.isfile(bpy.path.abspath(source_path)):
        raise RuntimeError(
            "The original BSP source path is unavailable. Re-link the source BSP "
            "in SLOPGATE before capturing chart lightmaps."
        )
    parsed = bsp.BSP29.from_file(bpy.path.abspath(source_path))
    source_faces = parsed.faces()
    source_planes = parsed.planes()
    inline_entities = _json_inline_entity_map(obj, parsed)
    names = (
        "qss_bsp_face_id",
        "qss_bsp_model_id",
        "qss_lm_has_data",
        "qss_lm_world_chart",
        "qss_lm_atlas_x",
        "qss_lm_atlas_y",
        "qss_lm_chart_s_min",
        "qss_lm_chart_t_min",
        "qss_lm_chart_axis_s",
        "qss_lm_chart_axis_t",
        "qss_lm_chart_width",
        "qss_lm_chart_height",
    )
    attributes = {name: mesh.attributes.get(name) for name in names}
    missing = [
        name for name, attribute in attributes.items()
        if attribute is None or len(attribute.data) != len(mesh.polygons)
    ]
    if missing:
        raise RuntimeError(
            "The active map is missing current world-chart metadata: "
            + ", ".join(missing)
            + ". Re-import the BSP to rebuild its lightmap charts."
        )

    grouped = {}
    for polygon_index, polygon in enumerate(mesh.polygons):
        if not bool(attributes["qss_lm_has_data"].data[polygon_index].value):
            continue
        if not bool(attributes["qss_lm_world_chart"].data[polygon_index].value):
            continue

        axis_s = tuple(
            float(value)
            for value in attributes["qss_lm_chart_axis_s"].data[polygon_index].vector
        )
        axis_t = tuple(
            float(value)
            for value in attributes["qss_lm_chart_axis_t"].data[polygon_index].vector
        )
        face_id = int(attributes["qss_bsp_face_id"].data[polygon_index].value)
        if face_id < 0 or face_id >= len(source_faces):
            raise RuntimeError(f"Mesh face references invalid BSP face ID {face_id}.")
        source_face = source_faces[face_id]
        plane_id = int(source_face[0])
        if plane_id < 0 or plane_id >= len(source_planes):
            raise RuntimeError(f"BSP face {face_id} references invalid plane {plane_id}.")
        plane = source_planes[plane_id]
        plane_sign = -1.0 if int(source_face[1]) else 1.0
        chart = {
            "axis_s": axis_s,
            "axis_t": axis_t,
            "normal": tuple(float(plane[i]) * plane_sign for i in range(3)),
            "distance": float(plane[3]) * plane_sign,
            "s_min": float(attributes["qss_lm_chart_s_min"].data[polygon_index].value),
            "t_min": float(attributes["qss_lm_chart_t_min"].data[polygon_index].value),
            "width": int(attributes["qss_lm_chart_width"].data[polygon_index].value),
            "height": int(attributes["qss_lm_chart_height"].data[polygon_index].value),
            "atlas_x": int(attributes["qss_lm_atlas_x"].data[polygon_index].value),
            "atlas_y": int(attributes["qss_lm_atlas_y"].data[polygon_index].value),
            "model_id": int(attributes["qss_bsp_model_id"].data[polygon_index].value),
            "face_ids": [],
            "polygon_indices": [],
        }

        chart["model_entity"] = inline_entities.get(str(chart["model_id"]))
        key = (
            chart["model_id"],
            chart["atlas_x"],
            chart["atlas_y"],
            round(chart["s_min"], 5),
            round(chart["t_min"], 5),
            tuple(round(value, 6) for value in axis_s),
            tuple(round(value, 6) for value in axis_t),
            chart["width"],
            chart["height"],
        )
        record = grouped.setdefault(key, chart)
        if (
            sum(
                (record["normal"][i] - chart["normal"][i]) ** 2
                for i in range(3)
            ) > 1e-8
            or abs(record["distance"] - chart["distance"]) > 1e-4
        ):
            raise RuntimeError(
                "A world-aligned chart contains faces with inconsistent BSP plane data."
            )
        record["face_ids"].append(face_id)
        record["polygon_indices"].append(polygon_index)

    charts = list(grouped.values())
    charts.sort(key=lambda item: (
        -(item["width"] * item["height"]),
        item["atlas_y"],
        item["atlas_x"],
        item["model_id"],
    ))
    if not charts:
        raise RuntimeError(
            "No world-aligned lightmap charts were found on the active BSP mesh."
        )
    return charts


def _json_inline_entity_map(obj, parsed):
    """Resolve the persisted model->entity index map against BSP entity records."""
    raw = str(obj.get("qss_inline_model_entity_map", "{}") or "{}")
    try:
        index_map = json.loads(raw)
    except (TypeError, ValueError) as exc:
        raise RuntimeError(f"Inline-model entity index metadata is invalid: {exc}") from exc
    entities = bsp.parse_entities_lump(parsed.lumps[bsp.LUMP_ENTITIES])
    result = {}
    if isinstance(index_map, dict):
        for model_key, entity_index in index_map.items():
            try:
                model_id = int(model_key)
                entity_id = int(entity_index)
            except (TypeError, ValueError):
                continue
            if 0 <= entity_id < len(entities):
                result[str(model_id)] = entities[entity_id]
    return result


def _transform_quake_point(point, model_entity):
    if model_entity:
        return tuple(
            float(value)
            for value in bsp.transform_inline_model_position(point, model_entity)
        )
    return tuple(float(value) for value in point)


def _quake_to_blender_local(point, unit_scale, flip_z):
    x, y, z = (float(value) for value in point)
    if flip_z:
        z = -z
    return Vector((x * unit_scale, y * unit_scale, z * unit_scale))


def _world_point(obj, point, model_entity, unit_scale, flip_z):
    transformed = _transform_quake_point(point, model_entity)
    return obj.matrix_world @ _quake_to_blender_local(
        transformed, unit_scale, flip_z
    )


def _world_direction(obj, direction, model_entity, unit_scale, flip_z):
    # Inline brush transforms include translation. Transform a direction by
    # subtracting the transformed origin, preserving only the entity rotation.
    transformed = _transform_quake_point(direction, model_entity)
    transformed_origin = _transform_quake_point((0.0, 0.0, 0.0), model_entity)
    transformed = tuple(
        transformed[index] - transformed_origin[index] for index in range(3)
    )
    local = _quake_to_blender_local(transformed, unit_scale, flip_z)
    return obj.matrix_world.to_3x3() @ local


def _world_normal(obj, normal, model_entity, flip_z):
    transformed = _transform_quake_point(normal, model_entity)
    transformed_origin = _transform_quake_point((0.0, 0.0, 0.0), model_entity)
    transformed = tuple(
        transformed[index] - transformed_origin[index] for index in range(3)
    )
    local = Vector(transformed)
    if flip_z:
        local.z = -local.z
    normal_matrix = obj.matrix_world.to_3x3().inverted_safe().transposed()
    result = normal_matrix @ local
    if result.length <= 1e-10:
        raise RuntimeError("The transformed chart normal is singular.")
    return result.normalized()


def build_world_capture_frame(obj, chart, *, sample_spacing=16.0, guard_pixels=2):
    """Transform raw BSP chart coordinates into a valid Blender camera frame.

    Quake inline-model origin/angles, unit scaling, optional Z reflection and
    the map object's world matrix are all applied. Nonuniform or sheared chart
    transforms are rejected because a square luxel grid cannot be represented
    exactly by one orthographic raster under those transforms.
    """
    layout = lightmap_export.world_chart_capture_layout(
        chart,
        sample_spacing=sample_spacing,
        guard_pixels=guard_pixels,
    )
    unit_scale = float(obj.get("qss_unit_scale", 0.0254))
    if not math.isfinite(unit_scale) or unit_scale <= 0.0:
        raise RuntimeError("The imported map has an invalid Quake unit scale.")
    flip_z = bool(obj.get("qss_flip_z", False))
    model_entity = chart.get("model_entity")

    center_quake = layout["center"]
    center_world = _world_point(
        obj, center_quake, model_entity, unit_scale, flip_z
    )
    x_raw = _world_direction(
        obj, chart["axis_s"], model_entity, unit_scale, flip_z
    )
    y_raw = _world_direction(
        obj, chart["axis_t"], model_entity, unit_scale, flip_z
    )
    normal_world = _world_normal(
        obj, chart["normal"], model_entity, flip_z
    )

    scale_x = x_raw.length
    scale_y = y_raw.length
    if scale_x <= 1e-10 or scale_y <= 1e-10:
        raise RuntimeError("The transformed chart axes have zero length.")
    if abs(scale_x - scale_y) > max(scale_x, scale_y) * 1e-4:
        raise RuntimeError(
            "The map object transform scales chart axes differently. "
            "Apply a uniform object scale before using Eevee chart capture."
        )
    x_axis = x_raw.normalized()
    y_axis = y_raw.normalized()
    if abs(x_axis.dot(y_axis)) > 1e-4:
        raise RuntimeError(
            "The map object transform shears the chart plane. "
            "Apply object transforms before using Eevee chart capture."
        )

    z_axis = x_axis.cross(y_axis)
    if z_axis.length <= 1e-10:
        raise RuntimeError("The transformed chart camera basis is singular.")
    z_axis.normalize()

    # A Z reflection changes handedness. Flip the camera's local Y axis when
    # needed so its local +Z always points out of the receiving surface.
    y_sign = 1
    if z_axis.dot(normal_world) < 0.0:
        y_axis.negate()
        z_axis = x_axis.cross(y_axis).normalized()
        y_sign = -1

    world_sample_spacing = float(sample_spacing) * scale_x
    offset_world = 1024.0 * unit_scale * scale_x
    camera_position = center_world + z_axis * offset_world

    camera_matrix = Matrix((
        (x_axis.x, y_axis.x, z_axis.x, camera_position.x),
        (x_axis.y, y_axis.y, z_axis.y, camera_position.y),
        (x_axis.z, y_axis.z, z_axis.z, camera_position.z),
        (0.0, 0.0, 0.0, 1.0),
    ))

    return {
        "layout": layout,
        "center_world": center_world,
        "camera_position": camera_position,
        "camera_matrix": camera_matrix,
        "camera_x": x_axis,
        "camera_y": y_axis,
        "camera_z": z_axis,
        "camera_y_sign": y_sign,
        "world_sample_spacing": world_sample_spacing,
        "pixel_size": world_sample_spacing,
        "camera_offset": offset_world,
        "orthographic_width": float(layout["width"]) * world_sample_spacing,
        "orthographic_height": float(layout["height"]) * world_sample_spacing,
        "model_entity": model_entity,
        "unit_scale": unit_scale,
        "flip_z": flip_z,
    }


def _make_aov_material(source_material, value, created_materials):
    if source_material is None:
        material = bpy.data.materials.new("QSS Eevee Capture Null Material")
        material.use_nodes = True
        bsdf = material.node_tree.nodes.get("Principled BSDF")
        if bsdf is not None:
            bsdf.inputs["Base Color"].default_value = (0.8, 0.8, 0.8, 1.0)
            bsdf.inputs["Roughness"].default_value = 1.0
    else:
        material = source_material.copy()
        material.name = f"{source_material.name}_QSS_EEVEE_CAPTURE"
        material.use_nodes = True
    node = material.node_tree.nodes.new("ShaderNodeOutputAOV")
    node.name = "QSS Temporary Chart AOV"
    node.label = "QSS temporary chart target"
    node.aov_name = AOV_NAME
    color_input = node.inputs.get("Color")
    if color_input is None:
        bpy.data.materials.remove(material)
        raise RuntimeError("Blender's Shader AOV Output node has no Color input.")
    scalar = float(value)
    color_input.default_value = (scalar, scalar, scalar, 1.0)
    material.node_tree.update_tag()
    created_materials.append(material)
    return material


def _make_emission_diagnostic_material(created_materials):
    """Build a self-lit target material to separate visibility from lighting."""
    material = bpy.data.materials.new(
        "QSS Eevee Chart Visibility Diagnostic [Temporary]"
    )
    material.use_nodes = True
    nodes = material.node_tree.nodes
    nodes.clear()
    emission = nodes.new("ShaderNodeEmission")
    emission.inputs["Color"].default_value = (0.0, 1.0, 0.1, 1.0)
    emission.inputs["Strength"].default_value = 1.0
    output = nodes.new("ShaderNodeOutputMaterial")
    material.node_tree.links.new(
        emission.outputs["Emission"], output.inputs["Surface"]
    )
    aov = nodes.new("ShaderNodeOutputAOV")
    aov.aov_name = AOV_NAME
    aov.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    material.node_tree.update_tag()
    created_materials.append(material)
    return material


def _render_target_emission_diagnostic(
    scene, capture_obj, chart, frame, compositor, render_layers, output,
    output_dir, chart_index, created_materials
):
    """Render target polygons as emission to test camera/mesh visibility."""
    mesh = capture_obj.data
    original_indices = {
        index: int(mesh.polygons[index].material_index)
        for index in chart["polygon_indices"]
    }
    material = _make_emission_diagnostic_material(created_materials)
    mesh.materials.append(material)
    diagnostic_slot = len(mesh.materials) - 1
    try:
        for index in chart["polygon_indices"]:
            mesh.polygons[index].material_index = diagnostic_slot
        path = os.path.join(
            output_dir, f"chart_{chart_index:03d}_visibility.exr"
        )
        return _render_pass(
            scene, compositor, output, render_layers.outputs["Image"],
            path, f"QSS Eevee Chart {chart_index:03d} Visibility Diagnostic",
        ), path
    finally:
        for index, material_index in original_indices.items():
            mesh.polygons[index].material_index = material_index






def _point_in_polygon_2d(point_x, point_y, polygon, epsilon=1e-5):
    """Boundary-inclusive point-in-polygon test in capture pixel coordinates."""
    inside = False
    count = len(polygon)
    if count < 3:
        return False
    previous_x, previous_y = polygon[-1]
    for current_x, current_y in polygon:
        dx = current_x - previous_x
        dy = current_y - previous_y
        cross = (point_x - previous_x) * dy - (point_y - previous_y) * dx
        dot = (
            (point_x - previous_x) * (point_x - current_x)
            + (point_y - previous_y) * (point_y - current_y)
        )
        if abs(cross) <= epsilon and dot <= epsilon:
            return True
        if (current_y > point_y) != (previous_y > point_y):
            intersection_x = (
                (previous_x - current_x)
                * (point_y - current_y)
                / (previous_y - current_y)
                + current_x
            )
            if point_x < intersection_x:
                inside = not inside
        previous_x, previous_y = current_x, current_y
    return inside


def _chart_geometry_valid_sample_mask(capture_obj, chart, frame):
    """Identify chart-grid centres lying on at least one target receiver polygon."""
    mesh = capture_obj.data
    world_matrix = capture_obj.matrix_world
    camera_inverse = frame["camera_matrix"].inverted_safe()
    raster_width = int(frame["layout"]["width"])
    raster_height = int(frame["layout"]["height"])
    pixel_size = float(frame["pixel_size"])
    projected_polygons = []

    for polygon_index in chart["polygon_indices"]:
        polygon = mesh.polygons[polygon_index]
        projected = []
        for vertex_index in polygon.vertices:
            world_point = world_matrix @ mesh.vertices[vertex_index].co
            camera_point = camera_inverse @ world_point
            projected.append((
                (raster_width - 1) * 0.5 + camera_point.x / pixel_size,
                (raster_height - 1) * 0.5 + camera_point.y / pixel_size,
            ))
        if len(projected) >= 3:
            projected_polygons.append(projected)

    valid = set()
    for sy in range(int(chart["height"])):
        for sx in range(int(chart["width"])):
            pixel_x, pixel_y = _chart_sample_pixel(frame, sx, sy)
            if any(
                _point_in_polygon_2d(pixel_x, pixel_y, polygon)
                for polygon in projected_polygons
            ):
                valid.add((sx, sy))
    return valid


def _map_light_diagnostics(objects):
    """Summarize actual imported light datablocks without assuming energy units."""
    grouped = {}
    for item in objects:
        if item.type != "LIGHT" or item.data is None:
            continue
        entry = grouped.setdefault(item.data.type, {
            "count": 0, "enabled": 0, "energies": [], "zero_energy": 0
        })
        energy = float(getattr(item.data, "energy", 0.0))
        entry["count"] += 1
        entry["enabled"] += int(not bool(item.hide_render))
        entry["energies"].append(energy)
        entry["zero_energy"] += int(abs(energy) <= 1e-12)

    summary = {}
    for light_type, entry in sorted(grouped.items()):
        energies = entry.pop("energies")
        summary[light_type] = {
            **entry,
            "energy_min": min(energies) if energies else 0.0,
            "energy_mean": sum(energies) / len(energies) if energies else 0.0,
            "energy_max": max(energies) if energies else 0.0,
        }
    return summary



def _source_material_diagnostics(obj, chart):
    """Describe source material slots used by the chart before temporary overrides."""
    mesh = obj.data
    slots = sorted({
        int(mesh.polygons[index].material_index)
        for index in chart["polygon_indices"]
    })
    result = []
    for slot in slots:
        material = mesh.materials[slot] if 0 <= slot < len(mesh.materials) else None
        if material is None:
            result.append({
                "slot": slot,
                "name": "<None>",
                "texture": "",
                "policy": "RENDER",
                "surface": "<no material>",
                "render_method": "<default>",
                "node_count": 0,
            })
            continue

        surface = "<no node output>"
        node_count = 0
        if material.use_nodes and material.node_tree is not None:
            nodes = material.node_tree.nodes
            node_count = len(nodes)
            output = next(
                (
                    node for node in nodes
                    if node.type == "OUTPUT_MATERIAL" and node.is_active_output
                ),
                None,
            )
            if output is None:
                output = next(
                    (node for node in nodes if node.type == "OUTPUT_MATERIAL"),
                    None,
                )
            if output is not None:
                links = list(output.inputs["Surface"].links)
                if links:
                    surface = ", ".join(
                        f"{link.from_node.bl_idname}:{link.from_node.name}"
                        for link in links
                    )
                else:
                    surface = "<unlinked>"
            else:
                surface = "<missing Material Output>"
        render_method = getattr(
            material,
            "surface_render_method",
            getattr(material, "blend_method", "<default>"),
        )
        result.append({
            "slot": slot,
            "name": material.name,
            "texture": str(material.get("qss_texture_name", "") or ""),
            "policy": str(material.get("qss_surface_policy", "RENDER") or "RENDER"),
            "surface": surface,
            "render_method": str(render_method),
            "node_count": node_count,
        })
    return result


def _make_known_diffuse_aov_material(created_materials):
    """Known opaque Principled shader with a white target-face Color AOV."""
    material = bpy.data.materials.new(
        "QSS Eevee Known Diffuse AOV Control [Temporary]"
    )
    material.use_nodes = True
    nodes = material.node_tree.nodes
    nodes.clear()

    principled = nodes.new("ShaderNodeBsdfPrincipled")
    principled.name = "QSS Known Diffuse Principled"
    principled.inputs["Base Color"].default_value = (0.65, 0.65, 0.65, 1.0)
    principled.inputs["Roughness"].default_value = 1.0
    principled.inputs["Metallic"].default_value = 0.0

    output = nodes.new("ShaderNodeOutputMaterial")
    material.node_tree.links.new(
        principled.outputs["BSDF"], output.inputs["Surface"]
    )

    aov = nodes.new("ShaderNodeOutputAOV")
    aov.name = "QSS Known Diffuse Target AOV"
    aov.aov_name = AOV_NAME
    aov.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    material.node_tree.update_tag()
    created_materials.append(material)
    return material


def _render_known_diffuse_diagnostic(
    scene, capture_obj, chart, frame, compositor, render_layers, output,
    output_dir, chart_index, state
):
    """Render a known opaque target material under one deterministic test Sun."""
    mesh = capture_obj.data
    original_indices = {
        index: int(mesh.polygons[index].material_index)
        for index in chart["polygon_indices"]
    }
    original_light_visibility = [
        (light_obj, bool(light_obj.hide_render))
        for light_obj in scene.objects
        if light_obj.type == "LIGHT"
    ]
    test_light_data = None
    test_light_obj = None
    images = []
    try:
        # Keep the real map geometry as occluders, but remove imported light
        # energy from this diagnostic so that the test has a known illumination.
        for light_obj, _was_hidden in original_light_visibility:
            light_obj.hide_render = True

        test_material = _make_known_diffuse_aov_material(state["materials"])
        mesh.materials.append(test_material)
        test_slot = len(mesh.materials) - 1
        for index in chart["polygon_indices"]:
            mesh.polygons[index].material_index = test_slot

        test_light_data = bpy.data.lights.new(
            "QSS Eevee Known Test Sun Data [Temporary]", type="SUN"
        )
        test_light_data.energy = 5.0
        if hasattr(test_light_data, "angle"):
            test_light_data.angle = math.radians(0.5)
        state.setdefault("lights", []).append(test_light_data)

        test_light_obj = bpy.data.objects.new(
            "QSS Eevee Known Test Sun [Temporary]", test_light_data
        )
        scene.collection.objects.link(test_light_obj)
        test_light_obj.location = (
            frame["center_world"]
            + frame["camera_z"] * max(
                frame["world_sample_spacing"] * 8.0, 1.0
            )
        )
        # Camera local -Z and Sun local -Z both point toward the chart plane.
        test_light_obj.rotation_euler = frame["camera_matrix"].to_3x3().to_euler()
        test_light_obj.hide_render = False

        combined_path = os.path.join(
            output_dir, f"chart_{chart_index:03d}_control_diffuse_combined.exr"
        )
        aov_path = os.path.join(
            output_dir, f"chart_{chart_index:03d}_control_diffuse_aov.exr"
        )
        combined = _render_pass(
            scene, compositor, output, render_layers.outputs["Image"],
            combined_path,
            f"QSS Eevee Chart {chart_index:03d} Known Diffuse Combined",
        )
        mask_socket = render_layers.outputs.get(AOV_NAME)
        if mask_socket is None:
            available = ", ".join(socket.name for socket in render_layers.outputs)
            raise RuntimeError(
                f"Known diffuse diagnostic has no {AOV_NAME!r} compositor output. "
                f"Available sockets: {available}"
            )
        mask = _render_pass(
            scene, compositor, output, mask_socket, aov_path,
            f"QSS Eevee Chart {chart_index:03d} Known Diffuse AOV",
        )
        images.extend((combined, mask))

        tagged = 0
        for sy in range(int(chart["height"])):
            for sx in range(int(chart["width"])):
                pixel_x, pixel_y = _chart_sample_pixel(frame, sx, sy)
                rgb = _sample_image_rgb(mask, pixel_x, pixel_y)
                if rgb is not None and all(math.isfinite(value) for value in rgb):
                    if rgb[0] >= 0.5:
                        tagged += 1

        return {
            "images": images,
            "combined_path": combined_path,
            "aov_path": aov_path,
            "combined_stats": _image_statistics(combined),
            "aov_stats": _image_statistics(mask),
            "tagged_samples": tagged,
            "test_light_type": test_light_data.type,
            "test_light_energy": float(test_light_data.energy),
            "test_light_angle_degrees": math.degrees(
                float(getattr(test_light_data, "angle", 0.0))
            ),
            "disabled_map_lights": len(original_light_visibility),
        }
    finally:
        for index, material_index in original_indices.items():
            mesh.polygons[index].material_index = material_index
        for light_obj, was_hidden in original_light_visibility:
            if light_obj.name in bpy.data.objects:
                light_obj.hide_render = was_hidden
        if test_light_obj is not None and test_light_obj.name in bpy.data.objects:
            test_light_obj.hide_render = True





def _make_original_material_aov_copy(source_material, created_materials):
    """Copy an imported material surface graph and add a white target AOV."""
    if source_material is None:
        material = bpy.data.materials.new(
            "QSS Eevee Imported Null Material Control [Temporary]"
        )
        material.use_nodes = True
        nodes = material.node_tree.nodes
        nodes.clear()
        principled = nodes.new("ShaderNodeBsdfPrincipled")
        output = nodes.new("ShaderNodeOutputMaterial")
        material.node_tree.links.new(
            principled.outputs["BSDF"], output.inputs["Surface"]
        )
    else:
        material = source_material.copy()
        material.name = f"{source_material.name}_QSS_KNOWN_SUN_TEST"
        material.use_nodes = True
        if material.node_tree is None:
            material.use_nodes = True

    aov = material.node_tree.nodes.new("ShaderNodeOutputAOV")
    aov.name = "QSS Imported Material Target AOV"
    aov.aov_name = AOV_NAME
    aov.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    material.node_tree.update_tag()
    created_materials.append(material)
    return material


def _render_original_material_under_test_sun(
    scene, source_obj, capture_obj, chart, frame, compositor,
    render_layers, output, output_dir, chart_index, state
):
    """Test imported source surfaces under deterministic lighting, independent of map lights."""
    mesh = capture_obj.data
    original_capture_indices = {
        index: int(mesh.polygons[index].material_index)
        for index in chart["polygon_indices"]
    }
    source_slots = sorted({
        int(source_obj.data.polygons[index].material_index)
        for index in chart["polygon_indices"]
    })
    original_light_visibility = [
        (light_obj, bool(light_obj.hide_render))
        for light_obj in scene.objects
        if light_obj.type == "LIGHT"
    ]
    test_light_data = None
    test_light_obj = None
    images = []
    try:
        for light_obj, _was_hidden in original_light_visibility:
            light_obj.hide_render = True

        material_by_slot = {}
        for source_slot in source_slots:
            source_material = (
                source_obj.data.materials[source_slot]
                if 0 <= source_slot < len(source_obj.data.materials)
                else None
            )
            material_by_slot[source_slot] = _make_original_material_aov_copy(
                source_material, state["materials"]
            )
            mesh.materials.append(material_by_slot[source_slot])

        for index in chart["polygon_indices"]:
            source_slot = int(source_obj.data.polygons[index].material_index)
            mesh.polygons[index].material_index = (
                len(mesh.materials) - len(material_by_slot)
                + source_slots.index(source_slot)
            )

        test_light_data = bpy.data.lights.new(
            "QSS Eevee Imported Material Test Sun Data [Temporary]", type="SUN"
        )
        test_light_data.energy = 5.0
        if hasattr(test_light_data, "angle"):
            test_light_data.angle = math.radians(0.5)
        state.setdefault("lights", []).append(test_light_data)
        test_light_obj = bpy.data.objects.new(
            "QSS Eevee Imported Material Test Sun [Temporary]", test_light_data
        )
        scene.collection.objects.link(test_light_obj)
        test_light_obj.location = (
            frame["center_world"]
            + frame["camera_z"] * max(
                frame["world_sample_spacing"] * 8.0, 1.0
            )
        )
        test_light_obj.rotation_euler = frame["camera_matrix"].to_3x3().to_euler()
        test_light_obj.hide_render = False

        combined_path = os.path.join(
            output_dir, f"chart_{chart_index:03d}_imported_material_test_sun_combined.exr"
        )
        aov_path = os.path.join(
            output_dir, f"chart_{chart_index:03d}_imported_material_test_sun_aov.exr"
        )
        combined = _render_pass(
            scene, compositor, output, render_layers.outputs["Image"],
            combined_path,
            f"QSS Eevee Chart {chart_index:03d} Imported Material Test Sun Combined",
        )
        mask_socket = render_layers.outputs.get(AOV_NAME)
        if mask_socket is None:
            available = ", ".join(socket.name for socket in render_layers.outputs)
            raise RuntimeError(
                f"Imported-material Sun diagnostic has no {AOV_NAME!r} output. "
                f"Available sockets: {available}"
            )
        mask = _render_pass(
            scene, compositor, output, mask_socket, aov_path,
            f"QSS Eevee Chart {chart_index:03d} Imported Material Test Sun AOV",
        )
        images.extend((combined, mask))

        tagged = 0
        for sy in range(int(chart["height"])):
            for sx in range(int(chart["width"])):
                pixel_x, pixel_y = _chart_sample_pixel(frame, sx, sy)
                rgb = _sample_image_rgb(mask, pixel_x, pixel_y)
                if rgb is not None and all(math.isfinite(value) for value in rgb):
                    if rgb[0] >= 0.5:
                        tagged += 1
        return {
            "images": images,
            "combined_path": combined_path,
            "aov_path": aov_path,
            "combined_stats": _image_statistics(combined),
            "aov_stats": _image_statistics(mask),
            "tagged_samples": tagged,
            "source_slots": source_slots,
            "test_light_energy": float(test_light_data.energy),
            "disabled_map_lights": len(original_light_visibility),
        }
    finally:
        for index, material_index in original_capture_indices.items():
            mesh.polygons[index].material_index = material_index
        for light_obj, was_hidden in original_light_visibility:
            if light_obj.name in bpy.data.objects:
                light_obj.hide_render = was_hidden
        if test_light_obj is not None and test_light_obj.name in bpy.data.objects:
            test_light_obj.hide_render = True



def _visibility_hidden(obj, view_layer=None):
    try:
        return bool(obj.hide_get(view_layer=view_layer))
    except TypeError:
        try:
            return bool(obj.hide_get())
        except Exception:
            return False
    except Exception:
        return False


def _instrument_mesh_object(source_obj, duplicate_obj, target_polygon_indices, created_materials):
    """Assign temporary 0/1 AOV material variants on a duplicated mesh only."""
    source_mesh = source_obj.data
    mesh = duplicate_obj.data
    source_slots = list(source_mesh.materials)
    if not source_slots:
        source_slots = [None]

    variants = []
    for source_material in source_slots:
        variants.append((
            _make_aov_material(source_material, 0.0, created_materials),
            _make_aov_material(source_material, 1.0, created_materials),
        ))

    mesh.materials.clear()
    for non_target, target in variants:
        mesh.materials.append(non_target)
        mesh.materials.append(target)

    for polygon in mesh.polygons:
        source_slot = int(polygon.material_index)
        if source_slot < 0 or source_slot >= len(variants):
            source_slot = 0
        is_target = polygon.index in target_polygon_indices
        polygon.material_index = source_slot * 2 + (1 if is_target else 0)


def _clone_map_to_capture_scene(source_scene, active_objects, bsp_obj, target_polygon_indices):
    capture_scene = bpy.data.scenes.new("QSS Eevee Chart Capture [Temporary]")
    cloned_objects = {}
    created_meshes = []
    created_materials = []
    created_lights = []
    created_cameras = []
    created_curves = []
    created_worlds = []
    compositor_tree = None

    try:
        for source in active_objects:
            duplicate = source.copy()
            duplicate.name = f"{source.name}_QSS_EEVEE_CAPTURE"
            duplicate.parent = None
            if source.data is not None:
                duplicate.data = source.data.copy()
                if source.type == "MESH":
                    created_meshes.append(duplicate.data)
                    target_indices = (
                        target_polygon_indices if source == bsp_obj else set()
                    )
                    _instrument_mesh_object(
                        source, duplicate, target_indices, created_materials
                    )
                elif source.type == "LIGHT":
                    created_lights.append(duplicate.data)
                elif source.type == "CAMERA":
                    created_cameras.append(duplicate.data)
                elif source.type in {"CURVE", "SURFACE", "FONT", "META"}:
                    created_curves.append(duplicate.data)
            capture_scene.collection.objects.link(duplicate)
            duplicate.matrix_world = source.matrix_world.copy()
            # The selected BSP mesh must always be render-visible in the
            # disposable capture scene, even when a prior preview operation
            # left the original object render-hidden. This only changes the copy.
            duplicate.hide_render = (
                False if source == bsp_obj else bool(source.hide_render)
            )
            if source == bsp_obj:
                duplicate.hide_viewport = False
                try:
                    duplicate.hide_set(
                        False, view_layer=capture_scene.view_layers[0]
                    )
                except TypeError:
                    duplicate.hide_set(False)
            cloned_objects[source] = duplicate

        # Do not let a source parent reintroduce objects from the original scene.
        for source, duplicate in cloned_objects.items():
            if source.parent in cloned_objects:
                duplicate.parent = cloned_objects[source.parent]
                duplicate.matrix_world = source.matrix_world.copy()

        original_world = source_scene.world
        if original_world is not None:
            world = original_world.copy()
            world.name = "QSS Eevee Chart Capture World [Temporary]"
        else:
            world = bpy.data.worlds.new("QSS Eevee Chart Capture World [Temporary]")
        created_worlds.append(world)
        world.use_nodes = True
        background = world.node_tree.nodes.get("Background")
        if background is not None:
            background.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
            background.inputs["Strength"].default_value = 0.0
        capture_scene.world = world

        return {
            "scene": capture_scene,
            "cloned_objects": cloned_objects,
            "meshes": created_meshes,
            "materials": created_materials,
            "lights": created_lights,
            "cameras": created_cameras,
            "curves": created_curves,
            "worlds": created_worlds,
            "compositor": compositor_tree,
        }
    except Exception:
        cleanup_capture_scene({
            "scene": capture_scene,
            "cloned_objects": cloned_objects,
            "meshes": created_meshes,
            "materials": created_materials,
            "lights": created_lights,
            "cameras": created_cameras,
            "curves": created_curves,
            "worlds": created_worlds,
            "compositor": compositor_tree,
        })
        raise


def _configure_capture_scene(scene, frame, output_dir, chart_index):
    engine_items = scene.render.bl_rna.properties["engine"].enum_items
    engine_ids = {item.identifier for item in engine_items}
    if "BLENDER_EEVEE" in engine_ids:
        scene.render.engine = "BLENDER_EEVEE"
    elif "BLENDER_EEVEE_NEXT" in engine_ids:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    else:
        raise RuntimeError(
            "No supported Eevee engine identifier was found: "
            + ", ".join(sorted(engine_ids))
        )

    layout = frame["layout"]
    scene.render.resolution_x = int(layout["width"])
    scene.render.resolution_y = int(layout["height"])
    scene.render.resolution_percentage = 100
    scene.render.pixel_aspect_x = 1.0
    scene.render.pixel_aspect_y = 1.0
    scene.render.image_settings.file_format = "OPEN_EXR"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "32"
    scene.render.image_settings.exr_codec = "ZIP"
    scene.render.film_transparent = False
    scene.render.use_compositing = True
    scene.render.use_file_extension = False
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0
    try:
        scene.view_settings.view_transform = "Raw"
    except (TypeError, ValueError):
        scene.view_settings.view_transform = "Standard"
    try:
        scene.view_settings.look = "None"
    except (TypeError, ValueError):
        pass
    scene.render.filepath = os.path.join(
        output_dir, f"qss_eevee_chart_{chart_index:03d}_combined.exr"
    )


def _make_compositor(scene, view_layer):
    tree = bpy.data.node_groups.new(
        "QSS Eevee Chart Capture Compositor [Temporary]",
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
    output = tree.nodes.new("NodeGroupOutput")
    scene.compositing_node_group = tree
    tree.links.new(render_layers.outputs["Image"], output.inputs["Image"])
    return tree, render_layers, output


def _route_compositor(tree, output, source_socket):
    destination = output.inputs.get("Image")
    if destination is None:
        raise RuntimeError("Compositor Group Output is missing its Image socket.")
    for link in list(tree.links):
        if link.to_node == output and link.to_socket == destination:
            tree.links.remove(link)
    tree.links.new(source_socket, destination)
    tree.update_tag()


def _capture_image(path, image_name):
    if not os.path.isfile(path):
        raise RuntimeError(f"Compositor did not write the expected OpenEXR: {path}")
    image = bpy.data.images.load(path, check_existing=False)
    image.name = image_name
    if int(image.channels) < 3:
        raise RuntimeError(
            f"Capture image {path!r} has {image.channels} channels; RGB is required."
        )
    if int(image.size[0]) <= 0 or int(image.size[1]) <= 0:
        raise RuntimeError(f"Capture image {path!r} has invalid dimensions.")
    return image


def _render_pass(scene, compositor, output, source_socket, output_path, image_name):
    _route_compositor(compositor, output, source_socket)
    scene.render.filepath = output_path
    window = bpy.context.window
    previous_scene = window.scene if window is not None else None
    try:
        if window is not None:
            window.scene = scene
            with bpy.context.temp_override(
                window=window,
                scene=scene,
                view_layer=scene.view_layers[0],
            ):
                bpy.ops.render.render(write_still=True)
        else:
            with bpy.context.temp_override(
                scene=scene,
                view_layer=scene.view_layers[0],
            ):
                bpy.ops.render.render(write_still=True)
    finally:
        if window is not None and previous_scene is not None:
            window.scene = previous_scene
    return _capture_image(output_path, image_name)


def _remove_image(image):
    if image is not None and image.name in bpy.data.images:
        bpy.data.images.remove(image)


def _chart_geometry_diagnostics(source_obj, capture_obj, chart, frame):
    """Project target polygon vertices into camera space to diagnose empty captures."""
    camera_inverse = frame["camera_matrix"].inverted_safe()
    world_matrix = capture_obj.matrix_world
    mesh = capture_obj.data
    points = []
    normals = []
    for polygon_index in chart["polygon_indices"]:
        if polygon_index < 0 or polygon_index >= len(mesh.polygons):
            continue
        polygon = mesh.polygons[polygon_index]
        polygon_points = [
            world_matrix @ mesh.vertices[vertex_index].co
            for vertex_index in polygon.vertices
        ]
        points.extend(polygon_points)
        if len(polygon_points) >= 3:
            normal = (polygon_points[1] - polygon_points[0]).cross(
                polygon_points[2] - polygon_points[0]
            )
            if normal.length > 1e-10:
                normals.append(normal.normalized())

    if not points:
        return {
            "vertices": 0, "front_vertices": 0, "inside_vertices": 0,
            "pixel_bounds": None, "camera_z_bounds": None,
            "normal_alignment": None,
        }

    camera_points = [camera_inverse @ point for point in points]
    layout = frame["layout"]
    pixel_size = float(frame["pixel_size"])
    projected = [
        (
            (int(layout["width"]) - 1) * 0.5 + point.x / pixel_size,
            (int(layout["height"]) - 1) * 0.5 + point.y / pixel_size,
            point.z,
        )
        for point in camera_points
    ]
    orthographic_width = float(frame["orthographic_width"])
    orthographic_height = float(frame["orthographic_height"])
    front = [point for point in camera_points if point.z < -0.1]
    inside = [
        point for point in camera_points
        if point.z < -0.1
        and abs(point.x) <= orthographic_width * 0.5
        and abs(point.y) <= orthographic_height * 0.5
    ]
    alignment = None
    if normals:
        alignment = sum(
            normal.dot(frame["camera_z"]) for normal in normals
        ) / len(normals)
    return {
        "vertices": len(points),
        "front_vertices": len(front),
        "inside_vertices": len(inside),
        "pixel_bounds": (
            min(point[0] for point in projected),
            min(point[1] for point in projected),
            max(point[0] for point in projected),
            max(point[1] for point in projected),
        ),
        "camera_z_bounds": (
            min(point.z for point in camera_points),
            max(point.z for point in camera_points),
        ),
        "normal_alignment": alignment,
    }


def _chart_sample_pixel(frame, sx, sy):
    """Project one chart luxel centre into Blender's bottom-up EXR pixel buffer."""
    layout = frame["layout"]
    chart = frame["chart"]
    axis_s = chart["axis_s"]
    axis_t = chart["axis_t"]
    normal = chart["normal"]
    s_value = float(chart["s_min"]) + int(sx) * float(layout["sample_spacing"])
    t_value = float(chart["t_min"]) + int(sy) * float(layout["sample_spacing"])
    point = tuple(
        axis_s[i] * s_value
        + axis_t[i] * t_value
        + normal[i] * float(chart["distance"])
        for i in range(3)
    )
    world = _world_point(
        frame["obj"], point, frame["model_entity"],
        frame["unit_scale"], frame["flip_z"],
    )
    delta = world - frame["center_world"]
    pixel_size = float(frame["pixel_size"])
    width = int(layout["width"])
    height = int(layout["height"])
    pixel_x = (width - 1) * 0.5 + delta.dot(frame["camera_x"]) / pixel_size
    pixel_y = (height - 1) * 0.5 + delta.dot(frame["camera_y"]) / pixel_size
    return pixel_x, pixel_y


def _sample_image_rgb(image, x, y):
    width, height = int(image.size[0]), int(image.size[1])
    ix, iy = int(round(float(x))), int(round(float(y)))
    if ix < 0 or iy < 0 or ix >= width or iy >= height:
        return None
    channels = int(image.channels)
    offset = (iy * width + ix) * channels
    pixels = image.pixels
    return tuple(float(pixels[offset + channel]) for channel in range(3))


def _image_statistics(image):
    channels = int(image.channels)
    width, height = int(image.size[0]), int(image.size[1])
    values = image.pixels[:]
    total = width * height
    minimum = float("inf")
    maximum = float("-inf")
    mean = 0.0
    nonfinite = 0
    for index in range(total):
        offset = index * channels
        for channel in range(3):
            value = float(values[offset + channel])
            if not math.isfinite(value):
                nonfinite += 1
                continue
            minimum = min(minimum, value)
            maximum = max(maximum, value)
            mean += value
    return {
        "pixels": total,
        "nonfinite_rgb_values": nonfinite,
        "min_rgb": minimum if minimum != float("inf") else 0.0,
        "max_rgb": maximum if maximum != float("-inf") else 0.0,
        "mean_rgb": mean / max(1, total * 3 - nonfinite),
    }


def _make_chart_frame(obj, chart, sample_spacing=16.0, guard_pixels=2):
    frame = build_world_capture_frame(
        obj, chart, sample_spacing=sample_spacing, guard_pixels=guard_pixels
    )
    frame["chart"] = chart
    frame["obj"] = obj
    return frame


def _setup_camera(scene, frame, state):
    camera_data = bpy.data.cameras.new("QSS Eevee Chart Camera [Temporary]")
    state.setdefault("cameras", []).append(camera_data)
    camera_data.type = "ORTHO"
    camera_data.sensor_fit = "HORIZONTAL"
    camera_data.ortho_scale = frame["orthographic_width"]
    camera_data.clip_end = max(10000.0, float(frame["camera_offset"]) * 4.0)
    camera_obj = bpy.data.objects.new(
        "QSS Eevee Chart Camera [Temporary]", camera_data
    )
    scene.collection.objects.link(camera_obj)
    camera_obj.matrix_world = frame["camera_matrix"]
    scene.camera = camera_obj
    return camera_obj


def _set_report_text(report):
    text = bpy.data.texts.get(REPORT_NAME)
    if text is None:
        text = bpy.data.texts.new(REPORT_NAME)
    else:
        text.clear()
    text.write(report)
    return text


def _draw_report(self, context):
    for line in self._lines:
        self.layout.label(text=line)


def cleanup_capture_scene(state):
    if not state:
        return
    scene = state.get("scene")
    if scene is None or scene.name not in bpy.data.scenes:
        return
    window = bpy.context.window
    if window is not None and window.scene == scene:
        window.scene = bpy.context.scene
    for obj in list(scene.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

    tree = scene.compositing_node_group
    scene.compositing_node_group = None
    if tree is not None and tree.users == 0:
        bpy.data.node_groups.remove(tree)

    bpy.data.scenes.remove(scene)
    for collection_name, values in (
        ("meshes", state.get("meshes", ())),
        ("materials", state.get("materials", ())),
        ("lights", state.get("lights", ())),
        ("cameras", state.get("cameras", ())),
        ("curves", state.get("curves", ())),
        ("worlds", state.get("worlds", ())),
    ):
        datablocks = getattr(bpy.data, collection_name)
        for datablock in values:
            if datablock is not None and datablock.users == 0:
                datablocks.remove(datablock)


def run_chart_capture_probe(context, obj, *, max_charts=1, sample_spacing=16.0, guard_pixels=2):
    """Render actual imported BSP charts without touching the production atlas."""
    if obj is None or obj.type != "MESH" or obj.get("qss_object_role") != "quake_bsp29":
        raise RuntimeError("Select the imported SLOPGATE BSP mesh before running the probe.")
    if context.mode != "OBJECT":
        raise RuntimeError("Switch to Object Mode before running the chart capture probe.")
    image = bpy.data.images.get(obj.get("qss_lightmap_image_name", ""))
    if image is None:
        raise RuntimeError("The active map's working lightmap atlas is missing.")
    charts = collect_world_charts(obj)
    selected_charts = charts[:max(1, int(max_charts))]
    objects = _active_map_objects(obj)
    if obj not in objects:
        raise RuntimeError("The selected BSP mesh is not inside its own active map collection.")

    output_dir = tempfile.mkdtemp(prefix="qss_eevee_chart_capture_")
    reports = [
        "SLOPGATE Eevee World-Chart Capture Probe",
        f"Blender: {bpy.app.version_string}",
        f"Engine: Eevee",
        f"Active map: {obj.name}",
        f"Map objects cloned: {len(objects)}",
        f"Charts available: {len(charts)}",
        f"Charts captured: {len(selected_charts)}",
        f"Output directory: {output_dir}",
        "Production atlas: NOT MODIFIED",
        "Color output: 32-bit OpenEXR from compositor",
        "",
    ]
    start_total = time.perf_counter()
    loaded_images = []
    total_samples = 0
    total_tagged = 0
    total_missing = 0
    total_nonfinite = 0

    for chart_index, chart in enumerate(selected_charts, start=1):
        chart_start = time.perf_counter()
        frame = _make_chart_frame(
            obj, chart, sample_spacing=sample_spacing, guard_pixels=guard_pixels
        )
        state = _clone_map_to_capture_scene(
            context.scene, objects, obj, set(chart["polygon_indices"])
        )
        scene = state["scene"]
        try:
            capture_obj = state["cloned_objects"][obj]
            geometry_diagnostics = _chart_geometry_diagnostics(
                obj, capture_obj, chart, frame
            )
            source_material_diagnostics = _source_material_diagnostics(obj, chart)
            source_map_light_count = sum(1 for item in objects if item.type == "LIGHT")
            map_light_diagnostics = _map_light_diagnostics(objects)
            geometry_valid_samples = _chart_geometry_valid_sample_mask(
                capture_obj, chart, frame
            )
            target_material_indices = sorted({
                int(capture_obj.data.polygons[index].material_index)
                for index in chart["polygon_indices"]
            })
            _configure_capture_scene(scene, frame, output_dir, chart_index)
            camera = _setup_camera(scene, frame, state)
            view_layer = scene.view_layers[0]
            aov = view_layer.aovs.add()
            aov.name = AOV_NAME
            aov.type = "COLOR"
            compositor, render_layers, output = _make_compositor(scene, view_layer)
            state["compositor"] = compositor

            # First render the target polygons with unlit emission. This
            # determines whether the mesh reaches the camera independently
            # of its imported material network and scene lighting.
            visibility_image, visibility_path = _render_target_emission_diagnostic(
                scene, capture_obj, chart, frame, compositor, render_layers,
                output, output_dir, chart_index, state["materials"]
            )
            loaded_images.append(visibility_image)
            visibility_stats = _image_statistics(visibility_image)

            # A clean target shader plus a known Sun distinguishes imported
            # material/light setup from AOV/compositor and geometry visibility.
            known_diffuse = _render_known_diffuse_diagnostic(
                scene, capture_obj, chart, frame, compositor, render_layers,
                output, output_dir, chart_index, state
            )
            loaded_images.extend(known_diffuse["images"])

            imported_material_control = _render_original_material_under_test_sun(
                scene, obj, capture_obj, chart, frame, compositor,
                render_layers, output, output_dir, chart_index, state
            )
            loaded_images.extend(imported_material_control["images"])

            combined_path = os.path.join(
                output_dir, f"chart_{chart_index:03d}_combined.exr"
            )
            mask_path = os.path.join(
                output_dir, f"chart_{chart_index:03d}_aov.exr"
            )
            combined = _render_pass(
                scene, compositor, output, render_layers.outputs["Image"],
                combined_path, f"QSS Eevee Chart {chart_index:03d} Combined",
            )
            mask_socket = render_layers.outputs.get(AOV_NAME)
            if mask_socket is None:
                available = ", ".join(socket.name for socket in render_layers.outputs)
                raise RuntimeError(
                    f"Render Layers node has no {AOV_NAME!r} output. "
                    f"Available sockets: {available}"
                )
            mask = _render_pass(
                scene, compositor, output, mask_socket,
                mask_path, f"QSS Eevee Chart {chart_index:03d} AOV",
            )
            loaded_images.extend((combined, mask))

            expected = int(chart["width"]) * int(chart["height"])
            tagged = missing = nonfinite = out_of_bounds = 0
            combined_luminances = []
            for sy in range(int(chart["height"])):
                for sx in range(int(chart["width"])):
                    pixel_x, pixel_y = _chart_sample_pixel(frame, sx, sy)
                    if (
                        abs(pixel_x - round(pixel_x)) > 0.05
                        or abs(pixel_y - round(pixel_y)) > 0.05
                    ):
                        raise RuntimeError(
                            "Projected luxel centre is not aligned to a capture pixel "
                            f"(chart={chart_index}, sx={sx}, sy={sy}, "
                            f"pixel=({pixel_x:.4f}, {pixel_y:.4f}))."
                        )
                    mask_rgb = _sample_image_rgb(mask, pixel_x, pixel_y)
                    combined_rgb = _sample_image_rgb(combined, pixel_x, pixel_y)
                    if mask_rgb is None or combined_rgb is None:
                        out_of_bounds += 1
                        missing += 1
                        continue
                    if not all(math.isfinite(value) for value in (*mask_rgb, *combined_rgb)):
                        nonfinite += 1
                        continue
                    if mask_rgb[0] >= 0.5:
                        tagged += 1
                        combined_luminances.append(
                            0.2126 * combined_rgb[0]
                            + 0.7152 * combined_rgb[1]
                            + 0.0722 * combined_rgb[2]
                        )
                    else:
                        missing += 1

            combined_stats = _image_statistics(combined)
            mask_stats = _image_statistics(mask)
            elapsed = time.perf_counter() - chart_start
            total_samples += expected
            total_tagged += tagged
            total_missing += missing
            total_nonfinite += nonfinite + combined_stats["nonfinite_rgb_values"] + mask_stats["nonfinite_rgb_values"]
            reports.extend((
                f"Chart {chart_index}: model={chart['model_id']} atlas=({chart['atlas_x']},{chart['atlas_y']})",
                f"  Faces: {len(chart['face_ids'])}; face IDs: {chart['face_ids'][:24]}",
                f"  Chart grid: {chart['width']} x {chart['height']} = {expected} luxels",
                f"  Capture raster: {mask.size[0]} x {mask.size[1]}",
                f"  Camera scale: {frame['orthographic_width']:.6g} x {frame['orthographic_height']:.6g} Blender units",
                f"  Source BSP render-hidden: {bool(obj.hide_render)}; capture copy hidden: {bool(capture_obj.hide_render)}",
                f"  Source BSP viewport-hidden: {_visibility_hidden(obj, context.view_layer)}; capture copy viewport-hidden: {_visibility_hidden(capture_obj, scene.view_layers[0])}",
                f"  Capture scene object count: {len(scene.objects)}; view-layer object count: {len(scene.view_layers[0].objects)}",
                f"  Capture scene mesh count: {sum(1 for item in scene.objects if item.type == 'MESH')}; map light count: {source_map_light_count}",
                f"  Capture lights enabled for render after control cleanup: {sum(1 for item in scene.objects if item.type == 'LIGHT' and not item.hide_render)}",
                "  Imported map light energy diagnostics:",
                *[
                    f"    {light_type}: count={entry['count']}; enabled={entry['enabled']}; zero-energy={entry['zero_energy']}; energy min/mean/max={entry['energy_min']:.6g}/{entry['energy_mean']:.6g}/{entry['energy_max']:.6g}"
                    for light_type, entry in map_light_diagnostics.items()
                ],
                f"  Receiver polygon coverage: {len(geometry_valid_samples)}/{int(chart['width']) * int(chart['height'])} chart grid centres lie inside target polygons",
                f"  Empty chart rectangle positions: {int(chart['width']) * int(chart['height']) - len(geometry_valid_samples)}",
                "  Original target material slots:",
                *[
                    f"    slot {item['slot']}: name={item['name']!r}; texture={item['texture']!r}; policy={item['policy']}; render={item['render_method']}; nodes={item['node_count']}; Surface={item['surface']}"
                    for item in source_material_diagnostics
                ],
                f"  Known diffuse control material: opaque Principled; base=(0.65,0.65,0.65); roughness=1.0; Metallic=0.0; AOV={AOV_NAME}=white",
                f"  Known diffuse test light: {known_diffuse['test_light_type']}; energy={known_diffuse['test_light_energy']:.3f}; angle={known_diffuse['test_light_angle_degrees']:.3f} degrees",
                f"  Map lights disabled during known diffuse control: {known_diffuse['disabled_map_lights']}",
                f"  Known diffuse Combined RGB min/mean/max: {known_diffuse['combined_stats']['min_rgb']:.6g} / {known_diffuse['combined_stats']['mean_rgb']:.6g} / {known_diffuse['combined_stats']['max_rgb']:.6g}",
                f"  Known diffuse AOV RGB min/mean/max: {known_diffuse['aov_stats']['min_rgb']:.6g} / {known_diffuse['aov_stats']['mean_rgb']:.6g} / {known_diffuse['aov_stats']['max_rgb']:.6g}",
                f"  Known diffuse target luxel centres tagged: {known_diffuse['tagged_samples']}/{int(chart['width']) * int(chart['height'])}",
                f"  Known diffuse tagged / geometry-valid centres: {known_diffuse['tagged_samples']}/{len(geometry_valid_samples)}",
                f"  Known diffuse Combined EXR: {known_diffuse['combined_path']}",
                f"  Known diffuse AOV EXR: {known_diffuse['aov_path']}",
                f"  Imported materials under known Sun: source slots={imported_material_control['source_slots']}; test light energy={imported_material_control['test_light_energy']:.3f}; map lights disabled={imported_material_control['disabled_map_lights']}",
                f"  Imported-material test Sun Combined RGB min/mean/max: {imported_material_control['combined_stats']['min_rgb']:.6g} / {imported_material_control['combined_stats']['mean_rgb']:.6g} / {imported_material_control['combined_stats']['max_rgb']:.6g}",
                f"  Imported-material test Sun AOV RGB min/mean/max: {imported_material_control['aov_stats']['min_rgb']:.6g} / {imported_material_control['aov_stats']['mean_rgb']:.6g} / {imported_material_control['aov_stats']['max_rgb']:.6g}",
                f"  Imported-material test Sun tagged centres: {imported_material_control['tagged_samples']}/{int(chart['width']) * int(chart['height'])}",
                f"  Imported-material test Sun Combined EXR: {imported_material_control['combined_path']}",
                f"  Imported-material test Sun AOV EXR: {imported_material_control['aov_path']}",
                f"  Target polygon vertices: {geometry_diagnostics['vertices']}; in front of camera: {geometry_diagnostics['front_vertices']}; inside frame: {geometry_diagnostics['inside_vertices']}",
                f"  Target geometry pixel bounds: {geometry_diagnostics['pixel_bounds']}",
                f"  Target geometry camera-Z bounds: {geometry_diagnostics['camera_z_bounds']}",
                f"  Target face normal dot camera +Z: {geometry_diagnostics['normal_alignment']}",
                f"  Target polygon material indices: {target_material_indices}",
                f"  Visibility diagnostic RGB min/mean/max: {visibility_stats['min_rgb']:.6g} / {visibility_stats['mean_rgb']:.6g} / {visibility_stats['max_rgb']:.6g}",
                f"  Visibility diagnostic EXR: {visibility_path}",
                f"  Sample centres tagged: {tagged}/{expected}",
                f"  Missing/occluded/outside samples: {missing}",
                f"  Out-of-bounds samples: {out_of_bounds}",
                f"  Non-finite sample values: {nonfinite}",
                f"  Combined RGB min/mean/max: {combined_stats['min_rgb']:.6g} / {combined_stats['mean_rgb']:.6g} / {combined_stats['max_rgb']:.6g}",
                f"  AOV RGB min/mean/max: {mask_stats['min_rgb']:.6g} / {mask_stats['mean_rgb']:.6g} / {mask_stats['max_rgb']:.6g}",
                f"  Tagged-sample luminance mean: {sum(combined_luminances) / max(1, len(combined_luminances)):.6g}",
                f"  Capture time (two renders): {elapsed:.4f} seconds",
                f"  Combined EXR: {combined_path}",
                f"  AOV EXR: {mask_path}",
                "",
            ))
        finally:
            cleanup_capture_scene(state)

    total_elapsed = time.perf_counter() - start_total
    reports.extend((
        "SUMMARY",
        f"Total expected chart luxels: {total_samples}",
        f"Total receiver-tagged sample centres: {total_tagged}",
        f"Total missing/occluded/outside sample centres: {total_missing}",
        f"Total non-finite RGB values: {total_nonfinite}",
        f"Total capture time: {total_elapsed:.4f} seconds",
        "IMPORTANT: This probe does not write or modify the SLOPGATE lightmap atlas.",
        "Missing sample centres are reported, never silently filled with black.",
    ))
    report_text = "\n".join(reports)
    _set_report_text(report_text)
    return {
        "report": report_text,
        "output_dir": output_dir,
        "images": loaded_images,
        "total_samples": total_samples,
        "total_tagged": total_tagged,
        "total_missing": total_missing,
        "total_nonfinite": total_nonfinite,
        "duration": total_elapsed,
    }
