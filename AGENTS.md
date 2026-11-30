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
**Model hosts:** [`MODEL_HOSTS.md`](MODEL_HOSTS.md) — the *tracked* Krea-2 host table (weights, quantisations, LoRA shelf, retired families).  
**This repo’s git plane:** [`docs/GIT.md`](docs/GIT.md) — governance-only; hooks at `.githooks/` (`core.hooksPath` set locally).  
**Knowledge gate:** [`docs/CI.md`](docs/CI.md) — `python scripts/check_knowledge.py` locally, GitHub Actions on push.  
**Repo consolidation:** skill `.agents/skills/repo-scaffold-dependency-evals/` — inventory, scaffold vs runtime, dependency evals, `docs/retired/` waves.  
**Harness workflow git (sibling):** `E:\.12_ComftyUI-Harness\comfyui-harness-workflows` (`REPO-COMFY`).  
**Cline (VS Code):** [`docs/CLINE_WIRING.md`](docs/CLINE_WIRING.md) — `.clinerules/`, `.cline/skills/` → `.agents/skills/`.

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

**Read `MODEL_HOSTS.md` before choosing a checkpoint.** It is the tracked host table: all 17 Krea-2
weights at their real paths, the LoRA shelf counts, and the retired families. Do not restate it here.

- **Live image host: Krea-2** — `Models\diffusion_models\Krea-2\NSFW\` and
  `Models\diffusion_models\Krea-2\Official\`, shipped as GGUF / INT4 / NVFP4. LoRAs:
  `Models\loras\Krea2\` (155 weights, 36.86 GB).
- **Secondary realism: Z-Image Turbo** (`Models\diffusion_models\Z-Image\`). **Angle / pose:**
  Flux2-Klein 9B + 4B. `Models\diffusion_models\Qwen-Image\` is an empty placeholder — zero weights.
- Deep lane policy stays in `Models/CHECKPOINT_MASTER.md`; `Models/PIPELINE_CHECKPOINTS.json` is a
  generated mirror of the Art library, never a source.
- **SDXL / Pony / CyberRealistic family: purged 2026-11-22.** All 244 files (39.03 GB) were deleted
  from `Models\` after a verified quarantine round-trip; inventory only at
  `archive\retired_2026-11-22\MANIFEST.csv`. **Never** reference `ponyRealism_V23`,
  `CyberRealisticPony_*`, `cyberrealisticXL_*`, BSY XL or BSY Pony — all are gone, not merely idle.
- LoRA discovery is dynamic (LoRA Manager), so a LoRA's absence from a saved workflow is
  **not** evidence that it is unused.

### ComfyUI path format
Use **single backslash** in weight paths: `Krea2\realism\<lora>.safetensors`
Double backslash causes HTTP 400 errors in ComfyUI API.

### Python scripts
- Always `Path(__file__).resolve().parent` — never hardcoded `Path("D:/...")`
- Cross-project paths: use `.anchor` to get drive root then reconstruct

### Versioning
Always `grep VERSION` before setting any version constant — version constants rotate all seeds.

## Known Gotchas

- `validate_gold_seeds.py` is **CRP-only**, and CRP was retired 2026-11-22 — it can no
  longer validate anything against the current Krea-2 host
- Overlay JSONs have **no checkpoint field** — routing lives in SKILL.md and findings docs only
- `Colombian + genital vocab` = near-guaranteed sex act contamination; full NEG block required
- `"hood"` near genital context fires as hooded garment; use `VCH piercing, curved barbell piercing` only
- *(historical, kept for the lesson)* PR23 side/rear/doggy poses fired an outdoor prior — the
  NEG-token habit carries over to Krea-2, but PR23 itself is retired

## Key Scripts

Repo-level utilities in `scripts/`; pipeline scripts in `.70_NSFW_Pipeline/scripts/`. These two
trees are not mirrors — four scripts are forked and the pipeline copy is newer (see `CLAUDE.md`
→ "Known drift").

- `audit_models.py` — model audit
- `check_paths.py` — tree drift check
- `dedup_slugs.py` / `deduplicate_slugs.py` — deduplication (two variants, both present)
- `export_db_snapshot.py` — **does not exist**; listed in older revisions only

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
