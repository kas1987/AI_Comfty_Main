# ADR 0044: RLY author corpus embedded metadata harvest, workflow diff, and macro pipeline report

- **Status:** Accepted
- **Date:** 2026-12-23
- **Decision owners:** User (auto-accept recommended) + Agent
- **Implementation:** Done (Waves 1A–1B + Stage 6 Grok adversarial fixes verified on CPU; DB built + macro report/HTML dashboard emitted; zero GPU renders, zero commits)
- **Deepens:** the Veil cast ADR at D:\.135_Veil_RLY\docs\adr\0030-rly-prompt-alignments.md, `docs/adr/0043-rly-still-recipe-knobs-identity-eval-and-xy-matrix.md`

## Context

On 2026-12-23, a CPU-only audit of all **78** active RLY Thot LoRA cards (`Models/loras/Krea2/characters/RLY_Thot/`) uncovered a major gap between cached Civitai `*.metadata.json` showcase slots and ground-truth metadata embedded directly inside the local `author/*.jpg` files:

1. **685 / 978** local `author/*.jpg` files are actually **PNG format** disguised with `.jpg` extensions, preserving intact PNG `tEXt`/`iTXt`/`eXIf` chunks.
2. Among local stills previously left unpaired by strict stem + `(width, height)` matching against `civitai.images[]`, **`58 / 64`** `dim_mismatch` stills contain embedded A1111 `parameters`, and **`313 / 326`** `extra_beyond_civitai` stills contain embedded metadata (`218` `parameters`, `213` `exif`, **`68` ComfyUI `workflow` graphs**, **`56` ComfyUI `prompt` graphs**, and **`31` `so_loader_core_*` studio telemetry payloads** with exact checkpoint, `weight_dtype`, `main_strength`, `secondary_loras`, `Model shift`, `Steps`, `Sampler`, `CFG scale`, `Seed`, `VAE`, and `Lora hashes`).
3. Across all `78` cards, `civitai.images[].meta` also holds `114` structured recipe rows (`krea2Turbo_v10_2951489`, `sickOllie_krea2_full_bf16`, `krea2_turbo_int8_convrot`, `Krea2_Turbo_fp8mixed`, `steps=4–10`, `res_2s`/`er_sde`/`DPM++ SDE`, `beta`/`beta57`, `qwen_image_vae.safetensors`), plus `36` multi-`trainedWords` cards of which **33 / 36** omit secondary descriptors verbatim from the Veil registry at D:\.135_Veil_RLY\cast\registries\prompt_alignments.json `first_run_prompt`.
4. Stage 2A deepening review confirmed the existing hub already provides reusable seams (`scripts/rly_atlas_db.py:_ro_uri`, `scripts/rly_xy_matrix.py:write_matrix_html`, `RLY_Character_Still.json`, and the Veil schema at D:\.135_Veil_RLY for STRICT SQLite conventions). Meanwhile, `numpy` is imported eagerly in `scripts/rly_identity_eval.py`, so pure-stdlib extraction should mirror the 12-byte `ftyp` check cleanly instead of pulling heavy imports.

## Grilling Decisions (Auto-Accepted)

- **Decision owners:** User (auto-accept recommended) + Agent
- **Q1 — Offline harvest vs Civitai API backfill:** Harvest **Layers 1 + 2** (local PNG/EXIF/workflow/`so_loader_core_*` + local `*.metadata.json`) into SQLite completely offline; defer **Layer 3** Civitai HTTP version-ID lookup to an explicit opt-in follow-up. *Rationale:* Recovers ~97% of local ground truth with zero network dependency or secret risk. *Rejected:* Automatic live Civitai scraping in the default pipeline.
- **Q2 — SQLite schema & projection discipline:** Define a dedicated `STRICT` SQLite schema in `docs/rly/schema/rly_author_corpus_v1.sql` (`corpus_meta`, `card`, `image`, `prompt`, `recipe`, `lora_usage`, `workflow_node`, plus read views), rebuilt cleanly to `.80_DBs/rly_author_corpus/rly_author_corpus.db` (git-ignored runtime DB) with `ddl_sha256` and `PRAGMA journal_mode = DELETE`. *Rationale:* Mirrors ADR 0024/0032 discipline and keeps tracked repo free of large runtime DBs. *Rejected:* Ad-hoc JSON dumps only.
- **Q3 — Embedded-only `.txt` sidecar backfill:** Support `--backfill-txt` (dry-run by default) to write verbatim `.txt` sidecars for previously unmatched `dim_mismatch`/`extra_beyond_civitai` stills **only** when extracted directly from that image's own embedded prompt chunk (`so_prompt_core`, `png_parameters`, or `comfy_prompt_graph`); never overwrite existing `.txt` unless `--overwrite`. *Rationale:* Zero prompt guessing, 100% reversible, closes the gap from `585` to ~`900+` verified local captions. *Rejected:* Guessing prompts by dimension collision across Civitai slots.
- **Q4 — Read-only boundary against ADR 0030 & live media:** Keep the Veil registry at D:\.135_Veil_RLY\cast\registries\prompt_alignments.json, `character.json`, `*.safetensors`, `*.jpg`, `*.mp4`, and `*.metadata.json` strictly read-only. Never rename disguised PNG `.jpg` files. *Rationale:* Preserves ADR 0012/0030 contracts and avoids broad media mutation. *Rejected:* Auto-renaming `.jpg` → `.png` or auto-editing `prompt_alignments.json`.
- **Q5 — Reuse `scripts/rly_xy_matrix.py` for the HTML dashboard:** Adapt corpus metrics into the existing `rly_xy_matrix.py` schema via `write_matrix_html` (`--link-mode relative` or `none`, max 3 concise tile metrics, low-cardinality filter chips) rather than duplicating HTML/JS escaping. *Rationale:* Reuses tested ADR 0043 Q4 tooling and keeps escaping in one place. *Rejected:* Hand-rolling a second HTML template.
- **Q6 — Workflow diff normalization:** Diff embedded author ComfyUI graphs (`workflow` / `prompt` chunks) against `ComfyUI-Art/user/default/workflows/Bench/RLY/RLY_Character_Still.json` on normalized node-type counts and semantic widget defaults (`unet`, `clip`, `vae`, `steps`, `cfg`, `sampler`, `scheduler`, `denoise`, `shift`, `lora_strength`), ignoring `pos`, `size`, and node IDs. *Rationale:* Avoids noisy layout diffs and highlights actionable pipeline deltas. *Rejected:* Raw JSON diffing.
- **Q7 — Hard stops & Grok review:** Zero GPU jobs, zero commits/pushes, zero deletes/renames, keep `0034`/`0035`/ADR 0043 host selection `Proposed`, and run Grok CLI as an independent read-only adversarial reviewer in Stage 6. *Rationale:* Respects all hard stops while adding a second model perspective. *Rejected:* Committing or flipping `Proposed` visual gates without human HITL.

## Wave Plan (Disjoint File Ownership)

- **Wave 1 (parallel, disjoint):**
  - **1A:** `scripts/rly_author_corpus.py`, `scripts/hub_tests/test_rly_author_corpus.py` — Offline extractor (stdlib `ftyp` check, PNG/EXIF/A1111/ComfyUI/`so_loader_core_*` parser, `*.metadata.json` harvester, `STRICT` SQLite builder, optional CPU Laplacian sharpness, `--backfill-txt` dry-run-first sidecar writer).
  - **1B:** `scripts/rly_author_macro_report.py`, `scripts/hub_tests/test_rly_author_macro_report.py` — Strict `?mode=ro` SQLite reader (reusing D:\.135_Veil_RLY\scripts\rly_atlas_db.py), read-only `prompt_alignments.json` join, normalized graph diff vs `RLY_Character_Still.json`, Markdown macro report generator, and `scripts/rly_xy_matrix.py` dashboard adapter.
- **Merge owner (parent):** `docs/rly/schema/rly_author_corpus_v1.sql`, `docs/adr/0044-rly-author-corpus-embedded-metadata-and-workflow-diff.md`, `docs/adr/README.md`, CPU build execution into `.80_DBs/rly_author_corpus/`, macro report emission to `D:\.000_Studio_Brain\00-Inbox\2026-12-23-rly-author-corpus-macro-analysis.md`, and Stage 6 Grok adversarial review + fixes.

## Validation

- `pytest scripts/hub_tests/test_rly_author_corpus.py scripts/hub_tests/test_rly_author_macro_report.py`
- `python scripts/rly_author_corpus.py --dry-run` (verifies counts on live shelf without writing)
- `python scripts/rly_author_macro_report.py --db .80_DBs/rly_author_corpus/rly_author_corpus.db` (strict `?mode=ro` + strict finite JSON)
- `python scripts/audit_adrs.py --strict`
- `python scripts/audit_generation_boundary.py --strict`
- `python scripts/check_knowledge.py`
