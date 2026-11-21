# Voice Vault

CPU ledger for character voice clips. It measures a file and records register drift. It does not load Qwen3-TTS or XTTS.

The database is `D:\.000_AI\.80_DBs\voice_vault.db` (`VOICE_VAULT_DB` in `.70_NSFW_Pipeline/scripts/db_paths.py`).

Audio the API will read:

- `voice-vault/stages/audio_candidates/<slug>/` — drop folder
- `D:\.000_AI_Studio_Lib\media\.02_Audio` — accepted refs from the voice cookbook
- `TTS/voices` — XTTS reference clips

## Setup

```text
cd voice-vault
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
```

Optional, same venv, after the base install. The ledger still saves a clip when these are missing.

- openSMILE eGeMAPS (88-d vector): `pip install -e ".[smile]"`. A missing SMILE binary leaves the formant columns empty.
- dataspeech (`rate_apply`, `snr_apply`, `squim_apply`): install that repo on `PYTHONPATH`. `snr_apply` and `squim_apply` move weights onto CUDA when a GPU is present, so this app calls them only when CUDA is absent. Speaking rate still runs on CPU when the clip has a transcript.

## Use

```text
.venv\Scripts\python -m voice_vault.extract --slug kira
.venv\Scripts\python -m voice_vault.api
```

The API listens on `127.0.0.1:8794`.

```text
cd web
npm install
npm run dev
```

The viewer is `http://127.0.0.1:5180`. It proxies `/api` to the ledger. `P` toggles the stored pitch contour. Assigning a register flags median F0 outside that register's band.

A clip is still accepted by ear before a Qwen `.qvp` pack is saved. Start XTTS or the Comfy audio session yourself, in their own processes.

```text
.venv\Scripts\python -m pytest
```
