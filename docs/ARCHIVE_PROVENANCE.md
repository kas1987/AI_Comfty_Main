# `archive/` — the provenance layer, audited

`D:\.000_AI\archive\` is the repo's retirement and provenance layer: manifests for purged weights,
retired aliases, and quarantined root scratch. `CLAUDE.md` lists it in the Directory Map and eight
tracked documents cite specific files inside it.

**On 2026-11-22 that directory did not exist on disk**, and because `.gitignore` excludes it, git
never had a copy either. This page is the tracked index of what the documents claim belongs there and
what is actually present, so the gap is recorded instead of silently re-cited.

## Status

| | |
|---|---|
| `D:\.000_AI\archive\` present | Yes — recreated 2026-11-22 (`root_scratch_2026-11-22/`) |
| `archive/retired_2026-11-22/` present | **No** |
| `archive/legacy_pipeline_scripts_2026-10-19/` present | **No** |
| `archive/root_scratch_2026-11-21/` present | **No** |
| Tracked by git | **No** — `.gitignore` line 42 ignores `archive/` |
| `TECH_ASSETS.md` line 53 claim | "0.54 MB · 78 files · **Keep — it is the provenance layer**" |

## How this was established

Reproducible on this workstation; every command below is read-only.

```bash
Test-Path D:\.000_AI\archive               # -> False (before this page's own directory was created)
git ls-files archive/                      # -> (empty)  archive/ is git-ignored
git grep -n "archive/" -- '*.md'           # -> the citations tabulated below
```

No copy was found in `D:\_QUARANTINE_2026-11-22_tier1\` (which holds `.80_DBs` pre-change backups,
`.agents` transcripts and `models-docs`), nor anywhere else under `D:\.000_AI`. The contents are
**not recoverable from this repo**; they were never committed, so there is no git history to restore
from.

## What the tracked documents cite

| Path cited | Cited by | Present |
|---|---|---|
| `archive/retired_2026-11-22/MANIFEST.csv` (244 rows: SDXL/Pony/CyberRealistic) | `MODEL_HOSTS.md` 96, `TECH_ASSETS.md` 473, `CLAUDE.md` 57 | No |
| `archive/retired_2026-11-22/SAM2_WEIGHTS_2026-11-22.csv` | `COMFYUI_HUB.md` 82, `TECH_ASSETS.md` 514, `Setup_ComfyUI_Art_Dev.ps1` 102 | No |
| `archive/retired_2026-11-22/LEGACY_COMFYUI_SALVAGE_2026-11-22.csv` (231 SHA-256 rows) | `TECH_ASSETS.md` 281 | No |
| `archive/retired_2026-11-22/ALIAS_90_PIPELINE_2026-11-22.md` | `TECH_ASSETS.md` 285, `.gitignore` 20 | No |
| `archive/retired_2026-11-22/HF_PRUNE_2026-11-22.csv` | `TECH_ASSETS.md` 364 | No |
| `archive/retired_2026-11-22/QWEN_TTS_DEDUPE_2026-11-22.csv` | `TECH_ASSETS.md` 372 | No |
| `archive/legacy_ComfyUI_salvage/` (purged; 231 files) | `COMFYUI_HUB.md` 80 | No (purge intended) |
| `archive/legacy_pipeline_scripts_2026-10-19/` | `CLAUDE.md` 100 | No |
| `archive/root_scratch_2026-11-21/` | `REPO_STATUS.md` 20, `docs/D_DRIVE_CLEANUP_BACKLOG.md` 8 | No |
| `archive/root_scratch_2026-11-22/` | this page | **Yes** |

## What is present

```
archive/
└── root_scratch_2026-11-22/
    ├── README.md
    ├── _tmp_catalog_probe.py
    └── _tmp_catalog_prune.py
```

Both scripts were moved out of the repo root on 2026-11-22 to satisfy `REPO_STATUS.md` rule 6. They
resolved their subject via `Path(__file__).resolve().parent`, so they do not run from here — the
relocation is a retirement. See `archive/root_scratch_2026-11-22/README.md`.

## What the loss does and does not affect

**Not affected — verified 2026-11-22.** The `archive` *media* fallback used by
`comfyui_harness/media_resolve.py` is a different tree, and it is healthy:

| Constant (`D:\.102_Chromatic_Tele\.70_NSFW_Pipeline\scripts\db_paths.py`) | Path | Present |
|---|---|---|
| `ARCHIVE_OUT` | `D:\.000_AI_Studio_Lib\media\archive\pipeline_migration_2026-10-13\.01_OUT` | Yes |
| `LEGACY_MATRIX_OUT` | `D:\.000_AI\.20_Matrix_Seeds\_OUT` | No — wiped 2026-10-28, intended |
| `PIPELINE_ARCHIVE_OUT` | `D:\.102_Chromatic_Tele\.70_NSFW_Pipeline\archive\.01_OUT` | No — dropping it is documented in `db_paths.py` |

No code reads the repo-root `archive/`; it is documentation and evidence only. Nothing runs differently
because it is missing.

**Affected.** The retirement decisions cannot be audited. A reader told "244 files, 39.03 GB purged,
inventory at `archive/retired_2026-11-22/MANIFEST.csv`" has no way to see the rows. The same applies to
the 231-row salvage manifest and the Qwen-TTS hardlink de-duplication record. `TECH_ASSETS.md` counts
`archive/` in its disk table, so that row overstates what is on disk.

## Why CI stayed green while 18 citations pointed at nothing

`scripts/check_knowledge.py` resolves links with `LINK_RE`, which matches markdown links only:

```python
LINK_RE = re.compile(r"\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
```

Every `archive/...` citation in this repo is written as a backticked code span, not a markdown link, so
the link gate never sees them. The gate is not wrong — it just cannot check this class of claim. Making
it check them would fail the build on all 18 paths today.

## Rules from here

1. `archive/` stays git-ignored (it held a 24.5 MB salvage tree once); **this page is the tracked
   record**. When a manifest is created, either commit it under `docs/` or add a row here.
2. Do not cite an `archive/` path that has not been confirmed to exist. Confirm with `Test-Path`.
3. A retirement is not complete until its manifest lives somewhere a clone can reach.
4. If the 2026-11-22 manifests are recovered from another machine or a backup, restore them to
   `archive/retired_2026-11-22/` and update the *Present* column above.
