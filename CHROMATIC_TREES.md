# ChromaticTrees — 000 AI (workstation surface)

> **000 AI** (`D:\.000_AI`) is a **workstation surface** — the local AI asset store, ComfyUI runtime, models DB, and generation pipeline. It follows the CFS from `e:/.00_Chromatic_Systems/CHROMATIC_TREES.md` where applicable.

## 0. Parent Standard

**Parent standard ref:** `e:/.00_Chromatic_Systems/CHROMATIC_TREES.md`
**Governance hub:** `e:/.12_ComftyUI-Harness/comfyui-harness-workflows` (REPO-COMFY)

## 1. Root map (workstation surface — not full CFS)

This is a **workstation surface**, not a canonical git repo. Many directories are tool-owned or data-owned:

| Directory | Purpose |
|-----------|---------|
| `ComfyUI/` | ComfyUI install + output |
| `Models/` | Model storage (checkpoints, LoRAs, VAEs) |
| `scripts/` | Pipeline Python scripts (70+) |
| `.01_OUT/` | Organized output archive |
| `.01_Taxonomy/` | Visual taxonomy reference images |
| `comfyui_harness/` | MIGA closed-loop package |
| `AI_REVIEW_HUB/` | Image review scoring SQLite |
| `workflows/` | ComfyUI workflow files |
| `comfyui-exports/` | Per-character prompt exports |
| `training/` | LoRA/DreamBooth training data |
| `TTS/` | TTS audio assets |
| `backups/` | Dated DB and ComfyUI snapshots |
| `03_memory/` | Memory events |
| `scratch/` | Loose analysis, one-off exports |
| `logs/` | Session and execution logs |

## 2-3

Workstation surfaces use §1 semantics for file layout where we store registries. Tool-owned directories are exempt from numbering.

## 4-7

See parent standard for SoT map, learnings, precedence, and validation.