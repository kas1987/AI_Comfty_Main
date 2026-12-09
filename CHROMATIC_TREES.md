# ChromaticTrees — 000 AI (workstation surface)

> **000 AI** (`D:\.000_CUI`) is a **workstation surface** — the local AI asset store, ComfyUI runtime, models DB, and generation pipeline. It follows the CFS from `e:/.00_Chromatic_Systems/CHROMATIC_TREES.md` where applicable.

## 0. Parent Standard

**Parent standard ref:** `e:/.00_Chromatic_Systems/CHROMATIC_TREES.md`
**Governance hub:** **retired 2026-12-04** — `e:/.12_ComftyUI-Harness/comfyui-harness-workflows` does not exist, and the quarantine it was moved to is gone as well: no `_quarantine_*` tree remains on D: or E: (verified 2026-12-09). `REPO-COMFY` has no local copy.

## 1. Root map (workstation surface — not full CFS)

This is a **workstation surface**, not a canonical git repo. Many directories are tool-owned or data-owned:

| Directory | Purpose |
|-----------|---------|
| `ComfyUI-Art/` | Canonical ComfyUI runtime + output |
| `Models/` | Model storage (checkpoints, LoRAs, VAEs) |
| `scripts/` | Runtime-hub maintenance & verification scripts |
| `.80_DBs/audit_telemetry/` | Hub audit telemetry SQLite store |
| `LMStudio/`, `Ollama/`, `HuggingFace/` | Local inference caches & HF auth token |
| `TTS/` | TTS audio assets |
| `tools/` | Training tools (`kohya_ss`, `ai-toolkit`, `lora-dataset-studio`) |
| `backups/` | Dated runtime DB and ComfyUI snapshots |
| `logs/` | Session and weekly maintenance logs |

> Metadata-lab surfaces (`.01_Taxonomy/`, `.70_NSFW_Pipeline/`, `.75_Manual_Analysis/`, `.74_Voice_Vault/`, `.72_Lab_Scripts/`, lab `.80_DBs/`) moved on 2026-12-01 to `D:\.102_Chromatic_Tele`.

## 2-3

Workstation surfaces use §1 semantics for file layout where we store registries. Tool-owned directories are exempt from numbering.

## 4-7

See parent standard for SoT map, learnings, precedence, and validation.