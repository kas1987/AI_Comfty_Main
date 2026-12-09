# Hugging Face hub cache — `D:\.000_CUI\HuggingFace`

**Role:** `HF_HOME` and `HUGGINGFACE_HUB_CACHE` for this workstation. **Not** the image pipeline.
ComfyUI and matrix work load weights from [`Models/`](../MODEL_HOSTS.md) only.

| Keep | Drop / never re-fetch |
|------|------------------------|
| `HuggingFace/token` — HF auth (`hf auth whoami`) | Full **diffusers** copies of hosts already in `Models\` |
| Small auxiliary pulls (adetailer YOLO, whisper-small, ReActor dataset shards, …) when a tool has no `Models\` copy | **`krea/Krea-2-Raw`** (~58 GB HF duplicate of a lane you already own as GGUF/NVFP4) |

**Executed 2026-11-30:** removed `models--krea--Krea-2-Raw`. Cache **~7.4 GB** afterward (~58 GB reclaimed).

## Rules (agents and humans)

1. **Never** run `hf download`, `huggingface-cli download`, or `snapshot_download` for **`krea/Krea-2-Raw`** (or any full Krea-2 base you could put under `Models\diffusion_models\Krea-2\`).
2. **Never** add a second on-disk home for a live image host — if the weight belongs in production, put it under `Models\` with an entry in [`MODEL_HOSTS.md`](../MODEL_HOSTS.md).
3. **Prefer** `local_dir=` under `Models\...` when intentionally staging a new weight; use the hub cache only for small tooling pulls.
4. After pruning, verify: `hf cache scan` must **not** list `krea/Krea-2-Raw`.
5. CI / local gate: `python scripts/check_knowledge.py` fails if `HuggingFace/models--krea--Krea-2-Raw` reappears on disk.

## Auth

```powershell
hf auth whoami
# HF: D:\.000_CUI\HuggingFace\token
# Civitai: D:\.000_CUI\HuggingFace\civitai.token (+ civitai.token.alt)
# Refresh from Desktop Surf.xlsx: pwsh scripts/sync_surf_secrets.ps1
```

User-level env (Windows): `HF_TOKEN`, `HUGGINGFACE_HUB_TOKEN`, `CIVITAI_API_TOKEN`, `CIVITAI_API_TOKEN_ALT`, optional `DISCORD_BOT_TOKEN` — set by the same sync script.

VLM stack notes: [`Models/vision_language/VLM_STACK.md`](../Models/vision_language/VLM_STACK.md) (path is git-ignored; auth policy lives here).

## Maintenance

```powershell
hf cache scan
# optional: hf cache delete <repo_id>
```

Relocation target (optional): `D:\DevTools\Cache` + junction — see [`D_DRIVE_CLEANUP_BACKLOG.md`](D_DRIVE_CLEANUP_BACKLOG.md).

Full hub tree verdicts: [`FOLDER_HUB_AUDIT.md`](FOLDER_HUB_AUDIT.md).