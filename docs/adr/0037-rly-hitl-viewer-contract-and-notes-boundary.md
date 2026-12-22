# ADR 0037: RLY HITL viewer remains read-only canon with sidecar notes

- **Status:** Proposed
- **Implementation:** Partially done (`apps/rly-hitl/PRODUCT.md`, `docs/adr/0029-rly-hitl-profile-viewer.md`)
- **Verified by:** `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-21
- **Decision owners:** Not recorded (proposed during overnight orchestration 2026-12-21/22)
- **Supersedes:** None (clarifies `docs/adr/0029-rly-hitl-profile-viewer.md`)

## Context

`apps/rly-hitl/PRODUCT.md` flags two undecided facts: whether reviewers
will ever edit profile fields directly in the viewer UI, and whether
flipping `review_status` from `unreviewed` belongs inside the app. In
addition, `apps/rly-hitl/README.md` and `docs/adr/0029-rly-hitl-profile-viewer.md`
lag the current 4-stage chrome and note-taking workbench.

## Decision

1. **Read-only canon in the viewer.** `apps/rly-hitl/` reads live hub
   profiles and author plates on disk and computes P0–P3 flags on read.
   It never mutates `docs/rly/profiles/` or frozen author cards.
2. **Sidecar notes are the human feedback channel.** Reviewer notes persist
   to `docs/rly/hitl_notes/{slug}.txt`.
3. **Separate CLI applies sign-offs.** Changing `review_status` or applying
   canon edits from HITL notes happens via explicit validated CLI passes
   (`rly_character_profile.py author` / validate / pytest / audit), keeping
   a clean git diff and avoiding accidental UI overwrites.

## Consequences

- Keeps the Rust server minimal, safe, and free of schema-migration drift.
- Preserves a clear audit trail for every profile change.
- Follow-up: refresh `apps/rly-hitl/README.md` and ADR 0029 chrome notes.

## Validation

- `python scripts/audit_adrs.py --strict`
- Review `apps/rly-hitl/PRODUCT.md` and run `cargo test` in
  `apps/rly-hitl/server/`.
