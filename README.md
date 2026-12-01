# SLOPGATE

## Current development build

SLOPGATE **0.21.32** — Blender 5.3 BSP29 lighting and lightmap development build.

The current feature branch is `feature/eevee-chart-lightmap-bake`. It retains the existing Cycles bake and Quake Direct solver, and adds an opt-in Eevee backend for direct-light/shadow capture on supported world-aligned BSP lightmap charts.

The Eevee path renders in disposable scenes, validates receiver coverage, and returns an uncommitted atlas buffer. The production atlas is changed only after validation succeeds. The current backend is limited to world-aligned charts and does not include diffuse global illumination.

The 0.21.32 source passed Python compilation, **339 standalone tests**, Blender add-on package assembly, and installer upload in GitHub Actions. This does not substitute for an actual Blender 5.3 Eevee bake or game-engine validation. A 0.21.31 user test reported 17 uncaptured receiver luxels in chart 1; the 0.21.32 float-array write fix is separate, and a fresh 0.21.32 Blender test is still required to establish whether receiver coverage now passes.

See [the add-on README](quake_surface_studio%20%28zip%20me%20for%20blender%29/README.md) for versioned technical notes and [the SLOPGATE AI handoff](ai%20chat%20history/SLOPGATE_AI_Handoff.md) for current engineering context, runtime evidence, verification boundaries, and next test priorities.
