# Tendre.ai drop + Discord access (2026-10-14)

## Discord from this agent

**This Cursor session has no Discord MCP.** Invite metadata is public; joining and reading channels is not.

Pinned invite: [discord.gg/2UgapN8BZ](https://discord.gg/2UgapN8BZ) (expires 2026-11-13). Resolves to **Civitai** guild `1037799583784370196` (~119k members, NSFW), landing forum **💎│ai-resources** (`1060063295001858068`). Inviter: Twist (`twist1987`). Permanent vanity: `discord.gg/civitai`. `discord.com/invite/tenderly` is a different company — ignore it.

**MCP wiring (2026-10-14):** user Cursor MCP file has `discord-mcp` (`@discord-mcp/cli@0.31.1`). Token via Windows env `DISCORD_TOKEN` only. Setup steps: `C:\Users\kas41\.cursor\discord-mcp-SETUP.md`. Bot still cannot join the official Civitai guild; invite it to a server you admin, or paste `ai-resources` threads here.

Civitai DMs on `kas418666491` are empty. I will not race DMs for free-license promos.

## What the Tendre post actually is

Public site: https://tendre.ai/ · docs: https://tendre.ai/en/docs · full spec: https://tendre.ai/llms-full.txt

Windows desktop app. Local **SDXL** image gen on NVIDIA (they say 8 GB min, 12 GB recommended). Packaged **ComfyUI under the hood**, GUI instead of the graph. Optional **cloud** video (LTX-2.5) on prepaid credits. Starter mode is cloud-only for machines without a GPU. One-time license for Pro extras (character consistency / credits); they also advertise a free trial.

They publish a **Pro MCP for agents** (docs index lists `MCP (agents) Pro`). Guessed URLs 404’d from here; it is behind their Pro docs, not something I can wire without your license key.

## Fit on this workstation

We already run **ComfyUI-Art** with Krea 2 GGUF, Klein 9B, Pony/IL/SDXL, Hub, and Lab Kohya. Tendre is a **second frontend + SDXL product**, not a Krea/Klein upgrade.

| Keep using | Tendre would add |
|---|---|
| ComfyUI-Art :8188, Hub, matrices | Packaged SDXL GUI, bundled workflows |
| Lab Kohya for char LoRA | In-app LoRA train (separate from Lab policy) |
| Local Krea/Klein GGUFs | Their own model bundle (~50 GB they advertise) — **do not dump into `Models/`** |

Recommend: trial **off** this git tree if you want to kick the tires. Do not point it at `D:\.000_AI\Models` until we confirm it will not rewrite extra_model_paths / whitelist. Do not replace ComfyUI-Art with it.

## If you want me connected later

Paste: Discord invite (tendre or your NSFW servers), whether a Discord MCP is OK, and/or a Tendre Pro MCP endpoint + key. Then I can watch drops without sitting in the client.
