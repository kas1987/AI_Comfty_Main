# ADR 0018: RLY lifestyle covers class, school, work, clothes, and car

- **Status:** Accepted
- **Implementation:** Done (`docs/rly/veil_canon_build_set.json`, `docs/rly/profiles/`, `docs/rly/character_profile.schema.json`, `scripts/rly_character_profile.py`)
- **Verified by:** `python scripts/rly_character_profile.py author --all`, `python scripts/rly_character_profile.py validate --all`, `pytest scripts/hub_tests/test_rly_character_profile.py`, `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-21
- **Decision owners:** User + Agent
- **Supersedes:** None

## Context

The user asked to further define lifestyle: clothes, car, social and
economic class, upbringing, college or no college, profession, and past
jobs. Religion is not a focus, but a few characters should have a
religious upbringing so the roster reflects ordinary life.

## Decision

1. **Lifestyle lives on the hub profile.** `lifestyle` records class,
   upbringing, optional religion upbringing, education, profession, past
   jobs, clothes, car, and daily life.
2. **Existing bios win.** Named colleges, jobs, and homes stay. Gaps are
   authored.
3. **Most characters have no religion field.** A minority keep an
   upbringing such as Kendall's ranch church, Noelle's Christian faith,
   Trish's Mormon past, or Sloan's religious family.
4. **Author cards stay frozen.**

## Consequences

- Later Veil scenes can dress, house, and employ a character without
  opening the LoRA shelf.
- Lifestyle is Veil working canon, not a claim about the author card.

## Validation

- `python scripts/rly_character_profile.py author --all`
- `python scripts/rly_character_profile.py validate --all`
- `pytest scripts/hub_tests/test_rly_character_profile.py`
- `python scripts/audit_adrs.py --strict`
