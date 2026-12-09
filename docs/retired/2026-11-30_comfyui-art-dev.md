# Retired: ComfyUI-Art-Dev worktree (`:8189` / `:8186`)

**Date:** 2026-11-30  
**Freed:** ~5.9 GB (mostly `.venv`; junctions did not duplicate production nodes)

## What was removed

- Git worktree `D:\.000_CUI\ComfyUI-Art-Dev` (detached ComfyUI tag test rig)
- Ports **8189** (Art Dev images) and **8186** (Art Dev audio)

## What remains

- **Production Art** `:8188` — unchanged
- **Production audio** `:8187` on `ComfyUI-Art` — use `Start_ComfyUI_Audio.bat`
- Recreate Dev only if needed: `.00_Starter_BATs\Setup_ComfyUI_Art_Dev.ps1`

## Teardown script

`scripts/teardown_comfy_art_dev.ps1` — removes junctions first, then `git worktree remove`.