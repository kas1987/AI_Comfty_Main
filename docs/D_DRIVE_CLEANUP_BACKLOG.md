# D: drive cleanup backlog (2026-11-21)

From portfolio path unification + explore subagent survey. **Reversible slices only** until explicitly approved for destructive git/media work.

## Done this session

- Unified `scripts/db_paths.py` + `comfyui_harness.paths` (single seam); tests `comfyui_harness/tests/test_portfolio_paths.py`
- Root `D:\.000_AI` scratch quarantine (`archive/root_scratch_2026-11-21/`)
- Registry: `09_REGISTRY/09.03_WORKTREE_MAPS/09.03.01_WORKTREE_MAP.json` folded into `PROJECT_INDEX.json` (`allowDirectories` resynced, 14 absent entries dropped) and removed — 2026-11-22

## Done — 2026-11-22 root tidy

- **Root scratch cleared.** `_tmp_catalog_probe.py` and `_tmp_catalog_prune.py` → `archive/root_scratch_2026-11-22/` (rule 6). The repo root now holds tracked hub docs/config only; `git status` reports no root-level entry.
- **`archive/` recreated and audited.** It did not exist on disk, though 18 citations across 8 tracked documents pointed into it — and `.gitignore` had never let git hold a copy, so there was nothing to restore. Audit, per-citation status, and the CI blind spot that hid it: [`ARCHIVE_PROVENANCE.md`](ARCHIVE_PROVENANCE.md).
- **`D:\` root junk quarantined** → `D:\_QUARANTINE_2026-11-22_root-junk\` with a `MANIFEST.csv`. Three 0-byte strays (`.invalid`, `.noop`, `.placeholder`); the real filenames carry a **leading space**, so `D:\.invalid` never resolved even though `Get-ChildItem` listed it. Unreferenced in tracked docs and code.
- **Root `.pytest_cache/` removed** — regenerable, and already gitignored.
- **`logs/` added to `.gitignore`.** `CLAUDE.md` already described `logs/` as git-ignored; it was not.
- **Stale citation fixed.** `REPO_STATUS.md` rule 6 pointed at `archive/root_scratch_2026-11-21/`, which does not exist; it now names `2026-11-22/` and links the audit.
- **Out of scope, judged safe:** the `archive` *media* fallback is a different tree and is healthy — `ARCHIVE_OUT` (`D:\.117_Studio_Lib\media\archive\pipeline_migration_2026-10-13\.01_OUT`) exists. Nothing reads the repo-root `archive/`.

### Left deliberately

- `D:\All CUI.code-workspace` (96 B) stays. Its `"path": "."` resolves to `D:\`, so relocating it changes its meaning; its second root `E:/Atlas_Vids` no longer exists, making it a deletion candidate only on owner approval.
- The `D:\` sibling trees (`.117_Studio_Lib`, `.003_LoRA_Lab`, `.101…`, `.104…`, `.105…`, `DevTools`, `Environments`) remain split roots (2026-12-01 soft-rename added hidden compat junctions `.000_AI_Studio_Lib` / `.000_AI_LoRA_Lab` so the 23 `../.003_LoRA_Lab/docs/training/` links resolve cleanly). See the ecosystem map below.


## Ranked next slices

| # | Slice | Leverage | Risk |
|---|--------|----------|------|
| 1 | **Git pack diet** on `D:\.000_AI` (~245 GB `size-pack`) | Huge disk + agent context | Hard — needs `git filter-repo` plan + backup |
| 2 | **Path registry tail** — `Studio_Lib/README`, PerfectLab cookbook paths (worktree map done 2026-11-22) | Stops ghost paths | Low — docs only |
| 3 | **Runtime cache relocation** — `LMStudio/`, `HuggingFace/`, `Ollama/` off hub root → `D:\DevTools\Cache` + junctions | ~70 GB off code tree | Medium — env + launcher updates |
| 4 | **Legacy `.20_Matrix_Seeds\_OUT`** (179 files) → Studio archive quarantine | One output seam | Low — move, don't delete |
| 5 | **Model catalog reconcile** — `refresh_model_index.py` + drop stale `.01_Best` refs | Routing accuracy | Low |
| 6 | **Atlas quarantine** `D:\.101_...\ _quarantine` (~17 GB) | Space | Medium — DATA_RELIANCE review |
| 7 | **Recover or retire the `retired_2026-11-22/` manifests** — 18 citations, 0 files on disk | Provenance integrity | Low — copy from a backup machine, or drop the citations ([`ARCHIVE_PROVENANCE.md`](ARCHIVE_PROVENANCE.md)) |

## Ecosystem map (keep split)

| Path | Role |
|------|------|
| `D:\.000_CUI` | Runtime hub (`ComfyUI-Art`, `Models`, `TTS`, `tools/`, `.80_DBs/audit_telemetry/`; compat junction `D:\.000_AI`) |
| `D:\.102_Chromatic_Tele` | Metadata lab (`.01_Taxonomy`, `.70_NSFW_Pipeline`, `.75_Manual_Analysis`, `.74_Voice_Vault`, `.72_Lab_Scripts`, lab `.80_DBs/`) — split 2026-12-01 ([`2026-12-01_lab-split.md`](retired/2026-12-01_lab-split.md)) |
| `D:\.117_Studio_Lib` | Generated media SoT (hidden compat junction `D:\.000_AI_Studio_Lib`) |
| `D:\.003_LoRA_Lab` | Training data (gitignored bulk; hidden compat junction `D:\.000_AI_LoRA_Lab`) |
| `D:\.101_Persona_Metadata_Atlas` | PROFILE / persona SoT |
| `D:\DevTools`, `D:\Environments` | Machine caches |

Full survey detail lives in agent transcript 2026-11-21 (explore subagent).