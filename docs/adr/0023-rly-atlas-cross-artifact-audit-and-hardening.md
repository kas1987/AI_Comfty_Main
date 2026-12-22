# ADR 0023: RLY Atlas cross-artifact audit and validator hardening

- **Status:** Accepted
- **Implementation:** Done (`scripts/audit_rly_atlas.py`, `scripts/rly_identity_lock.py`, `scripts/rly_character_profile.py`, `scripts/rly_roster_census.py`)
- **Verified by:** `python scripts/audit_rly_atlas.py --strict`, `pytest scripts/hub_tests/test_rly_identity_lock.py scripts/hub_tests/test_rly_character_profile.py scripts/hub_tests/test_audit_rly_atlas.py`, `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-21
- **Decision owners:** User (auto-accept recommended) + Agent
- **Supersedes:** None

## Context

ADRs 0008–0022 grew the RLY Atlas under `docs/rly/` to 142 JSON files on
2026-12-21: 51 identity locks, 82 character profiles, and 7 companion files
(`roster_index.json`, `build_set.json`, `veil_sisters.json`,
`veil_sister_map.json`, `social_graph.json`, `voice_roster.json`,
`veil_canon_build_set.json`). Stage 2A review confirmed zero live drift across
those artifacts today, while surfacing concrete fail-open and drift risks in the
validators and scripts:

1. **No cross-artifact audit seam:** individual CLIs validate locks and profiles
   in isolation, leaving parity across `roster_index.json`, `build_set.json`,
   `veil_sister_map.json`, `social_graph.json`, `voice_roster.json`, and
   `veil_canon_build_set.json` unenforced by a single command.
2. **Fail-open validator gaps (`scripts/rly_character_profile.py`):**
   - Duplicate key `"leona"` in `SOCIAL_OVERRIDES` (`34` overwritten by `45`).
   - Invalid calendar dates (`2003-02-30`, `2003-13-45`) accepted by regex-only
     birthday checks.
   - Under-21 desire gate omits `desire.measures`; virgin gate omits `kinks`;
     authored profiles allow `age_years: null`.
   - Nested `additionalProperties: false` and `lived.*` list item checks are
     skipped; duplicate entries in `social.*` lists pass.
   - `validate_profile()` reads global `SISTERS_PATH` and fails open (`{}`) on
     JSON/OS error.
   - `preserve_lifestyle_fields()` omits `prompt_clauses`, so re-emitting
     authored profiles resets `prompt_clauses.body`.
3. **Lock & census gaps (`scripts/rly_identity_lock.py`, `scripts/rly_roster_census.py`):**
   - Custom schema `const` can override `SCHEMA_CONST`.
   - Loose `lock_lora.endswith(card_lora)` accepts empty or partial suffixes.
   - `rly_roster_census.py` duplicates `census_folder` with missing `series`
     and strict hex checks.
4. **Hardcoded drive paths:** `PHOTOBOARD_DIR` and `ASPEN_GENERATED` hardcode
   `D:\` literals instead of `REPO_ROOT.parent` with env overrides (`AGENTS.md`).
5. **Missing strict slug validation** on `lock_path_for_slug()` and
   `profile_path_for_slug()`.

## Decision

1. **Add one deep cross-artifact audit seam** at
   `scripts/audit_rly_atlas.py` (`--strict`, stdlib-only). It validates all 51
   locks, 82 profiles, and exact parity across all 7 companion JSON files.
2. **Harden `scripts/rly_identity_lock.py` and `scripts/rly_character_profile.py`**
   to close every fail-open gap listed above while preserving current live data
   (e.g. `"leona": 45`, existing `docs/rly/` schema filenames, and Aspen's
   intentional `small` lock vs `large` `veil_target`).
3. **Delegate `scripts/rly_roster_census.py`** to `rly_identity_lock.census_folder`
   instead of deleting it, so existing playbook commands keep working with zero
   drift.
4. **Eliminate hardcoded `D:\` paths** via `REPO_ROOT.parent` plus optional env
   overrides (`RLY_PHOTOBOARD_DIR`, `RLY_ASPEN_GENERATED`).
5. **Add hermetic regression tests** covering both the live `docs/rly/` corpus
   and isolated `tmp_path` negative mutations in
   `scripts/hub_tests/test_audit_rly_atlas.py`, plus tightened unit tests in
   `scripts/hub_tests/test_rly_identity_lock.py` and
   `scripts/hub_tests/test_rly_character_profile.py`.

## Grilling Decisions (Auto-Accepted)

- **Decision owners:** User (auto-accept recommended) + Agent
- **Q1 — Census script:** Convert `scripts/rly_roster_census.py` into a thin delegate wrapper to `rly_identity_lock.census_folder`. *Rationale:* Zero drift and zero broken playbook commands, without a deletion. *Rejected:* Delete the file outright.
- **Q2 — Schema filename:** Keep `docs/rly/aspen_identity_lock.schema.json` in place. *Rationale:* Referenced by accepted ADRs 0008–0009; renaming creates churn with no contract gain. *Rejected:* Rename to `identity_lock.schema.json`.
- **Q3 — `SOCIAL_OVERRIDES["leona"]`:** Remove the dead `34` entry and keep `45`. *Rationale:* Matches live `leona_profile.json` (`ambivert`, `INFP`, `circle_size: 6`) and `social_graph.json` with zero canon rewrite. *Rejected:* Revert Leona to `34`.
- **Q4 — Scope of module split:** Add `scripts/audit_rly_atlas.py` as the cross-artifact seam and harden the two existing validators in place rather than extracting a multi-file `scripts/rly/` package in this pass. *Rationale:* Fixes every confirmed High/Medium defect with minimal diff and zero broken imports. *Rejected:* Big-bang refactor of all 1,588 lines into 4 new modules.
- **Q5 — Authored canon prose:** Do not rewrite `nevaeh_profile.json` or other authored biographies/notes in this loop. *Rationale:* Content edits are a separate human/canon review; code enforces structure and parity. *Rejected:* Mutate character lore automatically.

## Consequences

- One command (`python scripts/audit_rly_atlas.py --strict`) catches drift
  across all 142 tracked files under `docs/rly/`.
- Hardcoded `D:\` literals are removed from RLY scripts.
- Re-emitting authored profiles preserves `prompt_clauses.body`.
- Future deepening may still decompose `rly_character_profile.py` once tests
  around `audit_rly_atlas.py` anchor the contract.

## Validation

- `python scripts/audit_rly_atlas.py --strict`
- `python scripts/rly_identity_lock.py validate --all`
- `python scripts/rly_character_profile.py validate --all`
- `pytest scripts/hub_tests/test_rly_identity_lock.py scripts/hub_tests/test_rly_character_profile.py scripts/hub_tests/test_audit_rly_atlas.py`
- `python scripts/audit_adrs.py --strict`

## Waves

- **Wave 1 (concurrent):**
  - `scripts/rly_identity_lock.py`, `scripts/rly_roster_census.py`, `scripts/hub_tests/test_rly_identity_lock.py`
  - `scripts/rly_character_profile.py`, `scripts/hub_tests/test_rly_character_profile.py`
- **Wave 2:** `scripts/audit_rly_atlas.py`, `scripts/hub_tests/test_audit_rly_atlas.py`
- **Wave 3 (merge owner):** `docs/adr/README.md`, `docs/adr/0023-rly-atlas-cross-artifact-audit-and-hardening.md`, `AGENTS.md` pointer, full gate run, adversarial review.
