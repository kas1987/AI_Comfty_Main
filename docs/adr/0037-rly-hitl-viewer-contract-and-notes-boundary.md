# ADR 0037: RLY HITL viewer remains read-only canon with sidecar notes

- **Status:** Accepted
- **Implementation:** Done (`apps/rly-hitl/`; analysis history is read-only on the profile payload)
- **Verified by:** `cargo test --manifest-path apps/rly-hitl/server/Cargo.toml`, `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-21
- **Decision owners:** User (auto-accept recommended) + Agent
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
4. **History is read-only in the viewer.** The profile payload may include
   `docs/rly/analysis/characters/{slug}.json`. The viewer never writes
   analysis files.

## Grilling Decisions (Auto-Accepted)

- **Decision owners:** User (auto-accept recommended) + Agent
- **Q1 — Edit profiles in the UI:** No. *Rationale:* canon stays
  single-source. *Rejected:* inline profile editing.
- **Q2 — Flip `review_status` in the app:** No. *Rationale:* CLI sign-off
  keeps the git diff clean. *Rejected:* a viewer toggle.
- **Q3 — Show analysis history:** Yes, read-only. *Rationale:* ADR 0040
  needs a per-character review surface. *Rejected:* leave history as
  files only.

## Consequences

- Keeps the Rust server minimal, safe, and free of schema-migration drift.
- Preserves a clear audit trail for every profile change.
- Follow-up: refresh `apps/rly-hitl/README.md` and ADR 0029 chrome notes.

## Validation

- `python scripts/audit_adrs.py --strict`
- Review `apps/rly-hitl/PRODUCT.md` and run `cargo test` in
  `apps/rly-hitl/server/`.
