# ADR 0022: RLY accents record visual alignment without forcing a match

- **Status:** Accepted
- **Implementation:** Done (`docs/rly/veil_canon_build_set.json`, `docs/rly/voice_roster.json`, `docs/rly/profiles/`, `docs/rly/character_profile.schema.json`, `scripts/rly_character_profile.py`)
- **Verified by:** `python scripts/rly_character_profile.py author --all`, `python scripts/rly_character_profile.py validate --all`, `pytest scripts/hub_tests/test_rly_character_profile.py`, `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-21
- **Decision owners:** User + Agent
- **Supersedes:** None

## Context

The user asked to visually align accents where that helps, and also said
the match does not always have to be true because people grow up
anywhere. The previous voice pass followed birthplace and residence. It
did not record the author-card look.

## Decision

1. **Each voice records visual alignment.** `aligned`, `lived_elsewhere`,
   or `look_differs`, plus a short note.
2. **Lived upbringing wins over a forced face-to-accent rule.** Sable can
   look half-Japanese and sound like Seattle. Farrah can have Slovak
   family background and an American accent.
3. **Look-differs cases stay honest.** Jessi keeps the Mexican accent
   from the village bio even though the author look is blonde. Christine
   keeps a Seoul life, but the working voice follows the Northern
   European look: Seoul English with learned Korean.
4. **Author cards stay frozen.** Coarse card labels such as
   `latin american` are noted. They do not rewrite the LoRA shelf.

## Consequences

- TTS casting can see when a look and an accent are supposed to diverge.
- Visual alignment is Veil working canon, not a claim about the author
  card.

## Validation

- `python scripts/rly_character_profile.py author --all`
- `python scripts/rly_character_profile.py validate --all`
- `pytest scripts/hub_tests/test_rly_character_profile.py`
- `python scripts/audit_adrs.py --strict`
