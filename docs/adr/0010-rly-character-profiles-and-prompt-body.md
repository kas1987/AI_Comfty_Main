# ADR 0010: RLY character profiles hold background, personality, and prompt body

- **Status:** Accepted
- **Implementation:** Done (`scripts/rly_character_profile.py`, `docs/rly/profiles/`, `docs/rly/character_profile.schema.json`)
- **Verified by:** `python scripts/rly_character_profile.py validate --all`, `pytest scripts/hub_tests/test_rly_character_profile.py`, `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-21
- **Decision owners:** User + Agent
- **Supersedes:** None

## Context

The identity lock pins trigger, LoRA hash, trusted frames, and author-card
appearance. It does not carry biography, personality, or a record of what a
prompt can repeat. Measured 2026-12-21: all 82 live cards have a biography; 69
have a signature personality; none have hobbies, likes, or dislikes.

Aspen generated stills already drifted. The 53-still VLM rollup at
`D:\.121_Studio_Media\.01_StudioShoot\nsfw\characters\aspen\2026-12\rly_characters\vlm_aspen_generations_summary.json`
reads large bust 39/53 against the author-card small bust. ADR 0004 keeps
inch/cm measurement math on `.101`. This hub may store prompt classes, not
calibration measurements.

## Decision

1. **This hub owns a tracked character profile for every live RLY card.**
   Files live at `docs/rly/profiles/{slug}_profile.json`, schema
   `docs/rly/character_profile.schema.json`, validator
   `scripts/rly_character_profile.py`.
2. **Background and personality come from the live card.** Biography fills
   `background`. Signature personality, vibe, archetype, and evidence motifs
   copy across. Empty card fields stay null or empty.
3. **Hobbies, likes, and dislikes stay empty until a sourced review writes
   them.** The emitter does not invent lifestyle facts from vibe or biography.
   A later re-emit keeps any sourced lists already written on the profile.
4. **Prompt body is separate from the identity lock.** `author_card` records
   the card classes. `generated_consensus` may record a counted still rollup.
   `repeatable` stays unlocked, with null classes, until a controlled repeat
   prompt pass writes what actually holds.
5. **The identity lock does not change because generated stills drifted.**
   Aspen stays small on the lock until human review or a locked repeatable
   prompt body says otherwise.
6. **No `.101` measurements land here.** Profiles store class labels and
   prompt clauses, not inch/cm tapes or bust metrics. ADR 0011 adds sourced
   vitals and unlocked numeric measurement ranges.

## Consequences

- A blocked identity-lock card can still have a profile.
- Filling hobbies or locking repeatable measurements is a later review, not
  this emit.
- Boards and graphs can later consume profile clauses; they are not rewritten
  in this record.

## Validation

- `python scripts/rly_character_profile.py validate --all`
- `pytest scripts/hub_tests/test_rly_character_profile.py`
- `python scripts/audit_adrs.py --strict`
