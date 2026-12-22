# ADR 0019: RLY profiles carry lived-in home, week, and presence

- **Status:** Accepted
- **Implementation:** Done (`docs/rly/veil_canon_build_set.json`, `docs/rly/profiles/`, `docs/rly/character_profile.schema.json`, `scripts/rly_character_profile.py`)
- **Verified by:** `python scripts/rly_character_profile.py author --all`, `python scripts/rly_character_profile.py validate --all`, `pytest scripts/hub_tests/test_rly_character_profile.py`, `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-21
- **Decision owners:** User + Agent
- **Supersedes:** None

## Context

The user asked what else the roster needed to feel lived-in and reasonably
real, then said to do the planned chunks and leave out numeric score
systems, a full religion engine, and rigid city reconciliations.

## Decision

1. **Lived texture lives on the hub profile.** `lived` records home, money,
   weekly rhythm, current relationship, voice, habits, food, media, pets,
   want and problem, family texture, shared places, weekday presence, and
   phone privacy.
2. **Existing bios win.** Yacht, dorm, couch, penthouse, and family-house
   cases stay. Gaps are authored.
3. **Under-21 profiles stay ordinary.** Relationship notes stay non-sexual.
   Drink is withheld or rare.
4. **Author cards stay frozen.**

## Consequences

- Later Veil scenes can place a character in a week without opening the
  LoRA shelf.
- Lived texture is Veil working canon, not a claim about the author card.

## Validation

- `python scripts/rly_character_profile.py author --all`
- `python scripts/rly_character_profile.py validate --all`
- `pytest scripts/hub_tests/test_rly_character_profile.py`
- `python scripts/audit_adrs.py --strict`
