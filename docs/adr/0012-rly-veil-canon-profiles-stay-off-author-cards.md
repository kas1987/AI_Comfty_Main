# ADR 0012: Authored RLY Veil canon lives on hub profiles, not author cards

- **Status:** Accepted
- **Implementation:** Done (`docs/rly/veil_canon_build_set.json`, `scripts/rly_character_profile.py author --build-set`, `docs/rly/profiles/`)
- **Verified by:** `python scripts/rly_character_profile.py validate --all`, `pytest scripts/hub_tests/test_rly_character_profile.py`, `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-21
- **Decision owners:** User + Agent
- **Supersedes:** ADR 0011

## Context

ADR 0010–0011 treated the live `character.json` author cards as the only
source for profile facts. The user kept those author cards separate because
the hub profiles are the working characters for The Veil. Author cards stay
LoRA and Civitai sidecars. The Veil needs a fuller person: birthday, sign,
family, sexuality, and prompt measurement ranges.

Veil ADR 0007 still keeps Identity Canon, Appearance Read, and Synthetic
Measure distinct. Authored inch ranges on a hub profile are Veil prompt
filler. They are not `.101` calibration measurements and they do not rewrite
the author card.

## Decision

1. **Author cards stay frozen sidecars.** This loop does not edit
   `Models\loras\Krea2\characters\RLY_Thot\*\character.json`.
2. **Hub profiles are the Veil working canon.** `canon_status: authored`
   marks a profile the studio has taken over.
3. **The first authored set is the ten-slug build set.** Canon lives in
   `docs/rly/veil_canon_build_set.json` and is applied with
   `python scripts/rly_character_profile.py author --build-set`.
4. **Authored vitals may fill gaps the Civitai bio never named.** Birthday,
   sign, sexuality, family household, and residence can be written as Veil
   canon. Sign must match the birthday.
5. **Authored measurement ranges are prompt ranges.** Status `authored`
   may carry inch spans that match the body class. They are not Atlas tapes
   and they do not change the identity lock.
6. **The intended Veil body is natural, large, and heavy teardrop.**
   `prompt_body.veil_target.status` stays `intended` until a prompt pass
   shows that body holds consistently. Author-card classes and identity
   locks stay as extracted evidence.
7. **Re-emit preserves authored canon.** A later card extract does not wipe
   an authored profile.

## Consequences

- ADR 0013 takes the remaining 72 profiles into Veil canon and ties each character to one Veil sister.
- Identity locks still pin face and body class from author plates.
- A later Veil intake can read hub profiles without touching the LoRA shelf.

## Validation

- `python scripts/rly_character_profile.py author --build-set`
- `python scripts/rly_character_profile.py validate --all`
- `pytest scripts/hub_tests/test_rly_character_profile.py`
- `python scripts/audit_adrs.py --strict`
