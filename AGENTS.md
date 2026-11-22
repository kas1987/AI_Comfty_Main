# D:\.000_AI — NSFW Generation Pipeline

## Portfolio Governance

| Field | Value |
|-------|-------|
| Surface ID | `SURFACE-000-AI` |
| Role | Runtime hub — ComfyUI runtime, models DB, generation pipeline |
| Parent epic | EPIC-COMFY-008 |
| Governance hub | `e:/.12_ComftyUI-Harness/comfyui-harness-workflows` (REPO-COMFY) |
| Bridge doc | `.agents/governance/portfolio-bridge.json` |
| Surface map | `PROJECT_INDEX.json` |

## ChromaticTrees Compliance

This surface follows `CHROMATIC_TREES.md` for workstation layout. Governance hub at REPO-COMFY.

Central AI asset store and generation pipeline. All ComfyUI models, scripts, and databases live here.

**ComfyUI landing page:** [`COMFYUI_HUB.md`](COMFYUI_HUB.md) — read first for runtime vs git harness roles.  
**Asset inventory:** [`TECH_ASSETS.md`](TECH_ASSETS.md) — measured 2026-11-22; folder-by-folder live/dead verdicts, hardlink-aware space accounting, retirement tiers.  
**This repo’s git plane:** [`docs/GIT.md`](docs/GIT.md) — governance-only; hooks at `.githooks/` (`core.hooksPath` set locally).  
**Harness workflow git (sibling):** `E:\.12_ComftyUI-Harness\comfyui-harness-workflows` (`REPO-COMFY`).

**Work recall (Screenpipe):** When resuming or explaining past work on this surface, use `.cursor/rules/screenpipe-recall.mdc` and `C:\Users\kas41\docs\SCREENPIPE_OPS.md` (capture must be on for *new* evidence).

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

## Key Scripts

- `audit_models.py` — model audit
- `export_db_snapshot.py` — DB snapshot export
- `check_paths.py` — tree drift check
- `dedup_slugs.py` — deduplication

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
