# ADR 0017: RLY desire is authored for ages 21 and older

- **Status:** Accepted
- **Implementation:** Done (`docs/rly/veil_canon_build_set.json`, `docs/rly/profiles/`, `docs/rly/character_profile.schema.json`, `scripts/rly_character_profile.py`)
- **Verified by:** `python scripts/rly_character_profile.py author --all`, `python scripts/rly_character_profile.py validate --all`, `pytest scripts/hub_tests/test_rly_character_profile.py`, `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-21
- **Decision owners:** User + Agent
- **Supersedes:** None

## Context

The user asked for kinks, sexual desires, attraction, turn-ons, and
turn-offs across a wide spectrum, aligned to age, with a few virgins.
Four roster ages are under 21: Winnie 19, Georgia 20, Ione 20, and
Taliya 20. Sexual metadata for anyone under 21 is out of bounds.

## Decision

1. **Desire lives on the hub profile.** `desire` records experience,
   attraction, turn-ons, turn-offs, kinks, and five 0-100 measures:
   dominance, novelty, romance, exhibition, and intensity.
2. **Ages under 21 stay withheld.** Those profiles keep empty lists and
   null measures.
3. **Ages 21 and older are authored.** The spectrum runs from romance
   and slow sensuality through switching, exhibition, and consensual
   power play. Entries follow the existing bio and personality.
4. **A few 21-and-older characters are virgins.** Nairne, Jessi, and
   Esha. Their kink lists stay empty.
5. **Author cards stay frozen.**

## Consequences

- Later Veil scenes can pull desire without opening the LoRA shelf.
- Under-21 profiles remain usable for non-sexual canon.
- Identity locks still pin face and body class from author plates.

## Validation

- `python scripts/rly_character_profile.py author --all`
- `python scripts/rly_character_profile.py validate --all`
- `pytest scripts/hub_tests/test_rly_character_profile.py`
- `python scripts/audit_adrs.py --strict`
