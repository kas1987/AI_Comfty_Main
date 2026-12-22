# ADR 0011: RLY profiles record sourced vitals; numeric measurements stay unlocked

- **Status:** Superseded
- **Implementation:** Done (`scripts/rly_character_profile.py`, `docs/rly/character_profile.schema.json`, `docs/rly/profiles/`)
- **Verified by:** `python scripts/rly_character_profile.py validate --all`, `pytest scripts/hub_tests/test_rly_character_profile.py`, `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-21
- **Decision owners:** User + Agent
- **Supersedes:** None
- **Superseded by:** ADR 0012

## Context

ADR 0010 profiles held biography and prompt body, but not age, birthday, sign,
birthplace, family, or sexuality. Measured 2026-12-21 across 82 live cards:
no biography names a birthday, so no sun sign can be computed. About 29 bios
name an explicit adult age. Origins, family mentions, and sexuality appear
unevenly. Author cards carry body classes, not inch or centimetre tapes.
ADR 0004 keeps measurement math on `.101`.

## Decision

1. **Profiles move to `rly.character_profile.v2`.** Each profile gains a
   `vitals` object and `prompt_body.measurement_ranges`.
2. **Vitals are copied only from the live card or an explicit biography
   phrase.** Age uses patterns such as `21y/o` or `22 year old`. Birthplace
   uses `from City, Region`, `originally from`, or `adopted from`. Family
   members are named relations already in the bio. Sexuality is recorded only
   when the bio uses an explicit label.
3. **Birthday and sign stay null until a birthday is sourced.** A sign without
   a birthday is invalid.
4. **Unknown stays null or empty.** The emitter does not invent a birthday,
   sign, sexuality, or family household.
5. **Measurement ranges start as class labels.** `measurement_ranges` may copy
   author-card `body_type` and `bust_size_class`. Numeric bust, waist, and hips
   stay null and unlocked until a sourced tape or a repeat prompt pass writes
   them. This hub still stores no `.101` calibration metric.

## Consequences

- A later human pass can add birthdays and then signs.
- Numeric measurement ranges remain a later evidence step, not a guessed tape.
- Re-emit refreshes sourced vitals from the card and still preserves sourced
  hobbies, likes, and dislikes.

## Validation

- `python scripts/rly_character_profile.py validate --all`
- `pytest scripts/hub_tests/test_rly_character_profile.py`
- `python scripts/audit_adrs.py --strict`
