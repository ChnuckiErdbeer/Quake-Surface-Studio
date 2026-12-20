# SLOPGATE — AI Project Handoff

**Last reviewed:** 2026-12-02  
**Purpose:** A compact, maintained project and collaboration brief for future assistant sessions. This is an editorial summary, not a verbatim record.

## Read this first

At the start of a new project session, read this file first. Then consult the main conversation archive, ai chat history/Slipgate_Chat_History_Clean.md, whenever a detail needs context, dialogue-level confirmation, technical evidence, or fact-checking.

This brief deliberately compresses the archive. It can become stale. The live repository, current branch, test output and the main archive outrank assumptions in this summary. Always inspect the current branch head and relevant source before modifying code.

The archive filename and some historic headings contain the old spelling “Slipgate”. That is historical. The current product name is **SLOPGATE**. Do not rename or rewrite historic transcript material merely to normalize the old spelling.

## Project identity and purpose

- Product: **SLOPGATE**, a Blender add-on and workflow for Quake BSP map import, texture editing/painting, lighting, map inspection and export.
- Repository: https://github.com/ChnuckiErdbeer/Quake-Surface-Studio
- Current active Eevee development branch: feature/eevee-chart-lightmap-bake (latest inspected add-on version 0.21.36; verified installer source commit 3df9bac63a398d115ac4b31d557e4f17787dcb0b). The branch head may be a subsequent documentation-only commit; inspect current refs before modifying. Other branches contain older or separate work; inspect branch head and manifest rather than relying on a branch name.
- Target interactive environment: Blender 5.3 on Linux.
- Target map format: Quake 1 BSP29. Target engines include Ironwail and the Quake 2021 rerelease; validate each independently.
- The add-on's package folder and internal identifiers still use quake_surface_studio / QSS for compatibility. Do not perform a partial global rename. New user-visible branding, log entries and new code labels should use SLOPGATE.
- The scope may grow beyond surface painting; preserve the existing BSP, texture, lighting and export workflows.

## How to work with the user

## Communication voice

Write for game enthusiasts in an informed game-magazine style: lively, clear and technically grounded. Explain rendering and Quake-specific jargon when it first matters. Avoid exaggerated role-play, invented developer personas, and imitation of named people. Keep the engineering precise; clearly distinguish source inspection, automated tests, user-reported runtime results and unverified hypotheses.

1. **Do not remove existing functionality, controls, operators, settings or workflows without explicit permission.** If a change might retire or replace a feature, ask first. The user has explicitly allowed changing or rolling back the recent experimental Cycles attenuation work, but that permission is limited to that lighting experiment.
2. Work incrementally and keep changes organized. The user prefers one coherent task at a time and values accuracy over speculative conclusions.
3. Do not ask again for information already present in the conversation archive or current project context.
4. Be direct about what is known, inferred, or unverified. Distinguish source inspection, automated tests, user-reported results and actual interactive verification.
5. Never claim Blender GUI/runtime testing, a Cycles/Eevee render or bake, QBSP compilation, or Ironwail launching succeeded unless that was actually performed. CI and pure-Python tests are not substitutes for those tests.
6. Preserve original dialogue in the main archive. Append new sessions; do not rewrite the historic transcript. Keep this concise handoff updated when decisions or source state materially change.
7. The user wants an **installable Blender ZIP for every new add-on version/build**. For each such build:
   - build from the exact source commit being reported;
   - verify the artifact exists and its package layout contains the installable quake_surface_studio/__init__.py;
   - provide a direct download link;
   - report exact version, source commit, artifact identity/checksum when available, and test status;
   - if CI fails or the artifact cannot be verified, state that plainly and do not offer an unverified archive.
8. Do not promise background work or results later. Complete the task in the current session or state what could not be completed.

## Historical source/build baseline — checked 2026-11-11 (SLOPGATE 0.21.0)

- Repository: https://github.com/ChnuckiErdbeer/Quake-Surface-Studio
- Active branch: fix/v0.11.1-metadata-style-order-test
- Current add-on version: **0.21.0**.
- Exact source commit for the final 0.21.0 package build: 87a1cee7dfc007b177c4b9923e7c2874777e773d (the code implementation commit is 1bd489a941996b1e6951e5e80bcb29ad55717738).
- Successful final QSS Python workflow: run 43006568762; compileall, standalone suite, package assembly and artifact upload passed.
- Install artifact: Quake-Surface-Studio-v0.21.0-Blender-Install, artifact ID 13847848551, 250,878 bytes, 41 ZIP entries.
- SHA-256: 65e6bef6f391d2216ebb9c67fd8ace8e6920499161acce08c12b194b2b9f57c7. ZIP integrity and installable package root verified; expiry 2027-02-09.
- GitHub artifact page: https://github.com/ChnuckiErdbeer/Quake-Surface-Studio/actions/runs/43006568762/artifacts/13847848551
- Runtime validation outstanding: no Blender 5.2 GUI, actual QBSP/VIS, Cycles/Eevee render/bake, or Ironwail run.
- Previous 0.20.9 artifact details are historical.
- Main add-on source: quake_surface_studio (zip me for blender)/addon.py; MAP text-preserving parser/synchronizer: map_sync.py; focused tests: tests/test_map_sync.py. Direct MAP-via-QBSP import was superseded and removed in 0.21.0.
- Successful QSS Python workflow push run: 42997883763. Python compilation, the standalone unit suite, package assembly and artifact upload passed.
- Successful PR-triggered QSS Python run: 42997891885.
- Successful companion converter GUI workflow run: 42997891883.
- Install artifact: Quake-Surface-Studio-v0.20.9-Blender-Install, artifact ID 13844916535, 243,699 bytes.
- Artifact SHA-256: 9876a4092af7f7334e62ec9c7acd351fc09b1780fb4470e801258f724f1f0a60. Artifact expires 2027-02-09.
- Downloaded ZIP was verified: 39 entries, no corrupt member, and the installable package root contains quake_surface_studio/__init__.py.
- **Runtime validation outstanding:** no interactive Blender 5.2 import test, no actual run against the user's ericw QBSP installation, no Cycles/Eevee viewport or bake test, no VIS or Ironwail launch. 0.20.9 is an experimental implementation build, not an official release.
- Version 0.20.8 and its artifact details are historical; 0.20.9 supersedes that baseline.

### Official-release direction

The user wants the currently discussed main features implemented before a cleanup/polish phase and a first official SLOPGATE release. Build coherent features and preserve compatibility now; do not prematurely label experimental builds as official. Once the main features are in place, reserve a dedicated stabilization phase for cleanup, tests, UX/documentation, migration/backward compatibility, and target-environment validation.

## Existing add-on architecture and status

### BSP, textures and painting

- Main add-on source is quake_surface_studio (zip me for blender)/addon.py.
- BSP parsing and geometry/material workflows are split into supporting modules, including bsp.py, lighting.py, color.py and related helpers.
- Imported mesh faces retain their source miptex index as qss_bsp_miptex_id; materials retain source texture names in qss_texture_name. These properties support correct texture export and future per-face classification/filtering.
- Texture painting uses the imported faces/materials and existing UV/image workflows. Preserve per-face mapping, source texture identity and the current export path.
- The user confirmed in Blender that version 0.20.6 baked without visible seams, texture painting worked well, Quick Actions worked, the second-map grey/white tint regression was fixed, the viewport floor grid was hidden, and lighting modes could be switched in Edit Mode but not Texture Paint. These are user-reported checks on 0.20.6, not a blanket validation of 0.20.8.
- The 0.20.7 import-folder and Quake-palette-popup changes had not yet received explicit user confirmation in the last handoff.

### Lighting paths already present

- The “Bake Imported Lights to Lightmap” path is a native Cycles diffuse bake with direct and indirect contributions.
- Preview modes include Cycles-rendered lighting and Live Lights (native Blender lamps / Eevee Next preview).
- The existing **Quake Direct** path is a separate CPU solver that evaluates Quake/ericw-style light contributions. It is not the same thing as the native Blender lamp preview or the recent Cycles light-node experiment. Do not delete or replace Quake Direct as part of simplifying native lamp falloff.
- Imported Quake light parsing is in addon.py, notably _import_bsp_entities(), _entity_spot_direction(), _parse_light_value() and _parse_quake_light_color().
- The current entity importer creates POINT or SPOT Blender lights. It already understands target, mangle and angle for direction; spotlight cone width uses angle (default 40 degrees), with _cone as a fallback, and _softangle for the inner cone transition.
- The importer reads the standard light, _color, delay, wait, _falloff, target, mangle, angle, and _softangle fields. The worldspawn import currently reads _dist, _range, _gamma, _anglescale / _anglesense, _bounce, _bouncescale, _bouncecolorscale and other existing values. Inspect the live parser before relying on this list as exhaustive.
- lighting.py contains the exact Quake/ericw attenuation helpers used by the CPU direct solver, plus blender_live_light_preview_parameters() for a calibrated **native-light approximation**. Keep those paths conceptually separate.

### Experimental Cycles attenuation code to simplify

The most recent lighting experiment added:

- lighting.ericw_cycles_light_falloff_correction() and its tests for delay 0 and delay 5.
- In addon.py: _qss_make_cycles_math_node(), _qss_cycles_falloff_tree_is_owned(), _qss_build_cycles_delay_falloff_nodes() and _qss_update_cycles_delay_falloff().
- The node graph uses a Cycles Light Falloff node and custom math to reproduce the ericw delay-0 and delay-5 radial curves. Eevee ignores this custom light shader graph.
- The native preview helper still exists and returns Blender energy, cutoff-distance and emitter-softness approximations. The custom Cycles graph is layered on top of that path.

The user has now explicitly changed the objective: **do not try to perfectly imitate ericw's render with native Blender lamps for now.** A reasonable next implementation is to remove only the recent native-light Cycles correction graph and its dedicated helper/tests, while retaining the standard native-light approximation and the separate Quake Direct CPU solver. Make that change as a small isolated patch, review all call sites, and do not remove any unrelated lighting/bake features. Do not make that code change until the new entity-key plan is settled.

## Current lighting and MAP workflow design — 2026-11-11 (planned, not implemented)

The latest user clarification supersedes the earlier per-light delay-2 / _sl_type proposal. **Do not add _sl_type.** Existing Quake/ericw entity classnames and keys identify light behavior. A worldspawn key selects the lighting workflow for the whole map.

### Worldspawn lighting mode

Use the exact worldspawn key proposed by the user:

    "_sl_SLOPGATE_lighting" "1"

- Value 1: SLOPGATE-native lighting intended for Cycles.
- Value 2: SLOPGATE-native lighting intended for Eevee.
- Missing, 0, or any other value: rough ericw-light approximation for every light.

Treat 1 or 2 as the map's preferred render engine. Select it as the initial preview/bake engine on import, but do not hard-lock the user out of switching. In native modes, Blender light properties and SLOPGATE keys control the result; per-light delay does not select an ericw attenuation profile. In fallback mode, established ericw keys (delay, wait, light, _falloff, etc.) guide a practical native Blender approximation. Nearby walls/receivers are the priority, not pixel-identical ericw output.

Ignore SLOPGATE-only per-light overrides when the worldspawn mode is absent or not 1/2, so old maps do not accidentally adopt new semantics.

### Reuse existing entity conventions — no type key

- Point: ordinary Quake light entity. ericw accepts entity classnames whose first five letters are "light".
- Spot: an ordinary light entity with target or mangle; reuse angle and _softangle for cone width/transition. targetname retains its established role for switchable lights.
- Sun: a light entity with _sun set to 1, with mangle or target controlling direction. Also support ericw's worldspawn _sunlight / _sun_mangle family for global sunlight where applicable. Do not create duplicate Blender Suns for sky faces.
- Surface / Area: a light entity with _surface naming the texture whose faces emit light. Reuse related existing keys such as _surface_offset, _surface_spotlight and _surflight_group where supported. This is a face-linked emitter template, not an ordinary point light with a new type key.
- Keep _color, light and existing Quake direction/cone keys unchanged for compatibility.

A Blender Sun is a directional object, whereas ericw sunlight is emitted by sky-content faces. Keep sky background and direct sunlight separate. Exclude sky faces from inappropriate lightmap receiving; decide and test separately whether they should cast shadows. Represent the Sun once as a directional source, not duplicated over sky polygons.

### Blender-specific keys

The SLOPGATE namespace is still proposed as _sl_ (single leading underscore, lowercase for per-light keys). The worldspawn selector above retains the exact capitalization proposed by the user. Do not create the FGD yet.

Initial user-proposed keys:
- _sl_temperature: valid range 800–20000 K; when set, enable temperature color.
- _sl_tint: optional tint multiplier for temperature color; neutral white when absent.
- _sl_power: explicit Blender energy override; negative means unset; zero is a valid explicit override.
- _sl_exposure: Blender exposure in EV; neutral default 0.
- _sl_normalize: explicit boolean override; negative means inherit Blender default.
- _sl_radius: negative means inherit; maps to a type-specific source-size property.
- _sl_soft_falloff: explicit boolean override where supported; negative means inherit.

The user wants keys for the other relevant Blender light parameters too. Design a type-aware property registry based on Blender 5.2 POINT, SUN, SPOT and AREA data APIs. Unset keys must leave Blender defaults intact. Distinguish shared settings from subtype-only settings. Preserve light → automatic Blender energy conversion using the existing scene multiplier as the first choice; _sl_power bypasses that automatic conversion. A separate area/surface-emitter multiplier may be added after calibration. Calibrate each type separately because their energy semantics/units differ.

### MAP files become a first-class workflow

All MAP-related operations are gated behind a validated ericw-tools path. Do not disable ordinary BSP import, painting or existing workflows merely because no compiler path is configured. Validate the executable needed for each operation:
- qbsp: compile MAP to BSP, including temporary BSPs for MAP import.
- vis: generate PVS after a full geometry compile when a game-ready BSP is wanted.
- light: optional ericw lightmap compile only; do not run it in the SLOPGATE-native default export because it overwrites BSP lighting data.
- bsputil: BSP decompile and optional texture/entity utilities, depending on the exact installed binary's supported options.

#### Historical MAP-first import proposal — superseded by the BSP-first companion workflow

Superseded: the user chose BSP import with silent same-basename MAP discovery instead. Do not invoke QBSP or search for WADs during MAP association. The companion MAP is only used for preserving brush source and synchronizing supported light properties.

Use the source MAP's WAD references and configured search paths when invoking QBSP. Keep compiler working/output directories isolated from the original map.

#### Existing BSP import and automatic MAP recovery

- If a user imports a BSP and a plausible matching MAP exists, offer/link it as the editable source.
- If there is no matching MAP, offer bsputil --decompile. ericw bsputil can reconstruct a .decompile.map; this is a recovered approximation, not the original TrenchBroom project. Never overwrite the BSP or imply editor groups/comments/hidden state can be recovered byte-for-byte.
- Preserve the original BSP and create the recovered MAP as a separate file.

#### Blender-to-MAP light synchronization

The linked MAP is the source of brush geometry. In the first implementation, SLOPGATE writes light/entity changes back to MAP; it does not reverse-engineer edited Blender triangle meshes into TrenchBroom brush planes.

- Existing imported lights retain their source entity association and original key/value data.
- Changing a supported Blender light property updates the corresponding MAP key.
- Moving a light updates origin; changing spot/sun direction updates mangle or preserves/updates target according to the source convention.
- Deleting a linked light removes its corresponding light entity on export; adding a Blender light creates a valid Quake/ericw light entity using established class/key conventions.
- Preserve every unrelated entity and unknown key. Preserve brush blocks, texture axes, comments and unrelated source text; do not regenerate the whole MAP from a lossy generic representation.
- Detect source-MAP changes made externally in TrenchBroom and warn/offer reload or merge rather than silently overwriting them.
- Export to a separate updated MAP by default, or make in-place overwrite explicit with a backup.

A per-map SLOPGATE manifest under the output folder can hold source hashes and Blender-object/entity associations without injecting editor-only IDs into every MAP entity. Settle the exact mapping format during parser design.

### Compiler/export stages

Keep the stages distinct and selectable. Do not make every export a full QBSP/VIS/light rebuild.

Full geometry build:
- Run QBSP from the linked MAP to a new working BSP.
- Run VIS optionally when a game-ready PVS is wanted. It is not needed for Blender geometry import.
- Import the result and perform/redo the SLOPGATE bake after geometry changes. A full QBSP rebuild creates a new BSP and invalidates the previous BSP lightmap result.
- Do not run ericw light unless the user explicitly chooses the ericw lighting path; it overwrites BSP lighting data.

Entities-only update:
- If brush geometry is unchanged, write the edited MAP entity data and run qbsp -onlyents against the existing BSP. ericw documents this as updating MAP entities only; it avoids rebuilding geometry.
- VIS is not needed when geometry/PVS topology is unchanged.
- If switchable lights using targetname are present, ericw documents a follow-up light -onlyents after qbsp -onlyents to assign style numbers. This is not a full light calculation.
- Re-bake SLOPGATE lighting after entity light changes if the lightmap should reflect those changes.

Skip compiler stages:
- Allow a true skip when the BSP already contains the intended geometry and entity data. Make clear that MAP and BSP may then be out of sync.
- Keep skip, entities-only and full-geometry choices distinct.

### Painted textures and WAD export

- Export painted Quake textures into a WAD in a dedicated per-map output folder, provisionally <game-or-project>/##SLOPGATE/<mapname>/.
- Add/update the MAP worldspawn wad reference while preserving existing WAD references. Use paths QBSP/TrenchBroom can resolve in the configured game/mod search path; avoid absolute machine-specific paths.
- Quake MAP's worldspawn wad key identifies source WADs; QBSP embeds the referenced textures used by the map into the BSP.
- If only existing texture pixels change and dimensions stay the same, bsputil --replace-textures may update BSP textures without a full geometry rebuild. ericw's changelog records this feature, but the exact alpha11 binary/package variant must be capability-checked because not every packaged build/manpage exposes the option consistently. If unavailable, use a full QBSP and reapply/rebake SLOPGATE lightmaps.
- New texture names may require full QBSP to be embedded. Changed dimensions need UV/texture-scale validation. The texture-replacement documentation warns about dimension mismatches.
- Texture updates after baking must not silently discard SLOPGATE lightmaps. If full QBSP is necessary after painting, apply the bake again to the rebuilt BSP.

### Suggested authoring workflow

1. Create/edit geometry in TrenchBroom and save MAP.
2. Open MAP in SLOPGATE; internally run QBSP to a working BSP and import it.
3. Adjust lights in Blender and use native Cycles/Eevee previews. Export/sync light changes to MAP as needed.
4. Once geometry is final, perform a full QBSP build and optional VIS; reload/associate the final BSP if necessary.
5. Finalize Blender lights and bake SLOPGATE lightmaps to that BSP.
6. Paint textures. Export painted textures to the per-map ##SLOPGATE WAD and update the MAP WAD reference. Use in-place BSP texture replacement only if the configured tool supports it safely; otherwise rebuild and reapply the bake.
7. Final export can select skip, entities-only or full geometry. Geometry changes require full QBSP and a new bake; light/entity-only changes generally do not require VIS.

This keeps TrenchBroom authoritative for brush geometry, SLOPGATE authoritative for Blender-authored lighting and paint, and MAP authoritative for entity data that must remain editable in TrenchBroom.

### Delivered implementation: version 0.20.9 — first MAP import milestone

- Added QSS_OT_import_map and an **Import MAP via QBSP** control in the Project panel. The control is enabled only when a valid active game directory and configured ericw-tools qbsp executable are available.
- MAP files are compiled with QBSP into a dedicated persistent Blender user-data cache under qss/map_imports. QBSP output never targets the source MAP or an existing game BSP.
- The command builder uses explicit source and destination paths plus configured -basedir, -gamedir, -wadpath and -path search paths. It launches without a shell. The command and QBSP output are saved to a per-import log.
- SLOPGATE validates that QBSP produced a file and parses it with the existing bsp.BSP29 reader before handing it to the existing BSP importer. This intentionally reuses the established BSP geometry/material/entity import pipeline; the initial importer remains BSP29-only.
- The imported map object stores source MAP path and SHA-256 as qss_source_map_path and qss_source_map_sha256, and is tagged qss_map_imported_via_qbsp for later entity-sync work.
- The normal Add/Replace import confirmation also forwards the source MAP association.
- The operation runs QBSP only. It deliberately does **not** run VIS or ericw light: VIS is not necessary for Blender geometry import, and ericw light would produce/overwrite lighting outside the SLOPGATE bake workflow.
- Existing Import BSP, Export BSP, painting, preview, Quake Direct and bake workflows remain in place.

### Automated validation for version 0.20.9

- Added three QBSP command-builder tests covering source/destination separation, repeated search paths, missing/invalid paths and expected output argument ordering.
- Successful QSS workflow run 42997883763: compileall, the standalone test suite, package assembly and artifact upload passed.
- Successful PR workflow run 42997891885 passed; converter GUI run 42997891883 also passed.
- Install ZIP SHA-256 and package layout were verified after download (details above).
- No actual QBSP executable was run against the user's Quake installation. No Blender 5.2 runtime/UI import was performed. The user still needs to test the new Import MAP button using their configured QBSP and game/WAD paths.


### Delivered implementation: version 0.21.0 — companion MAP workflow (automated tests passed)

- Current user scope: import BSP as before; if a same-basename MAP exists beside it, discover and associate it silently. No direct MAP import, QBSP invocation, WAD discovery, or WAD resolution.
- Added map_sync.py, a source-span MAP parser/patcher. It indexes top-level entity key/value pairs while treating nested brush blocks as opaque. Patches preserve brush planes, texture axes, comments, unknown keys, WAD references, and unrelated source text.
- BSP import associates compiled BSP light entities with MAP light entities by classname and origin. Malformed/unreadable companions do not block ordinary BSP import.
- BSP export prepares a separate companion MAP beside the exported BSP. It refuses to overwrite the source MAP, refuses an unrelated existing output MAP, and checks the source MAP hash to detect external TrenchBroom edits.
- Current supported MAP edits: linked light origin, RGB color, light magnitude, spotlight cone angle, and deletion of a linked imported light. Creating new light entities and spot direction/mangle synchronization are not yet implemented; original target and mangle keys are preserved. Painted texture pixels continue through the existing BSP texture export path. MAP WAD paths and texture references are not rewritten.
- No geometry synchronization, QBSP rebuild, VIS, ericw light, WAD generation, or WAD search is performed. The source MAP remains unchanged.
- The old direct Import MAP via QBSP operator and sidebar control were removed as explicitly superseded by the BSP-first companion workflow.
- Version 0.21.0. Final QSS Python workflow 43006568762 passed compileall, standalone tests (including MAP preservation/byte-write and light-deletion tests), package assembly and artifact upload. The installable ZIP was downloaded and verified (41 entries, correct package root, no corrupt members; SHA-256 65e6bef6f391d2216ebb9c67fd8ace8e6920499161acce08c12b194b2b9f57c7). Blender 5.2 GUI/runtime and Quake toolchain validation remain outstanding.

### Remaining MAP implementation boundary

The MAP parser, source-preserving patch mechanism, same-basename companion discovery, and safe companion export are implemented in 0.21.0. Current synchronization is deliberately limited to existing linked light origin, color, magnitude and spot cone values, plus deletion of linked imported lights. Remaining work:
1. Spot direction/mangle, target-linked lights, worldspawn sunlight, creation of new light entities, and additional point entities.
2. Worldspawn _sl_SLOPGATE_lighting mode and full point/spot/sun/surface entity classification.
3. Full / entities-only / skip export workflow and qbsp -onlyents handling.
4. WAD export and safe BSP texture replacement/deployment. Painted pixels still use the existing BSP texture export path; SLOPGATE does not generate or search for WADs.
5. Optional BSP-to-MAP recovery through bsputil --decompile.
6. Blender light-property key registry and, after it stabilizes, the official rerelease-based FGD.

Keep the first MAP round-trip strictly limited to lights and textures; never regenerate brush geometry from the Blender mesh. Preserve existing BSP import/export, Quake Direct, Cycles bake, Live Lights, texture painting, and user data.

### Source references checked for this plan

- ericw light entities, spot/sun/surface conventions: https://ericw-tools.readthedocs.io/en/latest/light.html
- ericw QBSP and -onlyents, WAD path/search behavior: https://ericw-tools.readthedocs.io/en/latest/qbsp.html
- ericw VIS and PVS: https://ericw-tools.readthedocs.io/en/latest/vis.html
- ericw light full compile overwrites BSP lighting; light -onlyents assigns switchable style numbers: https://ericw-tools.readthedocs.io/en/latest/light.html
- ericw bsputil decompile and texture operations: https://ericw-tools.readthedocs.io/en/latest/bsputil.html
- ericw changelog notes when bsputil --replace-textures was added: https://ericw-tools.readthedocs.io/en/latest/changelog.html
- Blender 5.2 Light API: https://docs.blender.org/api/5.2/bpy.types.Light.html
- TrenchBroom manual: https://trenchbroom.github.io/manual/latest/

## Other still-relevant ideas and work

- A TrenchBroom-inspired View Options popup was proposed, separate from the narrow sidebar. First candidates are editor/tool/non-rendered surfaces such as trigger, clip, origin, hint, hintskip and skip. Sky, liquids and fences must not be hidden by default because they are actual game-visible features. Implement only as reversible face visibility, never destructive geometry/material deletion; test Object Mode, Edit Mode, Texture Paint, bake and export before adopting. A read-only texture classifier/diagnostic list should precede the filter UI. This is not implemented.
- Meta Quest 3 / Linux PCVR painting was explored. The feasible direction was a controller raycast onto an imported BSP face, conversion to the existing face-local UV/image paint path, and stamping the current brush while a trigger is held. Blender VR Scene Inspection alone does not provide controller texture painting. No VR code is implemented.
- The repository history also contains a separate Quake texture-converter tool/workflow. Treat it as a companion utility; do not conflate its GUI/CI with SLOPGATE's Blender add-on or its validation.
- The 18-light delay-calibration map lives under lighttest/. Its matrix is six delay groups × three brightness values (50, 300, 900). Static-light IDs must not use targetname, because ericw uses that for switchable lights; the earlier harness uses _qss_test_id. The calibration harness was synthetically checked but the compiler and real BSP sampler were not run in the assistant environment. Use its raw compiler outputs/CSV if the user supplies a real run.

## Test and delivery discipline

- Run focused unit tests for every lighting/parser change and the existing full standalone Python suite.
- Test Blender API integration in the target Blender 5.2 environment. At minimum check import, POINT/SPOT/SUN/AREA creation, light values, preview switch, Cycles bake, Eevee preview, sky exclusions, and save/reopen behavior.
- Use the 18-light test map for legacy delay approximation; use a dedicated SLOPGATE-authored map for the new key schema and all four light types.
- Validate area/surface emitters separately; test a large face, multiple matched faces, different normals, and no-match texture behavior.
- Only after the schema and behavior settle, prepare the official-rerelease-based FGD.
- For every new installable build, produce and verify the Blender ZIP and provide it with the exact source commit and test status.

## Source references

- ericw-tools light entity keys: https://ericw-tools.readthedocs.io/en/latest/light.html
- Blender 5.2 Light API: https://docs.blender.org/api/5.2/bpy.types.Light.html
- Blender 5.2 PointLight API: https://docs.blender.org/api/5.2/bpy.types.PointLight.html
- TrenchBroom manual: https://trenchbroom.github.io/manual/latest/
- FGD property conventions reference: https://book.leveldesignbook.com/appendix/resources/formats/fgd


## Current source and install baseline — 2026-11-14 (SLOPGATE 0.21.3)

### User's Blender 5.3 feedback on 0.21.2

- User upgraded to Blender 5.3; SLOPGATE 0.21.2 loads without errors.
- Mesh Edit Mode **Select Affecting Lights** context action works as intended (takes a few seconds).
- Object Mode **Select Affected Faces** entry was missing.
- Cycles Bake failed with \`NameError: name 'scope_label' is not defined\` in the execute wrapper.
- User confirmed mod palette fallback works.
- Nodraw handling was not integrated before this version; only the standalone classifier existed.
- Live Eevee/Cycles previews remain too bright, but the user agrees this is not caused by the Emission socket. Source shows live modes already use diffuse Base Color and disconnect emission. Brightness calibration remains open.

### Implemented in 0.21.3

- Fixed undefined bake \`scope_label\`: it is now computed from the Only Selected Faces checkbox after resolving selection and before entering the Object Mode bake path.
- Fixed Object Mode **Select Affected Faces** context menu and operator. Selected SLOPGATE lights are resolved to their owning imported BSP by membership in its map collection hierarchy; the BSP itself no longer needs to be selected. The operation switches to the resolved map and selects affected faces in Edit Mode.
- Integrated \`surface_policy.py\` into material factory, Original/Baked preview, live Eevee/Cycles preview, Cycles bake material override, and Quake Direct bake.
- Compiler-only nodraw surfaces (trigger, clip/playerclip/monsterclip, origin, hint, skip/hintskip, null, nodraw, bevel, areaportal and supported name variants) are rendered transparent in Blender.
- Nodraw surfaces do not receive lightmaps and do not block Quake Direct visibility rays.
- \`blocklight\` is deliberately special: it is transparent to the camera and does not receive a lightmap, but remains opaque in Cycles bake and stays in the Quake Direct BVH as a light blocker.
- For the Cycles bake, non-blocking nodraw materials temporarily use Transparent BSDF. Blocklight uses opaque diffuse during the bake while its lightmap UVs are placed outside the bake target; full BSP geometry remains available as an occluder.
- Selected-face bake input is checked for receiver policy. Selecting only nodraw/blocklight faces is rejected with an explanatory message.
- Added \`tests/test_surface_policy.py\` with four tests for compiler-only names, blocklight semantics, safe non-matches and policy behavior.
- User-facing preview distinction unchanged: Original/Baked use albedo × lightmap into Emission to show Quake lightmaps without extra Blender lighting. Live modes use diffuse. Do not alter the Original/Baked path to diffuse as that can double-light it.

### Latest verified installer

- Branch: \`fix/v0.11.1-metadata-style-order-test\`
- Version: \`0.21.3\`
- Source + README commit packaged: \`214f63b0d24ae5da113f58d872770ca40d35d08d\`
- QSS Python push workflow run: \`43569530862\`, job \`132370658801\`, success. Python compilation, 236 standalone tests, package assembly and artifact upload passed.
- QSS PR workflow run \`43569522588\` and converter GUI PR run \`43569534704\` also passed; converter workflow is companion-tool validation, not Blender GUI validation.
- Artifact ID: \`14103795855\`, \`Quake-Surface-Studio-v0.21.3-Blender-Install\`, 267,737 bytes, 46 ZIP entries, expires 2027-02-12.
- SHA-256: \`c13f6308ea2d30e01c238dde330dadc8a332b51d122efb5e56753ab436c2e966\`.
- Artifact page: https://github.com/ChnuckiErdbeer/Quake-Surface-Studio/actions/runs/43569530862/artifacts/14103795855
- Downloaded ZIP: \`/mnt/data/SLOPGATE-v0.21.3-Blender-Install.zip\`. ZIP integrity passed; package root is \`quake_surface_studio/\`; required modules and the new classifier tests are present.
- Installer link must be given whenever sending a build: \`sandbox:/mnt/data/SLOPGATE-v0.21.3-Blender-Install.zip\`.

### Runtime validation still needed

- User should verify 0.21.3 in Blender 5.3: right-click a selected imported light in Object Mode without selecting the BSP; **Select Affected Faces** should now appear and switch to Edit Mode.
- Retry Cycles bake in 5.3; the undefined-name crash is fixed in source. Test full bake and Only Selected Faces, including a selection that includes nodraw faces.
- Test trigger/clip/etc. as invisible in Eevee Material Preview, Cycles and render; confirm these faces do not receive light or cast shadows.
- Test blocklight is invisible and receives no lightmap, but still blocks light.
- No interactive Blender runtime tests of 0.21.3 have been performed by the assistant. Automated CI does not prove menu display, shader transparency, bake success or renderer output.
- Selected-face bake still does not use a receiver-only temporary mesh; it preserves the remaining atlas but Cycles still evaluates the complete BSP mesh. The user previously observed no substantial bake time reduction. Do not claim faster baking.
- Live-preview brightness calibration remains unresolved. The live preview path is already diffuse; Quake-to-Blender energy conversion needs a calibrated separate adjustment.
- Keep BSP2/2PSB, lightmap edge bleed and true receiver-only bake performance as separate future milestones.
- Always deliver a verified ZIP link for every updated installable build, stating version, exact commit, automated test status and artifact digest.


## User feedback and source update — 2026-11-14 (0.21.4 timing)

### Runtime feedback on 0.21.3 in Blender 5.3

- User confirms **Select Affected Faces** now works.
- User confirms Cycles bake is back and working, but subjectively feels slower. No measured before/after duration is available yet.
- User confirms trigger and clip faces are no longer visible.
- The user asked whether blocklight is a Quake feature. It is not in the classic Quake 1 / ericw-tools QBSP special-texture list checked for this handoff. The existing SLOPGATE `blocklight` policy is a compatibility/custom texture-name classification, not standard Quake semantics. Do not describe it as a required Quake feature. Do not silently remove its existing behavior without deciding whether compatibility should be preserved or the classification should be disabled.
- User reports doors, elevators and other moving brush objects render incorrectly in the imported map. The importer currently flattens every BSP face into one static mesh and does not map BSP29 `models` lump face ranges to entity `model "*n"` references. This is a real architecture gap, not just a question of showing a mover's animated position.

### Bake timing added in 0.21.4

- Added pure formatter `bake_stats.py` and unit tests `tests/test_bake_stats.py`.
- Cycles bake records both total operation duration (setup, bake, atlas processing and scene restoration) and time inside Blender's `bpy.ops.object.bake(type='DIFFUSE')`.
- Timings are included in the completion report and `Save Lighting Diagnostics`; failed attempts retain separate attempt timing fields.
- Rebuilding the lightmap atlas clears the old timing fields.
- No bake settings, samples, bounce counts, receiver geometry or Cycles shader behavior were changed.
- Automated tests and ZIP packaging must be verified for the final commit. No interactive Blender bake timing measurement is available in the assistant environment yet.

### Moving brush entity diagnosis — next implementation milestone

- Quake BSP29 separates brush models in its `models` lump using `firstface` and `numfaces`; brush entities refer to inline models with entity key `model "*n"`.
- SLOPGATE currently imports all face ranges into one static map mesh and ignores those entity-to-model associations.
- For entities compiled with an `origin` brush, QBSP rebases the brush geometry around the model origin and writes the previous center into the entity's `origin` key. A display/importer that ignores that transform can place a door, platform or rotating brush at the wrong location.
- The correct model is to preserve worldspawn geometry as the static world and import each inline brush model as a separate child object with its entity origin and initial orientation applied. Retain source BSP face IDs, texinfo/miptex metadata and original local coordinates so texture projection, lightmap sampling and export remain correct. Do not apply mover travel distance or guess a later animation position; the imported placement should be its compiled initial/entity placement.
- Implement and test this against maps containing `func_door`, `func_plat` / lifts, `func_train` and rotating brush entities. Until then, avoid a broad transform patch to the flattened mesh because it could break direct-light BVHs, face selection, map sync, UV/lightmap rebuild and export.
- Keep this as a separate feature milestone from bake timing. The user's comment about initial positions is plausible for origin-brush models, but it is not a generic rule that all movers start elsewhere.



### Latest verified installer — 0.21.4 bake timing telemetry

- Latest handoff/documentation branch head: `a0508d30927d902f6186649f79e66f3458644eef`.
- Exact source + README commit packaged: `8de54e1e942839d1e09c203281e7ca56477dd680` (the final timing clean-up code is in parent `b2d001aba990c95f0b3d80370a3558ed8e931af5`; version tuple is `0.21.4`).
- QSS Python push workflow run: `43576192956`, job `132390846731`, success. Python compilation passed; **239 standalone tests passed**; package assembly and artifact upload passed.
- QSS PR workflow on the latest handoff commit `a0508d3`: run `43576198933`, success. Companion converter GUI PR workflow also passed; it validates the separate converter tool, not Blender runtime behavior.
- Installer: `Quake-Surface-Studio-v0.21.4-Blender-Install`, artifact ID `14106388181`, 269,450 bytes, 48 ZIP entries, expires 2027-02-12.
- SHA-256: `54b68d04cc522203e43f77a1d511b14704c8e893078db37c98509c6ee71f5698`.
- Downloaded ZIP was tested: no corrupt member; correct `quake_surface_studio/__init__.py` package root; `bake_stats.py` and `tests/test_bake_stats.py` are present.
- GitHub artifact page: https://github.com/ChnuckiErdbeer/Quake-Surface-Studio/actions/runs/43576192956/artifacts/14106388181
- Blender 5.3 runtime retest of the new timing display is still user-side. The reported 0.21.3 Bake/selection/nodraw runtime feedback remains as recorded above.


## User feedback and next milestone — 2026-11-14

- User confirms the last E1M1 Cycles bake took roughly 5–7 minutes; an older build reportedly baked E1M1 in about 90 seconds. These are user-observed approximate times, not controlled benchmarks.
- User could not find the new duration statistic. Root cause: 0.21.4 added timings to the completion report and Save Lighting Diagnostics text, but not the persistent STATS panel. Corrected in 0.21.5: Lighting > STATS now shows last successful total duration and Cycles operator duration directly after baking.
- User's next main priority is BSP inline brush-model support. Bake optimization is welcome if a concrete bottleneck is identified, but must not reduce bake quality/settings or risk the inline-model milestone.
- 0.21.5 parses BSP29 `dmodel_t` (64-byte) records, validates face ownership ranges, maps each face to a model ID, and resolves entity `model "*n"` references.
- Inline-model face geometry is transformed by the referenced entity's compiled `origin` and explicit three-component `angles` for display. A combined map mesh is retained to minimize disruption to current editing, lighting and export paths. Original model-local coordinates remain used for texture UVs/lightmap atlas creation; model metadata is stored so lightmap resolution rebuild can invert the entity transform.
- Important Quake distinction: `angle` (singular) on movers commonly specifies travel direction, not initial model orientation. Do not apply it as a brush geometry rotation. Only explicit three-component `angles` is applied as initial orientation.
- Current scope corrects initial placement/rotation for imported inline-model faces, but does not yet split each inline model into a separately selectable Blender object, simulate mover travel, or implement full entity-specific animation. Validate against real `func_door`, `func_plat`, `func_train`, and rotating-brush BSP samples, including maps with and without origin brushes.
- Bake timing now appears persistently in the Lighting section of STATS; users should capture total and Cycles durations on E1M1 for future comparison. No bake settings or quality were changed.


### SLOPGATE 0.21.5 verified build

- Implementation commit: `8666f7bdec483fc5aa5815f1d201ebcb31672a83`.
- QSS Python workflow: run `43579048637`, success. Python compilation passed, **246 standalone tests passed**, package folder assembled, installer artifact uploaded.
- Installer artifact: `Quake-Surface-Studio-v0.21.5-Blender-Install`, artifact ID `14107855128`, 272,694 bytes, SHA-256 `c21addb5b7045efcb2cff0210be507f98bfa4cf9b151be0628761bb349d22184`, expires 2027-02-12.
- Downloaded archive was checked with `unzip -t`; no corrupt members.
- No Blender 5.3 interactive runtime verification has been performed for the new inline-model placement or visible timing panel. User validation remains required, especially for maps containing origin-brush doors/platforms, rotated brush models, and lightmap-resolution rebuilds.
- Next work should add targeted fixture/sample-map validation for `func_door`, `func_plat`, `func_train`, and `func_rotating`; then consider separating inline models into independently selectable objects only if the combined-mesh workflow proves insufficient.


### 0.21.6 — bake timing visibility correction

- The user could not find the 0.21.5 timing display because it was placed in the default-collapsed STATS panel. Moved it directly below **Bake Lightmap** in the always-visible Lighting panel, where it shows total and Cycles duration.
- No bake behavior or quality settings changed. 0.21.6 supersedes the 0.21.5 installer for testing.


### SLOPGATE 0.21.6 verified installer

- Source/version commit: `20f1ecc368a7ef3a5a1e21826a35a0d48c60734a` (add-on version 0.21.6).
- QSS Python workflow run: `43579167842`, job `132399985935`, success. Python compilation passed; **246 standalone tests passed**; package assembly and artifact upload passed.
- Final user-facing installer: `Quake-Surface-Studio-v0.21.6-Blender-Install`, artifact ID `14107519044`, 272,682 bytes, SHA-256 `2624bdfa340ddb4f77c364c307978f57e10e0110964a34b9f465b079c4c58da4`, expires 2027-02-12.
- Downloaded archive passed `unzip -t` with no corrupt members.
- Timing display is now directly below the Bake Lightmap button in the Lighting panel, not in the collapsed STATS accordion.
- The inline brush-model geometry placement pass is included in 0.21.6. It retains one combined map mesh; this does not yet provide independently selectable animated mover objects. User runtime validation in Blender 5.3 is required before treating placement as fully verified.


### 0.21.7 — bake workload telemetry

- Adds effective Cycles sample count, device, diffuse bounce count, lightmap atlas size, and receiver-face count to the visible last-bake box and diagnostics report.
- Records both successful and attempted bake workload where possible. This is intended to distinguish a Cycles-time regression from a change in workload or SLOPGATE setup overhead.
- No sample count, bounce, device, or other bake quality/performance setting is changed by this telemetry.
- Source-level observation: the current bake path enforces a minimum of 96 Cycles samples (`scene.cycles.samples = max(96, old_cycles['samples'])`). This could be relevant to the reported time difference if older builds used fewer samples, but there is no verified historical settings comparison. Do not lower it without a quality comparison and user approval.


### SLOPGATE 0.21.7 verified installer — current recommended test build

- Source/version commit: `6010fc0c93a6077f51f3c7a9ae36f01b9eed8970` (version 0.21.7).
- QSS Python workflow: run `43579307417`, job `132400401974`, success. Python compilation passed; **246 standalone tests passed**; package assembly and artifact upload passed.
- Installer artifact: `Quake-Surface-Studio-v0.21.7-Blender-Install`, artifact ID `14107189855`, 273,039 bytes, SHA-256 `229ce48691919e3c5004c2b239460961a7c60f32b499fb2b85ec9653bc037dd3`, expires 2027-02-12.
- Downloaded archive passed `unzip -t`; source checks confirm version 0.21.7, visible LAST BAKE panel, workload telemetry, BSP face-model metadata, inline transforms, and inverse lightmap rebuild transform are included.
- User should use 0.21.7 rather than 0.21.5/0.21.6 for the next Blender 5.3 test.


### User feedback and 0.21.8 implementation — 2026-11-14

- User confirms bake timing is now visible, but requests it be placed inside the existing STATS panel rather than in a separate box. 0.21.8 removes the standalone LAST BAKE box and adds last total, Cycles operator duration and workload summary under TEXTURES & LIGHTING in STATS.
- User asks why statistics cannot be selected/copied. Added **Copy Stats to Clipboard** under EXPORT & DIAGNOSTICS. It copies the same full plain-text report built for Save Lighting Diagnostics, including bake timing, workload, map metadata and diagnostics. Save Lighting Diagnostics already also copies the report to Blender's clipboard, creates a Text datablock and saves a .txt file.
- User's measured latest bake: total 3m 23.6s; Cycles operator 3m 19.5s. Therefore SLOPGATE overhead outside the Cycles operator was about 4.1 seconds.
- User compared Cycles output with original ericw lighting and identified moving brush entities (doors/platforms/etc.) incorrectly occluding light. 0.21.8 introduces per-material shader variants for inline brush faces belonging to selected moving/illusionary entity classes. A Light Path node routes shadow rays to Transparent BSDF while camera/diffuse rays retain the original material shader. This is intended to stop moving brushes blocking static-world light while keeping their own visible surface shader. It does not hide geometry or disable diffuse reception.
- Entity classes currently exempt from shadow casting: func_door, func_door_rotating, func_plat, func_train, func_rotating, func_button, func_bobbing, func_pendulum, func_water, func_illusionary. Confirm this policy against Quake/ericw semantics and representative maps; do not expand it blindly.
- Imported material variants are assigned only to faces with those inline model IDs, so worldspawn geometry retains normal shadow behavior. Stats and diagnostics report the exempt face count/classes.
- Important validation still required in Blender 5.3: verify Cycles Bake honors Is Shadow Ray on the shader path; compare door/platform shadows and static receiver lightmaps with ericw output; verify mover surfaces still receive expected lighting and display normally; test shared material reuse and export behavior. If Cycles bake treats Light Path differently than expected, use object-level Cycles visibility or a bake-only scene proxy approach.
- Current build's bake timing from user: total 203.6s; Cycles 199.5s; non-Cycles overhead ~4.1s. No bake quality settings changed.


### SLOPGATE 0.21.8 verified build

- Source/version commit: `79aceaed83135a771d7690970ff66be61aa71f09`; documentation/handoff commit: `20bdd20abe6794a8db02639845d92d339587c0ab`.
- QSS Python workflow run: `43581227689`, job `132406179325`, success. Python compilation passed; **246 standalone tests passed**; add-on package assembled and installer artifact uploaded.
- Installer: `Quake-Surface-Studio-v0.21.8-Blender-Install`, artifact ID `14107953631`, 274,236 bytes, SHA-256 `72a15281c51a8bdb98bba18990f0b54b9f05d0afd42cee91b1dc10244ad6fc5c`, expires 2027-02-12. Downloaded ZIP passed `unzip -t`.
- UI changes: bake timing/workload moved to STATS; standalone LAST BAKE box removed. Copy Stats to Clipboard added in EXPORT & DIAGNOSTICS, copying the full text diagnostic report.
- Shadow policy change is source/CI verified only; Blender 5.3 runtime bake behavior has not been exercised in this environment. User must validate against a map with doors/platforms before treating the lighting correction as confirmed.


### SLOPGATE 0.21.9 — bake-time mover shadow correction

- User tested 0.21.8 and confirmed moving brush objects still block light. Reported bake: total 3m 33.2s; Cycles 3m 29s (about 4.2s overhead).
- Root cause in source: the bake operator temporarily replaces every material Surface with a plain Diffuse BSDF. This bypasses the persistent inline mover material's Light Path -> Mix Shader -> Transparent shadow-ray branch. Thus 0.21.8's display material graph could not affect the actual bake.
- 0.21.9 updates the temporary bake material override. For materials tagged `qss_inline_model_no_shadow`, the temporary bake surface is now a Mix Shader: Light Path Is Shadow Ray selects Transparent BSDF; all other rays use the temporary white Diffuse BSDF. This keeps the mover's own surface available to receive diffuse lighting while preventing it from occluding shadow rays during the bake.
- Nodraw remains fully transparent under the existing policy; blocklight/NODRAW_BLOCKER behavior remains opaque; normal world materials continue using the standard diffuse bake override.
- Temporary Light Path, Transparent, Mix and Diffuse nodes are tracked per material and removed in the bake `finally` cleanup; the original Surface links are restored.
- Records count of mover-tagged materials that received the bake-time shadow override in object stats/diagnostics.
- Blender documentation confirms Light Path exposes Is Shadow Ray in Cycles; transparent shader pass-through is a supported shader behavior. References: Blender 5.3 Light Path manual and Cycles baking manual. Runtime verification in Blender 5.3 remains necessary.
- Next user validation: bake a map with func_door/func_plat/func_train entities and compare static world light behind them to ericw. Confirm movers themselves still receive light and their display materials are restored after bake.


### SLOPGATE 0.21.9 verified installer

- Source/version commit: `30fb6629ef83093cb9d9d6db1cd0d3de879a9d73`; 0.21.9 add-on version and README documented.
- QSS Python workflow run `43582521377`, job `132410082968`: success. Python compilation passed; **246 standalone tests passed**; package assembled and artifact uploaded.
- Installer: `Quake-Surface-Studio-v0.21.9-Blender-Install`, artifact ID `14109270675`, 274,686 bytes, SHA-256 `2c360b775700d67536b317def32c06d62185c9ea28675b4f91372cf308c7f1a2`, expires 2027-02-12. Downloaded ZIP passed `unzip -t`.
- Runtime Cycles Bake behavior is not verifiable in CI; user's Blender 5.3 test remains the acceptance criterion.


### User runtime confirmation — mover lighting fixed (2026-11-14)

- User tested SLOPGATE 0.21.9 in Blender 5.3 and confirms: **lighting on movable objects now works**. This validates the bake-time Light Path / Transparent shadow-ray override for the tested map.
- Latest bake: total **3m 34.0s**; Cycles **3m 30.0s**; non-Cycles overhead approximately **4.0s**. Compared with prior 0.21.9 test (3m 33.2s / 3m 30s), bake time is effectively unchanged. No evidence of a new performance regression from the shader correction.
- Treat mover lighting as user-verified for the tested case, not as universal coverage of every Quake mover classname or map setup.
- Next release-readiness work should prioritize: (1) inline-model/entity fixture coverage and independent object semantics/transform edge cases; (2) audit shadow-casting policy by classname and compare representative maps to ericw; (3) BSP2/2PSB support if included in 1.0 scope; (4) lighting-fidelity gap documentation/tests (radiosity/bounce, dirt, surface emitters, sky/sun, deviance/area sampling, lightstyles); (5) lightmap edge bleed and receiver-only bake efficiency; (6) clean install/upgrade, supported Blender-version matrix, and regression suite on representative maps. Do not make all compiler-fidelity features a hard 1.0 blocker unless the project explicitly promises ericw parity.


---

## 1.0 release-candidate scope and priorities — confirmed 2026-11-14

### Release scope

- User confirms **classic Quake 1 BSP29 only** for SLOPGATE 1.0 / 1.0 RC.
- BSP2 and 2PSB, plus broader engine/BSP variants, are a core post-1.0 expansion track. Do not hold 1.0 RC for those formats.
- The user considers lighting fidelity, workflow/usability, and reliable undo/redo important RC concerns; these must not be demoted to vague future polish.
- Full bit-identical ericw feature parity is not promised for 1.0 unless the scope is explicitly changed. Core results must nevertheless be visually dependable and known limitations documented.

### User-confirmed runtime status

- Blender 5.3: affected-face selection works; Cycles bake works; trigger/clip faces are no longer visible in the intended workflow.
- SLOPGATE 0.21.9: movable-object lighting now works for tested doors/platforms. User confirms the fix.
- Secret doors still do not get the same behavior. The user confirms inline model placement/entity handling works for ordinary doors/platforms; do not misrepresent this as a general failure of inline model placement. Treat secret doors as the remaining entity-policy coverage issue.
- Latest bake timings reported by the user: total 3m 34s; Cycles 3m 30s. Prior measurements are roughly the same; non-Cycles overhead is about 4 seconds. The main speed opportunity is inside Cycles, not Python setup.
- User reports preview modes are still too bright compared with the reasonably accurate bake.
- User reports blur/visible edge artifacts between some lightmapped faces.
- Reliable undo and redo across editing workflows is a major usability priority.
- The user asked whether Texture Paint has layers; clarify native Blender capability and SLOPGATE's current source/painted behavior (see below).

### Important ericw-tools discovery: brush-model shadow rules are entity-key based, not classname based

This supersedes the earlier SLOPGATE plan to keep growing a hard-coded list of exempt classnames.

- ericw 'light' reads the entity definitions contained in the compiled BSP and computes light/shadow information from them. It does not consult an FGD at lighting time.
- The relevant keys apply to **any entity with a brush model**:
  - '_shadow': when 1, the bmodel casts shadows on other models and itself.
  - '_shadowself' / '_selfshadow': self-shadow only.
  - '_shadowworldonly': shadow the world only, not other bmodels.
  - '_switchableshadow': dynamic/switchable shadow behavior with assigned lightstyle metadata.
  - The documented default for these keys is 0.
- ericw source confirms the actual rule: the world model is always included as an occluder; an inline model is only added to the solid/filter shadow geometry if one of 'shadow', 'shadowself', 'shadowworldonly', or 'switchableshadow' is enabled. The ray filter further distinguishes world-only and self-only blocking. Default inline bmodels therefore receive light but do not block other lighting rays.
- This is why a custom mod classname needs no special compiler registration. If QBSP emits a proper inline model (model "*n") and its entity lump contains '_shadow' keys, ericw reads the key generically. An FGD can expose/document the property to TrenchBroom or another editor, but the FGD is not the mechanism the light compiler uses.
- SLOPGATE 0.21.9 currently selects non-shadow material variants using a classname whitelist (func_door, func_plat, etc.). The missing secret-door class is a likely reason that the secret door is still an occluder. Do not add one classname as another special case.
- Next implementation: resolve the face's inline-model ID to its BSP entity and apply a generic, key-driven shadow policy. Default brush models should not cast shadows; '_shadow' enables all-model blocking; '_shadowself', '_shadowworldonly', and '_switchableshadow' need their documented relationship/style semantics. 'func_detail'/'func_group' compiler merging and texture-level no-shadow flags need separate handling where applicable.
- Caution: the current single combined Blender mesh plus per-face material shader cannot fully express all ericw source-vs-hit model distinctions ('_shadowself' and '_shadowworldonly', in particular). Evaluate separate model objects or bake-only ray-visibility proxies for exact behavior. Preserve the current working behavior while introducing this policy; compare against ericw's own test maps.
- Source references:
  - ericw light model entity keys: https://ericw-tools.readthedocs.io/en/latest/light.html#model-entity-keys
  - ericw QBSP compiler-internal bmodels: https://ericw-tools.readthedocs.io/en/latest/qbsp.html
  - ericw shadow model setup: https://github.com/ericwa/ericw-tools/blob/master/include/light/light.hh#L203-L260
  - ericw per-model occluder construction and ray filtering: https://github.com/ericwa/ericw-tools/blob/master/light/trace_embree.cc#L304-L350 and https://github.com/ericwa/ericw-tools/blob/master/light/trace_embree.cc#L597-L692
  - ericw regression map with '_shadow', '_shadowself' and '_shadowworldonly': https://github.com/ericwa/ericw-tools/blob/master/testmaps/deprecated/shadowself_shadow.map

### 1.0 RC work packages, in implementation order

1. **Generic inline-bmodel shadow policy (highest priority).** Remove classname-only behavior in favor of ericw-compatible entity model keys. Verify ordinary doors/platforms, secret doors, a custom mod-defined brush entity, 'func_wall' with '_shadow 1', self-only/world-only shadows, and switchable-shadow behavior or a documented limitation.
2. **Lighting preview fidelity.** Preview modes currently use separate paths: Original/Baked material preview multiplies albedo by a lightmap through a Principled emission input; Eevee/Cycles Live previews use native Blender lights with converted energy/falloff approximations. The latter is intentionally not the same solver as the bake. Measure each path separately against the same BSP faces and bake; fix brightness/color-space/energy calibration without changing the accurate bake.
3. **Lightmap seam/edge quality.** Investigate the reported blur and visible face boundaries. Audit atlas packing, gutter width, bake margin dilation, UV texel-center alignment, image interpolation, and resampling. Add a representative multi-face test map; verify after import, bake, painting, save/reopen, and BSP export. Keep atlas islands isolated and prevent black/neighbor-face bleed.
4. **Reliable undo/redo.** Define a project-level edit transaction/history for destructive or stateful SLOPGATE operations (face detach/paint prep, image/UV/material changes, light edits/sync, bake/restore, resolution changes and export-side state). Ensure Ctrl+Z/Ctrl+Shift+Z or explicit SLOPGATE actions restore image pixels, UVs, material slots, metadata, source snapshots and light/scene state coherently. Existing **Undo Last Bake** is only a one-step bake snapshot, not comprehensive project undo. Preserve recoverability after failed operations and test save/reopen.
5. **Bake performance.** Continue profiling because Cycles is ~98% of measured wall time. Benchmark fixed maps and workloads (samples, device, atlas size, receiver faces/material count/lights) and optimize a demonstrated bottleneck. Do not silently lower samples, bounce counts or image quality to meet a speed target. Compare visual error against the same ericw reference.
6. **Release hardening.** Keep BSP29 as the only 1.0 target; exercise representative maps and mod content; test import/export round trips, texture/WAD workflow, lightmaps, custom entity keys, installation/upgrades and save/reopen in Blender 5.3; document unsupported ericw features; then freeze features and build the 1.0 RC package.

Post-1.0: BSP2/2PSB support, expanded BSP dialect compatibility and any format-specific conversion/recovery work.

### Blender Texture Paint layers — current understanding

- Blender 5.3's built-in Texture Paint is image-based. A UV texture is an image; each UV texture has one image. A mesh may have multiple UV texture maps/images, but that is not a Photoshop-style non-destructive layer stack.
- Blender 5.3 release notes mention improved Texture Paint Undo/Redo performance for high-resolution images and UDIMs; ordinary paint strokes should use Blender's native undo/redo.
- SLOPGATE currently provides source-vs-painted toggles rather than a stack of named, independently blendable paint layers:
  - Texture painting detaches selected BSP faces into face-local paint images/materials and preserves original material/UV data for toggling.
  - Original and Baked lightmaps use separate painted image copies as overrides.
  - These are reversible source/painted states, not multiple paint layers with opacity/blend modes and per-layer visibility.
- A future SLOPGATE layer stack would require explicit image layers and a compositor/material-node composite, with a deterministic merged result for BSP/WAD export. Treat this as a distinct feature request; do not confuse multiple UV maps or paint slots with a true layer stack.
- Blender 5.3 references:
  - Texture Paint introduction: https://docs.blender.org/manual/en/5.3/sculpt_paint/texture_paint/introduction.html
  - Blender 5.3 Texture Paint Undo/Redo release note: https://developer.blender.org/docs/release_notes/5.3/sculpt/


---

## SLOPGATE 0.21.10 implementation pass — 2026-11-14

### Changes made on the active development branch

- Bumped add-on version to 0.21.10.
- Replaced the importer's classname-only inline brush shadow exemption with bsp.inline_model_shadow_policy(entity), resolved from each compiled BSP entity's model "*n" reference. All inline brush models now default to non-shadow-casting regardless of classname; _shadow 1 opts into full shadow casting and _shadow -1 disables it. This should cover custom secret-door classnames.
- _shadowself, _shadowworldonly, and _switchableshadow are detected and reported as special policy values, but currently fall back conservatively to no shadow. Exact semantics need source-model/hit-model-aware ray filtering and are not claimed as implemented.
- Fixed inverse inline-model transforms so a scalar angle is ignored as initial rotation, matching the forward transform and Quake's meaning of scalar angle as mover travel direction. Three-component angles still controls initial rotation.
- Undo boundary audit found a likely contributor to the user's erratic Ctrl+Z: QSS_OT_quake_direct_bake had UNDO while it writes pixels directly with image.pixels.foreach_set(). Blender's global operator undo does not reliably snapshot such Python image-buffer mutations. Removed global UNDO from that operation; keep explicit pre-bake image snapshots/Undo Last Bake as the image recovery mechanism.
- Also removed global UNDO from QSS_OT_activate_lightmap_paint: it is a mode/paint-target transition and should not create an unrelated global undo step that competes with Texture Paint's native stroke history.
- Added Blender global undo to reversible scene/material/mesh toggles (toggle_textures, toggle_source_lightmaps, toggle_painted_textures, toggle_painted_lightmaps) and confirmed map close, which changes scene datablocks/visibility.
- Added static undo-contract tests plus BSP unit tests for custom classname default shadow policy, _shadow 1/-1, special shadow keys and scalar angle semantics.
- README and version updated to 0.21.10.

### Build verification

- GitHub Actions QSS Python tests run: 43587762733, commit b9986cdcc8b088bf75de4b3e1c176af546843874; success.
- Test count: **253 passed** in 2.739 seconds.
- Installer artifact: Quake-Surface-Studio-v0.21.10-Blender-Install, artifact ID 14110794745, 277,401 bytes, SHA-256 67b55f9d86d618014ed8140dbba5e7ae6b005d0b0e444902da0b290e36a55aba; ZIP integrity checked successfully. Runtime Blender behavior is not covered by CI.

### 1.0 RC work estimates (engineering time, not elapsed calendar time)

1. **Ctrl+Z/redo consistency — 5–10 engineering days for audit + first complete pass; 2–4 weeks if image/paint operations need a true transaction/snapshot architecture.** Current 0.21.10 patch removes two unsafe undo pushes and adds undo to reversible scene toggles. Still need Blender 5.3 interaction tests for: face detach, entering/exiting both paint modes, texture paint strokes, lightmap paint strokes, undo/redo after a stroke, bake/Undo Last Bake, restore source lightmap, toggles, map close/reopen and save/reopen. Define which operations are true edits versus mode/context transitions. Never add UNDO indiscriminately to direct pixel-buffer writers.
2. **Preview brightness calibration — 3–6 days.** Source/Baked preview is a material emission multiplication of albedo and lightmap; Eevee/Cycles live preview uses separate approximate scene lights. Capture matched material/light samples from one test map, separate color-management vs light-energy causes, calibrate each preview path independently, and add regression measurements. User needs to validate the result visually.
3. **Lightmap seam/blur defect — 4–8 days for diagnosis and likely fix, potentially 2 weeks if UV/atlas/export assumptions are involved.** Existing atlas uses 2-pixel gutters, closest interpolation, centered luxel UVs and Cycles EXTEND margin. Do not increase blur/margin blindly. Reproduce with a map showing adjacent face edges; inspect UVs, atlas pixels and exported per-face samples at 1x/2x/4x resolution. Test import, bake, paint, save/reopen and BSP export.
4. **Cycles bake performance — 3–5 days profiling, then 5–10 days for a demonstrated optimization.** Cycles is about 98% of reported time (3m30 of 3m34). Benchmark controlled map/device/sample/atlas/material/lights cases, measure bake stage and GPU/CPU utilization. Current bake enforces at least 96 samples and 2 default diffuse bounces. Do not reduce quality silently; expose any speed/quality tradeoff.
5. **Generic brush shadow policy — 2–4 days to finish default and _shadow 1/-1 behavior plus map validation; another 5–10 days for exact _shadowself, _shadowworldonly, _switchableshadow.** 0.21.10 now handles any inline model classname for the common default and full-shadow cases. Special modes require model-aware ray filters or bake-only visibility proxies; switchable shadows also require style/channel semantics.
6. **Lighting fidelity gap audit — 5–10 days to inventory/compare and document; feature additions depend on chosen scope.** Build controlled ericw reference maps for direct falloff, sky/sun, colored light, light styles, minlight, dirt, bounce, surface emitters, two-sided surfaces and texture policies. Prioritize issues that materially change ordinary BSP29 maps. Full ericw parity is not a 1.0 promise.
7. **Regression map suite and release hardening — 5–8 days.** Maintain a small deterministic BSP29 fixture plus representative real maps, verify import/export round trips, texture/WAD behavior, face metadata, inline entities, lightmap preservation, clean install/upgrade and Blender 5.3 save/reopen. Prepare known-limitations docs, release notes and rollback package.

### Recommended critical path

- First user test of 0.21.10: secret door default shadow behavior, explicit _shadow 1, ordinary doors/platforms, and Ctrl+Z/redo sequences involving paint-mode entry, painting strokes, detaching faces and toggles.
- Then fix any reproduced undo inconsistency before broadening other work.
- In parallel, reproduce the preview brightness and seam issues with a shared test map and exact screenshots/diagnostics.
- Profile Cycles only after a repeatable baseline and quality metric exist.
- Complete special shadow modes only to the degree required for real BSP29 mod compatibility; document any unsupported special keys.
- 1.0 RC remains classic Quake 1 BSP29 only. BSP2/2PSB and other dialects remain post-1.0.

---

## SLOPGATE 0.21.11 — undo journal and lightmap gutter pass — 2026-11-14

### Implemented in source

- Version metadata synchronized to 0.21.11 in both the add-on module and Blender manifest.
- Added image_undo.py, a session-local image-pixel journal synchronized to Blender's native global undo/redo.
  - Each journaled map edit captures pre-edit and post-edit pixels for the image datablocks it mutates.
  - The map object carries an undo-state token; Blender restores that token with its normal undo state.
  - undo_post and redo_post handlers restore the matching compressed float-image snapshot only when that token changes.
  - Ordinary Texture Paint strokes and paint-mode/target transitions do not change the token, leaving native Texture Paint stroke history alone.
  - The journal is bounded to 96 states per map and cleared on add-on unregister or file load; Blender undo itself is session-local.
- Enabled one native Ctrl+Z/redo entry for Quake Direct bake, Cycles bake, Undo Last Bake, Restore Imported BSP Lightmaps and Change Lightmap Resolution. Direct image-buffer writes are restored by the journal; mesh/material/object state remains handled by Blender.
- Bake/resolution cleanup now retains old generated snapshot image datablocks as fake-user history images rather than deleting IDs that a Blender redo state may need.
- Added explicit per-face atlas gutter dilation:
  - Each lightmapped face core rectangle is identified from atlas metadata.
  - Its reserved gutter is filled from its own nearest edge luxels, including corners.
  - Adjacent face islands are never blended; overlapping expanded gutters fail closed.
  - The pass runs when the imported lightmap atlas is built and after a Cycles bake, including partial bakes.
  - Core luxel samples are unchanged, so BSP export values still come from the face interior.
- Added pure-Python regression tests for the image undo/redo journal and face-gutter dilation.

### Important limitation still under investigation

The gutter pass addresses atlas filtering/bleed inside Blender and makes per-face padding deterministic. It does not yet prove that the separate in-game edge clipping reported for engine-side lightmap blur is solved. Classic BSP29 does not expose a simple per-face padding field; any engine-side fix must preserve the exact texinfo projection and avoid inventing light from an adjacent face with a different normal, light occlusion or material. That part needs a controlled compiled map and Ironwail comparison before changing export samples.

### Verification boundary

- Standalone unit tests and Python syntax checks can verify the journal state machine and pure atlas-dilation logic.
- Actual Ctrl+Z/redo behavior with Blender 5.3 still needs GUI validation for bake, Undo Last Bake, source restore, resolution changes, detach faces, Texture Paint strokes, lightmap paint strokes, map switching and save/reopen.
- The Blender undo_post/redo_post callbacks are implemented but have not been exercised inside a running Blender process in this environment.
- The atlas gutter change needs a visual comparison at 1x, 2x and 4x resolution, plus a compiled Ironwail test for the in-game blur/crop issue.

### 0.21.11 follow-up: generated image datablocks included

- Face detachment now journals the generated face-local paint images (or packed shared atlas) as the post-state of the same Blender undo operation. The generated image datablocks are kept as fake-user images so redo can reattach and restore their contents.
- Lightmap-resolution rebuilds journal the newly generated atlas image and now treat preview-switch failures as warnings after a successful rebuild, preserving a valid undo step.
- Quake Direct bake's previous snapshot is retained, and both Direct and Cycles bake journal their newly created pre-bake snapshot image as well as the edited atlas.
- The journal now supports operations that create images as well as those that modify existing images.

### Undo-journal preservation fix

- Before every journalled operation, refresh all image snapshots already associated with the current undo token, not only the image(s) the new operation will edit. This preserves native Texture Paint changes made between SLOPGATE operations, including when the next operation edits a different image.
- Added a regression test for the sequence: SLOPGATE edit → native paint stroke → unrelated SLOPGATE edit → Ctrl+Z.

### Undo journal storage and transition model

- Image history is now stored as compressed float buffers in a temporary session directory, not retained as large Python byte strings in RAM or embedded in the .blend file.
- The journal stores operation transitions: before/after snapshots only for images changed by that operation. Undo restores the transition's before side; redo restores its after side.
- This deliberately avoids replaying stale snapshots for unrelated images. A Texture Paint stroke on texture A therefore remains intact when a later lighting operation edits image B.
- History length follows Blender's configured undo-step preference (with a safe bound); temporary snapshot files are pruned when branches are discarded, history expires, the add-on is disabled or a .blend is loaded.

## SLOPGATE 0.21.12 — undo regression runner and luxel block edge pass — 2026-11-14

- Added `tools/run_blender_undo_regression.py`, a one-command Blender integration runner. It creates disposable test datablocks and drives a real `REGISTER, UNDO` operator through Blender Undo/Redo; checks stacked operations, rollback, unrelated image edits, redo-branch invalidation, generated images, edge-block canonicalization at 1x/2x/4x, and .blend save/reopen in a child Blender process. It writes TXT and JSON reports to the system temp directory.
- The runner is compiled by CI but has **not** yet been executed inside Blender 5.3 in this development environment. Its simulated unrelated Texture Paint pixel edit checks journal isolation, not an actual mouse-driven native paint stroke.
- Added `collapse_rgba_luxel_blocks` to `bake_scope.py`. For supersampled Cycles lightmaps, each face-local luxel block is now reduced to its geometric centre sample (four-pixel bilinear centre for even block sizes) and made uniform before face-local gutter dilation. This aligns the editable preview block with the one luxel value exported to BSP and removes within-luxel raster softness. Gutter pixels and other face cores are not touched.
- The Cycles bake records the number of canonicalized luxel blocks in `qss_last_bake_luxel_blocks_canonicalized`.
- Pure-Python regression tests cover 1x/2x/4x block consistency, centre sampling, unchanged gutters, and invalid partial blocks.
- Verification: GitHub Actions QSS Python tests passed for final source commit `31e37386b6312945964c3d1bd972fb576c8fc9eb` (compileall, standalone suite, package assembly and upload). Final package artifact `Quake-Surface-Studio-v0.21.12-Blender-Install` SHA-256: `b52070532b8eeec0540dda7a6c617bf07cdbe28ce49d92707d861199a52128ef`. The Blender integration runner itself still requires execution in a real Blender UI session.
- Limitation: this pass targets softness caused by variation inside supersampled luxel blocks in the Blender lightmap atlas. It does not claim to solve engine-side face-edge clipping/bleed; verify a compiled map in Ironwail before calling that separate issue resolved.

## 2026-11-14 — Lightmap face-edge filtering work (SLOPGATE 0.21.13)

The user has paused undo/redo investigation. Do not spend further time on global
undo testing unless the user reports a reproducible issue while testing other
features.

### Findings

- The earlier `collapse_rgba_luxel_blocks` change addresses softness *inside*
  supersampled luxel blocks. It does not solve lightmap filtering at BSP face
  boundaries.
- Atlas gutters are not automatically part of a face's exported BSP lightmap
  sample rectangle.
- The classic BSP29 renderer path derives each face's lightmap extent from its
  texinfo projection. The inspected Ironwail path packs that exact per-face
  extent and has no observed `DECOUPLED_LM` handling. A separate per-face
  border cannot be represented in that classic fallback without changing
  texture mapping or requiring engine support.
- `DECOUPLED_LM` is a BSPX extension with explicit per-face dimensions and
  world-to-lightmap vectors. Engines that implement it can use independently
  expanded sample grids. The inspected ezQuake renderer applies the conventional
  half-texel offset when converting those coordinates to texture UVs.
- Support for `DECOUPLED_LM` in the user's Quake rerelease target is not
  confirmed. Do not claim that this change fixes the rerelease or Ironwail
  until the user tests the Enhanced export in the actual engines.

### 0.21.13 implementation

- Added `lightmap_export.add_half_luxel_edge_padding`. It builds a one-sample
  rim around an eligible face grid by half-luxel resampling with edge clamping,
  increases each dimension by one sample, and shifts the per-face projection origin by
  +0.5 luxel on S and T. For classic-derived records this is represented by
  moving `s_min` and `t_min` outward by half the selected luxel spacing; for
  explicit decoupled records the two vector intercepts are increased by 0.5.
- Integrated this rim only into the Enhanced `DECOUPLED_LM` sample payload.
  The vanilla BSP29 fallback remains unchanged.
- Added the `SLPG_LMPAD` BSPX marker (version byte 1) so importing and
  re-exporting an already padded SLOPGATE BSP does not repeatedly add rims.
- Faces whose width or height would exceed the per-face 256-luxel limit are
  left unchanged. The export log reports padded and skipped counts.
- Added pure-Python tests for sample interpolation, dimensions, classic and
  explicit projection offsets, maximum dimensions and invalid RGB buffers.
- Version metadata and README updated to 0.21.13.

### Required manual validation

1. Export a copy with **Enhanced** mode (not Classic) and inspect the resulting
   BSPX `DECOUPLED_LM` plus `SLPG_LMPAD` entries.
2. Compare the troublesome edge in the Quake rerelease. Confirm whether that
   engine actually consumes `DECOUPLED_LM`; if it ignores the extension, the
   classic fallback is intentionally unchanged.
3. Open the same map in Ironwail. Expect no edge-rim change from this Enhanced
   extension unless a future engine-side/format-specific path is added.
4. Check ordinary face interiors for any visible half-luxel softening and
   verify that no sample-grid overflow occurs on large faces.
5. Blender GUI baking, rerelease runtime, and Ironwail runtime have not been
   tested by the assistant.

### User runtime result — 0.21.13 edge-rim test (2026-11-15)

The user exported with BSPX and tested the map in both the Quake 2021 rerelease
and Ironwail. They reported **no visible difference**; the original face-edge
artifact remains.

Interpretation:
- This confirms the 0.21.13 half-luxel rim is not affecting either of the
  user's tested render paths.
- Ironwail source was inspected: its classic lightmap packing and drawing path
  derives each face rectangle from classic texture extents and has no
  `DECOUPLED_LM` reader. A BSPX rim is therefore ignored by this path.
- Public QuakeSpasm code documents 2021 rerelease/Q64 compatibility, but has no
  `DECOUPLED_LM` reader either. This does not prove the proprietary rerelease
  executable has identical internals; the user's no-change result is the
  direct evidence for that target.
- BSPX's DECOUPLED_LM format is documented and implemented by FTE and ezQuake.
  That offers a separate renderer in which to verify whether the SLOPGATE
  expanded dimensions/projection are read, but it does not solve the user's
  two target engines.

Do not keep adjusting the Enhanced-only border and calling it a fix. The next
candidate must affect classic BSP29 samples consumed by both renderers. Classic
BSP29 couples texture projection and lightmap extents; a data-only extra border
cannot be expressed independently the way DECOUPLED_LM can. A likely
compatibility strategy is to investigate boundary-aware blending of samples
between BSP faces that share an actual geometric edge. This could soften
discontinuities in the classic lightmap data, but risks light leaking across
true lighting/shadow boundaries and needs to be tested against the user's
actual source map before implementation.

Request the original source BSP and the exported BSPX-edited BSP, plus a
screenshot with the offending edge identified, before implementing a
map-specific or global boundary-blending algorithm. No classic-edge fix is
implemented yet.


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


## 2026-12-01 — Latest E1M1 Eevee material probe result

User ran the `c8842eecc02f71616cf19a3fe1a4361269b571ec` diagnostic on E1M1 in Blender 5.3.0. The largest chart contains 2,301 rectangular grid positions; projected polygon coverage estimates 892 receiver-valid centres, with 1,409 positions being empty chart space. Known opaque diffuse control: Combined mean RGB 0.308309; AOV tags 798 centres (798/892 = 89.5% of the projected coverage estimate). Copied imported materials (slots 7, 21, 48; RENDER / DITHERED; Principled output) under a known Sun and with map lights disabled: AOV also tags 798 centres, but Combined mean RGB is only 0.000492704 (about 626× lower than the control). This strongly points to imported material shading/albedo as the cause of the near-black known-Sun result, not camera framing or AOV tagging. The remaining 94 projected-polygon centres not tagged need a separate raster/sample alignment/edge/occlusion investigation; do not treat empty chart cells as missing samples. The ordinary restored-light capture still reports all-black Combined and AOV, so that remains a separate unresolved issue.

Next: inspect the three source material node trees and their image datablocks/colour spaces/UV links/base-colour values/alpha paths. Render an unlit diagnostic driven by each material's evaluated albedo (not a replacement flat grey), per material. Separately investigate why the ordinary restored-light capture loses its AOV. Preserve fail-closed sampling; no atlas writes, Cycles or ericw changes. Full probe interpretation and report are in `ai chat history/EEVEE_LIGHTMAP_CAPTURE_SPIKE.md` and `ai chat history/Slipgate_Chat_History_Clean.md`.


## 2026-12-01 — Per-material albedo diagnostic build

Implemented in commit `78c04a61b5223c489f7c7c87d6b72dd9cd96eefa` on `feature/eevee-chart-lightmap-bake`. The probe now inspects each chart material's active Surface/Principled node, Base Color source/default, Metallic, Roughness, Alpha, IOR/Coat where available, image datablocks, dimensions, image colour space, source/packing/file status, interpolation, UV/vector input, and a small representative image-pixel sample. It additionally copies each source material into the disposable scene, routes the evaluated Principled Base Color into an unlit Emission shader, ignores Alpha for this albedo-only measurement, tags that material's pixels with the chart AOV, and renders each source slot separately. All target polygon material assignments and imported light visibility are restored; original materials, original map and production atlas remain untouched.

CI push run `46555548441` passed Python compilation, the complete standalone unit suite, add-on version read, package assembly and artifact upload. Version `0.21.28`; artifact ID `15442543364`, size 360,025 bytes, digest `sha256:40bec069dfd4c7d9fe49921437aac4792b431d13953f6e11b1a055cd8dd16118`; download: `https://github.com/ChnuckiErdbeer/Quake-Surface-Studio/actions/runs/46555548441/artifacts/15442543364`. CI assembly explicitly verifies `dist/quake_surface_studio/__init__.py`. Push workflow is successful; PR-triggered workflow `46555556585` was still running when recorded. No Blender runtime render has been run by the assistant. The user must install and run the manual probe in Blender 5.3.

Next result should be compared per source slot. If unlit Base Color is near black, investigate loaded Quake textures, source pixel ranges and colour-space interpretation. If albedo is normal but known-Sun Combined remains dark, investigate Principled/material lighting properties separately. The ordinary restored-light capture's all-black AOV remains a separate unresolved path.

## 2026-12-01 — Corrected interpretation of per-material probe

User ran the previous albedo diagnostic on E1M1 in Blender 5.3.0. It reported source material slots 7/21/48 with Principled Base Color unlinked and black defaults, while their packed Quake texture images contained non-black pixel samples (means 0.170792, 0.238337, 0.0992953 respectively). This is **not evidence of broken albedo**: inspection of the live material factory showed this is the intended Original/Baked lightmap-preview graph. _install_lightmap_nodes() intentionally routes base texture through qss_role=lightmap_multiply with the lightmap image into Principled Emission, and sets Principled Base Color to black to prevent scene lights from relighting a baked Quake lightmap. The diagnostic incorrectly used Base Color as the albedo source. Previous conclusion that imported material albedo itself was black is withdrawn.

The report also shows 892/2301 chart grid centres geometrically inside target polygons, with 798 AOV-tagged in the known-grey control (798/892, 89.5% of the projected estimate). This is useful but the remaining 94 centres still need pixel/edge/occlusion analysis. The ordinary restored-light capture remains all-black Combined/AOV and is still unresolved; do not infer its cause from the black Principled Base Color.

Corrective diagnostic code committed as 3772ca2dc3e0ef10d1f47e94b9e914680e40b2cd: identify the Quake base texture Image Texture by qss_role=base_texture (fallback: non-lightmap image / QSS_TEX image) and route that image's Color output directly to unlit Emission for the per-material albedo render. Report image role and Color-output destinations. The controlled known-Sun test now uses temporary copies switched to the actual live/diffuse state: connect the base texture image to Principled Base Color and disconnect baked-lightmap emission. This isolates real-time diffuse material response without modifying source materials. Report current qss_preview_mode. This is diagnostic only; no production material or atlas changes.

### Corrective diagnostic build verification

- Source commit: 3772ca2dc3e0ef10d1f47e94b9e914680e40b2cd.
- Add-on version: 0.21.28.
- Push CI run 46557692986: success; Python compilation, standalone tests, version read, Blender folder assembly and artifact upload all passed.
- PR CI run 46557701591: success.
- Blender installer artifact ID 15443998124, size 360,720 bytes, digest sha256:606e372ba250e6b50a8ff450583d1cfab30d905083d3ca00b8b29641cecb6093.
- Download: https://github.com/ChnuckiErdbeer/Quake-Surface-Studio/actions/runs/46557692986/artifacts/15443998124
- Package assembly verified dist/quake_surface_studio/__init__.py. No Blender runtime render has been run by the assistant. The user must run the manual E1M1 probe in Blender 5.3.

## 2026-12-01 — Fixed tuple/material append failure in realtime diagnostic

User ran build commit 3772ca2 and reported Blender 5.3 TypeError in _render_original_material_under_test_sun(): IDMaterials.append() was passed a tuple rather than a Material. Root cause: _make_realtime_material_aov_copy() intentionally returns (temporary_material, diagnostic_metadata), but caller stored the entire tuple in material_by_slot and appended it to mesh.materials.

Fix committed as 4d492ea9d705efb16d0d7028c448e2f4cdfbf131. Caller now unpacks the pair into realtime_material and material_info, appends only the Blender Material, retains per-slot metadata and includes it in the probe report. No production/source materials, atlas, or preview state are modified. This is a diagnostic-only fix.

Verification: add-on 0.21.28. Push CI run 46559340824 completed success. Python compile, standalone tests, add-on version read, Blender package assembly and artifact upload all passed. Artifact ID 15445700240, size 360829 bytes, digest sha256:45cf34f85a59f4d5f511feb6d51c1ad7c72c79b510f2859604dd00d7b77e932e. Installer: https://github.com/ChnuckiErdbeer/Quake-Surface-Studio/actions/runs/46559340824/artifacts/15445700240. Package layout root is quake_surface_studio/__init__.py. No Blender runtime render has been run by assistant; user should rerun manual E1M1 probe in Blender 5.3.


## Communication style for future SLOPGATE work

Write for game enthusiasts in an informed game-magazine style: lively, clear and technically grounded. Explain rendering and Quake-specific jargon when it first matters. Avoid exaggerated role-play, invented developer personas, and imitation of named people. Keep the engineering precise; clearly distinguish source inspection, automated tests, user-reported runtime results and unverified hypotheses.

## 2026-12-01 — E1M1 source-preview probe and material-slot instrumentation fix

### User's latest Blender 5.3 report

User ran the corrected material diagnostic on E1M1 in `source` preview mode. Key findings:
- Chart 1: 21 faces, 59×39=2301 chart positions; 892 projected centres fall inside receiver polygons; 1409 are empty rectangle positions.
- Original receiver material slots are 7, 21 and 48. Base texture images are packed and have the expected `qss_role=base_texture`; lightmap images have `qss_role=lightmap`. Their base texture Color outputs feed `Mix (Legacy).Color1`, while lightmap Color feeds `Mix (Legacy).Color2`. This confirms the baked-preview graph routes the multiplied texture/lightmap result downstream, not Principled Base Color.
- Known-grey control: 798 AOV-tagged sample centres (798/892 projected geometry-valid estimate).
- Temporary live/diffuse copies under a known Sun: 798 tagged; Combined mean 0.00902345, max 0.078125. This is nonzero and demonstrates that the copied Quake texture inputs can produce a lit response when explicitly switched into diffuse state.
- Per-slot unlit albedo captures: slot 7 tagged 306, RGB mean 0.0247375; slot 21 tagged 0, mean 0; slot 48 tagged 430, mean 0.0109566. The zero slot-21 sample count is not evidence that the texture image itself is black: it may reflect sample-centre alignment/coverage for those polygons. Keep it separate from the sampled packed-image statistics.
- The ordinary instrumented capture still returns all-black Combined/AOV and zero tagged centres. Reported target material index was `[1]`, despite source chart faces using slots 7/21/48. This strongly suggests a slot-index remapping bug in the disposable capture mesh.

### Root cause and correction

In `_instrument_mesh_object()`, the code cleared `mesh.materials` and only then read each polygon's `material_index`. Removing IDMaterial slots can clamp/reset those indices; the code could therefore mistake every original face as source slot 0, then assign target variant 1. This is consistent with the reported target index `[1]` and the ordinary capture's black output. This is a strong code-level diagnosis, but the corrected Blender runtime probe must confirm it.

Commit `2e184560fc27a6eacc3559f8fb699746c3270d8e` fixes the ordering: snapshot every polygon's original slot indices before clearing slots, build temporary AOV variants, then remap using the saved indices. It adds a JSON audit on the disposable capture object and reports target source-slot → AOV-slot mapping and face counts. The fix touches only cloned capture geometry; it does not modify the source BSP mesh, source materials, preview state, or production atlas.

### Build verification

- Add-on version: 0.21.28.
- Push CI run 46561404375: success. Python compile, standalone tests, version read, Blender package assembly and artifact upload all passed.
- PR CI run 46561411819 was still in progress when this note was written; push CI is the completed required verification.
- Artifact ID 15445782429, size 361470 bytes, digest `sha256:bbb09cb7fa7c73455fbea5db5e754c99b67afbc886d2631da1864f53ab503cf9`.
- Installer: https://github.com/ChnuckiErdbeer/Quake-Surface-Studio/actions/runs/46561404375/artifacts/15445782429
- Package layout root is `quake_surface_studio/__init__.py`.
- No Blender runtime validation by assistant. Next action: install this build and rerun the manual E1M1 probe. The decisive new lines are the target source-slot → temporary AOV-slot mapping and target face counts by original source slot.


## 2026-12-01 — E1M1 slot-remap fix confirmed; shadow diagnostics next

User ran the material-slot remap build on Blender 5.3.0, map `e1m1.bsp_QSS.001`, preview mode `source`. The report confirms:
- Target chart still contains 21 faces and 2,301 rectangular chart positions; projected geometry coverage remains 892 centres, with 1,409 empty rectangle positions.
- Original target source material slots are 7, 21 and 48. Their base texture Color outputs feed `Mix (Legacy).Color1`; lightmap Color outputs feed `Color2`.
- Slot remapping is now correct: target polygon material indices are `[15, 43, 97]`, mapping source slots 7→15, 21→43, 48→97. Target face counts are 16, 2 and 3 respectively (21 total).
- Known diffuse AOV tags 798 centres; temporary live/diffuse imported material AOV also tags 798. The ordinary full-scene AOV now tags 798 instead of zero. Ordinary Combined is nonzero (RGB mean 0.00282889, max 0.0241241); AOV mean/max 0.297924/1. This confirms the material-slot remap bug was a real cause of the previously black ordinary capture.
- Known diffuse and imported live-material test Sun outputs are now similar in whole-image brightness: Combined mean 0.00236574 vs 0.00233743, max 0.0241241 for both. The earlier claim of a ~626× imported-material darkness is superseded; it was measured before the slot remap fix and is not a valid post-fix material comparison.
- Per-slot unlit base-texture captures: slot 7 tagged 306, mean RGB 0.024968; slot 21 tagged 0, mean 0; slot 48 tagged 430, mean 0.0109611. Slot 21's zero tagged centres is a raster/visibility/sample result, not proof the packed image is black.
- Known diffuse full-image mean is 0.00236574 in this run, much lower than the earlier pre-slot-fix run's 0.308309. Because the fixed slot mapping now restores the actual map's non-target material variants as occluders, shadowing/occlusion is a leading hypothesis, not a proven explanation. Whole-image averages include large empty/black regions and are not suitable as a luxel brightness metric.
- The report confirms 254 map objects cloned; 252 imported lights (224 POINT, 28 SPOT; 20 SPOT energy zero); capture remains disposable; production atlas NOT MODIFIED.

Code commit `a2c1e9635cf9bffb6b10424b7ad2eba74cc67d73` adds:
- Per-tagged-luxel RGB and luminance min/mean/max for known diffuse and imported live-material controls, using the AOV mask rather than the whole image.
- A known-grey control rerender with the test Sun's `use_shadow=False`, preserving geometry/material/AOV and restoring the original Sun shadow flag in `finally`.
- Reported shadowless output and a geometry-valid-but-untagged count; the main capture timing label now correctly describes all diagnostic passes.

Push CI run `46563878476` was in progress when this handoff note was written. Do not distribute an installer or claim CI success until the workflow finishes and the artifact/package layout is verified. Blender runtime validation for commit a2c1e963 has not yet been performed. Next user test: rerun E1M1 and compare shadow-on versus shadow-off **tagged-centre luminance**, not whole-image mean. If shadowless brightness rises sharply, scene geometry occlusion/shadowing is responsible; if not, inspect Sun orientation/energy, normals and Eevee light settings. Keep atlas writes disabled and fail closed on missing samples.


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

## 2026-12-01 — Eevee receiver self-shadow exclusion confirmed on E1M1 chart 1

### User Blender 5.3.0 runtime report

The follow-up E1M1 probe reports that the current chart's receiver faces are now excluded from the temporary shadow proxy:
- Chart 1 has 21 target faces; **21 receiver faces excluded** from the proxy.
- Proxy retains 6,127 faces; 457 inline-model faces are excluded by ericw policy.
- Only BSP model 0 (world geometry) remains eligible to cast shadows; no unmapped inline model IDs.
- The production atlas was not modified; all 32-bit EXR captures remained diagnostic outputs.
- The capture still tags 798/2,301 chart centres. Geometry projection estimates 892 valid centres, leaving **94 projected geometry-valid centres not tagged**. The other 1,409 positions are empty space inside the rectangular chart grid, not failed samples.
- No out-of-bounds or non-finite samples were reported.

The known opaque diffuse control now reports tagged-centre mean luminance **0.944983 with shadows enabled**, compared with **0.984453 with shadows disabled**. The shadow-on result is therefore close to the no-shadow result (about a 4% mean reduction), unlike the earlier near-black shadow-on capture. This confirms the receiver-face self-shadow diagnosis for this chart. The minimum shadow-on tagged luminance is still 0, so a small number of samples may remain fully occluded; the mean does not imply that every luxel is lit.

The report did not include the source commit or installer artifact identity. Do not associate this runtime result with a particular SHA or package unless independently confirmed.

### Material interpretation correction

The report's imported-material test under a known Sun has tagged-centre mean luminance 0.0277898, versus 0.944983 for the neutral 0.65-grey control. This is not an apples-to-apples material comparison: the imported Quake base textures are dark, their image nodes are tagged sRGB, and the EXR output is scene-linear.

The source-image diagnostic averages are 0.170792 for slot 7 and 0.0992953 for slot 48. Applying the sRGB transfer function to those averages gives approximately 0.02472 and 0.00991 linear, close to the captured unlit albedo means 0.024968 and 0.010961. The low EXR values are therefore broadly consistent with normal sRGB-to-linear conversion and dark source albedo, not evidence by themselves of a broken material or lighting path. The direct conversion of an average is only a scale comparison, not a substitute for per-pixel image sampling.

Slot 21 has two target faces and no tagged centre in its isolated albedo pass. This does not establish a shader failure; its geometry may not contain a full luxel centre. Do not silently fill such positions.

The report's final ordinary Combined pass was run with preview mode = source. It preserves the source-preview shader and is not a clean measurement of the live/diffuse lighting path. The imported-material-under-known-Sun pass explicitly forces temporary live/diffuse materials and is the relevant material-path check.

### Next diagnostic

Instrument the visibility/emission diagnostic at the same chart luxel centres. Compare visible receiver centres against AOV-tagged centres to determine whether the remaining 94 positions are hidden by other geometry or lost in the material/AOV path. Then test additional charts (including different orientations and inline models) before any atlas write path is designed. Keep Eevee opt-in; Cycles, ericw integration and production atlas remain untouched.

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



## Current session update — 2026-12-01: 0.21.31 Eevee runtime feedback

- User installed SLOPGATE 0.21.31 in Blender 5.3 on Linux.
- Two distinct reported exceptions: (1) `can only assign array (not "tuple") to array slice`; (2) latest report: `Eevee could not capture 17 receiver luxels in chart 1`, first coordinates `(0,0), (6,0), (0,1), (0,2), (0,3), (0,4), (0,5), (0,6)`. User confirms production atlas remained unmodified.
- The 17-sample failure is a capture-coverage validation failure; do not black-fill or partially commit. Need the full chart report to distinguish empty grid positions from emission-visibility/AOV/raster misses.
- The tuple/array-slice TypeError is separate; obtain full traceback to identify exact assignment before patching.
- **Critical source audit caveat:** PR #7 head inspected 2026-12-01 is `e840cad9ebcb2fa4625e43652f4a4ca993f3f811`. Current branch `addon.py` expects `bake_world_charts()` to return production atlas fields (`pixels`, dimensions, receiver face list, captured/expected luxels), but the branch's `eevee_lightmap_bake.py` currently has an experimental-probe module header and returns diagnostic report/output paths/counts instead. This source contract mismatch must be resolved and exact installer contents verified before further code edits or packaging. Do not assume the user's installed ZIP exactly matches this branch snapshot.
- User's updated style preference: accessible, technically sound game-magazine writing for game enthusiasts. Do not use the prior Carmack/Romero persona framing or exaggerated role-play.
- Detailed dialogue/result appended to `ai chat history/Slipgate_Chat_History_Clean.md` in commit `12e8939012766810a896ba3eb810c21920eac4d6`.


## 2026-12-01 — Correct active branch and current build: SLOPGATE 0.21.32

The previous handoff section records the user's 0.21.31 test. The active source branch inspected after that report is **feature/eevee-chart-lightmap-bake**, not fix/0.21.17-world-aligned-lightmap-charts.

### Current source/build identity

- Active branch: `feature/eevee-chart-lightmap-bake`.
- Branch head at this inspection: `9d8b0460b192f9391c09bcd4c43742cb0f79fe29` (2026-12-01 05:25 UTC, “docs: update handoff with 0.21.31 Eevee feedback”).
- Add-on manifest version: **0.21.32**. The version-setting source commit is `e840cad9ebcb2fa4625e43652f4a4ca993f3f811`.
- The earlier `experiment/eevee-lightmap-capture-spike` branch remains at 0.21.28. The `fix/0.21.17-world-aligned-lightmap-charts` branch inspected in the previous session also remains at 0.21.28. Do not use either as the latest source baseline.
- Eevee bake implementation lives in `quake_surface_studio (zip me for blender)/eevee_lightmap_bake.py`; the production operator integration is in `addon.py`.
- In current `addon.py`, the bake operator selects `_execute_eevee_object_mode()` when `scene.qss_bake_backend == 'EEVEE'`; otherwise it retains the Cycles path. Eevee is therefore an actual opt-in bake backend in this branch, not merely a viewport preview.
- Current `eevee_lightmap_bake.bake_world_charts()` returns the uncommitted atlas pixel buffer, dimensions, receiver-face list, captured/expected luxel counts, chart count and duration. The add-on validates those results, creates a temporary image for validation/calibration, and only then merges or writes to the production atlas. Exceptions cancel the operation; the surrounding image-undo transaction rolls back. The stale module docstring was corrected in commit `74233640d8c0110ed63ecdb07d97cc8d9a170e58`.
- The Eevee backend currently supports world-aligned BSP lightmap charts. It rejects receiver faces in the requested scope that use a different projection. Selected-face scope includes the intersecting complete world chart(s), because coplanar faces share the same chart lattice. Eevee capture is direct lighting/shadows only; diffuse GI is not included.
- The 0.21.31 source-audit note below saying that `bake_world_charts()` was missing and that the module returned diagnostic report fields is historical and **superseded by the 0.21.32 source**. Do not carry that mismatch forward as a current defect.

### 0.21.31 and 0.21.32 changes relevant to the current failure

- **0.21.31:** the build notes record an Eevee partial-bake scope correction. The user then reported two separate Blender 5.3 failures: (1) `can only assign array (not "tuple") to array slice`; and (2) the 17-receiver-luxel chart-coverage failure recorded below.
- **0.21.32:** commit `9c173fbee92691f608be767ac3f99a93775766eb` is titled “Fix Eevee atlas float-array pixel writes” and addresses the tuple/array pixel-write issue. The 0.21.32 version-setting commit is `e840cad9ebcb2fa4625e43652f4a4ca993f3f811`.
- The float-array write correction is separate from the receiver-coverage failure. The current capture code still collects geometry-valid chart sample centres, reads the Combined render and receiver AOV at each centre, and counts a receiver as missing when a sample is out of the image / unavailable or the receiver AOV does not reach the 0.5 threshold. It raises the same “could not capture … receiver luxels” error if any expected receiver sample is missing.
- No user Blender 5.3 result for 0.21.32 has been recorded yet. Do not claim the 17 missing luxels are fixed merely because the tuple/array write correction passed CI.

### 0.21.32 CI and installer

- Latest inspected QSS workflow run: `46582796282`, exact branch head `9d8b0460b192f9391c09bcd4c43742cb0f79fe29`, success.
- Python module compilation passed; **339 standalone tests passed**; Blender add-on package assembly and installer upload passed. CI verified that the install package contains `dist/quake_surface_studio/__init__.py`.
- Installer artifact: `Quake-Surface-Studio-v0.21.32-Blender-Install`, artifact ID `15455970908`, 369,253 bytes, SHA-256 `434dd3defd404094ca7fb9fa4a5c281e30ee05141a8b437ad202ebf3e9f3d641`, expiry 2027-03-01.
- Download: https://github.com/ChnuckiErdbeer/Quake-Surface-Studio/actions/runs/46582796282/artifacts/15455970908
- CI verifies Python/source contracts and package assembly, not an actual Blender Eevee render/bake.

### Current unresolved test — 17 receiver luxels in chart 1

The user-provided 0.21.31 result is:

> Eevee bake failed; the atlas was not committed: Eevee could not capture 17 receiver luxels in chart 1 (first: (0, 0), (6, 0), (0, 1), (0, 2), (0, 3), (0, 4), (0, 5), (0, 6)). The production atlas was not modified.

Facts:
- The production atlas remained unchanged, as required. Preserve this fail-closed behaviour.
- The first eight reported positions are clustered on chart 1's outer row/column. Treat this as a coordinate/raster/coverage clue, not a root-cause diagnosis.
- This is not the earlier empty-chart-rectangle confusion. The production bake path first computes `valid_samples` using `_chart_geometry_valid_sample_mask()`, then checks only those projected geometry-valid centres against the rendered receiver AOV and Combined image. A sample is marked missing when the AOV sample is unavailable or its red channel is below 0.5 (or the render sample cannot be read).
- The error message is still present in the current 0.21.32 validator. The separate 0.21.32 float-array write fix does not establish that sample coverage now passes.
- No complete `QSS Eevee Chart Capture Report` from the 17-luxel failure is recorded in this handoff. The first-eight coordinate preview alone is insufficient to identify whether the fault is geometry projection, pixel-centre alignment, raster coverage, AOV coverage or a valid geometry sample lying on a rasterized edge.

### Next test and investigation order

1. Re-test the same map/chart in **0.21.32** with Blender 5.3. Record the installed artifact/version and capture the full `QSS Eevee Chart Capture Report`; do not infer 0.21.32 behaviour from the 0.21.31 result.
2. If the same samples fail, record for every missing `(sx, sy)`: geometry-valid membership, `_chart_sample_pixel()` result, render width/height, Combined RGB availability/value, AOV RGB availability/value, and the projected polygon edge distance. Include nearby successful samples for comparison.
3. Compare the receiver AOV to the target-emission visibility AOV at exactly the same chart centres. If visibility tags a position but receiver AOV does not, investigate material/AOV evaluation. If neither tags it, inspect raster edge coverage and geometry-to-pixel coordinate conventions.
4. Inspect the chart frame/layout and pixel-centre mapping before altering `guard_pixels`, `sample_spacing`, polygon epsilon or the AOV threshold. Do not hide misses by lowering the threshold or black-filling.
5. Keep the production atlas transaction untouched until every geometry-valid receiver sample passes. Keep Cycles and Quake Direct behaviour unchanged while the Eevee path is investigated.

### Documentation/source cleanup completed

- Add-on README now identifies 0.21.32 and documents the opt-in Eevee world-chart bake backend, projection limitation, direct-light-only scope, temporary shadow proxy and fail-closed atlas validation.
- Repository-root README now identifies branch `feature/eevee-chart-lightmap-bake` and version 0.21.32.
- Corrected the stale `eevee_lightmap_bake.py` module docstring in commit `74233640d8c0110ed63ecdb07d97cc8d9a170e58`.
- Preserve the detailed 0.21.31 user test record above. Do not rewrite it as a 0.21.32 runtime test.


## 2026-12-02 — SLOPGATE 0.21.33 receiver-coverage diagnostics

### Engineering task

The 0.21.31 user report found 17 missing receiver luxels in chart 1. The capture code classifies receiver positions using a boundary-inclusive 2D point-in-polygon test, then samples Eevee's rasterized receiver AOV at the mapped integer pixel. These are different coverage rules; positions near a polygon boundary may be geometry-valid but absent from the raster AOV. This is a hypothesis to test, not a confirmed root cause.

### 0.21.33 diagnostic implementation

- Added `lightmap_export.point_to_polygon_edge_distance_2d()` and three standalone regression tests for interior, boundary, exterior and degenerate-edge cases.
- Refactored chart polygon projection into `_project_chart_receiver_polygons()`; the same projected geometry is reused by the geometry-valid mask and failure diagnostics.
- The production Eevee capture now records every missing receiver sample's `(sx, sy)`, floating capture pixel coordinate, rounded pixel index, nearest receiver-polygon edge distance, receiver AOV RGB, Combined RGB and explicit failure reason.
- On a coverage failure only, a second unlit emission visibility/AOV pass runs on the disposable capture scene. Its RGB and AOV values are sampled at the exact failed pixel centres.
- The report is written to Blender Text datablock **QSS Eevee Bake Failure Diagnostics** and lists the diagnostic EXR paths.
- Missing samples still cause the bake to cancel. No threshold was lowered, no sample was black-filled, and the production atlas is not modified. The additional diagnostic renders run only after a failed coverage check; successful bake behavior is unchanged.
- The diagnostics should distinguish: visibility AOV tagged + normal receiver AOV missing (normal material/AOV path); both AOVs missing (geometry/raster/pixel-centre mismatch); AOVs tagged but Combined missing/non-finite (render-buffer/value issue).

### Build verification and installer

- Add-on version: **0.21.33**.
- Implementation commits:
  - `9ef2af2059501e7971340876ec310780f1e7a1ea` — instrument missing receiver luxels and write failure-only Blender Text diagnostics.
  - `6ecd5a77f4799aff9b51db54e5d9d169e0ac9535` — add polygon edge-distance helper.
  - `4c2509e39a2d4934477ab260c6a70d94f4388ff1` — add edge-distance regression tests.
  - `aa23d20b46235e52dd2f68429bbf1f1804e8e3db` and `6797a3a2a5bf2beedbe00fdad4d4aaa51bc3f698` — synchronize package manifest and sidebar version to 0.21.33.
- CI/package source commit: `8079f141593c57b8ba27299fd89ad025049a49aa`.
- QSS Python workflow run `46774804262`: success. Python compilation passed; **342 standalone tests passed**; package version read, Blender folder assembly and installer upload passed. CI verified the package root `dist/quake_surface_studio/__init__.py`.
- Installer: `Quake-Surface-Studio-v0.21.33-Blender-Install`, artifact ID `15554120950`, 372,283 bytes, SHA-256 `d1b6336175a919d83d2edef7fc726aee17663e3650beef63ed5ffa0bd48f23c9`, expires 2027-03-01.
- Download: https://github.com/ChnuckiErdbeer/Quake-Surface-Studio/actions/runs/46774804262/artifacts/15554120950
- An intermediate workflow on the manifest-only version bump failed because the sidebar constant was still 0.21.32. The subsequent internal version synchronization commit corrected this, and exact package/CI workflow `46774804262` passed. Do not treat the intermediate failure as the final build status.

### Verification boundary

- This is diagnostic instrumentation, not a fix for the 17 missing samples. Do not claim the coverage problem is solved until a Blender 5.3 run validates the same map/chart.
- CI verifies compilation, standalone tests, version synchronization and installer packaging only; it does not run Blender's Eevee renderer.
- Next user test: install 0.21.33, repeat the same E1M1/world-chart bake. If it fails, copy the complete **QSS Eevee Bake Failure Diagnostics** Text datablock. The report now contains the per-luxel evidence needed to select the next code change.


## 2026-12-02 — 0.21.33 Blender runtime retest: 17 receiver luxels still missing

The user installed/tested the 0.21.33 diagnostic build and reports the same failure on Eevee chart 1:

> Eevee bake failed; the atlas was not committed: Eevee could not capture 17 receiver luxels in chart 1 (first: (0, 0), (6, 0), (0, 1), (0, 2), (0, 3), (0, 4), (0, 5), (0, 6)). The production atlas was not modified. Details: Blender Text 'QSS Eevee Bake Failure Diagnostics'.

This confirms the 0.21.33 diagnostics execute far enough to create the named Blender Text datablock, but does not yet identify the root cause. The production atlas remains untouched. The full contents of **QSS Eevee Bake Failure Diagnostics** have not yet been supplied in the conversation.

### Required next evidence

Obtain the complete text from Blender's Text datablock **QSS Eevee Bake Failure Diagnostics**. It contains, for every missing sample:
- chart-space luxel coordinates;
- floating and rounded capture pixel coordinates;
- nearest receiver-polygon edge distance;
- explicit missing reason;
- receiver AOV and Combined RGB values;
- failure-only visibility RGB and visibility AOV values where that extra render succeeded.

Interpretation:
- visibility AOV tagged while receiver AOV is missing: investigate the normal copied material/AOV path;
- both AOVs missing: investigate camera visibility, geometry projection, raster coverage and pixel-centre conventions;
- receiver AOV tagged but Combined unavailable or non-finite: investigate render-buffer access/value handling.

Do not change the AOV threshold, point-in-polygon epsilon, guard band, sample spacing or atlas commit behavior until the actual per-sample values have been reviewed. Do not black-fill or discard receiver samples. Preserve the fail-closed atlas transaction.


## 2026-12-02 — SLOPGATE 0.21.34 Eevee edge-coverage correction

### New Blender 5.3 diagnostic evidence

The user supplied the complete **QSS Eevee Bake Failure Diagnostics** report for chart 1 of `e1m1.bsp`:

- Chart 1 contains BSP faces 6093 and 6094; the chart grid is 7 x 10 and the capture raster is 11 x 14.
- 53 of 70 geometry-valid luxels were accepted. All 17 missing samples lie exactly on projected receiver polygon boundaries (`edge_distance_px` is zero or floating-point noise).
- The missing samples form the perimeter rows/columns: the left boundary and bottom boundary, including chart corners.
- Both the normal receiver AOV and the independent unlit visibility AOV report the same fractional values. Edges are approximately 0.48–0.49 covered; corners are approximately 0.24–0.26 covered.
- The unlit diagnostic emission RGB is scaled by the same fraction (for example green emission 1.0 produces visibility green 0.4929199 at a 0.4929199 coverage AOV). This is direct evidence that raster antialiasing attenuates Combined RGB by the receiver coverage when the rest of the capture background is black.
- This is not a missing material AOV, missing geometry or non-finite Combined-buffer problem. The original boundary-inclusive geometry test is doing what it was designed to do; the old 0.5 AOV cutoff incorrectly rejected valid partially covered pixel centres.

### 0.21.34 code correction

- Added pure helper `bake_scope.normalize_coverage_rgb()` with a conservative minimum coverage of 0.125. It validates finite RGB/coverage values, rejects coverage below the floor or above the unit range, tolerates tiny float overshoot and divides linear RGB by coverage.
- Eevee chart capture now accepts valid partial receiver coverage at or above 0.125, requires the three AOV colour channels to agree, and normalizes Combined RGB by the AOV red-channel coverage before inserting the exact luxel.
- The 0.125 floor includes the observed quarter-covered corners while preventing unstable amplification of near-zero raster coverage. Any sample below the floor still rejects the chart and leaves the production atlas untouched.
- The chart coordinates, orthographic capture layout, guard pixels, sample spacing, Cycles backend, Quake Direct solver and atlas transaction semantics are unchanged.
- Added nine standalone tests covering full/half/quarter coverage, HDR values, tiny overshoot, below-floor and invalid coverage, malformed/non-finite RGB, and a source-level assertion that the Eevee chart capture calls the normalizer.
- The Eevee bake records how many luxels needed coverage correction in object metadata and its completion report.

### Verification boundary

The first Blender 5.3 runtime retest is now recorded below and confirms the previously failing E1M1 chart captures all 70 geometry-valid samples. CI still validates Python compilation, standalone tests and package assembly only; it does not execute Eevee. A one-chart pass does not yet establish a full-map bake or in-game visual parity.


## 2026-12-02 — SLOPGATE 0.21.34 Blender 5.3 runtime retest: chart coverage passed

The user tested the 0.21.34 Eevee coverage-correction build in Blender 5.3.0 on the same E1M1 chart that previously failed with 17 receiver luxels below the old 0.5 cutoff.

User-reported completion message:

> Eevee bake complete: 70 luxels across 1 charts; 52 edge luxels coverage-corrected; mean 0.01444. Direct lighting and shadows only; diffuse GI is not included yet.

### Result and interpretation

- **70/70 geometry-valid luxels captured** on the previously failing 7 x 10 chart. The 17 formerly rejected boundary samples no longer stop the bake.
- The Eevee bake operator reached its successful completion path and committed the atlas; this is a user-reported Blender runtime pass, not just a CI/source test.
- The reported mean is `0.01444`.
- The UI currently labels the count of 52 as “edge luxels coverage-corrected”. In code, this counter increments for any sample whose receiver AOV coverage is below 1.0, so interpret it more precisely as **fractional-coverage luxels**, not necessarily 52 samples exclusively on the geometric perimeter.
- This test covers one chart, not every chart in E1M1. It validates the fix against the reproducible failure but does not yet prove whole-map completion or visual parity in Ironwail.
- Expected scope remains direct lighting and shadows only; diffuse GI is not included in this Eevee backend.

### Current status and next validation

The specific 17-sample boundary-coverage failure is **runtime-confirmed fixed** on Blender 5.3.0 for the tested chart. Preserve the 0.125 minimum coverage floor and the fail-closed atlas transaction.

Next acceptance steps, without changing code unless a new defect appears:
1. Run a broader/full-map Eevee bake to exercise other chart shapes, interior samples and very small edge coverage.
2. Inspect the baked result in Blender for edge brightness discontinuities or over-amplified samples.
3. Export/inspect in Ironwail and compare the affected surfaces. Do not equate bake completion with in-game lighting parity.
4. Keep Cycles and Quake Direct regressions out of scope unless new evidence shows a regression.


## 2026-12-02 — SLOPGATE 0.21.35 canonical BSP plane orientation

### Blender runtime report

The user created a new Blender project, imported E1M1 through SLOPGATE, switched to Eevee preview and Eevee bake backend, left Only Selected Faces unchecked (full-map scope), and started Bake. The bake stopped before capture with:

> Eevee bake failed; the atlas was not committed: World chart basis must be right-handed (axis_s × axis_t = normal).

The production atlas remained unmodified.

### Root cause

- At import, `lightmap_export.world_plane_frame()` constructs deterministic chart axes and canonicalizes the normal so its dominant component is positive. `axis_t` is built as `normal × axis_s`, making `axis_s × axis_t = normal`.
- Those canonical `axis_s` and `axis_t` vectors are persisted as mesh attributes.
- The previous Eevee `collect_world_charts()` reconstructed the normal and distance directly from the raw BSP plane multiplied by the face-side bit, without repeating the canonical sign normalization.
- For BSP planes whose dominant normal component is negative, the collected normal therefore points opposite the persisted basis cross-product. The strict right-handed capture-layout validator correctly rejects the inconsistent tuple.
- This is a chart metadata reconstruction mismatch, not a coverage or atlas commit issue.

### 0.21.35 correction

- Eevee chart collection now calls the same `lightmap_export.world_plane_frame(plane, face_side)` used during chart generation and obtains both normal and distance from that canonical frame.
- The persisted axis_s/axis_t vectors are checked against the canonical source-plane basis; mismatched/stale metadata fails with a face-specific re-import message rather than bypassing validation.
- Strict orthonormality and right-handedness checks remain enabled.
- No Quake luxel coordinates, chart dimensions, face winding, light energy, Cycles bake behavior, Quake Direct solver behavior or atlas transaction semantics are intentionally changed.
- Added regression tests for negative dominant plane normals along X/Y/Z for both BSP face sides, plus an AST integration test proving Eevee chart collection uses the canonical plane frame.

### Verification status

This is a code-level root cause supported by direct comparison of import-time chart generation and bake-time chart collection. The 0.21.34 Blender 5.3 chart-coverage pass (70/70 on one E1M1 chart) remains valid. The 0.21.35 full-map bake must be runtime-tested to confirm all E1M1 charts are collected and captured successfully. CI validates only compilation, standalone tests and package packaging; it does not run Eevee.

## 2026-12-02 — SLOPGATE 0.21.36 low-coverage chart-corner correction

### 0.21.35 full-map Blender 5.3.0 test report

The user installed 0.21.35 in a fresh Blender project, imported E1M1, selected Eevee preview and Eevee bake, left Only Selected Faces unchecked, and started a full-map bake. The prior 0.21.35 right-handed chart-basis error did not recur; capture progressed through the full-map chart set to chart 4.

The failure report identifies chart 4 (model 0; BSP faces 1045–1052, 3409–3415, 3459, 3471–3472, 3524–3525, 3533–3534, 3566–3570, 5144–5148), grid 57 x 36, capture raster 61 x 40. It expected 335 geometry-valid samples and captured 333; only two were missing:

- chart (0,35), coverage/AOV = 0.08215332;
- chart (56,35), coverage/AOV = 0.07073975.

Both samples are at opposite top corners of the chart, with projected edge distance zero. The normal receiver AOV and independent unlit visibility AOV report the same fractional values. The Combined RGB samples are finite, and the visibility emission RGB carries the same fractional factor as the AOV. This is consistent with the previously diagnosed Eevee raster antialiasing, not a basis, material/AOV, visibility or render-buffer failure.

### 0.21.36 correction

- The 0.21.34 coverage normalizer initially used a conservative minimum coverage of 0.125 (maximum 8x correction). This admitted the previously observed approximately 25%-covered corners but rejected the two measured chart-4 samples at 7.07% and 8.22%.
- Lowered the floor to 0.0625 (1/16), bounding normalization to at most 16x. The exact two measured coverage values are above this floor.
- All existing checks remain: sample must be geometry-valid; receiver coverage must be finite, in range and channel-consistent; Combined RGB must be finite; normalized RGB is derived from the same measured coverage; any sample below 1/16 still cancels the bake and preserves the production atlas.
- No luxel positions, chart dimensions, chart basis, guard size, Cycles behavior or Quake Direct behavior are changed. No samples are skipped, fabricated, black-filled or moved.
- Added two standalone regression tests for the exact Blender-reported coverage values and the exact 1/16 lower boundary; the existing below-floor rejection test now exercises 0.0624.
- **Runtime status:** code change requires a new Blender 5.3 full-map retest. The 0.21.35 run established that full-map chart collection progressed beyond the previous basis error, but chart 4 still stopped the transactional bake. CI does not execute Eevee.

### Build record

- Add-on version: 0.21.36.
- Branch: feature/eevee-chart-lightmap-bake.
- Exact installer source commit: 3df9bac63a398d115ac4b31d557e4f17787dcb0b.
- QSS Python workflow run 46804475426 (run 1371): success. Python compilation passed; **355 standalone tests passed**; package version read, package assembly and installer upload passed.
- Installer: Quake-Surface-Studio-v0.21.36-Blender-Install, artifact ID 15567819364, **376,425 bytes**, SHA-256 `cc8ea20f726f938478e712c5f1451509f71ad83c6091a9b4506e195e819b1e7e`.
- Download: https://github.com/ChnuckiErdbeer/Quake-Surface-Studio/actions/runs/46804475426/artifacts/15567819364
- Downloaded ZIP integrity verified: 59 entries, no corrupt member, and the package root contains quake_surface_studio/__init__.py with manifest version 0.21.36.
- The artifact was assembled from the exact code-build source commit above. The later handoff-only commit does not change packaged add-on code.

## 2026-12-02 — Eevee full-map bake performance investigation

### User report

The user reports that a full E1M1 Eevee bake on the 0.21.36 line has run for more than 30 minutes, while the Cycles bake of the same map finishes in approximately 3 minutes 30 seconds. The Eevee bake is/was still running when reported; its final runtime, chart count and completion status are not yet known. Do not compare this as an apples-to-apples renderer benchmark until both bake scopes/settings are confirmed, but the ratio is large enough to investigate as a usability regression.

### Source inspection — confirmed repeated work

In `eevee_lightmap_bake.bake_world_charts()`, the backend iterates all collected world charts. For every chart it currently:

1. Creates a fresh Blender scene with `_clone_map_to_capture_scene()`.
2. Copies every active map object and object data, duplicates materials, instruments the entire BSP mesh with target/non-target AOV variants, and builds a BMesh shadow proxy by deleting faces not retained by the per-chart shadow policy.
3. Configures a small orthographic capture scene and camera.
4. Calls `_render_pass()` twice: once for Combined RGB and once for the receiver AOV. Each call separately invokes `bpy.ops.render.render(write_still=True)`, writes an OpenEXR file, then reloads it into Blender with `bpy.data.images.load()`.
5. Samples image pixels in Python using repeated individual `image.pixels[offset + channel]` property reads.
6. Removes both loaded images and destroys the temporary scene and copied datablocks before moving to the next chart.

This is directly confirmed by source inspection at the current active branch head; it is not a measured profile. The capture resolution is intentionally small per chart, so repeated per-chart scene cloning, BMesh construction, render invocation, EXR disk I/O/reload and Python pixel access are likely significant contributors. Exact proportions remain unknown without timing instrumentation.

### Engineering priority

Treat this as a separate Eevee performance task. Do not change the working Cycles bake, Quake Direct solver, coverage floor, chart geometry, lighting policy, shadow semantics or production-atlas transaction.

Recommended incremental optimization sequence:

1. **Instrument before redesign.** Add per-stage timings and chart count to the Eevee report: scene clone/shadow proxy, material/camera setup, Combined/AOV renders, EXR reload, sample extraction, atlas fill and cleanup. Keep failure-only diagnostics and timings separate from production data.
2. **Remove redundant render work.** Investigate a single Eevee render per chart that captures Combined and receiver AOV simultaneously, preferably from the render result or via a verified single-render compositor output. Preserve linear HDR Combined RGB and the exact per-pixel coverage AOV; do not rely on unverified alpha premultiplication behavior.
3. **Reduce Python/RNA overhead.** Bulk-read each image/pass into an `array.array('f')` via `foreach_get` once per chart, then sample the flat buffer with pure-Python indexing rather than calling Blender's pixel proxy for every channel of every luxel.
4. **Investigate capture-scene reuse separately.** Reuse the copied scene/lights/materials where possible, but retain correct per-chart target-face camera visibility and per-chart Quake shadow-proxy exclusions. Do not simply keep all receiver faces in the proxy or remove face exclusions without proving self-shadowing and surface-policy behavior are unchanged.
5. Benchmark the same E1M1 full-map scope, Blender 5.3.0, hardware, sample setting and lighting setup against 0.21.36. Report wall time, chart count and per-stage totals. Verify resulting atlas visual parity and keep the fail-closed transaction intact.

### Current repository/build state at investigation start

- Active branch: `feature/eevee-chart-lightmap-bake`.
- Branch head: `cdcbee2baacd28034ba99cf1afea5e85e0b3c6ea`, documentation record for 0.21.36.
- Latest add-on code source commit: `3df9bac63a398d115ac4b31d557e4f17787dcb0b`.
- Package and sidebar version: 0.21.36.
- 0.21.36 CI: run `46804475426`, success; 355 standalone tests; installer artifact `15567819364`.
- No performance code has been changed in this investigation entry. Any optimization requires a new version, CI, installer ZIP and Blender 5.3 runtime benchmark before being called successful.

## 2026-12-02 — Small-map Eevee/Cycles timing comparison

### User-supplied diagnostic: spottest02-compile.bsp

The user clarified that the >30-minute bake currently running is E1M1, and supplied an older/smaller test-map diagnostic for `spottest02-compile.bsp`.

The diagnostic sections report:

- After the section labelled Eevee bake: successful-bake total time **3.18 s**, Cycles operator time not recorded; workload **3,275 samples**, **36 receiver faces**, device/diffuse-bounce/atlas fields not recorded.
- After the Cycles bake: successful-bake total time **2.80 s**, Cycles operator time **2.07 s**; workload **4,096 samples**, GPU, 2 diffuse bounces, 512px atlas, 51 total mesh faces and 36 receiver faces.
- On the displayed totals, Eevee is about 14% slower than Cycles (3.18 s versus 2.80 s) on this small test. This is encouraging near-parity evidence, but it is not an apples-to-apples benchmark: workload fields differ and the report does not include add-on version or chart count.

### Diagnostic caveat requiring follow-up

The same report says every required `qss_lm_*` / BSP face attribute has zero entries for 51 mesh faces and classifies the lightmap face attributes as missing/stale. Current `eevee_lightmap_bake.collect_world_charts()` rejects a bake when these chart attributes are absent or have lengths different from the polygon count. The report therefore appears internally inconsistent with a successful bake by the current world-chart backend, or the successful timing/workload fields may be stale from an earlier bake/build. Do not treat 3.18 s as a definitive 0.21.36 backend measurement until the add-on version and bake metadata are confirmed.

### Performance implication

The small-map total suggests the Eevee backend is not inherently orders of magnitude slower on every input. E1M1's >30-minute runtime is more likely to be driven by scale and/or chart-count-dependent overhead. This is consistent with the current source, which groups receiver faces into world charts using model, atlas rectangle, world projection basis and chart dimensions, then creates a fresh capture scene and shadow proxy and performs two render-to-EXR/reload passes for every chart.

The current diagnostics store `qss_last_bake_charts` and `qss_last_bake_eevee_seconds` on successful Eevee bakes, but `_qss_diagnostics_text()` does not print either field. Add chart count and explicit Eevee backend timing to diagnostic output, together with per-stage/per-chart timings, before making performance changes.

### Next performance work

1. Confirm the exact add-on version used for the spottest02 timings and whether its face/chart attributes were valid at bake time.
2. Collect E1M1's actual world-chart count and time breakdown. Compare chart count, receiver faces and luxels with spottest02.
3. Prioritize a verified single-render capture of Combined plus receiver AOV, bulk EXR pixel extraction, and then capture-scene/shadow-proxy reuse.
4. Benchmark identical map scope and settings. Preserve the current coverage normalization and fail-closed atlas transaction.

## 2026-12-02 — SLOPGATE 0.21.38 persistent Eevee capture candidate

### Engineering changes

Work was done on isolated branch `perf/eevee-chart-capture`, based on the active Eevee development branch after its 0.21.36 handoff update. The active branch `feature/eevee-chart-lightmap-bake` was not modified.

The 0.21.38 candidate includes two performance changes:

1. **One render per chart instead of two.**
   - The existing Combined image and receiver AOV are produced by one Eevee render.
   - The compositor's Set Alpha node uses `REPLACE_ALPHA` to store the receiver AOV red channel in straight OpenEXR alpha; Combined RGB remains unpremultiplied and is still normalized by the measured coverage.
   - The EXR is loaded once and `Image.pixels.foreach_get()` bulk-copies its pixel buffer. Luxel sampling then uses normal Python indexing with the same nearest-pixel rounding.
   - Failure-only visibility/visibility-AOV diagnostics remain separate and still execute only after a failed coverage check.

2. **Reuse the capture scene across charts.**
   - The copied map scene, object data, imported lights, compositor, receiver AOV and camera are created once per bake and reused across the entire chart loop.
   - Per chart, the receiver material assignments and filtered shadow proxy are updated.
   - The shadow proxy is still rebuilt for each chart and excludes that chart's receiver faces. Its surface-shadow flags and material indices are taken from the original BSP mesh/material slots, not the capture mesh's per-chart material remapping. This preserves current Quake shadow policy and avoids turning the optimization into an unverified shadow shortcut.
   - The chart proxy is destroyed after each chart; the persistent capture scene is destroyed after the bake.

Successful Eevee diagnostics now include chart count, backend elapsed time and per-stage durations: chart frame, one-time scene/compositor setup, chart-specific shadow proxy, chart material setup, render/write, EXR load, pixel readback, sample/atlas work and cleanup.

### Automated verification and installer

- Add-on version: **0.21.38**.
- Isolated branch: `perf/eevee-chart-capture`.
- Exact source commit used by the installer workflow: `e5636ca2f63e6c527afa5cc8b4e02b31c898b4ee`.
- QSS Python workflow run `46815270494`: success. Python compilation passed; **363 standalone tests passed**; package-version read, package assembly and installer upload passed.
- Installer: `Quake-Surface-Studio-v0.21.38-Blender-Install`, artifact ID `15573155956`, 379,540 bytes, SHA-256 `f4bbb060d89e56a6cfd0bf1ad233b4ab051d0e62caf3b1b2441ab4d88a809f6e`.
- Download: https://github.com/ChnuckiErdbeer/Quake-Surface-Studio/actions/runs/46815270494/artifacts/15573155956
- Downloaded ZIP integrity verified locally: 59 entries, no corrupt member, install root `quake_surface_studio/__init__.py`, manifest version 0.21.38.
- The sidebar/internal `ADDON_VERSION` and package manifest both report 0.21.38.
- CI verifies Python compilation, standalone tests and package assembly; it does not run Blender's compositor or Eevee renderer.

### Required Blender 5.3 runtime validation

Install 0.21.38 and run the same full-map E1M1 Eevee bake on the same machine and settings used for the >30-minute 0.21.36 bake.

Record:
- total wall-clock bake duration;
- number of charts, receiver faces and captured/expected luxels;
- per-stage durations from the new diagnostic report;
- whether RGB and receiver coverage alpha are correct at fractional-coverage edges;
- visual lightmap parity and shadow behaviour against the existing 0.21.36 output.

Acceptance requirements:
- full-map bake completes with all geometry-valid luxels captured;
- coverage floor remains 1/16, with no samples skipped/fabricated;
- no self-shadowing or Quake surface-shadow policy regressions;
- production atlas is committed only after complete validation;
- Cycles and Quake Direct paths remain unchanged.

A specific speedup or a sub-3:30 result is **not yet claimed**. The first Blender 5.3 run must validate both the compositor alpha path and persistent scene/shadow-proxy lifecycle. If it fails, keep 0.21.36 available as the known diagnostic fallback and use the new stage timings to isolate the problem.

## 2026-12-02 — SLOPGATE 0.21.38 Set Alpha API failure and 0.21.39 correction

### User runtime report

The first Blender 5.3 run of 0.21.38 aborted immediately with:

`Eevee bake failed; the atlas was not committed: 'CompositorNodeSetAlpha' object has no attribute 'mode'`

The production atlas remained untouched because the failure occurred during disposable capture-scene/compositor setup, before any atlas commit.

### Root cause and correction

Blender 5.3's Set Alpha compositor node exposes the operation selector as a `Type` input socket, not `CompositorNodeSetAlpha.mode`. The 5.3 manual describes this socket and its Replace Alpha / Apply Mask operations. Replace Alpha is required because the Eevee backend carries receiver coverage in straight RGBA alpha while preserving Combined RGB unpremultiplied.

0.21.39 corrects `_make_receiver_coverage_output()`:
- Prefer `set_alpha.inputs.get("Type").default_value = "REPLACE_ALPHA"` when the Type socket exists (Blender 5.x interface).
- Retain a guarded `set_alpha.mode = "REPLACE_ALPHA"` fallback only for older compositor APIs that expose the legacy property.
- Raise a clear setup error if neither interface is exposed.
- Update the standalone source-contract test to require the Blender 5.x Type-socket route and ensure the legacy setter is not used in that branch.

### 0.21.39 build verification

- Version: **0.21.39**; package manifest and `addon.py::ADDON_VERSION` agree.
- Branch: `perf/eevee-chart-capture`; PR #8 remains draft and targets `feature/eevee-chart-lightmap-bake`.
- API fix source commit: `91e3993f8a2a319c7850f85ee637635bb0cf131e`.
- Final code/version commit used by CI: `c79e9d4b848ed549feb65502b6187c41883e5ec5`; current branch head also contains the subsequent README update `0dc0d9cc288e008e9d0640b174693713d11e9724`.
- CI run `46822352999`: success; Python compilation passed; **363 standalone tests passed**; package assembly and installer upload passed.
- Installer artifact: `Quake-Surface-Studio-v0.21.39-Blender-Install`, artifact ID `15576535740`, 380,218 bytes.
- SHA-256: `88a059c75fa1d827840ef2545d1b61899abaa2d052976fcf7d64ed8947f437f1`.
- The downloaded ZIP was inspected: 59 entries, no corrupt members, correct install root `quake_surface_studio/__init__.py`, package version 0.21.39 and add-on version 0.21.39.

### Required next runtime test

Install 0.21.39 in Blender 5.3 and retry the same E1M1 bake. Confirm:
1. Set Alpha node construction succeeds.
2. The Type socket accepts `REPLACE_ALPHA` at runtime.
3. The captured OpenEXR has four channels and alpha contains the receiver AOV coverage, including fractional edge samples.
4. Combined RGB remains unpremultiplied and coverage normalization restores the existing expected luxel values.
5. The persistent chart scene / per-chart shadow proxy lifecycle produces complete coverage with no self-shadow or surface-policy regression.
6. Review the new per-stage timings and compare total time against the 0.21.36 E1M1 baseline.

CI only validates syntax, standalone logic/contracts and package assembly; it does not execute Blender 5.3 compositor nodes or Eevee rendering. No claim is made yet that 0.21.39 completes the bake or improves the measured E1M1 runtime.


## 2026-12-02 — SLOPGATE 0.21.39 Blender 5.3 runtime rejection and 0.21.40 menu-free compositor

### User runtime report

The Blender 5.3 test of 0.21.39 failed during temporary compositor setup:

`Eevee bake failed; the atlas was not committed: Blender's Set Alpha Type input does not accept Replace Alpha.`

This confirms that the dynamic Set Alpha `Type` socket rejected the string identifier used by the 0.21.39 patch. The production atlas remained untouched; validation and atlas commit were not reached. Do not recommend 0.21.39 for the performance test.

### 0.21.40 correction

The capture no longer uses `CompositorNodeSetAlpha` or its dynamic menu socket.

- A first `CompositorNodeSeparateColor` in RGB mode extracts the original Combined R/G/B channels.
- A second `CompositorNodeSeparateColor` extracts receiver AOV red.
- `CompositorNodeCombineColor` in RGB mode rebuilds the RGBA capture, wiring the original R/G/B channels straight through and the receiver AOV red channel into Alpha.
- The Blender 5.3 release-branch source implements the RGB combine operation as `Color(r, g, b, a)`, so this node does not premultiply RGB by Alpha. This preserves linear HDR Combined RGB while carrying raw fractional receiver coverage as the fourth channel.
- The existing one-render-per-chart capture, single EXR load, bulk `foreach_get()`, 1/16 coverage floor, sample validation, shadow-proxy exclusions, persistent scene lifecycle and fail-closed atlas transaction are unchanged.

Upstream API references:
- Blender 5.3 Combine Color node implementation: https://github.com/blender/blender/blob/blender-v5.3-release/source/blender/nodes/composite/nodes/node_composite_combine_color.cc
- Blender 5.3 Set Alpha node implementation: https://github.com/blender/blender/blob/blender-v5.3-release/source/blender/nodes/composite/nodes/node_composite_set_alpha.cc
- Blender 5.3 compositor manual: https://docs.blender.org/manual/en/5.3/compositing/types/color/combine_color.html

### 0.21.40 code and verification status

- Branch remains isolated at `perf/eevee-chart-capture`; the active `feature/eevee-chart-lightmap-bake` branch is untouched.
- `addon.py::ADDON_VERSION` and `__init__.py::bl_info["version"]` are bumped together to 0.21.40.
- The source-contract test now requires two Separate Color nodes and one RGB Combine Color node, checks Combined RGB and receiver coverage wiring, and rejects any Set Alpha use in the helper.
- Final branch head: `77f7444a223971d9b31faf7bf49081caba05cd70` (includes the corrected source-contract node/link count).
- QSS Python push workflow run `46824194264` (#1397): success. Python compilation passed; **363 standalone tests passed**; package-version read, package assembly and installer upload passed.
- Draft PR workflow run `46824201410` (#1398): success on the same commit.
- Installer artifact: `Quake-Surface-Studio-v0.21.40-Blender-Install`, artifact ID `15576372353`, **380,642 bytes**.
- SHA-256: `ea912c396e3b8096f3389e04106c35ad8afec7f2b87c089331a4b6bc2bbe60c1`.
- Downloaded ZIP integrity verified locally: **59 entries**, no corrupt members, correct install root `quake_surface_studio/__init__.py`, `bl_info` version 0.21.40 and `addon.py::ADDON_VERSION` 0.21.40. The packaged helper contains two Separate Color nodes and one Combine Color node, with no Set Alpha use.
- The current container does not have Blender installed, so no 5.3 compositor render can be claimed from local execution.

### Required Blender 5.3 runtime acceptance

After CI produces the 0.21.40 installer, repeat the same E1M1 test and verify:
1. Compositor setup succeeds without a Set Alpha node.
2. The resulting EXR has four channels.
3. EXR alpha matches the receiver AOV red channel, including fractional edge coverage.
4. Combined RGB, including values above 1.0, is unchanged by the alpha reconstruction.
5. The existing coverage normalization captures every geometry-valid luxel.
6. Persistent scene reuse and chart-specific shadow-proxy exclusions preserve shadow behavior.
7. The full-map bake completes, and stage timings are recorded against the 0.21.36 baseline.

CI only covers Python compilation, standalone tests and package assembly; it does not execute Blender's compositor or Eevee renderer. No speedup, successful full-map bake or visual parity is claimed until the Blender 5.3 runtime test passes.


## 2026-12-02 — SLOPGATE 0.21.40 full-map chart-62 edge-coverage report and 0.21.41 threshold

### User runtime report — Blender 5.3.0, E1M1

The user reports that the 0.21.40 Eevee full-map bake ran through chart 62 before failing with one missing receiver luxel. The add-on did not commit or modify the production atlas.

The complete `QSS Eevee Bake Failure Diagnostics` report records:

- Chart 62, model 0, BSP faces `[299, 300, 301, 302, 303, 304, 337, 338, 339, 340, 352, 353, 452, 459, 499]`.
- Chart grid 21 x 18; capture raster 25 x 22; 194/195 geometry-valid samples captured.
- Only missing luxel: chart coordinate `(20, 14)`, projected pixel `(22.0000, 16.0000)`, nearest pixel `(22,16)`.
- Projected receiver-edge distance is exactly 0 px.
- Failure reason: `receiver_AOV_below_min_coverage`.
- Receiver AOV: `(0.05081177, 0.05081177, 0.05081177)`.
- Independent emission visibility AOV: exactly `(0.05081177, 0.05081177, 0.05081177)`.
- Combined RGB: `(8.666515e-05, 5.942583e-05, 6.729364e-05)`, all finite.
- Visibility emission RGB: `(0, 0.05081177, 0.005081177)`, showing the same fractional visibility factor.
- The receiver and independent visibility AOVs agree, so the evidence supports an antialiased raster edge sample, not a missing geometry face, normal material/AOV mismatch, or invalid Combined pixel. The value 0.05081177 is below the 0.21.40 1/16 (0.0625) floor.

### 0.21.41 coverage-floor change

- Lower `MIN_RGB_COVERAGE` from 0.0625 (1/16) to 0.03125 (1/32), admitting the measured 0.05081177 sample.
- Bound normalization at 32x maximum amplification. This is a deliberate increased correction range; the floor is not removed.
- Add the exact chart-62 coverage value alongside the previously reported chart-4 samples (0.07073975 and 0.08215332) in the normalization regression test.
- Change the exact safe-floor test to 1/32 and reject 0.03124 immediately below it.
- Do not change chart geometry, sample positions, raster mapping, receiver material/AOV, compositor graph, RGB/alpha packing, shadow proxy, Cycles, Quake Direct or atlas transaction.
- No luxel is skipped, moved, black-filled or fabricated. Samples below 1/32 still cause a fail-closed abort.

### Runtime interpretation and required acceptance

The chart-62 report is consistent with the earlier chart-4 edge misses but records a lower measurable coverage value. The measured AOV and independent visibility pass agree exactly, Combined RGB is finite, and the sample is geometry-valid. The threshold change therefore relaxes only the minimum accepted measurable coverage; it does not bypass the geometry/AOV/RGB validation paths.

After CI packages 0.21.41, re-run the same Blender 5.3.0 full-map E1M1 bake. Confirm chart 62 passes and continue to watch for any later samples below 1/32. If the run completes, record total duration, chart count, captured/expected luxels, stage timings, shadow behaviour and a visual/in-game comparison. CI still does not execute Blender compositor or Eevee runtime, and no completion or speed claim is made before that test.



### 0.21.41 build verification and installer

- Add-on version: **0.21.41**; package manifest `bl_info` and `addon.py::ADDON_VERSION` agree.
- Branch: `perf/eevee-chart-capture`; the active `feature/eevee-chart-lightmap-bake` branch remains untouched.
- Code/version source commit used by CI: `eae5d20e01fa63af86768a0fb51089f640ef8c09`.
- QSS Python push workflow run `46828874180` (#1400): success. Python compilation passed; **363 standalone tests passed**; package-version read, package assembly and installer upload passed.
- Draft PR workflow run `46828879049` (#1401): success on the same commit.
- Installer artifact: `Quake-Surface-Studio-v0.21.41-Blender-Install`, artifact ID `15578393059`, **381,077 bytes**.
- SHA-256: `a7766dddf4c528edf3a84f16c34361f92c7687be097441b00ff7ba60fc357154`.
- Downloaded ZIP integrity verified locally: **59 entries**, no corrupt members, correct install root `quake_surface_studio/__init__.py`, `bl_info` version 0.21.41, `addon.py::ADDON_VERSION` 0.21.41, coverage floor 0.03125, exact chart-62 regression value 0.05081177 and below-floor rejection test 0.03124.
- CI verifies Python compilation, standalone tests and package assembly; it does not execute Blender's Eevee renderer.

## 2026-12-02 — SLOPGATE 0.21.42 Eevee attempt diagnostics candidate

### Repository/branch verification

- Active feature baseline: \`feature/eevee-chart-lightmap-bake\`, head \`ded9be73c250b4ec6b39b3ff19d1886beed629f4\`, package manifest and \`addon.py::ADDON_VERSION\` both report **0.21.36**.
- Isolated Eevee performance branch: \`perf/eevee-chart-capture\`, preceding head \`f2c124302aa76bf138c33cc0dbd9ffaf628864f6\`, package manifest and sidebar version both report **0.21.41**.
- Draft PR #8 remains open from \`perf/eevee-chart-capture\` into \`feature/eevee-chart-lightmap-bake\`; no branch merge or active-baseline change was made.
- The 0.21.41 code/version commit \`eae5d20e01fa63af86768a0fb51089f640ef8c09\` passed push CI run \`46828874180\` and PR CI run \`46828879049\`; both ran 363 standalone tests, Python compilation and package assembly. The later handoff-only head \`f2c1243...\` also passed PR workflow run \`46829005094\`.

### Code review finding

The 0.21.41 backend accumulates per-stage timing values locally but only returns them after a complete capture. The add-on's Eevee exception handler reports the exception to Blender and logs its message, but does not persist the exception traceback or chart-level progress. A run that stops before successful backend return can therefore leave diagnostics showing no timings and no actual stopping stage. The current chart-specific receiver-coverage report only covers the missing-sample validation path; it is not a general exception report.

### 0.21.42 instrumentation

- Adds the \`QSS Eevee Bake Attempt Diagnostics\` Blender Text block.
- Writes a sidecar \`eevee_bake_attempt.txt\` in the temporary capture directory so the last state is available outside the .blend file.
- Records current stage, chart index and total, completed charts, captured/expected luxels, elapsed time, accumulated stage timings and output directory.
- Writes progress before the costly chart stages (shadow proxy, chart setup, Eevee render, EXR readback, sample validation) and after chart cleanup.
- Captures the full Python traceback and exception message on failure. Reports success only after the operator has committed the atlas.
- The existing detailed \`QSS Eevee Bake Failure Diagnostics\` report remains separate and unchanged for receiver-coverage failures.
- No changes to the 1/32 minimum receiver coverage, 32x maximum correction, geometry/raster/sample mapping, shadow policy, Cycles, Quake Direct or production-atlas transaction.

### Runtime test requested

Install 0.21.42 in Blender 5.3 on Linux, open the same fresh E1M1 import and run one full-scope Eevee bake. After it returns or fails, provide:
1. The complete \`QSS Eevee Bake Attempt Diagnostics\` Text block.
2. The \`QSS Eevee Bake Failure Diagnostics\` Text block too, if it was created.
3. The final Blender operator error message, if shown.

If the Text block is unavailable, the attempt report sidecar is \`eevee_bake_attempt.txt\` inside the temporary capture directory printed in the report. The output directory and its EXRs are retained for diagnosis. The 1/32 threshold is not lowered further without a new measured failure sample. Blender GUI/Eevee runtime, full-map completion, performance and target-engine parity remain unverified.

### 0.21.42 build and verification

- Exact source commit: \`0bbfbc98d3b9232f5430c7995522ed73a8d8fef9\`.
- Branch head: \`perf/eevee-chart-capture\`; PR #8 remains draft and targets \`feature/eevee-chart-lightmap-bake\`.
- \`addon.py::ADDON_VERSION\` and package manifest \`bl_info["version"]\` both report **0.21.42**.
- Push workflow run [46930029245](https://github.com/ChnuckiErdBeer/Quake-Surface-Studio/actions/runs/46930029245): success. Python compilation passed; **365 standalone tests passed** (including two new diagnostics source-contract tests); add-on version read, package assembly and installer upload passed.
- Installer artifact [15634121092](https://github.com/ChnuckiErdBeer/Quake-Surface-Studio/actions/runs/46930029245/artifacts/15634121092): \`Quake-Surface-Studio-v0.21.42-Blender-Install\`, **383,735 bytes**, expires 2027-03-02.
- SHA-256: \`06e40adf27f6441546ae64969cc00202ecd1530e20a82adfab094d184074e2bb\`.
- Downloaded ZIP verified: **59 entries**, no corrupt member, package root \`quake_surface_studio/__init__.py\`, package manifest and \`ADDON_VERSION\` both 0.21.42, and diagnostic recorder present. Artifact digest reported by Actions matches the local SHA-256.
- The CI workflow does not launch Blender. Eevee runtime, full-map E1M1 completion, performance, output visual parity and BSP/engine export remain unverified.


## 2026-12-20 — SLOPGATE 0.21.43 persistent Eevee shadow proxy

### User runtime profile on 0.21.42

The user ran a selective Eevee bake on Blender 5.3.0 with only_selected_faces=True:

- Completed and committed successfully: **396/396 receiver luxels across 4 charts**.
- Attempt elapsed time: **21.318 seconds**; backend time recorded in the regular diagnostics: **20.69 seconds**.
- Coverage-corrected samples: 299; reported mean: 0.006562.
- Stage timings: chart setup 13.980751 s; shadow proxy construction 13.921289 s (included within chart setup); rendering and EXR writing 5.581219 s; scene clone/compositor 0.089922 s; EXR loading 0.002331 s; pixel readback 0.000067 s; sample validation/atlas work 0.005222 s; cleanup 1.022400 s.
- A separate selective Cycles run reported 520/520 raw luxels across 19 faces, two diffuse bounces, and 64.1 seconds total (Cycles operator 58.57 s). These Eevee/Cycles scopes and lighting contributions are not equivalent, so this is not a like-for-like quality benchmark.
- The evidence isolates repeated per-chart shadow-proxy construction as the dominant measured Eevee cost. Rendering itself is the next-largest stage. The profile does not quantify the full-map run.

### 0.21.43 implementation

- Replaces repeated per-chart BMesh shadow-proxy reconstruction with a persistent proxy mesh created once per Eevee bake.
- Computes Quake inline-model and surface-policy keep rules once per bake.
- The proxy mesh restores original BSP material slots and retains copied mesh attributes.
- A FACE-domain Boolean attribute (qss_eevee_shadow_exclude) is read by a Geometry Nodes Delete Geometry modifier. The attribute combines the static Quake-policy exclusion mask with the active chart's receiver-face exclusion.
- Each chart updates the Boolean mask in place with foreach_set; it does not rebuild or delete the proxy object/mesh.
- The visible capture mesh remains non-shadow-casting; the persistent proxy remains camera-invisible and shadow-visible.
- Adds separate shadow_proxy_build_seconds and shadow_proxy_update_seconds timings while retaining aggregate shadow_proxy_seconds.
- Keeps receiver AOV validation, the 1/32 minimum coverage floor, chart geometry/sample placement, compositor capture, Cycles bake, Quake Direct solver, and transactional production-atlas commit unchanged.
- Adds standalone tests for the static-policy/per-chart exclusion mask and source-contract checks for one proxy build plus per-chart updates.

### Verification boundary / required runtime acceptance

- Candidate add-on version: **0.21.43**.
- Source branch remains perf/eevee-chart-capture; PR #8 remains draft and targets feature/eevee-chart-lightmap-bake. The active feature baseline is not modified.
- CI, source commit, installer artifact and checksum are recorded below after the run.
- Standalone CI cannot execute Blender Geometry Nodes evaluation or Eevee shadow rendering. Blender 5.3 runtime confirmation is required for: node modifier evaluation in render, exact shadow parity, selected-bake completion, and timing comparison.
- First runtime check should repeat the same four-chart selection used for the 0.21.42 profile. Compare shadow_proxy_build_seconds, shadow_proxy_update_seconds, render_and_write_seconds, and total time. Inspect the baked result for shadow parity before attempting the full E1M1 bake.
- Do not claim a measured speedup or full-map completion until the user reports those results.


### 0.21.43 build verification and installer

- Candidate add-on version: **0.21.43**; package manifest and sidebar `ADDON_VERSION` both match.
- Code/version source commit: `e857bf53ae6d9e35aca318405d6f00d094c6e1b8`.
- Branch head after the code/test change: `e857bf53ae6d9e35aca318405d6f00d094c6e1b8` (subsequent documentation-only commits, if any, do not change the installer source).
- Push workflow [50586120082](https://github.com/ChnuckiErdBeer/Quake-Surface-Studio/actions/runs/50586120082): success. Python compilation passed; **367 standalone tests passed**; package version read, package assembly and installer upload passed.
- Draft PR workflow [50586124257](https://github.com/ChnuckiErdBeer/Quake-Surface-Studio/actions/runs/50586124257): success on the same source commit; compilation, 367 standalone tests, package assembly and installer upload passed.
- Push installer artifact [17349089984](https://github.com/ChnuckiErdBeer/Quake-Surface-Studio/actions/runs/50586120082/artifacts/17349089984), name `Quake-Surface-Studio-v0.21.43-Blender-Install`, **385,595 bytes**, expires 2027-03-20.
- SHA-256: `26bdd99fc97d9dad25a2e2b13dd37381dbeb79a9db9e383f21e5a24bcb7c7564`.
- Downloaded ZIP integrity verified: **59 entries**, no corrupt member, install root `quake_surface_studio/__init__.py`, both version declarations 0.21.43, persistent shadow exclusion attribute and separate build/update timings present, no BMesh references remain in Eevee backend.
- CI does not launch Blender. Blender 5.3 Geometry Nodes evaluation, Eevee shadow parity and performance are still awaiting user runtime acceptance; no speedup or full-map result is claimed.


## 2026-12-20 — 0.21.44 neutral Eevee bake receiver and Quake RGB audit

### User issue

The user's lighting comparison ranked the original ericw result as intended; Eevee preview very dark and apparently uncoloured; Cycles preview slightly brighter but apparently uncoloured; Eevee bake nearly black; Cycles bake closer in brightness but apparently not coloured.

### 0.21.44 implementation

- Commit: efe967498e058cab0444ba4f15562d9aa343ef90 on isolated perf/eevee-chart-capture; package and sidebar version are 0.21.44.
- Root cause of the near-black Eevee bake: the production capture's copied realtime materials connected source texture albedo to Principled Base Color. The captured Combined pass therefore contained albedo multiplied by illumination. The shared Baked preview multiplies the Quake base texture by its lightmap, causing albedo-squared times illumination.
- Added _make_neutral_illumination_aov_material(): opaque white Principled diffuse receiver, zero emission, white target AOV, zero metallic/specular, roughness 1.0. Production chart capture assigns it only to target receiver faces; non-target faces remain camera-hidden.
- The shared preview still applies base texture exactly once. Kept the persistent shadow proxy and Quake surface policy, receiver AOV/coverage correction, exact luxel grid, validation and transactional atlas commit. Cycles and Quake Direct paths are unchanged.
- Existing texture-driven copy helper remains available for diagnostic probes, not production baking.
- Added Blender-independent lighting.py helpers for parsing Quake light values (n, r g b, r g b n), normalizing _color, and recording the colour source. _color takes priority over embedded RGB. Import stores raw colour/source/normalized RGB metadata on each lamp. The diagnostics now show the raw entity colour, source key, actual Blender Light.color, and whether temperature mode is enabled.

### Quake colour format — do not conflate the two data paths

- The BSP entity lump contains individual light-source settings. ericw-tools documents light "n" as intensity and _color "r g b" as the separate RGB tint (default white). SLOPGATE also retains compatibility parsing for RGB-prefixed light strings, but that is not the documented ericw form.
- The final RGB luxel field lives separately in either QLIT v1 sibling .lit or BSPX RGBLIGHTING. SLOPGATE's bsp.resolve_rgb_lighting() prefers valid BSPX RGBLIGHTING, then validates/loads the QLIT v1 sidecar. Import passes RGB samples into the original lightmap atlas. Thus colour is present both in source entity keys and in the finished RGB lightmap; the .lit is not a per-lamp record.
- Historical Slipgate_Chat_History_Clean.md, November 8, 2026: the calibration map excerpt includes _color "0 0 1" and _color "0.6666667 0 0"; historical Blender 5.2 diagnostics show the corresponding imported point Light datablocks had blue and red Light.color values. That same report had source atlas chroma on 38/38 faces while the user reported no coloured live preview. Therefore, for that historical test, neither missing BSP entity RGB nor missing source lightmap RGB explains the symptom.

### Remaining colour investigation — precise status

- Current addon.py::_import_bsp_entities() sets light_data.color from the normalized entity RGB. Current _apply_quake_light_energy_scale() modifies energy, cutoff and softness but does not rewrite Light.color.
- Blender 5.3 documents that Cycles combines basic Light datablock settings with the Light Output shader; the default light tree is Emission → Light Output. Eevee ignores Light shader node trees and uses its simplified Light settings. SLOPGATE's current default node-tree classifier recognises the default white graph; QSS-owned legacy Cycles graphs are cleared, while user-authored graphs are preserved.
- No source-level code path has yet been confirmed to erase the direct-light hue after import. A data property being blue/red is not proof of rendered RGB contribution. The added diagnostics expose raw entity key, normalized stored RGB, actual Light colour, temperature enable, node tree summary, and source RGB origin.
- Native Eevee does not compute diffuse GI. Native Cycles preview/bake use Blender's diffuse bounces, not ericw's exact radiosity model, and worldspawn _bounce, _bouncescale, _bouncecolorscale are parsed for diagnostics but not applied as native-renderer controls. This explains why colour bounce can differ/disappear in the native previews, but does not prove why directly lit receivers historically showed no hue.
- Next runtime discriminator: use a neutral matte receiver and one red/one blue control light in Blender 5.3; measure linear Combined RGB in Eevee and Cycles. Then isolate one actual imported coloured lamp on the same neutral receiver. Compare the node Emission socket, Light.color, use_temperature, and sampled pixel channels. Do not blindly multiply or boost RGB as a substitute for this test. If synthetic controls render coloured but imported lights do not, inspect imported light state/visibility/receiver geometry; if controls fail, investigate renderer/color-management setup. Keep source/Quake Direct lightmap comparison as the RGB reference.
- Also note current native-light importer only handles worldspawn _sunlight/_sun_light and their _sunlight_color/_sun_color aliases; ericw has additional _sunlight2/_sunlight3 dome lights and _minlight_color keys. These are separate missing worldspawn lighting features, not the cause proven for the point-light sample.
- No full renderer RGB parity is claimed. Native Eevee direct lighting and Blender Cycles are approximations, not bit-identical ericw compiler output.

### 0.21.44 CI and installer

- Push workflow [50617731685](https://github.com/ChnuckiErdBeer/Quake-Surface-Studio/actions/runs/50617731685) succeeded: compileall and **375 standalone tests passed, 2 skipped**; package version, assembly and upload passed.
- Installer artifact [17362264537](https://github.com/ChnuckiErdBeer/Quake-Surface-Studio/actions/runs/50617731685/artifacts/17362264537), 387,918 bytes, SHA-256 a46f66db690189c386d0a2b719cf0907745454abfab56fa968b774f84e0eb852.
- Downloaded ZIP verified: 60 entries, correct Blender install root, no corrupt member, both add-on version declarations 0.21.44. Independent extracted-package compileall and unittest discovery: 375 tests passed, 2 skipped; export integrity checks passed; external QLIT v1 sidecar validated.
- No Blender executable is available in this environment. No Blender 5.3 render test has been run; user must validate the neutral Eevee receiver and the direct-light RGB path.
- PR #8 remains draft against feature/eevee-chart-lightmap-bake; active feature baseline is untouched.



## 2026-12-20 — SLOPGATE 0.21.45 alpha-preserving Eevee bake correction

### Why Eevee lightmaps were nearly black

- Old capture created a realtime material copy that connected the Quake base texture to Principled Base Color. Combined capture therefore included albedo × illumination. The Baked preview already multiplies base texture by lightmap, resulting in albedo² × illumination.
- 0.21.44 introduced a neutral white receiver, separating captured illumination from Quake albedo.
- 0.21.45 refines that correction to avoid breaking transparent/masked surfaces: it copies each source material slot and whitens only Principled Base Color. It leaves original render method, Alpha input/default, alpha links and transparency nodes untouched. It also zeroes specular and emission, makes the diffuse response matte (roughness 1, metallic 0), and adds the white AOV.
- A per-source-slot cache reuses neutral copies across charts. Only the active chart's receiver faces use those materials; other faces are camera-hidden. The shadow proxy and Quake shadow policies are untouched.
- Keeps the 1/32 coverage floor, exact luxel grid, Compositor Combined + coverage AOV, validation, and transactional production-atlas commit. Cycles and Quake Direct paths are unchanged.

### Quake colour data versus .lit

- Individual emitter RGB lives in BSP entity text. The documented ericw syntax is _color "r g b" for tint and light "n" for scalar intensity; _color defaults to white if omitted. The add-on also retains compatibility parsing for RGB-prefixed light strings.
- The finished RGB lightmap luxels are separate: QLIT v1 sibling .lit file (QLIT header, version, then triplet per classic LIGHTING sample) or BSPX RGBLIGHTING. SLOPGATE's resolver prefers BSPX RGBLIGHTING, then a valid .lit sidecar.
- Historical source archive, Nov 8 2026: the calibration map had a blue _color "0 0 1" point light and a red _color "0.6666667 0 0" point light. Blender 5.2 diagnostics recorded those same blue/red values in imported Light datablocks and source atlas chroma on 38/38 faces, yet the report said the native light preview had no colour. The missing live hue is therefore not explained by absent entity RGB or absent .lit data in that test map.

### Remaining colour investigation

- _import_bsp_entities() assigns normalized entity RGB to light_data.color; _apply_quake_light_energy_scale() adjusts energy/range/softness but does not modify colour.
- Checked Blender 5.3 source (intern/cycles/blender/light.cpp, source/blender/draw/engines/eevee/eevee_light.cc, source/blender/blenkernel/intern/light.cc): both Eevee and Cycles use Light.color; Cycles multiplies by temperature_color only when LA_USE_TEMPERATURE is set. No source-level direct-light RGB erasure has been identified. 0.21.44/0.21.45 diagnostics expose raw entity colour, source key, actual Light.color and temperature flag.
- Native Eevee does not compute diffuse GI. Native Cycles uses Blender diffuse bounces, not the ericw compiler's exact radiosity model. Worldspawn _bounce, _bouncescale, and _bouncecolorscale are parsed but are not emulated in native preview/bake. This explains missing or different bounced coloured fill but does not explain the historic absence of direct tint.
- The importer currently handles primary _sunlight/_sun_light and _sunlight_color/_sun_color, but does not implement all additional ericw _sunlight2/_sunlight3 dome light and _minlight_color features. Those are separate missing ambient/fill contributions.
- Required next test in Blender 5.3: neutral matte receiver + synthetic red/blue lights, render and measure linear Combined in Eevee and Cycles, then repeat with an actual imported colored light. Inspect Light.color, use_temperature, Light node tree and sampled pixels. Do not claim direct hue fixed until this renders as expected.
- No Blender executable is available in CI/container, so this build's Blender runtime is not yet validated.

### 0.21.45 build and installer

- Code commit: 24d7d09a79a034c435e2c49c8bc528069a8eef44.
- Push workflow [50621041187](https://github.com/ChnuckiErdBeer/Quake-Surface-Studio/actions/runs/50621041187) succeeded: compileall, **376 tests passed, 2 skipped**, version check, package assembly and upload.
- Artifact [17363792153](https://github.com/ChnuckiErdBeer/Quake-Surface-Studio/actions/runs/50621041187/artifacts/17363792153), 389,459 bytes; SHA-256 fb4da3e69c1fd0d09348ac6643f8f88bc0609b111a38ca45e228a0dfc8d9c9af.
- Downloaded ZIP verified 60 entries, correct root quake_surface_studio/__init__.py, no corrupt member, both add-on version declarations 0.21.45. Independent extracted-package compileall and unittest discover: 376 tests passed, 2 skipped. BSP export integrity and external QLIT v1 sidecar validation passed.
- Draft PR #8 continues to target feature/eevee-chart-lightmap-bake; performance/capture changes remain isolated on perf/eevee-chart-capture. Active feature baseline untouched.

