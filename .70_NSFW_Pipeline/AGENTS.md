# NSFW Pipeline

> **Fresh baseline (2026-10-13):** Missing historical Pipeline databases and performer indexes were retired after recovery searches found no copies. Active operational schemas have been rebuilt empty; the recovered Fluid Acts and Scene Taxonomy databases remain intact. See [the retirement and rebuild record](MIGRATION_RECOVERY_REQUIRED_2026-10-13.md).

NSFW specialist sub-pipeline within the unified ComfyUI focus (sweeps, run tracking, scoring, taxonomy). It shares the active runtime and model inventory; its checkpoint routing remains specialized. Mastering the most difficult NSFW workflows is the overall capability goal. Vocabulary: [`CONTEXT.md`](CONTEXT.md). Layout and loops: [`README.md`](README.md). Where learnings live: [`FINDINGS_INDEX.md`](FINDINGS_INDEX.md). Batch and slice evidence closeout: [`manual_analysis/EVIDENCE_CLOSEOUT.md`](manual_analysis/EVIDENCE_CLOSEOUT.md). DB ownership: [`db/README.md`](db/README.md).

**Atlas profile layout:** all active profiles use `D:\.101_Persona_Metadata_Atlas\.01_Active_Atlas_Profiles\{slug}\media\` and `metadata\`; image discovery recursively scans `media/images/`. Keep this in sync with Atlas `AGENTS.md`, `DATA_RELIANCE.md`, `viewer/README.md`, Pipeline `ATLAS.md`, and the canonical gallery-organize skill.

**Atlas gallery organize** (stages + CLI): [`../.agents/skills/atlas-gallery-organize/SKILL.md`](../.agents/skills/atlas-gallery-organize/SKILL.md) · [`ATLAS.md`](ATLAS.md) § Gallery organize · `scripts/atlas_gallery_organize.py`.

**Character LoRA:** Training datasets and policy are Lab-owned; start at the [Lab training guide](../../.000_AI_LoRA_Lab/docs/training/README.md) and [research index](../../.000_AI_LoRA_Lab/docs/training/research/INDEX.md). Pipeline retains its family cookbook and generation/runtime code. Comfy stays inference-only.

**Training data and act-training guidance:** local media is now under `D:\.000_AI_LoRA_Lab\data\training` (Git-ignored). Scaffold: [Lab training guide](../../.000_AI_LoRA_Lab/docs/training/README.md); Fluid Act playbook: [Lab docs](../../.000_AI_LoRA_Lab/docs/training/FLUID_PLAYBOOK.md). ComfyUI runtime, scripts, and Micro/Bridge taxonomy remain owned here.

**Video extract:** [`manual_analysis/cookbooks/video/`](manual_analysis/cookbooks/video/) (`RECIPE.md`, `PLAYBOOK.md`). Inventory: `python scripts/video_extract_db.py scan` → `db/video_extract.db`. Extract and parse are not a train set.

**Body / Soft Size / Aurora practice:** [`manual_analysis/cookbooks/body/`](manual_analysis/cookbooks/body/) (`RECIPE.md`, `AURORA.md`) — promote graded keepers there + `CONTEXT.md` the same day; do not leave findings only in chat. Session pick-up: [`manual_analysis/HANDOFF_TOMORROW.md`](manual_analysis/HANDOFF_TOMORROW.md).

**Detail axes** (makeup, piercings, chains, hair, expression, action, freckles): [`manual_analysis/cookbooks/detail/`](manual_analysis/cookbooks/detail/) + live [`matrices/detail_axes_board/`](manual_analysis/matrices/detail_axes_board/).

## Refactor in progress

Goal: separate prompting, seeding and metadata, with one place that runs a generation. Current state of the plan:

| # | Module | State |
|---|---|---|
| 1 | **Generation Run** (`generation_run.py`) | done |
| 2 | **Prompt Recipe** (`prompt_recipe.py`) | done — ported on `act_sweep` / `ethnicity_sweep`; parts in `metadata.prompt_parts` |
| 3 | **Run Record** (`run_record.py`) | done — miga row authoritative; `recover_from_png` recovery; insight prefers record |
| 4 | **Seed Policy** (`seed_policy.py`) | done — screening seeds on ported sweeps; `metadata.seed_role` |
| 5 | **Score Evidence** (`score_evidence.py`) | done — `pipeline.db_write_miga` uses it; PickScore/ImageReward not wired yet |
| 6 | **Prompt Exercise** (`prompt_exercise.py` + `evidence_edge.py`) | done — `db/exercises.db`; CLI `exercise_board.py`; UI in Matrix Seeding Hub |
| 7 | **Matrix Seeding Hub** (`hub_catalog.py` + `hub_notes.py` + `matrix_seed_hub.py`) | done — cockpit + ops on `:8791` |
| 8 | **Matrix Reviewer** (`tools/matrix-reviewer` + `matrix_facets.py` + `media_resolve.py`) | done — hero + family×facet grid; Hub `/reviewer/` |
| 9 | **Seed Library** (`seed_library.py`) | done — purpose tags + usage sync; DB at `.80_DBs/seed_library.db`; CLI `scripts/seed_library.py` |
| 10 | **Run Index** (`run_index.py`) | done — `miga_run_id` join + grade links; DB at `.80_DBs/run_index.db`; CLI `scripts/run_index.py` |

### Matrix Seeding Hub

```text
# From D:\.000_AI — Hub + Ensure Comfy + Reviewer links
Start_Matrix_Stack.bat

# Or Hub alone:
python scripts/matrix_seed_hub.py serve   # :8791 — walkthrough, glossary, contracts, findings, notes, exercise board
```

Service table / URLs: [`COMFYUI_HUB.md`](../COMFYUI_HUB.md) § Start services.

UI patterns (sticky header, tokens, stat cards, toasts, theme toggle, `1`–`8` panes) adapted from `D:\.104_Chromatic_Apps\.02_Zceleb\aurora-viewer` — not a Vite port; still stdlib HTML on this server.

LoRA guidance: browse Hub **LoRAs** pane (`loras.json` + `lora_stacks.json`). Seed/update recipes with `python ComfyUI-Art/scripts/lora_library.py seed-guidance`. Scan/rebuild preserves curated `best_use` / `stack_role` / weights.

**Runs pane** (`9`): filter gallery from `miga.db`, compose a Seed Matrix (dry-run or queue). An explicitly entered Atlas slug pins a Subject Context Snapshot (Atlas profile + Aurora metrics + matching Checkpoint adapter) to every Miga Run Record; if the subject prompt is blank, the compiled Atlas/Checkpoint prompt lock supplies it. No Atlas subject is guessed. Prompt Exercises also retain their explicitly selected Atlas slug so later expansions compile fresh snapshots. Completed linked runs offer a human Atlas Target-Fit Review, which writes rubric evidence and the snapshot hash to Miga `run_scores`; it does not auto-score images or alter Atlas data. Hub **Ensure Comfy** probes `:8188` and, if down, starts ComfyUI-Art with the same listen/port/output/whitelist as `Start_ComfyUI_Art.bat` (no remote install). While the Hub runs, its completion monitor reconciles exact terminal Comfy prompt IDs into Miga and Run Index; `run_focus_matrix.py --wait-ckpt` and `run_batch_throttle.py` also reconcile submitted IDs after queue drains. For a one-off audit, `python scripts/reconcile_miga_runs.py` is report-only; `--apply` applies only exact terminal-history matches. Then score / edges as usual. Media paths resolve live Matrix Seeds Out then `archive/.01_OUT/` (`media_resolve.py`). Facet index: `GET /api/matrix/index` (`matrix_facets.py`, cache `db/matrix_facet_index.json`).

### Matrix Reviewer

```text
cd tools/matrix-reviewer && npm install && npm run dev   # :5179 — proxies /api and /media to Hub :8791
cd tools/matrix-reviewer && npm run build               # then Hub serves at http://127.0.0.1:8791/reviewer/
```

Hub header **Open Reviewer** → `/reviewer/` (built `dist`, or redirect to Vite `:5179` when dist is missing). Hero page + Matrix library; no scoring UI here.

### Manual Analysis Pack (separate from Hub)

```text
python scripts/export_exercise_pack.py <exercise_id> --pack-id NAME
python scripts/manual_pack.py new --from-exercise <id> --tier standard
python scripts/manual_pack.py log NAME path/to.png --note "..."
python scripts/manual_pack.py link NAME --exercise-id <id> --run-ids 109 110
```

UI templates: `manual_analysis/workflows/` (also `ComfyUI-Art/user/default/workflows/MatrixSeeding/`). Hub Runs detail can **Open OUT folder** / copy workflow path. Do not auto-merge manual scores into `miga.db`.

**Focus matrix (repro thin eth/hang):**

```text
python scripts/run_focus_matrix.py --list
python scripts/run_focus_matrix.py --phases L0_eth L1_pendulous          # dry-run
python scripts/run_focus_matrix.py --phases L0_eth --queue --wait --export-pack
```

Spec: `manual_analysis/matrices/eth_strip_focus/MATRIX.json`. Character LoRA is a separate later lane — see `agents/research/2026-10-03-character-consistency-local.md`.

### Prompt Exercise loop

```text
exercise_board.py create → expand [--queue] → score runs → propose edge → accept/reject
# or use hub Exercise board pane (same APIs)
```

One axis per exercise. Runs carry `metadata.exercise_id`. Edges start as `proposed`; only `accepted` edges are graph keepers for findings.

### Tool seams (adapters later; compatibility untested)

| Tool | Seam | Role |
|---|---|---|
| OutputLists Combiner | Prompt Recipe input | variant × seed grids |
| LoRA Manager | Run Record reader | triggers / base-model data |
| Image Browser | Run Record / Score Evidence | stars, keywords (not a second store) |
| rgthree Seed | Seed Policy front-end only | convenience; never golden |
| Inspire Pack | outside screening path | later exploration |
| ImageReward / PickScore | Score Evidence source | shortlist aid; check vs manual labels |

### Decisions kept

- Port only `act_sweep` / `ethnicity_sweep` first; other `queue_*` scripts when next used.
- `dispatcher` is thin; `queue_graph` owns HTTP POST; `poller.poll` stays as PollResult adapter.
- Live `run_scores.scorer` CHECK allows only `ollama`/`user`; Evidence maps human→user and all auto sources→ollama, with real source in `dimensions._source`.
- Mastery / review-hub stay on their tables until a later adapter pass.
- Taxonomy contracts are not required inside Prompt Recipe v1.

## Rules for this area

- New sweeps use `GenerationRun` + `PromptRecipe` + `Seed` (with a role); don't add another hand-built KSampler graph, `http_json` helper, bare `SEED = ...`, or pasted NEG constants.
- Prefer `run_record.record_for_insight` over new PNG extractors; write scores through `score_evidence.record_evidence`.
- Generated files stay under `D:\.000_AI_Studio_Lib\media`. Live images go to `media\.01_StudioShoot` (see `comfyui_harness/paths.py` / `scripts/db_paths.MATRIX_SEEDS_OUT`). Voice, music, and lipsync go to `media\.02_Audio` (`COMFY_AUDIO_OUT`). Keep image lanes under `GameArt/` and `NSFW/`. `.20_Matrix_Seeds/_OUT/` PNGs were deleted 2026-10-28; `archive/.01_OUT/` is history only. Written grades stay in `.75_Manual_Analysis`.
- **PNG retention:** recipes + `GRADES.md` are SoT; most matrix sessions are disposable. Policy + cleanup: [`manual_analysis/RETENTION.md`](manual_analysis/RETENTION.md) · `python scripts/matrix_out_cleanup.py`. The old `.20_Matrix_Seeds\keepers\` exemplar tree **no longer exists** — keep exemplars under the live media root or re-derive them from a grade record.
- **Board HTML review:** `python scripts/matrix_board_review.py --matrix …/MATRIX.json --open` → http://127.0.0.1:8792/ (Prompts · Image Matrix · Grades tabs).
- Subject identity is owned by `D:\.101_Persona_Metadata_Atlas`; generation tags by `.01_Taxonomy/` (+ `contracts/`); run history by the DBs in `db/`; Seed Library + Run Index at `D:\.000_AI\.80_DBs\` (`seed_library.db`, `run_index.db`). Don't create sibling `.db` files; use `scripts/db_paths.py`.
- Run `python scripts/taxonomy_compat_check.py` before queueing or committing score changes.

## Checkpoint routing

Use [`Models/CHECKPOINT_MASTER.md`](../Models/CHECKPOINT_MASTER.md) as the unified ComfyUI entry point. The current NSFW selection and role summary are owned by [`FINDINGS_INDEX.md`](FINDINGS_INDEX.md#screening-triad); per-checkpoint recipes and grade lenses are linked from [`manual_analysis/cookbooks/checkpoints/INDEX.md`](manual_analysis/cookbooks/checkpoints/INDEX.md). Do not duplicate those routing lists here or use the Art mirror as NSFW policy.

## Known gotchas

- `validate_gold_seeds.py` is CRP-only.
- Overlay JSONs have no checkpoint field; routing is in `SKILL.md` and findings.
- Colombian plus genital vocabulary risks sex-act contamination; use the full negative prompt.
- `"hood"` near genital context renders a hooded garment; be careful with piercing tokens.
- PR23 side / rear / doggy views drift outdoors; add an outdoor negative.

### Pipeline reference media owner
- The 2026-10-13 migration record is historical: its 4,976 reference files are currently **unrecovered**. Treat the corresponding `reference_frames.db` and `scene_taxonomy.db` reference indexes as dead for operational use; preserve surviving rows as historical evidence and do not re-index or repoint them. See `D:\.000_AI_Studio_Lib\metadata\catalog\PIPELINE_REFERENCE_MEDIA_MIGRATION_2026-10-13.md` for the bounded search record. Do not recreate media under `agents/results/`.
