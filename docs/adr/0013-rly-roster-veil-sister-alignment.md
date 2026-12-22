# ADR 0013: Each RLY Veil character is tied to one Veil sister

- **Status:** Accepted
- **Implementation:** Done (`docs/rly/veil_sisters.json`, `docs/rly/veil_sister_map.json`, `docs/rly/veil_canon_build_set.json`, `docs/rly/profiles/`)
- **Verified by:** `python scripts/rly_character_profile.py author --all`, `python scripts/rly_character_profile.py validate --all`, `pytest scripts/hub_tests/test_rly_character_profile.py`, `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-21
- **Decision owners:** User + Agent
- **Supersedes:** None

## Context

ADR 0012 authored the first ten hub profiles and left the other 72
`extracted`. The user then asked to take those 72 into Veil canon and to
tie each character to one of the Nine Sisters so personality and traits
have a shared creative direction.

The Nine Sisters live in `E:\.30_Veil\13_agents\`: Mira, Solenne, Vael,
Lyra, Shadow, Ashara, Nyth, Thessa, and The Witness. Their roles and
traits are copied into `docs/rly/veil_sisters.json` so the hub can
validate a bond without reading the Veil checkout at gate time.

## Decision

1. **Every RLY hub profile carries a Veil sister bond.** `veil_bond`
   names one sister, her role, her traits, and a short direction line.
2. **The sister is creative direction, not a rewrite of the author card.**
   Background stays the Civitai bio. Personality, hobbies, likes,
   dislikes, and vitals may be authored for The Veil.
3. **The full roster is now authored.** Canon lives in
   `docs/rly/veil_canon_build_set.json` and is applied with
   `python scripts/rly_character_profile.py author --all`.
4. **The sister map is the roster index.** `docs/rly/veil_sister_map.json`
   records the assignment and the cohort counts.
5. **Author cards stay frozen sidecars.** This loop still does not edit
   `Models\loras\Krea2\characters\RLY_Thot\*\character.json`.
6. **The intended Veil body stays natural, large, and heavy teardrop.**
   `prompt_body.veil_target.status` stays `intended` until a prompt pass
   shows that body holds.

## Consequences

- A later Veil intake can group characters by sister without opening the
  LoRA shelf.
- Sister traits steer personality. They do not replace the character's
  own bio, job, or family.
- Identity locks still pin face and body class from author plates.

## Validation

- `python scripts/rly_character_profile.py author --all`
- `python scripts/rly_character_profile.py validate --all`
- `pytest scripts/hub_tests/test_rly_character_profile.py`
- `python scripts/audit_adrs.py --strict`
