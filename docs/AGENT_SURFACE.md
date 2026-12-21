# Agent surface — D:\.000_CUI

Agents that **automate** Art, Hub, LM Studio, or local CLIs on this drive.  
**Landing** for runtimes and ports: [`COMFYUI_HUB.md`](../COMFYUI_HUB.md). **Policies** (checkpoints, mutex, gotchas): [`AGENTS.md`](../AGENTS.md).

## Steps

1. **Land** — Read `COMFYUI_HUB.md` when the task names a service, port, or `.00_Starter_BATs` launcher.  
   **Done when:** you can state which process owns which port.

2. **Mutex** — From any drive: `python -m chromatic_router status`; read `holder` before starting Art or loading a VLM.  
   **Done when:** `holder` is compatible with the action (no Art while `lmstudio`, no VLM load while `comfy`).

   **Ollama (2026-12-19, Atlas ADR-0022):** target client ≥ `0.40.24` (deployed `0.40.24` on 2026-12-19 with User env vars below and winget blocking pin). Set on Ollama startup: `OLLAMA_KV_CACHE_DISK_TTL=12h`, `OLLAMA_KV_CACHE_DISK_SIZE=4GB`. Use **either** Ollama **or** LM Studio for a VLM job after mutex check.

3. **Checkpoints** — Read `MODEL_HOSTS.md` before choosing weights; scoring lanes live under `ComfyUI-Art/library/` + `Models/PIPELINE_CHECKPOINTS.json` (generated).  
   **Done when:** chosen host is Krea-2-era and not a purged SDXL/Pony name.

4. **Automate HTTP** — Stock **Art** only at `http://127.0.0.1:8188`. Prefer the **printed** Comfy CLI (below) or existing pipeline scripts; do not treat Freefield as part of this stack.  
   **Done when:** calls target Art paths that return 200 on loopback, or you document Art is down.

5. **Close** — If `models.db` or `.80_DBs/audit_telemetry/*.db` changed, run `backup_db.ps1` (lab DBs moved to `D:\.102_Chromatic_Tele\scripts\backup_lab_dbs.ps1`).  
   **Done when:** backup ran or you record “no DB writes.”

6. **Weekly hub** — On the owning workstation, expect task `000_AI_WeeklyHubMaintenance` (see [`WEEKLY_MAINTENANCE.md`](WEEKLY_MAINTENANCE.md)). Agents: after large deletes or cache work, spot-check `logs/weekly_hub_maintenance.log`; register the task if missing.

## Reference

### Art HTTP (promoted)

| Path | Use |
|------|-----|
| `GET /queue` | pending / running |
| `GET /prompt` | execution status |
| `GET /history` | finished runs |
| `GET /system_stats` | health probe |
| `POST /prompt` | queue workflow (API JSON) |

Weight paths inside JSON: **single backslash** (`Krea2\…`); double backslash → HTTP 400.

### Printed CLIs (operator repo)

Maintained at `E:\.000_Repos\.90_Repo_Maint` (`PRESS_LIBRARY` → `press\library`).

| Service | Invoke | Notes |
|---------|--------|--------|
| Comfy Art | `.\scripts\Invoke-PrintedCli.ps1 comfy …` | Ships as `comfyui-local\comfyui-local.exe`; legacy Bearer env `COMFYUI_LOCAL_BEARER_AUTH=local` only |
| LM Studio | `.\scripts\Invoke-PrintedCli.ps1 lmstudio …` | `:1234` per `press/RUNS.md` |

Canonical Comfy OpenAPI for **future** regen: `config\comfyui-art.openapi.yaml` in that repo — **not** `D:\.105_External_Apps\freefield-comfy\`.

Runbook: `press/RUNS.md`, `docs/PRINTING_PRESS.md`.

### Pipeline (moved to metadata lab; no `:8791` Hub)

| Surface | Role | Code home |
|---------|------|-----------|
| `:8188` | ComfyUI-Art HTTP | `ComfyUI-Art/` |
| — | Matrix / exercises (CLI) | `D:\.102_Chromatic_Tele\.70_NSFW_Pipeline\scripts\run_focus_matrix.py`, `exercise_board.py` |

Matrix Seeding Hub browser retired 2026-11-30 (`D:\.102_Chromatic_Tele\docs\retired\2026-11-30_matrix-seeding-hub.md`); lab split recorded in [`docs/retired/2026-12-01_lab-split.md`](retired/2026-12-01_lab-split.md).

NSFW automation & metadata lab depth: `D:\.102_Chromatic_Tele\AGENTS.md` and `D:\.102_Chromatic_Tele\.70_NSFW_Pipeline\AGENTS.md`.

### Primary harness (Cursor / T3 Code)

| Branch | Reach |
|--------|--------|
| Generation / models / Art | Open `D:\.000_CUI` |
| Task playbooks | `.agents/skills/` (load `SKILL.md` for the task) |
| Printed CLI maintenance | Open `E:\.000_Repos\.90_Repo_Maint` |
| Work recall | git log, project docs, chat history (Screenpipe removed 2026-12-04) |
| Global rule | `~/.cursor/rules/d-stack-agent-surface.mdc` |

### D:\ siblings (pointer only)

| Label | Path | `AGENTS.md` |
|-------|------|-------------|
| Metadata lab / NSFW pipeline | `D:\.102_Chromatic_Tele` | yes |
| LoRA Lab | `D:\.003_LoRA_Lab` (compat junction `.000_AI_LoRA_Lab` retired 2026-12-09) | yes |
| Studio Lib | `D:\.122_Studio_Lib` (legacy docs may say `D:\.117_Studio_Lib`; compat junction `.000_AI_Studio_Lib` retired 2026-12-09) | yes |
| Atlas profiles | `D:\.101_Persona_Metadata_Atlas` | yes |
| Watermark catalog | `D:\.000_CUI\.80_DBs\watermarks\` | [`docs/WATERMARK_CATALOG.md`](WATERMARK_CATALOG.md) |
| Chromatic nodes | `D:\.110_Chromatic_Nodes` | yes |
| Reference studio | `D:\.115_Chromatic_Reference_Studio` | yes |
| GPU router | `E:\.000_Repos\Chromatic_Router` | yes |
| Printed CLIs | `E:\.000_Repos\.90_Repo_Maint` | `docs/D_AGENT_BRIDGE.md` |
| Plex runtime | `E:\.50_PlexPipe` | yes (code: `.t3\projects\plexpipe`) |
| Comfy harness (retired 2026-12-04) | **gone** — no copy on D: or E: (verified 2026-12-09) | no |

### All tools (user scope)

Canonical bridge: `C:/Users/kas41/docs/D_STACK_AGENT_SURFACE.md`

| Tool | Home file |
|------|-----------|
| Cursor | `~/.cursor/rules/d-stack-agent-surface.mdc` |
| Codex | `~/.codex/AGENTS.md` |
| Gemini | `~/.gemini/GEMINI.md` |
| Cline (optional) | Same spine as Cursor — [`.clinerules/00-repo-spine.md`](../.clinerules/00-repo-spine.md), skills [`.agents/skills/`](../.agents/skills/). Map: [`CLINE_WIRING.md`](CLINE_WIRING.md) |
| Adapters | `~/AGENTS.md`, `~/.claude/CLAUDE.md` |