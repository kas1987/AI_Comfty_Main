# ADR 0036: RLY holistic population review and pre-HITL confidence gating

- **Status:** Accepted
- **Implementation:** Done (`scripts/rly_population_review.py`, `docs/rly/population_alignment.json`, `docs/rly/population_alignment.md`)
- **Verified by:** `python scripts/rly_population_review.py validate`, `pytest scripts/hub_tests/test_rly_population_review.py`, `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-21
- **Decision owners:** User (auto-accept recommended) + Agent
- **Supersedes:** None

## Context

Schema validation (`78/78` profiles passing) masks both template reuse and
missing evidence. Measured 2026-12-21 on the 78 active adult profiles:

- `72/78` `normal phone pace`
- `72/78` `sounds like:`
- `71/78` `pays rent or housing from current work`
- `71/78` `ordinary, not crushing`
- `68/78` `no pet right now`
- `60/78` `falls back on being`
- `54/78` `local radio`
- `10/78` `a local spot in`
- `78/78` `review_status: unreviewed`

Separately, the studio needs a structured way to review physical traits,
psychometrics, and plausible body-measurement hypotheses across the entire
adult population without overwriting frozen author cards or claiming Atlas
Stage-1 measurements.

## Decision

1. **Derived holistic report, separate from canon.** Population analysis
   lives in derived artifacts (`docs/rly/population_alignment.json` and
   `docs/rly/population_alignment.md`). Every estimated measurement
   (height, WHR, waist/hip, band/cup, bust action) is tagged
   `status: estimated_hypothesis` and
   `evidence_source: holistic_agent_review`.
2. **Transparent `pre_hitl_confidence` coefficient (`C_pre`, `0.00–1.00`).**
   - `>= 0.85` (`high`): safe to auto-continue derived work.
   - `0.65–0.84` (`medium`): continue with flag and uncertainty note.
   - `0.40–0.64` (`low`): quarantine hypothesis for morning HITL review.
   - `< 0.40` (`below_floor`): stop automated work on that card/lane.
3. **Human sign-off stays distinct.** `pre_hitl_confidence` never flips
   `review_status` away from `unreviewed`.
4. **Template-seam tracking.** Track repeated default strings per layer and
   pair P0/P1 lived-in edits with before/after seam counts and a fresh
   five-profile HITL review (`docs/adr/0028-rly-hitl-lived-in-review.md`).

## Consequences

- Gives the morning reviewer a ranked queue of lowest-confidence cards and
  population-level skew (age, hair, skin, eyes, body type, WHR, MBTI, Big
  Five, desire, Round 1 identity drift).
- Prevents false confidence from schema-complete but template-filled cards.

## Grilling Decisions (Auto-Accepted)

- **Decision owners:** User (auto-accept recommended) + Agent
- **Q1 — Accept landed report:** Accept. *Rationale:* `validate` and
  pytest exist and `validate` returned OK on 2026-12-21. *Rejected:*
  leave Proposed after the artifacts landed.
- **Q2 — History ingest:** ADR 0040 stores a dated copy; this report
  stays the producer. *Rationale:* keep one producer seam. *Rejected:*
  make the viewer read the mutable report as history.

## Validation

- `python scripts/rly_population_review.py validate`
- `pytest scripts/hub_tests/test_rly_population_review.py`
- `python scripts/audit_adrs.py --strict`
- `python scripts/audit_rly_atlas.py --strict`
