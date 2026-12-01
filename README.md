# SLOPGATE

## Current development build

SLOPGATE **0.21.33** — Blender 5.3 BSP29 lighting and lightmap development build.

The active workstream is `feature/eevee-chart-lightmap-bake`. It retains the existing Cycles bake and Quake Direct solver, and adds an opt-in Eevee backend for direct-light/shadow capture on supported world-aligned BSP lightmap charts.

The 0.21.33 update improves failure diagnostics for missing receiver luxels. A failed chart now generates a Blender Text report with per-sample pixel coordinates, AOV/Combined values, edge distance and a failure-only unlit visibility pass. It does not relax coverage validation: missing receiver luxels still cancel the bake, and the production atlas is not modified.

The source/test suite must pass CI and package assembly. This does not substitute for an actual Blender 5.3 Eevee bake or game-engine validation. A 0.21.31 user test reported 17 uncaptured receiver luxels in chart 1; the 0.21.32 float-array write fix was separate. A fresh 0.21.33 runtime test is required to determine whether the 17-sample issue persists and, if so, which capture path loses coverage.

See [the add-on README](quake_surface_studio%20%28zip%20me%20for%20blender%29/README.md) for versioned technical notes and [the SLOPGATE AI handoff](ai%20chat%20history/SLOPGATE_AI_Handoff.md) for current engineering context, runtime evidence, verification boundaries, and next test priorities.
