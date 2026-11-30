# Generation intelligence layer (insight / correlation)

**Date:** 2026-11-30  
**Archive:** `archive/retired_2026-11-28_pre-krea2/pipeline-gen-intelligence/`

Retired Pony/VLM-era auto-correlation stack. The on-disk DB (`gen_intelligence.db`) is empty and **not** review SoT.

| Script | Role |
|--------|------|
| `insight_daemon.py` | ingest / correlate / watch CLI |
| `correlation_engine.py` | feature correlation |
| `gen_intelligence_db.py` | SQLite schema |
| `gen_insight_mcp.py` | MCP findings surface |
| `feature_extractor.py` | PNG param features for ingest |

## Live replacements

- Human / matrix conclusions: `.75_Manual_Analysis/matrices/*/GRADES.md`, `PICKS.json`
- Persona + gallery: Atlas Viewer (`:8000`)
- Promoted keepers: `library/findings.jsonl`, cookbooks

`mastery_loop.py` and `pipeline.py` still reference this stack; do not run their ingest paths until re-wired or archived.