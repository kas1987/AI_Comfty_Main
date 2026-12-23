# ADR 0041: Adult RLY bust lanes share one render kernel

- **Status:** Accepted
- **Implementation:** Done (all four runners use the shared render kernel)
- **Verified by:** CPU tests in `test_rly_bust_render_kernel.py`, `test_rly_bust_round2.py`, `test_rly_bust_angles.py`, and `test_rly_bust_side_series.py`; `python scripts/audit_generation_boundary.py --strict`; `python scripts/audit_adrs.py --strict`; `python scripts/rly_bust_round2.py status` with a before/after plan hash and modification-time check
- **Date:** 2026-12-22
- **Decision owners:** User (auto-accept recommended) + Agent
- **Supersedes:** None

## Context

Round 1 (`scripts/rly_bust_baseline.py`), Round 2 (`scripts/rly_bust_round2.py`),
the angle runner (`scripts/rly_bust_angles.py`, 38/38 stills rendered), and the
pure-side series runner (`scripts/rly_bust_side_series.py`, 57/57 stills
rendered) each duplicate the same convert / queue / wait / reuse / manifest
loop. All four cohorts are finished on disk (`review_status: unreviewed`);
unparking this ADR introduces no GPU spend and does not mutate any rendered
stills or canonical profiles. ADR 0004 keeps measurement math on `.101`.

Stage 2A review (2026-12-22) confirmed five concrete seams to close in the
extract:
- `post_prompt` hardcodes `client_id: "rly-bust-baseline"` for all lanes.
- Round 1 `render` skips the ADR 0039 router idle preflight.
- `check_comfy_idle` treats missing/null queue fields (e.g. `{}`) as idle.
- Reuse checks only `glob("*_*.png")` + `is_file()`, without `PIL.Image.verify()`.
- `status` subcommands rewrite `plan.json` instead of staying read-only.

## Decision

1. **One render kernel (`scripts/rly_bust_render_kernel.py`).** Owns
   `check_comfy_idle()`, `convert_rly_still_workflow()`, `patch_rly_still()`,
   and `render_still()` (returning a typed `StillResult`). Lane scripts keep
   recipe, `sanitize_appearance_clause`, subject/action strings, media root,
   reuse key, and manifest schema.
2. **Fail closed on preflight & queue shape.** Use the ADR 0039 router venv.
   Require both `queue_running` and `queue_pending` to be JSON arrays; missing,
   null, unreadable, or busy states stop immediately.
3. **Per-lane `client_id` & PNG verification.** Every lane passes its own
   `client_id`, and `render_still()` runs `PIL.Image.verify()` on both reused
   and newly written PNGs.
4. **Read-only `status` & no GPU in this landing.** Kernel and lane migrations
   are proven on CPU with fake HTTP/router adapters. `status` never writes files.

## Grilling Decisions (Auto-Accepted)

- **Decision owners:** User (auto-accept recommended) + Agent
- **Q1 — Unpark now:** Angle (38/38) and pure-side (57/57) runs are finished.
  *Decision:* Unpark and implement on CPU with fixtures. *Rejected:* leave parked.
- **Q2 — Strict queue array validation:** Reject `{}` or null queue fields.
  *Decision:* Require lists for both queue keys. *Rationale:* fail closed.
- **Q3 — `sanitize_appearance_clause` placement:** Keep in Round 2 (ADR 0034),
  outside the render kernel. *Rationale:* identity logic, not rendering.
- **Q4 — Wave ownership:** Wave 1 lands the kernel + tests disjoint from the
  four lane scripts; Wave 2 migrates all four runners serially.

## Consequences

- Eliminates four copies of the GPU queue/wait/reuse loop. Deepened in `docs/adr/0042-rly-bust-kernel-manifest-hardening-and-side-framing.md` to also own the checkpointed manifest loop (`run_manifest_lane()`), strict node/slot patching, `expected_size` reuse validation, and deletion of residual dead private-seam wrappers in `scripts/rly_bust_baseline.py`.
- Keeps ADR 0004 generation boundary clean and ADR 0039 fail-closed preflight
  enforced across Round 1 as well as later lanes.

## Validation

- `python -m pytest scripts/hub_tests/test_rly_bust_render_kernel.py`
- `python -m pytest scripts/hub_tests/test_rly_bust_round2.py scripts/hub_tests/test_rly_bust_angles.py scripts/hub_tests/test_rly_bust_side_series.py`
- `python scripts/audit_generation_boundary.py --strict`
- `python scripts/audit_adrs.py --strict`
