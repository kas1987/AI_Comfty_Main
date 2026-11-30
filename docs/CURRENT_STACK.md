# Current stack (Krea-2 era)

**As of 2026-11-30.** Anything pre–Krea-2 (SDXL, Pony, CyberRealistic, separate Vite run browsers, challenge-suite scoreboards) and the Matrix Seeding Hub browser (`:8791`) are retired under `archive/` (tracked index: [`docs/retired/`](retired/)).

## Production surfaces

| Surface | URL / start | Role |
|---------|-------------|------|
| **ComfyUI-Art** | `:8188` — `Start_ComfyUI_Art_Headless.bat` | Krea-2 / Klein / Chromatic graphs; output `D:\.000_AI_Studio_Lib\media\.01_StudioShoot` |
| **Atlas Viewer** | `:8000` — `D:\.101_Persona_Metadata_Atlas\viewer\api` uvicorn | Profile + gallery review |
| **Chromatic_Nodes** | Comfy pack on Art whitelist | `D:\.110_Chromatic_Nodes` compile/workflow lane |
| **Remote (tailnet)** | `Start_Remote_Review_Stack.ps1` | HTTPS Comfy; TCP Atlas |
| **Matrix pipeline (CLI)** | — | `run_focus_matrix.py`, `exercise_board.py` (`--miga` optional audit) |
| **Manual analysis (files)** | `.75_Manual_Analysis/` | Matrix grades + Krea cookbooks — [`MANUAL_ANALYSIS_RELIANCE.md`](MANUAL_ANALYSIS_RELIANCE.md) |
| **Krea LoRA train** | `:7860` — `Start_Kohya.bat` | `tools/kohya_ss` — datasets in LoRA Lab |
| **Char blend / yaml** | workflows | `tools/ai-toolkit` templates (capture via Comfy nodes) |

**Review workflow:** Atlas Viewer + manual packs; matrix queue via pipeline CLIs.

## Agent entrypoints

- Landing: [`COMFYUI_HUB.md`](../COMFYUI_HUB.md)
- Rules: [`AGENTS.md`](../AGENTS.md)
- Pipeline: [`.70_NSFW_Pipeline/AGENTS.md`](../.70_NSFW_Pipeline/AGENTS.md)
- Checkpoints: [`MODEL_HOSTS.md`](../MODEL_HOSTS.md) (Krea-2 hosts only)

## Archive index (do not resurrect in agents/docs)

| Archive | Retired |
|---------|---------|
| `archive/retired_2026-11-30_matrix-seeding-hub/` | Matrix Seeding Hub HTTP UI (`:8791`) |
| `archive/retired_2026-11-28_pre-krea2/pipeline-scripts-manifests/` | Pony/SDXL/IL `nsfw_*` JSON + queue scripts (Wave A) — [`docs/retired/2026-11-30_pre-krea-pipeline-manifests.md`](retired/2026-11-30_pre-krea-pipeline-manifests.md) |
| `archive/retired_2026-11-28_pre-krea2/pipeline-legacy-queues/` | Kay/matrix/checkpoint queue CLIs (Wave B) — [`2026-11-30_pipeline-legacy-queues.md`](retired/2026-11-30_pipeline-legacy-queues.md) |
| `archive/retired_2026-11-28_pre-krea2/pipeline-nsfw-challenges/` | Challenge queue + scoreboards — [`2026-11-30_pipeline-nsfw-challenges.md`](retired/2026-11-30_pipeline-nsfw-challenges.md) |
| `archive/retired_2026-11-28_pre-krea2/research-caches/` | Civitai lexicon JSON — [`2026-11-30_research-caches.md`](retired/2026-11-30_research-caches.md) |
| `archive/retired_2026-11-28_pre-krea2/semen-detector-lab/` | Classical semen detector training — [`2026-11-30_semen-detector-lab.md`](retired/2026-11-30_semen-detector-lab.md) |
| `archive/retired_2026-11-28_pre-krea2/pipeline-oneoff-scouts/`, `wan-motion-batch/` | Civitai T34 scouts, Wan motion — [`2026-11-30_oneoff-scouts-and-wan.md`](retired/2026-11-30_oneoff-scouts-and-wan.md) |
| `archive/retired_2026-11-28_pre-krea2/pipeline-matrix-score-imports/` | Board `SCORES.json` → Miga one-offs — [`2026-11-30_matrix-score-imports.md`](retired/2026-11-30_matrix-score-imports.md) |
| `archive/retired_2026-11-28_pre-krea2/pipeline-gen-intelligence/` | insight / correlation stack — [`2026-11-30_gen-intelligence-layer.md`](retired/2026-11-30_gen-intelligence-layer.md) |
| Policy | Optional miga audit — [`2026-11-30_miga-optional-audit.md`](retired/2026-11-30_miga-optional-audit.md) |
| Policy | Manual analysis surface — [`2026-11-30_manual-analysis-surface.md`](retired/2026-11-30_manual-analysis-surface.md) |
| `archive/retired_2026-11-28_matrix-reviewer/` | Vite Matrix Reviewer SPA |
| `archive/retired_2026-11-28_pre-krea2/` | prompt-scoring, PROMPT_TOOLS, pipeline NSFW challenge viewer, ComfyUI `queue_{realism,semi,game}` suites, root-tool orphans (comfy-chair, outsweeper, …) |
| `archive/retired_2026-11-22/` | SDXL/Pony weight purge manifest |
| *(purged from disk)* | `ComfyUI-Art-Dev/` — [`2026-11-30_comfyui-art-dev.md`](retired/2026-11-30_comfyui-art-dev.md) |
| *(purged from disk)* | `Models/_archive/` superseded encoders — [`2026-11-30_models-archive-purge.md`](retired/2026-11-30_models-archive-purge.md) |

**Still at `tools/` (live):** `kohya_ss`, `ai-toolkit`, `lora-dataset-studio`. Dev studio removed — [`2026-11-30_lora-dataset-studio-dev.md`](retired/2026-11-30_lora-dataset-studio-dev.md).

Optional disk: `ComfyUI-Art/.venv-prompt-scoring` — safe to delete if present; sidecar archived.

Do not resurrect Pony/SDXL paths in prompts, workflows, or agent docs.