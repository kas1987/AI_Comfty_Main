# ADR 0032: Adult RLY bust baseline uses one shared prompt and a rebuildable ledger

- **Status:** Accepted
- **Implementation:** Done (`docs/rly/bust_baseline/recipe.json`, `scripts/rly_bust_baseline.py`, `docs/rly/schema/rly_bust_baseline_v1.sql`)
- **Verified by:** `python scripts/rly_bust_baseline.py validate`, `pytest scripts/hub_tests/test_rly_bust_baseline.py`, `python scripts/audit_generation_boundary.py --strict`, `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-21
- **Decision owners:** User + Agent
- **Supersedes:** None

## Context

Adult RLY cards are being aligned toward a natural full C or D. The author
cards already carry a bust size class and hang class. Measured 2026-12-21
on the 82 shelf cards: 41 small, 19 medium, 18 large, 4 missing size; 78
`natural_teardrop`; 0 cups; 0 bands.

A useful first slice is one shared prompt across batches of 10, with the
author class beside the baseline still. ADR 0004 keeps measurement math
on `.101`. This ledger records classes and eye reads. It does not compute
a bust metric.

## Decision

1. **One recipe.** `docs/rly/bust_baseline/recipe.json` pins host, seed,
   lean-front cell, and the house bust sentence. Tools stay off.
2. **Identity is the only prompt change.** The appearance clause changes.
   The author body clause stays off so every card sees the same bust ask.
3. **Adult batches of 10.** Georgia, Ione, Taliya, and Winnie stay withheld.
4. **JSON is the source of truth.** SQLite under `.80_DBs/rly_bust_baseline/`
   is a rebuildable projection.
5. **Author cup stays null** until a card actually has a cup. Size class is
   not rewritten as a cup.

## Consequences

- Later batches reuse the same recipe, so the roster slice stays comparable.
- A human still has to sign the eye reads before any card is rewritten.

## Validation

- `python scripts/rly_bust_baseline.py validate`
- `pytest scripts/hub_tests/test_rly_bust_baseline.py`
- `python scripts/audit_generation_boundary.py --strict`
- `python scripts/audit_adrs.py --strict`
