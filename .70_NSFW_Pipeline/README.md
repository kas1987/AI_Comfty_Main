# `.70_NSFW_Pipeline` — ComfyUI generation pipeline

Specialist generation, review, and training workflows that use the shared ComfyUI runtime and model inventory. Read the owner documents below before editing a subsystem; this page is navigation, not a second copy of their procedures.

## Start here

- [`AGENTS.md`](AGENTS.md) — project rules, runtime workflow, and refactor status.
- [`CONTEXT.md`](CONTEXT.md) — terms and operational context.
- [`COMFYUI_HUB.md`](../COMFYUI_HUB.md) — shared runtime and service entry points.
- [`FOLDER_INVENTORY.md`](FOLDER_INVENTORY.md) — folder ownership, status, and consolidation register (waves A–D, 2026-11-30).
- [`docs/retired/`](../docs/retired/) — pre-Krea script and cache retirement index.
- [`docs/MATRIX_SCAFFOLD_AND_SCORE.md`](../docs/MATRIX_SCAFFOLD_AND_SCORE.md) — `run_focus_matrix.py` vs `_gen_*` scaffolds.
- [`DATA_RELIANCE.md`](DATA_RELIANCE.md) — cross-project source-of-truth and dependency map.

## Resource owners

| Resource | Owner / index |
|---|---|
| Persona identity and profiles | [`ATLAS.md`](ATLAS.md) → `D:\.101_Persona_Metadata_Atlas` |
| Pipeline taxonomy and bridge contracts | [`.01_Taxonomy/README.md`](.01_Taxonomy/README.md) |
| Operational databases | [`db/README.md`](db/README.md) and [`scripts/db_paths.py`](scripts/db_paths.py) |
| Reusable findings and learning notes | [`library/LIBRARY.md`](library/LIBRARY.md), [`library/learning/INDEX.md`](library/learning/INDEX.md), and [`FINDINGS_INDEX.md`](FINDINGS_INDEX.md) |
| Cookbooks and playbooks | [`manual_analysis/cookbooks/INDEX.md`](manual_analysis/cookbooks/INDEX.md) |
| Matrices, character cards, and review evidence | [`manual_analysis/`](manual_analysis/) — use its local indexes and evidence closeout |
| Character LoRA training | [LoRA Lab training guide](../../.000_AI_LoRA_Lab/docs/training/README.md) |
| Local training data | `D:\.000_AI_LoRA_Lab\data\training\` (ignored media); workflow starts at [Lab training guide](../../.000_AI_LoRA_Lab/docs/training/README.md) |
| ComfyUI Hub | [`comfyui_harness/`](comfyui_harness/) — see [`docs/CURRENT_STACK.md`](../docs/CURRENT_STACK.md) |
| Historical outputs | [`../archive/`](../archive/) — retained outputs, not live generation targets |

## Routine checks

```powershell
python scripts/taxonomy_compat_check.py
python scripts/findings_status.py
```

For matrix CLI workflows, challenge runs, video extraction, or other subsystem procedures, follow the relevant section of [`AGENTS.md`](AGENTS.md) and its linked owner docs. Avoid copying those procedures into this landing page.

