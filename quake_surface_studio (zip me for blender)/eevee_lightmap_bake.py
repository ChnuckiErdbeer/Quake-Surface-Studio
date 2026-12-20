"""Eevee world-chart capture backend for SLOPGATE lightmap baking.

The bake operator calls this module to render supported receiver charts in
disposable scenes. The capture returns an uncommitted float atlas buffer;
validation and the transactional production-atlas update are handled by the
add-on operator. Manual probe helpers in this module also write diagnostic
captures to temporary OpenEXR files without modifying the production atlas.
"""
from __future__ import annotations

import array
import json
import math
import os
import tempfile
import time

import bpy
from mathutils import Matrix, Vector

from . import bake_scope, bsp, lightmap_export, surface_policy



AOV_NAME = "QSS_ChartTarget"
REPORT_NAME = "QSS Eevee Chart Capture Report"


class EeveeBakeAttemptDiagnostics:
    """Persist chart-level Eevee bake progress and the complete failure context."""

    TEXT_NAME = "QSS Eevee Bake Attempt Diagnostics"

    def __init__(self, obj):
        self.obj = obj
        self.started = time.perf_counter()
        self.started_at = time.strftime("%Y-%m-%d %H:%M:%S %z")
        self.status = "RUNNING"
        self.stage = "operator_preflight"
        self.output_dir = ""
        self.chart_count = 0
        self.chart_index = 0
        self.charts_completed = 0
        self.captured_samples = 0
        self.expected_samples = 0
        self.coverage_corrected_luxels = 0
        self.stage_timings = {}
        self.error = ""
        self.traceback_text = ""
        self._write()

    @property
    def elapsed_seconds(self):
        return max(0.0, time.perf_counter() - self.started)

    @property
    def progress_path(self):
        return os.path.join(self.output_dir, "eevee_bake_attempt.txt") if self.output_dir else ""

    def update(self, **values):
        for name, value in values.items():
            if name == "stage_timings":
                self.stage_timings = {
                    str(key): max(0.0, float(seconds))
                    for key, seconds in dict(value or {}).items()
                }
            elif hasattr(self, name):
                setattr(self, name, value)
        self._write()

    def fail(self, exc, traceback_text=""):
        self.status = "FAILED"
        self.error = f"{type(exc).__name__}: {exc}"
        self.traceback_text = str(traceback_text or "")
        self._write()

    def complete(self, result):
        self.update(
            status="COMPLETED",
            stage="atlas_committed",
            chart_count=int(result.get("charts", self.chart_count)),
            charts_completed=int(result.get("charts", self.charts_completed)),
            captured_samples=int(result.get("captured_luxels", self.captured_samples)),
            expected_samples=int(result.get("expected_luxels", self.expected_samples)),
            coverage_corrected_luxels=int(
                result.get("coverage_corrected_luxels", self.coverage_corrected_luxels)
            ),
            stage_timings=result.get("stage_timings", self.stage_timings),
        )

    def _report_text(self):
        lines = [
            "SLOPGATE Eevee Bake Attempt Diagnostics",
            f"Status: {self.status}",
            f"Started: {self.started_at}",
            f"Blender: {bpy.app.version_string}",
            f"Current stage: {self.stage}",
            f"Chart progress: {self.charts_completed}/{self.chart_count} completed; current={self.chart_index}",
            f"Receiver luxels: captured={self.captured_samples}; expected_so_far={self.expected_samples}",
            f"Coverage-corrected luxels: {self.coverage_corrected_luxels}",
            f"Elapsed: {self.elapsed_seconds:.3f} seconds",
            f"Capture directory: {self.output_dir or '<not created>'}",
            f"Progress file: {self.progress_path or '<not created>'}",
            "",
            "Accumulated stage timings (seconds):",
        ]
        if self.stage_timings:
            lines.extend(
                f"  {name}: {seconds:.6f}"
                for name, seconds in sorted(self.stage_timings.items())
            )
        else:
            lines.append("  <no completed stages>")
        if self.error:
            lines.extend(("", f"Exception: {self.error}"))
        if self.traceback_text:
            lines.extend(("", "Python traceback:", self.traceback_text.rstrip()))
        return "\n".join(lines) + "\n"

    def _write(self):
        report = self._report_text()
        properties = {
            "qss_last_bake_attempt_eevee_status": str(self.status),
            "qss_last_bake_attempt_eevee_stage": str(self.stage),
            "qss_last_bake_attempt_eevee_chart_index": int(self.chart_index),
            "qss_last_bake_attempt_eevee_chart_count": int(self.chart_count),
            "qss_last_bake_attempt_eevee_charts_completed": int(self.charts_completed),
            "qss_last_bake_attempt_eevee_captured_samples": int(self.captured_samples),
            "qss_last_bake_attempt_eevee_expected_samples": int(self.expected_samples),
            "qss_last_bake_attempt_eevee_elapsed_seconds": float(self.elapsed_seconds),
            "qss_last_bake_attempt_eevee_diagnostics_path": str(self.progress_path),
            "qss_last_bake_attempt_eevee_error": str(self.error)[:1000],
            "qss_last_bake_attempt_eevee_stage_timings": json.dumps(
                self.stage_timings, sort_keys=True
            ),
        }
        try:
            for name, value in properties.items():
                self.obj[name] = value
        except Exception:
            pass
        try:
            text = bpy.data.texts.get(self.TEXT_NAME)
            if text is None:
                text = bpy.data.texts.new(self.TEXT_NAME)
            else:
                text.clear()
            text.write(report)
        except Exception:
            pass
        if self.progress_path:
            try:
                with open(self.progress_path, "w", encoding="utf-8") as stream:
                    stream.write(report)
                    stream.flush()
            except Exception:
                pass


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
        # Chart axes were persisted from world_plane_frame(), which canonicalizes
        # plane orientation by the dominant normal component. Reconstruct the
        # normal/distance with that same function: raw BSP side orientation can
        # otherwise point opposite to axis_s x axis_t on half the plane set.
        plane_frame = lightmap_export.world_plane_frame(
            plane, int(source_face[1])
        )
        for axis_name, stored_axis in (("axis_s", axis_s), ("axis_t", axis_t)):
            delta_sq = sum(
                (stored_axis[i] - plane_frame[axis_name][i]) ** 2
                for i in range(3)
            )
            if not math.isfinite(delta_sq) or delta_sq > 1e-8:
                raise RuntimeError(
                    f"BSP face {face_id} has stored {axis_name} data that does not "
                    "match its canonical world-chart plane basis. Re-import the BSP."
                )
        chart = {
            "axis_s": axis_s,
            "axis_t": axis_t,
            "normal": plane_frame["normal"],
            "distance": plane_frame["distance"],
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
    """Render target polygons as emission and isolate camera-visible receiver coverage."""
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

        image_path = os.path.join(
            output_dir, f"chart_{chart_index:03d}_visibility.exr"
        )
        image = _render_pass(
            scene, compositor, output, render_layers.outputs["Image"],
            image_path, f"QSS Eevee Chart {chart_index:03d} Visibility Diagnostic",
        )

        aov_socket = render_layers.outputs.get(AOV_NAME)
        if aov_socket is None:
            available = ", ".join(socket.name for socket in render_layers.outputs)
            raise RuntimeError(
                f"Visibility diagnostic has no {AOV_NAME!r} compositor output. "
                f"Available sockets: {available}"
            )
        aov_path = os.path.join(
            output_dir, f"chart_{chart_index:03d}_visibility_aov.exr"
        )
        visibility_aov = _render_pass(
            scene, compositor, output, aov_socket, aov_path,
            f"QSS Eevee Chart {chart_index:03d} Visibility AOV",
        )
        return image, image_path, visibility_aov, aov_path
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


def _project_chart_receiver_polygons(capture_obj, chart, frame):
    """Project chart receiver polygons into the exact capture pixel coordinate system."""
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
    return projected_polygons


def _chart_geometry_valid_sample_mask(capture_obj, chart, frame, projected_polygons=None):
    """Identify chart-grid centres lying on at least one target receiver polygon."""
    if projected_polygons is None:
        projected_polygons = _project_chart_receiver_polygons(capture_obj, chart, frame)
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




def _socket_value_text(socket):
    """Format a node input's default value without losing useful precision."""
    if socket is None:
        return "<missing socket>"
    value = getattr(socket, "default_value", None)
    if value is None:
        return "<no default>"
    try:
        if hasattr(value, "__len__") and not isinstance(value, str):
            return "(" + ", ".join(f"{float(item):.6g}" for item in value) + ")"
        return f"{float(value):.6g}"
    except (TypeError, ValueError):
        return str(value)


def _socket_source_text(socket):
    """Describe the node/socket feeding an input, or its unlinked default."""
    if socket is None:
        return "<missing socket>"
    links = list(socket.links)
    if not links:
        return f"unlinked; default={_socket_value_text(socket)}"
    sources = []
    for link in links:
        node = link.from_node
        detail = f"{node.bl_idname}:{node.name}.{link.from_socket.name}"
        if node.type == "UVMAP":
            detail += f" [uv_map={getattr(node, 'uv_map', '')!r}]"
        elif node.type == "TEX_COORD":
            detail += " [Texture Coordinate output]"
        sources.append(detail)
    return "linked from " + "; ".join(sources)


def _image_pixel_sample_statistics(image, grid_size=16):
    """Sample a small regular grid; avoid copying an entire potentially large image."""
    if image is None:
        return {"available": False, "reason": "no image datablock"}
    width, height = (int(image.size[0]), int(image.size[1]))
    if width <= 0 or height <= 0:
        return {"available": False, "reason": "image has no loaded pixel dimensions"}
    try:
        pixels = image.pixels
        channels = int(image.channels)
        samples = []
        sample_width = min(int(grid_size), width)
        sample_height = min(int(grid_size), height)
        for gy in range(sample_height):
            y = round(gy * (height - 1) / max(1, sample_height - 1))
            for gx in range(sample_width):
                x = round(gx * (width - 1) / max(1, sample_width - 1))
                offset = (y * width + x) * channels
                rgb = tuple(float(pixels[offset + channel]) for channel in range(3))
                if all(math.isfinite(value) for value in rgb):
                    samples.extend(rgb)
        if not samples:
            return {"available": False, "reason": "no finite RGB samples"}
        return {
            "available": True,
            "sample_pixels": len(samples) // 3,
            "min_rgb": min(samples),
            "mean_rgb": sum(samples) / len(samples),
            "max_rgb": max(samples),
        }
    except Exception as exc:
        return {"available": False, "reason": f"{type(exc).__name__}: {exc}"}


def _material_shader_diagnostic_lines(material, slot):
    """Inspect the active surface, Principled inputs and image/UV links."""
    lines = []
    if material is None:
        return [f"    slot {slot}: no material datablock"]
    if not material.use_nodes or material.node_tree is None:
        return [f"    slot {slot} ({material.name}): nodes disabled; no shader graph"]
    nodes = material.node_tree.nodes
    output = next(
        (
            node for node in nodes
            if node.type == "OUTPUT_MATERIAL" and node.is_active_output
        ),
        None,
    )
    if output is None:
        output = next((node for node in nodes if node.type == "OUTPUT_MATERIAL"), None)
    surface_links = list(output.inputs["Surface"].links) if output is not None else []
    surface_node = surface_links[0].from_node if surface_links else None
    principled_nodes = [node for node in nodes if node.type == "BSDF_PRINCIPLED"]
    principled = (
        surface_node if surface_node is not None and surface_node.type == "BSDF_PRINCIPLED"
        else (principled_nodes[0] if len(principled_nodes) == 1 else None)
    )
    surface_description = (
        f"{surface_node.bl_idname}:{surface_node.name}"
        if surface_node is not None else "<no linked Surface shader>"
    )
    lines.append(
        f"    slot {slot} ({material.name}): active Surface={surface_description}; "
        f"Principled nodes={len(principled_nodes)}"
    )
    if principled is not None:
        lines.append(
            f"      Base Color: {_socket_value_text(principled.inputs.get('Base Color'))}; "
            f"{_socket_source_text(principled.inputs.get('Base Color'))}"
        )
        for input_name in ("Metallic", "Roughness", "Alpha", "IOR", "Coat Weight"):
            socket = principled.inputs.get(input_name)
            if socket is not None:
                lines.append(
                    f"      {input_name}: {_socket_value_text(socket)}; "
                    f"{_socket_source_text(socket)}"
                )
    else:
        lines.append("      Principled Base Color source: unavailable (no unique Principled node)")

    image_nodes = [node for node in nodes if node.type == "TEX_IMAGE"]
    if not image_nodes:
        lines.append("      Image Texture nodes: none")
    for node in image_nodes:
        image = node.image
        vector_source = _socket_source_text(node.inputs.get("Vector"))
        if image is None:
            lines.append(
                f"      Image node {node.name!r}: image datablock missing; "
                f"interpolation={node.interpolation}; Vector={vector_source}"
            )
            continue
        raw_path = str(getattr(image, "filepath", "") or "")
        absolute_path = bpy.path.abspath(raw_path) if raw_path else ""
        packed = bool(getattr(image, "packed_file", None)) or bool(
            getattr(image, "packed_files", ())
        )
        exists = bool(absolute_path and os.path.isfile(absolute_path))
        pixel_stats = _image_pixel_sample_statistics(image)
        pixel_summary = (
            f"sample RGB min/mean/max="
            f"{pixel_stats['min_rgb']:.6g}/{pixel_stats['mean_rgb']:.6g}/"
            f"{pixel_stats['max_rgb']:.6g} ({pixel_stats['sample_pixels']} pixels)"
            if pixel_stats.get("available")
            else f"pixel sample unavailable: {pixel_stats.get('reason', 'unknown')}"
        )
        color_output = node.outputs.get("Color")
        color_targets = [
            f"{link.to_node.name}.{link.to_socket.name}"
            for link in color_output.links
        ] if color_output is not None else []
        lines.append(
            f"      Image node {node.name!r}: role={str(node.get('qss_role', '<unset>'))!r}; "
            f"image={image.name!r}; size={tuple(int(value) for value in image.size)}; "
            f"source={image.source}; colorspace={image.colorspace_settings.name!r}; "
            f"alpha_mode={getattr(image, 'alpha_mode', '<unknown>')}; "
            f"packed={packed}; file_exists={exists}; filepath={raw_path!r}"
        )
        lines.append(
            f"        interpolation={node.interpolation}; projection={node.projection}; "
            f"extension={node.extension}; Vector={vector_source}; "
            f"Color outputs linked to={color_targets}; {pixel_summary}"
        )
    return lines


def _rgb_sample_statistics(samples):
    """Return channel-value statistics for a collection of RGB luxel samples."""
    finite = [
        float(value)
        for rgb in samples
        for value in rgb
        if math.isfinite(float(value))
    ]
    if not finite:
        return {"samples": len(samples), "min_rgb": 0.0, "mean_rgb": 0.0, "max_rgb": 0.0}
    return {
        "samples": len(samples),
        "min_rgb": min(finite),
        "mean_rgb": sum(finite) / len(finite),
        "max_rgb": max(finite),
    }


def _make_constant_emission_aov_material(name, emission_color, aov_value, created_materials):
    """Create an opaque unlit diagnostic material for non-selected chart faces."""
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    nodes.clear()
    emission = nodes.new("ShaderNodeEmission")
    emission.inputs["Color"].default_value = (*emission_color, 1.0)
    emission.inputs["Strength"].default_value = 1.0
    output = nodes.new("ShaderNodeOutputMaterial")
    material.node_tree.links.new(emission.outputs["Emission"], output.inputs["Surface"])
    aov = nodes.new("ShaderNodeOutputAOV")
    aov.aov_name = AOV_NAME
    aov.inputs["Color"].default_value = (aov_value, aov_value, aov_value, 1.0)
    material.node_tree.update_tag()
    created_materials.append(material)
    return material


def _find_source_base_texture_node(material):
    """Find the imported Quake albedo Image Texture, never the lightmap node."""
    if material is None or not material.use_nodes or material.node_tree is None:
        return None
    image_nodes = [
        node for node in material.node_tree.nodes
        if node.type == "TEX_IMAGE" and node.image is not None
    ]
    for node in image_nodes:
        if str(node.get("qss_role", "")).lower() == "base_texture":
            return node
    for node in image_nodes:
        if str(node.get("qss_role", "")).lower() != "lightmap":
            return node
    for node in image_nodes:
        if str(getattr(node.image, "name", "")).startswith("QSS_TEX_"):
            return node
    return None


def _find_surface_principled(material):
    """Return the Principled BSDF that feeds the active Material Output."""
    if material is None or not material.use_nodes or material.node_tree is None:
        return None
    nodes = material.node_tree.nodes
    output = next(
        (node for node in nodes if node.type == "OUTPUT_MATERIAL" and node.is_active_output),
        None,
    )
    if output is None:
        output = next((node for node in nodes if node.type == "OUTPUT_MATERIAL"), None)
    links = list(output.inputs["Surface"].links) if output is not None else []
    if links and links[0].from_node.type == "BSDF_PRINCIPLED":
        return links[0].from_node
    principled_nodes = [node for node in nodes if node.type == "BSDF_PRINCIPLED"]
    return principled_nodes[0] if len(principled_nodes) == 1 else None


def _make_albedo_emission_aov_material(source_material, slot, created_materials):
    """Copy a source graph and route its actual Quake base-texture image to unlit emission."""
    if source_material is None:
        raise RuntimeError("source material slot is empty")
    material = source_material.copy()
    material.name = f"{source_material.name}_QSS_ALBEDO_PROBE"
    material.use_nodes = True
    tree = material.node_tree
    if tree is None:
        raise RuntimeError("source material has no node tree")
    nodes = tree.nodes
    output = next(
        (node for node in nodes if node.type == "OUTPUT_MATERIAL" and node.is_active_output),
        None,
    )
    if output is None:
        output = next((node for node in nodes if node.type == "OUTPUT_MATERIAL"), None)
    if output is None:
        output = nodes.new("ShaderNodeOutputMaterial")

    principled = _find_surface_principled(material)
    base_texture = _find_source_base_texture_node(material)
    emission = nodes.new("ShaderNodeEmission")
    emission.name = f"QSS Slot {slot} Base Texture Emission"
    emission.inputs["Strength"].default_value = 1.0

    if base_texture is not None and base_texture.outputs.get("Color") is not None:
        tree.links.new(base_texture.outputs["Color"], emission.inputs["Color"])
        albedo_source = (
            f"Image Texture {base_texture.name!r} image={base_texture.image.name!r}; "
            f"role={str(base_texture.get('qss_role', '<unset>'))!r}; "
            f"colorspace={base_texture.image.colorspace_settings.name!r}"
        )
    elif principled is not None and principled.inputs.get("Base Color") is not None:
        base_color = principled.inputs["Base Color"]
        links = list(base_color.links)
        if links:
            tree.links.new(links[0].from_socket, emission.inputs["Color"])
            albedo_source = f"Principled Base Color graph: {_socket_source_text(base_color)}"
        else:
            emission.inputs["Color"].default_value = base_color.default_value
            albedo_source = (
                f"no base texture node; unlinked Principled Base Color "
                f"default={_socket_value_text(base_color)}"
            )
    else:
        raise RuntimeError("could not locate a Quake base texture or Principled Base Color source")

    for link in list(output.inputs["Surface"].links):
        tree.links.remove(link)
    tree.links.new(emission.outputs["Emission"], output.inputs["Surface"])

    # Albedo-only pass intentionally ignores Quake cutout alpha; coverage is
    # reported separately from this colour diagnostic.
    try:
        material.surface_render_method = "OPAQUE"
    except (AttributeError, TypeError, ValueError):
        pass
    try:
        material.blend_method = "OPAQUE"
    except (AttributeError, TypeError, ValueError):
        pass

    aov = nodes.new("ShaderNodeOutputAOV")
    aov.name = f"QSS Slot {slot} Albedo Target AOV"
    aov.aov_name = AOV_NAME
    aov.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    tree.update_tag()
    created_materials.append(material)
    return material, {
        "albedo_source": albedo_source,
        "principled_node": principled.name if principled is not None else "<none>",
        "alpha_ignored": True,
    }


def _make_realtime_material_aov_copy(source_material, created_materials):
    """Copy a Quake material into the actual diffuse/live-preview shader state."""
    if source_material is None:
        raise RuntimeError("source material slot is empty")
    material = source_material.copy()
    material.name = f"{source_material.name}_QSS_REALTIME_TEST"
    material.use_nodes = True
    tree = material.node_tree
    if tree is None:
        raise RuntimeError("source material has no node tree")
    nodes = tree.nodes
    links = tree.links
    principled = _find_surface_principled(material)
    if principled is None:
        raise RuntimeError("could not identify the active Principled BSDF")
    base_socket = principled.inputs.get("Base Color")
    if base_socket is None:
        raise RuntimeError("Principled BSDF has no Base Color socket")
    base_texture = _find_source_base_texture_node(material)
    for link in list(base_socket.links):
        links.remove(link)
    if base_texture is not None and base_texture.outputs.get("Color") is not None:
        links.new(base_texture.outputs["Color"], base_socket)
        base_source = (
            f"Image Texture {base_texture.name!r} image={base_texture.image.name!r}; "
            f"colorspace={base_texture.image.colorspace_settings.name!r}"
        )
    else:
        base_socket.default_value = (1.0, 1.0, 1.0, 1.0)
        base_source = "no base texture found; white fallback"
    emission_socket = principled.inputs.get("Emission Color") or principled.inputs.get("Emission")
    if emission_socket is not None:
        for link in list(emission_socket.links):
            links.remove(link)
        try:
            emission_socket.default_value = (0.0, 0.0, 0.0, 1.0)
        except (AttributeError, TypeError, ValueError):
            pass
    strength = principled.inputs.get("Emission Strength")
    if strength is not None:
        strength.default_value = 0.0
    aov = nodes.new("ShaderNodeOutputAOV")
    aov.name = "QSS Realtime Material Target AOV"
    aov.aov_name = AOV_NAME
    aov.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    tree.update_tag()
    created_materials.append(material)
    return material, {
        "base_source": base_source,
        "principled_node": principled.name,
        "emission_disconnected": True,
    }


def _render_material_albedo_diagnostics(
    scene, source_obj, capture_obj, chart, frame, compositor,
    render_layers, output, output_dir, chart_index, state
):
    """Render one unlit, per-material Base Color capture for each source slot."""
    mesh = capture_obj.data
    original_indices = {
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
    images = []
    results = []
    black_material = _make_constant_emission_aov_material(
        "QSS Eevee Unselected Albedo Probe Faces [Temporary]",
        (0.0, 0.0, 0.0), 0.0, state["materials"]
    )
    mesh.materials.append(black_material)
    black_slot = len(mesh.materials) - 1

    try:
        for light_obj, _was_hidden in original_light_visibility:
            light_obj.hide_render = True

        for source_slot in source_slots:
            source_material = (
                source_obj.data.materials[source_slot]
                if 0 <= source_slot < len(source_obj.data.materials)
                else None
            )
            try:
                albedo_material, material_info = _make_albedo_emission_aov_material(
                    source_material, source_slot, state["materials"]
                )
            except Exception as exc:
                results.append({
                    "slot": source_slot,
                    "error": f"{type(exc).__name__}: {exc}",
                })
                continue

            mesh.materials.append(albedo_material)
            albedo_slot = len(mesh.materials) - 1
            for polygon_index in chart["polygon_indices"]:
                polygon_source_slot = int(
                    source_obj.data.polygons[polygon_index].material_index
                )
                mesh.polygons[polygon_index].material_index = (
                    albedo_slot if polygon_source_slot == source_slot else black_slot
                )

            combined_path = os.path.join(
                output_dir,
                f"chart_{chart_index:03d}_material_slot_{source_slot}_albedo.exr",
            )
            aov_path = os.path.join(
                output_dir,
                f"chart_{chart_index:03d}_material_slot_{source_slot}_albedo_aov.exr",
            )
            try:
                combined = _render_pass(
                    scene, compositor, output, render_layers.outputs["Image"],
                    combined_path,
                    f"QSS Eevee Chart {chart_index:03d} Slot {source_slot} Albedo",
                )
                mask_socket = render_layers.outputs.get(AOV_NAME)
                if mask_socket is None:
                    raise RuntimeError(f"Render Layers node has no {AOV_NAME!r} output")
                mask = _render_pass(
                    scene, compositor, output, mask_socket, aov_path,
                    f"QSS Eevee Chart {chart_index:03d} Slot {source_slot} Albedo AOV",
                )
                images.extend((combined, mask))
                tagged_rgb = []
                for sy in range(int(chart["height"])):
                    for sx in range(int(chart["width"])):
                        pixel_x, pixel_y = _chart_sample_pixel(frame, sx, sy)
                        mask_rgb = _sample_image_rgb(mask, pixel_x, pixel_y)
                        if mask_rgb is None or not all(
                            math.isfinite(value) for value in mask_rgb
                        ) or mask_rgb[0] < 0.5:
                            continue
                        color_rgb = _sample_image_rgb(combined, pixel_x, pixel_y)
                        if color_rgb is not None and all(
                            math.isfinite(value) for value in color_rgb
                        ):
                            tagged_rgb.append(color_rgb)
                results.append({
                    "slot": source_slot,
                    "material_name": source_material.name if source_material else "<None>",
                    "material_info": material_info,
                    "tagged_rgb": _rgb_sample_statistics(tagged_rgb),
                    "aov_stats": _image_statistics(mask),
                    "combined_stats": _image_statistics(combined),
                    "combined_path": combined_path,
                    "aov_path": aov_path,
                })
            except Exception as exc:
                results.append({
                    "slot": source_slot,
                    "material_name": source_material.name if source_material else "<None>",
                    "error": f"{type(exc).__name__}: {exc}",
                })
    finally:
        for index, material_index in original_indices.items():
            mesh.polygons[index].material_index = material_index
        for light_obj, was_hidden in original_light_visibility:
            if light_obj.name in bpy.data.objects:
                light_obj.hide_render = was_hidden

    return {"images": images, "results": results, "disabled_map_lights": len(original_light_visibility)}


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
                "shader_details": [f"    slot {slot}: no material datablock"],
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
            "shader_details": _material_shader_diagnostic_lines(material, slot),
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


def _make_neutral_illumination_aov_material(source_material, created_materials):
    """Copy a Quake material while removing albedo from its light response.

    The copied material keeps its original render method, alpha inputs and
    transparency network. Only the diffuse Base Color is replaced with white,
    so the Eevee atlas stores illumination without destroying masked/transparent
    surface behaviour. The shared Baked preview applies Quake albedo later.
    """
    if source_material is None:
        raise RuntimeError("source material slot is empty")
    material = source_material.copy()
    material.name = f"{source_material.name}_QSS_NEUTRAL_ILLUMINATION"
    material.use_nodes = True
    tree = material.node_tree
    if tree is None:
        raise RuntimeError("source material has no node tree")
    principled = _find_surface_principled(material)
    if principled is None:
        raise RuntimeError("could not identify the active Principled BSDF")
    base_socket = principled.inputs.get("Base Color")
    if base_socket is None:
        raise RuntimeError("Principled BSDF has no Base Color socket")
    for link in list(base_socket.links):
        tree.links.remove(link)
    base_socket.default_value = (1.0, 1.0, 1.0, 1.0)
    principled.inputs["Roughness"].default_value = 1.0
    principled.inputs["Metallic"].default_value = 0.0
    for socket_name in ("Specular IOR Level", "Specular"):
        socket = principled.inputs.get(socket_name)
        if socket is not None:
            socket.default_value = 0.0
    emission = principled.inputs.get("Emission Color") or principled.inputs.get("Emission")
    if emission is not None:
        for link in list(emission.links):
            tree.links.remove(link)
        emission.default_value = (0.0, 0.0, 0.0, 1.0)
    emission_strength = principled.inputs.get("Emission Strength")
    if emission_strength is not None:
        emission_strength.default_value = 0.0

    aov = tree.nodes.new("ShaderNodeOutputAOV")
    aov.name = "QSS Neutral Receiver Target AOV"
    aov.aov_name = AOV_NAME
    aov.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    # Do not change material.surface_render_method, blend_method, Principled
    # Alpha, or links into Alpha: retain the original Quake transparency.
    tree.update_tag()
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
        tagged_stats = _tagged_luxel_rgb_statistics(
            combined, mask, frame, chart
        )

        shadowless_path = None
        shadowless_image = None
        shadowless_full_stats = None
        shadowless_tagged_stats = None
        shadow_control_supported = hasattr(test_light_data, "use_shadow")
        if shadow_control_supported:
            original_shadow_state = bool(test_light_data.use_shadow)
            try:
                test_light_data.use_shadow = False
                shadowless_path = os.path.join(
                    output_dir,
                    f"chart_{chart_index:03d}_control_diffuse_no_shadows.exr",
                )
                shadowless_image = _render_pass(
                    scene, compositor, output, render_layers.outputs["Image"],
                    shadowless_path,
                    f"QSS Eevee Chart {chart_index:03d} Known Diffuse No Shadows",
                )
                images.append(shadowless_image)
                shadowless_full_stats = _image_statistics(shadowless_image)
                shadowless_tagged_stats = _tagged_luxel_rgb_statistics(
                    shadowless_image, mask, frame, chart
                )
            finally:
                test_light_data.use_shadow = original_shadow_state

        return {
            "images": images,
            "combined_path": combined_path,
            "aov_path": aov_path,
            "combined_stats": _image_statistics(combined),
            "aov_stats": _image_statistics(mask),
            "tagged_samples": tagged_stats["tagged_samples"],
            "tagged_stats": tagged_stats,
            "shadow_control_supported": shadow_control_supported,
            "shadowless_path": shadowless_path,
            "shadowless_full_stats": shadowless_full_stats,
            "shadowless_tagged_stats": shadowless_tagged_stats,
            "test_light_type": test_light_data.type,
            "test_light_energy": float(test_light_data.energy),
            "test_light_angle_degrees": math.degrees(
                float(getattr(test_light_data, "angle", 0.0))
            ),
            "test_light_shadows_enabled_for_primary": True,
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
        material_info_by_slot = {}
        for source_slot in source_slots:
            source_material = (
                source_obj.data.materials[source_slot]
                if 0 <= source_slot < len(source_obj.data.materials)
                else None
            )
            realtime_material, material_info = _make_realtime_material_aov_copy(
                source_material, state["materials"]
            )
            material_by_slot[source_slot] = realtime_material
            material_info_by_slot[source_slot] = material_info
            mesh.materials.append(realtime_material)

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

        tagged_stats = _tagged_luxel_rgb_statistics(
            combined, mask, frame, chart
        )
        return {
            "images": images,
            "combined_path": combined_path,
            "aov_path": aov_path,
            "combined_stats": _image_statistics(combined),
            "aov_stats": _image_statistics(mask),
            "tagged_samples": tagged_stats["tagged_samples"],
            "tagged_stats": tagged_stats,
            "source_slots": source_slots,
            "material_info_by_slot": material_info_by_slot,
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

    # Snapshot all polygon slot indices BEFORE clearing the duplicate's slots.
    # Blender may clamp/reset polygon material_index values as IDMaterials are
    # removed. Reading them after mesh.materials.clear() can silently remap
    # every face to slot 0, which breaks real-map shading and target AOV masks.
    original_polygon_slots = [
        int(polygon.material_index) for polygon in mesh.polygons
    ]
    slot_face_counts = {}
    slot_target_counts = {}
    for polygon_index, source_slot in enumerate(original_polygon_slots):
        normalized_slot = (
            source_slot if 0 <= source_slot < len(source_slots) else 0
        )
        slot_face_counts[normalized_slot] = (
            slot_face_counts.get(normalized_slot, 0) + 1
        )
        if polygon_index in target_polygon_indices:
            slot_target_counts[normalized_slot] = (
                slot_target_counts.get(normalized_slot, 0) + 1
            )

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

    for polygon, original_slot in zip(mesh.polygons, original_polygon_slots):
        source_slot = (
            original_slot if 0 <= original_slot < len(variants) else 0
        )
        is_target = polygon.index in target_polygon_indices
        polygon.material_index = source_slot * 2 + (1 if is_target else 0)

    # Keep an audit trail on the disposable capture object. This lets the probe
    # prove that original BSP slots (e.g. 7/21/48) map to their correct AOV
    # variants (15/43/97), instead of merely reporting the remapped indices.
    duplicate_obj["qss_eevee_material_slot_audit"] = json.dumps({
        "source_slot_count": len(source_slots),
        "face_counts": slot_face_counts,
        "target_face_counts": slot_target_counts,
        "target_variant_by_source_slot": {
            str(slot): (slot * 2 + 1)
            for slot in sorted(slot_target_counts)
        },
        "non_target_variant_by_source_slot": {
            str(slot): (slot * 2)
            for slot in sorted(slot_face_counts)
        },
    }, sort_keys=True)



SHADOW_EXCLUSION_ATTRIBUTE = "qss_eevee_shadow_exclude"


def _make_eevee_shadow_exclusion_node_group(created_node_groups):
    """Create a Geometry Nodes modifier that removes excluded shadow faces."""
    tree = bpy.data.node_groups.new(
        "QSS Eevee Persistent Shadow Exclusion [Temporary]",
        "GeometryNodeTree",
    )
    try:
        # Blender 4.0+ exposes node-group sockets through the interface;
        # retain compatibility with the legacy socket collections as well.
        if hasattr(tree, "interface"):
            tree.interface.new_socket(
                name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry"
            )
            tree.interface.new_socket(
                name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry"
            )
        else:
            tree.inputs.new("NodeSocketGeometry", "Geometry")
            tree.outputs.new("NodeSocketGeometry", "Geometry")

        group_input = tree.nodes.new("NodeGroupInput")
        group_output = tree.nodes.new("NodeGroupOutput")
        named_attribute = tree.nodes.new("GeometryNodeInputNamedAttribute")
        named_attribute.data_type = "BOOLEAN"
        named_attribute.inputs["Name"].default_value = SHADOW_EXCLUSION_ATTRIBUTE

        delete_geometry = tree.nodes.new("GeometryNodeDeleteGeometry")
        delete_geometry.domain = "FACE"

        tree.links.new(group_input.outputs["Geometry"], delete_geometry.inputs["Geometry"])
        tree.links.new(named_attribute.outputs["Attribute"], delete_geometry.inputs["Selection"])
        tree.links.new(delete_geometry.outputs["Geometry"], group_output.inputs["Geometry"])
    except Exception:
        if tree.users == 0:
            bpy.data.node_groups.remove(tree)
        raise

    created_node_groups.append(tree)
    return tree


def _build_eevee_shadow_proxy(
    bsp_obj, capture_obj, capture_scene, created_meshes, created_node_groups,
    excluded_receiver_face_indices=(),
):
    """Build one persistent policy-filtered Eevee shadow proxy for the bake.

    Static Quake surface/model policy is evaluated once. A Geometry Nodes
    modifier deletes faces marked by a face-domain Boolean attribute, allowing
    each chart's receiver faces to be excluded without rebuilding the mesh.
    """
    source_mesh = capture_obj.data
    policy_mesh = bsp_obj.data
    if len(policy_mesh.polygons) != len(source_mesh.polygons):
        raise RuntimeError(
            "Eevee shadow proxy source and capture meshes have different face counts."
        )
    model_attribute = source_mesh.attributes.get("qss_bsp_model_id")
    if model_attribute is None or len(model_attribute.data) != len(source_mesh.polygons):
        raise RuntimeError(
            "Eevee shadow policy requires the imported qss_bsp_model_id face attribute. "
            "Re-import this BSP with the current SLOPGATE version."
        )

    try:
        model_entities = json.loads(str(bsp_obj.get("qss_inline_model_entities", "{}") or "{}"))
    except (TypeError, ValueError):
        model_entities = {}

    model_ids = [int(item.value) for item in model_attribute.data]
    surface_shadow_flags = []
    for polygon in policy_mesh.polygons:
        slot = int(polygon.material_index)
        material = policy_mesh.materials[slot] if 0 <= slot < len(policy_mesh.materials) else None
        policy = str(
            material.get("qss_surface_policy", surface_policy.POLICY_RENDER)
        ) if material else surface_policy.POLICY_RENDER
        surface_shadow_flags.append(surface_policy.policy_casts_light_shadow(policy))

    keep_mask, face_counts, policy_by_model, unmapped_ids = (
        bsp.eevee_shadow_proxy_face_mask(
            model_ids, surface_shadow_flags, model_entities, ()
        )
    )
    base_keep_mask = tuple(bool(value) for value in keep_mask)
    exclusion_mask = bake_scope.eevee_shadow_exclusion_mask(
        base_keep_mask, excluded_receiver_face_indices
    )

    # Keep source topology/attributes but restore original BSP material slots;
    # the visible capture mesh remains free to use its AOV material variants.
    proxy_mesh = source_mesh.copy()
    proxy_mesh.name = source_mesh.name + "_QSS_EEVEE_SHADOWS"
    created_meshes.append(proxy_mesh)
    proxy_mesh.materials.clear()
    for material in policy_mesh.materials:
        proxy_mesh.materials.append(material)
    original_material_indices = [int(poly.material_index) for poly in policy_mesh.polygons]
    proxy_mesh.polygons.foreach_set("material_index", original_material_indices)

    existing_attribute = proxy_mesh.attributes.get(SHADOW_EXCLUSION_ATTRIBUTE)
    if existing_attribute is not None:
        proxy_mesh.attributes.remove(existing_attribute)
    exclusion_attribute = proxy_mesh.attributes.new(
        name=SHADOW_EXCLUSION_ATTRIBUTE, type="BOOLEAN", domain="FACE"
    )
    exclusion_attribute.data.foreach_set("value", exclusion_mask)
    proxy_mesh.update()

    node_group = _make_eevee_shadow_exclusion_node_group(created_node_groups)
    proxy = bpy.data.objects.new(capture_obj.name + "_QSS_SHADOW_PROXY", proxy_mesh)
    capture_scene.collection.objects.link(proxy)
    proxy.matrix_world = capture_obj.matrix_world.copy()
    modifier = proxy.modifiers.new(
        "QSS Eevee Chart Shadow Exclusion [Temporary]", "NODES"
    )
    modifier.node_group = node_group

    # The original mesh remains camera-visible but cannot cast any shadows.
    # The proxy is invisible to the camera and contributes only approved shadows.
    capture_obj.visible_shadow = False
    proxy.visible_camera = False
    proxy.visible_shadow = True
    if hasattr(proxy, "visible_diffuse"):
        proxy.visible_diffuse = False
    if hasattr(proxy, "visible_glossy"):
        proxy.visible_glossy = False
    if hasattr(proxy, "visible_transmission"):
        proxy.visible_transmission = False

    return {
        "object": proxy,
        "mesh": proxy_mesh,
        "exclusion_attribute": exclusion_attribute,
        "base_keep_mask": base_keep_mask,
        "base_shadow_proxy_faces": face_counts["kept"],
        "world_model_faces_source": sum(1 for value in model_ids if value == 0),
        "shadow_proxy_faces": face_counts["kept"],
        "inline_faces_excluded_by_policy": face_counts["inline_model_faces_excluded"],
        "receiver_faces_excluded": 0,
        "surface_policy_faces_excluded": face_counts["surface_policy_faces_excluded"],
        "inline_model_policies": policy_by_model,
        "unmapped_inline_model_ids": sorted(unmapped_ids),
        "shadow_proxy_model_ids": sorted(
            model_id for model_id in set(model_ids)
            if model_id == 0 or policy_by_model.get(model_id) == "all"
        ),
        "method": "GEOMETRY_NODES_PERSISTENT",
    }


def _update_eevee_shadow_proxy(proxy_report, excluded_receiver_face_indices):
    """Update chart receiver exclusions on the persistent shadow proxy."""
    if not proxy_report:
        raise RuntimeError("The persistent Eevee shadow proxy is not initialized.")
    exclusion_mask = bake_scope.eevee_shadow_exclusion_mask(
        proxy_report["base_keep_mask"], excluded_receiver_face_indices
    )
    attribute = proxy_report["exclusion_attribute"]
    if len(attribute.data) != len(exclusion_mask):
        raise RuntimeError("Eevee shadow exclusion attribute has a stale face count.")
    attribute.data.foreach_set("value", exclusion_mask)

    proxy_mesh = proxy_report["mesh"]
    proxy_mesh.update()
    proxy_report["object"].update_tag(refresh={"DATA"})

    excluded_indices = {
        int(index) for index in excluded_receiver_face_indices
        if 0 <= int(index) < len(exclusion_mask)
    }
    receiver_shadow_faces = sum(
        1 for index in excluded_indices if proxy_report["base_keep_mask"][index]
    )
    proxy_report["receiver_faces_excluded"] = len(excluded_indices)
    proxy_report["shadow_proxy_faces"] = (
        int(proxy_report["base_shadow_proxy_faces"]) - receiver_shadow_faces
    )


def _clone_map_to_capture_scene(
    source_scene, active_objects, bsp_obj, target_polygon_indices, *,
    build_shadow_proxy=True,
):
    capture_scene = bpy.data.scenes.new("QSS Eevee Chart Capture [Temporary]")
    cloned_objects = {}
    created_meshes = []
    created_materials = []
    created_lights = []
    created_cameras = []
    created_curves = []
    created_worlds = []
    created_node_groups = []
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

        shadow_policy_report = None
        if build_shadow_proxy:
            shadow_policy_report = _build_eevee_shadow_proxy(
                bsp_obj,
                cloned_objects[bsp_obj],
                capture_scene,
                created_meshes,
                created_node_groups,
                excluded_receiver_face_indices=target_polygon_indices,
            )

        return {
            "scene": capture_scene,
            "cloned_objects": cloned_objects,
            "meshes": created_meshes,
            "materials": created_materials,
            "lights": created_lights,
            "cameras": created_cameras,
            "curves": created_curves,
            "worlds": created_worlds,
            "node_groups": created_node_groups,
            "compositor": compositor_tree,
            "shadow_policy": shadow_policy_report,
            "shadow_proxy": (
                shadow_policy_report.get("object")
                if shadow_policy_report else None
            ),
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
            "node_groups": created_node_groups,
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


def _make_receiver_coverage_output(tree, render_layers):
    """Pack receiver AOV red into the Combined image's straight alpha.

    Separate Color extracts the original Combined RGB and receiver coverage.
    Combine Color then forwards R, G and B unchanged while using receiver
    coverage as Alpha. This avoids Blender 5.x's dynamic Set Alpha Type menu
    socket and does not premultiply HDR Combined RGB before normalization.
    """
    coverage_socket = render_layers.outputs.get(AOV_NAME)
    if coverage_socket is None:
        raise RuntimeError(f"Eevee did not expose the {AOV_NAME!r} receiver AOV.")

    rgb_separate = tree.nodes.new("CompositorNodeSeparateColor")
    rgb_separate.mode = "RGB"
    coverage_separate = tree.nodes.new("CompositorNodeSeparateColor")
    coverage_separate.mode = "RGB"
    combine = tree.nodes.new("CompositorNodeCombineColor")
    combine.mode = "RGB"

    tree.links.new(render_layers.outputs["Image"], rgb_separate.inputs["Image"])
    tree.links.new(coverage_socket, coverage_separate.inputs["Image"])
    for channel in ("Red", "Green", "Blue"):
        tree.links.new(rgb_separate.outputs[channel], combine.inputs[channel])
    tree.links.new(
        coverage_separate.outputs["Red"], combine.inputs["Alpha"]
    )
    return combine.outputs["Image"]


def _read_image_pixel_buffer(image):
    """Bulk-copy an image's packed pixels once instead of reading RNA per luxel."""
    width, height = int(image.size[0]), int(image.size[1])
    channels = int(image.channels)
    if width <= 0 or height <= 0 or channels < 4:
        raise RuntimeError(
            f"Expected an RGBA Eevee capture image, received {width}x{height} "
            f"with {channels} channels."
        )
    pixels = array.array("f", [0.0]) * (width * height * channels)
    image.pixels.foreach_get(pixels)
    return pixels, width, height, channels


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


def _render_pass(
    scene, compositor, output, source_socket, output_path, image_name, *,
    stage_timings=None,
):
    render_started = time.perf_counter()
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
    if stage_timings is not None:
        stage_timings["render_and_write_seconds"] += time.perf_counter() - render_started

    load_started = time.perf_counter()
    image = _capture_image(output_path, image_name)
    if stage_timings is not None:
        stage_timings["exr_load_seconds"] += time.perf_counter() - load_started
    return image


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




def _format_rgb_diagnostic(rgb):
    if rgb is None:
        return "OUT_OF_BOUNDS"
    return "(" + ", ".join(
        "non-finite" if not math.isfinite(float(value)) else f"{float(value):.7g}"
        for value in rgb
    ) + ")"


def _write_receiver_capture_failure_report(
    obj, chart, chart_index, frame, missing_details, *,
    expected_samples, captured_samples, combined, mask=None, output_dir,
    visibility_image=None, visibility_aov=None, visibility_error=None,
):
    """Persist per-luxel diagnostics for a failed Eevee chart without touching the atlas."""
    layout = frame["layout"]
    report_lines = [
        "SLOPGATE Eevee Bake Receiver-Coverage Failure",
        f"Blender: {bpy.app.version_string}",
        "Production atlas: NOT MODIFIED",
        f"Source BSP: {str(obj.get('qss_source_path', '') or '<unknown>')}",
        f"Chart: {chart_index}; model={chart.get('model_id')}; faces={chart.get('face_ids', [])}",
        f"Chart grid: {chart.get('width')} x {chart.get('height')}",
        f"Capture raster: {int(combined.size[0])} x {int(combined.size[1])}",
        f"Layout: guard={layout.get('guard_pixels')}; spacing={layout.get('sample_spacing')}; "
        f"pixel_size={frame.get('pixel_size')}; ortho={frame.get('orthographic_width')} x "
        f"{frame.get('orthographic_height')}",
        f"Receiver samples: captured={captured_samples}; expected={expected_samples}; "
        f"missing={len(missing_details)}",
        f"Combined + receiver coverage alpha EXR: {os.path.join(output_dir, f'chart_{chart_index:04d}_bake.exr')}",
    ]
    if visibility_image is not None:
        report_lines.append(
            f"Visibility EXR: {os.path.join(output_dir, f'chart_{chart_index:04d}_failure_visibility.exr')}"
        )
    if visibility_aov is not None:
        report_lines.append(
            f"Visibility AOV EXR: {os.path.join(output_dir, f'chart_{chart_index:04d}_failure_visibility_aov.exr')}"
        )
    if visibility_error:
        report_lines.append(f"Visibility diagnostic failed: {visibility_error}")
    report_lines.extend(("", "Failed receiver luxels (all entries below were geometry-valid):"))
    for item in missing_details:
        pixel = item["pixel"]
        report_lines.append(
            f"  chart=({item['sx']},{item['sy']}) pixel=({pixel[0]:.4f},{pixel[1]:.4f}) "
            f"nearest=({item['pixel_index'][0]},{item['pixel_index'][1]}) "
            f"edge_distance_px={item['edge_distance_px']:.6g} reason={','.join(item['reasons'])}"
        )
        report_lines.append(
            f"    receiver_AOV={_format_rgb_diagnostic(item['mask_rgb'])}; "
            f"Combined={_format_rgb_diagnostic(item['combined_rgb'])}; "
            f"visibility_AOV={_format_rgb_diagnostic(item.get('visibility_aov_rgb'))}; "
            f"visibility={_format_rgb_diagnostic(item.get('visibility_rgb'))}"
        )
    report_lines.extend((
        "",
        "Interpretation guide:",
        "- visibility_AOV tagged, receiver_AOV missing: investigate the normal material/AOV path.",
        "- visibility_AOV and receiver_AOV both missing: inspect geometry/raster edge coverage and pixel-centre mapping.",
        "- both AOVs tagged but Combined unavailable/non-finite: inspect render output sampling and non-finite colour handling.",
        "The report is diagnostic only. Missing receiver luxels are still rejected; no samples are fabricated.",
    ))
    name = "QSS Eevee Bake Failure Diagnostics"
    text = bpy.data.texts.get(name)
    if text is None:
        text = bpy.data.texts.new(name)
    else:
        text.clear()
    text.write("\n".join(report_lines) + "\n")
    return name


def _tagged_luxel_rgb_statistics(image, mask, frame, chart):
    """Measure RGB/luminance only at chart luxels tagged by the target AOV."""
    rgb_values = []
    luminances = []
    nonfinite = 0
    out_of_bounds = 0
    for sy in range(int(chart["height"])):
        for sx in range(int(chart["width"])):
            pixel_x, pixel_y = _chart_sample_pixel(frame, sx, sy)
            mask_rgb = _sample_image_rgb(mask, pixel_x, pixel_y)
            sample_rgb = _sample_image_rgb(image, pixel_x, pixel_y)
            if mask_rgb is None or sample_rgb is None:
                out_of_bounds += 1
                continue
            if not all(math.isfinite(value) for value in (*mask_rgb, *sample_rgb)):
                nonfinite += 1
                continue
            if mask_rgb[0] < 0.5:
                continue
            rgb_values.extend(sample_rgb)
            luminances.append(
                0.2126 * sample_rgb[0]
                + 0.7152 * sample_rgb[1]
                + 0.0722 * sample_rgb[2]
            )

    return {
        "tagged_samples": len(luminances),
        "nonfinite_samples": nonfinite,
        "out_of_bounds_samples": out_of_bounds,
        "min_rgb": min(rgb_values) if rgb_values else 0.0,
        "mean_rgb": sum(rgb_values) / len(rgb_values) if rgb_values else 0.0,
        "max_rgb": max(rgb_values) if rgb_values else 0.0,
        "min_luminance": min(luminances) if luminances else 0.0,
        "mean_luminance": sum(luminances) / len(luminances) if luminances else 0.0,
        "max_luminance": max(luminances) if luminances else 0.0,
    }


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
    camera_obj = state.get("camera_object")
    if camera_obj is None or camera_obj.name not in bpy.data.objects:
        camera_data = bpy.data.cameras.new("QSS Eevee Chart Camera [Temporary]")
        state.setdefault("cameras", []).append(camera_data)
        camera_obj = bpy.data.objects.new(
            "QSS Eevee Chart Camera [Temporary]", camera_data
        )
        scene.collection.objects.link(camera_obj)
        state["camera_object"] = camera_obj
    camera_data = camera_obj.data
    camera_data.type = "ORTHO"
    camera_data.sensor_fit = "HORIZONTAL"
    camera_data.ortho_scale = frame["orthographic_width"]
    camera_data.clip_end = max(10000.0, float(frame["camera_offset"]) * 4.0)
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
        ("node_groups", state.get("node_groups", ())),
    ):
        datablocks = getattr(bpy.data, collection_name)
        for datablock in values:
            if datablock is not None and datablock.users == 0:
                datablocks.remove(datablock)




def _make_camera_hidden_material(created_materials):
    """Make non-receiver BSP faces camera-transparent in the disposable bake scene."""
    material = bpy.data.materials.new("QSS Eevee Bake Camera-Hidden [Temporary]")
    material.use_nodes = True
    nodes = material.node_tree.nodes
    nodes.clear()
    transparent = nodes.new("ShaderNodeBsdfTransparent")
    output = nodes.new("ShaderNodeOutputMaterial")
    material.node_tree.links.new(transparent.outputs["BSDF"], output.inputs["Surface"])
    try:
        material.surface_render_method = "BLENDED"
    except (AttributeError, TypeError, ValueError):
        try:
            material.blend_method = "BLEND"
        except (AttributeError, TypeError, ValueError):
            pass
    created_materials.append(material)
    return material


def bake_world_charts(context, obj, *, target_face_indices=None, sample_spacing=16.0,
                      guard_pixels=2, render_samples=64, progress=None):
    """Capture all supported receiver charts with Eevee and return an uncommitted atlas.

    Only the current chart is camera-visible; the policy-filtered shadow proxy
    remains shadow-visible. All rendering happens in disposable scenes. The
    returned pixel buffer is not written to the production image by this module.
    """
    if obj is None or obj.type != "MESH" or obj.get("qss_object_role") != "quake_bsp29":
        raise RuntimeError("Select the imported SLOPGATE BSP mesh before baking.")
    image = bpy.data.images.get(obj.get("qss_lightmap_image_name", ""))
    if image is None:
        raise RuntimeError("The active map lightmap atlas is missing.")
    mesh = obj.data
    has_data = mesh.attributes.get("qss_lm_has_data")
    world_chart = mesh.attributes.get("qss_lm_world_chart")
    if (has_data is None or world_chart is None
            or len(has_data.data) != len(mesh.polygons)
            or len(world_chart.data) != len(mesh.polygons)):
        raise RuntimeError("Current lightmap receiver/chart metadata is missing; re-import the BSP.")

    receiver_faces = {
        index for index, polygon in enumerate(mesh.polygons)
        if bool(has_data.data[index].value)
    }
    requested = (
        set(int(index) for index in target_face_indices)
        if target_face_indices is not None else None
    )
    scope_receivers = (
        receiver_faces if requested is None else receiver_faces.intersection(requested)
    )
    unsupported = [
        index for index in scope_receivers
        if not bool(world_chart.data[index].value)
    ]
    if unsupported:
        raise RuntimeError(
            f"Eevee's first bake backend currently supports world-aligned BSP charts only; "
            f"{len(unsupported)} receiver faces in this bake scope use another projection. "
            "No atlas pixels were changed."
        )

    charts = collect_world_charts(obj)
    if requested is not None:
        charts = [chart for chart in charts if requested.intersection(chart["polygon_indices"])]
        if not charts:
            raise RuntimeError("The selected bake scope contains no supported world-aligned lightmap charts.")
    chart_faces = {index for chart in charts for index in chart["polygon_indices"]}
    required_faces = receiver_faces if requested is None else scope_receivers
    missing_faces = required_faces - chart_faces
    if missing_faces:
        raise RuntimeError(
            f"Eevee chart metadata does not cover {len(missing_faces)} receiver faces in this bake scope. "
            "No atlas pixels were changed."
        )

    objects = _active_map_objects(obj)
    if obj not in objects:
        raise RuntimeError("The BSP mesh is not inside its own active SLOPGATE map collection.")
    light_objects = [
        item for item in objects
        if item.type == "LIGHT" and item.get("qss_light_role") in {
            "quake_entity_light", "quake_world_sunlight"
        }
    ]
    if not light_objects:
        raise RuntimeError("No imported Quake lights are available for the Eevee bake.")

    width, height = int(image.size[0]), int(image.size[1])
    atlas = __import__("array").array("f", [0.0]) * (width * height * 4)
    if target_face_indices is not None:
        image.pixels.foreach_get(atlas)
    else:
        for offset in range(3, len(atlas), 4):
            atlas[offset] = 1.0

    resolution = max(1, width // max(1, int(obj.get("qss_lightmap_atlas_size", width))))
    pixels_per_luxel = max(1, int(obj.get("qss_lightmap_scale", 1)))
    gutter = max(0, int(obj.get("qss_lightmap_gutter", 0)))
    block = pixels_per_luxel * resolution
    if block <= 0:
        raise RuntimeError("The lightmap atlas has an invalid luxel pixel scale.")

    output_dir = tempfile.mkdtemp(prefix="qss_eevee_lightmap_bake_")
    captured = 0
    coverage_corrected_luxels = 0
    expected = 0
    stage_timings = {
        "chart_frame_seconds": 0.0,
        "scene_clone_and_compositor_seconds": 0.0,
        "shadow_proxy_seconds": 0.0,
        "shadow_proxy_build_seconds": 0.0,
        "shadow_proxy_update_seconds": 0.0,
        "chart_setup_seconds": 0.0,
        "render_and_write_seconds": 0.0,
        "exr_load_seconds": 0.0,
        "pixel_readback_seconds": 0.0,
        "sample_validation_and_atlas_seconds": 0.0,
        "cleanup_seconds": 0.0,
    }
    start = time.perf_counter()
    if progress is not None:
        progress.update(
            stage="capture_scene_setup",
            output_dir=output_dir,
            chart_count=len(charts),
            charts_completed=0,
            chart_index=0,
            captured_samples=0,
            expected_samples=0,
            stage_timings=stage_timings,
        )
    persistent_setup_started = time.perf_counter()
    state = _clone_map_to_capture_scene(
        context.scene, objects, obj, set(), build_shadow_proxy=False
    )
    scene = state["scene"]
    capture_obj = state["cloned_objects"][obj]
    capture_mesh = capture_obj.data
    capture_obj.visible_shadow = False
    camera_hidden = _make_camera_hidden_material(state["materials"])
    source_materials_by_slot = list(capture_mesh.materials)
    receiver_materials_by_slot = {}
    view_layer = scene.view_layers[0]
    aov = view_layer.aovs.add()
    aov.name = AOV_NAME
    aov.type = "COLOR"
    compositor, render_layers, output = _make_compositor(scene, view_layer)
    state["compositor"] = compositor
    coverage_socket = _make_receiver_coverage_output(compositor, render_layers)
    stage_timings["scene_clone_and_compositor_seconds"] += (
        time.perf_counter() - persistent_setup_started
    )
    if progress is not None:
        progress.update(stage="chart_frame", stage_timings=stage_timings)

    try:
        if progress is not None:
            progress.update(stage="shadow_proxy_build", stage_timings=stage_timings)
        proxy_build_started = time.perf_counter()
        proxy_report = _build_eevee_shadow_proxy(
            obj, capture_obj, scene, state["meshes"], state["node_groups"],
            excluded_receiver_face_indices=(),
        )
        state["shadow_policy"] = proxy_report
        state["shadow_proxy"] = proxy_report["object"]
        proxy_build_elapsed = time.perf_counter() - proxy_build_started
        stage_timings["shadow_proxy_build_seconds"] += proxy_build_elapsed
        stage_timings["shadow_proxy_seconds"] += proxy_build_elapsed
        for chart_index, chart in enumerate(charts, start=1):
            if progress is not None:
                progress.update(
                    stage="chart_frame",
                    chart_index=chart_index,
                    charts_completed=chart_index - 1,
                    captured_samples=captured,
                    expected_samples=expected,
                    stage_timings=stage_timings,
                )
            frame_started = time.perf_counter()
            frame = _make_chart_frame(
                obj, chart, sample_spacing=sample_spacing, guard_pixels=guard_pixels
            )
            stage_timings["chart_frame_seconds"] += time.perf_counter() - frame_started
            if progress is not None:
                progress.update(stage="shadow_proxy_update", stage_timings=stage_timings)

            images = []
            try:
                chart_setup_started = time.perf_counter()
                proxy_update_started = time.perf_counter()
                _update_eevee_shadow_proxy(
                    state["shadow_policy"], chart["polygon_indices"]
                )
                proxy_update_elapsed = time.perf_counter() - proxy_update_started
                stage_timings["shadow_proxy_update_seconds"] += proxy_update_elapsed
                stage_timings["shadow_proxy_seconds"] += proxy_update_elapsed
                if progress is not None:
                    progress.update(stage="chart_material_setup", stage_timings=stage_timings)

                # Preserve the same face-specific shadow policy, but reuse the
                # copied map scene, lamps, AOV materials, camera and compositor.
                for light_obj in scene.objects:
                    if light_obj.type == "LIGHT":
                        light_obj.hide_render = False
                _configure_capture_scene(scene, frame, output_dir, chart_index)
                try:
                    scene.render.engine = "BLENDER_EEVEE_NEXT"
                except (TypeError, ValueError):
                    scene.render.engine = "BLENDER_EEVEE"
                eevee_settings = getattr(scene, "eevee", None)
                if eevee_settings is not None and hasattr(eevee_settings, "taa_render_samples"):
                    eevee_settings.taa_render_samples = max(16, int(render_samples))
                _setup_camera(scene, frame, state)

                # Capture illumination independently of the Quake base texture.
                # The shared Baked preview multiplies albedo by the resulting
                # lightmap exactly once. Non-target faces stay camera-transparent;
                # the separate proxy remains the sole source of Quake-policy shadows.
                target_indices = set(chart["polygon_indices"])
                capture_mesh.materials.clear()
                capture_mesh.materials.append(camera_hidden)
                slot_to_material_index = {}
                for polygon_index, source_polygon in enumerate(mesh.polygons):
                    if polygon_index in target_indices:
                        source_slot = int(source_polygon.material_index)
                        source_material = (
                            source_materials_by_slot[source_slot]
                            if 0 <= source_slot < len(source_materials_by_slot)
                            else None
                        )
                        if source_material is None:
                            raise RuntimeError(
                                f"Receiver face {polygon_index} has no source material."
                            )
                        if source_slot not in receiver_materials_by_slot:
                            receiver_materials_by_slot[source_slot] = (
                                _make_neutral_illumination_aov_material(
                                    source_material, state["materials"]
                                )
                            )
                        if source_slot not in slot_to_material_index:
                            capture_mesh.materials.append(
                                receiver_materials_by_slot[source_slot]
                            )
                            slot_to_material_index[source_slot] = (
                                len(capture_mesh.materials) - 1
                            )
                        capture_mesh.polygons[polygon_index].material_index = (
                            slot_to_material_index[source_slot]
                        )
                    else:
                        capture_mesh.polygons[polygon_index].material_index = 0

                stage_timings["chart_setup_seconds"] += (
                    time.perf_counter() - chart_setup_started
                )
                if progress is not None:
                    progress.update(stage="render_and_write", stage_timings=stage_timings)

                combined_path = os.path.join(output_dir, f"chart_{chart_index:04d}_bake.exr")
                combined = _render_pass(
                    scene, compositor, output, coverage_socket,
                    combined_path, f"QSS Eevee Bake Chart {chart_index:04d}",
                    stage_timings=stage_timings,
                )
                images.append(combined)
                if progress is not None:
                    progress.update(stage="pixel_readback", stage_timings=stage_timings)
    
                readback_started = time.perf_counter()
                capture_pixels, capture_width, capture_height, capture_channels = (
                    _read_image_pixel_buffer(combined)
                )
                stage_timings["pixel_readback_seconds"] += (
                    time.perf_counter() - readback_started
                )
                if progress is not None:
                    progress.update(stage="sample_validation_and_atlas", stage_timings=stage_timings)
    
                projected_polygons = _project_chart_receiver_polygons(capture_obj, chart, frame)
                valid_samples = _chart_geometry_valid_sample_mask(
                    capture_obj, chart, frame, projected_polygons=projected_polygons
                )
                expected += len(valid_samples)
                sample_started = time.perf_counter()
                missing_samples = []
                missing_details = []
                for sy in range(int(chart["height"])):
                    for sx in range(int(chart["width"])):
                        if (sx, sy) not in valid_samples:
                            continue
                        pixel_x, pixel_y = _chart_sample_pixel(frame, sx, sy)
                        pixel_index = (int(round(pixel_x)), int(round(pixel_y)))
                        sample = bake_scope.sample_rgb_alpha_from_buffer(
                            capture_pixels, capture_width, capture_height,
                            capture_channels, pixel_x, pixel_y,
                        )
                        rgb, coverage = sample if sample is not None else (None, None)
                        # The receiver AOV is authored as a constant grayscale
                        # value. Its red channel is packed into straight EXR alpha;
                        # Replace Alpha preserves the original, unpremultiplied RGB.
                        mask_rgb = (
                            (coverage, coverage, coverage)
                            if coverage is not None else None
                        )
                        reasons = []
                        if mask_rgb is None:
                            reasons.append("receiver_coverage_missing_or_out_of_bounds")
                        elif not math.isfinite(coverage):
                            reasons.append("receiver_AOV_non_finite")
                        elif coverage < bake_scope.MIN_RGB_COVERAGE:
                            reasons.append("receiver_AOV_below_min_coverage")
                        elif coverage > 1.001:
                            reasons.append("receiver_AOV_above_unit_coverage")
                        if rgb is None:
                            reasons.append("Combined_out_of_bounds")
                        elif not all(math.isfinite(value) for value in rgb):
                            reasons.append("Combined_non_finite")
                        if not reasons:
                            try:
                                # Combined RGB is unchanged by REPLACE_ALPHA. Remove
                                # the measured raster coverage before inserting the
                                # exact geometry-valid Quake luxel.
                                rgb = bake_scope.normalize_coverage_rgb(rgb, coverage)
                            except ValueError:
                                reasons.append("receiver_coverage_invalid")
                        if reasons:
                            missing_samples.append((sx, sy))
                            edge_distance = min(
                                (
                                    lightmap_export.point_to_polygon_edge_distance_2d(
                                        (pixel_x, pixel_y), polygon
                                    )
                                    for polygon in projected_polygons
                                ),
                                default=float("inf"),
                            )
                            missing_details.append({
                                "sx": sx,
                                "sy": sy,
                                "pixel": (pixel_x, pixel_y),
                                "pixel_index": pixel_index,
                                "mask_rgb": mask_rgb,
                                "combined_rgb": rgb,
                                "edge_distance_px": edge_distance,
                                "reasons": reasons,
                            })
                            continue
                        # atlas_x/y and gutter are base-atlas pixels; the
                        # per-luxel block is independently scaled by the working
                        # resolution and imported lightmap pixel density.
                        atlas_x = (int(chart["atlas_x"]) + gutter) * resolution + sx * block
                        atlas_top = (int(chart["atlas_y"]) + gutter) * resolution + sy * block
                        if (atlas_x < 0 or atlas_x + block > width
                                or atlas_top < 0 or atlas_top + block > height):
                            raise RuntimeError(
                                f"Chart {chart_index} sample ({sx}, {sy}) lies outside the working atlas."
                            )
                        bottom = height - atlas_top - block
                        for py in range(bottom, bottom + block):
                            for px in range(atlas_x, atlas_x + block):
                                offset = (py * width + px) * 4
                                atlas[offset] = rgb[0]
                                atlas[offset + 1] = rgb[1]
                                atlas[offset + 2] = rgb[2]
                                atlas[offset + 3] = 1.0
                        captured += 1
                        if mask_rgb[0] < 1.0 - 1e-6:
                            coverage_corrected_luxels += 1
                stage_timings["sample_validation_and_atlas_seconds"] += (
                    time.perf_counter() - sample_started
                )
                if progress is not None:
                    progress.update(
                        stage="failure_visibility_diagnostics" if missing_samples else "chart_cleanup",
                        captured_samples=captured,
                        expected_samples=expected,
                        coverage_corrected_luxels=coverage_corrected_luxels,
                        stage_timings=stage_timings,
                    )
                if missing_samples:
                    visibility_image = None
                    visibility_aov = None
                    visibility_error = None
                    if progress is not None:
                        progress.update(stage="failure_visibility_diagnostics", stage_timings=stage_timings)
                    try:
                        (
                            visibility_image, _visibility_path,
                            visibility_aov, _visibility_aov_path,
                        ) = _render_target_emission_diagnostic(
                            scene, capture_obj, chart, frame, compositor, render_layers,
                            output, output_dir, chart_index, state["materials"],
                        )
                        images.extend((visibility_image, visibility_aov))
                        for item in missing_details:
                            pixel_x, pixel_y = item["pixel"]
                            item["visibility_rgb"] = _sample_image_rgb(
                                visibility_image, pixel_x, pixel_y
                            )
                            item["visibility_aov_rgb"] = _sample_image_rgb(
                                visibility_aov, pixel_x, pixel_y
                            )
                    except Exception as diagnostic_exc:
                        visibility_error = f"{type(diagnostic_exc).__name__}: {diagnostic_exc}"
    
                    report_name = _write_receiver_capture_failure_report(
                        obj, chart, chart_index, frame, missing_details,
                        expected_samples=len(valid_samples),
                        captured_samples=len(valid_samples) - len(missing_samples),
                        combined=combined, output_dir=output_dir,
                        visibility_image=visibility_image,
                        visibility_aov=visibility_aov,
                        visibility_error=visibility_error,
                    )
                    preview = ", ".join(str(item) for item in missing_samples[:8])
                    raise RuntimeError(
                        f"Eevee could not capture {len(missing_samples)} receiver luxels in chart "
                        f"{chart_index} (first: {preview}). The production atlas was not modified. "
                        f"Details: Blender Text '{report_name}'."
                    )
            finally:
                if progress is not None:
                    progress.update(stage="chart_cleanup", stage_timings=stage_timings)
                cleanup_started = time.perf_counter()
                for image_data in images:
                    _remove_image(image_data)
                stage_timings["cleanup_seconds"] += (
                    time.perf_counter() - cleanup_started
                )
            if progress is not None:
                progress.update(
                    stage="chart_completed",
                    charts_completed=chart_index,
                    chart_index=chart_index,
                    captured_samples=captured,
                    expected_samples=expected,
                    coverage_corrected_luxels=coverage_corrected_luxels,
                    stage_timings=stage_timings,
                )
    finally:
        cleanup_started = time.perf_counter()
        if progress is not None:
            progress.update(stage="capture_scene_cleanup", stage_timings=stage_timings)
        cleanup_capture_scene(state)
        stage_timings["cleanup_seconds"] += time.perf_counter() - cleanup_started
        if progress is not None:
            progress.update(
                stage="final_coverage_validation",
                captured_samples=captured,
                expected_samples=expected,
                stage_timings=stage_timings,
            )

    if captured != expected or expected <= 0:
        raise RuntimeError(
            f"Eevee bake coverage validation failed ({captured}/{expected} receiver luxels)."
        )
    if progress is not None:
        progress.update(
            status="CAPTURE_COMPLETE",
            stage="backend_capture_complete",
            charts_completed=len(charts),
            chart_index=len(charts),
            captured_samples=captured,
            expected_samples=expected,
            coverage_corrected_luxels=coverage_corrected_luxels,
            stage_timings=stage_timings,
        )
    return {
        "pixels": atlas,
        "width": width,
        "height": height,
        "receiver_faces": sorted(chart_faces),
        "captured_luxels": captured,
        "expected_luxels": expected,
        "coverage_corrected_luxels": coverage_corrected_luxels,
        "charts": len(charts),
        "duration": max(0.0, time.perf_counter() - start),
        "stage_timings": {
            name: round(seconds, 6)
            for name, seconds in stage_timings.items()
        },
        "output_dir": output_dir,
    }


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
        f"Current SLOPGATE preview mode: {str(obj.get('qss_preview_mode', 'source'))}",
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
            try:
                material_slot_audit = json.loads(
                    str(capture_obj.get("qss_eevee_material_slot_audit", "{}"))
                )
            except (TypeError, ValueError):
                material_slot_audit = {}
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
            (
                visibility_image,
                visibility_path,
                visibility_aov,
                visibility_aov_path,
            ) = _render_target_emission_diagnostic(
                scene, capture_obj, chart, frame, compositor, render_layers,
                output, output_dir, chart_index, state["materials"]
            )
            loaded_images.extend((visibility_image, visibility_aov))
            visibility_stats = _image_statistics(visibility_image)
            visibility_tagged_stats = _tagged_luxel_rgb_statistics(
                visibility_image, visibility_aov, frame, chart
            )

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

            # Replace scene lighting with direct, unlit Base Color evaluation
            # one source material at a time. This preserves the source texture/
            # procedural input network while bypassing Principled lighting.
            albedo_diagnostics = _render_material_albedo_diagnostics(
                scene, obj, capture_obj, chart, frame, compositor,
                render_layers, output, output_dir, chart_index, state
            )
            loaded_images.extend(albedo_diagnostics["images"])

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
                f"  Eevee shadow proxy faces: {state.get('shadow_policy', {}).get('shadow_proxy_faces', 0)}",
                f"  Inline-model faces excluded by ericw policy: {state.get('shadow_policy', {}).get('inline_faces_excluded_by_policy', 0)}",
                f"  Receiver chart faces excluded from their own shadow proxy: {state.get('shadow_policy', {}).get('receiver_faces_excluded', 0)}",
                f"  Surface-policy faces excluded from shadows: {state.get('shadow_policy', {}).get('surface_policy_faces_excluded', 0)}",
                f"  Shadow-casting BSP model IDs: {state.get('shadow_policy', {}).get('shadow_proxy_model_ids', [])}",
                f"  Unmapped inline BSP model IDs (excluded): {state.get('shadow_policy', {}).get('unmapped_inline_model_ids', [])}",
                f"  Capture scene mesh count: {sum(1 for item in scene.objects if item.type == 'MESH')}; map light count: {source_map_light_count}",
                f"  Capture lights enabled for render after control cleanup: {sum(1 for item in scene.objects if item.type == 'LIGHT' and not item.hide_render)}",
                "  Imported map light energy diagnostics:",
                *[
                    f"    {light_type}: count={entry['count']}; enabled={entry['enabled']}; zero-energy={entry['zero_energy']}; energy min/mean/max={entry['energy_min']:.6g}/{entry['energy_mean']:.6g}/{entry['energy_max']:.6g}"
                    for light_type, entry in map_light_diagnostics.items()
                ],
                f"  Receiver polygon coverage: {len(geometry_valid_samples)}/{int(chart['width']) * int(chart['height'])} chart grid centres lie inside target polygons",
                f"  Empty chart rectangle positions: {int(chart['width']) * int(chart['height']) - len(geometry_valid_samples)}",
                f"  Projected geometry-valid centres not tagged by full-scene AOV: {max(0, len(geometry_valid_samples) - tagged)}",
                "  Original target material slots:",
                *[
                    f"    slot {item['slot']}: name={item['name']!r}; texture={item['texture']!r}; policy={item['policy']}; render={item['render_method']}; nodes={item['node_count']}; Surface={item['surface']}"
                    for item in source_material_diagnostics
                ],
                "  Original material shader inputs and texture links:",
                *[
                    line
                    for item in source_material_diagnostics
                    for line in item["shader_details"]
                ],
                f"  Known diffuse control material: opaque Principled; base=(0.65,0.65,0.65); roughness=1.0; Metallic=0.0; AOV={AOV_NAME}=white",
                f"  Known diffuse test light: {known_diffuse['test_light_type']}; energy={known_diffuse['test_light_energy']:.3f}; angle={known_diffuse['test_light_angle_degrees']:.3f} degrees",
                f"  Map lights disabled during known diffuse control: {known_diffuse['disabled_map_lights']}",
                f"  Known diffuse Combined RGB min/mean/max: {known_diffuse['combined_stats']['min_rgb']:.6g} / {known_diffuse['combined_stats']['mean_rgb']:.6g} / {known_diffuse['combined_stats']['max_rgb']:.6g}",
                f"  Known diffuse AOV RGB min/mean/max: {known_diffuse['aov_stats']['min_rgb']:.6g} / {known_diffuse['aov_stats']['mean_rgb']:.6g} / {known_diffuse['aov_stats']['max_rgb']:.6g}",
                f"  Known diffuse target luxel centres tagged: {known_diffuse['tagged_samples']}/{int(chart['width']) * int(chart['height'])}",
                f"  Known diffuse tagged / geometry-valid centres: {known_diffuse['tagged_samples']}/{len(geometry_valid_samples)}",
                f"  Known diffuse tagged-centre RGB min/mean/max: {known_diffuse['tagged_stats']['min_rgb']:.6g} / {known_diffuse['tagged_stats']['mean_rgb']:.6g} / {known_diffuse['tagged_stats']['max_rgb']:.6g}",
                f"  Known diffuse tagged-centre luminance min/mean/max: {known_diffuse['tagged_stats']['min_luminance']:.6g} / {known_diffuse['tagged_stats']['mean_luminance']:.6g} / {known_diffuse['tagged_stats']['max_luminance']:.6g}",
                f"  Known diffuse shadow toggle supported: {known_diffuse['shadow_control_supported']}; primary Sun shadows enabled=True",
                *(
                    [
                        f"  Known diffuse no-shadow Combined RGB min/mean/max: {known_diffuse['shadowless_full_stats']['min_rgb']:.6g} / {known_diffuse['shadowless_full_stats']['mean_rgb']:.6g} / {known_diffuse['shadowless_full_stats']['max_rgb']:.6g}",
                        f"  Known diffuse no-shadow tagged-centre luminance min/mean/max: {known_diffuse['shadowless_tagged_stats']['min_luminance']:.6g} / {known_diffuse['shadowless_tagged_stats']['mean_luminance']:.6g} / {known_diffuse['shadowless_tagged_stats']['max_luminance']:.6g}",
                        f"  Known diffuse no-shadow Combined EXR: {known_diffuse['shadowless_path']}",
                    ]
                    if known_diffuse['shadow_control_supported']
                    else ["  Known diffuse no-shadow control unavailable: Light.use_shadow is not exposed."]
                ),
                f"  Known diffuse Combined EXR: {known_diffuse['combined_path']}",
                f"  Known diffuse AOV EXR: {known_diffuse['aov_path']}",
                f"  Imported materials under known Sun (forced live/diffuse state): source slots={imported_material_control['source_slots']}; test light energy={imported_material_control['test_light_energy']:.3f}; map lights disabled={imported_material_control['disabled_map_lights']}",
                *[
                    f"    live slot {slot}: Base Color source={info['base_source']}; Principled={info['principled_node']}; baked Emission disconnected={info['emission_disconnected']}"
                    for slot, info in sorted(imported_material_control["material_info_by_slot"].items())
                ],
                f"  Imported-material test Sun Combined RGB min/mean/max: {imported_material_control['combined_stats']['min_rgb']:.6g} / {imported_material_control['combined_stats']['mean_rgb']:.6g} / {imported_material_control['combined_stats']['max_rgb']:.6g}",
                f"  Imported-material test Sun AOV RGB min/mean/max: {imported_material_control['aov_stats']['min_rgb']:.6g} / {imported_material_control['aov_stats']['mean_rgb']:.6g} / {imported_material_control['aov_stats']['max_rgb']:.6g}",
                f"  Imported-material test Sun tagged centres: {imported_material_control['tagged_samples']}/{int(chart['width']) * int(chart['height'])}",
                f"  Imported-material tagged-centre RGB min/mean/max: {imported_material_control['tagged_stats']['min_rgb']:.6g} / {imported_material_control['tagged_stats']['mean_rgb']:.6g} / {imported_material_control['tagged_stats']['max_rgb']:.6g}",
                f"  Imported-material tagged-centre luminance min/mean/max: {imported_material_control['tagged_stats']['min_luminance']:.6g} / {imported_material_control['tagged_stats']['mean_luminance']:.6g} / {imported_material_control['tagged_stats']['max_luminance']:.6g}",
                f"  Imported-material test Sun Combined EXR: {imported_material_control['combined_path']}",
                f"  Imported-material test Sun AOV EXR: {imported_material_control['aov_path']}",
                f"  Unlit Base Color captures (per source slot; source Alpha ignored; material forced OPAQUE):",
                f"    Map lights disabled during albedo capture: {albedo_diagnostics['disabled_map_lights']}",
                *[
                    (
                        f"    slot {item['slot']} ({item.get('material_name', '<unknown>')}): "
                        f"ERROR {item['error']}"
                    )
                    if "error" in item
                    else (
                        f"    slot {item['slot']} ({item['material_name']}): "
                        f"albedo source={item['material_info']['albedo_source']}; "
                        f"tagged centres={item['tagged_rgb']['samples']}/{int(chart['width']) * int(chart['height'])}; "
                        f"tagged RGB min/mean/max={item['tagged_rgb']['min_rgb']:.6g}/"
                        f"{item['tagged_rgb']['mean_rgb']:.6g}/{item['tagged_rgb']['max_rgb']:.6g}; "
                        f"full image mean={item['combined_stats']['mean_rgb']:.6g}"
                    )
                    for item in albedo_diagnostics["results"]
                ],
                *[
                    f"      slot {item['slot']} Albedo EXR: {item['combined_path']}"
                    for item in albedo_diagnostics["results"]
                    if "combined_path" in item
                ],
                *[
                    f"      slot {item['slot']} Albedo AOV EXR: {item['aov_path']}"
                    for item in albedo_diagnostics["results"]
                    if "aov_path" in item
                ],
                f"  Target polygon vertices: {geometry_diagnostics['vertices']}; in front of camera: {geometry_diagnostics['front_vertices']}; inside frame: {geometry_diagnostics['inside_vertices']}",
                f"  Target geometry pixel bounds: {geometry_diagnostics['pixel_bounds']}",
                f"  Target geometry camera-Z bounds: {geometry_diagnostics['camera_z_bounds']}",
                f"  Target face normal dot camera +Z: {geometry_diagnostics['normal_alignment']}",
                f"  Target polygon material indices: {target_material_indices}",
                f"  Target source-slot -> temporary AOV slot mapping: {material_slot_audit.get('target_variant_by_source_slot', {})}",
                f"  Target face counts by original source slot: {material_slot_audit.get('target_face_counts', {})}",
                f"  All mesh face counts by original source slot: {material_slot_audit.get('face_counts', {})}",
                f"  Target-emission visibility AOV tagged centres: {visibility_tagged_stats['tagged_samples']}/{expected}",
                f"  Projected geometry-valid centres missed by emission visibility AOV: {max(0, len(geometry_valid_samples) - visibility_tagged_stats['tagged_samples'])}",
                f"  Normal capture AOV tagged centres: {tagged}/{expected}",
                f"  Visibility-vs-normal AOV centre difference: {visibility_tagged_stats['tagged_samples'] - tagged}",
                f"  Visibility AOV EXR: {visibility_aov_path}",
                f"  Visibility diagnostic RGB min/mean/max: {visibility_stats['min_rgb']:.6g} / {visibility_stats['mean_rgb']:.6g} / {visibility_stats['max_rgb']:.6g}",
                f"  Visibility diagnostic EXR: {visibility_path}",
                f"  Sample centres tagged: {tagged}/{expected}",
                f"  Missing/occluded/outside samples: {missing}",
                f"  Out-of-bounds samples: {out_of_bounds}",
                f"  Non-finite sample values: {nonfinite}",
                f"  Combined RGB min/mean/max: {combined_stats['min_rgb']:.6g} / {combined_stats['mean_rgb']:.6g} / {combined_stats['max_rgb']:.6g}",
                f"  AOV RGB min/mean/max: {mask_stats['min_rgb']:.6g} / {mask_stats['mean_rgb']:.6g} / {mask_stats['max_rgb']:.6g}",
                f"  Tagged-sample luminance min/mean/max: {min(combined_luminances) if combined_luminances else 0.0:.6g} / {sum(combined_luminances) / max(1, len(combined_luminances)):.6g} / {max(combined_luminances) if combined_luminances else 0.0:.6g}",
                f"  Chart diagnostic time (all passes): {elapsed:.4f} seconds",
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
