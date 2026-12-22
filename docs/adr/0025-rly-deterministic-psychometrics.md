# ADR 0025: RLY profiles have deterministic micro and macro psychometrics

- **Status:** Accepted
- **Implementation:** Done (`scripts/rly_psychometrics.py`, `docs/rly/psychometrics.json`, `scripts/audit_rly_atlas.py`, `docs/rly/schema/rly_atlas_v1.sql`, `scripts/rly_atlas_db.py`)
- **Verified by:** `python scripts/rly_psychometrics.py build`, `python scripts/rly_psychometrics.py validate`, `python scripts/rly_atlas_db.py verify`, `python scripts/audit_rly_atlas.py --strict --verify-db`, `pytest scripts/hub_tests/test_rly_psychometrics.py scripts/hub_tests/test_rly_atlas_db.py scripts/hub_tests/test_audit_rly_atlas.py`, `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-21
- **Decision owners:** User (auto-accept recommended) + Agent
- **Supersedes:** None

## Context

The user asked to deterministically evaluate all RLY profiles with
psychometrics at a micro and macro level. Earlier lived-in work left out
numeric score systems on the character week. The profiles now hold enough
authored fields to derive scores without rewriting that week.

A Stage 2A deepen review on 2026-12-21 measured four defects in the initial
`rly.psychometrics.v1` pass across the 82 live profiles:

1. **Substring matching corrupted 56/82 profiles (68%):** `art` matched
   `apartment`/`party`/`partners`/`smart`/`earth` (29/31 hits), inflating
   `openness` so 0/82 characters landed in `low`. `care` matched
   `scared`/`career`, `hard` matched `hardwood`, `soft` matched `software`,
   `leave` matched `leaves`, and `replay` matched `replaying`.
2. **Double- and triple-counting:** `neuroticism` stacked `social.style`
   (`+8`/`-6`), `(50 - extraversion) // 3`, and `"quiet"`, leaving zero
   overlap across styles (introvert mean `63.44`, ambivert `42.12`, extrovert
   `26.05`). `conscientiousness` double-counted `gym` (`training`/`practice`).
3. **Fail-open validation and coercion:** `score_character()` did not fail
   closed when `age_years < 21` had `desire.status == "authored"`;
   `validate_report()` used Python `!=` (allowing `False == 0`); `age_years`
   checks omitted `not isinstance(..., bool)`; `desire_authored[key]["n"]`
   used `len(desire_rows)` instead of non-null int count; `main()` did not
   catch corrupt/non-dict JSON.
4. **Frozen SQLite DB drift (ADR 0024):** adding `docs/rly/psychometrics.json`
   under `docs/rly/` invalidated `.80_DBs/rly_atlas/rly_atlas.db`, and
   `rly_atlas_v1.sql` lacked a `rly_psychometrics` projection table and view.

## Decision

1. **Scores are derived.** `docs/rly/psychometrics.json` is rebuilt from the
   82 hub profiles. Profiles stay authored canon and are never mutated here.
2. **Micro is per character.** Each slug gets Big Five integers (`0–100`),
   MBTI axes, social counts, and desire measures.
3. **Macro is roster, sister, social style, and age band.** Means, medians,
   bands, and high/low slugs are stored.
4. **Formula `rly.psychometrics.v2` is deterministic and strict.**
   - Integer math only; same profiles always yield the same report.
   - Word-boundary compiled regexes (`\b...\b`) with explicit stem variants
     replace raw substring checks.
   - Remove introversion double-counting in `neuroticism` (drop the redundant
     `social.style` offset and drop `"quiet"` from `STRAIN_HINTS`).
   - Remove `gym` double-counting in `conscientiousness` (score `gym` text
     independently of `DUTY_HINTS` by excluding `gym` from the hint blob).
   - Fail closed on `age_years < 21` (with `not isinstance(age, bool)`) inside
     `score_character()` so desire stays `withheld` and all 5 measures stay
     `null` even on a malformed input profile.
   - Use strict non-`bool` equality (`_strict_equal`) in `validate_report()`,
     count non-null ints for `desire_authored[key]["n"]`, and handle corrupt
     or non-dict JSON cleanly in `main()`.
5. **Under-21 desire stays withheld.** Those desire measures stay `null`.
6. **Project into the frozen SQLite DB (ADR 0024).** Add `STRICT` table
   `rly_psychometrics` (+ 3 freeze triggers), `atlas_meta.psychometrics_count`,
   and read-only view `v_psychometrics_macro` to
   `docs/rly/schema/rly_atlas_v1.sql` and `scripts/rly_atlas_db.py`, then
   rebuild `.80_DBs/rly_atlas/rly_atlas.db`.
7. **These are studio character scores.** They are not clinical assessments
   and they do not rewrite author cards.

## Grilling Decisions (Auto-Accepted)

- **Decision owners:** User (auto-accept recommended) + Agent
- **Q1 — Formula version:** Bump both `FORMULA_VERSION` and `SCHEMA_CONST` to `rly.psychometrics.v2`. *Rationale:* Word-boundary matching and double-count fixes change live scores across 56+ profiles; silent drift under `v1` would mislead consumers. *Rejected:* Mutate scores in place under `rly.psychometrics.v1`.
- **Q2 — SQLite projection:** Add `rly_psychometrics` table and `v_psychometrics_macro` view to `rly_atlas_v1.sql` and rebuild `.80_DBs/rly_atlas/rly_atlas.db`. *Rationale:* `compute_source_digests()` already hashes `docs/rly/psychometrics.json`, so projecting it fixes staleness and gives SQL consumers one read surface. *Rejected:* Exclude `psychometrics.json` from the DB digest.
- **Q3 — `measured` field:** Keep deterministic `measured` out of pure score drift by retaining the tracked date field in `rly.psychometrics.v2` only as the canon snapshot label (no wall-clock call inside `build_report()`). *Rationale:* Zero timestamp churn on rebuilds. *Rejected:* Insert `datetime.now()` inside `build_report()`.
- **Q4 — `profiles/*.json`:** Do not edit any authored character profile. *Rationale:* Psychometrics are derived-only. *Rejected:* Adjust traits/bios to game score distributions.

## Consequences

- Editing any profile makes both `docs/rly/psychometrics.json` and
  `.80_DBs/rly_atlas/rly_atlas.db` stale until rebuilt:
  `python scripts/rly_psychometrics.py build && python scripts/rly_atlas_db.py build`.
- Consumers can query `rly_psychometrics` and `v_psychometrics_macro` directly
  from `.80_DBs/rly_atlas/rly_atlas.db` with `?mode=ro`.

## Validation

- `python scripts/rly_psychometrics.py build`
- `python scripts/rly_psychometrics.py validate`
- `python scripts/rly_atlas_db.py build`
- `python scripts/rly_atlas_db.py verify`
- `python scripts/audit_rly_atlas.py --strict --verify-db`
- `pytest scripts/hub_tests/test_rly_psychometrics.py scripts/hub_tests/test_rly_atlas_db.py scripts/hub_tests/test_audit_rly_atlas.py`
- `python scripts/audit_adrs.py --strict`

## Waves

- **Wave 1:** `scripts/rly_psychometrics.py`, `scripts/hub_tests/test_rly_psychometrics.py` (harden formula to `rly.psychometrics.v2`, word-boundary regexes, remove double-counts, strict equality, fail-closed under-21, CLI error handling, tests).
- **Wave 2:** `docs/rly/schema/rly_atlas_v1.sql`, `scripts/rly_atlas_db.py`, `scripts/hub_tests/test_rly_atlas_db.py` (project `rly_psychometrics` + `v_psychometrics_macro` + `atlas_meta.psychometrics_count`).
- **Wave 3 (merge owner):** rebuild `docs/rly/psychometrics.json` + `.80_DBs/rly_atlas/rly_atlas.db`, update `docs/adr/README.md`, Stage 6 adversarial review, fixes, full gates.
