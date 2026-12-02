# SLOPGATE

## Current development build

SLOPGATE **0.21.34** — Blender 5.3 BSP29 lighting and lightmap development build.

The active workstream is `feature/eevee-chart-lightmap-bake`. It retains the existing Cycles bake and Quake Direct solver, and adds an opt-in Eevee backend for direct-light/shadow capture on supported world-aligned BSP lightmap charts.

The 0.21.34 update corrects antialiased Eevee receiver samples. The receiver AOV now supplies fractional pixel coverage; Combined RGB is normalized by that coverage before atlas insertion. The exact Quake luxel grid and transactional atlas protection remain unchanged. Samples below the minimum safe coverage still fail rather than being fabricated or discarded.

The source/test suite must pass CI and package assembly. This does not substitute for an actual Blender 5.3 Eevee bake or game-engine validation. A Blender 5.3 runtime retest of the previously failing E1M1 chart is required before this coverage fix can be considered confirmed.

See [the add-on README](quake_surface_studio%20%28zip%20me%20for%20blender%29/README.md) for versioned technical notes and [the SLOPGATE AI handoff](ai%20chat%20history/SLOPGATE_AI_Handoff.md) for current engineering context, runtime evidence, verification boundaries, and next test priorities.
