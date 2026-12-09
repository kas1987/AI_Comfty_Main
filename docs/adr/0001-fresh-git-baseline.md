# ADR 0001: Fresh git baseline (governance-only object store)

**Status:** Accepted  
**Date:** 2026-11-21

## Context

The prior `D:\.000_CUI` git object store grew to ~246 GB (unreachable Cline/checkpoint blobs) while tracking only a few dozen paths at HEAD. Continuing to prune or repack would not fix weak ignore rules or junction double-tracking.

## Decision

1. Delete `.git` and `git init` a new repository on `main`.
2. Enforce a strict root `.gitignore` (no weights, media, DBs, ComfyUI-Art, `.90_Pipeline` junction).
3. Add `.gitattributes`, `.githooks/`, and `docs/GIT.md` as the agent-readable contract.
4. Remain **LOCAL_ONLY** until a dedicated remote is chosen; harness product history stays on `REPO-COMFY`.

## Consequences

- No git history before 2026-11-21 in this repo.
- Agents must read `docs/GIT.md` before large `git add` operations.
- ComfyUI-Art history is unaffected (nested `.git`).