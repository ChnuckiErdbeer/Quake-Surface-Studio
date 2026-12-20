# SLOPGATE

## Current development build

SLOPGATE **0.21.44** — isolated Eevee bake-material correction and Quake entity RGB diagnostics on perf/eevee-chart-capture.

The Eevee capture now uses a neutral-white diffuse receiver. Before this correction, the captured Combined pass included the Quake base texture; the Baked preview then multiplied the texture into that result a second time. Version 0.21.44 captures illumination without source albedo, leaving the shared Baked preview to apply the texture once. The existing shadow proxy, receiver coverage checks and transactional atlas commit are retained.

The Quake light importer now routes entity colour parsing through tested pure helpers. Diagnostics record whether a lamp colour came from the official _color key, a legacy RGB-prefixed light value, or the default white, alongside the assigned Blender Light colour and temperature-enable state.

Build verification: commit efe967498e058cab0444ba4f15562d9aa343ef90; push CI run [50617731685](https://github.com/ChnuckiErdBeer/Quake-Surface-Studio/actions/runs/50617731685) passed compilation, **375 standalone tests** (2 skipped), package assembly and installer upload. Verified installer artifact [17362264537](https://github.com/ChnuckiErdBeer/Quake-Surface-Studio/actions/runs/50617731685/artifacts/17362264537), SHA-256 a46f66db690189c386d0a2b719cf0907745454abfab56fa968b774f84e0eb852. ZIP integrity, install root and matching 0.21.44 version declarations verified. CI does not launch Blender; the neutral receiver still requires Blender 5.3 Eevee runtime validation.

Colour investigation: Quake emitter RGB is stored in the BSP entity lump under _color (the light key normally holds intensity); the final RGB luxel field is stored separately in QLIT v1 .lit or BSPX RGBLIGHTING. SLOPGATE already reads both formats. The archived November 8, 2026 diagnostic recorded red/blue Light.color values on imported Blender lamps and a strongly chromatic source atlas, despite the user's report that native live preview showed no colour. Current source inspection finds no later energy-scaling path that overwrites Light.color. Native Eevee has no diffuse GI, and the native Cycles path does not implement ericw's _bouncecolorscale radiosity behaviour; these explain missing coloured bounce, but do not yet prove why direct-light tint was not visible. The 0.21.44 diagnostics now expose entity colour source, raw value, assigned Light colour and temperature state. A controlled Blender 5.3 render is still needed to isolate direct-light tint from material albedo and renderer behaviour.

The active feature baseline remains feature/eevee-chart-lightmap-bake; PR #8 remains draft and targets that branch. No changes were made to the active feature branch.

---

## Current development build

SLOPGATE **0.21.43** — isolated Eevee persistent shadow-proxy optimization candidate on perf/eevee-chart-capture.

The measured 0.21.42 selective Eevee run completed 396/396 luxels across 4 charts in 21.32 seconds. Its profile spent 13.92 seconds constructing shadow proxies, with 5.58 seconds rendering/writing EXRs. Version 0.21.43 replaces per-chart BMesh proxy reconstruction with one policy-filtered Geometry Nodes shadow proxy and a per-chart face exclusion mask. This preserves current-chart receiver exclusion and Quake surface/model shadow policies. No full-map speedup or Blender runtime pass is claimed until tested in Blender 5.3.

SLOPGATE **0.21.42** — isolated Eevee bake diagnostics candidate on `perf/eevee-chart-capture`.

The active feature baseline remains `feature/eevee-chart-lightmap-bake` (0.21.36); PR #8 keeps the performance/diagnostics experiment isolated from that branch. SLOPGATE 0.21.42 adds persistent per-chart progress and full exception reporting for Blender 5.3 Eevee tests. It does not change the 1/32 receiver-coverage floor, chart sampling, shadow policy, Cycles bake, Quake Direct solver, or transactional atlas commit.

Build verification: source commit `0bbfbc98d3b9232f5430c7995522ed73a8d8fef9`; push CI run [46930029245](https://github.com/ChnuckiErdBeer/Quake-Surface-Studio/actions/runs/46930029245) passed compilation, **365 standalone tests**, version check, package assembly and installer upload. Verified installer artifact [15634121092](https://github.com/ChnuckiErdBeer/Quake-Surface-Studio/actions/runs/46930029245/artifacts/15634121092), SHA-256 `06e40adf27f6441546ae64969cc00202ecd1530e20a82adfab094d184074e2bb`. Blender 5.3 GUI/Eevee runtime remains untested.

The 0.21.34 update corrects antialiased Eevee receiver samples. The receiver AOV now supplies fractional pixel coverage; Combined RGB is normalized by that coverage before atlas insertion. The exact Quake luxel grid and transactional atlas protection remain unchanged. Samples below the minimum safe coverage still fail rather than being fabricated or discarded.

The 0.21.35 update fixes chart collection for BSP plane orientations whose raw normal points opposite to the canonical chart axes. It now reuses the same canonical plane-frame routine used at import and retains strict right-handed validation.

The 0.21.36 update lowers the minimum accepted Eevee receiver coverage to 1/16 after the 0.21.35 full-map test found two geometry-valid corner samples at 7.1% and 8.2% coverage. Coverage normalization is now bounded to 16x; samples below the floor still fail transactionally rather than being fabricated.

The 0.21.34 Blender 5.3.0 runtime retest succeeded on the previously failing E1M1 chart: all 70/70 geometry-valid luxels were captured in that chart, and the atlas bake completed. The reported coverage-correction count is 52 fractional-coverage samples; the reported mean is 0.01444. A single-chart runtime pass does not substitute for full-map validation or an in-game visual comparison in Ironwail; CI itself does not execute Eevee.

See [the add-on README](quake_surface_studio%20%28zip%20me%20for%20blender%29/README.md) for versioned technical notes and [the SLOPGATE AI handoff](ai%20chat%20history/SLOPGATE_AI_Handoff.md) for current engineering context, runtime evidence, verification boundaries, and next test priorities.

Build verification for 0.21.43: source commit `e857bf53ae6d9e35aca318405d6f00d094c6e1b8`; push CI [50586120082](https://github.com/ChnuckiErdBeer/Quake-Surface-Studio/actions/runs/50586120082) and draft PR CI [50586124257](https://github.com/ChnuckiErdBeer/Quake-Surface-Studio/actions/runs/50586124257) passed compilation, **367 standalone tests**, package assembly and installer upload. Installer artifact [17349089984](https://github.com/ChnuckiErdBeer/Quake-Surface-Studio/actions/runs/50586120082/artifacts/17349089984), 385,595 bytes; SHA-256 `26bdd99fc97d9dad25a2e2b13dd37381dbeb79a9db9e383f21e5a24bcb7c7564`. ZIP integrity, install root and matching 0.21.43 version declarations verified. Blender 5.3 Geometry Nodes/Eevee runtime validation remains outstanding.
