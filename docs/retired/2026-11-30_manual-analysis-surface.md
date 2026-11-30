# Manual analysis surface (`.75_Manual_Analysis`)

**As of 2026-11-30.** Canonical home on disk; junction at `.70_NSFW_Pipeline/manual_analysis/`.
Both paths are **git-ignored** — policy and spine docs live in tracked `docs/` (this file, [`MANUAL_ANALYSIS_RELIANCE.md`](../MANUAL_ANALYSIS_RELIANCE.md), [`MATRIX_SCAFFOLD_AND_SCORE.md`](../MATRIX_SCAFFOLD_AND_SCORE.md)).

## What stays live

| Lane | Location | Runtime |
|------|----------|---------|
| Matrix review SoT | `matrices/<board>/MATRIX.json`, `GRADES.md`, `PICKS.json`, `LAST_RUN.json` | `run_focus_matrix.py` (`--miga` optional) |
| Krea checkpoint cookbook | `cookbooks/checkpoints/krea2_turbo/` | PLAYBOOK + Director Notes `queue_*.py` pilots |
| Klein / body / detail / eth cookbooks | `cookbooks/{body,detail,eth,lora}/` | Prompt doctrine; retarget weights via `MODEL_HOSTS.md` |
| Character evidence | `characters/`, `face_review/` | `face_card.py`, Atlas Viewer |
| Sweep evidence map | `sweeps/ARCHIVE_EVIDENCE_MAP.md` | Inventory only — not a score DB |
| Board inventory | `matrices/INDEX.md` | Human-maintained; run_index cross-ref |

## Historical — retain, do not re-queue on Pony/CRP

| Lane | Treatment |
|------|-----------|
| `matrices/bsy_pro_*`, `bsy_pro_cast_*` | Completed Pony-era screens; drains archived — [`2026-11-30_pipeline-legacy-queues.md`](2026-11-30_pipeline-legacy-queues.md) |
| `matrices/crp_*`, Pony-tagged boards | Grade files are evidence; new runs need Krea retarget in `MATRIX.json` |
| `cookbooks/checkpoints/crp_v17`, `crp_v18`, `perfection_ilxl`, `pony_*`, `yogi_pony_v65` | **Historical cards** — weights purged 2026-11-22; read for prompt/NEG lessons only |
| `workflows/*.json` (SDXL/CRP defaults in README) | UI templates under `ComfyUI-Art/.../MatrixSeeding/`; regenerate via `_gen_manual_*` only when deliberately maintaining legacy templates |
| `workflows/` + `scripts/_gen_maja_kira_*` | **Scaffold** — emits matrix JSON; queue via `run_focus_matrix.py` |
| Root ledgers (`BSY_PRO_SCREEN.md`, old triad logs) | Context; not routing |

## Not SoT

| Store | Role |
|-------|------|
| `miga.db` | Optional audit with `--miga` — [`2026-11-30_miga-optional-audit.md`](2026-11-30_miga-optional-audit.md) |
| `gen_intelligence.db` | Retired — [`2026-11-30_gen-intelligence-layer.md`](2026-11-30_gen-intelligence-layer.md) |
| `run_index.db` | Frozen projection / link index; not live queue state |
| `archive/.01_OUT/` | Artifact lanes — see `sweeps/ARCHIVE_EVIDENCE_MAP.md` |

## Consolidation waves (2026-11-30)

- **Wave C:** BSY Pro matrix family documented in `ARCHIVE_EVIDENCE_MAP.md` + `matrices/INDEX.md`.
- **Wave D:** Checkpoint cookbook index retagged — live host = `krea2_turbo`; Triad/CRP cards historical.
- **Wave E:** `workflows/README.md` + `SURFACE_MANIFEST.md` distinguish matrix runtime vs manual Comfy templates vs Director Notes pilots.

Do not bulk-delete matrix folders without `run_index` and `FINDINGS_INDEX` reconciliation.