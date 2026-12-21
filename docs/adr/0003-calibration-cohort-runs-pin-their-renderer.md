# ADR 0003: A calibration cohort run pins its renderer; a retarget is a new run row

- **Status:** Accepted
- **Implementation:** Done (`scripts/calibration_run_spec.py` pin check and hash replay-check; GPU re-render not run)
- **Verified by:** `python scripts/calibration_run_spec.py validate`, `python scripts/calibration_run_spec.py replay-check`, `pytest scripts/hub_tests/test_calibration_run_spec.py`, `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-19
- **Decision owners:** User + Agent (Gemini Math review, 2026-12-19; accepted 2026-12-21)
- **Supersedes:** None

## Context

A generated still is only useful as extractor calibration if the still can be
tied to the recipe that rendered it. The `.102`-written store already carries the
columns for that (`cui_execution_run`, `cui_generated_still`,
`cui_realism_calibration.sql`). The archived 2026-11-20 cohort `lusty_q4` used
them: checkpoint `Lusty_Krea-2_NSFW-Q4_K_M.gguf` with SHA-256 `e2777c82…`,
`euler` / `simple`, 8 steps, CFG 1.0, 1024×1024 (`side-tight`) and 1024×1536
(`front-cal`), seeds 42042–42045 per cell, a `workflow_hash` per run, and
`still_id` equal to the still's file SHA-256.

That renderer is already gone from this shelf. The 2026-12-09 workflow repair
([`docs/WORKFLOW_LIBRARY.md`](../WORKFLOW_LIBRARY.md)) records that
`Lusty_Krea-2_NSFW-Q4_K_M.gguf` was deleted and that the 6 graphs that asked for
it were repointed to `lustify-v10-krea-turbo-fp8.safetensors` — a **different
file** (`8,316,720,448 B / e2777c82…` against `8,311,164,960 B / 29de9543…`), so
never a rename. The still media the rows point at (`media/.01_StudioShoot/NSFW/.15_Model_Lab/krea2_xy/.01_Hang_analysis/.03_v3/…`)
is absent from that original path on 2026-12-19. The 16 cohort PNGs (4 cells × 4 seeds) are
present under
`D:\.121_Studio_Media\.01_StudioShoot\nsfw\sweeps\2026-12\model_lab_krea2_xy\01_hang_analysis\03_v3\`
(`01_stand_side_tight`, `02_stand_front_cal`, `03_lean_front_cal`, `04_all_fours_side_tight`).
The 2026-12-18 dedupe folder
`D:\.121_Studio_Media\archive\_dedupe_2026-12-18\NSFW\.15_Model_Lab\krea2_xy\.01_Hang_analysis`
holds no `lusty_q4` PNGs.
On the other hand, renderer determinism is testable on this stack: the prompt
benchmark recorded that replay of a fixed recipe produced identical RGB pixels
([`ComfyUI-Art/library/PROMPT_BENCHMARK.md`](../../ComfyUI-Art/library/PROMPT_BENCHMARK.md)).

Without a rule, the 2026-12-09 retarget becomes a silent substitution: the next
session re-renders "the lusty_q4 cohort" on lustify-v10 and compares it to rows
rendered by a file that no longer exists.

## Decision

1. **A cohort is reproducible only from its run row.** The row pins checkpoint
   file name **and** SHA-256, LoRA stack, sampler, scheduler, steps, CFG,
   width/height, workflow hash, seed list, cell key, and the contract versions
   it targets (the `.101` cell registry / gravity policy version and the `.102`
   calibration schema version). A row missing any pin is a render log, not a
   calibration cohort.
2. **A deleted or retargeted host is never substituted silently.** The
   2026-11-20 cohort's checkpoint is not on disk; the retarget to
   `lustify-v10-krea-turbo-fp8.safetensors` is a new run row with the new SHA,
   and the old row is never rewritten. It is marked not re-renderable on this
   shelf. A precision swap on the same Civitai modelVersionId is still a new run
   row, noted as a precision swap.
3. **Seeds are the replay receipt.** One pinned cell at its pinned seed and
   recipe is re-rendered and compared by file SHA-256 against `still_id`. A
   mismatch means the renderer changed (driver, node pack, sampler build); it is
   recorded against the run as a named finding, never smoothed over and never
   "fixed" by replacing the stored row. Until a GPU re-render is possible, the
   CPU `replay-check` compares supplied still files to the stored receipt and
   names `replay_hash_mismatch`, `replay_media_absent`, or
   `host_not_rerenderable`.
4. **The store is a run artifact and stays with its writer.** `cui_realism_calibration.db`
   is written by `D:\.102_Chromatic_Tele\.70_NSFW_Pipeline\scripts\cui_realism_calibration.py`
   and read by `.101` (`D:\.101_Persona_Metadata_Atlas\scripts\schema_catalog.py`;
   its test fixture clones the DDL). This hub records render inputs and does not
   move, restore, or re-home
   the database. The 2026-12-19 archive of the `.101` copy
   (`_archive/db_folder_cleanup_2026-12-19/ownerless-dbs/`) is `.101`'s
   disposition, noted here so the next session does not restore it unasked.
5. **Weights stay single-homed.** A cohort rendered on a current host cites the
   host through [`MODEL_HOSTS.md`](../../MODEL_HOSTS.md); a weight named only by
   a run row and absent from the host table is retired, not restorable.

## Consequences

- A run spec plus its run row is the generation lane's calibration ledger entry;
  `.101` sweep rows (ADR-0031 there) can cite cohort, checkpoint, and policy
  version because the pins exist.
- A cohort rendered on a retired host stays readable and stays citable; it is
  simply not re-renderable, which is a fact to record rather than a defect.
- No column is added in this repository (ADR 0004); the ADR binds the renderer to
  fill the columns the `.102` schema already has.
- Live GPU replay of one pinned cell stays a later workstation step. The pin
  validator and hash receipt check are the landed implementation.

## Validation

- Existing: `python scripts/audit_workflows.py` (graphs and weight paths
  resolve), `python scripts/check_knowledge.py` (host citations),
  `python scripts/audit_adrs.py --strict`.
- Read-only query of the archived store on 2026-12-19 returned the pins quoted
  above (4 runs, 16 stills, 140 metric rows); re-query before quoting as current.
- Hermetic test: `python scripts/calibration_run_spec.py validate` rejects a run
  without checkpoint SHA, seed list, or contract version.
  `python scripts/calibration_run_spec.py replay-check` reports a hash mismatch
  as `replay_hash_mismatch`. Suite: `pytest scripts/hub_tests/test_calibration_run_spec.py`.
  The GPU re-render of one pinned cell remains unrun while another holder owns
  the 4070.
