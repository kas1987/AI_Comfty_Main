# TECH ASSETS — `D:\.000_AI`

| Field | Value |
|-------|-------|
| **Measured** | 2026-11-22 |
| **Method** | Full recursive walk of `D:\.000_AI` (524,422 files), file-ID + boundary-hash dedupe, path-resolution of every model reference in every saved workflow |
| **Status** | Inventory + verdicts, then **executed and purged 2026-11-22**: the SDXL/Pony/CyberRealistic family (244 files, 39.03 GB) was quarantined, then permanently deleted on explicit owner confirmation — **39.03 GB actually freed** (§14). Inventory retained in `archive/retired_2026-11-22/`. |
| **Companions** | [`REPO_STATUS.md`](REPO_STATUS.md), [`docs/GIT.md`](docs/GIT.md), [`docs/D_DRIVE_CLEANUP_BACKLOG.md`](docs/D_DRIVE_CLEANUP_BACKLOG.md), [`Models/STORAGE.md`](Models/STORAGE.md) |

This page answers one question per folder: **is this live, dead, or a leftover from a refactor?**
It supersedes the four competing model catalogs by pointing at whichever is authoritative.

> [!NOTE]
> **2026-12-01 Lab Split:** All metadata-lab / analysis surfaces (`.01_Taxonomy/`, `.70_NSFW_Pipeline/`, `.75_Manual_Analysis/`, `voice-vault/` -> `.74_Voice_Vault/`, lab scripts -> `.72_Lab_Scripts/`, and lab SQLite DBs in `.80_DBs/`) moved to **`D:\.102_Chromatic_Tele`** (`miga.db`, `run_index.db`, `seed_library.db`, and `gen_intelligence.db` retired). Moved trees are untracked/gitignored in `D:\.000_AI` pending W7 disk cleanup (only `.80_DBs/audit_telemetry/` stays in `.80_DBs/`). See [`docs/retired/2026-12-01_lab-split.md`](docs/retired/2026-12-01_lab-split.md). The 2026-11-22 measurement table below is preserved as the baseline snapshot.

---

## 1. Headline numbers

| Measure | Value |
|---|---:|
| Logical size, whole hub | **501.7 GB** |
| Logical size, excluding `.git` | 501.0 GB |
| Files, excluding `.git` | 521,311 |
| **Physical** size, files ≥ 10 MB (96.7% of bytes) | **444.5 GB** |
| Hardlink shadow in that population | **40.6 GB** |
| `Models/` | 397.3 GiB / 208,389 files |
| Python virtualenvs (10 roots) | **42.0 GB** |
| In-tree raster images | 6.56 GB |

> **The most important number here is the shadow.** 40.6 GB of what looks like duplicate
> model data is *hardlinks*, not copies. Deleting one name frees **nothing**.
> See §5 — this invalidates a ranked item in the existing cleanup backlog.

---

## 2. Folder-by-folder verdict

| Folder | Size | Verdict |
|---|---:|---|
| `Models/` | 397 GiB → **358 GiB** | **Live.** Single shared weight library; `is_default: true` in `extra_model_paths.yaml`. The Pony/SDXL tail is **retired and quarantined** (§14). |
| `ComfyUI-Art/` | 14.1 GB | **Live.** Production Art checkout, branch `artwork`, HEAD `3f61f74c` (2026-11-20). Its own git repo, parent-ignored. |
| `ComfyUI-Art-Dev/` | — | **Retired 2026-11-30** — worktree removed (~5.9 GB). See `docs/retired/2026-11-30_comfyui-art-dev.md`. |
| `tools/kohya_ss/` | 9.2 GB | **Live.** Trainer. 8.76 GB of it is `.venv`. |
| `LMStudio/` | 58.6 GB | **Alias, not storage.** 46 GB is hardlinked into `Models/`. Only ~13.7 GB (`HauhauCS`, `lmstudio-community`) is unique. |
| `HuggingFace/` | ~7.4 GB (2026-11-30) | **Recreatable cache** — see [`docs/HF_CACHE.md`](docs/HF_CACHE.md). `krea/Krea-2-Raw` (~58 GB) **removed**; keep `token` only + small tooling pulls. |
| `TTS/` | 4.9 GB | **Live.** `.venv` is 4.91 GB of the 5.03 GB. |
| `voice-vault/` | 778 MB | **Live.** Nested project with own gitignore; keep split per `D_DRIVE_CLEANUP_BACKLOG.md`. |
| `.70_NSFW_Pipeline/` | 35.8 MB | **Live.** Active docs (`AGENTS.md`, `CONTEXT.md`, `DATA_RELIANCE.md` all 2026-11-22). |
| `.90_Pipeline/` | — | **Retired 2026-11-22.** Was a junction → `.70_NSFW_Pipeline`; the alias is gone (0 bytes, 0 GB). Ignore rule kept as a double-tracking guard (§14). |
| `.01_Taxonomy/` | 715.9 MB | **Live, hardlink-mirrored.** 628 reference images in `_internal/Taxonomy images` (2026-03). The `.70_NSFW_Pipeline/.01_Taxonomy` copy is the *same inodes* — deletes free nothing. |
| `.75_Manual_Analysis/` | 25.4 MB | **Frozen evidence.** 1,232 files, mirror of `.70_NSFW_Pipeline/manual_analysis`. Untouched since 2026-10-29. |
| `.20_Matrix_Seeds/_OUT/` | 3.5 MB | **Historical.** Already declared so in `REPO_STATUS.md`. Workflows here still cite SDXL/Pony. |
| `.80_DBs/` | 36.8 MB | **Live but bloated.** 4 `run_index` backups + 1 `seed_library` backup from 2026-10-05. |
| `.agents/` | 10.7 MB | **Mixed.** `state/` 10.4 MB (gitignored); 166 stale markdown files from 2026-03/05 across `learnings/`, `rpi/`, `council/`, `plans/`. |
| `archive/` | 0.54 MB | **Was the provenance layer — contents absent 2026-11-22.** The 78 files (11,661 B retirement bundle + the 2026-11-22 manifests) are not on disk and were never committed, because `.gitignore` excludes `archive/`. Only `root_scratch_2026-11-22/` is present now. Audit and per-citation status: [`docs/ARCHIVE_PROVENANCE.md`](docs/ARCHIVE_PROVENANCE.md). `legacy_ComfyUI_salvage` (231 files, 24.5 MB) **purged 2026-11-22** (§14). |
| `backups/` | 23.2 MB | **Keep.** Session-end `models.db` + LoRA Manager UI. |
| `Ollama/` | 11 KB | **Empty shell.** 18 blobs, no manifests of substance. Safe to relocate. |
| `09_REGISTRY/` | 0 KB | **Reserved.** Empty on disk; created on demand by `scripts/asset_root_scan.py`. Its lone worktree map was folded into `PROJECT_INDEX.json` and removed (§14, fourth pass). |
| `docs/` | 2.4 KB | **Live.** |

---

## 3. What is actually live: the dependency set

Every saved workflow (538 JSON files, 20.1 MB) contains **98 distinct model references**.
Resolving those against `Models/` (probing `checkpoints/`, `loras/`, `diffusion_models/`,
`text_encoders/`, `vae/`, `controlnet/`, …) gives:

| Result | Count |
|---|---:|
| References that resolve to a real file | **22** |
| References that resolve to nothing | 76 |

The live set is small and modern: Krea-2 (5 diffusion variants), Qwen3.5/Qwen3-VL text
encoders, Flux2-Klein (4B fp8 + 9B Q5), `z_image_turbo_int8_convrot`, two upscalers,
plus 3 legacy Pony LoRAs (§4).

**The other 76 are broken refs, not missing work.** They point at families that were
moved out of the shelf (`wan2.1`, `h3`, `ltx`, `trellis`, `ernie`, `ming`, `flux3`,
`illustrious`, `sdxl`). A workflow citing them cannot queue as-is.

> **Evidence limit — read this before retiring anything.** A model absent from a saved
> workflow is **not** proven unused. The live lane picks LoRAs dynamically through
> `lora-manager-ui-dev` (`catalog.json`, 209 KB, written 2026-11-22 16:09), which lists
> 1,037 Krea hits vs 296 Pony / 93 SDXL. Workflow evidence proves *reference*, never
> *runtime use*. This is why §11 quarantines instead of deletes.

---

## 4. The SDXL / Pony tail — 39.03 GB

The old families still occupy real disk:

| Location | Weight files | GB |
|---|---:|---:|
| `Models/checkpoints/Pony/` | 2 | 12.92 |
| `Models/checkpoints/SDXL/` | 1 | 6.46 |
| `Models/loras/Pony/` | 59 | 15.85 |
| `Models/loras/SDXL/` | 18 | 3.79 |
| **Total** | **81** | **39.03** |

Of those 81, exactly **3 files (0.68 GB) are reachable from a saved workflow**:

- `loras/Pony/realism/Realism_Lora_By_Stable_Yogi_Pony_V2.safetensors` (42 MB)
- `loras/Pony/realism/Realistic_Photography_for_Pony_DIffusion.safetensors` (218 MB)
- `loras/Pony/skin/Super_Skin_Detailer_By_Stable_Yogi_PD0_V1.safetensors` (435 MB)

**78 files / 38.35 GB are unreferenced**, including all three checkpoints
(`cyberrealisticPony_v170`, `cyberrealisticPony_v180Coreshift_pruned_fp16`,
`cyberrealisticXL_v100`).

Notably the three checkpoints are *not* copies of each other — v180-Coreshift and
`cyberrealisticXL_v100` are both 6,616.6 MB but have different file IDs and different
boundary hashes. Neither is a `Z-Image/SDXL/` file, so workflows written against
`Z-Image\SDXL\cyberrealisticXL_v100` are broken by folder layout alone.

### The catalog already agrees these are dead

`Models/PIPELINE_CHECKPOINTS.json` (2026-10-28) has **`"active": []`** and lists all 13
legacy checkpoints under `archived_from_art`, including
`pony_v23` — *"Weight deleted 2026-10-28. Pony Realism left the shelf."*

**But `AGENTS.md` still declares the opposite** — see §10. That is the most consequential
finding in this document: the agent read-order instructs the default checkpoint to be a
file deleted 25 days ago.

---

## 5. Duplicates: the hardlink truth

80 groups of files ≥ 10 MB share a length **and** a boundary hash (first + last 1 MB).
**13 of those groups are hardlinks — one file with two names.**

| Apparent duplication | 54.2 GB |
|---|---:|
| Of which hardlink shadow (frees nothing) | **40.6 GB** |
| **True copies (reclaimable)** | **≈ 13.6 GB** |

The 13 hardlink clusters are all `LMStudio/local/**` ↔ `Models/**` — 12 GGUF/mmproj pairs
plus `face_analysis/repos/DECA/data/deca_model.tar` ↔ `weights/deca/deca_model.tar`.
`fsutil hardlink list` confirms 2 links each, so **`LMStudio/local` is a view of `Models`,
not a second copy of it.**

Named true duplicates worth acting on:

| Item | Redundant |
|---|---:|
| `qwen-tts/…/speech_tokenizer/model.safetensors` — identical in 4 directories | 1.91 GB |
| `ComfyUI-Art/.venv` vs `ComfyUI-Art-Dev/.venv` torch + cudnn DLLs (distinct file IDs) | ≈ 5.5 GB |
| `HuggingFace/blobs/44d8…` = `Models/moss-tts/MOSS-Audio-Tokenizer-v2/model-00003-of-00003` | 0.50 GB |
| `Models/_archive/2026-10-15/…Qwen3-VL…Q4_K_M.gguf` (hardlink to LMStudio) | 0.00 — alias |

Also verified **not** duplicates, contrary to same-size appearances: all Krea-2 LoRAs
(218 MB is an architectural constant, not content), and Pony v170/v180 vs SDXL v100.

An earlier pass in this session reported "95.48 GB reclaimable" from size-grouping alone.
That figure was wrong twice (Int32 overflow dropped all files > 2 GB; then hardlinks were
counted as duplicates). Treat size-only dupes as candidates, never as findings.

---

## 6. Python environments — 42.0 GB, 10 roots

| Env root | GB | Files |
|---|---:|---:|
| `tools/kohya_ss/.venv` | 8.76 | 55,677 |
| `ComfyUI-Art/.venv` | 5.89 | 91,634 |
| `ComfyUI-Art-Dev/.venv` | 5.77 | 87,390 |
| `Models/seed-vc/.venv` | 5.12 | 44,635 |
| `TTS/.venv` | 4.91 | 29,526 |
| `Models/moss-tts/.venv` | 3.71 | 22,968 |
| `Models/face_analysis/.venv` | 3.12 | 64,412 |
| `Models/audio8/.venv` | 3.03 | 22,101 |
| `Models/speaker_diarization/.venv` | 1.12 | 41,084 |
| `voice-vault/.venv` | 0.60 | 17,242 |

Plus `ComfyUI-Art/.venv-prompt-scoring` (261 MB).

**All 42 GB is rebuildable** from lockfiles/pyprojects and is the largest *safe* reclaim
in the tree — but it is also the most disruptive to rebuild, and venvs under `Models/`
are load-bearing for the audio lanes. Reclaim only after confirming each project has a
pinned dependency set. Nothing here is stale-by-date: every env shows activity in 2026-10/11.

---

## 7. Images — there is almost nothing to clean

The "old SDXL/Pony images" concern does not hold for this tree. Total raster: **6.56 GB**.

| Location | Files | MB | Why it exists |
|---|---:|---:|---|
| `Models/loras/**` | 1,320 | 4,156 | LoRA `.preview.jpg` + `author/` source photos (Krea-2 `RLY_Thot` characters) |
| `.01_Taxonomy/_internal` | 628 | 715 | Taxonomy reference corpus, 2026-03, hardlink-mirrored |
| `ComfyUI-Art/.venv` + `-Dev/.venv` | 2,279 | 1,063 | package assets (icons, sample data) |
| `ComfyUI-Art/custom_nodes` | 310 | 168 | node previews |
| `Models/face_analysis` | 550 | 167 | detector test fixtures |
| `ComfyUI-Art/user` | 594 | 115 | workflow thumbnails (2025-03 → 2026-11) |

Generated media is **not here**. `extra_model_paths.yaml` sends outputs to
`D:\.000_AI_Studio_Lib\media\.01_StudioShoot`; `ComfyUI-Art/output` holds 1 empty file,
and the old `archive/legacy_ComfyUI_salvage/extra_model_paths.yaml` (purged 2026-11-22) pointed at
the retired `.01_OUT`. Deleting images in this tree would destroy LoRA provenance, not free space.

---

## 8. Workflows — 538 saved, 20.1 MB

`ComfyUI-Art/user/default/workflows/`. Growth is sharply bimodal — a 2026-04 SDXL/Pony
wave and a 2026-10 Krea-2 wave:

| Month | Files | | Month | Files |
|---|---:|---|---|---:|
| 2025-12 | 8 | | 2026-06 | 17 |
| 2026-01 | 5 | | 2026-07 | 12 |
| 2026-02 | 33 | | 2026-08 | 21 |
| 2026-03 | 39 | | 2026-09 | 44 |
| 2026-04 | **87** | | 2026-10 | **212** |
| 2026-05 | 39 | | 2026-11 | 21 |

Classified by the model families they cite:

| Family | Files | Newest | All refs resolve | Zero resolve |
|---|---:|---|---:|---:|
| No model ref | 346 | 2026-11-22 | — | — |
| Unclassified | 61 | 2026-10-10 | 7 | 28 |
| FLUX | 58 | 2026-10-19 | 35 | 0 |
| KREA2 | 27 | 2026-11-22 | 25 | 0 |
| VIDEO | 20 | 2026-10-07 | 0 | 20 |
| SDXL | 14 | 2026-10-15 | 6 | 1 |
| PONY | 6 | 2026-04-28 | 0 | 2 |
| ZIMAGE | 6 | 2026-10-18 | 0 | 3 |

**Krea-2 is the only fully healthy family** (25 of 27 runnable). `VIDEO` (20) is entirely
broken — every `wan*`/`h3`/`ltx` weight is gone. The 346 "no model ref" files are
utility/subgraph/template workflows and are not evidence of anything.

Retirement guidance: workflow JSON is 20 MB total. **Do not bulk-delete.** The 87 files
from 2026-04 are the only record of how the SDXL/Pony prompts were built, and they cost
~3 MB. Move, do not remove.

---

## 9. Documentation sprawl and refactor leftovers

**840 markdown files, 4.5 MB, of which 166 were last touched before 2026-10-01.**

| Cluster | Count | State |
|---|---:|---|
| `.75_Manual_Analysis/matrices` | 219 | Frozen 2026-10-03 → 10-29 |
| `.75_Manual_Analysis/cookbooks` | 105 | **Active** (2026-11-22) |
| `tools/kohya_ss` | 83 | Vendored upstream docs — all timestamped 2026-10-12 |
| `.01_Taxonomy/_internal` | 76 | 2026-01 → 2026-03, taxonomy `PR23` reference notes |
| `Models/vision_language` | 46 | Model cards, 2026-11-21 |
| `.agents/learnings` + `rpi` + `council` + `plans` | 66 | **All 2026-03/05** — superseded session logs. **Quarantined 2026-11-22** (§14) |
| `archive/legacy_ComfyUI_salvage` | 0 | **Purged 2026-11-22** (§14); was 10 salvage notes from the 2026-10-13 refactor |

### Four competing model catalogs

This is the real documentation debt. Several files claim authority over the same question:

| File | Updated | Role today |
|---|---|---|
| `Models/PIPELINE_CHECKPOINTS.json` | 2026-10-28 | **Authoritative for roles** — `active: []` |
| `ComfyUI-Art/library/checkpoints.json` + `loras.json` | 2026-10-28 | **Canonical findings** (says so itself) |
| `Models/MODEL_INDEX.json` | **2026-11-22** | Freshest per-file disk truth (92 KB) |
| `Models/MODEL_CATALOG.json` | 2026-10-28 | Stale 243 KB mirror — **quarantined 2026-11-22** (§14) |
| `Models/ARCHIVE_REVIEW_2026-10.md` | 2026-10-14 | Says "in progress"; contradicts disk (§10) — **quarantined 2026-11-22** (§14) |
| `Models/_archive/2026-10-15/MANIFEST.txt` | 2026-10-15 | Claims 9 checkpoints / 90.51 GB; 1 file remains |

**Rule to adopt:** `PIPELINE_CHECKPOINTS.json` decides *roles*; `MODEL_INDEX.json` decides
*what is on disk*; `MODEL_CATALOG.json` and `ARCHIVE_REVIEW_2026-10.md` are history and
should be marked as such or moved to `archive/`.

### Leftover scaffolding from the 2026-10-13 refactor

`archive/legacy_ComfyUI_salvage/` (231 files, 24.5 MB) — **purged 2026-11-22** (§14). It held
`MODEL_AUDIT.json` (17 KB), `CUSTOM_NODES_CATALOG.json`, `DEPENDENCY_MATRIX.json`,
`nodes_manifest.yaml`, `art_output_filelist.csv` (172 KB, full output inventory of the old
install), plus `01_Workflows/`, `ops-scripts/`, `workflows_root_2026-10-13/`. Before deletion all
50 files in `01_Workflows/` were hash-verified **byte-identical** to live copies under
`ComfyUI-Art/user/default/workflows/_from_legacy/` (84 files), so no workflow content was lost;
the catalogs were historical snapshots of an install deleted on 2026-10-07. Inventory:
`archive/retired_2026-11-22/LEGACY_COMFYUI_SALVAGE_2026-11-22.csv` (231 SHA-256 rows).

Other leftovers found:

- `.90_Pipeline/` — alias junction **retired 2026-11-22** (0 bytes); `.70_NSFW_Pipeline` is the only name now. See `archive/retired_2026-11-22/ALIAS_90_PIPELINE_2026-11-22.md`.
- `Ollama/` — 18 blobs, no meaningful manifests, last touched 2026-08-11. Empty shell.
- `Models/_archive/2026-10-15/MANIFEST.txt` — describes 90.51 GB that is no longer there.
- `.20_Matrix_Seeds/_OUT/` — **gone**; those 179 historical matrix PNGs were deleted 2026-10-28. Only the `char_lora_datasets/` sibling is still a live code path.
- `ComfyUI-Art*/tests/execution/extra_model_paths.yaml` — empty test stubs, harmless.
- ~~Root `.gitignore` ends with a malformed pattern line (`D:\ `)~~ — **fixed**; the file now ends with `ComfyUI-Art-Dev/`.

---

## 10. Governance contradictions found (highest priority — these mislead agents)

Found 2026-11-22. **Six of seven were corrected the same day**; the table is kept as a record so
the same claims are not reintroduced.

| # | Claim (as found) | Reality at measurement | Status |
|---|---|---|---|
| 1 | `AGENTS.md`: *"**PR23 (`ponyRealism_V23`) is the DEFAULT**"* | `ponyRealism_V23.safetensors` did not exist anywhere on disk | **Resolved** — AGENTS.md and CLAUDE.md now lead with Krea-2 |
| 2 | `AGENTS.md`: *"CRP (`CyberRealisticPony_V16`)"* as a routing option | `.01_Best/CyberRealisticPony_V16.0_FP16.safetensors` absent | **Resolved** — CRP named only as purged |
| 3 | `AGENTS.md`: *"BSY XL only for explicit F/G+ cup content"* | No BSY XL / Ultra BSY weights existed on disk | **Resolved** |
| 4 | `AGENTS.md`: `.01_Best\CyberRealisticPony_V16.0_FP16.safetensors` as the path-format example | The example pointed at a deleted file | **Resolved** — example is now a Krea-2 GGUF |
| 5 | `Models/ARCHIVE_REVIEW_2026-10.md`: "Status: in progress", lists 9 installed checkpoints | `Models/checkpoints` now holds **one weight**: `stableaudio3` (8.59 GB); Illustrious, Pony and SDXL are all gone | **Moved** — file now lives at `D:\_QUARANTINE_2026-11-22_tier1\models-docs\` |
| 6 | `REPO_STATUS.md`: *"Git — Fresh `main` since 2026-11-21"* | Default branch is `chore/governance-baseline`; `origin/main` and an unrelated `origin/Main` lineage also exist | **Resolved** — `REPO_STATUS.md` now states all three |
| 7 | `PROJECT_INDEX.json`: `"github": null`, *"not a canonical git repo"* | Remote is set to `github.com/kas1987/AI_Comfty_Main` | **Resolved** |

Still open after this pass (all verified 2026-11-22):

- **Four pipeline scripts are forked** between `scripts/` and `.70_NSFW_Pipeline/scripts/`:
  `act_sweep.py`, `insight_daemon.py`, `pipeline.py`, `scorer.py`. The pipeline copy is newer in
  every case; the root copy is stale. `correlation_engine.py`, `feature_extractor.py`,
  `gen_insight_mcp.py` and `gen_intelligence_db.py` are byte-identical.
- **`review_hub_db` targets a directory that has never existed.** Both `pipeline_config.yaml`
  files point at `AI_REVIEW_HUB\db\image_review_scores.sqlite`, but no `AI_REVIEW_HUB/` exists on
  either root, `db_paths.py` only defines the constant, and `FINDINGS_INDEX.md` already classes
  `AI_REVIEW_HUB/` as "LEGACY / IGNORE FOR PICKS". `sqlite3.connect()` creates the file but not
  its parent, so the first write fails.
- **`scripts/dedup_slugs.py` and `scripts/deduplicate_slugs.py` both exist and differ** — pick one
  or document the split.
- **Wan scripts archived 2026-11-30** under `archive/retired_2026-11-28_pre-krea2/wan-motion-batch/`
  (Wan weights gone since 2026-10-28).

Items 1–4 are why a fresh agent session will build prompts against checkpoints that cannot
load. `AGENTS.md` needs its Checkpoint-routing block rewritten against the Krea-2 shelf, and
`ARCHIVE_REVIEW_2026-10.md` needs closing out. Items 6–7 are already queued for correction.

**Status 2026-11-22:** items **1–5 are now closed** by the retirement in §14 — routing and the
path-format example were rewritten against Krea-2, and `ARCHIVE_REVIEW_2026-10.md` was closed.
Items **6–7** (git claims in `REPO_STATUS.md` / `PROJECT_INDEX.json`) remain open.

---

## 11. Retirement plan — quarantine first, delete only on confirmation

Doctrine from `docs/D_DRIVE_CLEANUP_BACKLOG.md`: *"Reversible slices only until explicitly
approved for destructive git/media work."* Only Tier 4 below cannot be undone.

One quarantine root keeps every move auditable. **This is the recipe that was used for §14**;
that root has since been purged, so any further retirement needs a fresh dated root:

```powershell
$Q = 'D:\_QUARANTINE_<date>'
New-Item -ItemType Directory -Path $Q -Force | Out-Null
```

### Tier 0 — free, documentation only

1. ~~Rewrite `AGENTS.md` checkpoint routing to the live Krea-2 shelf; drop PR23 / CRP / BSY XL claims.~~ — **done 2026-11-22 (§14)**
2. ~~Mark `Models/ARCHIVE_REVIEW_2026-10.md` closed / superseded by `PIPELINE_CHECKPOINTS.json`.~~ — **done 2026-11-22 (§14)**
3. ~~Fix the git claims in `PROJECT_INDEX.json` and `REPO_STATUS.md`.~~ — **done 2026-11-22** (remote recorded; `main` now tracks `origin/chore/governance-baseline`)
4. Remove the malformed `.gitignore` tail line.

### Tier 1 — reversible moves, no pipeline impact (≈3 GB)

| Item | Size | Sketch |
|---|---:|---|
| `.agents/{learnings,rpi,council,plans}` 2026-03/05 logs | 172 KB | **EXECUTED 2026-11-22** — 66 tracked files → `$Q\.agents\`, committed (`f90e003`) |
| `ARCHIVE_REVIEW_2026-10.md`, `MODEL_CATALOG.json`, `MODEL_RATIONALIZATION_BASELINE_2026-03-23.md` | 251 KB | **EXECUTED 2026-11-22** → `$Q\models-docs\` |
| `.20_Matrix_Seeds/_OUT/` (179 files) | 3.5 MB | **NOT MOVED** — `LEGACY_MATRIX_OUT` is a live constant at `.70_NSFW_Pipeline/scripts/db_paths.py:23`, imported by the pipeline |
| `.80_DBs/*.bak` | 7.22 MB (4 files, not 5/15 MB) | **EXECUTED 2026-11-22** → `$Q\.80_DBs\` |
| `Ollama/` | 11 KB | **SKIPPED** — it is the live `OLLAMA_MODELS` root, not a stale copy |
| `HuggingFace/` | 4.80 GB reclaimed | **EXECUTED 2026-11-22** — deleted `models--OpenMOSS-Team--MOSS-Audio-Tokenizer-v2` (4.31 GB of unrecoverable `.incomplete` partials) + orphan blob, manifest `archive/retired_2026-11-22/HF_PRUNE_2026-11-22.csv` |

### Tier 2 — reversible moves, one confirmation each (≈40 GB)

| Item | Size | Gate before moving |
|---|---:|---|
| ~~Pony/SDXL **checkpoints** (3)~~ | ~~19.38 GB~~ | **EXECUTED 2026-11-22** → quarantine. All 3 verified single-linked, so a purge frees the full 19.38 GB (§14). |
| ~~Pony/SDXL **LoRAs** (77 weights)~~ | ~~19.64 GB~~ | **EXECUTED 2026-11-22** → quarantine. All 77 verified single-linked. Note this is 19.64 GB, not the 18.96 GB of *unreferenced* weights — the 0.68 GB still cited by workflows moved too. `catalog.json` deliberately left stale (§14). |
| `qwen-tts` ×3 `speech_tokenizer` | **1.906 GB — EXECUTED 2026-11-22** (hardlinked, not deleted) | **Premise was wrong: these are not redundant.** `comfyui-gguf-loader/nodes/qwen_tts.py:418,672` raise if a model dir lacks `speech_tokenizer/`, the `qwen-tts` package resolves `speech_tokenizer/config.json` *relative to the model path*, and `smoke_qwen_tts.py:176` is a regression test asserting that failure. Deleting would have broken inference. All 4 payloads proved byte-identical (`836B7B35…1258`), so they were hardlinked to the standalone `Qwen3-TTS-Tokenizer-12Hz` copy: links 1→4, every path and check intact, 1.906 GB freed. Manifest `archive/retired_2026-11-22/QWEN_TTS_DEDUPE_2026-11-22.csv`. |
| `ComfyUI-Art-Dev/.venv` | 5.77 GB | **Do not delete while Dev stays** — it is 98% of the folder and runs the `:8189` / `:8186` lanes. `sam2` is no longer a reason to keep Dev (retired 2026-11-22); retiring Dev itself is the only way to reclaim this. |

### Tier 3 — rebuild-based (≈42 GB, slowest, most disruptive)

The 10 virtualenvs (≈42.3 GB). Reclaim per-project only, after confirming a lockfile or
`pyproject.toml` reproduces the env.

**DECLINED 2026-11-22 — none are dead.** Newest file inside every venv (best available use
proxy): `ComfyUI-Art` and `voice-vault` **2026-11-22 (same day)**, `ComfyUI-Art-Dev`
2026-11-20, `audio8`/`moss-tts` 2026-11-19, `seed-vc`/`TTS`/`speaker_diarization`
2026-11-01→03, `face_analysis` 2026-10-15, `kohya_ss` 2026-10-12 (oldest). All ten were
touched within six weeks. This is live working state, not garbage — deleting it breaks
every project's runtime for a reinstall that costs more time than the space saves.
`.venv-prompt-scoring` was separately confirmed load-bearing (see `PROMPT_TOOLS.md`).

### Tier 4 — irreversible, owner decision

- ~~`git gc --prune=now` on `.git`~~ — **EXECUTED 2026-11-22**: 3,071 loose objects / 728 MB,
  of which **1,967 blobs + 12 trees were unreachable** (orphaned by the ADR-0001 fresh
  baseline). Result: `.git` went 743.3 MB / 3,132 files → **17.9 MB / 62 files**, 1,092
  reachable objects packed to 2.59 MiB, **731.2 MB freed** (free-space delta 1151.318 →
  1152.032 GB). Safe because all reachable history was already pushed and there were no
  stashes; `git fsck` returns clean afterwards. The three `C:` codex worktrees and
  `refs/codex/*` survived intact.

---

## 12. Do not touch

- `archive/` — provenance layer, including the 11,661 B retirement bundle.
- `ComfyUI-Art/` and `ComfyUI-Art-Dev/` — separate git checkouts, parent-ignored.
- `Models/loras/Krea2/` (36.86 GB, 155 weights) — the live shelf. Zero saved-workflow refs
  does **not** mean unused; the LoRA Manager picks dynamically.
- `Models/loras/**/author/` and `.preview.jpg` — 4.1 GB, but unique LoRA provenance.
- `.01_Taxonomy/_internal` — hardlink-mirrored; moving one side frees nothing and risks the mirror.
- `.70_NSFW_Pipeline/` docs — actively maintained (`DATA_RELIANCE.md` 2026-11-22).

---

## 13. How to re-verify any number here

```powershell
# hardlink-aware check: if this prints 2 paths, deleting one frees nothing
fsutil hardlink list 'D:\.000_AI\LMStudio\local\Qwen3-VL-8B-NSFW-Caption-V4.5\Qwen3-VL-8B-NSFW-Caption-V4.5.Q5_K_M.gguf'

# physical vs logical for the heavy population
$root='D:\.000_AI'
$f = Get-ChildItem $root -Recurse -File -Force -EA 0 |
     Where-Object { $_.FullName -notlike "$root\.git\*" -and $_.Length -ge 10MB }
"logical GB: {0:N1}" -f (($f | Measure-Object Length -Sum).Sum/1GB)
# then group by fsutil file queryfileid and sum one file per ID for physical
```

**The check that would have prevented the 95 GB error:** group by file ID *before* grouping
by size or hash. Size-only duplicate lists are candidates, never findings.

---

## 14. Executed retirement — 2026-11-22

Owner instruction: *"we can delete all SDXL, Pony, Cyber etc models, LORAs, resources."*
Executed in two phases: a same-volume **quarantine** move, then — after the pre-flight below and
an explicit confirmation — an irreversible **purge**.

| Shelf retired | Files | Size | Outcome |
|---|---:|---:|---|
| `Models/checkpoints/Pony` | 4 | 12.92 GB | **purged** |
| `Models/checkpoints/SDXL` | 2 | 6.46 GB | **purged** |
| `Models/loras/Pony` | 182 | 15.86 GB | **purged** |
| `Models/loras/SDXL` | 56 | 3.79 GB | **purged** |
| **Total** | **244** | **39.03 GB** | **freed** |

The 3 checkpoint weights were `cyberrealisticPony_v170`, `cyberrealisticPony_v180Coreshift_pruned_fp16`
and `cyberrealisticXL_v100`; the LoRA tail was 77 weights across the Pony shelves
(`realism`, `style`, `skin`, `anatomy`, `archetype`, `fluid`, `characters`, `acts`) and the
SDXL shelves (`style`, `anatomy`, `archetype`, `fluid`, `acts`). `checkpoints` now holds only
`stableaudio3`; `loras` holds only `Krea2`.

### Pre-flight that made this safe

| Check | Result |
|---|---|
| Hardlinks on the 3 checkpoints | **1 name each** → a purge frees the full 19.38 GB |
| Hardlinks on all 77 LoRA weights | **0 multi-linked** → a purge frees the full 19.64 GB |
| SDXL/Pony VAE, ControlNet, embedding, CLIP, patch | **None exist** — those shelves are pure Flux/Qwen/Krea |
| Duplicate copies in `ComfyUI-Art[,-Dev]/models` | **None** — placeholder directories only (1 file, 0 GB each) |
| `PIPELINE_CHECKPOINTS.json` | Already `"active": []` → no pipeline routing breaks |

### Disk freed: **39.03 GB, measured**

| Point | `D:` free |
|---|---:|
| Before the quarantine move | 1,105.58 GB |
| After the quarantine move (rename — released nothing) | 1,105.58 GB |
| After the purge | **1,144.61 GB** |

The rename moved 39.03 GB and freed **zero**; the matching bytes released only at purge. That
sequence is the point worth keeping: *a quarantine on the same volume is a safety net, not a
space saving.*

What survives: `archive/retired_2026-11-22/` holds `MANIFEST.csv` (244 rows: original path, size,
mtime) and `RESTORE.md`. The bytes are gone, so restoring now means re-downloading from upstream —
the manifest is both the audit trail and the shopping list.

### Follow-ups this created

| Item | State |
|---|---|
| `AGENTS.md` checkpoint routing | **Fixed** — dead PR23 / CRP / BSY XL defaults *and* the dead path-format example replaced by Krea-2 routing (**§10 items 1–4 closed**) |
| `Models/CHECKPOINT_MASTER.md` | **Fixed** — tombstone on the retired shelves |
| `Models/LORA_ORGANIZATION.md` | **Fixed** — its "182 total" *was* the Pony shelf; superseded banner added |
| `Models/ARCHIVE_REVIEW_2026-10.md` | **Closed** — was "in progress" since 2026-10 |
| `lora-manager-ui-dev/catalog.json` | **Stale on purpose** — still lists 296 Pony / 93 SDXL entries; regenerate or prune before trusting the UI |
| `Models/MODEL_INDEX.json`, `checkpoint_cards.sqlite` | Stale — `python Models/refresh_model_index.py` |
| Saved workflows | 98 distinct refs, 22 previously resolved → **19** now resolve; the 3 that pointed here are absent |

### Second pass — 2026-11-22: SAM 2.1 weights + legacy ComfyUI salvage

| Retired | Files | Size | Basis | Outcome |
|---|---:|---:|---|---|
| `ComfyUI-Art-Dev/sam2/` (hiera tiny → large) | 4 | 1.45 GB | **0 of 618** saved workflows reference sam2; that worktree holds **0** saved workflows of its own; `Setup_ComfyUI_Art_Dev.ps1` already filtered the `sam2` requirement out of Impact-Pack's install | **deleted** |
| `archive/legacy_ComfyUI_salvage/` | 231 | 0.024 GB | all **50** `01_Workflows` files hash-matched byte-identical to live copies in `ComfyUI-Art/user/default/workflows/_from_legacy/` (84 files) | **deleted** |
| **Total** | **235** | **1.479 GB** | | **freed** |

| Point | `D:` free |
|---|---:|
| Before | 1,152.03 GB |
| After | **1,153.51 GB** |

**The guard that mattered.** Both targets were scanned for reparse points before deletion.
`legacy_ComfyUI_salvage` held 2 `HardLink` entries whose two names were both *inside* the tree
(linkcount 2, no external owner) — unlinking freed the bytes and touched nothing outside.
`ComfyUI-Art-Dev/models` is a **junction to `ComfyUI-Art/models`**, and 25 of its 28 `custom_nodes`
are junctions into production, so a naive recursive delete of `ComfyUI-Art-Dev` would follow them
and destroy production content. Dev itself was **left intact** at 5.88 GB (98% of it its own
`.venv`); retiring it is a separate decision.

**Re-creation guards closed.** The `art_dev_sam2` block was removed from
`ComfyUI-Art-Dev/extra_model_paths.yaml` *and* from `Setup_ComfyUI_Art_Dev.ps1`, which used to
append it on every run — editing only the yaml would have been undone by the next setup.

Manifests: `archive/retired_2026-11-22/SAM2_WEIGHTS_2026-11-22.csv` (4 rows) and
`LEGACY_COMFYUI_SALVAGE_2026-11-22.csv` (231 rows), both SHA-256. `archive/` is gitignored
(`.gitignore:40`), so these are on-disk audit records, same as `MANIFEST.csv`.

### Third pass — 2026-11-22: SDXL-era pipeline scripts

The weights were purged in the pass above, but the scripts that drive them were still sitting in
`.70_NSFW_Pipeline/scripts/`. **136** of that directory's `~240` Python files had zero references
anywhere. Filtering those to retired-stack targets and `_` helpers left **65** candidates; **20**
were kept because archived `GRADES.md` / `INDEX.md` cite them as provenance, so **45 were deleted**
(`git rm`, recoverable from history). One untracked 1.26 MB `_comfy_restart.log` went with them.

| Basis for deletion | Result |
|---|---|
| Target checkpoints still on disk | Illustrious, SkinLock, PMP6, CyberXL, BigLove → **0 files**; "pony" matches were the *Pony language* pygments lexer inside venvs, plus 2 probe JSONs |
| Referenced by any other file | **0 of 45** across 17,213 text files (tracked + untracked) |
| Uncommitted local edits | **0** — all clean at HEAD before removal |
| Any twin in root `scripts/` | none, so no fork direction to resolve |
| Last modified | all ≤ 2026-10-17 |

**Three traps that a naive "grep for the filename and delete the zero-hit scripts" purge would
have walked into.** All three were caught before deletion:

1. **Zero references does not mean dead.** 23 scripts in that directory have *zero* textual
   references and are **live, manually-invoked CLIs** — `still_act.py`, `still_review.py`,
   `semen_probe.py`, `video_audio_pass.py` were all edited 2026-11-19→22. Reference counting
   alone would have deleted the primary tool of the current pipeline. Mtime ≥ 2026-11-01 is now
   a keep-rule.
2. **`git grep` cannot see untracked files.** `manual_analysis/` and `.75_Manual_Analysis/` are
   wholly untracked, and they are exactly where `GRADES.md` / `INDEX.md` cite the script that
   produced each human-graded matrix. 17 candidates were **cited provenance** under ADR-0003 and
   were kept; only a filesystem-wide scan found them.
3. **The repo already has a tombstone convention.** `video_retired.py` / `refuse_video()` guards
   5 scripts (`nsfw_wan_batch.py`, `pipeline_matrix.py`, `k3nk_queue_helper.py`,
   `lora_reference_batch.py`, `reference_metadata.py`). Those are inert and self-documenting, so
   they were **left alone** rather than deleted over a documented 2026-10-28 decision.

Deliberately **not** touched in this pass: the 47 zero-reference scripts with no retired-stack
signal (`REVIEW` bucket — mostly scraper/frame utilities whose liveness is unproven either way),
and the `_`-helpers still cited by archived matrix provenance.

### Fourth pass — 2026-11-22: lone worktree map folded into `PROJECT_INDEX.json`

`09_REGISTRY/` held exactly one file — `09.03_WORKTREE_MAPS/09.03.01_WORKTREE_MAP.json`, 1.3 KB,
added in `1234449` ("governance-only git baseline") and never revised. Nothing read it: `key_paths`,
`allowDirectories`, and `meta_scopes_ref` appear nowhere outside the file itself. Its path map was
also already duplicated by `db_paths.py` — the file the backlog calls the single seam — with no
import between them, and its `chromatic_folder_system` block repeated the one in `PROJECT_INDEX.json`.

It was about half wrong, too.

| Section | Claimed | Measured 2026-11-22 |
|---|---|---|
| `key_paths` (filesystem half) | 11 paths | **5 absent** — `workflows`, `.01_OUT`, `.01_Taxonomy/Taxonomy images`, `training`, `review_hub_db` |
| `allowDirectories` | 26 dirs | **14 absent** |
| `parent_standard_ref` | `e:/.00_Chromatic_Systems/CHROMATIC_TREES.md` | the `E:` drive is live (118 GB) but has no `.00_Chromatic_Systems`; the standard is local at `CHROMATIC_TREES.md` |
| `meta_scopes_ref` | `e:/.00_Chromatic_Systems/09_REGISTRY/meta-scopes.json` | no counterpart on `E:` or `D:` |
| `review_hub_db` | `D:/.000_AI/AI_REVIEW_HUB/…` | **contradicts** `db_paths.REVIEW_HUB_DB` (`.70_NSFW_Pipeline/AI_REVIEW_HUB/…`); neither exists |

`allowDirectories` was the only unique content. It was resynced to the 12 directories that actually
exist and carried into `PROJECT_INDEX.json`; the 14 dropped names are recorded in
`allowDirectories_note` rather than silently discarded. The JSON itself was removed (`git rm`,
recoverable).

**The `09_REGISTRY/` folder was kept.** Three scripts resolve `ROOT = Path(__file__).parents[1]` to
`D:\.000_AI` and write `09_REGISTRY/09.01_ASSET_INGESTION/` under `mkdir(parents=True, exist_ok=True)`
— `scripts/asset_root_scan.py`, `scripts/asset_ingest_pipeline.py`, and
`scripts/workflow_lineage_engine.py`. It is a designated write target and stays empty until the first
scan runs. (`png_metadata_normalize.py` writes a *separate* `.70_NSFW_Pipeline/09_REGISTRY/`.) None
of the three can complete yet: `asset-root-contract.yaml` exists nowhere on `D:`.

Deliberately **not** touched: the stale `e:/.00_Chromatic_Systems` and `e:/.12_ComftyUI-Harness`
references in `PROJECT_INDEX.json`, `CHROMATIC_TREES.md`, and
`.agents/governance/portfolio-bridge.json`. The `E:` drive carries `.02_chromatic-harness-v2` but none
of the numbered CFS trees those files name, so repointing the family is its own decision.

### Fifth pass — 2026-11-22: knowledge moved under CI, and the host table versioned

The four passes above removed weights and scripts. This one attacks the mechanism that made them
necessary: nothing checked the documents, so `AGENTS.md` could route a session at a purged checkpoint
for weeks and no build failed.

**The gap.** The authoritative host list is `Models/CHECKPOINT_MASTER.md` — inside a git-ignored
tree. So the SDXL→Krea-2 cutover changed the owner file and *nothing in git*, which is how items 1–4
of §10 survived review. A host table that is not versioned cannot be reviewed.

**The fix.** [`MODEL_HOSTS.md`](MODEL_HOSTS.md) is now the tracked host table: all 17 Krea-2 weights
at their real nested paths and quantisations, Z-Image (1), Flux2-Klein (2), minimax-music3 (1), the
155-weight / 36.86 GB LoRA shelf, and the retired families. `AGENTS.md`, `CLAUDE.md`,
`REPO_STATUS.md` and `COMFYUI_HUB.md` now carry one-line summaries plus a pointer instead of their own
restatements — three of them previously disagreed about where the Krea-2 bases lived.

| Measurement | Value |
|---|---|
| Krea-2 weights on disk | **17**, 127.38 GB — `NSFW\` + `Official\`, as GGUF / INT4 / NVFP4 |
| `Qwen-Image\` | **0 weights** — a placeholder with a staged VAE; named in no doc before this pass |
| LoRA shelf | 155 weights / 36.86 GB (44 / 1 / 84 / 26 across the four shelves) |
| Host paths declared in `MODEL_HOSTS.md` | 21 |
| Dead relative links found and fixed | 7, including 3 in `.01_Taxonomy/README.md` left over from moving it to the root |
| Third-party deps for the harness suite | `requests` and `Pillow` only — `cv2` is pipeline-only |

Also corrected while measuring: `char_lora/README.md` was an entire CRP v18 / Pony training guide
pointing at a `Models\loras\Pony\` output path that no longer exists, and `CLAUDE.md` described
`09_REGISTRY/` as holding `asset-root-contract.yaml` when that file exists nowhere on `D:`.

Three gates now run in CI and locally ([`docs/CI.md`](docs/CI.md)): `check_knowledge.py` (parse,
links, host citations, retired tokens), `check_pytest.py` (282 harness tests green against a 14-entry
quarantine), `check_hygiene.py` (weights, size ceiling, conflict markers). The hygiene gate found
three tracked SQLite `-shm` sidecars on its first run.

---
marked "≈". §14 records the owner-confirmed deletions in four passes — 244 files / 39.03 GB of
SDXL/Pony weights, 235 files / 1.479 GB of SAM 2.1 + salvage, 45 retired SDXL-era pipeline
scripts, and one stale 1.3 KB worktree map folded into `PROJECT_INDEX.json` — plus the
quarantine round-trip that made the first one auditable, plus a fifth pass that moved the tracked
knowledge plane under CI.*



