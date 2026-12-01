# Eevee lightmap capture spike

This is an isolated experiment. It does not change the production Cycles baker or add an Eevee option to the UI.

## Goal

Determine whether Blender 5.3 Eevee can provide a fast, stable source of direct-light + shadow samples that can be written into SLOPGATE's existing world-aligned lightmap charts and then passed through the existing BSP29 export path.

## Important distinction

Eevee irradiance volumes are not UV lightmap atlases. This spike tests a different strategy: render chart-aligned orthographic views and sample the render into chart luxels. Reflection probes are not involved.

## Stage 0: renderer/camera feasibility

### Run from Blender's UI

1. Check out the `experiment/eevee-lightmap-capture-spike` branch, or obtain `manual_eevee_lightmap_probe.py` from that branch.
2. In Blender 5.3, open the **Scripting** workspace.
3. In the Text Editor, choose **Open** and select `manual_eevee_lightmap_probe.py`.
4. Press **Run Script**.

The probe creates a separate temporary scene, renders it with the Eevee engine identifier available in that Blender build, checks the rendered pixels, loads the PNG into Blender, then removes only the temporary scene and its datablocks. Your current scene, objects, lights, render settings, and editor area are left unchanged.

The results popup reports Blender version, detected engine, resolution, render duration, sampled-pixel statistics, and output path. A Text datablock named `QSS Eevee Probe Report` stores the complete report. The PNG is loaded as `QSS Eevee Probe Result`; to inspect it later, switch an area to Image Editor and choose that image. The optional `QSS_EEVEE_PROBE` print line remains available in Blender's system console.

### Optional: run in background mode

```sh
blender --background --python tests/manual_eevee_lightmap_probe.py -- --output /tmp/qss_eevee_probe.png
```

The user ran this probe successfully in Blender 5.3.0 with Eevee (`BLENDER_EEVEE`) at 256x256. Reported render time was 0.4316 seconds; 7,878 of 8,192 sampled pixels were lit and pixel readback was non-empty. The rendered image showed the blocker and its shadow on the receiver plane.

This verifies basic Eevee scene rendering, orthographic projection, shadow rendering, and pixel readback. It does **not** prove per-face isolation or match Cycles output.

## Stage 1: per-face isolation candidate

### Technical constraint

A chart render must include the target face's illumination while excluding unrelated camera-visible surfaces, without removing those surfaces as shadow casters. The imported BSP is a single combined mesh, so object-level visibility is insufficient.

The Blender 5.3 Passes manual labels Object Index and Material Index passes as **Cycles only**. Do not base an Eevee implementation on those built-in index passes. Shader AOVs are the current candidate: the 5.3 manual documents custom Shader AOV passes and AOV Output nodes, and the 5.3 Python API exposes ViewLayer AOV definitions. This is documented support, but the per-polygon material-tag workflow still needs a Blender runtime test.

### Run the manual AOV probe

Run `quake_surface_studio (zip me for blender)/tests/manual_eevee_face_aov_probe.py` from Blender's Text Editor in the Scripting workspace.

The script builds one temporary mesh containing one receiver polygon and six blocker polygons. The receiver material writes 1.0 to a Value AOV named `QSS_TargetFace`; the blocker material writes 0.0. All seven polygons remain in the same mesh and render scene.

It performs three renders:
- Baseline Combined pass with the combined mesh, before adding AOV Output nodes.
- Combined + AOV pass after adding the AOV Output nodes. The Combined pass is compared against baseline to detect changes caused by instrumentation.
- Receiver-only reference pass, with the combined mesh hidden. This measures how much darker AOV-tagged receiver pixels become when the blocker is present.

The report is saved in a Text datablock named `QSS Eevee Face AOV Report`. Two PNGs are also written to Blender's temporary directory: `qss_eevee_face_aov_combined.png` and `qss_eevee_face_aov_mask.png`. The latter should be white on visible receiver polygons and black on visible blocker polygons.

The report checks that the AOV exists and tags receiver pixels, non-target geometry remains visible in Combined, adding AOV nodes leaves Combined unchanged, and the blocker causes measurable attenuation on receiver pixels selected by the AOV mask.

### Acceptance criteria

1. A clean target-face mask on a combined mesh, excluding visible blocker faces.
2. Unchanged Combined lighting after adding AOV instrumentation.
3. Preserved shadows from non-target geometry onto AOV-tagged receiver pixels.

This probe is still synthetic. It does not reconstruct receiver samples hidden from the chart camera, nor does it test real BSP geometry, source light settings, nodraw/blocklight filtering, atlas integration, or BSP export. Blender GUI/runtime validation of this AOV test remains pending; do not treat source inspection or Python compilation as a successful runtime test.

If Shader AOV tagging cannot be made reliable on the combined mesh, stop and revise the architecture rather than shipping a bake that silently loses occlusion.

## Stage 2: atlas integration

Only after Stage 1 succeeds:
- Render at the chart's exact luxel resolution (or a controlled supersampling factor).
- Derive camera orientation and pixel centres from the chart's world-plane basis, not from a guessed global axis.
- Preserve the chart's model ownership and resolved style grouping.
- Sample linear lighting values; do not bake albedo into the lightmap.
- Populate only valid chart texels, then use the existing chart gutter dilation.
- Keep decoupled BSPX faces on their existing path until separately supported.
- Preserve the existing source atlas and image-undo transaction; write to a disposable float target and commit only after all charts succeed.

## Stage 3: quality and performance comparison

Use the same map, lights, light energies, world, resolution, and bounce policy where possible. Compare:
- Eevee direct-only versus Cycles direct-only.
- Eevee shadow edges and source radius behavior.
- RGB/color management and linear-to-byte conversion.
- Per-face visibility, nodraw/blocklight and inline-model shadow rules.
- Atlas seams and exported BSP in the target engine.
- Wall time, including scene preparation, chart renders, pixel readback and atlas assembly.

Indirect diffuse lighting is a separate milestone. Do not imply irradiance volumes are interchangeable with classic BSP luxels.

## Safety constraints

- Never change the production bake engine by default.
- Do not alter Cycles samples, bounce counts, light settings, or the user's active render engine permanently.
- Do not write into the original lightmap image until the complete experiment succeeds.
- Do not claim Blender runtime validation from Python unit tests or source inspection.


## 2026-11-30 runtime result and harness correction

The user ran the first Stage 1 AOV probe in Blender 5.3.0. It stopped with:

```
SLOPGATE Eevee Face AOV Probe
RESULT: FAILED
Blender: 5.3.0
Error: RuntimeError: Render Result has no layers; cannot read pass buffers.
See Blender system console for the traceback.
```

The failure occurred in `render_scene()` before any AOV, beauty-pass or shadow-retention result was produced. Source inspection found that the script rendered a separately-created temporary scene by passing `scene=scene.name` to the render operator, then inspected the global Render Result while the user's original scene remained active. Do not treat this as an AOV feature failure.

Commit `93a1a9d375adecd0f013c5a6155d06f257644f10` changes `render_scene()` to temporarily set the current window's scene to the probe scene, render under a scene/view-layer context override, immediately copy all pass buffers/channel counts and dimensions into Python tuples, and restore the user's previous scene in a `finally` block. Baseline, AOV and receiver-only comparisons now consume those snapshots.

**Validation status at initial handoff:** source change committed but the Blender 5.3 runtime rerun was still pending. The subsequent CI result is recorded below. Stage 1 remains unverified. Next action is to rerun this latest file in Blender 5.3.0 and inspect the full `QSS Eevee Face AOV Report`, Combined PNG and AOV mask PNG. If the readback succeeds, assess the three acceptance criteria above before continuing to chart/atlas work.


### CI result for the harness correction

GitHub Actions run [46517101639](https://github.com/ChnuckiErdbeer/Quake-Surface-Studio/actions/runs/46517101639), associated with branch head `1cb1e8112f65234008eee8326d6024579ab11838`, completed successfully on 2026-11-30:
- Python compilation passed.
- **330 standalone tests passed**.
- The add-on package folder was assembled and the workflow verified `dist/quake_surface_studio/__init__.py`.
- CI uploaded the ordinary version 0.21.28 package artifact (ID `15426301848`; 337,680 bytes; GitHub digest `sha256:9e1cb7a646eb93e31c8dbca93549caf73b92a84c3ce098242772d0ed8fde640e`).

This run does not execute Blender or the manual probe. It does not runtime-validate the change in `render_scene()`. The uploaded package is an experimental-branch CI artifact, not a new production release; its ZIP was not independently downloaded/integrity-checked during this session.


## 2026-11-30 late follow-up — second user failure and compositor rewrite

The user reran the probe after the temporary-scene activation fix and still received:

```
SLOPGATE Eevee Face AOV Probe
RESULT: FAILED
Blender: 5.3.0
Error: RuntimeError: Render Result has no layers for probe scene 'QSS Eevee Face AOV Probe [Temporary]' (current context scene: 'QSS Eevee Face AOV Probe [Temporary]').
```

The scene context was now correct. The remaining fault was the probe's assumption that the `bpy.data.images["Render Result"]` image datablock exposes internal RenderResult layer/pass buffers. No AOV data was read; this is not evidence that Eevee AOVs are unsupported.

The script has now been rewritten to use the Blender 5.x compositor:
- Create a standalone `CompositorNodeTree` and assign it to `scene.compositing_node_group`.
- Add a Render Layers node and Group Output with an Image Color interface socket.
- Route Combined and the custom Color AOV to the Group Output in separate renders.
- Save/reload baseline Combined, instrumented Combined, AOV mask, and receiver-only reference images; sample ordinary image pixel buffers.
- Preserve temporary-scene activation and restore the user's original scene.

Source commits: `363c00304c20f465a7dcf5027b862e137309c63d` and `ece21e2118f0941f6b3ec90f576eb3bcc3d9346a`.

**Validation status:** source-inspected only. No Blender 5.3 runtime test has been performed for this compositor implementation. The last confirmed CI run is for an earlier commit and does not validate this code.

Next action: user reruns the latest script at `ece21e2118f0941f6b3ec90f576eb3bcc3d9346a` and supplies the full report and four generated PNGs. Stage 1 remains unverified; do not start atlas integration or touch production Cycles.


## 2026-11-30 — repeated legacy exception after compositor rewrite

The user reported the same earlier exception again:

```
RuntimeError: Render Result has no layers for probe scene 'QSS Eevee Face AOV Probe [Temporary]' (current context scene: 'QSS Eevee Face AOV Probe [Temporary]').
```

Fetched the current probe at experiment head `8c7588b91d78c4e824db342dd4a17f6fd5e10a4c` and verified that:
- This literal error text is no longer present.
- `snapshot_render_passes()` has been removed.
- The current source uses `build_compositor()` and `capture_image_file()` instead.

The exact reported error therefore cannot be emitted by the current committed script. Most likely Blender is running a stale on-disk copy or an old in-memory Text datablock. Before changing source again, have the user close the current old text datablock and reopen the commit-pinned latest script, confirming that the two compositor/image functions are present and `snapshot_render_passes` is absent. AOV feasibility remains untested by this rerun.


## Eevee Stage 1 — runtime PASS (2026-11-30)

The user ran the compositor-based face AOV probe in **Blender 5.3.0**, engine `BLENDER_EEVEE`. This is the first successful runtime validation of the target-face isolation technique.

### Exact user-reported result

```
RESULT: MASK, BEAUTY, AND SHADOW CHECKS PASSED
Blender: 5.3.0
Engine: BLENDER_EEVEE
Resolution: 256 x 256
Geometry: one mesh; 1 receiver polygon + 6 blocker polygons
Baseline render: 0.3516 seconds
Combined + AOV instrumentation render: 0.0904 seconds
AOV-only compositor render: 0.0992 seconds
AOV: QSS_TargetFace (Color via Render Layers compositor output)
Receiver-tagged pixels: 63232
Non-target visible pixels: 2304
AOV min / mean / max: 0.0000 / 0.9648 / 1.0000
Antialiased AOV edge pixels: 384
Combined max abs delta: 0.00000000
Combined mean abs delta: 0.00000000
Shadowed receiver samples vs receiver-only: 13407 (21.2%)
Median receiver shadow attenuation: 0.0%
```

All four checks passed:
- AOV pass exists and contains receiver pixels.
- Non-target geometry remains visible in Combined.
- Combined lighting is unchanged by AOV nodes (both measured deltas exactly zero).
- Blocker shadows remain on AOV-tagged receiver pixels.

The pixel counts sum to 65,536, matching the 256×256 image. 63,232 pixels were receiver-tagged; 2,304 were visible non-target pixels. The AOV had 384 antialiased edge pixels. The 21.2% shadowed-sample ratio is measured against the receiver-only reference. The reported median attenuation of 0.0% is across receiver samples, so it likely reflects that unshadowed samples are the majority; do not describe it as a 0% median among shadowed-only samples.

The user also noted that camera-occluded receiver texels are not reconstructed by this mask. This is expected for a camera projection and must be solved by chart-aware camera placement / visibility strategy rather than silently accepting missing luxels.

### Runtime conclusion

**Stage 1 PASS:** Blender 5.3 Eevee can write/read a per-face Color Shader AOV through the compositor while retaining the combined beauty image and blocker shadows. This validates the core isolation primitive on a synthetic single-mesh scene.

**Not yet validated:** world-chart projection, full coverage of chart luxel centres, real imported BSP geometry, multiple charts, inline brush models, nodraw/blocklight policy, atlas writes, gutters, RGB linear values, Cycles quality parity, or BSP export. This does not yet justify integrating an Eevee production baker.

### CI for the exact probe commit

Commit `8c7588b91d78c4e824db342dd4a17f6fd5e10a4c` has GitHub Actions run [46527934579](https://github.com/ChnuckiErdbeer/Quake-Surface-Studio/actions/runs/46527934579), conclusion **success**:
- Python compilation passed.
- Standalone test suite passed (CI step completed; test count not independently confirmed in the job summary).
- Add-on package assembly passed.
- Blender-ready artifact uploaded: ID `15430926202`, `Quake-Surface-Studio-v0.21.28-Blender-Install`, 338,653 bytes, digest `sha256:8c1eab66dcb9606f7601775ff9810920e9789987ead59edf1cd107b491e47614`, expires 2027-02-28.
- Artifact is from the experimental branch and retains add-on version 0.21.28; it is not a new release. ZIP was not downloaded and independently verified in this session.

### Stage 2 — next work

Proceed with a **separate chart-projection capture spike**, not a production baker:
1. Use the existing SLOPGATE world-chart basis (`axis_s`, `axis_t`, `s_min`, `t_min`, width/height) and the existing chart pixel-centre conventions. Do not invent a second coordinate convention.
2. Place an orthographic camera normal to the chart plane, orient its image axes to the chart basis, and size its frustum to the exact world-space chart bounds plus controlled guard pixels.
3. Render the chart with the existing all-geometry scene. Use the receiver-face AOV to isolate receiver samples while retaining all other faces as occluders.
4. Explicitly test grazing-angle/self-occlusion, adjacent coplanar faces, thin geometry, and chart edges. Camera-occluded valid luxel centres must be detected, not silently filled with black.
5. Produce a disposable linear float capture and coverage mask only. Do not write to the real atlas or touch Cycles.
6. Validate pixel-centre mapping against known world positions and compare a synthetic planar chart to expected positions before integrating atlas packing/gutter dilation.

Stage 2 acceptance: every valid chart luxel centre maps to the correct capture pixel within a defined subpixel tolerance; AOV excludes non-target faces; all other scene geometry still casts shadows; no chart texels are lost due to camera clipping or orientation; linear RGB readback is preserved. Multi-view recovery for camera-occluded texels is a separate design decision if a single chart-normal view cannot cover them.


## 2026-12-01 — direction approved: integrate Eevee bake; retire internal CPU solver

The user clarified the intended renderer architecture:
- ericw-tools is the authoritative Quake-compatible lighting implementation and remains an optional external path configured in SLOPGATE Settings.
- The in-add-on Quake Direct CPU solver duplicates only part of ericw-tools and is not worth maintaining as a second approximation/partial implementation. The user authorizes removing this internal CPU solver.
- Keep the external ericw-tools integration: configured tool directory, safe disposable-BSP relight, optional MAP -> qbsp -> vis -> light workflow, BSPX/DECOUPLED_LM support and diagnostics. Do not remove these.
- Integrate Eevee as an in-Blender lightmap bake backend alongside the existing Cycles option. Preserve the existing Cycles backend, previews and user settings.
- Eevee Stage 1 has passed in user-run Blender 5.3.0: per-face Color Shader AOV isolates a receiver; Combined output is unchanged exactly; non-target geometry remains visible and casts shadows.

### Source inspection findings

- Existing chart metadata on each mesh polygon includes `qss_lm_world_chart`, `qss_lm_chart_s_min`, `qss_lm_chart_t_min`, `qss_lm_chart_axis_s`, `qss_lm_chart_axis_t`, `qss_lm_chart_width`, `qss_lm_chart_height`, atlas x/y, sample width/height and BSP face ID.
- Existing export and CPU solver already use `lightmap_export_utils.world_chart_pixel_coordinates()` for shared-chart atlas sample mapping. Reuse this exact convention; do not introduce a parallel atlas coordinate scheme.
- Current common Bake Lightmap UI dispatches into a large Cycles-only implementation in `QSS_OT_bake_scene_lights.execute`; its transactional rollback, source validation, selected-face expansion, material surface-policy handling, active-map light isolation, statistics, gutters and final preview switch must be preserved/refactored rather than bypassed.
- The CPU solver is implemented by `_qss_collect_direct_lights`, `_qss_source_bvh`, `_qss_run_ericw_direct_bake` and `QSS_OT_quake_direct_bake`, with settings `qss_quake_bake_shadows` and `qss_quake_bake_gate`. Do not remove external ericw-tools settings/operators.
- Main lighting panel currently offers Original / Eevee / Cycles / Baked preview modes; Eevee preview is not a bake backend yet. Current Bake Lightmap text explicitly says Eevee preview uses Cycles backend.

### Implementation sequence on `feature/eevee-chart-lightmap-bake`

1. **Stage 2a — deterministic chart projection primitive.** Reuse world-chart basis and current atlas pixel-centre helpers. Implement pure math helpers and tests for chart-to-camera pixel mapping, transformed chart basis, pixel centres, image row orientation and chart bounds/guard pixels.
2. **Stage 2b — Blender capture harness.** For each chart, configure an orthographic camera aligned to chart `axis_s/axis_t`; keep the complete active map mesh visible as occluders; assign per-face AOV tags by temporary material variants without modifying saved user materials; route Combined and AOV through compositor to linear float image outputs. Verify full luxel-centre coverage, AOV membership, unchanged beauty pass, shadows, chart edges and camera-occlusion holes. No atlas write yet.
3. **Stage 2c — atlas staging.** Sample only validated chart luxel centres into a disposable float atlas, use the existing atlas layout and gutter dilation, preserve unbaked/untargeted pixels in partial bakes, validate all sample values are finite and covered, then transactionally commit to the current atlas with the existing image undo journal.
4. **Stage 2d — common bake backend selector.** Add a user-visible bake engine selector (Cycles / Eevee) to the existing Bake Lightmap controls. Keep the existing operator and workflow; route to backend functions behind common selection, rollback, diagnostics and preview switching. Existing Cycles remains the default until user runtime comparison approves a change.
5. **Stage 2e — remove internal CPU Quake Direct solver.** Remove its button, operator, implementation-only settings and obsolete CPU-solver diagnostics/tests only after checking all references. Retain external ericw-tools Settings, relight/compile actions, DECOUPLED_LM and diagnostics. Update README and handoff. No global removal of ericw naming.
6. **Stage 2f — compare and accept.** Same map, same lights, atlas density and color-management settings. Compare Eevee vs Cycles for render time, luxel coverage, RGB range, shadow edges, spotlights, inline brush models, nodraw/blocklight and partial bakes. User must run Blender 5.3; automated tests alone cannot establish render parity.

### Hard constraints

- Keep Eevee capture opt-in while experimental. Do not silently switch default backend.
- Preserve all existing Cycles behavior and preview mode.
- Do not use Reflection Cubes or Irradiance Volumes as substitutes for UV luxel capture.
- Preserve Quake RGB linear data; explicitly configure Standard/Non-Color or equivalent linear readback and avoid display-transformed PNG sampling. Prefer float EXR or in-memory linear compositor buffers.
- Camera-occluded valid luxels must be counted and treated as incomplete; never write black as if it were valid lighting. Evaluate additional camera directions only after Stage 2b quantifies the problem.
- Retain all active-map light filtering, all geometry shadow casting, surface policy, inline model shadow semantics, source radius/spot settings and current export pipeline.
- The branch is an isolated feature branch based on the successful AOV experiment; do not merge until CI and user runtime validation pass.

**Status at this entry:** plan and source architecture inspected; no production implementation commits yet.


### Follow-up fix — camera frame offset (2026-12-01)
The first actual-map probe stopped before rendering with `KeyError: 'camera_offset'`: the camera setup expected an offset field that the transformed chart-frame dictionary did not return. Fixed by adding the computed world-space offset to the frame. Also removed a duplicate `pixel_size` key in that return dictionary. This failure was an adapter data-contract error, not a Blender render/AOV result. Awaiting CI and a repeat Blender 5.3 actual-map probe.


## 2026-12-01 — actual-map visibility diagnostic result (E1M1)

### User runtime result — Blender 5.3.0

The latest `manual_eevee_chart_capture_probe.py` run on `e1m1.bsp_QSS` reported:

- 254 map objects cloned; 2,703 world charts available; largest chart captured (21 faces, 2,301 luxels; capture raster 63×43).
- Source and capture BSP objects were neither render-hidden nor viewport-hidden.
- Capture scene/view layer each contained 255 objects, including one mesh and 252 render-enabled lights.
- All 103 target polygon vertices were in front of the camera and inside the frame; projected bounds were approximately (2,2)–(60,40), and face normal alignment was 0.999999997.
- Visibility/emission diagnostic RGB min/mean/max: 0 / 0.109237 / 1. This proves the target geometry is visible to the capture camera and can produce an Eevee surface render when its material is replaced with an unlit emission shader.
- Normal Combined RGB and AOV RGB min/mean/max were both 0 / 0 / 0; receiver-tagged sample centres remained 0/2301.
- Production atlas was not modified; outputs were disposable 32-bit OpenEXR files.

### Interpretation

The visibility diagnostic materially narrows the failure. Camera placement, target geometry visibility and basic rendering are demonstrated. The ordinary material/AOV capture path remains broken. Do not describe this as proof that lights are absent or that source materials alone are at fault: the all-black Combined pass could result from the source material surface graph, imported transparency/surface policy, Eevee light setup/energy, or some combination. The all-black AOV pass separately means the copied source-material AOV instrumentation is not producing the expected target mask on this real BSP mesh, despite the synthetic Stage 1 AOV test passing.

### Source inspection at branch head

- `eevee_lightmap_bake._render_target_emission_diagnostic()` temporarily assigns a self-lit emission material to target polygons; that diagnostic rendered non-black pixels.
- `_make_aov_material()` copies each source material and adds a `ShaderNodeOutputAOV`, but intentionally leaves its original Surface shader graph unchanged. The capture probe therefore has not yet isolated whether the failure lies in the imported Surface shader graph, lighting, or AOV evaluation for these material variants.
- The user report lists target polygon material index `[1]`, but does not include that slot's material name, `qss_surface_policy`, node output link, alpha/render method, or texture state. Those are needed before selecting a fix.
- No production atlas write, bake-operator integration, Cycles change, or CPU solver removal has occurred.

### Next diagnostic — no production change yet

Add a controlled diagnostic render on the same duplicated capture scene and same target polygons using a known opaque diffuse Principled material, with a known test light whose type, energy and render visibility are explicitly reported. Keep the existing emission diagnostic as the camera/geometry control. Instrument the known material with the same Color AOV and capture Combined + AOV. Also report the original target material slot name, Quake texture name, `qss_surface_policy`, render method/blend mode, active material output shader type/link, and target light energy/type ranges.

Interpretation:
- If known diffuse Combined is lit and its AOV is valid, chart geometry and Eevee AOV work; the fault is in imported source materials / copied material variants or imported light configuration.
- If known diffuse Combined is lit but its AOV is black, isolate AOV setup/pass routing for the actual capture view layer.
- If known diffuse Combined is black while the emission control remains visible, investigate the test light's direct illumination, Eevee shadow/light settings, normals and render collection before changing material handling.

Do not start atlas integration until both the real-map Combined and AOV captures produce valid, nonzero data and sample coverage is understood. Preserve all missing-sample fail-closed behavior.


## 2026-12-01 — controlled known-material Eevee diagnostic added

Commit: `80765d6261fc83061ef1a7e4ecf63885a0b4ca35` on `feature/eevee-chart-lightmap-bake`.

The actual-map probe now adds a controlled diagnostic after the existing emission visibility render and before the original Combined/AOV captures. In the disposable capture scene only, it hides the cloned map lights, assigns target chart polygons a known opaque Principled material (base colour 0.65 grey, roughness 1, metallic 0) with a white `QSS_TargetFace` Shader AOV, creates one known Sun light (energy 5.0, angle 0.5 degrees) aimed along the chart camera frame, and renders separate Combined and AOV OpenEXR files. It samples the control AOV at every expected chart luxel centre.

The report now includes source target material slot name, `qss_texture_name`, `qss_surface_policy`, render/blend mode, node count and active Material Output Surface link; number of map lights; controlled Sun parameters; known diffuse Combined/AOV image statistics; and tagged sample count. Temporary material assignment is restored in a `finally` block; cloned map light visibility is restored; the test light is disabled before ordinary capture continues. The production atlas and original map materials/lights are not modified.

This is diagnostic instrumentation only. It does not fix or integrate Eevee baking. No Blender runtime result or CI result is claimed until the corresponding workflow completes and the user runs the probe in Blender 5.3. Next action: inspect CI and ask the user to run the updated probe; interpret known diffuse Combined and AOV independently from the imported-material Combined/AOV outputs.


## 2026-12-01 — controlled imported-material / light diagnostic added

Code commit: `c8842eecc02f71616cf19a3fe1a4361269b571ec` on `feature/eevee-chart-lightmap-bake`.

The user’s prior E1M1 Blender 5.3 run showed the known opaque Principled control under a known Sun produced nonzero Combined output (RGB min/mean/max 0 / 0.308309 / 1.03516) and nonzero AOV output (0 / 0.297924 / 1), with 798 target luxel centres tagged out of the 2,301-cell rectangular chart grid. The imported material / original map-light capture remained black. The original target chart uses material slots 7, 21 and 48; all are Principled outputs, policy RENDER, render DITHERED. This proves the Eevee Combined and Shader AOV paths work with a controlled material on actual map geometry, but does not yet prove imported source material compatibility or identify whether map lights contribute usable illumination.

Important sampling nuance: the 2,301 chart grid positions are the rectangular chart extent, not necessarily 2,301 receiver-surface positions. New diagnostics project target polygon boundaries into capture pixels and count grid centres lying inside at least one target polygon. Therefore report total rectangular cells separately from receiver-valid centres; empty chart rectangle cells must not be classified as occluded or missing receiver samples. The known diffuse AOV tagged count (798) must be compared to this geometry-valid count on the next run.

New probe controls in commit c8842ee:
- reports imported map light type/count/enabled and energy min/mean/max/zero-energy statistics;
- computes receiver-valid luxel centres by projected point-in-polygon testing;
- copies each actual source material used by the target chart, preserving its surface graph, adds a white target Shader AOV, and renders it under a known Sun while all cloned map lights are disabled;
- reports the imported-material-under-known-Sun Combined and AOV EXR statistics and tagged sample centres.
- restores polygon material assignments and map-light visibility in `finally`; all operations remain in the temporary scene.

CI run `46551812753` completed successfully: compile, standalone tests, version read, package assembly and installer upload all passed. Artifact ID `15442045260`, artifact digest `sha256:9630361e7a5ebf56e00d384d5d6e121cde2b2004d1cb74adbb0b53eb29a3d033`, installer download page: `https://github.com/ChnuckiErdbeer/Quake-Surface-Studio/actions/runs/46551812753/artifacts/15442045260`. Artifact is labeled 0.21.28 but is experimental branch content.

Next required user runtime test: install this artifact, rerun `manual_eevee_chart_capture_probe.py` on E1M1 in Blender 5.3, and return the report. Compare geometry-valid centres with known diffuse AOV tagged centres, then compare imported-material-under-known-Sun Combined/AOV against the known diffuse control. Only then decide whether imported material adaptation or light conversion is the necessary capture fix. No atlas integration, production bake path, Cycles changes, external ericw-tools changes, or internal CPU solver removal have been made.


## 2026-12-01 — E1M1 imported-material probe result (Blender 5.3.0)

### User runtime result

The user ran commit `c8842eecc02f71616cf19a3fe1a4361269b571ec` on `e1m1.bsp_QSS` in Blender 5.3.0. The largest chart had 21 faces and a 59×39 grid (2,301 rectangular chart positions), captured at 63×43 pixels. The scene cloned 254 map objects; 2,703 charts were available. Production atlas was not modified; outputs were 32-bit OpenEXR.

- Geometry coverage estimate: **892/2,301** grid centres lie inside projected target polygons; **1,409** positions are empty chart rectangle space.
- Known diffuse control under a test Sun: Combined RGB min/mean/max **0 / 0.308309 / 1.03516**; AOV **0 / 0.297924 / 1**; **798/2,301** centres tagged. That is **798/892 (89.5%)** of the geometry-valid estimate. The remaining 94 projected-polygon centres are not yet explained; investigate raster/sample-centre alignment, polygon-edge coverage, overlaps and occlusion before treating the estimate as exact raster coverage.
- The three target source materials were slots 7, 21 and 48: `QSS_007_tech04_1`, `QSS_021_tech07_2`, and `QSS_048_twall5_3`. All report `qss_surface_policy=RENDER`, `render_method=DITHERED`, seven nodes and a Principled BSDF connected to Material Output.
- Imported materials copied from those slots and rendered under a known Sun, with the cloned map lights disabled, produced Combined RGB min/mean/max **0 / 0.000492704 / 0.00617218**. Their AOV produced **0 / 0.297924 / 1** and tagged the same **798/2,301** centres.
- The ordinary capture with the imported map-light setup restored still produced Combined and AOV RGB **0 / 0 / 0**, with 0 centres tagged. The map-light inventory reported 224 POINT lights (all enabled, energy 0.379871/254.624/2318.55 min/mean/max) and 28 SPOT lights (all enabled; 20 zero-energy; energy 0/4637.37/18548.4). The imported-material controlled test reports 253 map/test lights disabled while its known Sun is used.
- All 103 target vertices were in front of and inside the camera frame; projected bounds were approximately (2,2)–(60,40), and target face normal alignment with camera +Z was 0.999999997. Capture scene had one mesh and 252 imported map lights. The visibility/emission diagnostic remained non-black (0 / 0.109237 / 1).

### Interpretation — what this proves

1. **Chart framing and target geometry are sound for this chart.** The camera sees the target mesh, and the controlled diffuse material reaches 798 sample centres.
2. **The target-face AOV is working on the copied imported materials too.** The imported-material-under-Sun AOV statistics and tagged count match the known diffuse control. The earlier conclusion that the imported-material AOV path itself was wholly broken is superseded by this result.
3. **The imported material surface shading is the current primary suspect.** With map lights disabled and a known Sun present, copied imported materials return nonzero but extremely dim Combined output: mean 0.000492704 versus 0.308309 for the known diffuse control (about 626× lower mean across the capture image). This isolates the near-black result from the imported map lights. It does not yet identify whether the cause is texture/base-colour values, image colour-space interpretation, Principled inputs, alpha/transparency, normals, or another source-material graph property.
4. **The original 0/0/0 capture is a second problem to keep separate.** With the imported map-light setup restored, its normal Combined/AOV pass remains black. The known-Sun comparison says the copied material path can emit a valid AOV and a very dim Combined image, but does not yet explain why the ordinary pass loses the target AOV entirely. Check the original capture render state/AOV routing and restored light/world configuration independently.
5. The 1,409 empty rectangle positions are not failed receiver luxels. The geometry-based 892 count is a projected polygon estimate, while 798 is the measured raster/AOV sample count. Do not silently fill either the 1,409 empty positions or the 94 estimate-versus-raster discrepancy as black lighting.

### Next probe — isolate material albedo from lighting

Inspect the three source node trees and report for each texture/image node: image datablock and missing-image status, image colour space, interpolation, UV input/link, and representative pixel/value range where safely measurable. Report Principled Base Color source/link and scalar inputs (Metallic, Roughness, Alpha, IOR/coat as relevant), plus any alpha/transparency links and material surface/blend settings. In the disposable scene, render a target-material **unlit/emission diagnostic driven by the imported material's evaluated Base Color/albedo** (not a replacement flat colour), with a matching AOV; compare it with the known-grey control. Also capture a simple per-material flat/emission result for slots 7, 21 and 48 so one bad material cannot hide the others.

Keep the original scene, source materials, imported lights and production atlas untouched. Continue to fail closed on invalid/missing receiver samples. Do not integrate atlas writes yet. The ordinary restored-light capture should remain a separately reported diagnostic so material albedo and original map-light/AOV routing are not conflated.

The user asked to retain the current communication character: clear Quake-engineering analysis delivered with friendly gaming-magazine energy. Keep that voice in explanations and handoff updates.


## 2026-12-01 — Per-material unlit Base Color diagnostic implemented

Code commit: `78c04a61b5223c489f7c7c87d6b72dd9cd96eefa` on `feature/eevee-chart-lightmap-bake`.

### New measurements

The capture probe now prints, for each chart material slot:
- active Material Output Surface shader and identified Principled BSDF;
- Principled Base Color default and its upstream source node/socket, plus Metallic, Roughness, Alpha, IOR and Coat Weight values and their input links where those sockets exist;
- every Image Texture node's image datablock name, size, source, colour space, alpha mode, packed/file state, filepath, interpolation, projection, extension, Vector input (including UV Map name if present), and a bounded 16×16 representative RGB pixel sample;
- a per-material unlit capture: a temporary copy of the source material keeps the original texture/procedural input network, but the active output is replaced with Emission driven by the Principled Base Color. The material is forced opaque and Principled Alpha is deliberately ignored, because this pass isolates albedo rather than coverage/transparency. A white target AOV tags the selected source slot; other faces within the target chart emit black and write a black AOV. Each source material gets its own pair of OpenEXR outputs and a tagged-luxel RGB sample summary.

The new capture hides the cloned imported lights while rendering the unlit materials. It restores all chart polygon material assignments and prior map-light render visibility in a `finally` block. Source materials, original map, Cycles workflows and production lightmap atlas are not changed. The previous known-diffuse and imported-material-under-known-Sun tests and the ordinary restored-light Combined/AOV pass remain separately reported.

### Build and verification

- Version: SLOPGATE `0.21.28`.
- Source commit: `78c04a61b5223c489f7c7c87d6b72dd9cd96eefa`.
- Push CI run `46555548441`: success. Python compile, standalone unit tests, version read, Blender folder assembly and upload passed.
- Artifact: `Quake-Surface-Studio-v0.21.28-Blender-Install`, ID `15442543364`, 360,025 bytes; digest `sha256:40bec069dfd4c7d9fe49921437aac4792b431d13953f6e11b1a055cd8dd16118`.
- Download: https://github.com/ChnuckiErdbeer/Quake-Surface-Studio/actions/runs/46555548441/artifacts/15442543364
- CI package assembly checks `dist/quake_surface_studio/__init__.py` exists before upload.
- PR CI run `46555556585` was still in progress at the time of this note.
- Runtime verification: not run by the assistant. The new per-material node-copy, image-sampling and Eevee emission renders still require the user's Blender 5.3 run.

### Next test and reading the result

Run the existing `tests/manual_eevee_chart_capture_probe.py` on E1M1; it now invokes the expanded diagnostics automatically. Compare each slot's **tagged RGB** statistics and EXR against the earlier known-grey baseline. The albedo output ignores source alpha intentionally; therefore it does not validate cutout/transparent coverage. Check the reported original Alpha links and material render method separately. If albedo is dark, investigate image pixel data and colour-space conversion; if albedo looks healthy but direct-light Combined remains dark, inspect Principled lighting inputs/material setup. The ordinary restored-light AOV remains a separate issue and must not be conflated with albedo. Keep all invalid or missing luxels fail-closed and do not write to the production atlas.

## 2026-12-01 — Corrected albedo source and live-material test

### User report and corrected interpretation

Blender 5.3.0 E1M1 report for slots 7, 21 and 48 showed Principled Base Color unlinked, default (0,0,0,1), and image nodes with packed Quake textures. Sampled texture RGB means were 0.170792 (tech04_1), 0.238337 (tech07_2) and 0.0992953 (twall5_3). Previous unlit Base Color output was zero for all slots.

This result was initially misinterpreted. Source inspection of addon.py shows it is the intentional Original/Baked preview graph: _install_lightmap_nodes() locates the base texture and lightmap images, multiplies them, routes the product to Principled Emission, and explicitly sets Principled Base Color black so Blender scene lighting cannot relight a baked Quake lightmap. Therefore the prior probe measured the wrong socket. The black albedo result is a diagnostic bug, not proof of black source textures or broken source materials. Withdraw that earlier conclusion.

The same report: 892/2301 chart centres geometrically inside projected target polygons; known-grey AOV tags 798/892 (89.5%) of those estimated valid centres. Remaining 94 require separate raster/edge/occlusion accounting. Ordinary restored-light capture remains Combined/AOV all zero and unresolved.

### Corrective diagnostic implementation

Commit 3772ca2dc3e0ef10d1f47e94b9e914680e40b2cd on feature/eevee-chart-lightmap-bake:
- Source texture lookup now prefers image-node custom role qss_role=base_texture, with fallbacks excluding lightmap and matching QSS_TEX_ image names.
- Per-slot unlit albedo copy routes the actual base texture Image Texture Color output directly to Emission, bypassing the baked-lightmap multiply and Principled Base Color. It continues to ignore alpha intentionally for this colour-only pass.
- Material report now includes each image node's QSS role and destinations of its Color output, clarifying which shader input the texture actually drives.
- Controlled known-Sun imported-material test now uses a temporary live/diffuse copy: base texture connected to Principled Base Color, baked Emission path disconnected/zeroed. This tests the intended real-time shader state rather than the baked preview state.
- Reports current object qss_preview_mode.
- All modifications are to disposable material copies in the capture scene. Original material graphs, imported map, scene state and production atlas remain unchanged.

CI for this commit is pending at time of note; no Blender 5.3 runtime verification yet. After CI artifact is available, rerun the same manual E1M1 probe. Compare per-slot albedo output, live/diffuse known-Sun output, and ordinary restored-light capture as three separate measurements.

### Corrective build verification

- Commit: 3772ca2dc3e0ef10d1f47e94b9e914680e40b2cd; add-on 0.21.28.
- Push CI run 46557692986: success, including Python compile, standalone tests, version read, package assembly and upload.
- PR CI run 46557701591: success.
- Artifact ID 15443998124; 360,720 bytes; sha256:606e372ba250e6b50a8ff450583d1cfab30d905083d3ca00b8b29641cecb6093.
- Installer: https://github.com/ChnuckiErdbeer/Quake-Surface-Studio/actions/runs/46557692986/artifacts/15443998124
- Package root verified by CI as dist/quake_surface_studio/__init__.py.
- Runtime verification: not run by assistant; Blender 5.3 manual probe is still required.

## 2026-12-01 — Blender 5.3 tuple/material append fix

User-reported failure on 3772ca2: TypeError from IDMaterials.append() because _render_original_material_under_test_sun() appended the tuple returned by _make_realtime_material_aov_copy(). Fixed in 4d492ea9d705efb16d0d7028c448e2f4cdfbf131 by unpacking (realtime_material, material_info), appending only the Material datablock, retaining metadata for the report. Diagnostic only; source state and production atlas untouched.

CI: run 46559340824 success; compile, standalone tests, version read, package assembly and artifact upload passed. Add-on 0.21.28. Artifact 15445700240, 360829 bytes, sha256:45cf34f85a59f4d5f511feb6d51c1ad7c72c79b510f2859604dd00d7b77e932e. Installer: https://github.com/ChnuckiErdbeer/Quake-Surface-Studio/actions/runs/46559340824/artifacts/15445700240. No assistant-side Blender runtime verification; rerun manual E1M1 probe on Blender 5.3.

## 2026-12-01 — E1M1 source-preview result and material-slot remap fix

User's Blender 5.3 report (preview mode `source`) confirms target faces use source material slots 7/21/48. Base texture Color outputs feed `Mix (Legacy).Color1`, lightmap Color outputs feed `Color2`. The black Principled Base Color is intentional in baked preview mode. Known diffuse control tags 798/892 projected geometry-valid centres. Temporary live/diffuse copies under a known Sun also tag 798 and produce nonzero Combined output (mean 0.00902345, max 0.078125). Per-slot unlit capture tags slot 7=306, slot 21=0, slot 48=430; do not infer slot-21 texture pixels are black from zero tagged luxels, because this is a sampling/coverage count, not the packed image's pixel statistic.

Ordinary instrumented capture remains entirely black and reports target material indices [1], inconsistent with source slots 7/21/48. Root cause found in `_instrument_mesh_object()`: it cleared duplicate mesh material slots before reading polygon material_index values. Slot removal can reset/clamp indices, collapsing all faces to source slot 0. Commit `2e184560fc27a6eacc3559f8fb699746c3270d8e` now snapshots all polygon indices before clearing slots, then maps saved source indices to temporary AOV variants. Adds a slot audit (all-face and target-face counts by original slot, plus source→target variant map) to the report. Source BSP/materials and production atlas remain untouched.

CI: push run 46561404375 passed compile, standalone tests, version read, package assembly and artifact upload. Add-on 0.21.28. Artifact 15445782429; 361470 bytes; sha256:bbb09cb7fa7c73455fbea5db5e754c99b67afbc886d2631da1864f53ab503cf9. Installer: https://github.com/ChnuckiErdbeer/Quake-Surface-Studio/actions/runs/46561404375/artifacts/15445782429. Package root verified as quake_surface_studio/__init__.py. Assistant has not run Blender runtime validation; user must rerun the E1M1 probe.


## 2026-12-01 — E1M1 material-slot remap fix confirmed by Blender 5.3

### User runtime result

User ran the slot-remap diagnostic on Blender 5.3.0, active map `e1m1.bsp_QSS.001`, preview mode `source`. The 21 target faces use original source material slots 7, 21 and 48 (16, 2 and 3 target faces respectively). The diagnostic now reports target polygon indices `[15, 43, 97]` and mapping `{'21': 43, '48': 97, '7': 15}`. This confirms that the earlier slot collapse to material index [1] is fixed in the disposable capture mesh.

The chart is 59×39=2,301 rectangular positions. Projected point-in-polygon geometry estimate remains 892 receiver centres; 1,409 are empty chart-rectangle positions. The known-grey AOV tags 798 centres (798/892 of the geometric estimate). The ordinary instrumented capture now also tags 798/2,301, reports 1,503 untagged/occluded/outside positions, and has nonzero Combined RGB (min/mean/max 0 / 0.00282889 / 0.0241241) and AOV RGB (0 / 0.297924 / 1). The old all-black ordinary Combined/AOV result is resolved for this chart by the slot-remap fix.

### Material interpretation and revised brightness diagnosis

The source texture and lightmap graph is consistent with the earlier source inspection: each base texture image Color feeds `Mix (Legacy).Color1`; each lightmap Color feeds `Color2`. Principled Base Color remains intentionally unlinked/black in source/baked preview mode; it is not the base albedo channel.

The temporary live/diffuse material copies under the known Sun now produce Combined mean 0.00233743 and max 0.0241241, while the known-grey control produces mean 0.00236574 and max 0.0241241. These whole-image means are now very similar. This supersedes the earlier pre-slot-fix 626× darkness comparison; that comparison was confounded by broken source-slot mapping and should not be used to diagnose imported material albedo.

The known-grey control itself is much dimmer than the earlier pre-slot-fix run (mean 0.00236574 here vs 0.308309 previously). A plausible explanation is that the corrected slot mapping restores the real map's non-target surfaces and they now correctly participate in visibility/shadowing. This is only a hypothesis: the report does not yet isolate direct shadowing, Sun orientation/energy, surface normals or other Eevee light settings. Whole-image statistics include the empty chart region and should not be interpreted as mean receiver luxel brightness.

Per-slot unlit base texture captures: slot 7 tags 306 centres, tagged RGB mean 0.024968; slot 21 tags 0, mean 0; slot 48 tags 430, mean 0.0109611. The zero tagged count for slot 21 does not prove its image data is black; it can be a sampling/visibility outcome. The ordinary capture now tags 798 total, matching the known-grey AOV count.

Imported map light inventory: 224 POINT lights, all render-enabled, energy min/mean/max 0.379871/254.624/2318.55; 28 SPOT lights, all enabled, 20 zero-energy, energy min/mean/max 0/4637.37/18548.4. The known-Sun controls disable all imported map lights, so map-light conversion is not part of those controlled comparisons.

### Next diagnostic implementation

Commit `a2c1e9635cf9bffb6b10424b7ad2eba74cc67d73` extends the probe with:
- `_tagged_luxel_rgb_statistics()`: samples RGB and luminance only where the target AOV mask tags a chart luxel; reports tagged count and min/mean/max RGB/luminance, non-finite and out-of-bounds counts.
- A second known-grey control render with the same test Sun but `Light.use_shadow=False`. It reuses the same scene, geometry, material and target AOV; only the Sun shadow toggle changes. The original `use_shadow` value is restored in a `finally` block.
- Report lines for shadow-on and shadow-off full-image statistics and shadow-off tagged-centre luminance, plus the number of projected geometry-valid centres not tagged by the normal capture.
- More accurate wording for total diagnostic capture time (the probe performs several passes, not just two).

The purpose is to distinguish map-geometry shadowing from low Sun energy/orientation or another Eevee lighting issue. Compare the **tagged-centre luminance**, not just full-image means. If the no-shadow pass becomes much brighter, geometry shadows/occlusion are the leading cause. If it stays equally dim, investigate the test Sun direction/energy, normal orientation and Eevee light settings. No production atlas modification or bake integration is made.

### CI and runtime status

- Source commit: `a2c1e9635cf9bffb6b10424b7ad2eba74cc67d73`.
- Push workflow: `46563878476`, still in progress at the time this note was written.
- Installer artifact and checksum: not yet available/verified.
- Blender runtime test: not yet run by the user for this commit.
- Production atlas: not modified by the reported probe.


### Diagnostic build CI completion — commit a2c1e963

Push workflow `46563878476` completed successfully. Job `unittest` passed Python module compilation, all 335 standalone tests, version read, Blender add-on package assembly, and installer artifact upload. The workflow log explicitly checked `test -f dist/quake_surface_studio/__init__.py`. Artifact: `Quake-Surface-Studio-v0.21.28-Blender-Install`, ID `15446412776`, size 362,276 bytes, SHA-256 `cb69755bb5e835683b74ab4a3126ea2fe54c18faccc99c241cd47e7920ae612d`, expires 2027-03-01. Download: https://github.com/ChnuckiErdbeer/Quake-Surface-Studio/actions/runs/46563878476/artifacts/15446412776 . This verifies CI/package assembly only; no Blender 5.3 runtime test has been performed for commit a2c1e963.


## 2026-12-01 — Clarification: previously identified source of lost static-world light

The project has already identified a concrete photon-stealing mechanism in the earlier Cycles bake investigation: **inline brush models (moving/door/platform/train/secret-door-type bmodels) were being treated as static shadow casters**, blocking light from reaching world-model receivers.

Evidence and implementation history:
- In the 2026-11-14 user comparison of SLOPGATE Cycles lighting against ericw, the user identified moving brush entities (doors/platforms/etc.) incorrectly occluding light.
- SLOPGATE 0.21.8 introduced a per-material Light Path shadow-ray transparency variant, but the bake operator replaced every material Surface with a plain Diffuse BSDF, bypassing that display graph during the actual bake.
- SLOPGATE 0.21.9 added the same shadow-ray policy to the temporary bake material override. The user tested Blender 5.3 and confirmed lighting on movable objects now worked for the tested map.
- The user later reported secret doors did not receive the same behavior. The handoff then identified the weakness: 0.21.9 used a hard-coded classname whitelist.
- ericw's actual policy is entity-key based and applies to any inline brush model, independent of classname. World geometry is an occluder by default; inline bmodels do not block lighting rays by default. `_shadow 1` opts into full shadow casting; `_shadow -1` disables it. `_shadowself`, `_shadowworldonly`, and `_switchableshadow` are distinct policies with additional model-aware ray-filter semantics.
- SLOPGATE 0.21.10 replaced the classname whitelist with `bsp.inline_model_shadow_policy(entity)`, resolving BSP inline model IDs to their owning entities. Current source uses the generic policy; `_shadowself`, `_shadowworldonly` and `_switchableshadow` are detected but conservatively treated as non-blocking until exact source-model/hit-model filtering is implemented.

**Important distinction for the active Eevee chart experiment:** This prior Cycles issue is a known source of static-world light loss, and is a strong suspect for the new low-brightness world-chart capture because the disposable capture scene contains the full BSP geometry, including inline-model faces. But the latest E1M1 chart report does not yet prove that these bmodels are responsible for its low test-Sun brightness. Commit `a2c1e9635cf9bffb6b10424b7ad2eba74cc67d73` adds a test-Sun shadow-off comparison, which can establish whether scene shadows generally cause the dim result. Because that comparison disables all test-Sun shadows, it will not by itself isolate inline bmodels from ordinary world geometry. If the shadow-off result is much brighter, the follow-up should compare full geometry against a disposable capture with inline-model faces excluded as shadow casters while retaining world-model geometry. Do not frame the question as an entirely unknown lighting problem; the established bmodel shadow-policy history must guide the next test.

The known 0.21.9 user confirmation applies to the tested Cycles mover case; it is not proof that all Quake mover classes, special ericw shadow keys, or the new Eevee chart-capture backend are correct. Preserve that boundary.


## 2026-12-01 — Eevee capture now applies Quake/ericw inline-model shadow policy

### Implementation

The previous Eevee chart capture cloned the BSP mesh as one renderable object. Although the importer had already assigned inline-model material variants for the Cycles shadow-ray path, Eevee capture had not explicitly enforced the model-level shadow policy. The capture now builds a separate temporary **shadow-only proxy** from the disposable BSP copy:

- The visible BSP capture object is set to `visible_shadow = False`.
- The proxy uses Blender 5.3 Eevee ray visibility: `visible_camera = False`, `visible_shadow = True`. The real map remains camera-visible; the proxy contributes only shadowing.
- The proxy retains world-model (model 0) faces.
- Inline bmodel faces are retained only when `bsp.inline_model_shadow_policy(entity)` resolves to `all` (for example `_shadow 1`). Default inline models and `_shadow -1` are excluded from shadow casting. Unmapped model IDs are conservatively excluded and reported.
- Material surface policy is also applied to the proxy: ordinary render surfaces and `NODRAW_BLOCKER` / blocklight remain shadow casters; compiler-only `NODRAW` faces are removed.
- The proxy is built from a BMesh copy of the temporary capture mesh. It does not modify the source BSP object or production atlas. Temporary proxy mesh datablocks are included in capture cleanup.
- Probe output reports retained proxy face count, inline faces excluded by policy, NODRAW faces excluded, caster model IDs and unmapped model IDs.
- Added pure BSP helper `inline_model_shadow_caster_ids()` and tests for default inline exclusion, explicit `_shadow 1`, world-model retention and unmapped-model fail-closed behavior.

This uses Blender 5.3's documented object ray-visibility controls (camera and shadow) rather than relying on a Cycles-only shader Light Path material trick. Blender API/manual references: `bpy.types.Object.visible_camera` and Eevee Object Properties → Visibility → Ray Visibility. The special ericw modes `_shadowself`, `_shadowworldonly` and `_switchableshadow` are still conservatively excluded from the static-world shadow proxy; exact receiver/source-model filtering for those modes is not implemented.

### Build and verification

- Source commit: `77bbf1c7b7b3e8dc78685bef3465e4efb90bcf50`.
- Changed files: `bsp.py`, `eevee_lightmap_bake.py`, `tests/test_bsp29.py`.
- CI run: `46566245598`, job `unittest` succeeded; 337 standalone tests passed; Python compilation and package assembly passed; CI verified `dist/quake_surface_studio/__init__.py`.
- Blender installer artifact: ID `15447428623`, name `Quake-Surface-Studio-v0.21.28-Blender-Install`, size 364,105 bytes, SHA-256 `602cc3b44734f197b541a457cad08b59b2c21b8f966c841ceb4813b21a724c91`. Download: https://github.com/ChnuckiErdbeer/Quake-Surface-Studio/actions/runs/46566245598/artifacts/15447428623
- Blender 5.3 runtime verification of the new proxy has **not** yet been performed. Do not claim the Eevee lighting fix is confirmed until the user runs the E1M1 chart probe with this build.

### Required confirmation probe

Run the same one-chart E1M1 test. Check that the report shows world model 0 in the proxy, expected inline model IDs excluded by policy, and no unmapped model IDs (or investigate any that appear). Compare tagged-luxel luminance against the previous ordinary capture (mean tagged luminance `0.0019226`) and, if the no-shadow control is present, compare shadow-on/off tagged-centre luminance. The production atlas must remain untouched. If the proxy construction raises a Blender API/BMesh error, fix that before interpreting lighting values. A brighter result supports the bmodel policy diagnosis; a similar result means this known shadow issue is corrected in the capture path but another cause of low brightness remains.


## 2026-12-01 — E1M1 shadow-proxy probe: current receiver geometry self-shadowing is the leading cause

### User Blender 5.3 runtime report

The user ran commit `77bbf1c7b7b3e8dc78685bef3465e4efb90bcf50` on E1M1. The Eevee shadow proxy was built successfully:
- Shadow proxy faces: 6,148.
- Inline-model faces excluded by ericw policy: 457.
- Shadow-casting BSP model IDs: `[0]` (world model only).
- Unmapped inline model IDs: none.
- Capture scene contains 2 meshes (visible receiver BSP copy plus shadow proxy).
- Production atlas: not modified.

The known diffuse control's AOV still tags 798 chart luxel centres. The critical paired measurement:
- With Sun shadows enabled, known-grey tagged-centre mean luminance = `0.000351049` according to the report's min/mean/max line? **Correction:** that line is `min=0.000351049, mean=0.000317509, max=0.0221111` as printed in the user's report; min/mean ordering should be preserved exactly as labelled by the report. (The overall line says min/mean/max.)
- With Sun shadows disabled, tagged-centre luminance min/mean/max = `0.522949 / 0.984453 / 1.03516`.
- Thus the no-shadow mean is roughly 3,100× the shadow-on mean. The imported live-material shadow-on tagged-centre mean is `0.000275203`.
- The proxy has already excluded all 457 inline-model faces and allows only world model 0 to cast shadows. Therefore this test does **not** implicate inline bmodels as the remaining source of this near-black shadow-on result.
- The proxy still contained the 21 current chart receiver faces. It is an exact geometry duplicate of the visible receiver mesh, and it can cast those same receiver faces' shadows onto the coincident visible receiver surface. The dramatic shadow-on/off delta makes receiver self-shadowing / shadow-map acne from those duplicated target faces the leading diagnosis. This is a strong inference from the paired measurement, not yet runtime-confirmed until the target faces are removed from the proxy and retested.

The older Cycles inline-bmodel photon-loss bug remains a real, separately user-confirmed issue for its tested case. But it is not the explanation for the current Eevee result: the Eevee proxy already excludes inline models and remains very dark with world-only shadows enabled.

### Corrective implementation

Commits on `feature/eevee-chart-lightmap-bake`:
- `e795d3c609a591bf3c6e598723f16232652dfdc2`: adds pure `bsp.eevee_shadow_proxy_face_mask()`, combining model policy, Quake surface shadow policy and receiver-face exclusions.
- `055d1068bf53d785263ce210365527d30c06843c`: adds tests confirming current receiver faces are removed, default inline models remain excluded, explicit `_shadow 1` models remain eligible, surface-policy blockers are respected, and metadata length mismatch fails.
- `893b12fcd4528174a012a51d76a948e1556743e7`: Eevee shadow proxy receives `target_polygon_indices` and excludes the current chart's 21 receiver faces from its own shadow proxy. World model geometry outside the chart remains as the occluder; other inline models continue to obey ericw policy. Probe output now reports receiver-chart faces excluded and surface-policy faces excluded.

This is capture-scene-only geometry. It does not modify the source BSP, original map object, production atlas, Cycles bake implementation or ericw integration. It preserves world geometry outside the active receiver chart as shadow casters. Special ericw modes remain conservatively non-shadowing until model-aware source/hit filtering exists.

### Verification status

- Previous shadow-proxy build `77bbf1c7b7b3e8dc78685bef3465e4efb90bcf50`: CI run `46566245598` succeeded; 337 standalone tests passed; Blender package assembly verified `dist/quake_surface_studio/__init__.py`. Artifact ID `15447428623`, size 364,105 bytes, SHA-256 `602cc3b44734f197b541a457cad08b59b2c21b8f966c841ceb4813b21a724c91`.
- Corrective receiver-self-shadow exclusion build source commit: `893b12fcd4528174a012a51d76a948e1556743e7`.
- CI for that exact commit was queued/in progress when this note was written. Do not distribute or claim the new build passes until the exact-head workflow completes and its artifact/package layout is checked.
- Blender runtime validation of the receiver exclusion remains pending. Re-run the same one-chart E1M1 probe. The key expected new line is `Receiver chart faces excluded from their own shadow proxy: 21`. Compare known diffuse tagged-centre luminance with the previous shadow-on mean `0.000317509`. If it rises materially while retaining world occlusion, the self-shadow diagnosis is confirmed. If it stays dark, investigate legitimate world-geometry occlusion, Sun direction/bias and shadow-map precision next.
- Production atlas must remain untouched. Missing samples continue to fail closed; do not black-fill.


### Follow-up correction — report statistic consistency and CI test expectations

The user's shadow-on tagged-centre luminance line is printed as min/mean/max `0.000351049 / 0.000317509 / 0.0221111`. Its first value is greater than its mean, which is mathematically impossible for a min/mean/max triple. Do not quote the roughly 3,100× ratio derived from that shadow-on mean as a verified measurement until the probe is rerun and the discrepancy explained. The paired whole-image Combined means are internally plausible (`0.00236574` with shadows vs `0.310637` without shadows, about 131×), and the shadowless tagged-centre stats are internally ordered (`0.522949 / 0.984453 / 1.03516`). The directional evidence remains strong that shadow visibility is responsible for most of the brightness loss, but exact tagged-centre attenuation needs a corrected/repeated report.

The first CI run for receiver-face exclusion failed one new standalone test because its expected category counts did not follow the helper's intentional priority order: an inline face excluded by model shadow policy is counted as an inline-model exclusion before checking its surface flag. The implementation and compilation passed. The test expectation was corrected in commit `5d1ae458f698382d598c781f1fff75a7f0169089`; the workflow for this exact commit has not yet been verified at the time of this note. Do not use the failed `893b12f` installer (none was produced) and do not claim the corrected build is CI-green until exact-head CI succeeds.


### Corrected receiver-self-shadow build — CI verified

The shadow proxy's current-chart receiver-face exclusion is included in source commit `893b12fcd4528174a012a51d76a948e1556743e7`; the final test correction is commit `5d1ae458f698382d598c781f1fff75a7f0169089`. The two exact-head GitHub Actions runs `46567957992` (push) and `46567952389` (PR) both succeeded. Each ran Python compilation, **339 standalone tests**, add-on version read, package assembly and artifact upload. The workflow explicitly checked `dist/quake_surface_studio/__init__.py`.

Installer: `Quake-Surface-Studio-v0.21.28-Blender-Install`, artifact ID `15448328365`, size 364,898 bytes, SHA-256 `89576338ddfcbe3c9c183a8e24afce3c25e1358ed6dada2647d30563d86bcd95`, expires 2027-03-01. Download: https://github.com/ChnuckiErdbeer/Quake-Surface-Studio/actions/runs/46567957992/artifacts/15448328365 . This is CI/package verification only; the user must still run this build in Blender 5.3. The earlier failed CI runs for the first receiver-exclusion test were caused by an incorrect expected diagnostic category count and produced no install artifact; the test was corrected and both subsequent exact-head runs passed.

## 2026-12-01 — E1M1 receiver-face exclusion retest

The user ran the receiver-exclusion build in Blender 5.3.0 on E1M1, chart 1 (world model 0; atlas origin 314,0). The report confirms:
- Target chart contains 21 faces and the shadow proxy excludes exactly 21 receiver faces.
- Proxy size is 6,127 faces; 457 inline-model faces are excluded by ericw policy.
- Shadow-casting model IDs: [0]; unmapped inline model IDs: none.
- Production atlas: NOT MODIFIED.
- 798 sample centres tagged out of 2,301 grid positions. Independent geometric projection finds 892 centres inside receiver polygons; 94 of those are not tagged. 1,409 chart rectangle positions are empty.
- No out-of-bounds or non-finite samples.

### Main result: receiver self-shadow diagnosis confirmed for this chart

Known diffuse tagged-centre mean luminance is 0.944983 with Sun shadows enabled and 0.984453 with Sun shadows disabled. The shadow-enabled mean is now close to the shadowless control; the catastrophic attenuation from the preceding probe is gone after excluding the exact receiver faces from the shadow proxy. The minimum remains 0, so some individual samples may still be occluded. This is one chart's runtime confirmation, not broad map validation.

### Material values: interpret in linear space

Source base-texture images are tagged sRGB, while the probe writes 32-bit scene-linear EXR. The diagnostic source-buffer mean for slot 7 is 0.170792 (sRGB encoded); applying the sRGB transfer function gives about 0.02472 linear, near the captured unlit albedo mean 0.024968. Slot 48's 0.0992953 maps to about 0.00991 linear, near its captured 0.010961. This strongly suggests the low albedo EXR values are expected colour-space conversion plus dark Quake albedo, not an unexplained 6–10× capture loss. The comparison to a neutral-grey Principled control is not a valid expectation for those textures.

Slot 21 contains only two target faces and records zero tagged centres in its per-slot albedo pass. Treat this as a coverage/sub-luxel question until tested; do not label it a broken texture shader.

### Do not misread the final Combined pass

The report states Current SLOPGATE preview mode = source. The final ordinary Combined render retains that source-preview material graph and is not the live/diffuse bake path. The imported-material test under a deterministic Sun explicitly replaces the temporary copies with diffuse/live material graphs; its tagged-centre luminance mean is 0.0277898. That value is plausible for the dark, linearized Quake textures and should not be compared directly to the 0.65-grey control.

### Next probe

Add a luxel-centre visibility measurement to the target-emission diagnostic. Count projected geometry-valid centres that are visibly covered by the receiver emission, then compare with AOV-tagged centres. This will separate real camera occlusion from AOV/material tagging loss for the 94 missing positions. Retain the strict rule: no production atlas writes and no silent black fill. Test more than one chart before integrating the capture into the bake operator.

### Follow-up diagnostic build — SLOPGATE 0.21.29

Source commit: ee131174661de45d4306e5282a4619d07a978a4c. This adds a second AOV render to the target-emission visibility diagnostic and samples it at the same chart luxel centres as the normal capture AOV. The report now shows:
- target-emission visibility AOV tagged centres;
- projected geometry-valid centres missed by the emission visibility AOV;
- normal capture AOV tagged centres;
- the difference between the two counts;
- a separate visibility-AOV EXR path.

Interpretation: if emission visibility tags more centres than the normal capture AOV, the ordinary material/AOV path is losing pixels; if both counts are similarly low, camera occlusion is the stronger explanation. The diagnostic remains disposable-scene-only and does not write to the production atlas.

The add-on version is 0.21.29. The first CI attempt at commit 7d4efa5881702a022b6987099be3bf67fa7cb7a6 failed one existing test because the sidebar constant still displayed 0.21.28. Commit ee131174661de45d4306e5282a4619d07a978a4c aligned ADDON_VERSION with bl_info; no rendering test failed.

Exact-head CI for ee131174661de45d4306e5282a4619d07a978a4c:
- Push run 46569932410: success.
- PR run 46569938672: success.
- 339 standalone tests passed; Python module compilation passed.
- Add-on package assembly passed and CI verified dist/quake_surface_studio/__init__.py.
- Installer artifact: Quake-Surface-Studio-v0.21.29-Blender-Install, artifact ID 15449591915, 365,087 bytes, SHA-256 2ccc79e1a14d4f51f07142c41777dff6261b2e21c1d6b5769cfbe335f78c30e, expires 2027-03-01.
- Download: https://github.com/ChnuckiErdbeer/Quake-Surface-Studio/actions/runs/46569932410/artifacts/15449591915

This verifies source CI and package assembly only. No Blender runtime test has yet been reported for the new visibility-AOV diagnostic in 0.21.29.

