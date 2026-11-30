"""Manual Blender probe for actual SLOPGATE world-chart Eevee capture.

Install the feature branch build, open a real imported BSP map, select its
SLOPGATE BSP mesh in Object Mode, then run this script from Blender's Text
Editor. It captures the largest world-aligned chart by default. It writes
disposable OpenEXR files under Blender's temporary directory and never writes
to the production lightmap atlas.
"""
import traceback

import bpy

try:
    from quake_surface_studio import eevee_lightmap_bake

    active = bpy.context.object
    result = eevee_lightmap_bake.run_chart_capture_probe(
        bpy.context,
        active,
        max_charts=1,
        sample_spacing=16.0,
        guard_pixels=2,
    )
    print(result["report"])
    message = (
        f"Charts captured. Tagged {result['total_tagged']}/"
        f"{result['total_samples']} luxel centres; "
        f"{result['total_missing']} missing. See Text datablock "
        "'QSS Eevee Chart Capture Report'."
    )
    def draw_popup(self, context):
        for line in message.splitlines():
            self.layout.label(text=line)
    bpy.context.window_manager.popup_menu(
        draw_popup,
        title="SLOPGATE Eevee Chart Capture",
        icon="INFO",
    )
except Exception as exc:
    report = (
        "SLOPGATE Eevee World-Chart Capture Probe\n"
        "RESULT: FAILED\n"
        f"Blender: {bpy.app.version_string}\n"
        f"Error: {type(exc).__name__}: {exc}\n"
        "See the Blender system console for the traceback."
    )
    print(report)
    print(traceback.format_exc())
    text = bpy.data.texts.get("QSS Eevee Chart Capture Report")
    if text is None:
        text = bpy.data.texts.new("QSS Eevee Chart Capture Report")
    else:
        text.clear()
    text.write(report + "\n\n" + traceback.format_exc())
    def draw_error(self, context):
        self.layout.label(text=f"{type(exc).__name__}: {exc}", icon="ERROR")
    bpy.context.window_manager.popup_menu(
        draw_error,
        title="SLOPGATE Eevee Chart Capture Failed",
        icon="ERROR",
    )
