# D:\.000_AI — NSFW Generation Pipeline

Central AI asset store and generation pipeline. All ComfyUI models, scripts, and databases live here.

## Directory Map

| Directory | Purpose |
|---|---|
| `Models/` | Canonical model storage (checkpoints, LoRAs, VAEs, etc.) — mapped via `ComfyUI/extra_model_paths.yaml` |
| `ComfyUI/` | ComfyUI install — output at `ComfyUI/output/`, inputs at `ComfyUI/input/` |
| `scripts/` | All pipeline Python scripts (70+ files) |
| `scratch/` | Loose analysis files, transcripts, one-off JSON exports |
| `workflows/` | ComfyUI workflow files (`text2img/`, `img2img/`, `upscale/`, `saved/`) |
| `comfyui-exports/` | Per-character ComfyUI prompt exports (`*.comfyui.prompt.json`) |
| `.01_OUT/` | Organized output archive (live output goes to `ComfyUI/output/`) |
| `backups/` | Dated DB and ComfyUI snapshots |
| `training/` | LoRA/DreamBooth training data |
| `TTS/` | TTS audio assets |

## Key Paths

| Resource | Path |
|---|---|
| Models DB | `D:\.000_AI\models.db` — backed up to `D:\.000_AI\backups\` on session end |
| Checkpoints | `D:\.000_AI\Models\checkpoints\` |
| LoRAs | `D:\.000_AI\Models\loras\` |
| Taxonomy DB | `D:\.04_Prism\taxonomy.db` |

## Critical Rules

### Checkpoint routing
- **PR23 (`ponyRealism_V23`) is the DEFAULT** for all archetypes — replaces Uber entirely
- **BSY XL** only for explicit F/G+ cup content; cannot produce D cup
- **CRP (`CyberRealisticPony_V16`)** for specific ethnicity/LoRA work
- **PMP** for MENA/Latin archetypes
- BSY Pony v60: RETIRED

### ComfyUI path format
Use **single backslash** in checkpoint names: `.01_Best\CyberRealisticPony_V16.0_FP16.safetensors`
Double backslash causes HTTP 400 errors in ComfyUI API.

### Python scripts
- Always `Path(__file__).resolve().parent` — never hardcoded `Path("D:/...")`
- Cross-project paths: use `.anchor` to get drive root then reconstruct

### Versioning
Always `grep VERSION` before setting any version constant — version constants rotate all seeds.

## Known Gotchas

- `validate_gold_seeds.py` is **CRP-only** — PMP archetypes need separate validation (hardcoded checkpoint in script)
- Overlay JSONs have **no checkpoint field** — routing lives in SKILL.md and findings docs only
- `Colombian + genital vocab` = near-guaranteed sex act contamination; full NEG block required
- `"hood"` near genital context fires as hooded garment; use `VCH piercing, curved barbell piercing` only
- PR23 side/rear/doggy poses fire outdoor prior — add outdoor NEG tokens explicitly

## Key Scripts (all in `scripts/`)

- `audit_models.py` — model audit
- `build_generation_db.py` — DB construction
- `ethnicity_sweep.py` — ethnicity batch sweep
- `act_sweep.py` — act/scene batch sweep
- `run_batch.py` — generic batch runner
- `sweep_batches.py` — sweep batch orchestration
- Retired one-off analyzers and queue experiments are kept outside the active script path under `archive/legacy_pipeline_scripts_2026-10-19/`.


<!-- BEGIN BEADS INTEGRATION v:1 profile:minimal hash:ca08a54f -->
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
