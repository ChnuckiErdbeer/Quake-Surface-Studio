# SLOPGATE

## Current development build

SLOPGATE **0.21.45** — isolated Eevee bake-material correction and Quake entity RGB diagnostics on perf/eevee-chart-capture.

The Eevee capture uses a white diffuse receiver derived from each source Quake material. This removes source texture albedo from captured illumination while retaining the source material's alpha input, transparency network and render method. The shared Baked preview applies Quake albedo once. The existing persistent shadow proxy, receiver coverage checks and transactional atlas commit remain in place.

Quake entity light parsing is covered by standalone tests. Imported-light diagnostics record whether RGB came from the documented _color key, a legacy RGB-prefixed light string, or default white, alongside the assigned Blender Light colour and temperature-enable state. The BSP entity lump stores individual emitter RGB; final RGB lightmaps are separately stored in QLIT v1 .lit sidecars or BSPX RGBLIGHTING.

Build verification: code commit 24d7d09a79a034c435e2c49c8bc528069a8eef44; push CI run [50621041187](https://github.com/ChnuckiErdBeer/Quake-Surface-Studio/actions/runs/50621041187) passed compileall and **376 standalone tests** (2 skipped), package version check, assembly and installer upload. Verified installer artifact [17363792153](https://github.com/ChnuckiErdBeer/Quake-Surface-Studio/actions/runs/50621041187/artifacts/17363792153), 389,459 bytes; SHA-256 fb4da3e69c1fd0d09348ac6643f8f88bc0609b111a38ca45e228a0dfc8d9c9af. ZIP integrity, install root and matching 0.21.45 version declarations verified; independent extracted-package compileall and unittest discovery also passed 376 tests (2 skipped). CI does not launch Blender; the 0.21.45 material and alpha behavior still require Blender 5.3 Eevee runtime validation.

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
