# ADR 0014: RLY primary and tertiary personality follow the sister coin

- **Status:** Accepted
- **Implementation:** Done (`docs/rly/veil_sisters.json`, `docs/rly/veil_canon_build_set.json`, `docs/rly/profiles/`, `docs/rly/character_profile.schema.json`)
- **Verified by:** `python scripts/rly_character_profile.py author --all`, `python scripts/rly_character_profile.py validate --all`, `pytest scripts/hub_tests/test_rly_character_profile.py`, `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-21
- **Decision owners:** User + Agent
- **Supersedes:** None

## Context

Veil lore gives every Sister a surface function and a hidden function.
`E:\.30_Veil\10_canon\LORE_BIBLE.md` calls this the Mirror dynamic. The
Prism and the Dark Quasar are not opposites. They are the same force at
different depths.

ADR 0013 tied each RLY character to one Sister. The user then asked for a
primary personality aligned to that Sister, and a tertiary personality
that is the other side of the same coin: not the opposite, and not how
you would describe the dominant personality.

## Decision

1. **Each Sister has a coin.** `docs/rly/veil_sisters.json` records
   `coin.primary`, `coin.tertiary`, and the conflict between them.
2. **Each authored profile has personality layers.** `personality_layers`
   stores the character primary, the character tertiary, and the Sister
   coin those layers follow.
3. **`personality` is the primary line.** It stays the short dominant
   description used by the rest of the hub.
4. **Tertiary is the other depth, not a second character.** It must differ
   from the primary. It does not invert the Sister into her opposite.
5. **Author cards stay frozen.** This loop still does not edit the LoRA
   shelf `character.json`.

## Consequences

- A later Veil intake can read both sides of a character without opening
  the author card.
- Sister assignment still comes from ADR 0013. This record only splits
  personality into primary and tertiary.
- Identity locks still pin face and body class from author plates.

## Validation

- `python scripts/rly_character_profile.py author --all`
- `python scripts/rly_character_profile.py validate --all`
- `pytest scripts/hub_tests/test_rly_character_profile.py`
- `python scripts/audit_adrs.py --strict`
