# SLOPGATE

## Current development build

SLOPGATE **0.21.28** — Blender 5.3 lighting and BSP29 workflow development build.

The current candidate includes world-aligned coplanar lightmap charts, classic BSP29 face-edge reconciliation, detached-face texture/lightmap alignment, large-map chart sampling improvements, Enhanced BSPX export corrections, and native Cycles delay-group controls.

The current Bake Lightmap operator uses the **Cycles** backend. Eevee is the Live Lights viewport preview; selecting Eevee preview does not switch the bake backend to Eevee. The 0.21.28 source has passed the standalone Python test suite and package assembly in GitHub Actions (330 tests). This does not replace Blender 5.3 GUI/bake validation or in-game checks in Ironwail and the Quake 2021 rerelease.

See [the add-on README](quake_surface_studio%20%28zip%20me%20for%20blender%29/README.md) for version-by-version technical notes and [the SLOPGATE AI handoff](ai%20chat%20history/SLOPGATE_AI_Handoff.md) for current engineering context, verification boundaries and the next test priorities.
