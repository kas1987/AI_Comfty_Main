# ComfyUI Hub — D:\.000_CUI

Landing page for the `D:\.000_CUI` runtime hub (compat junction `D:\.000_AI`). Read this first; rules for working here are in [`AGENTS.md`](AGENTS.md).  
**Root layout:** numbered dirs (`.00_` … `.80_DBs\audit_telemetry`), `ComfyUI-Art/`, `Models/`, `scripts/`, `TTS/`, `tools/` ([`REPO_STATUS.md`](REPO_STATUS.md#rules)).  
**Metadata lab split (2026-12-01):** Prompt/matrix analysis, taxonomy contracts, Voice Vault, and NSFW pipeline surfaces moved to `D:\.102_Chromatic_Tele` (`.01_Taxonomy/`, `.70_NSFW_Pipeline/`, `.75_Manual_Analysis/`, `.74_Voice_Vault/`, `.72_Lab_Scripts/`, lab `.80_DBs/`) — see [`docs/retired/2026-12-01_lab-split.md`](docs/retired/2026-12-01_lab-split.md). Data ownership: `D:\.102_Chromatic_Tele\.70_NSFW_Pipeline\DATA_RELIANCE.md`. **Krea-2 stack map:** [`docs/CURRENT_STACK.md`](docs/CURRENT_STACK.md).

## Start services (Comfy + review tools)

> **NSFW Pipeline status (2026-12-01):** The metadata lab (`.70_NSFW_Pipeline/`, `.75_Manual_Analysis/`, `.01_Taxonomy/`, `.74_Voice_Vault/`) now lives at `D:\.102_Chromatic_Tele`. `miga.db`, `run_index.db`, `seed_library.db`, and `gen_intelligence.db` were retired; surviving pipeline DBs live under `D:\.102_Chromatic_Tele\.80_DBs\pipeline\README.md`.

One click for Comfy + browser (matrix work is CLI-only since Hub retirement):

```text
.00_Starter_BATs\Start_Matrix_Stack.bat
```

That **ensures ComfyUI-Art** (`:8188`) and opens the UI. Gallery/profile review uses **Atlas Viewer** (`:8000`). Former Matrix Seeding Hub (`:8791`) is retired (`D:\.102_Chromatic_Tele\docs\retired\2026-11-30_matrix-seeding-hub.md`; split record in [`docs/retired/2026-12-01_lab-split.md`](docs/retired/2026-12-01_lab-split.md)).

| Service | URL | Start alone | Role |
|---|---|---|---|
| **ComfyUI-Art** | `.00_Starter_BATs\Start_ComfyUI_Art.bat` → `:8188` | Canonical ComfyUI checkout used by production; Studio is an isolated profile of this same install |
| **LoRA Manager** | `.00_Starter_BATs\Start_Lora_Manager_Headless.bat` | Plugin on Art `:8188` when Art is up. Standalone manager `:8192` only when no plugin answers. Slug catalog for the router, LM Studio, and other local models: `GET http://127.0.0.1:8191/catalog.json` |
| **Atlas Viewer** | http://127.0.0.1:8000 | `D:\.101_Persona_Metadata_Atlas\viewer\api` — uvicorn | Profile + image review (tailnet: `Start_Remote_Review_Stack.ps1`) |
| **Kohya_ss** (char LoRA train) | http://127.0.0.1:7860 | `.00_Starter_BATs\Start_Kohya.bat` | Character LoRA training; datasets → `D:\.003_LoRA_Lab\data\training\`; weights → `Models/loras/Krea2/characters/` — ops: [`../.003_LoRA_Lab/docs/training/`](../.003_LoRA_Lab/docs/training/) |

> **SDXL-era caveat (2026-11-22):** the character-LoRA caption method in
> `D:\.102_Chromatic_Tele\.70_NSFW_Pipeline\agents\research\2026-10-12-lora-caption-first-pass.md` was researched against
> **Pony / SDXL** bases, which are now purged. The `Krea2/characters/` shelf holds 88 weights
> (18.32 GB) but no local Krea-2 training run has been validated, so treat that note as
> historical until a Krea-2 pass is recorded.

Typical order if starting by hand: **Comfy** (`ensure_comfyui_art.py` or the Art bat) → pipeline scripts (`run_focus_matrix.py`, `exercise_board.py`). Use **Atlas** for profile/gallery review.

GameArt lane session: just `.00_Starter_BATs\Start_ComfyUI_Art.bat`.

Phone or laptop on the same Tailscale account uses the tailnet URL, currently `https://kspc.tail88a74b.ts.net/`. ComfyUI stays on `127.0.0.1:8188`. The gallery opens from that page (Touch Tools → Image Browser). The LoRA library is `/loras`. Checkpoints are `/checkpoints`. `ensure_comfyui_art.py`, the sign-in task, and `Start_ComfyUI_Art.bat` call `Start_ComfyUI_Tailscale.ps1 -Headless` after Art is listening. `tailscale serve --bg` is the daemon; the Tailscale service keeps the publish. `Stop_ComfyUI_Art.ps1` resets it. If Tailscale is signed out, Art still starts and the skip is written to the headless log. Funnel stays off.

Headless, no browser: `.00_Starter_BATs\Start_ComfyUI_Art_Headless.bat`. Sign-in task `\ComfyUI-Art` calls `.00_Starter_BATs\Start_ComfyUI_Art_AtLogon.bat`, which waits, then uses that headless starter. The starter publishes the tailnet when Art is already up and when it has just started. The windowed `.00_Starter_BATs\Start_ComfyUI_Art.bat` still opens a browser when you run it yourself, and publishes from a side process once port 8188 answers. From WSL, run the Art venv Python on `.00_Starter_BATs\ensure_comfyui_art.py`. That script reads the Art bat, drops `--auto-launch`, probes `http://127.0.0.1:8188/system_stats`, and starts only when the port is down. WSL `curl` to `127.0.0.1:8188` does not reach the listener; use Windows Python. Log: `ComfyUI-Art\user\comfyui_art_headless.log`.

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
| **ComfyUI Audio** | `.00_Starter_BATs\Start_ComfyUI_Audio.bat` → `:8187` | Voice, music, and lipsync on the production checkout. Output: `D:\.117_Studio_Lib\media\.02_Audio`. Cookbooks moved to `D:\.102_Chromatic_Tele\.75_Manual_Analysis\cookbooks\{audio,lipsync}\` |
| **Voice Vault** | `cd D:\.102_Chromatic_Tele\.74_Voice_Vault && python -m voice_vault.api` (`127.0.0.1:8794`) and `cd D:\.102_Chromatic_Tele\.74_Voice_Vault\web && npm run dev` → http://127.0.0.1:5180 | CPU clip ledger and register drift. Does not load Qwen or XTTS. DB: `D:\.102_Chromatic_Tele\.80_DBs\voice_vault.db` |

Stop Art before Audio, and Audio before Art. This 4070 runs one ComfyUI session at a time (image `:8188` or audio `:8187`). **Art Dev (`:8189`/`:8186`) retired 2026-11-30** — [`docs/retired/2026-11-30_comfyui-art-dev.md`](docs/retired/2026-11-30_comfyui-art-dev.md).

MOSS (speech, VL, and the image model) is a separate shelf from Krea 2. Findings and what is already on disk: `Models\moss\MOSS_PLAYBOOK.md`.

**GPU turns (VLMs vs Comfy):** [Chromatic Router](E:/.000_Repos/Chromatic_Router/README.md) is the mutex. `python -m chromatic_router presence` is the always-on waiter (control port `:8795` only). `wait` blocks until `released`. `status` still reads `holder`: `comfy`, `lmstudio`, `ollama`, `mixed`, or `idle`. If `holder` is `lmstudio`, do not start Art or queue stills. If `holder` is `comfy`, do not load a VLM. Cutover in `docs/cutover.md` is **blocked** — do not `serve`, move ports, or `lms unload` to steal the card from a live VLM test. `doctor` staying red is expected until that cutover.

**XTTS v2** is not a Comfy custom node. It lives in [`TTS/`](TTS/README.md) (`Start_XTTS.bat`, its own venv) and writes a WAV. Stop that server, then open the audio launcher and Load Audio into LatentSync.

**Image whitelist (2026-11-22):** `Start_ComfyUI_Art.bat` enables `--disable-all-custom-nodes` with an explicit list: ComfyUI-GGUF (molbal fork — loads Krea 2 / Klein GGUFs), ComfyUI-Pixaroma (EP38 automation nodes), StudioShoot (Krea 2 & Klein photoshoot prompts), ComfyUI-Lora-Manager + lora-manager-ui-dev, comfyui-image-browser, rgthree-comfy, cg-use-everywhere and ComfyUI_essentials (for the RLY August 2026 photorealism graph: `Anything Everywhere`, `ImageCASharpening+`), ComfyUI-Impact-Pack + ComfyUI-Impact-Subpack (`FaceDetailer` + Ultralytics), ComfyUI_UltimateSDUpscale, comfyui-reactor-node, Atlas (`FaceLockHold`, `BustLockScore`, `CumPlate`, anthropometric & biometric auditors), SesquiLSR (Krea 2 / Klein latent upscale), and chromatic_guard (GPU-fight warning; warn-only until Chromatic cutover). Duplicate/unused packs (`comfyui-gguf-loader`, `efficiency-nodes-comfyui`, `civitai-comfy-nodes`, `ComfyUI-outputlists-combiner`, `ComfyUI-Inspire-Pack`, `ComfyUI-KJNodes`) were removed on 2026-11-22. `ComfyMathExpression` and `RebatchImages` are ComfyUI core (v0.46.1) — no packs needed. Pixaroma EP38 workflows: `ComfyUI-Art/user/default/workflows/Pixaroma_Ep38/`. Studio Shoot workflows: `ComfyUI-Art/user/default/workflows/StudioShoot/`. Krea 2 LoRA weights: `Models/loras/Krea2/PLAYBOOK.md` (Lusty lock is 8 steps). Gonzales W4A8 stills are euler / simple / **12 steps** / CFG 1: `Models/loras/Krea2/GONZALES_PLAYBOOK.md`. Chromatic_Nodes render card: `D:\.110_Chromatic_Nodes\docs\PLAYBOOK.md`.

**Audio whitelist:** `Start_ComfyUI_Audio.bat` loads ComfyUI-Pixaroma (lyrics and caption nodes), ComfyUI-Qwen-TTS, ComfyUI-PixaromaAudioShims, ComfyUI-LatentSyncWrapper, and ComfyUI-DeepExtract. Stable Audio 3 and MiniMax Music 3 are core nodes, so they appear in this session without a pack name on the list. Hub **Ensure Comfy** still starts the image whitelist on `:8188` only.


Production code is one checkout: `ComfyUI-Art/` (branch `artwork`, currently v0.46.2). The Studio launcher is an isolated profile over this same checkout, not a second installation. Retired legacy workflows/settings lived in `archive/legacy_ComfyUI_salvage/` until it was purged on 2026-11-22. Its 50 workflow JSONs were hash-verified byte-identical to live copies under `user/default/workflows/_from_legacy/` first; inventory in `archive/retired_2026-11-22/`.

**Art Dev worktree removed 2026-11-30** (~5.9 GB). Teardown: `scripts/teardown_comfy_art_dev.ps1`; recreate: `Setup_ComfyUI_Art_Dev.ps1` if a tag-upgrade experiment is needed again.

Shared weights: `Models/` via `ComfyUI-Art/extra_model_paths.yaml`.  
Generated files, every type, stay under `D:\.117_Studio_Lib\media` (compat junction `D:\.000_AI_Studio_Lib`). Images from Art and the Hub go to `media\.01_StudioShoot` (prefixes `GameArt/` and `NSFW/`). Voice, music, lipsync, and XTTS WAVs go to `media\.02_Audio`. Studio capture on `:8190` goes to `media\.02_StudioOutbox`.

> **Migration note (2026-10-13, output retarget 2026-10-15, PNG wipe 2026-10-28):** no ComfyUI launcher writes to `.20_Matrix_Seeds/_OUT`. The PNGs in that folder were deleted 2026-10-28. Live images go to `D:\.117_Studio_Lib\media\.01_StudioShoot`. Older archived media remains at `D:\.117_Studio_Lib\media\archive\pipeline_migration_2026-10-13/`. Training data stays in the Lab (`D:\.003_LoRA_Lab`). Canonical workflows are under `ComfyUI-Art/user/default/workflows/`.

**Face-swap (likeness transpose):** whitelist includes `comfyui-reactor-node` (Codeberg uncensored — GitHub ReActor is SFW-gated). Weights under `Models/insightface/` (+ junctions in `ComfyUI-Art/models/`). Node: `ReActorFaceSwap`.

**Atlas pack:** whitelist name `Atlas` (`custom_nodes/Atlas`). Face Lock Hold, Bust Lock Score, Cum Plate, Face Anthropometry, Identity Coherence, and the biometric auditor live there. Face Lock Hold scores buffalo_l cosine against a keeper folder or reference batch and restores the face only when a keeper matches the head angle. The report line uses the Atlas Face Lock gate.

## Curation Studio

Scaffold entrypoint: D:\.117_Studio_Lib\README.md.

Use D:\.117_Studio_Lib for isolated captures, review, curated media, seed matrices, and integration cataloging. Start its profile with `.00_Starter_BATs\Start_ComfyUI_Studio.bat`, which calls `D:\.117_Studio_Lib\launchers\Start_ComfyUI_Studio.bat` (port 8190; output `media\.02_StudioOutbox`; custom nodes are StudioShoot, ComfyUI-GGUF, and LoRA Manager with the local dev skin). The Studio shares model weights and the ComfyUI-Art code checkout. Do not create a second ComfyUI checkout. See D:\.117_Studio_Lib\docs\OPERATING_MODEL.md.

Production generation remains on ComfyUI-Art at port 8188. Images go to `D:\.117_Studio_Lib\media\.01_StudioShoot`.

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

## ProductionPasses (Txt2Img ↔ Img2Img hybrids)

Saved graphs for discovery → refine → detail → tile:

`ComfyUI-Art/user/default/workflows/ProductionPasses/` — see that folder’s [`README.md`](ComfyUI-Art/user/default/workflows/ProductionPasses/README.md).

Includes Hires latent refine, Face/Hand Detailer, ControlNet+Img2Img (Canny/OpenPose/Depth), and Ultimate SD Upscale tiles. Wan image-to-video is retired: [`Models/VIDEO.md`](Models/VIDEO.md).

## Other commands

| Need | Run |
|---|---|
| Refresh model inventory | `python Models/refresh_model_index.py` |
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
| Metadata lab repo | `D:\.102_Chromatic_Tele` ([`docs/retired/2026-12-01_lab-split.md`](docs/retired/2026-12-01_lab-split.md)) |
| Governance hub | `E:\.12_ComftyUI-Harness\comfyui-harness-workflows` |


**Lab path:** `D:\.102_Chromatic_Tele\.70_NSFW_Pipeline` is the live code home as of 2026-12-01 (replacing the former `D:\.000_AI\.70_NSFW_Pipeline` location; `NSFW_Pipeline` and `.90_Pipeline` were retired earlier). Hub rename aliases (`2026-12-01`): `D:\.000_CUI` (compat `D:\.000_AI`), `D:\.003_LoRA_Lab` (hidden compat `D:\.000_AI_LoRA_Lab`), `D:\.117_Studio_Lib` (hidden compat `D:\.000_AI_Studio_Lib`). Taxonomy and surviving lab databases live at `D:\.102_Chromatic_Tele\.01_Taxonomy\` and `D:\.102_Chromatic_Tele\.80_DBs\`.
