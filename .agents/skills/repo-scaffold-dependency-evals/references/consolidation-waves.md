# Consolidation waves (template)

Copy into `docs/retired/YYYY-MM-DD_<surface>.md` and check boxes as you go.

## Wave A — Pre-stack manifests

- [ ] Identify `nsfw_*`, Pony checkpoint JSON, ethnicity lexicon not on `MODEL_HOSTS`
- [ ] Move to `archive/retired_2026-11-28_pre-krea2/pipeline-scripts-manifests/`
- [ ] Retired doc + `CURRENT_STACK` row

## Wave B — Legacy queue CLIs

- [ ] `rg` `scripts/queue_` and `drain.py` callers
- [ ] Archive scripts; leave matrix specs in place
- [ ] Document Krea replacement (`run_focus_matrix` or Director Notes pilots)

## Wave C — Matrix evidence families

- [ ] Tag boards in `matrices/INDEX.md` (completed historical vs provisional)
- [ ] Update `sweeps/ARCHIVE_EVIDENCE_MAP.md`
- [ ] No folder moves unless paths reconciled in `run_index`

## Wave D — Cookbooks / checkpoint cards

- [ ] `cookbooks/checkpoints/INDEX.md` — live vs historical rows
- [ ] Remove "active Triad" language when weights purged

## Wave E — Workflows & scaffolds

- [ ] `workflows/README.md` — UI template vs matrix runtime
- [ ] `docs/MATRIX_SCAFFOLD_AND_SCORE.md` — `_gen_*` table

## Wave F — One-off scouts / motion

- [ ] Archive to `pipeline-oneoff-scouts/`, `wan-motion-batch/`

## Wave G — Score importers

- [ ] Archive `_score_*.py` + tests
- [ ] `SCORES.json` stays as historical input

## Wave H — DB policy (miga / gen_intelligence)

- [ ] `record_miga=False` default; `--miga` flag
- [ ] Retire gen stack; `findings_registry.json` statuses