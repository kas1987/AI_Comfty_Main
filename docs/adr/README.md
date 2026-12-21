# Architecture decision records — D:\.000_CUI

`docs/adr/` records decisions this runtime hub owns: which host renders a lane, what a
generation run pins, and where this repository's job stops and a sibling's starts.
Numbers are qualified by folder in prose: write
`docs/adr/0002-bust-gravity-generation-cells-and-framing.md`, never an unqualified
number when a sibling sequence could apply.

Sibling homes that outrank this repo on their own subjects:

| Subject | Owner | Sequence |
|---|---|---|
| Bust-gravity measurement math, range matrix, compliance curve, sweep, pixel challenges | `D:\.101_Persona_Metadata_Atlas\docs\adr\` | ADR-0028 – ADR-0034 |
| Calibration ledger writer and schema (`cui_realism_calibration.db`) | `D:\.102_Chromatic_Tele\.70_NSFW_Pipeline\docs\adr\` | 0001, 0006, 0008 |

| Record | Subject | Status/date/owner evidence |
|---|---|---|
| `docs/adr/0001-fresh-git-baseline.md` | Fresh git baseline (governance-only object store) | Accepted 2026-11-21; see record |
| `docs/adr/0002-bust-gravity-generation-cells-and-framing.md` | Bust-gravity generation cells, framing anchors, and prompt targets | Accepted 2026-12-21; User + Agent (Gemini Math review 2026-12-19); run-spec validator landed, GPU cohort render not run |
| `docs/adr/0003-calibration-cohort-runs-pin-their-renderer.md` | A calibration cohort run pins its renderer; a retarget is a new run row | Accepted 2026-12-21; User + Agent (Gemini Math review 2026-12-19); pin validator and hash replay-check landed, GPU re-render not run |
| `docs/adr/0004-bust-gravity-boundary-for-the-generation-lane.md` | Bust-gravity boundary: render inputs here, math in .101, ledger in .102 | Accepted 2026-12-21; User + Agent (Gemini Math review 2026-12-19); generation-boundary audit landed |
| `docs/adr/0005-workflow-library-lanes-and-museum-placement.md` | Workflow lanes, museum placement, production audit scope | Accepted 2026-12-21; User (auto-accept recommended) + Agent; see record |
| `docs/adr/0006-krea2-quick-loop-templates-and-seams.md` | Krea-2 quick-loop templates (`Studio/Templates/`) and interjection seams | Accepted 2026-12-21; User (auto-accept recommended) + Agent; see record |
| `docs/adr/0007-weight-download-integrity-boundary.md` | Verify queued weights before publication | Accepted 2026-12-21; implemented, expanded sidecar suite has an unavailable optional dependency |

## Template

Start from [`ADR_TEMPLATE.md`](ADR_TEMPLATE.md). Preserve unknown metadata as
`Not recorded`; do not invent an owner or decision date. Use `Accepted`,
`Proposed`, `Deprecated`, or `Superseded` only when supported by a recorded
decision. A claim that can drift names its time scope or the command that measures
it. Run `python scripts/audit_adrs.py --strict` before committing a new record; it
checks the Status header, this catalog, and that any `scripts/` or `docs/` path a
record names exists.
