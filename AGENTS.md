# D:\.000_CUI — ComfyUI & Model Runtime Hub

- **Surface:** `SURFACE-000-AI` (EPIC-COMFY-008). The former governance hub `E:\.12_ComftyUI-Harness\comfyui-harness-workflows` is **retired** — it does not exist, and neither does the quarantine it was moved to on 2026-12-04 (no copy remains on D: or E: as of 2026-12-09). This surface follows `CHROMATIC_TREES.md`.
- **Role:** Shared ComfyUI runtime (`ComfyUI-Art`), `Models/`, `models.db`, `TTS`, `HuggingFace/`, `tools/`, and `.80_DBs/audit_telemetry/`. Taxonomy, Voice Vault, and NSFW pipeline scripts moved to `D:\.102_Chromatic_Tele` on 2026-12-01 ([`docs/retired/2026-12-01_lab-split.md`](docs/retired/2026-12-01_lab-split.md)).

## Docs & Key Paths

- **Landing / Assets / Hosts:** [`COMFYUI_HUB.md`](COMFYUI_HUB.md) | [`TECH_ASSETS.md`](TECH_ASSETS.md) | [`MODEL_HOSTS.md`](MODEL_HOSTS.md) | [`docs/FACE_STACK.md`](docs/FACE_STACK.md) (face weights, CPU ingest, Atlas/ReActor)
- **RLY playbook:** [`docs/rly/PLAYBOOK.md`](docs/rly/PLAYBOOK.md) — cookbook for the 78 active adult Veil profiles, identity locks, prompt alignments, voice roster, HITL lived-in reviews, and the findings from the 2026-12-21 takeover. Host hang wording: [`docs/rly/host_bust_prompting.md`](docs/rly/host_bust_prompting.md). Atlas band/cup visual baselines: [`docs/rly/atlas_bust_references.md`](docs/rly/atlas_bust_references.md). HITL viewer: `apps/rly-hitl/` (`Start_RLY_HITL_Viewer.ps1`).
- **ADRs:** [`docs/adr/README.md`](docs/adr/README.md) — hub decisions (bust-gravity generation lane ADR 0002–0004; RLY identity locks ADR 0008–0009; RLY character profiles ADR 0010–0022; RLY Atlas audit ADR 0023; RLY psychometrics ADR 0025; RLY health ADR 0026; RLY national service ADR 0027; RLY HITL review ADR 0028; RLY HITL viewer ADR 0029; RLY prompt alignments ADR 0030); sibling measurement math (`D:\.101_Persona_Metadata_Atlas\docs\adr\`) and calibration ledger (`D:\.102_Chromatic_Tele\.70_NSFW_Pipeline\docs\adr\`) outrank this repo on their subjects; `python scripts/audit_adrs.py --strict`; run-spec gate `python scripts/calibration_run_spec.py validate`; identity-lock gate `python scripts/rly_identity_lock.py validate --all`; profile gate `python scripts/rly_character_profile.py validate --all`; prompt-alignment gate `python scripts/rly_prompt_alignment.py validate`; Atlas bust-ref gate `python scripts/rly_atlas_bust_refs.py validate`; RLY Atlas gate `python scripts/audit_rly_atlas.py --strict`; psychometric gate `python scripts/rly_psychometrics.py validate`; boundary gate `python scripts/audit_generation_boundary.py --strict`
- **HF Cache / Audit / Maintenance / CI:** [`docs/HF_CACHE.md`](docs/HF_CACHE.md) | [`docs/FOLDER_HUB_AUDIT.md`](docs/FOLDER_HUB_AUDIT.md) | [`docs/WEEKLY_MAINTENANCE.md`](docs/WEEKLY_MAINTENANCE.md) | [`docs/GIT.md`](docs/GIT.md) | [`docs/CI.md`](docs/CI.md)
- **Models weights audit:** [`docs/MODELS_STALE_AUDIT_2026-12-09.md`](docs/MODELS_STALE_AUDIT_2026-12-09.md) (findings F1–F10, three dedup traps) | [`docs/MODELS_CLEANUP_REPORT_2026-12-09T1835.md`](docs/MODELS_CLEANUP_REPORT_2026-12-09T1835.md) (run report + where the undo manifests are)
- **Paths:** `models.db` (`backups/`), `Models\checkpoints\`, `Models\loras\`, `D:\.04_Prism\taxonomy.db`, `HuggingFace\token`, `scripts/` (`audit_models.py`, `audit_adrs.py`, `audit_workflows.py`, `check_paths.py`, `check_knowledge.py`, `check_hygiene.py`, `check_pytest.py`).
- **Watermark catalog:** [`docs/WATERMARK_CATALOG.md`](docs/WATERMARK_CATALOG.md) — shared studio templates and `D:\.000_CUI\.80_DBs\watermarks\watermark_catalog.db`. Atlas CLI: `D:\.101_Persona_Metadata_Atlas\scripts\watermark_readiness.py catalog-publish|catalog-scan|catalog-consistency`.

## Critical Rules

- **HF Cache:** Never `hf download krea/Krea-2-Raw`; production Krea-2 weights stay in `Models\diffusion_models\Krea-2\`.
- **Checkpoints (`MODEL_HOSTS.md`):** Read `MODEL_HOSTS.md` before picking a checkpoint. Live: **Krea-2** (`Models\diffusion_models\Krea-2\` per `MODEL_HOSTS.md`; LoRAs in `Models\loras\Krea2\`), **MOSS-Image** (`Models\diffusion_models\MOSS\` — INT8 at `MOSS\INT\`, FP8 at `MOSS\FP8 (native 4070)\`; LoRAs in `Models\loras\MOSS\`), plus **Music** (`minimax-music3`) and **Voice/TTS** (`TTS/`, `moss-tts`, `qwen-tts`, `kokoro`, `rvc`, `seed-vc`). **Flux2-Klein, Z-Image, Qwen-Image, and SDXL / Pony / CyberRealistic (CRP)** are retired/absent (`archive\retired_2026-11-22\MANIFEST.csv`) — never reference `ponyRealism_V23`, `CyberRealisticPony_*`, `cyberrealisticXL_*`, BSY XL/Pony, or `validate_gold_seeds.py` (CRP-only). MOSS-TTS/Transcribe are a separate speech lane and stay. LoRA discovery is dynamic via LoRA Manager. **Aux weights retired 2026-12-09:** SDXL dual-CLIP (`Models\clip\`), `stable_audio_3_medium`, the xinsir SDXL ControlNet, and the standalone `audio8` TTS checkout — all verified unreferenced by every live graph, provenance in `Models\_archive\2026-12-09_retired_weights_aux\MANIFEST.md`. `checkpoints`, `clip` and `controlnet` are empty by design; never re-seed them with SDXL.
- **ComfyUI Paths & Python:** Single backslashes in weight paths (`Krea2\style\<lora>.safetensors`; double backslash = HTTP 400). Use `Path(__file__).resolve().parent` (never hardcoded `Path("D:/...")`). Always `grep VERSION` before setting version constants (rotates seeds).
- **Prompting Gotchas:** Overlay JSONs have no checkpoint field. Avoid `Colombian + genital vocab` without full NEG block; use `VCH piercing, curved barbell piercing` instead of `"hood"`.

## Weekly Maintenance & Session End

- **Weekly task (`000_AI_WeeklyHubMaintenance`, Sun 03:00):** `powershell -ExecutionPolicy Bypass -File .00_Starter_BATs\Install_Weekly_Hub_Maintenance.ps1` (do not fold weight deletes into it; fix any banned HF cache or `check_knowledge` failures in-session).
- **Session End (when tracked files change):** run `python scripts/check_knowledge.py` → commit → `git pull --rebase` + `git push` → run `backup_db.ps1` if DBs changed.


## Cross-Repo & D:\ Stack Contract

- **Master Matrix:** [`D:\.000_Studio_Brain\10-Repos\Cross_Repo_Contracts.md`](file:///D:/.000_Studio_Brain/10-Repos/Cross_Repo_Contracts.md) (Tier 1 repo code/ADRs win on conflict; mark stale notes `status: stale`).
- **D:\ Stack & Mutex:** [`C:\Users\kas41\docs\D_STACK_AGENT_SURFACE.md`](file:///C:/Users/kas41/docs/D_STACK_AGENT_SURFACE.md) — run `python -m chromatic_router status` before ComfyUI (`:8188`), LM Studio, or Ollama workloads.
- **Parallel Agents:** Main checkout = Cursor; parallel/headless work = sibling `.wt/<repo>/<name>` worktree; handoffs → `D:\.000_Studio_Brain\00-Inbox\`.
- **This Repo's Boundary:** Owns ComfyUI-Art (`:8188`), `Models/`, and `models.db`; `:8791` hub is retired; taxonomy & pipeline DBs live in `D:\.102_Chromatic_Tele`.
