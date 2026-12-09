---
name: repo-scaffold-dependency-evals
description: >-
  Inventories a repo tree, classifies runtime vs scaffold vs dependency, runs
  consolidation waves with ADHD grilling for retire/keep decisions, writes tracked
  docs/retired policy, and splits git commits. Use when consolidating a surface,
  retiring pre-stack scripts, auditing script dependencies, evaluating scaffolds,
  or when the user mentions consolidation waves, dependency evals, or repo hygiene.
---

# Repo, Scaffold, Dependency Evals

Repeatable pass for runtime and lab surfaces (`D:\.000_CUI` runtime hub; `.70_NSFW_Pipeline` and `.75_Manual_Analysis` moved 2026-12-01 to `D:\.102_Chromatic_Tele`).

## When to load

- User wants the **same consolidation** applied to another tree.
- Before archiving or deleting scripts that may still be imported or linked from DBs/docs.
- After a checkpoint stack change (e.g. Krea-2) when indexes still say Pony/CRP is "active".

## Phase 0 — Anchor (5 min)

1. Read [`COMFYUI_HUB.md`](../../../COMFYUI_HUB.md), [`docs/CURRENT_STACK.md`](../../../docs/CURRENT_STACK.md), [`MODEL_HOSTS.md`](../../../MODEL_HOSTS.md) (and `D:\.102_Chromatic_Tele\AGENTS.md` when scoping metadata-lab trees).
2. Note **git plane**: is the tree tracked, junctioned, or git-ignored? If ignored, **tracked policy lives in `docs/`** only.
3. Run `python scripts/check_knowledge.py` once to see existing doc debt (do not fix unrelated links in the same pass unless blocking).

## Phase 1 — Inventory (15–30 min)

Produce or refresh a manifest table:

| Class | Meaning | Examples |
|-------|---------|----------|
| **Runtime** | Callable on current stack; writes SoT | `run_focus_matrix.py`, `act_sweep.py` |
| **Scaffold** | Regenerates specs/JSON; no Comfy queue | `_gen_maja_kira_*`, `_gen_manual_*` |
| **Pilot** | Ad-hoc queue; no matrix harness | `Director Notes/queue_*.py` |
| **Dependency** | Imported by runtime or tests | `comfyui_harness/*`, `db_paths.py` |
| **SoT file** | Human review truth | `GRADES.md`, `PICKS.json`, `findings.jsonl` |
| **Historical** | Evidence only; weights or spine retired | BSY Pro matrices, CRP cookbooks |
| **Orphan** | No inbound refs; safe archive candidate | old scouts, `_score_*` importers |

Commands (adjust roots):

```powershell
# Text references to a board or script name
rg -l "bsy_pro_drain|_score_breast" D:\.102_Chromatic_Tele\.70_NSFW_Pipeline D:\.102_Chromatic_Tele\docs D:\.000_CUI\docs

# Git-tracked deletes still pending
git ls-files --deleted

# SQLite inspection (surviving lab DBs under D:\.102_Chromatic_Tele\.80_DBs\)
sqlite3 D:\.102_Chromatic_Tele\.80_DBs\pipeline\exercises.db ".tables"
```

Record counts in a local `FOLDER_INVENTORY.md` or `SURFACE_MANIFEST.md` (on surface if git-ignored).

## Phase 2 — Dependency evals (20–40 min)

For each **archive candidate**, fill [references/dependency-eval-card.md](references/dependency-eval-card.md).

Minimum checks:

1. **Inbound grep** — repo `docs/`, `AGENTS.md`, `FINDINGS_INDEX.md`, harness tests.
2. **Outbound imports** — does removal break `pytest` or startup imports?
3. **DB linkage** — check surviving lab DBs under `D:\.102_Chromatic_Tele\.80_DBs\` (`miga.db`, `run_index.db`, `seed_library.db`, and `gen_intelligence.db` were retired 2026-12-01).
4. **Path junction** — `D:\.102_Chromatic_Tele\.70_NSFW_Pipeline\manual_analysis` vs `.75_Manual_Analysis`.
5. **Scaffold vs runtime** — document in `D:\.102_Chromatic_Tele\docs\MATRIX_SCAFFOLD_AND_SCORE.md`; never delete scaffold without noting matrix regen path.

**Fail closed:** if unsure, **retain on disk + mark historical** in `docs/retired/`, do not delete matrix folders.

## Phase 3 — ADHD grilling (10–20 min)

Use skill `adhd-grilling` with a fixed frontier for consolidation:

1. Runtime SoT after this pass?
2. Archive: move to `archive/retired_*` vs in-place historical?
3. DB writes: stop, optional, or frozen projection?
4. Git: one commit vs docs+code split?
5. git-ignored corpora: which indexes must be edited on disk?

Recommend defaults for `D:\.000_CUI` unless facts contradict:

- Review SoT = matrices (`D:\.102_Chromatic_Tele\.75_Manual_Analysis`) + Atlas + `findings.jsonl`
- miga / run_index / seed_library / gen_intelligence = retired 2026-12-01 (in-memory runs only)
- Pony/CRP = never resurrect in new prompts

Do **not** execute until user confirms the grilling summary.

## Phase 4 — Consolidation waves

Follow [references/consolidation-waves.md](references/consolidation-waves.md). Typical sequence:

| Wave | Action |
|------|--------|
| A | Retire pre-stack manifests / `nsfw_*` JSON |
| B | Archive legacy `queue_*` CLIs |
| C | Matrix families → historical evidence (in place) |
| D | Cookbook/checkpoint index retag |
| E | Workflows + scaffold docs |
| F–H | Scouts, score importers, miga/gen policy (pipeline done 2026-11-30) |

Deliverables per wave:

- `docs/retired/YYYY-MM-DD_<topic>.md`
- Update `docs/CURRENT_STACK.md` archive table
- Update surface `INDEX.md` / `README.md` (even if git-ignored)

Physical moves go under `archive/` (git-ignored); **deletions** of tracked files need `git add -u`.

## Phase 5 — Verify + commit

```powershell
python D:\.000_CUI\scripts\check_knowledge.py
python D:\.102_Chromatic_Tele\scripts\check_pytest.py --suite pipeline-scripts
```

**Commit split** (when user asks):

1. `chore(docs): …` — `docs/retired/*`, spine, deleted tracked scripts
2. `chore(harness): …` — runtime flags, tests

Never stage unrelated WIP. User must request push.

## Surface-specific anchors

| Surface | Manifest | Reliance doc |
|---------|----------|--------------|
| Pipeline | `D:\.102_Chromatic_Tele\.70_NSFW_Pipeline\FOLDER_INVENTORY.md` | `DATA_RELIANCE.md` |
| Manual analysis | `D:\.102_Chromatic_Tele\.75_Manual_Analysis\SURFACE_MANIFEST.md` | `D:\.102_Chromatic_Tele\docs\MANUAL_ANALYSIS_RELIANCE.md` |

## Anti-patterns

- Deleting matrix boards referenced by `findings.jsonl` / `MATRIX.json` without reconciliation.
- Calling `_gen_*` or retired `queue_*` the "matrix runner."
- Committing `.75_Manual_Analysis/` bulk content (ignored); commit **policy** in `docs/` only.
- Single mega-commit mixing taxonomy WIP with retirement.

## References

- [Consolidation wave template](references/consolidation-waves.md)
- [Dependency eval card](references/dependency-eval-card.md)
- Example retired policies: [`docs/retired/`](../../../docs/retired/) (hub) and `D:\.102_Chromatic_Tele\docs\retired\` (lab)