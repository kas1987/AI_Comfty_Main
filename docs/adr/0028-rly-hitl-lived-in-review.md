# ADR 0028: RLY profile work includes a timestamped HITL lived-in review

- **Status:** Accepted
- **Implementation:** Done (`docs/rly/PLAYBOOK.md`, `docs/rly/reviews/2026-12-21T1226-five-profile-hitl-review.md`, `docs/rly/reviews/2026-12-21T1230-roster-hitl-consolidated.md`)
- **Verified by:** `python scripts/audit_adrs.py --strict`, `python scripts/check_knowledge.py`
- **Date:** 2026-12-21
- **Decision owners:** User + Agent
- **Supersedes:** None

## Context

After ADR 0027 the user asked to pull five profiles and score completeness,
creativity, realism, and agentic versus HITL perception. The 2026-12-21
12:26 EST review found schema-complete cards with uneven lived texture.
The user asked to timestamp those findings and add the process to the
playbook so later layers still get a human lived-in pass.

## Decision

1. **After each canon or lived-in layer, pull five profiles.** Keep one
   strong card, one exception, one later layer, one thin card, and one
   under-21 card when those types still exist.
2. **Score four axes.** Completeness, creativity, realism, and agentic
   versus HITL perception.
3. **Timestamp the findings.** Write a new dated file under
   `docs/rly/reviews/`. The first baseline is
   `docs/rly/reviews/2026-12-21T1226-five-profile-hitl-review.md`.
4. **Turn findings into an adjustment queue.** The next human pass adds
   lived-in layers to the thin cards before the roster is treated as done.
5. **`review_status` stays `unreviewed` until a human signs the card.**
   Validate 82/82 is not a HITL review.

## Consequences

- The playbook now has a reminder step between authoring and calling the
  roster finished.
- Each review file is a dated snapshot. Later passes write a new file.

## Validation

- `python scripts/audit_adrs.py --strict`
- `python scripts/check_knowledge.py`
