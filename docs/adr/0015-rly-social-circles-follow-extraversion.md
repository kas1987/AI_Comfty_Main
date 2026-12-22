# ADR 0015: RLY social circles follow extraversion

- **Status:** Accepted
- **Implementation:** Done (`scripts/rly_character_profile.py`, `docs/rly/social_graph.json`, `docs/rly/profiles/`, `docs/rly/character_profile.schema.json`)
- **Verified by:** `python scripts/rly_character_profile.py author --all`, `python scripts/rly_character_profile.py validate --all`, `pytest scripts/hub_tests/test_rly_character_profile.py`, `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-21
- **Decision owners:** User + Agent
- **Supersedes:** None

## Context

The authored roster now has sister bonds and personality coins. The user
asked to make some characters more extraverted or introverted, then give
each character a shared circle of friends and acquaintances among the
other RLY characters. Circle size should vary: some 2-3, some around 10,
a few up to 15, correlated with personality.

## Decision

1. **Each authored profile has a social block.** It records style
   (`introvert`, `ambivert`, `extrovert`), extraversion 0-100, circle
   size, friends, and acquaintances.
2. **Circle size follows extraversion.** Introverts stay small.
   Extroverts run larger. A few social hubs may reach 15.
3. **The graph is shared and mutual.** If A lists B, B lists A. Family
   pairs stay connected. Same city, same sister, and shared hobbies raise
   the chance of a tie.
4. **Friends are the closer subset.** Acquaintances are the rest of the
   circle.
5. **The roster graph is tracked.** `docs/rly/social_graph.json` is the
   index. `author --all` rebuilds it from the current profiles.
6. **Author cards stay frozen.**

## Consequences

- A later Veil intake can read who knows whom without opening the LoRA
  shelf.
- Extraversion is a Veil working score, not a clinical measure.
- Identity locks still pin face and body class from author plates.

## Validation

- `python scripts/rly_character_profile.py author --all`
- `python scripts/rly_character_profile.py validate --all`
- `pytest scripts/hub_tests/test_rly_character_profile.py`
- `python scripts/audit_adrs.py --strict`
