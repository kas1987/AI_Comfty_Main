# ADR 0034: RLY bust baseline Round 2 restores author appearance clause

- **Status:** Accepted
- **Implementation:** Rendered 41/41 identity-recovery stills (`scripts/rly_bust_round2.py`, `docs/rly/bust_round2/plan.json`); individual card `review_status` remains `unreviewed` until card-level sign-off
- **Verified by:** `python scripts/rly_bust_round2.py status`, `pytest scripts/hub_tests/test_rly_bust_round2.py`, `python scripts/audit_generation_boundary.py --strict`, `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-21 (accepted 2026-12-24)
- **Decision owners:** User (HITL sign-off 2026-12-24); proposed during overnight orchestration 2026-12-21/22
- **Supersedes:** None (extends `docs/adr/0032-rly-bust-baseline-ledger.md`)

## Context

Round 1 of the adult RLY bust baseline (`docs/rly/bust_baseline/`, batches
`batch_01`–`batch_08`, 78 active adult cards) used a shared Aspen lab prompt
with only `{trigger}` swapped and no author appearance clause. Measured
2026-12-21 across all 78 rendered stills:

- Size read: `78/78` `large` (`56 larger`, `18 held`, `4 null`).
- Hang read: `68 mild`, `10 loud`; IMF visible on all scored stills.
- Identity holds: **`37 yes` (47.4%)**, **`19 partial` (24.4%)**, **`22 no` (28.2%)**.

More than half the roster (`41/78`) drifted on hair color, eye color, skin
tone, or Civitai preview likeness when the prompt omitted the author-card
appearance clause.

## Decision

1. **Keep Round 1 immutable.** `docs/rly/bust_baseline/` and its SQLite
   projection stay frozen as the trigger-only baseline.
2. **Isolate identity recovery in Round 2.** `recipe_id:
   house_lean_front_identity_recovery_v2` keeps the exact same host
   (`gonzaLomoKrea2_v50_fp8`), seed (`104100`), cell (`lean:front`),
   sampler/steps/CFG, and house bust sentence, and changes **only one
   variable**: restoring the sanitized author-card `appearance_clause`
   (hair, eyes, skin, ethnicity/marks — with bust/body terms stripped).
3. **Trigger-only cards remain explicit.** Chelsea, Cora, and Raegan have
   no author VLM face pass; Round 2 marks `is_trigger_only: true` and does
   not invent appearance descriptors. A clause of `trigger {slug}` counts
   as trigger-only.
4. **No canon mutation.** Round 2 PNGs land in
   `D:\.121_Studio_Media\.01_StudioShoot\rly_bust_round2\` and stay
   `review_status: unreviewed` until morning HITL sign-off.

## Consequences

- Provides a clean A/B measure of whether restoring hair/eye/skin cues
  recovers the 41 drifted cards without sacrificing the natural hang.
- Leaves Atlas math ownership untouched (`docs/adr/0004-bust-gravity-boundary-for-the-generation-lane.md`).

## Validation

- `python scripts/rly_bust_round2.py status`
- `python -m pytest scripts/hub_tests/test_rly_bust_round2.py`
- `python scripts/audit_generation_boundary.py --strict`
- `python scripts/audit_adrs.py --strict`
- Morning human eye review comparing Round 1 vs Round 2 pairs.
