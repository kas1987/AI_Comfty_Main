# ADR 0005: Workflow library lanes, museum placement, and production audit scope

- **Status:** Accepted
- **Implementation:** Done (tracked repo + 2026-12-21 relocation of `workflows/_archive/` on disk)
- **Verified by:** `python scripts/audit_workflows.py --production --offline` (when Art was last up), `pytest scripts/hub_tests/test_audit_workflows.py`, `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-21
- **Decision owners:** User (auto-accept recommended) + Agent
- **Supersedes:** None

## Context

The ComfyUI workflow browser lists every JSON under `user/default/workflows/`. A sibling
**museum tree** (`workflows_archive_2026-12-09/`) hides retired Pixaroma episodes from the
sidebar, but graphs under `workflows/_archive/` and under `Reference/retired-catalogs/` remain
visible and often audit `BROKEN`. Operators and agents then read “35 broken graphs” as “the hub
is down” even when Krea **production lane** graphs (`Studio/StudioShoot/`) are mostly `OK`.

Offline audit on 2026-12-21 (`scripts/artifacts/workflow_audit_2026-12-21.json`, cache age
~271 h): 91 graphs under `workflows/` — 45 `OK`, 35 `BROKEN`, 7 `WARN`. Within
`Studio/StudioShoot/`: 11 `OK`, 7 `BROKEN` (mostly missing `LoadImage` plates), 1 `WARN`.
`docs/WORKFLOW_LIBRARY.md` still described the 2026-12-09 consolidation (63 graphs, 13 broken)
and did not include the `MOSS/`, `Cleanup/`, or in-tree `_archive/` lanes.

Vocabulary for **workflow lane**, **production lane**, **museum tree**, and **workflow verdict**
lives in [`docs/comfyui/GLOSSARY.md`](../comfyui/GLOSSARY.md) (2026-12-21).

## Decision

1. **Three visibility classes**
   - **Production lanes** (sidebar on, shoot-ready intent): `Studio/StudioShoot/`, `Studio/Chromatic_Studio/`, `MOSS/`, `Cleanup/`, `Bench/Sliders/`. (Other `Bench/` subfolders may be red and are not in `--production`.)
   - **Reference** (`Reference/`): provenance and one-offs; not production.
   - **Museum** (sidebar off): sibling folders `workflows_archive_*` only. In-tree `workflows/_archive/` is **misplaced museum** and must be relocated, not treated as production.

2. **Museum placement** — Move `workflows/_archive/` into the newest sibling
   `workflows_archive_YYYY-MM-DD/dead_pile/` (append to `MANIFEST.md`). Do not delete graphs.
   ComfyUI-Art is git-ignored; relocation is an operator action recorded here and in
   `WORKFLOW_LIBRARY.md`, not a tracked commit.

3. **Audit scope** — `scripts/audit_workflows.py` defaults to `user/default/workflows/` only
   (not the 2026-12-09 cut pile). `--production` audits only production-lane prefixes. CI and
   `check_knowledge.py` do **not** fail on full-library `BROKEN` counts; hygiene is workstation
   maintenance (`docs/WEEKLY_MAINTENANCE.md` / session end optional audit).

4. **Verdict semantics** — `BROKEN` on a missing `LoadImage` plate means “pick a plate on open”
   unless the graph is tagged production and the plate is documented in `WORKFLOW_LIBRARY.md` golden
   path. Missing node classes or missing weights remain hard `BROKEN`.

5. **Retired-family warnings** — Substring `juggernaut` must not `WARN` on live MOSS filenames
   (e.g. `juggernaut_moss_*`). SDXL-era retired families stay `WARN` per `AGENTS.md`.

## Grilling decisions (auto-accepted)

- **Decision owners:** User (auto-accept recommended) + Agent
- **Q1 — Museum inside `workflows/`?** Relocate to sibling archive. *Rationale:* sidebar signal matches 2026-12-09 pattern. *Rejected:* keep `_archive/` visible for “discovery.”
- **Q2 — CI gate on all graphs?** No; `--production` for human/agent checks only. *Rationale:* Bench/Reference red nodes are tolerated. *Rejected:* fail CI on any `BROKEN`.
- **Q3 — Include `Bench/` in production audit?** No — production prefixes exclude generic `Bench/`; StudioShoot and MOSS lanes only plus Chromatic_Studio, Cleanup, `Bench/Sliders/`. *Rationale:* Pixaroma tutorials drift by design. *Rejected:* entire tree in `--production`.
- **Q4 — Fix MOSS Flux2 VAE in this ADR?** Document as follow-up repair wave (retarget VAE widgets), not block acceptance. *Rationale:* separate weight surgery from library governance. *Rejected:* bundle MOSS retarget into ADR 0005 implementation.

## Consequences

- Agents run `python scripts/audit_workflows.py --root workflows --production` before blaming hub
  weights; full-tree audits remain available for library hygiene sessions.
- `WORKFLOW_LIBRARY.md` must be refreshed when lanes or golden-path lists change (not only after
  mass retarget).
- Future knowledge-gate hook may add optional `--production` fail; out of scope until a stable
  golden list lives in tracked docs.

## Validation

```text
pytest scripts/hub_tests/test_audit_workflows.py -q
python scripts/audit_adrs.py --strict
python scripts/audit_workflows.py --offline --production --only-broken
```

After relocating in-tree museum graphs, full-tree broken count should drop by the number of files
moved (~7 MOSS import graphs under `_archive/MOSS_2026-12-20/` as of 2026-12-21).