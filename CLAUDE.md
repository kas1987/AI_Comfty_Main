# D:\.000_AI — NSFW Generation Pipeline

Central AI asset store and generation pipeline. All ComfyUI models, scripts, and databases live here.

## Directory Map

Verified 2026-11-22 against the actual tree. There is no `ComfyUI/`, `workflows/`,
`scratch/`, `training/`, `comfyui-exports/`, or `.01_OUT/` at root — earlier revisions of this
file listed them and they do not exist.

| Directory | Purpose |
|---|---|
| `Models/` | Shared weight library, `is_default: true` in `extra_model_paths.yaml`. Hosts are `diffusion_models/` (Krea-2, Flux2-Klein, Z-Image) and `loras/Krea2/` |
| `ComfyUI-Art/` | **Canonical runtime** — live outputs, `user/default/workflows/`, and `library/` findings (checkpoints.json, loras.json) |
| `ComfyUI-Art-Dev/` | Second runtime, kept separate. Retirement still undecided |
| `.70_NSFW_Pipeline/` | NSFW sub-pipeline: 240 scripts, challenge matrices, cookbooks, harness |
| `.75_Manual_Analysis/` | Per-character cookbooks and analysis prose |
| `.01_Taxonomy/` | Canonical taxonomy JSON plus `contracts/` |
| `.80_DBs/` | Hub-level DBs: `run_index.db`, `seed_library.db`, `voice_vault.db` |
| `scripts/` | Repo-level utility scripts (29 top-level `.py`) — **not** the pipeline scripts |
| `voice-vault/` | Voice pipeline package (`voice_vault/`, tests, `stages/`) |
| `TTS/` | TTS assets, voices, venv |
| `.00_Starter_BATs/` | Start/stop launchers for each runtime |
| `09_REGISTRY/` | Asset-ingestion registry write root for `scripts/asset_*.py`. **Currently empty** — it expects `asset-root-contract.yaml`, which does not exist yet (open item; the scripts `mkdir` this folder then fail on the missing contract) |
| `archive/` | Git-ignored retirement/provenance home. Holds only `root_scratch_2026-11-22/`; the `retired_2026-11-22/` manifests cited elsewhere were **absent on 2026-11-22** — audit in [`docs/ARCHIVE_PROVENANCE.md`](docs/ARCHIVE_PROVENANCE.md) |
| `backups/` | Dated DB and ComfyUI snapshots |
| `docs/` | Git plane and ADRs |
| `HuggingFace/`, `LMStudio/`, `Ollama/` | Local inference runtime caches |
| `logs/` | Intentionally empty, git-ignored |

## Key Paths

| Resource | Path |
|---|---|
| Models DB | `D:\.000_AI\models.db` — backed up to `D:\.000_AI\backups\` on session end |
| Checkpoints | `D:\.000_AI\Models\checkpoints\` |
| LoRAs | `D:\.000_AI\Models\loras\` |
| Taxonomy DB | `D:\.04_Prism\taxonomy.db` |

## Critical Rules

### Checkpoint routing

`MODEL_HOSTS.md` is the tracked host table (weights, quantisations, counts) and is the versioned
answer; `Models/CHECKPOINT_MASTER.md` remains the deeper lane policy inside the git-ignored tree.

- **Live image host: Krea-2** — `Models\diffusion_models\Krea-2\NSFW\` and
  `Models\diffusion_models\Krea-2\Official\`, as GGUF / INT4 / NVFP4 (17 weights, 127.38 GB).
  LoRAs in `Models\loras\Krea2\` (155 weights, 36.86 GB, split `.01_NSFW` / `archetype` /
  `characters` / `style`).
- **Secondary realism: Z-Image Turbo** (`Models\diffusion_models\Z-Image\`, a single INT8 weight).
  Cross-checked against Krea as the other photo option; the Krea LoRA shelf does not apply to it.
- **Flux2-Klein 9B/4B** is the angle/pose model, not the photo pick.
- `Models\diffusion_models\Qwen-Image\` holds **zero** weights — a placeholder, not a lane.
- **SDXL / Pony / CyberRealistic: purged 2026-11-22.** PR23 (`ponyRealism_V23`), CRP
  (`CyberRealisticPony_V16`), BSY XL and BSY Pony no longer exist. The inventory was
  `archive\retired_2026-11-22\MANIFEST.csv`, but that manifest is absent on disk
  ([`docs/ARCHIVE_PROVENANCE.md`](docs/ARCHIVE_PROVENANCE.md)). Never reference them in a new workflow.
- SDXL is now a *reference* generation only — the 2026-08→10 community threads rank it
  behind Krea 2 and Z-Image for new photoreal work
  (`.70_NSFW_Pipeline/agents/research/2026-11-22-photoreal-nsfw-checkpoints.md`).

### ComfyUI path format
Use **single backslash** in weight paths: `Krea2\characters\<lora>.safetensors`
Double backslash causes HTTP 400 errors in ComfyUI API.

### Python scripts
- Always `Path(__file__).resolve().parent` — never hardcoded `Path("D:/...")`
- Cross-project paths: use `.anchor` to get drive root then reconstruct

### Versioning
Always `grep VERSION` before setting any version constant — version constants rotate all seeds.

## Known Gotchas

- `validate_gold_seeds.py` is **CRP-only**, and CRP was retired 2026-11-22 — it cannot validate
  anything against the current Krea-2 host
- Overlay JSONs have **no checkpoint field** — routing lives in SKILL.md and findings docs only
- `Colombian + genital vocab` = near-guaranteed sex act contamination; full NEG block required
- `"hood"` near genital context fires as hooded garment; use `VCH piercing, curved barbell piercing` only
- *(historical, kept for the lesson)* PR23 side/rear/doggy poses fired an outdoor prior — the
  NEG-token habit carries over to Krea-2, but PR23 itself is retired

## Key Scripts

Repo-level utilities live in `scripts/`; pipeline scripts live in `.70_NSFW_Pipeline/scripts/`.
The two trees are **not** mirrors — see "Known drift" below.

| Script | Location | Purpose |
|---|---|---|
| `audit_models.py` | `scripts/` | Model audit |
| `check_paths.py` | `scripts/` | Tree drift check |
| `dedup_slugs.py` / `deduplicate_slugs.py` | `scripts/` | Deduplication (two variants, both present) |
| `build_generation_db.py` | `.70_NSFW_Pipeline/scripts/` | DB construction |
| `ethnicity_sweep.py` | `.70_NSFW_Pipeline/scripts/` | Ethnicity batch sweep |
| `run_batch.py` | `.70_NSFW_Pipeline/scripts/` | Generic batch runner |
| `act_sweep.py` | both (forked) | Act/scene batch sweep |
| `sweep_batches.py` | `scripts/` | Sweep batch orchestration |

Retired one-off analyzers and queue experiments are kept under
`archive/legacy_pipeline_scripts_2026-10-19/`.


## Known drift (verified 2026-11-22)

- **Four pipeline scripts are forked** between `scripts/` and `.70_NSFW_Pipeline/scripts/`.
  `correlation_engine.py`, `feature_extractor.py`, `gen_insight_mcp.py`, `gen_intelligence_db.py`
  are byte-identical. `act_sweep.py`, `insight_daemon.py`, `pipeline.py`, `scorer.py` **differ**,
  and in every case the `.70_NSFW_Pipeline` copy is the newer one — it carries `sys.path`
  bootstrapping and drops the old dual-write into `miga.db run_scores`. Treat
  `.70_NSFW_Pipeline/scripts/` as authoritative and root `scripts/` as stale for those four.
- **Root `scripts/act_sweep.py` is not even importable.** It runs `import miga_client as miga`, but
  `miga_client.py` exists nowhere in the tree — only a stale `scripts/__pycache__/miga_client*.pyc`
  survives. The `.70_NSFW_Pipeline` copy carries no such import. Verified 2026-11-22; this is why 11
  harness tests fail when they import the root copy (quarantined in `ci/pytest_quarantine.txt`).
- **`review_hub_db` points at a directory that has never existed.** Both
  `scripts/pipeline_config.yaml` and `.70_NSFW_Pipeline/scripts/pipeline_config.yaml` set it to an
  `AI_REVIEW_HUB\db\image_review_scores.sqlite` path, but no `AI_REVIEW_HUB/` directory exists on
  either root and `db_paths.py` defines only the constant, with no `mkdir`. `sqlite3.connect()`
  creates the file but not its parent, so the first write fails. `FINDINGS_INDEX.md` already
  classes `AI_REVIEW_HUB/` as "LEGACY / IGNORE FOR PICKS", so the config is pointing at a
  deprecated home.
- **`export_db_snapshot.py` does not exist** anywhere in the tree, though older docs list it.
- **Wan scripts archived 2026-11-30.** `wan_enhanced_motion_batch.py` and `wan_output_monitor.py`
  moved to `archive/retired_2026-11-28_pre-krea2/wan-motion-batch/` (Wan weights retired 2026-10-28;
  `Models/CHECKPOINT_MASTER.md`).


## Knowledge gate (CI)

Tracked docs are validated, not merely trusted:

```bash
python scripts/check_knowledge.py   # JSON/YAML parse, relative links, host citations, retired tokens
python scripts/check_pytest.py      # harness suite, with a known-failure quarantine
```

CI runs both plus a tracked-bytes hygiene check — see [`docs/CI.md`](docs/CI.md). The host-citation
rule is the one that matters: any `Models\...` path in a routing document must be declared in
`MODEL_HOSTS.md`, so a stale checkpoint reference fails the build instead of a session.

## Beads Issue Tracker

This project uses **bd (beads)** for issue tracking. Run `bd prime` to see full workflow context and commands.

### Quick Reference

```bash
bd ready              # Find available work
bd show <id>          # View issue details
bd update <id> --claim  # Claim work
bd close <id>         # Complete work
```

### Rules

- Use `bd` for ALL task tracking — do NOT use TodoWrite, TaskCreate, or markdown TODO lists
- Run `bd prime` for detailed command reference and session close protocol
- Use `bd remember` for persistent knowledge — do NOT use MEMORY.md files

## Session Completion

**When ending a work session**, you MUST complete ALL steps below. Work is NOT complete until `git push` succeeds.

**MANDATORY WORKFLOW:**

1. **File issues for remaining work** - Create issues for anything that needs follow-up
2. **Run quality gates** (if code changed) - Tests, linters, builds
3. **Update issue status** - Close finished work, update in-progress items
4. **PUSH TO REMOTE** - This is MANDATORY:
   ```bash
   git pull --rebase
   bd dolt push
   git push
   git status  # MUST show "up to date with origin"
   ```
5. **Clean up** - Clear stashes, prune remote branches
6. **Verify** - All changes committed AND pushed
7. **Hand off** - Provide context for next session

**CRITICAL RULES:**
- Work is NOT complete until `git push` succeeds
- NEVER stop before pushing - that leaves work stranded locally
- NEVER say "ready to push when you are" - YOU must push
- If push fails, resolve and retry until it succeeds
<!-- END BEADS INTEGRATION -->
