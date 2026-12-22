# ADR 0033: Under-21 RLY cards leave the active roster

- **Status:** Accepted
- **Implementation:** Done (`docs/rly/archive/under_21/`, `scripts/rly_active_roster.py`)
- **Verified by:** `python scripts/rly_character_profile.py validate --all`, `python scripts/rly_identity_lock.py validate --all`, `python scripts/rly_prompt_alignment.py validate`, `python scripts/audit_rly_atlas.py --strict`, `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-22
- **Decision owners:** User + Agent
- **Supersedes:** None

## Context

Four RLY cards are under 21: Winnie 19, Georgia 20, Ione 20, and Taliya 20.
ADR 0017 withheld desire on those cards, but they stayed on the live
roster, lock set, prompt alignments, and Comfy picker. Every later pass
had to remember the age gate.

The user asked to archive them so the active roster no longer needs that
watch.

## Decision

1. **The active RLY roster is adult-only.** Live profiles, locks, prompt
   alignments, sister map, social graph, voice roster, psychometrics, and
   the atlas DB cover 78 cards.
2. **The four under-21 cards move to the archive.** Hub files live under
   `docs/rly/archive/under_21/`. Shelf folders move to
   `Models\loras\Krea2\characters\_archive_rly_under_21\`.
3. **Emit and census skip the archive.** A later `--all` pass does not
   restore those cards to the live roster.
4. **Author cards stay frozen** inside the archived shelf folders.

## Consequences

- Active lock-ready count is 47. Blocked count stays 31.
- HITL, baseline batches, and generation pickers no longer list the four
  archived cards.
- Restoring a card is an explicit archive reversal, not a silent emit.

## Validation

- `python scripts/rly_character_profile.py validate --all`
- `python scripts/rly_identity_lock.py validate --all --no-workstation`
- `python scripts/rly_prompt_alignment.py validate`
- `python scripts/audit_rly_atlas.py --strict`
- `python scripts/audit_adrs.py --strict`
