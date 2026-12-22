# ADR 0029: RLY HITL review uses a local Vite and Rust profile viewer

- **Status:** Accepted
- **Implementation:** Done (`apps/rly-hitl/`, `.00_Starter_BATs/Start_RLY_HITL_Viewer.ps1`)
- **Verified by:** `cargo test --manifest-path apps/rly-hitl/server/Cargo.toml`, `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-21
- **Decision owners:** User + Agent
- **Supersedes:** None

## Context

After the 2026-12-21 roster HITL review, the user asked how to see the
actual profiles with callouts on fields that still need a human pass. A
markdown queue is not enough for 82 cards. The user asked for a Vite app
with Rust.

## Decision

1. **Keep the hub profiles as the source.** The viewer reads
   `docs/rly/profiles/` live. It does not copy canon into a second store.
2. **Compute HITL flags in Rust.** Template seams, contradictions, thin
   cards, and under-21 gates are derived on read.
3. **Show the flags on the profile.** The Vite UI highlights the field and
   names the reason. `review_status` stays `unreviewed` until a human
   signs the card.
4. **Stay local.** The API binds `127.0.0.1:8788`. The Vite dev UI is
   `127.0.0.1:5174`.
5. **Use author plates for photos.** Thumbnails and the profile gallery
   read `author\*.jpg` only. A card with no author plates stays blank.
6. **Start blurred, and keep HITL notes per slug.** The blur toggle
   matches the Atlas review apps. Notes persist in
   `docs/rly/hitl_notes/{slug}.txt`.
7. **Paint the viewer as a VS Code workbench.** Chrome keeps the title
   bar, roster sidebar, editor tab, plates auxiliary bar, notes panel,
   and status bar. Default tokens follow Tomorrow Night Blue. Purple and
   Dark Modern stay as cycle options. Roster cards keep a large author
   thumb, a short P0–P3 mark, and name plus age. Both side drawers
   resize, minimize to a rail, and expand again. Profile sections
   start as icons attached to the hero. One or more icons open the
   matching cards.

## Consequences

- A filled schema can still light up as unfinished.
- Flag rules can drift from a later review. Update the Rust detector when
  the lived-in contract changes.
- The viewer is a review aid. It does not author profiles.

## Validation

- `cargo test --manifest-path apps/rly-hitl/server/Cargo.toml`
- `python scripts/audit_adrs.py --strict`
- `python scripts/check_knowledge.py`
