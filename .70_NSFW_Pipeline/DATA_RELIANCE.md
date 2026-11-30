# Data reliance map — what to trust

One page for “lots of files / DBs / UIs — which one wins?”  
Vocabulary: [`CONTEXT.md`](CONTEXT.md). Atlas integration: [`ATLAS.md`](ATLAS.md). Path helpers: [`scripts/db_paths.py`](scripts/db_paths.py).

---

## Quick rule

| Job | Rely on | Do **not** treat as SoT |
|---|---|---|
| **Who is she?** (physical, face, acts, cups) | Atlas `CHARACTER_PROFILE.json` | `*_MASTER.json`, `*_normalized.json`, probe JSON, VLM, SEO |
| **What tags go into Comfy?** | PROFILE → Bridge `contracts/*_crosswalk.json` → Micro `.01_Taxonomy` | Raw cup letters, Aurora Q names as POS, narrative bio |
| **What did we queue / score?** | Matrix `GRADES.md` / `PICKS.json` + Atlas gallery; optional `miga.db` with `--miga` | `gen_intelligence.db`; Run Index alone; browser stars |
| **Browse runs / compose matrix** | `run_focus_matrix.py` → Studio Lib outputs; Atlas Viewer | Retired Hub; treating frozen `miga.db` as live SoT without `--miga` |
| **Generate pixels** | ComfyUI-Art `:8188` → `D:\.000_AI_Studio_Lib\media\.01_StudioShoot` | Legacy `ComfyUI/` outputs mixed into Art |
| **In-game personality / story** | `CHARACTER_BIO.md` + `personality.md` (+ optional `*_personality_profile.json`) | Using bio prose as generation measurements |
| **Unified ComfyUI checkpoint guidance** | [`Models/CHECKPOINT_MASTER.md`](../Models/CHECKPOINT_MASTER.md) routes to each owner | Keep lane-specific scores tied to their tasks and rubrics; the unified focus does not make scores directly comparable |
| **Reusable Pipeline reference media** | **Unrecovered**; the 2026-10-13 migration record is historical. Treat the associated `reference_frames.db` and `scene_taxonomy.db` reference indexes as dead for operational use; preserve surviving rows as historical evidence. See the [migration recovery status](D:/.000_AI_Studio_Lib/metadata/catalog/PIPELINE_REFERENCE_MEDIA_MIGRATION_2026-10-13.md). | Do not re-index or repoint the unavailable reference indexes. Do not recreate the old `.agents/results/{act_references,k3nk_references,pose_frames}` media tree. |
| **Where LoRA training media lives** | `D:\.000_AI_LoRA_Lab\data\training` (local-only, Git-ignored); workflow and Fluid Act guidance in the [Lab scaffold](../../.000_AI_LoRA_Lab/docs/training/README.md) | Keep ComfyUI runtime here; Micro/Bridge definitions remain in `.01_Taxonomy` and are pinned, not copied, by the Lab |

---

## Consumers → what they read

```text
┌─────────────────────┐     Bridge      ┌──────────────────┐
│ Atlas PROFILE.json  │ ──────────────► │ Micro taxonomy   │
│ (Meta — who)        │  contracts/     │ (how — tags)     │
└─────────┬───────────┘                 └────────┬─────────┘
          │                                      │
          │ Subject Context Snapshot             │ PromptRecipe
          ▼                                      ▼
┌─────────────────────┐                 ┌──────────────────┐
│ Pipeline CLIs       │ ──queue───────► │ ComfyUI-Art:8188 │
│ (focus matrix, etc.)│                 │ → Studio Lib PNGs│
└─────────┬───────────┘                 └────────┬─────────┘
          │ (optional miga.db with --miga)         │
          ▼                                      │
┌─────────────────────┐                          │
│ Atlas Viewer :8000  │  profile/gallery review  │
│ (separate SoT rules)│                          │
└─────────────────────┘                          │

Game / MetaChromatic UIs → CHARACTER_BIO.md + personality* (not miga, not Micro)
Query projection (future lists) → D:\.101_Persona_Metadata_Atlas\.80_DBs\persona_metadata_atlas.db (rebuildable; PROFILE remains canonical)
```

| Consumer | Reads | Writes |
|---|---|---|
| **ComfyUI-Art** | Workflow JSON / API graph; weights under `Models/` | PNGs under `D:\.000_AI_Studio_Lib\media\.01_StudioShoot` only |
| **Pipeline matrix CLIs** | PROFILE (when `atlas_slug` pinned), matrix JSON, cookbooks | Comfy queue; `--miga` only when audit trail wanted |
| **Atlas Viewer** | PROFILE + local gallery SQLite | Review notes; not canonical PROFILE |
| **Game / storyboard UIs** | `CHARACTER_BIO.md`, `personality.md`, `*_personality_profile.json`, Aurora fields on PROFILE | Their own runtime state — **not** Atlas PROFILE, **not** `character_memory.db` as Atlas sync |
| **Agents / scripts** | This map + `db_paths.py` | Only through owned writers (probe → `metadata/intake/`; merge → canonical PROFILE by human) |
| **Atlas LoRA Lab** | Taxonomy lock + local-only dataset root `D:\.000_AI_LoRA_Lab\data\training` | Versioned run/evaluation metadata only; no profile or Micro/Bridge definition writes |

---

## Per-slug Atlas folder (e.g. `peta_jensen/`)

| Path | Rely? | Role |
|---|---|---|
| **`metadata/profile/CHARACTER_PROFILE.json`** | **YES — Meta SoT** | Physical, face, acts, identity_tags, cup_size_class. Prompt path starts here |
| **`CHARACTER_PROFILE.md`** | Human mirror | LoRA caption template; regenerate from JSON when physical changes |
| **`CHARACTER_BIO.md`** | **YES — narrative SoT** | Sourced site prose + curated sheet for in-game characters. **Not** measurements SoT |
| **`personality.md`** | **YES — voice/tone** | TTS / tone overrides; should link to BIO |
| **`metadata/face/FACE_TAXONOMY.json`** | Historical/reviewed face record | Face geometry; usually mirrored into PROFILE.face. Human card via `scripts/face_card.py`. `face_review.db` is a review copy, not a second face source |
| **`metadata/profile/external_links.json`** | Curated seeds | Re-scrape URLs; affiliates quarantined. Not prompt input |
| **`metadata/intake/`** | Provenance | `probe_*.json`, `INTAKE.md`, raw bios — evidence for merges; **not** live prompt SoT after merge |
| **`media/images/`** (recursive) | Reference stills; reviewed gold subset at `media/images/sources/user_uploads/` | VLM / likeness / LoRA picks — not Meta measurements |
| **`LoRA Build Set/`** | Training pack | Dataset curation only |
| **`*_personality_profile.json`** | Game card (auto) | MetaChromatic-style card; may drift — prefer BIO + personality.md for curated story |
| **`Social.md`** | Optional notes | Human |
| **`*_MASTER.json`** | **Redundant** | Merge blob; convenience only. Prefer PROFILE |
| **`*_normalized.json`** | **Redundant / scrape** | Old scrape normalize; often sparse. Never prompt SoT |

**Redundancy pattern:** MASTER ≈ PROFILE + scrape + links. Normalized ≈ partial scrape. After a reviewed intake, **PROFILE + `metadata/intake` log + BIO** are enough; MASTER/normalized need not be updated every merge.

---

## Databases

Paths via `scripts/db_paths.py` (canonical); `comfyui_harness.paths` re-exports the same filesystem constants. Do not invent sibling `.db` files.

### Pipeline ops (what we ran)

| DB | Rely? | Owns |
|---|---|---|
| **`.70_NSFW_Pipeline/db/miga.db`** | **Historical / optional** (`--miga`); frozen ~2026-10-14 | Generation Runs + `run_scores` when enabled |
| `exercises.db` | YES | Prompt Exercises + evidence edges |
| `hub_notes.db` | Scratch | Not curated findings |
| `gen_intelligence.db` | **Retired** — [`docs/retired/2026-11-30_gen-intelligence-layer.md`](../docs/retired/2026-11-30_gen-intelligence-layer.md) | — |
| `mastery.db` | Golden loop | Seed promotion only |
| `generations_tracker.db` | **Legacy** | Old PNG index |
| `character_memory.db` | **Legacy storyboard** | Mira trust events — **not** Atlas personas |

### Hub shared (`.80_DBs/`)

| DB | Rely? | Owns |
|---|---|---|
| **`seed_library.db`** | YES | Seed purpose tags; usage synced **from** miga |
| **`run_index.db`** | Projection | Join on `miga_run_id` — links only; **miga wins** on status/path |
| **`persona_metadata_atlas.db`** | Moved | `D:\.101_Persona_Metadata_Atlas\.80_DBs` — query projection; PROFILE file remains canonical |
| **`persona_body_evidence.db`** | Moved | Same Atlas folder. Analytical; **never** overwrites PROFILE |
| **`persona_gallery_observations.db`** | Moved | Same Atlas folder. VLM drafts; never auto-write PROFILE |
| **`persona_gallery_observations_lane_eval.db`** | Moved | Same Atlas folder. Lane fitness sandbox; never `export-tags` |

### Other

| Store | Rely? |
|---|---|
| `D:\.000_AI\models.db` | Legacy models inventory — **not** Atlas PROFILE; not persona Meta intake |
| PNG metadata | Recovery only (`run_record.recover_from_png`) |

---

## ComfyUI vs Hub vs Atlas

| Layer | Responsibility |
|---|---|
| **ComfyUI-Art** | Execute graphs; load checkpoints/LoRAs; write images. Knows nothing about Atlas DBs |
| **Hub** | Compose runs, pin `atlas_slug` → Subject Context Snapshot into **miga metadata**, ensure Comfy, serve `/api`/`/media` |
| **Atlas Viewer** | Profile/gallery review UI; not a fork of Hub data |

Do **not**: point frontends at Atlas PROFILE paths without the viewer API; duplicate miga into a browser store; write viewer “favorites” into PROFILE.

---

## Intake / probe vs live Meta

| Stage | Artifact | Live? |
|---|---|---|
| Probe | `metadata/intake/probe_*.json` | Evidence only |
| Human review | `metadata/intake/INTAKE.md` decisions | Log |
| Merge | **`metadata/profile/CHARACTER_PROFILE.json`** | **Live Meta** |
| Narrative extract | `CHARACTER_BIO.md` | Live for game/story |
| Body evidence rebuild | `persona_body_evidence.db` | Analytical snapshot (optional later) |
| Profile projection rebuild | `persona_metadata_atlas.db` | Query cache (optional; not wired for consumers yet) |

---

## Micro / Bridge (prompt tags)

| | Path | Role |
|---|---|---|
| Micro | `.70_NSFW_Pipeline/.01_Taxonomy/` | Generation tags, T1–T4, normalizer |
| Bridge | `.01_Taxonomy/contracts/` | **Only** Meta→Micro join (`physical_crosswalk`, `act_crosswalk`, …) |
| Findings / cookbooks | `manual_analysis/cookbooks/`, `FINDINGS_INDEX.md` | How we prompt in practice — not persona identity |

Never fork Micro into Atlas. Never put raw `34DDD` into POS — only Bridge `cup_size_class` keys.

---

## When something conflicts

1. **Physical / cups / height** → PROFILE (after intake review). Probe conflicts stay in `metadata/intake/` until merge.  
2. **Run status / output path** → miga; refresh Run Index from miga.  
3. **Prompt tags** → Bridge map of PROFILE fields, not MASTER or VLM.  
4. **Story / voice** → BIO + personality.md over auto personality_profile if they disagree.  
5. **Checkpoint lane** → [`Models/CHECKPOINT_MASTER.md`](../Models/CHECKPOINT_MASTER.md), then follow the lane owner; difficult NSFW workflows are the overall mastery stress bar.

---

## Atlas repo root (separate from per-slug folders)

The Atlas checkout root (`D:\.101_Persona_Metadata_Atlas\`) still holds **Feb 2026 scraped_models / training-cleanup** docs and large caches. Full file-by-file classify:

→ [`D:\.101_Persona_Metadata_Atlas\DATA_RELIANCE.md`](D:/.101_Persona_Metadata_Atlas/DATA_RELIANCE.md)

Short version (root cleaned 2026-10-07 → Atlas `_archive/`):

| Rely | Archived | Intake soak list |
|---|---|---|
| `AGENTS.md`, `GLOSSARY.md`, `PRODUCT.md`, `README.md`, `scripts/` | `_archive/root_docs_2026-02/`, `_archive/bulk_artifacts_2026-10/` | `_intake_cohorts/top100_freeones_rank.json` (+ fixtures `peta_jensen`, `addison_ivy`) |

**Review UIs — do not conflate:**

| App | Repo | Data |
|---|---|---|
| **Matrix Reviewer** (retired) | `archive/retired_2026-11-28_matrix-reviewer/` | Historical Vite UI only |
| **Atlas Viewer** | `D:\.101_Persona_Metadata_Atlas\viewer` | Read-only PROFILE + local review SQLite |

---

## Related

| Doc | Scope |
|---|---|
| [`ATLAS.md`](ATLAS.md) | Meta source registry, intake, Peta/Addison examples |
| Atlas root reliance | `D:\.101_Persona_Metadata_Atlas\DATA_RELIANCE.md` |
| [`db/README.md`](db/README.md) | Pipeline SQLite inventory |
| [`../.80_DBs/README.md`](../.80_DBs/README.md) | Hub + Atlas projection DBs |
| [`../COMFYUI_HUB.md`](../COMFYUI_HUB.md) | Start services / ports |
| [`FINDINGS_INDEX.md`](FINDINGS_INDEX.md) | Practice knowledge map (not persona Meta) |
