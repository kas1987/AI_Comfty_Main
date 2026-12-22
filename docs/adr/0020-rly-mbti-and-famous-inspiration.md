# ADR 0020: RLY characters carry an MBTI type and a famous-person inspiration

- **Status:** Accepted
- **Implementation:** Done (`docs/rly/veil_canon_build_set.json`, `docs/rly/profiles/`, `docs/rly/character_profile.schema.json`, `scripts/rly_character_profile.py`)
- **Verified by:** `python scripts/rly_character_profile.py author --all`, `python scripts/rly_character_profile.py validate --all`, `pytest scripts/hub_tests/test_rly_character_profile.py`, `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-21
- **Decision owners:** User + Agent
- **Supersedes:** None

## Context

The user asked to take inspiration from famous people and assign each RLY
character an MBTI personality. The roster already has sister coins,
primary and tertiary layers, and extraversion scores.

## Decision

1. **Each authored profile has an MBTI block.** `mbti` stores the type, a
   famous-person inspiration, what was borrowed, and why the type fits.
2. **Inspiration is studio shorthand.** The famous person is a public
   persona flavor. It is not a claim that the character is that person,
   and it is not a clinical type for the real person.
3. **Social style constrains the first letter.** Introvert social style
   keeps an I type. Extrovert social style keeps an E type. Ambiverts may
   take either.
4. **All sixteen types appear on the roster.**
5. **Author cards stay frozen.**

## Consequences

- Later Veil scenes can use a short personality handle without rewriting
  the sister coin.
- MBTI does not replace `personality` or `personality_layers`.

## Validation

- `python scripts/rly_character_profile.py author --all`
- `python scripts/rly_character_profile.py validate --all`
- `pytest scripts/hub_tests/test_rly_character_profile.py`
- `python scripts/audit_adrs.py --strict`
