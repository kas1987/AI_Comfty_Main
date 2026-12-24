# Workflow library — audit and repair queue

Live audit snapshot **2026-12-23** against Art (`:8188`): `python scripts/audit_workflows.py`
([reports → `scripts/artifacts/`](../scripts/artifacts/workflow_audit_after.json)).
Governance: [`docs/adr/0005-workflow-library-lanes-and-museum-placement.md`](adr/0005-workflow-library-lanes-and-museum-placement.md).

A saved graph fails in more than one way, and they are **not** equally cheap to fix. The audit
separates them because "broken workflow" is usually misread as "missing download":

| Verdict | Meaning | Cost to fix |
|---|---|---|
| `OK` | classes resolve, every weight resolves | none |
| `WARN` | loads, but points at a retired family | decide keep or archive |
| `STALE` | weight is **on disk** under a different shelf | path rewrite — no download |
| `BROKEN` | node class or weight file does not exist, **or** a `LoadImage` plate is not in the live combo | missing class/weight: re-download or archive. Missing plate: pick a plate on open, unless the graph is on the golden path below |
| `SKIP` | not a UI graph (`RANGES.json`, API-format files) | none |

`BROKEN` from a missing `LoadImage` plate is often “pick a plate on open,” not a missing weight
([ADR 0005](adr/0005-workflow-library-lanes-and-museum-placement.md) verdict semantics).

## Where the graphs live (2026-12-23)

Lanes under `ComfyUI-Art/user/default/workflows/`. Disk count at this refresh: **91 files**.
The live snapshot is **81** UI graphs and **0** broken after the three `MISSING_INPUT` Bench graphs moved to `workflows_archive_2026-12-23/`. `.index.json` is not a graph.
Default audit includes `Studio/Templates/` and skips in-tree museum markers. `--templates` audits
that lane only.

| Lane | Contents |
|---|---|
| `Studio/StudioShoot/` | Production Krea stills |
| `Studio/Chromatic_Studio/` | Chromatic production / review graphs |
| `Studio/Templates/` | Copy-in Krea-2 quick-loop snippets (`--templates`, excluded from `--production`) |
| `MOSS/` | Live MOSS-Image T2I, edit, CharRef, control, official templates |
| `Cleanup/` | CPU watermark detect / clean / Atlas-mask preview |
| `Bench/` | `Krea2_CharacterLoRA_Lab/`, `Krea2_Extras/`, `Pixaroma_Krea2/`, `RLY/`, `Sliders/` |
| `Reference/` | one-off graphs + `retired-catalogs/` (SDXL-era provenance, not runnable) |

Museum trees (sidebar off): sibling `workflows_archive_2026-12-09/` (cut pile),
`workflows_archive_2026-12-21/dead_pile/` (relocated in-tree `_archive/`), and
`workflows_archive_2026-12-23/` (three `MISSING_INPUT` Bench graphs). Nothing deleted.
`audit_workflows.py` no longer scans `workflows_cut` by default.

The 2026-12-09 consolidation archived `workflows_cut/` (574 files, 387 graphs), `Pixaroma_zips/`,
`Pixaroma_Showcase/`, `_legacy_studioshoot_archive/`, and empty `MatrixSeeding/` into
`user/default/workflows_archive_2026-12-09/`. See that folder's `MANIFEST.md`.

## Current state (live 2026-12-23)

```
python scripts/audit_workflows.py
# snapshot: scripts/artifacts/workflow_audit_after.json
# provenance: live http://127.0.0.1:8188/object_info

audited 81 UI graphs    OK 81    BROKEN 0
```

Use `python scripts/audit_workflows.py --production --only-broken` before treating red sidebar
folders as hub failure. Terminology: [`docs/comfyui/GLOSSARY.md`](comfyui/GLOSSARY.md).

`python scripts/audit_workflows.py --templates` audited **10** template graphs, all `OK`.

### Live `BROKEN` graphs

None. The three 2026-12-21 `MISSING_INPUT` Bench graphs were archived to
`workflows_archive_2026-12-23/` (plates were demo-only; no missing node class or weight):

| Graph | Lane | Missing plate | Disk fact | Class |
|---|---|---|---|---|
| `Bench/Krea2_Extras/Cyberpunk_Hair_PastelSplit_Krea2Edit.json` | bench | `kendra_g1578_010_src.jpg` | archived 2026-12-23 | missing demo plate |
| `Bench/Krea2_Extras/Lusty Keep Latent.json` | bench | `pigeon_src.png` | archived 2026-12-23 | missing demo plate |
| `Bench/Pixaroma_Krea2/Many Prompts in One Run/4. One Image, Many Edits.json` | bench | `Bunny.jpg` | archived 2026-12-23 | museum-only demo plate |

Cleanup graphs now load root copies `g_0507_019.jpg` and `g_0507_019_mask.png`. Nested originals
stay under `input/watermark_lolly_gartner/`.

### Smoke test — 2026-12-21 evening

Live tree still has **zero** quarantined Chromatic nodes. Useful graphs were converted and queued
on Art. Smoke stills used 4 sampler steps and landed in
`D:\.121_Studio_Media\.01_StudioShoot\workflow_smoke\`.

Ran and produced images:

- Cleanup `01` / `02` / `03`
- `07_Krea2_Still_Studio`, `08_Bust_Hang_Studio`, `Chromatic_Krea2_Studio_Showcase`
- `01_RefLib_Control_Studio`, `02_BodyFace_Merge_Studio`, `04_RefLib_Control_AB_Bench`,
  `05_Aspen_Plate112_Bust`, `06_DualStream_Choreography_Studio`
- `RLY_Character_Still`, `RLY_Storyboard_Krea2`, `RLY_Bust_Shelf_XY_Lab` (one API cell; the 4×3 sweep is a frontend Queue), `RLY_Bust_Ref_Compare`
- `StudioShoot_Krea2_RefEdit_Aspen_Oral`, `Chromatic_Krea2_ControlDrive_AB`,
  `StudioShoot_Krea2_ActDepth_Character_Walk`, `Aspen_Storyboard_Beats`
- `StudioShoot_Krea2_DenimCyber_CheckpointLatent`, `Chromatic_Composer_BodyFace_Merge`,
  `Chromatic_Merge_Testing_Bench`, `03_BodyFace_Testing_Bench`
- `01_RefLib_Control_Studio_AnalCowgirl_Example`, `02_BodyFace_Merge_Studio_Kendra_Example`
- `StudioShoot_Krea2_3Pass_Iterate_XY`, `Aspen_Blowbang_Depth_3Way`, `L10`
- `StudioShoot_Krea2_DualChar_XY_Gonzales` (one API cell; the 5x5 sweep is a frontend Queue)
- `MOSS/01_MOSS_T2I_DMD`, `02_MOSS_T2I_DirtyV3`, `03_MOSS_Img2Img_DirtyV3`, `04_MOSS_Edit_r64`,
  `05_MOSS_CharRef`, and all seven `MOSS/control/` graphs
- `Krea2_CharacterLoRA_Starter`, `krea2_turbo_edit`, `Krea2_Turbo_T2I_GGUF`
- all six `Bench/Sliders/` graphs

`Krea2_Pixaroma_6_LoRA_Test_Bench_v4` queued and stopped on its pause gate, which is the intended
first-frame review.

`PromptManager_SearchList_Starter` queued and completed; it has no SaveImage node.

Held off:

- Pixaroma tutorial folders
- MOSS official templates (same recipes as the live MOSS graphs)
- `Chrome Framing` (bench extra; nested subgraph VAE wiring needs a UI open, not this API smoke)
- archived quarantined-node graphs; live replacements already cover those jobs

Widget repairs on the live tree:

- `Chromatic_RLYCharacter` order is now `character`, `strength`, `plate`
- review-sheet `Chromatic_WatermarkCleanV2` uses live required-then-optional order
- leftover empty slots dropped from `Chromatic_Krea2ControlDrive` / `Chromatic_ControlPacker`
- `UNETLoader.widgets_values_named` now includes `weight_dtype`
- `StudioShoot_Krea2_ActDepth_Character_Walk` now opens with `077_0145fab1655f.jpg` and
  `denim_cyber_x2y2_00001.png`
- `StudioShoot_Krea2_DualChar_XY_Gonzales` now loads Aspen on Y and Farrah on X at 0.55 / 0.55

### Golden path — `Studio/StudioShoot/` (live audit `OK`)

Rebuilt from the live snapshot. These graphs audit `OK`:

- `StudioShoot_Krea2_ActDepth_Character_Walk.json`
- `StudioShoot_Krea2_DenimCyber_CheckpointLatent.json`
- `StudioShoot_Krea2_DualChar_XY_Gonzales.json`
- `StudioShoot_Krea2_3Pass_Iterate_XY.json`
- `StudioShoot_Krea2_RefEdit_Aspen_Oral.json`
- `Krea2_Pixaroma_6_LoRA_Test_Bench_v4.json`
- `Chromatic_Composer_BodyFace_Merge.json`
- `Chromatic_Merge_Testing_Bench.json`
- `Chromatic_Sketch_Walkthrough.json`
- `Chromatic_Krea2_ControlDrive_AB.json`
- `Aspen_Blowbang_Depth_3Way.json`
- `Aspen_Storyboard_Beats.json`

Chromatic production replacements now live in `Studio/Chromatic_Studio/`:
`07_Krea2_Still_Studio.json`, `08_Bust_Hang_Studio.json`,
`Chromatic_Krea2_Studio_Showcase.json`. RLY replacements live in `Bench/RLY/`:
`RLY_Character_Still.json` (CyberReal V4 INT8, S2 beta57, Realism Engine v3.1 at 0.6),
`RLY_Storyboard_Krea2.json`, `RLY_Bust_Shelf_XY_Lab.json`, `RLY_Bust_Ref_Compare.json`.

Named in the previous golden-path list, **absent from disk** at this refresh:

- `StudioShoot_Krea2.json`
- `StudioShoot_Krea2_BustLock_BlockLab_XY_Gonzales.json`
- `Krea2_Pixaroma_4_CumPlate_InpaintCrop_Stitch.json`
- `Chromatic_Krea2_Dynamic_CumPlate_Studio.json`

### MOSS VAE (ADR 0005 Q4 closed)

Live MOSS graphs load `Models\vae\flux2-vae_small.safetensors` (249.5 MB, on disk). All 16
`workflows/MOSS/` graphs in the live snapshot audit `OK`. The 2026-12-09 deletion was the unused
full `flux2-vae.safetensors`, not this MOSS VAE. No Flux2 VAE retarget wave is open.

### Krea-2 quick-loop templates (`Studio/Templates/`)

Copy-pasteable plug-in loops ([`docs/adr/0006-krea2-quick-loop-templates-and-seams.md`](adr/0006-krea2-quick-loop-templates-and-seams.md)).
Excluded from `--production`; verify with `python scripts/audit_workflows.py --templates`.
Disk now also has `L9` and `L10` (see `Studio/Templates/README.md`).

| File | Seam | Role |
|---|---|---|
| `Template_Krea2_L1_Pause_Compare_Gate.json` | `IMAGE` -> `IMAGE` | Inline pause + A/B compare |
| `Template_Krea2_L2_Img2Img_Refine_Loop.json` | `IMAGE` -> `IMAGE` | Pause -> encode -> 12st refine -> compare |
| `Template_Krea2_L3_Prompt_Sweep_XY.json` | `STRING` -> `IMAGE` grid | Locked seed prompt sweep -> XY plot |
| `Template_Krea2_L4_NStep_Loop_Wrapper.json` | `FLOW_CONTROL` | N-step feedback loop wrapper |
| `Template_Krea2_L5_Inpaint_Crop_Stitch.json` | `IMAGE` + `MASK` -> `IMAGE` | Local crop -> refine -> stitch |
| `Template_Krea2_L6_LoRA_BlockLab_Tuner.json` | `MODEL` -> `MODEL` | Krea-2 LoRA zone isolation (`z1`-`z5`) |
| `Template_Krea2_L7_RefEdit_Handoff.json` | `IMAGE` -> `MODEL` | T2I winner -> Edit UNET patch |
| `Template_Krea2_L8_Deterministic_CPU_Gate.json` | `IMAGE` -> scored `IMAGE` | CPU `Chromatic_AnatomyRealismGate` -> pause gate |
| `Template_Krea2_L9_Pose_Depth_Control.json` | `IMAGE` -> driven `MODEL` | Depth / optional pose -> ControlDrive |
| `Template_Krea2_L10_Depth_3Way_Lab.json` | standalone lab | Locked-seed A/B/C depth comparator |

### Offline baseline (2026-12-21, cached `/object_info`)

```
python scripts/audit_workflows.py --offline
# snapshot: scripts/artifacts/workflow_audit_2026-12-21.json

workflows/   91 graphs    OK 45    STALE 0    BROKEN 35    WARN 7    SKIP 4
```

That offline count is a dated baseline. Cache age hides live combo changes. Prefer the live
snapshot above.

## Canonical StudioShoot canvas layout

All new/rebuilt `Studio/StudioShoot/` graphs follow the **5-zone cockpit layout** (measured from
`Chromatic_Composer_BodyFace_Merge.json`, 2026-12-21) so operators always find controls in the same
place:

| Zone | Group title | Color | Placement |
|---|---|---|---|
| **Guide** | Top `MarkdownNote` | `color: #0a2d33`, `bgcolor: #146876` | Centered directly above `02` |
| **`01`** | `01 · Input & LoRA Stack` | `#7c3aed` (purple) | Left column |
| **`02`** | `02 · Prompts (Front & Center)` | `#c77c00` (amber) | Top center |
| **`03`** | `03 · Review & Previews (Eyes Center)` | `#00838f` (teal) | Center, directly below `02` |
| **`04`** | `04 · Finalizer & Gates` | `#0277bd` (blue) | Right column |
| **`05`** | `05 · Backend Plumbing (Collapsed — Rarely Touched)` | `#374151` (slate) | Full-width bottom strip; all nodes collapsed |

Plug-in loop templates (`Studio/Templates/`) splice directly onto the seams between these zones
(`L1`/`L8` into `03`/`04`, `L2`/`L5`/`L7` into `04`, `L3` into `02`/`03`, `L6` into `01`/`05`).

## What was actually wrong (2026-12-09 live folder)

Audited 2026-12-09 against the live Art runtime (`:8188`, 2,268 node classes) and the 200 weight
files then on the shelves.

1. **The Krea-2 VAE had been archived as a retired "Qwen-Image" weight.** Krea-2 is
   Qwen-Image-architecture, so `qwen_image_vae.safetensors` is load-bearing: 70 graphs load it.
   Restored to `Models\vae\` 2026-12-09 and `MODEL_HOSTS.md` corrected. Verified live — `VAELoader`
   offers it without a restart, because the combo reads the folder on each `/object_info` call.
2. **Deleted weights — restocked by retargeting, not by downloading.** None of these files are
   anywhere on D: or E:; only the Lora-Manager `.metadata.json` sidecars survive, which is why an
   older inventory still lists them. On 2026-12-09 all **57** affected graphs were repointed at
   checkpoints that *are* on the shelf (`audit_workflows.py --retarget`):

   | Deleted weight | Graphs | Now loads |
   |---|---|---|
   | `Krea-2\NSFW\INT\GonzalesKrea_V1w4a8-int8_v0001.safetensors` (7.61 GB) | 25 | `Krea-2\NSFW\FP8 (native 4070)\gonzaLomoKrea2_v50_fp8.safetensors` |
   | `Krea-2\Official\GGUF\krea2_turbo-Q4_0.gguf` | 10 | `…\FP8 (native 4070)\lustify-v10-krea-turbo-fp8.safetensors` |
   | `Krea-2\Official\NVFP\krea2_turbo_nvfp4.safetensors` | 10 | same `lustify-v10-krea-turbo-fp8` |
   | `Krea-2\NSFW\GGUF\Lusty_Krea-2_NSFW-Q4_K_M.gguf` | 6 | same `lustify-v10-krea-turbo-fp8` |
   | `Krea-2\Official\GGUF\krea2_turbo_edit-Q4_K_M.gguf` | 5 | `Krea-2\NSFW\NVFP\krea2EditSNOFSMerge_v15-nvfp4.safetensors` |
   | `Krea2_turbo_uncensored_edit_v1.1-Q4_K_M.gguf` | 1 | same `krea2EditSNOFSMerge_v15-nvfp4` |

   `lustify-v10-krea-turbo-fp8` is **Civitai model 573152 / version 3112728** — the *same version* as
   the vanished `lustifyNSFWCheckpoint_v10Krea2_3002352.gguf` (fileId 3002352 vs 2997637). That
   retarget is a precision change only. The Q4_K_M that 6 graphs asked for was a **different file**
   (8,316,720,448 B / `e2777c82…` vs 8,311,164,960 B / `29de9543…`), so it was never a rename.

   Two things to watch after this substitution:
   - the 6 edit graphs keep an edit-capable checkpoint on purpose — they carry
     `TextEncodeQwenImageEdit` / `Krea2EditModelPatch`, and a plain txt2img merge would drop the
     reference conditioning. `krea2EditSNOFSMerge_v15-nvfp4` is **NVFP4**: listed by `UNETLoader`,
     but NVFP4 is Blackwell-native and this box is a 4070 (Ada). Confirm it renders before trusting it.
   - the 25 Gonzales graphs now run a **different checkpoint** (`gonzaLomoKrea2_v50_fp8`, not
     `GonzalesKrea_V1w4a8`). `GONZALES_PLAYBOOK.md`'s euler / simple / 12 steps / CFG 1 was tuned for
     the W4A8 file; re-check steps before judging the output.

   `Models\MODEL_INDEX.json` still lists the deleted files, which is how a graph can look valid in an
   older inventory and still fail. Regenerate with `python Models/refresh_model_index.py`.

3. **Moved LoRA shelves — repairable, and repaired.** The slider pack was reorganised into
   `Krea2\.01_NSFW\.001_Sliders\<Grade>\<name>\<name>.safetensors`, character LoRAs into
   `Krea2\characters\RLY_Thot\<Name>\`, and `MOSS\` loras got their own shelf.
   `scripts/reorganize_krea2_nsfw_quant_layout.py` is the change that invalidated them.
   `audit_workflows.py --fix` rewrote **11** unambiguous paths on 2026-12-09 (originals in
   `scripts/artifacts/fix_backup/`); `STALE` is now 0 across the live lanes.

## Folder shells that were promising files they did not contain

All of these moved to `workflows_archive_2026-12-09/dead_pile/` on 2026-12-09:

| Folder | Reality |
|---|---|
| `GameArt/` | READMEs only. The 14 graphs (01_NovaUnreal … 14_ZImage_PhotoClean) never existed here; all are retired SDXL/Z-Image bases anyway. |
| `ProductionPasses/` | README documented 12 files; 1 existed (`06_Upscale_Model_4x.json`, SDXL-era). |
| `MatrixSeeding/` | empty — why it was the only folder missing from the sidebar. |
| `Pixaroma_zips/` | 44 tutorial `.zip` archives, no graphs — 79.6 MB of museum. |
| `_legacy_studioshoot_archive/` | duplicate copies of the `StudioShoot/` graphs. |

### Prior baseline (2026-12-09, after `--fix` + `--retarget`)

```
workflows/   63 graphs    OK 45    STALE 0    BROKEN 13    WARN 1    SKIP 4
```

At that baseline nothing was red for a **model** reason: 0 missing node classes, 0 stale paths, 0
deleted weights. The 13 failures were almost all missing demo plates:

| Cause | Findings | Why it stays |
|---|---|---|
| Missing input plates | 16 (12 distinct) | `example.png`, `Bunny.jpg`, `source.png`, `ref_anal_front_raw.png` … pick a plate on open. `ref_anal_front_raw.png` greens three RefEdit graphs. |
| Widget-order drift | 1 | `PerfectLabStudio#25` JSON blob read positionally. Cosmetic; broken only by its plate. |

`Sliders\RANGES.json` was repaired in the same pass: its `model_lock.unet` pointed at the deleted
`krea2_turbo_nvfp4` (now `lustify-v10-krea-turbo-fp8`) and 6 of its slider paths predated the
grade-sorted shelf (`…\.001_Sliders\Grade_A__…\<name>\…`). The 4 gone sliders are left in the file so a
matrix run fails loudly on them instead of silently shrinking the sweep.

### Retired 2026-12-09

Everything here was either dead (its weight exists nowhere on D: or E:) or a duplicate:

| Retired | Count | Where it went |
|---|---|---|
| `Bench/MOSS-Image/` | 4 graphs | `dead_pile/MOSS-Image/`. All four wanted `moss_image_base_int8_convrot`, which was never on disk. The **weights** went too — 5.61 GB freed, provenance in `Models\_archive\2026-12-09_retired_moss_image\MANIFEST.md`. MOSS-Image later returned as the secondary host; live graphs live under `workflows/MOSS/`. |
| `Sliders/01,04,06,10` | 4 graphs | `dead_pile/retired_weights_2026-12-09/` — the four LoRAs are gone from disk and absent from `Models\_archive`. |
| `2. XY Plot - Hang - {Noct,Searing,Tempting}` | 3 graphs | same folder. A variant-comparison graph whose three checkpoints are gone compares nothing. |
| `SickRealism Keep Latent` | 1 graph | same folder. Its GGUF is gone; **`Lusty Keep Latent` is the same recipe** on a live checkpoint. |

Two graphs that looked equally dead were **saved instead**: `Reference\Chrome Framing` was retargeted
`gonzaLomoKrea2_v40_SVDQuant-W4A4` → `gonzaLomoKrea2_v50_fp8` (its 25 siblings already ran v50), which
is the one call the audit cannot make for you — a same-family quant swap.

### The two widget stores — the trap that makes a "fixed" graph stay red

A saved node keeps its widget values twice: positional `widgets_values` **and** a name-keyed
`widgets_values_named`. The frontend prefers the named store when it exists (`treeUtil` canonicalises
with `widgets_values_named ?? …`, and `GraphView`/`appModeStore` read it first). Writing only the
positional array leaves the node holding the deleted file, and an audit that reads only
`widgets_values` calls it healthy.

This bit the 2026-12-09 repair: the first `--retarget` pass fixed 57 graphs positionally and the audit
reported **45 OK**; after teaching the audit to read the named store the same tree measured **27 OK**,
and a second pass was needed for 21 graphs (9 `krea2_turbo-Q4_0`, 6 `krea2_turbo_edit`, 6 Lusty).
`--fix` was never affected — it edits the raw JSON text, so it rewrites every occurrence.

Reproduce the whole repair from scratch (idempotent — a graph whose stores already agree is skipped):

```text
python scripts/audit_workflows.py --root workflows --fix \
  --retarget "Lusty_Krea-2_NSFW-Q4_K_M.gguf=Krea-2\NSFW\FP8 (native 4070)\lustify-v10-krea-turbo-fp8.safetensors" \
  --retarget "krea2_turbo-Q4_0.gguf=Krea-2\NSFW\FP8 (native 4070)\lustify-v10-krea-turbo-fp8.safetensors" \
  --retarget "krea2_turbo_nvfp4.safetensors=Krea-2\NSFW\FP8 (native 4070)\lustify-v10-krea-turbo-fp8.safetensors" \
  --retarget "GonzalesKrea_V1w4a8-int8_v0001.safetensors=Krea-2\NSFW\FP8 (native 4070)\gonzaLomoKrea2_v50_fp8.safetensors" \
  --retarget "krea2_turbo_edit-Q4_K_M.gguf=Krea-2\NSFW\NVFP\krea2EditSNOFSMerge_v15-nvfp4.safetensors" \
  --retarget "Krea2_turbo_uncensored_edit_v1.1-Q4_K_M.gguf=Krea-2\NSFW\NVFP\krea2EditSNOFSMerge_v15-nvfp4.safetensors"
```

`--retarget` keys on the **basename**, so the rules keep working when the shelves move again, and it
only touches `UNETLoader` / `UnetLoaderGGUF` nodes — it can never rewrite a LoRA or VAE slot. When the
target is a `.safetensors` and the graph used the GGUF loader, it also swaps the class and adds the
`weight_dtype` slot, because the class is what decides which extensions the combo offers.

`ComfyUI-Art/` is git-ignored, so **`scripts/artifacts/fix_backup/` is the only undo** for both
modes. It mirrors the tree; copy a file back over to revert one graph.

## Rules this establishes

- A weight that is referenced by any graph is **not** an orphan. Archive a weight only after
  `audit_workflows.py` shows zero references, or it silently breaks graphs instead of tidying shelves.
- Keep the interpreter, delete the packages; keep the sidecar, keep the weight.
- Path drift is not rot: a reorg makes every saved graph wrong at once. Run the audit after any
  `Models\loras` reshuffle, before the next shoot.
- Before retargeting a deleted weight, check the Civitai `modelVersionId` on both sidecars. Same
  version + different `fileId` is a precision swap (safe). Different version is a different model.
- A live `BROKEN` count of 0 on 2026-12-23 follows archive of the three missing-plate Bench graphs.
  Re-audit after Art's `LoadImage` combo or `input/` layout changes.
