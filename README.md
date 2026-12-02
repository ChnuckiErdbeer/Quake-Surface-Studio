# SLOPGATE

## Current development build

SLOPGATE **0.21.35** — Blender 5.3 BSP29 lighting and lightmap development build.

The active workstream is `feature/eevee-chart-lightmap-bake`. It retains the existing Cycles bake and Quake Direct solver, and adds an opt-in Eevee backend for direct-light/shadow capture on supported world-aligned BSP lightmap charts.

The 0.21.34 update corrects antialiased Eevee receiver samples. The receiver AOV now supplies fractional pixel coverage; Combined RGB is normalized by that coverage before atlas insertion. The exact Quake luxel grid and transactional atlas protection remain unchanged. Samples below the minimum safe coverage still fail rather than being fabricated or discarded.

The 0.21.35 update fixes chart collection for BSP plane orientations whose raw normal points opposite to the canonical chart axes. It now reuses the same canonical plane-frame routine used at import and retains strict right-handed validation.

The 0.21.34 Blender 5.3.0 runtime retest succeeded on the previously failing E1M1 chart: all 70/70 geometry-valid luxels were captured in that chart, and the atlas bake completed. The reported coverage-correction count is 52 fractional-coverage samples; the reported mean is 0.01444. A single-chart runtime pass does not substitute for full-map validation or an in-game visual comparison in Ironwail; CI itself does not execute Eevee.

See [the add-on README](quake_surface_studio%20%28zip%20me%20for%20blender%29/README.md) for versioned technical notes and [the SLOPGATE AI handoff](ai%20chat%20history/SLOPGATE_AI_Handoff.md) for current engineering context, runtime evidence, verification boundaries, and next test priorities.
