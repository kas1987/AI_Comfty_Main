# ADR 0021: RLY voices carry specific accents and TTS sample lines

- **Status:** Accepted
- **Implementation:** Done (`docs/rly/veil_canon_build_set.json`, `docs/rly/voice_roster.json`, `docs/rly/profiles/`, `docs/rly/character_profile.schema.json`, `scripts/rly_character_profile.py`)
- **Verified by:** `python scripts/rly_character_profile.py author --all`, `python scripts/rly_character_profile.py validate --all`, `pytest scripts/hub_tests/test_rly_character_profile.py`, `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-21
- **Decision owners:** User + Agent
- **Supersedes:** None

## Context

The user asked to use the roster's international range for TTS and XTTS
exploration. Most lived voice blocks still said accent `local`, which is
too thin for a voice pass. XTTS v2 takes a language code. Accent still
comes from the speaker reference clip.

## Decision

1. **Every authored voice has a specific accent.** `local` is not allowed.
2. **Voice blocks carry TTS fields.** Dialect, XTTS language code, MOSS
   language name, a short sample line, the sample language, and a clone
   note.
3. **Birthplace and residence win.** International characters keep their
   origin language where the bio supports it. Farrah was adopted as a
   baby, so her working accent stays American.
4. **Unsupported XTTS languages stay English for synthesis.** Swedish,
   Danish, Finnish, Greek, and similar accents are clone notes, not fake
   XTTS codes.
5. **`docs/rly/voice_roster.json` is the TTS lookup.**
6. **Author cards stay frozen.**

## Consequences

- A TTS pass can pick language, sample line, and reference-clip need
  without opening the LoRA shelf.
- Accent quality still depends on the speaker WAV. The profile does not
  ship a clone.

## Validation

- `python scripts/rly_character_profile.py author --all`
- `python scripts/rly_character_profile.py validate --all`
- `pytest scripts/hub_tests/test_rly_character_profile.py`
- `python scripts/audit_adrs.py --strict`
