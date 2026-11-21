# D: drive cleanup backlog (2026-11-21)

From portfolio path unification + explore subagent survey. **Reversible slices only** until explicitly approved for destructive git/media work.

## Done this session

- Unified `scripts/db_paths.py` + `comfyui_harness.paths` (single seam); tests `comfyui_harness/tests/test_portfolio_paths.py`
- Root `D:\.000_AI` scratch quarantine (`archive/root_scratch_2026-11-21/`)

## Ranked next slices

| # | Slice | Leverage | Risk |
|---|--------|----------|------|
| 1 | **Git pack diet** on `D:\.000_AI` (~245 GB `size-pack`) | Huge disk + agent context | Hard — needs `git filter-repo` plan + backup |
| 2 | **Path registry refresh** — `09_REGISTRY/WORKTREE_MAP`, `Studio_Lib/README`, PerfectLab cookbook paths | Stops ghost paths | Low — docs/JSON only |
| 3 | **Runtime cache relocation** — `LMStudio/`, `HuggingFace/`, `Ollama/` off hub root → `D:\DevTools\Cache` + junctions | ~70 GB off code tree | Medium — env + launcher updates |
| 4 | **Legacy `.20_Matrix_Seeds\_OUT`** (179 files) → Studio archive quarantine | One output seam | Low — move, don't delete |
| 5 | **Model catalog reconcile** — `refresh_model_index.py` + drop stale `.01_Best` refs | Routing accuracy | Low |
| 6 | **Atlas quarantine** `D:\.101_...\ _quarantine` (~17 GB) | Space | Medium — DATA_RELIANCE review |

## Ecosystem map (keep split)

| Path | Role |
|------|------|
| `D:\.000_AI` | Runtime hub |
| `D:\.000_AI_Studio_Lib` | Generated media SoT |
| `D:\.000_AI_LoRA_Lab` | Training data (gitignored bulk) |
| `D:\.101_Persona_Metadata_Atlas` | PROFILE / persona SoT |
| `D:\DevTools`, `D:\Environments` | Machine caches |

Full survey detail lives in agent transcript 2026-11-21 (explore subagent).