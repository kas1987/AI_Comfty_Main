# ADR 0027: One or two RLY profiles carry ordinary national service

- **Status:** Accepted
- **Implementation:** Done (`docs/rly/veil_canon_build_set.json`, `docs/rly/profiles/`, `docs/rly/character_profile.schema.json`, `scripts/rly_character_profile.py`)
- **Verified by:** `python scripts/rly_character_profile.py author --all`, `python scripts/rly_character_profile.py validate --all`, `pytest scripts/hub_tests/test_rly_character_profile.py`, `python scripts/audit_rly_atlas.py --strict`, `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-21
- **Decision owners:** User + Agent
- **Supersedes:** None

## Context

The user asked for one or two profiles who could have served in their
country's military, in places where service is ordinary civic duty with
social support and later job alignment. This is not a combat or war story.

## Decision

1. **Every profile has a `service` block.** Status is `none` or `authored`.
2. **Two adults are authored.** Phoenix did Finnish voluntary military
   service in logistics and animal support. Annika did a short Danish
   national-service term in signals and records.
3. **The rest stay `none`.** Helga, Aspen, Christine, and Valeria were
   considered and left off: royalty, yacht life, lab origin, and Greek
   civilian strategy do not need a service layer.
4. **Service is civic, not a war posting.**
5. **Under-21 service stays `none`.**
6. **Author cards stay frozen.**

## Consequences

- Later Veil scenes can mention a finished service term without opening
  the LoRA shelf.
- Service is Veil working canon, not a combat record.

## Validation

- `python scripts/rly_character_profile.py author --all`
- `python scripts/rly_character_profile.py validate --all`
- `pytest scripts/hub_tests/test_rly_character_profile.py`
- `python scripts/audit_rly_atlas.py --strict`
- `python scripts/audit_adrs.py --strict`
