# ADR 0039: Canonical Chromatic Router venv and unattended GPU coexistence contract

- **Status:** Accepted
- **Implementation:** Done (`scripts/rly_bust_round2.py` fail-closed router preflight)
- **Verified by:** `E:\.000_Repos\Chromatic_Router\.venv\Scripts\python.exe -m chromatic_router status`, `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-21
- **Decision owners:** User (auto-accept recommended) + Agent
- **Supersedes:** None

## Context

On 2026-12-21, invoking `python -m chromatic_router status` with the
default system Python 3.11 failed (`No module named chromatic_router`).
Using the dedicated venv
`E:\.000_Repos\Chromatic_Router\.venv\Scripts\python.exe -m chromatic_router status`
succeeded and returned live JSON telemetry (`holder: "idle"`,
`art :8188 idle` at `8980 MiB`, RTX 4070 `9673 / 12282 MiB`, `Audio :8187`,
`LM Studio`, and `Ollama` all down).

For unattended overnight work involving two parallel teams (Team 1 visual /
bust alignment on ComfyUI-Art `:8188`; Team 2 voice foundation), scripts
need an unambiguous preflight check and yield rule.

## Decision

1. **Pin the router venv path.** Hub automation and docs invoke
   `E:\.000_Repos\Chromatic_Router\.venv\Scripts\python.exe -m chromatic_router status`
   rather than assuming system Python has the package installed.
2. **Preflight before queuing GPU work.** Batch runners (starting with
   `scripts/rly_bust_round2.py`) verify both ComfyUI-Art `:8188/queue`
   (`running == 0`, `pending == 0`) and router holder state (`idle`/`comfy`).
3. **One GPU owner per overnight window.** While Team 1 holds ComfyUI-Art
   `:8188`, secondary lanes (such as Team 2 voice foundation) stay strictly
   CPU-only and yield cleanly on persistent resource conflicts.
4. **Never auto-kill competing jobs.** If the router reports another active
   holder or a nonempty queue, stop and report rather than evicting it.

## Consequences

- Eliminates silent `No module named chromatic_router` blind spots.
- Prevents RTX 4070 (12 GB) OOM collisions between ComfyUI-Art and
  XTTS/MOSS/LatentSync queues.

## Grilling Decisions (Auto-Accepted)

- **Decision owners:** User (auto-accept recommended) + Agent
- **Q1 — Fail closed on router parse errors:** Yes. *Rationale:*
  `parse_skipped` currently lets a GPU queue continue without holder
  evidence. *Rejected:* keep the fail-open skip.

## Validation

- `E:\.000_Repos\Chromatic_Router\.venv\Scripts\python.exe -m chromatic_router status`
- `python scripts/audit_adrs.py --strict`
