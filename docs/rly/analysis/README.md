# RLY analysis history

Sidecar findings for per-character review. These files are historical
metadata. They do not rewrite `docs/rly/profiles/`, author cards, or
`review_status`.

- Index: [`index.json`](index.json)
- Passes: [`passes/`](passes/2026-12-21T2311-bust-eval.json)
- Per character: [`characters/{slug}.json`](characters/adeline.json)

The first recorded bust pass is
[`passes/2026-12-21T2311-bust-eval.json`](passes/2026-12-21T2311-bust-eval.json).
The human-readable snapshot is
[`../reviews/2026-12-21T2311-rly-bust-baseline-hitl-analysis.md`](../reviews/2026-12-21T2311-rly-bust-baseline-hitl-analysis.md).

A later pass writes a new dated file. It does not edit an older pass.

```text
python scripts/rly_analysis_history.py rebuild
python scripts/rly_analysis_history.py validate
python scripts/rly_analysis_history.py show --slug asha
```
