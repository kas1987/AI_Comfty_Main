# ComfyUI Hub — D:\.000_CUI

Landing page for the `D:\.000_CUI` runtime hub. Read this first; rules for working here are in [`AGENTS.md`](AGENTS.md).  
**Root layout:** numbered dirs (`.00_` … `.80_DBs\audit_telemetry`), `ComfyUI-Art/`, `Models/`, `scripts/`, `TTS/`, `tools/` ([`REPO_STATUS.md`](REPO_STATUS.md#rules)).  
**Metadata lab split (2026-12-01):** Prompt/matrix analysis, taxonomy contracts, Voice Vault, and NSFW pipeline surfaces moved to `D:\.102_Chromatic_Tele` (`.01_Taxonomy/`, `.70_NSFW_Pipeline/`, `.75_Manual_Analysis/`, `.74_Voice_Vault/`, `.72_Lab_Scripts/`, lab `.80_DBs/`) — see [`docs/retired/2026-12-01_lab-split.md`](docs/retired/2026-12-01_lab-split.md). Data ownership: `D:\.102_Chromatic_Tele\.70_NSFW_Pipeline\DATA_RELIANCE.md`. **Krea-2 stack map:** [`docs/CURRENT_STACK.md`](docs/CURRENT_STACK.md).

## Start services (Comfy + review tools)

> **NSFW Pipeline status (2026-12-01):** The metadata lab (`.70_NSFW_Pipeline/`, `.75_Manual_Analysis/`, `.01_Taxonomy/`, `.74_Voice_Vault/`) now lives at `D:\.102_Chromatic_Tele`. `miga.db`, `run_index.db`, `seed_library.db`, and `gen_intelligence.db` were retired; surviving pipeline DBs live under `D:\.102_Chromatic_Tele\.80_DBs\pipeline\README.md`.

Windowed Art starts from the BAT below. The installed logon task `000_CUI_ArtHeadlessDaemon` also starts Art headless at sign-in (`Start_ComfyUI_Art_Headless.bat` / `Install_ComfyUI_Art_BootDaemon.ps1`).

```text
.00_Starter_BATs\Start_ComfyUI_Art.bat
```

Gallery/profile review uses **Atlas Viewer** (`:8000`). Former Matrix Seeding Hub (`:8791`) is retired (`D:\.102_Chromatic_Tele\docs\retired\2026-11-30_matrix-seeding-hub.md`; split record in [`docs/retired/2026-12-01_lab-split.md`](docs/retired/2026-12-01_lab-split.md)).

| Service | URL | Start alone | Role |
|---|---|---|---|
| **ComfyUI-Art** | `.00_Starter_BATs\Start_ComfyUI_Art.bat` → `:8188` | Canonical ComfyUI checkout used by production; Studio is an isolated profile of this same install |
| **LoRA Manager** | Studio profile `:8190` and standalone `.00_Starter_BATs\Start_LoraManager_Standalone.bat` → `:8192`. Art `:8188` does not load this pack. |
| **Atlas Viewer** | http://127.0.0.1:8000 | `D:\.101_Persona_Metadata_Atlas\viewer\api` — uvicorn | Profile + image review (tailnet: `Start_Remote_Review_Stack.ps1`) |
| **Atlas Calibration Review** | http://127.0.0.1:8765 | `D:\.101_Persona_Metadata_Atlas\.venv\Scripts\python.exe scripts\calibration_review_daemon.py start --slug lolly_gartner` | HITL plate / field-challenge / VLM queue. Loopback only. Stop with `calibration_review_daemon.py stop`. |
| **Kohya_ss** (char LoRA train) | http://127.0.0.1:7860 | `.00_Starter_BATs\Start_Kohya.bat` | Character LoRA training; datasets → `D:\.003_LoRA_Lab\data\training\`; weights → `Models/loras/Krea2/characters/` — ops: [LoRA Lab training guide](file:///D:/.003_LoRA_Lab/docs/training/README.md) |

> **SDXL-era caveat (2026-11-22):** the character-LoRA caption method in
> `D:\.102_Chromatic_Tele\.70_NSFW_Pipeline\agents\research\2026-10-12-lora-caption-first-pass.md` was researched against
> **Pony / SDXL** bases, which are now purged. The `Krea2/characters/` shelf holds 85 weights
> (17.89 GB) but no local Krea-2 training run has been validated, so treat that note as
> historical until a Krea-2 pass is recorded.

Typical order: start **Comfy** with `Start_ComfyUI_Art.bat`, then pipeline scripts (`run_focus_matrix.py`, `exercise_board.py`). Use **Atlas** for profile/gallery review.

GameArt lane session: just `.00_Starter_BATs\Start_ComfyUI_Art.bat`.

Phone or laptop on the same Tailscale account uses the tailnet URL, currently `https://kspc.tail88a74b.ts.net/` (**not** `http://<tailnet-ip>:8188` — Art stays on loopback). The gallery opens from that page (Touch Tools → Image Browser). The LoRA library is on Studio `:8190` or standalone `:8192`, not Art `/loras`. Checkpoints are `/checkpoints`. Tailnet publishing is separate from starting Art: start Art first, then `Start_Remote_Review_Stack.ps1` publishes it and Atlas Viewer, or run `Start_ComfyUI_Tailscale.ps1` after Art is listening. Optional: `Install_ComfyUI_Tailscale_OnLogon.ps1` republishes Serve after desktop logon. Laptop health check: `Check_Remote_Comfy_Access.ps1` (details: [`REMOTE_WORKSTATION_ACCESS.md`](REMOTE_WORKSTATION_ACCESS.md)). `tailscale serve --bg` maintains the publish through the Tailscale service; stopping a profile does not reset that publishing configuration. Funnel stays off.

`Start_ComfyUI_Art.bat` opens the UI in a browser. The shared lifecycle checks readiness and port availability and serializes local starts. Art, Audio, and Studio launchers set `CHROMATIC_ROUTER_DISABLED=1`, so a stopped Router on `:8795` does not block them. A responding incomplete server or an occupied port is left alone with status 2. A startup timeout or uncertain listener ownership leaves the Router hold in place for recovery.

### Review a lab run in ComfyUI

Automated runs (now in-memory / `ComfyUI-Art` artifacts; `miga.db` retired 2026-12-01) and Manual analysis stay **separate** until you explicitly link them.

| Track | Where | Reload |
|---|---|---|
| **Studio / Exercise** | `media/.01_StudioShoot/exercises/<id>/` | Atlas / OUT folder or Load `*.workflow.json` (API format) |
| **Manual** (your analysis, moved to lab) | `D:\.102_Chromatic_Tele\.75_Manual_Analysis\README.md` (`docs/MANUAL_ANALYSIS_RELIANCE.md` in `.102`) | `run_focus_matrix.py` in `D:\.102_Chromatic_Tele\.70_NSFW_Pipeline\`; Comfy UI templates under **Workflows → MatrixSeeding/** |

Export an exercise into a manual pack from `D:\.102_Chromatic_Tele\.70_NSFW_Pipeline\`:

```text
cd D:\.102_Chromatic_Tele\.70_NSFW_Pipeline
python scripts/export_exercise_pack.py <exercise_id> --pack-id my_pack
```

Manual follow-up: `python scripts/manual_pack.py new --from-exercise <id> --tier standard` then `log` / `link`.

## Runtimes

| Runtime | Start | Role |
|---|---|---|
| **ComfyUI-Art** | `.00_Starter_BATs\Start_ComfyUI_Art.bat` → `:8188` | Image session. Same checkout as Studio. Does not load voice, music, or lipsync packs |
| **ComfyUI Audio** | `.00_Starter_BATs\Start_ComfyUI_Audio.bat` → `:8187` | Voice, music, and lipsync on the production checkout. Output: `D:\.121_Studio_Media\.02_Audio`. Cookbooks moved to `D:\.102_Chromatic_Tele\.75_Manual_Analysis\cookbooks\{audio,lipsync}\` |
| **Voice Vault** | `cd D:\.102_Chromatic_Tele\.74_Voice_Vault && python -m voice_vault.api` (`127.0.0.1:8794`) and `cd D:\.102_Chromatic_Tele\.74_Voice_Vault\web && npm run dev` → http://127.0.0.1:5180 | CPU clip ledger and register drift. Does not load Qwen or XTTS. DB: `D:\.102_Chromatic_Tele\.80_DBs\voice_vault.db` |

Stop Art before Audio, and Audio before Art. This 4070 runs one ComfyUI session at a time (image `:8188` or audio `:8187`). **Art Dev (`:8189`/`:8186`) retired 2026-11-30** — [`docs/retired/2026-11-30_comfyui-art-dev.md`](docs/retired/2026-11-30_comfyui-art-dev.md).

MOSS **speech and VL** (TTS, Transcribe-Diarize) are a separate shelf from Krea 2 and untouched.
MOSS-Image is the live secondary image host. Comfy loader paths sit under `Models\diffusion_models\MOSS\`
(`INT\` for ConvRot INT8, `FP8 (native 4070)\` for the FP8 seat). Versioned inventory:
[`MODEL_HOSTS.md`](MODEL_HOSTS.md). Family notes: `Models\moss\MOSS_PLAYBOOK.md`.

**GPU turns (VLMs vs Comfy):** [Chromatic Router](E:/.000_Repos/Chromatic_Router/README.md) is the mutex. `python -m chromatic_router presence` is the always-on waiter (control port `:8795` only). `wait` blocks until `released`. `status` still reads `holder`: `comfy`, `lmstudio`, `ollama`, `mixed`, or `idle`. If `holder` is `lmstudio`, do not start Art or queue stills. If `holder` is `comfy`, do not load a VLM. Cutover in `docs/cutover.md` is **blocked** — do not `serve`, move ports, or `lms unload` to steal the card from a live VLM test. `doctor` staying red is expected until that cutover.

**XTTS v2** is not a Comfy custom node. It lives in [`TTS/`](TTS/README.md) (`Start_XTTS.bat`, its own venv) and writes a WAV. Stop that server, then open the audio launcher and Load Audio into LatentSync.

**Runtime profiles:** `scripts/comfyui/profiles.py` is the source for Art (`:8188`), Audio (`:8187`), and Studio (`:8190`) launch arguments, output/user roots, active custom-node allowlists, and required node/frontend checks. The three launchers call `scripts/comfyui/launch.py` in the foreground. Check a live profile without launching it: `python scripts/comfyui/launch.py art --check` (or `audio` / `studio`). Readiness means valid HTTP health and queue payloads and registration of the selected profile's required node types and browser extensions; it does not mean the GPU is safe for a new generation.

`chromatic_guard` is intentionally withheld from the Art allowlist. Its installed code currently fails closed, while older text here described it as warn-only. Do not enable it until those behaviors and the router admission policy are reconciled. The current pack lists and withheld state are defined in `profiles.py`.

Use `--stop` to request a guarded stop: it refuses if listener ownership or queue state is uncertain or if work is queued. A queue check cannot prevent a new submission between the check and termination. The Art stop wrapper accepts `-Profile audio` or `-Profile studio`. Tailnet publishing is an explicit separate action and does not start ComfyUI.

`ComfyMathExpression` and `RebatchImages` are ComfyUI core nodes — no packs needed. Pixaroma EP38 workflows (archived 2026-12-09, packs not installed): `ComfyUI-Art/user/default/workflows_archive_2026-12-09/dead_pile/workflows_cut/Pixaroma_Ep38/`. Studio Shoot workflows: `ComfyUI-Art/user/default/workflows/Studio/StudioShoot/`. Krea 2 LoRA weights: `Models/loras/Krea2/PLAYBOOK.md` (Lusty lock is 8 steps). Gonzales W4A8 stills are euler / simple / **12 steps** / CFG 1: `Models/loras/Krea2/GONZALES_PLAYBOOK.md` — but the `GonzalesKrea_V1w4a8-int8` weight is gone, and the 25 graphs that used it now load `gonzaLomoKrea2_v50_fp8`, a different checkpoint: re-check steps (`docs/WORKFLOW_LIBRARY.md`). Chromatic_Nodes render card: `D:\.110_Chromatic_Nodes\docs\PLAYBOOK.md`.

Stable Audio 3 and MiniMax Music 3 are core nodes, so they appear in the Audio profile without a pack name on the list. Audio is a separate window on `:8187`. Art stays on `:8188`.


Production code is one checkout: `ComfyUI-Art/` (branch `artwork`, currently v0.46.2). The Studio launcher is an isolated profile over this same checkout, not a second installation. Retired legacy workflows/settings lived in `archive/legacy_ComfyUI_salvage/` until it was purged on 2026-11-22. Its 50 workflow JSONs were hash-verified byte-identical to live copies under `user/default/workflows/_from_legacy/` first; inventory in `archive/retired_2026-11-22/`.

**Art Dev worktree removed 2026-11-30** (~5.9 GB). Teardown: `scripts/teardown_comfy_art_dev.ps1`; recreate: `Setup_ComfyUI_Art_Dev.ps1` if a tag-upgrade experiment is needed again.

Shared weights: `Models/` via `ComfyUI-Art/extra_model_paths.yaml`.  
Generated files, every type, stay under `D:\.121_Studio_Media`. `D:\.117_Studio_Lib\media` is a junction to that root, and `D:\.122_Studio_Lib\media` resolves the same way. Images from Art and the Hub go to `.01_StudioShoot` (prefixes `GameArt/` and `NSFW/`). Voice, music, lipsync, and XTTS WAVs go to `.02_Audio`. Studio capture on `:8190` goes to `.02_StudioOutbox`.

> **Migration note (2026-10-13, output retarget 2026-10-15, PNG wipe 2026-10-28):** no ComfyUI launcher writes to `.20_Matrix_Seeds/_OUT`. The PNGs in that folder were deleted 2026-10-28. Live images go to `D:\.121_Studio_Media\.01_StudioShoot`. Older archived media remains at `D:\.121_Studio_Media\archive\pipeline_migration_2026-10-13/`. Training data stays in the Lab (`D:\.003_LoRA_Lab`). Canonical workflows are under `ComfyUI-Art/user/default/workflows/`.

**Face-swap (likeness transpose):** whitelist includes `comfyui-reactor-node` (Codeberg uncensored — GitHub ReActor is SFW-gated). Weights under `Models/insightface/` (+ junctions in `ComfyUI-Art/models/`). Node: `ReActorFaceSwap`.

**Atlas pack:** whitelist name `Atlas` (`custom_nodes/Atlas`). Face Lock Hold, Bust Lock Score, Cum Plate, Face Anthropometry, Identity Coherence, and the biometric auditor live there. Face Lock Hold scores buffalo_l cosine against a keeper folder or reference batch and restores the face only when a keeper matches the head angle. The report line uses the Atlas Face Lock gate.

**Face weights & CPU/GPU routing:** [`docs/FACE_STACK.md`](docs/FACE_STACK.md) — `Models/insightface`, HyperSwap, BiSeNet, lab taxonomy scripts, and Krea-2 identity vs ONNX swap ladder.

## Curation Studio

Scaffold entrypoint: D:\.122_Studio_Lib\README.md.

Use D:\.122_Studio_Lib for isolated captures, review, curated media, seed matrices, and integration cataloging. Start its profile with `.00_Starter_BATs\Start_ComfyUI_Studio.bat`, which calls `D:\.122_Studio_Lib\launchers\Start_ComfyUI_Studio.bat` (port 8190; output `media\.02_StudioOutbox`). Its current pack list is in the runtime profile. The Studio shares model weights and the ComfyUI-Art code checkout. Do not create a second ComfyUI checkout. See D:\.122_Studio_Lib\docs\OPERATING_MODEL.md.

Production generation remains on ComfyUI-Art at port 8188. Images go to `D:\.121_Studio_Media\.01_StudioShoot`.

## Checkpoints across the unified ComfyUI pipeline

Start at [`Models/CHECKPOINT_MASTER.md`](Models/CHECKPOINT_MASTER.md) for the shared installed inventory and lane views. That file is inside the git-ignored `Models/` tree, so the **versioned** host table — every live weight, its quantisation, and the retired families — is [`MODEL_HOSTS.md`](MODEL_HOSTS.md); read that one when you need to name a checkpoint. The NSFW specialist sub-pipeline lives in the metadata lab (`D:\.102_Chromatic_Tele\.70_NSFW_Pipeline\`); mastering its most difficult workflows sets the overall capability bar. Keep evidence attributed to each lane and rubric.

## Test loop (Krea-2)

```text
benchmark_experiment.py  →  benchmark_assess.py  →  serve_scoreboard.py --experiment <name>
  →  python ComfyUI-Art/scripts/checkpoint_library.py all
```

Legacy `realism` | `semi` | `game` challenge suites are archived under `archive/retired_2026-11-28_pre-krea2/`.

Checkpoint widget names use a single backslash, relative to `Models\diffusion_models\`:
`Krea-2\NSFW\GGUF\krea2EditSNOFSMerge_v15-Q4_K_M.gguf`.

Prompt wording experiments: [Prompt benchmark](ComfyUI-Art/library/PROMPT_BENCHMARK.md).

## Workflow lanes (consolidated 2026-12-09)

Saved graphs live in four lanes under `ComfyUI-Art/user/default/workflows/`:
`Studio/` (production stills), `Bench/` (LoRA tests and comparisons), `Sliders/` (one slider per
graph), and `Reference/` (provenance only). Lane index:
`ComfyUI-Art/user/default/workflows/Reference/README.md`.

Audit before opening an old graph — a reorg makes every saved path wrong at once:

```text
python scripts/audit_workflows.py --root workflows
```

`STALE` means the weight exists under another shelf (`--fix` repairs it); `BROKEN` means the class
or the file is genuinely absent. Current repair queue: [`docs/WORKFLOW_LIBRARY.md`](docs/WORKFLOW_LIBRARY.md).

The pre-consolidation `ProductionPasses/` catalog (Hires latent refine, Face/Hand Detailer,
ControlNet+Img2Img, Ultimate SD Upscale tiles) and the `GameArt/` graph set were retired to
`user/default/workflows_archive_2026-12-09/dead_pile/`: they target purged SDXL bases and
document files that no longer exist. Wan image-to-video is retired: [`Models/VIDEO.md`](Models/VIDEO.md).

## Other commands

| Need | Run |
|---|---|
| Refresh model inventory | `python Models/refresh_model_index.py` |
| Audit ADR records (status, catalog, artifacts) | `python scripts/audit_adrs.py --strict` — index: [`docs/adr/README.md`](docs/adr/README.md) |
| Back up `models.db` | `backup_db.ps1` |
| HF hub cache policy / auth | [`docs/HF_CACHE.md`](docs/HF_CACHE.md) — keep `HuggingFace/token`; **never** cache `krea/Krea-2-Raw` |
| Folder live vs purge | [`docs/FOLDER_HUB_AUDIT.md`](docs/FOLDER_HUB_AUDIT.md) — all top-level runtime trees |
| Prune DB backups | `pwsh scripts/prune_backups.ps1` (keeps 2 newest + `lora-manager-ui`) |
| Hub junk + sizes | `pwsh scripts/prune_hub_caches.ps1` · `pwsh scripts/measure_hub_folders.ps1` — see [`docs/FOLDER_HUB_AUDIT.md`](docs/FOLDER_HUB_AUDIT.md) |
| **Weekly hub maint** | [`docs/WEEKLY_MAINTENANCE.md`](docs/WEEKLY_MAINTENANCE.md) — `scripts/weekly_hub_maintenance.ps1`; install via `.00_Starter_BATs/Install_Weekly_Hub_Maintenance.ps1` (task `000_AI_WeeklyHubMaintenance`) |

## NSFW specialist sub-pipeline (moved to metadata lab)

`D:\.102_Chromatic_Tele\.70_NSFW_Pipeline\` is the canonical home for dedicated NSFW workflow code, challenge tests, scoring, and archives. Start at `D:\.102_Chromatic_Tele\.70_NSFW_Pipeline\AGENTS.md` and `CONTEXT.md`. It shares the `D:\.000_CUI` ComfyUI-Art runtime and `Models/` inventory via `D:\.102_Chromatic_Tele\lab_paths.toml`.

Weights for all lanes live in shared `Models/`. Restart ComfyUI-Art after changing `extra_model_paths.yaml`.

## Governance

| Item | Path |
|---|---|
| Surface map | `PROJECT_INDEX.json` |
| Agent rules | `AGENTS.md` |
| Repo status | `REPO_STATUS.md` |
| Harness doctrine | `HARNESS_DOCTRINE.md` |
| Folder map | `CHROMATIC_TREES.md` |
| Agent automation (Art HTTP, printed CLIs) | [`docs/AGENT_SURFACE.md`](docs/AGENT_SURFACE.md) |
| ADRs (this hub) | [`docs/adr/README.md`](docs/adr/README.md) — bust-gravity generation lane: ADR 0002–0004 (math: `.101` ADR-0028–0034; calibration ledger: `.102` `.70_NSFW_Pipeline`) |
| Metadata lab repo | `D:\.102_Chromatic_Tele` ([`docs/retired/2026-12-01_lab-split.md`](docs/retired/2026-12-01_lab-split.md)) |
| Governance hub | **retired 2026-12-04** — no copy remains on D: or E: (verified 2026-12-09; the 2026-12-04 quarantine is gone) |


**Lab path:** `D:\.102_Chromatic_Tele\.70_NSFW_Pipeline` is the live code home as of 2026-12-01 (replacing the former `D:\.000_CUI\.70_NSFW_Pipeline` location; `NSFW_Pipeline` and `.90_Pipeline` were retired earlier). Hub rename aliases (`2026-12-01`): `D:\.000_CUI`, `D:\.003_LoRA_Lab` (hidden compat `D:\.003_LoRA_Lab`), `D:\.117_Studio_Lib` (hidden compat `D:\.122_Studio_Lib`). Taxonomy and surviving lab databases live at `D:\.102_Chromatic_Tele\.01_Taxonomy\` and `D:\.102_Chromatic_Tele\.80_DBs\`.
