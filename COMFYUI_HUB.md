# ComfyUI Hub — D:\.000_AI

Landing page. Read this first; rules for working here are in [`AGENTS.md`](AGENTS.md).  
**Root layout:** numbered dirs (`.00_` … `.90_`), `ComfyUI-Art/`, `Models/`, `scripts/` — not loose `_tmp_` scripts ([`REPO_STATUS.md`](REPO_STATUS.md#rules)).  
Data ownership (PROFILE vs DBs vs Hub vs Vite Reviewer vs Comfy): [`.70_NSFW_Pipeline/DATA_RELIANCE.md`](.70_NSFW_Pipeline/DATA_RELIANCE.md).

## Start services (Matrix Seeding day)

> **NSFW Pipeline status:** its missing historical databases and performer indexes were retired on 2026-10-13; active operational schemas are rebuilt empty, and the recovered Fluid Acts and Scene Taxonomy stores are retained. See [`Pipeline database status`](.80_DBs/pipeline/README.md).

One click for the usual stack:

```text
.00_Starter_BATs\Start_Matrix_Stack.bat
```

That starts **Hub** (`:8791`), **ensures ComfyUI-Art** (`:8188`), opens **Runs** + **Reviewer**, and starts Vite Reviewer (`:5179`) only if `tools/matrix-reviewer/dist` is missing.

| Service | URL | Start alone | Role |
|---|---|---|---|
| **ComfyUI-Art** | `.00_Starter_BATs\Start_ComfyUI_Art.bat` → `:8188` | Canonical ComfyUI checkout used by production; Studio is an isolated profile of this same install |
| **LoRA Manager** | `.00_Starter_BATs\Start_Lora_Manager_Headless.bat` | Plugin on Art `:8188` when Art is up. Standalone manager `:8192` only when no plugin answers. Slug catalog for the router, LM Studio, and other local models: `GET http://127.0.0.1:8191/catalog.json` |
| **Matrix Seeding Hub** | http://127.0.0.1:8791 | `cd .70_NSFW_Pipeline && python scripts/matrix_seed_hub.py serve` | Cockpit: exercises, LoRAs, Runs composer, Ensure Comfy, `/media` |
| **Matrix Reviewer** | http://127.0.0.1:8791/reviewer/ | Hub serves `dist`; or `cd tools/matrix-reviewer && npm run dev` → `:5179` | Hero filmstrip + family×facet matrix (talks to Hub only) |
| **Kohya_ss** (char LoRA train) | http://127.0.0.1:7860 | `.00_Starter_BATs\Start_Kohya.bat` | Character LoRA training; datasets → `D:\.000_AI_LoRA_Lab\data\training\`; weights → `Models/loras/Krea2/characters/` — ops: [`../.000_AI_LoRA_Lab/docs/training/`](../.000_AI_LoRA_Lab/docs/training/) |

> **SDXL-era caveat (2026-11-22):** the character-LoRA caption method in
> `.70_NSFW_Pipeline/agents/research/2026-10-12-lora-caption-first-pass.md` was researched against
> **Pony / SDXL** bases, which are now purged. The `Krea2/characters/` shelf holds 84 weights
> (17.88 GB) but no local Krea-2 training run has been validated, so treat that note as
> historical until a Krea-2 pass is recorded.

Typical order if starting by hand: **Hub first** → click **Ensure Comfy** (or run the Art bat) → **Open Reviewer**. You do not need Vite when `npm run build` has been run once in `tools/matrix-reviewer`.

GameArt lane session (no Hub): just `.00_Starter_BATs\Start_ComfyUI_Art.bat`.

Phone or laptop on the same Tailscale account uses the tailnet URL, currently `https://kspc.tail88a74b.ts.net/`. ComfyUI stays on `127.0.0.1:8188`. The gallery opens from that page (Touch Tools → Image Browser). The LoRA library is `/loras`. Checkpoints are `/checkpoints`. `ensure_comfyui_art.py`, the sign-in task, and `Start_ComfyUI_Art.bat` call `Start_ComfyUI_Tailscale.ps1 -Headless` after Art is listening. `tailscale serve --bg` is the daemon; the Tailscale service keeps the publish. `Stop_ComfyUI_Art.ps1` resets it. If Tailscale is signed out, Art still starts and the skip is written to the headless log. Funnel stays off.

Headless, no browser: `.00_Starter_BATs\Start_ComfyUI_Art_Headless.bat`. Sign-in task `\ComfyUI-Art` calls `.00_Starter_BATs\Start_ComfyUI_Art_AtLogon.bat`, which waits, then uses that headless starter. The starter publishes the tailnet when Art is already up and when it has just started. The windowed `.00_Starter_BATs\Start_ComfyUI_Art.bat` still opens a browser when you run it yourself, and publishes from a side process once port 8188 answers. From WSL, run the Art venv Python on `.00_Starter_BATs\ensure_comfyui_art.py`. That script reads the Art bat, drops `--auto-launch`, probes `http://127.0.0.1:8188/system_stats`, and starts only when the port is down. WSL `curl` to `127.0.0.1:8188` does not reach the listener; use Windows Python. Log: `ComfyUI-Art\user\comfyui_art_headless.log`.

### Review a Hub run in ComfyUI

Hub and Manual tracks stay **separate** until you explicitly link them.

| Track | Where | Reload |
|---|---|---|
| **Hub** (automated) | `miga.db` + `media/.01_StudioShoot/exercises/<id>/` | Hub Runs → **Open OUT folder** / **Copy workflow path**; or Load `*.workflow.json` (API format) |
| **Manual** (your analysis) | [`.75_Manual_Analysis/`](.75_Manual_Analysis/README.md) (canonical home; compatibility link at `.70_NSFW_Pipeline/manual_analysis`) | Load Easy/Standard/Advanced from Comfy **Workflows → MatrixSeeding/** |

Export a Hub exercise into a review pack:

```text
cd .70_NSFW_Pipeline
python scripts/export_exercise_pack.py <exercise_id> --pack-id my_pack
```

Manual follow-up: `python scripts/manual_pack.py new --from-exercise <id> --tier standard` then `log` / `link`.

Example pack from the eth kneel beach e2e: `manual_analysis/packs/eth_kneel_beach_pendulous_2026-10-03/`.

## Runtimes

| Runtime | Start | Role |
|---|---|---|
| **ComfyUI-Art** | `.00_Starter_BATs\Start_ComfyUI_Art.bat` → `:8188` | Image session. Same checkout as Studio. Does not load voice, music, or lipsync packs |
| **ComfyUI Art Dev** | `.00_Starter_BATs\Start_ComfyUI_Art_Dev.bat` → `:8189` | Test session on the latest stable ComfyUI tag. Does not replace `:8188` |
| **ComfyUI Audio** | `.00_Starter_BATs\Start_ComfyUI_Audio.bat` → `:8187` | Voice, music, and lipsync on the production checkout. Output: `D:\.000_AI_Studio_Lib\media\.02_Audio`. Cookbooks: [`audio/VOICE.md`](.75_Manual_Analysis/cookbooks/audio/VOICE.md), [`audio/MUSIC.md`](.75_Manual_Analysis/cookbooks/audio/MUSIC.md), [`lipsync/RECIPE.md`](.75_Manual_Analysis/cookbooks/lipsync/RECIPE.md) |
| **Art Dev Audio** | `.00_Starter_BATs\Start_ComfyUI_Art_Dev_Audio.bat` → `:8186` | Same audio whitelist on the Art Dev worktree. Character voice process lives in [`audio/VOICE.md`](.75_Manual_Analysis/cookbooks/audio/VOICE.md). Output: `media\.02_Audio\<Name>\` |
| **Voice Vault** | `cd voice-vault && python -m voice_vault.api` (`127.0.0.1:8794`) and `cd voice-vault\web && npm run dev` → http://127.0.0.1:5180 | CPU clip ledger and register drift. Does not load Qwen or XTTS. DB: `.80_DBs/voice_vault.db` |

Stop Art before Audio, and Audio before Art. This 4070 runs one of them. Art Dev images (`:8189`) and Art Dev Audio (`:8186`) each count as a session: run one of Art, Art Dev, Audio, or Art Dev Audio.

**XTTS v2** is not a Comfy custom node. It lives in [`TTS/`](TTS/README.md) (`Start_XTTS.bat`, its own venv) and writes a WAV. Stop that server, then open the audio launcher and Load Audio into LatentSync.

**Image whitelist (2026-10-28):** `Start_ComfyUI_Art.bat` enables `--disable-all-custom-nodes` with an explicit list: ComfyUI-GGUF (molbal fork — loads Krea 2 / Klein GGUFs), ComfyUI-Pixaroma (EP38 automation nodes), ComfyUI-KJNodes (precautionary), StudioShoot (Krea 2 photoshoot prompts — 2 of its 6 files still cite a purged SDXL/Pony host and will not queue as-is), plus the prior image set. SesquiLSR (Krea 2 still upscale; Wan 2.1 latent layout only, not a video model). cg-use-everywhere and ComfyUI_essentials are on the list for the RLY August 2026 photorealism graph (`Anything Everywhere`, `ImageCASharpening+`). `ComfyMathExpression` and `RebatchImages` are ComfyUI core (v0.46.1) — no packs needed. Pixaroma EP38 workflows: `ComfyUI-Art/user/default/workflows/Pixaroma_Ep38/`. Studio Shoot workflows: `ComfyUI-Art/user/default/workflows/StudioShoot/`.

**Audio whitelist:** `Start_ComfyUI_Audio.bat` loads ComfyUI-Pixaroma (lyrics and caption nodes), ComfyUI-Qwen-TTS, ComfyUI-PixaromaAudioShims, ComfyUI-LatentSyncWrapper, and ComfyUI-DeepExtract. Stable Audio 3 and MiniMax Music 3 are core nodes, so they appear in this session without a pack name on the list. Hub **Ensure Comfy** still starts the image whitelist on `:8188` only.


Production code is one checkout: `ComfyUI-Art/` (branch `artwork`, currently v0.46.1). The Studio launcher is an isolated profile over this same checkout, not a second installation. Retired legacy workflows/settings lived in `archive/legacy_ComfyUI_salvage/` until it was purged on 2026-11-22. Its 50 workflow JSONs were hash-verified byte-identical to live copies under `user/default/workflows/_from_legacy/` first; inventory in `archive/retired_2026-11-22/`.

**Art Dev** is the exception, and it is not a production install. `Setup_ComfyUI_Art_Dev.ps1` adds a detached git worktree at `ComfyUI-Art-Dev/` on the newest `v*` release tag (v0.46.1 as of 2026-11-20). It keeps the Art image whitelist, junctions the unchanged packs and `models/` back to the production tree, and checks out fresh upstream tips for ComfyUI-Impact-Pack, ComfyUI-Impact-Subpack, and rgthree-comfy. The dev process enables `--use-ck-attention` (Comfy Kitchen INT8 attention). Its user profile turns Nodes 2.0 off. PyTorch stays on the production CUDA 13 build (`2.14.1+cu130`); Comfy’s own requirements pin the newer frontend, Kitchen, and aimdo. Outputs go to `media\.01_StudioShoot\ArtDev`. Hub **Ensure Comfy** still starts `:8188` only. Re-run the setup script to refresh the worktree and those three packs. SAM 2.1 weights (`ComfyUI-Art-Dev/sam2/`, 1.46 GB) were retired 2026-11-22: 0 of the 618 saved workflows referenced them and this worktree had no saved workflows of its own (inventory `archive/retired_2026-11-22/SAM2_WEIGHTS_2026-11-22.csv`). The setup script no longer appends a `sams:` path, and it already filtered the `sam2` requirement out of Impact-Pack's install.

Shared weights: `Models/` via `ComfyUI-Art/extra_model_paths.yaml`.  
Generated files, every type, stay under `D:\.000_AI_Studio_Lib\media`. Images from Art and the Hub go to `media\.01_StudioShoot` (prefixes `GameArt/` and `NSFW/`). Voice, music, lipsync, and XTTS WAVs go to `media\.02_Audio`. Studio capture on `:8190` goes to `media\.02_StudioOutbox`.

> **Migration note (2026-10-13, output retarget 2026-10-15, PNG wipe 2026-10-28):** no ComfyUI launcher writes to `.20_Matrix_Seeds/_OUT`. The PNGs in that folder were deleted 2026-10-28. Live images go to `D:\.000_AI_Studio_Lib\media\.01_StudioShoot`. Older archived media remains at `D:\.000_AI_Studio_Lib\media\archive\pipeline_migration_2026-10-13/`. Training data stays in the Lab (`D:\.000_AI_LoRA_Lab`). Canonical workflows are under `ComfyUI-Art/user/default/workflows/`.

**Face-swap (likeness transpose):** whitelist includes `comfyui-reactor-node` (Codeberg uncensored — GitHub ReActor is SFW-gated). Weights under `Models/insightface/` (+ junctions in `ComfyUI-Art/models/`). Node: `ReActorFaceSwap`.

**Atlas pack:** whitelist name `Atlas` (`custom_nodes/Atlas`). Face Lock Hold, Bust Lock Score, Cum Plate, Face Anthropometry, Identity Coherence, and the biometric auditor live there. Face Lock Hold scores buffalo_l cosine against a keeper folder or reference batch and restores the face only when a keeper matches the head angle. The report line uses the Atlas Face Lock gate.

## Curation Studio

Scaffold entrypoint: D:\.000_AI_Studio_Lib\README.md.

Use D:\.000_AI_Studio_Lib for isolated captures, review, curated media, seed matrices, and integration cataloging. Start its profile with `.00_Starter_BATs\Start_ComfyUI_Studio.bat`, which calls `D:\.000_AI_Studio_Lib\launchers\Start_ComfyUI_Studio.bat` (port 8190; output `media\.02_StudioOutbox`; custom nodes are StudioShoot, ComfyUI-GGUF, and LoRA Manager with the local dev skin). The Studio shares model weights and the ComfyUI-Art code checkout. Do not create a second ComfyUI checkout. See D:\.000_AI_Studio_Lib\docs\OPERATING_MODEL.md.

Production generation remains on ComfyUI-Art at port 8188. Images go to `D:\.000_AI_Studio_Lib\media\.01_StudioShoot`.

## Checkpoints across the unified ComfyUI pipeline

Start at [`Models/CHECKPOINT_MASTER.md`](Models/CHECKPOINT_MASTER.md) for the shared installed inventory and lane views. That file is inside the git-ignored `Models/` tree, so the **versioned** host table — every live weight, its quantisation, and the retired families — is [`MODEL_HOSTS.md`](MODEL_HOSTS.md); read that one when you need to name a checkpoint. `.70_NSFW_Pipeline` is the NSFW specialist sub-pipeline; mastering its most difficult workflows sets the overall capability bar. Keep evidence attributed to each lane and rubric.

## Test loop

```text
queue_{suite}_challenges.py  →  serve_scoreboard.py --suite {suite}
  →  python ComfyUI-Art/scripts/checkpoint_library.py all
```

Suites: `realism` | `semi` | `game`. Seed `42042`, 896×1152, challenges C01–C10. Scripts are in `ComfyUI-Art/scripts/`.

Checkpoint widget names use a single backslash, relative to `Models\diffusion_models\`:
`Krea-2\NSFW\GGUF\krea2Sickrealism_v40.gguf`.

Prompt wording experiments, held-out seed comparisons and the local review page: [Prompt benchmark](ComfyUI-Art/library/PROMPT_BENCHMARK.md).

## ProductionPasses (Txt2Img ↔ Img2Img hybrids)

Saved graphs for discovery → refine → detail → tile:

`ComfyUI-Art/user/default/workflows/ProductionPasses/` — see that folder’s [`README.md`](ComfyUI-Art/user/default/workflows/ProductionPasses/README.md).

Includes Hires latent refine, Face/Hand Detailer, ControlNet+Img2Img (Canny/OpenPose/Depth), and Ultimate SD Upscale tiles. Wan image-to-video is retired: [`Models/VIDEO.md`](Models/VIDEO.md).

## Other commands

| Need | Run |
|---|---|
| Refresh model inventory | `python Models/refresh_model_index.py` |
| Back up `models.db` | `backup_db.ps1` |

## NSFW specialist sub-pipeline

`.70_NSFW_Pipeline/` is the canonical home for dedicated NSFW workflow code, challenge tests, run tracking, scoring and archives within the unified ComfyUI program. Start at [`.70_NSFW_Pipeline/AGENTS.md`](.70_NSFW_Pipeline/AGENTS.md) and its [`CONTEXT.md`](.70_NSFW_Pipeline/CONTEXT.md). It shares the active runtime and model inventory while keeping specialist routing and evidence.

Weights for the NSFW lane live in shared `Models/`. Restart ComfyUI-Art after changing `extra_model_paths.yaml`; commands are in `.70_NSFW_Pipeline/README.md`.

## Governance

| Item | Path |
|---|---|
| Surface map | `PROJECT_INDEX.json` |
| Agent rules | `AGENTS.md` |
| Repo status | `REPO_STATUS.md` |
| Harness doctrine | `HARNESS_DOCTRINE.md` |
| Folder map | `CHROMATIC_TREES.md` |
| Governance hub | `E:\.12_ComftyUI-Harness\comfyui-harness-workflows` |


**Pipeline path:** `D:\.000_AI\.70_NSFW_Pipeline` is the only code home. Do not use `D:\.000_AI\NSFW_Pipeline`; that unnumbered junction was removed on 2026-10-24. The `.90_Pipeline` compatibility alias was **retired 2026-11-22**; `.70_NSFW_Pipeline` is the only name. Taxonomy and databases live at `.01_Taxonomy/` and `.80_DBs/pipeline/`.
