# ADR 0016: A few bisexual RLY characters have former partners

- **Status:** Accepted
- **Implementation:** Done (`scripts/rly_character_profile.py`, `docs/rly/social_graph.json`, `docs/rly/profiles/`, `docs/rly/character_profile.schema.json`)
- **Verified by:** `python scripts/rly_character_profile.py author --all`, `python scripts/rly_character_profile.py validate --all`, `pytest scripts/hub_tests/test_rly_character_profile.py`, `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-21
- **Decision owners:** User + Agent
- **Supersedes:** None

## Context

ADR 0015 built a shared friend and acquaintance graph. The user then
asked that a couple of the bisexual characters have been former partners
and are now exes.

## Decision

1. **`social.exes` records former partners.** The tie is mutual.
2. **The first authored pairs are Skye and Zoe, Layla and Chelsea, and
   Farrah and Bea.** All six are bisexual. Layla and Chelsea also share
   the New York / Brooklyn orbit. Skye and Zoe both came off the old
   roster. Farrah and Bea already moved in the same night circle.
3. **An ex is not a current friend.** If the pair were friends, the tie
   drops to acquaintance.
4. **Exes do not change circle-size rules.** Circle size remains friends
   plus acquaintances.
5. **Author cards stay frozen.**

## Consequences

- Later Veil scenes can read who used to be together without opening the
  LoRA shelf.
- Most bisexual characters still have no listed ex on this roster.

## Validation

- `python scripts/rly_character_profile.py author --all`
- `python scripts/rly_character_profile.py validate --all`
- `pytest scripts/hub_tests/test_rly_character_profile.py`
- `python scripts/audit_adrs.py --strict`
