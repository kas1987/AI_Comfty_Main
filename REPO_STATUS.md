# Repo Status — AI Asset Store

| Field | Value |
|-------|-------|
| **Status** | `ACTIVE` / **PUBLISHED** |
| **Registry ID** | `REPO-AI-ASSETS` |
| **Role** | Canonical ComfyUI-Art runtime, shared Models, GameArt library (not a git product repo) |
| **Local path** | `d:/.000_AI` |
| **Updated** | 2026-11-22 |
| **Git** | Local `main`; the remote track is `origin/chore/governance-baseline` (not `main`) — fast-forward only — see [`docs/GIT.md`](docs/GIT.md), ADR [`docs/adr/0001-fresh-git-baseline.md`](docs/adr/0001-fresh-git-baseline.md) |
| **Remote** | `https://github.com/kas1987/AI_Comfty_Main.git` |

## Rules

1. Git tracks governance and scripts only — no model weight commits (`docs/GIT.md` + `.githooks/pre-commit`).
2. **Active Art:** `Start_ComfyUI_Art.bat` / `ComfyUI-Art` — live outputs under `D:\.000_AI_Studio_Lib\media\.01_StudioShoot`; `.20_Matrix_Seeds/_OUT/` is historical.
3. Checkpoint roles/scores: `ComfyUI-Art/library/` + `Models/PIPELINE_CHECKPOINTS.json`.
4. Buried pipeline / archives: `.70_NSFW_Pipeline/` (rules in its `AGENTS.md`) — never copy into harness git repos.
5. March Models quarantine/allowlist meta: `Models/_archive_meta/` — not active policy.
6. **Root files only:** hub docs (`COMFYUI_HUB.md`, `AGENTS.md`, …), `models.db`, `backup_db.ps1`, workspace JSON. No `_tmp_*.py` (see `archive/root_scratch_2026-11-21/`).

## Verification

```bash
# Art library + Models mirror
python D:/.000_AI/ComfyUI-Art/scripts/checkpoint_library.py query --status active
python D:/.000_AI/Models/refresh_model_index.py

# Portfolio audit (when on harness machine)
cd e:/.10_AI-project-management-harness/ai-project-management-harness
python scripts/validate_asset_heavy_audit.py
```
