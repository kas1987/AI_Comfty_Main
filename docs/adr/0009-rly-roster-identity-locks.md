# ADR 0009: RLY roster identity locks reuse the Aspen schema

- **Status:** Accepted
- **Implementation:** Done (`scripts/rly_identity_lock.py`, `docs/rly/*_identity_lock.json`, `docs/rly/roster_index.json`)
- **Verified by:** `python scripts/rly_identity_lock.py validate --all`, `pytest scripts/hub_tests/test_rly_identity_lock.py`, `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-21
- **Decision owners:** User + Agent
- **Supersedes:** None

## Context

ADR 0008 locked Aspen only and left a later roster atlas able to reuse
`rly.identity_lock.v1`. Measured 2026-12-21 on
`Models\loras\Krea2\characters\RLY_Thot`: 82 character folders. 51 cards have
author plates, at least one trusted face frame, appearance, face shape, body
classes, series, SHA-256, and a live LoRA file. 31 cards are blocked, mostly
for a missing body field or zero trusted frames.

Some cards list only the VLM-inspected author subset in
`physical.provenance.author_frames`. Trusted frames from `eye_metrics.json`
can sit outside that subset. Disk `author/*.jpg` is the plate set.

## Decision

1. **This hub owns a tracked identity lock for every lock-ready RLY slug.**
   Files live at `docs/rly/{slug}_identity_lock.json`. The roster index is
   `docs/rly/roster_index.json`.
2. **A blocked card stays unlocked.** Missing body, trusted frames, or author
   plates are recorded as blockers. The emitter does not invent those fields.
3. **Author plates on disk are the lock's `author_frames`.** Trusted frames
   still come from `eye_metrics.json` and must be a subset of those plates.
4. **Host and strength stay unlocked** on every roster lock, same as ADR 0008.
5. **Aspen's hand-written lock stays the Aspen record.** Roster emit does not
   overwrite `docs/rly/aspen_identity_lock.json`.

## Consequences

- `python scripts/rly_identity_lock.py census` reports ready vs blocked.
- `python scripts/rly_identity_lock.py emit --ready` writes the 50 non-Aspen
  ready locks.
- Character background and personality live on the profile records in ADR 0010,
  not on the identity lock.

## Validation

- `python scripts/rly_identity_lock.py validate --all`
- `python scripts/rly_identity_lock.py validate --all --no-workstation`
- `pytest scripts/hub_tests/test_rly_identity_lock.py`
- `python scripts/audit_adrs.py --strict`
