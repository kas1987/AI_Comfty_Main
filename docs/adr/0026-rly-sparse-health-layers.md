# ADR 0026: A few RLY profiles carry mental, medical, or unevaluated health layers

- **Status:** Accepted
- **Implementation:** Done (`docs/rly/veil_canon_build_set.json`, `docs/rly/profiles/`, `docs/rly/character_profile.schema.json`, `scripts/rly_character_profile.py`)
- **Verified by:** `python scripts/rly_character_profile.py author --all`, `python scripts/rly_character_profile.py validate --all`, `pytest scripts/hub_tests/test_rly_character_profile.py`, `python scripts/audit_rly_atlas.py --strict`, `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-21
- **Decision owners:** User + Agent
- **Supersedes:** None

## Context

The user asked to layer mental illness on a few profiles, medical illness
on a few, and unevaluated funk or depression on one or two. Most of the
roster should stay without a health story. Under-21 profiles stay clear.

## Decision

1. **Every profile has a `health` block.** Status is `none` or `authored`.
2. **Only a minority are authored.** Mental: Chloe, Amelia, Jessi.
   Medical: Asha, Nell, Valeria. Unevaluated: Marley, Daxia.
3. **Unevaluated means unevaluated.** Marley and Daxia are in a funk.
   The record does not diagnose them.
4. **Existing bios win.** Chloe's rehab, Asha's Olympic injury, and
   Jessi's escape stay the source.
5. **Under-21 health stays `none`.**
6. **Author cards stay frozen.**

## Consequences

- Later Veil scenes can pull a health fact without opening the LoRA shelf.
- Health is Veil working canon, not a clinical record.

## Validation

- `python scripts/rly_character_profile.py author --all`
- `python scripts/rly_character_profile.py validate --all`
- `pytest scripts/hub_tests/test_rly_character_profile.py`
- `python scripts/audit_rly_atlas.py --strict`
- `python scripts/audit_adrs.py --strict`
