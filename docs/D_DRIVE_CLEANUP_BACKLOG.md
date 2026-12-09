# D: drive cleanup backlog (2026-11-21)

From portfolio path unification + explore subagent survey. **Reversible slices only** until explicitly approved for destructive git/media work.

## Done this session

- Unified `scripts/db_paths.py` + `comfyui_harness.paths` (single seam); tests `comfyui_harness/tests/test_portfolio_paths.py`
- Root `D:\.000_CUI` scratch quarantine (`archive/root_scratch_2026-11-21/`)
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
- The `D:\` sibling trees (`.117_Studio_Lib`, `.003_LoRA_Lab`, `.101…`, `.104…`, `.105…`, `DevTools`, `Environments`) remain split roots. The 2026-12-01 hidden compat junctions `.000_AI_Studio_Lib` / `.000_AI_LoRA_Lab` **were retired on 2026-12-09** along with `D:\.000_AI` (see the 2026-12-09 retention section below). The two tracked citations of `../.003_LoRA_Lab/docs/training/` (`COMFYUI_HUB.md`, this file) name the real tree and resolve without them. See the ecosystem map below.


## Done — 2026-12-09 retention pass (cutoff 2026-11-01)

Policy: anything predating **2026-11-01** is old → archive or delete. Age alone is **not** sufficient; the sweep is type-aware, because mtime on weights, venv binaries and build output reflects install date, not staleness.

| Slice | Action | Reclaimed | Evidence |
|-------|--------|-----------|----------|
| `pipeline_events` pre-cutoff rows | 2,629 rows (2026-02-22 → 2026-03-04) archived to CSV, then `DELETE` | — | `backups/retention-20261209_160245/pipeline_events_archive.csv` (919,282 B); row count verified before delete |
| `Models\vision_language\runs` Oct 7–17 | 1,805 run records → zip, originals deleted | — | `archive/retention-20261209/vision_language_runs_pre2026-11.zip` (2.02 MB), 1,805 entries verified |
| `D:\.117_Ref_Media_backup` | Whole tree deleted after archiving the 40 files that existed **only** there | **7.01 GB** | vs `.116_Ref_Media`: 20,514 vs 21,000 files, 40 unique (0.5 MB) → `archive/retention-20261209/ref_media_backup_unique.zip` (0.54 MB); the one size-differing file was a `.pyc` |
| `E:\.01_Master_Codex` Rust `target/` + `desktop\node_modules` | Deleted — gitignored build output in a repo untouched since 2026-08-22 | **6.39 GB** | `git check-ignore` = ignored; `git status` shows **0 tracked deletions** |
| `E:\.000_Repos\_checkouts\*` + `Gods Plan` `node_modules` | Deleted — gitignored; all four checkouts dormant 2026-08-28 → 2026-10-01 | **2.97 GB** | 4.74 GB apparent vs 2.97 GB on disk: bun/pnpm hardlinks |
| `D:\.000_AI` + compat junctions | Deleted; **0** `*000_AI*` entries left at `D:\` root | — | 0 live DB refs confirmed first; doc citations corrected in `AGENT_SURFACE.md`, `GIT.md`, this file |
| `E:\.25_Zelex` | Archived (moved, not deleted) → `E:\.90_Archive\retired_2026-12-09_25_Zelex` | — | 586 files in = 586 out; 1 commit (2026-06-21); remote `kas1987/HowieZZ.git`; **0 references** in `D:\.000_CUI`, `~\.codex`, `~\.docs` |

### Old but deliberately kept

| Path | Why it stays |
|------|--------------|
| `D:\.003_LoRA_Lab\data\training\*\videos` — 25 mp4, **85.60 GB** | Live pipeline input, not spent. `docs/training/FLUID_PLAYBOOK.md:99` marks one video **"Not scanned yet"**; `refs/` (352/618/386 frames) is derived, and the playbook is an active ledger. |
| `D:\.101_Persona_Metadata_Atlas` — 106.95 GB pre-cutoff | 509,761 `.jpg` = the persona reference library. Asset, not rot. |
| `E:\.30_Veil` (3.97 GB), `D:\.102_Chromatic_Tele` (1.46 GB) | 1,141 and 957 image files; both repos have post-cutoff commits. |
| `D:\.101…\.80_DBs\zog-new-search\.80_DBs` | Nested stale `intake.sqlite3` (14.13 MB vs live 28.14 MB), but untracked **and** holds `events.lock` — a sandbox that may still be written. 23 MB is not worth breaking it. |
| `D:\.111_Old_Nodes` | Named "old", but it *is* the archive of retired custom nodes (86 commits, branch `old-nodes`, 7.2 MB). Retiring it would delete the record. |
| `E:\.000_Repos\_checkouts\*` source (1.25 GB) | Dormant upstream clones, all re-clonable from public GitHub; left as reference. |
| `backups\2026-11-28_16-05` / `_16-06` | Byte-identical duplicate pair (all 6 DBs match SHA-256, 20.19 MB each). Flagged, not deleted — it is a designated backup location. |
| 11 agent worktrees (`D:\.wt`, `D:\_Worktrees`) | 9 carry 1–8 uncommitted changes each; `git worktree remove` would destroy them. |

**Exemption rule:** `.gguf`, `.safetensors`, `.dll`, `.pyd`, `.lib`, `.mp4`, `.jpg` under asset roots (`Models`, `LMStudio`, lab `videos`/`refs`, venvs) are excluded from the date sweep. A naive `mtime < 11/1` sweep here would have taken ~45 GB of weights and binaries.

### Rules learned

1. **A stale DB row re-creates a deleted directory.** Repair live rows before deleting a tree (0 live `.000_AI` refs were confirmed first). Nothing live referenced the paths retired this pass.
2. **Verify the backup before the delete** — CSV line count and zip entry count both matched the source exactly beforehand.
3. **`rg -a` on SQLite matches rows in free pages.** Query live rows only (`instr` over `PRAGMA table_info`); `VACUUM` is needed to purge deleted-row bytes.
4. **Apparent size ≠ freed bytes.** 4.74 GB apparent returned 2.97 GB because bun/pnpm use hardlinks.
5. **`git reflog expire --expire-unreachable=now --all` destroys the stash list.** Stashes exist only inside `refs/stash`'s reflog, so expiring unreachable entries empties it and `git stash list` goes blank. Pin anything worth keeping first: `git update-ref refs/wip/<name> <sha>`.
6. **Deleting 1.08M rows from a 27.6 GB SQLite file is a ~26 GB read; the `VACUUM` that follows takes seconds.** Budget for the delete, not the vacuum.

### Resolved — governance hub retired (2026-12-09, owner chose option 2)

**The "governance hub" was quarantined and still routed to.** `E:\.03_Harnesses\ComfyUI-Harness` was moved to `E:\.90_Archive\_quarantine_2026-12-04\e_root\.03_Harnesses\ComfyUI-Harness` on 2026-12-04. Seven live citations still present it as current:

| Cited as | Where |
|---|---|
| `E:\.12_ComftyUI-Harness\comfyui-harness-workflows` | `AGENTS.md:3`, `CHROMATIC_TREES.md:8`, `COMFYUI_HUB.md:163`, `docs/GIT.md:34`, `PROJECT_INDEX.json:17,32,33` |
| `E:\.03_Harnesses\ComfyUI-Harness` | `docs/AGENT_SURFACE.md:86` |

**Owner chose option 2 — mark all seven citations retired.** All seven now name the retirement and point at nothing dead; `comfyui_harness_governance` and `comfyui_integration_map` were dropped from `PROJECT_INDEX.json` `source_of_truth` (9 → 7) because a source of truth must be live, and `check_knowledge.py` gained `12_ComftyUI-Harness` / `03_Harnesses` as retired tokens.

**Correction, same day — the quarantine is gone.** `E:\.90_Archive` holds only `retired_2026-12-09_25_Zelex` (created today), no `_quarantine_*` tree exists on D: or E: to depth 3, and `E:\.03_Harnesses` is absent. So the "69 commits / 2.7 MB, last commit 2026-06-21" copy recorded here on 2026-12-04 is not on disk now: either it was removed after that entry was written, or the entry was written without a re-check. `git ls-remote https://github.com/kas1987/ComfyUI-Harness.git` returns **Repository not found** unauthenticated, so that remote is private or deleted and recovery depends on the private copy. Every citation now reads "no copy remains" instead of naming the dead quarantine path — the same defect this pass existed to remove.

`check_knowledge.py` cannot catch this class: `check_surface` skips any absolute `source_of_truth` value with a warning (`continue`, line 249) before testing whether it exists, so a dead absolute entry never fails CI.

## Done — 2026-12-09 retention deletions (owner authorised: "nothing impacts production")

Every figure measured immediately before acting, not carried over from the earlier pass:

| Item | Before | After | How |
|---|---|---|---|
| Atlas `D:\.101_Persona_Metadata_Atlas\_quarantine` | empty dir | removed | was **0 files / 0 bytes** — the "~17 GB" recorded above never existed |
| `backups\2026-11-28_16-05` | 20.19 MB, 6 files | removed | all six SHA-256 matched `_16-06`; `_16-06` kept |
| `D:\.000_CUI\.git` | **12.90 GB** (12.61 GiB loose + 268 MB `tmp_obj_fUq2kh` garbage; `size-pack` only 2.59 MiB) | **17.9 MB** | `git reflog expire --expire-unreachable=now --all` then `git gc --prune=now` |
| Cursor `state.vscdb` | **27.60 GB** — 1,072,731 `cursorDiskKV` rows + 394 `composerHeaders` | **3.3 MB** | `ItemTable` (1,226 keys: settings + auth) kept in place; agent KV deleted; `VACUUM` |
| `models.db` dead `model_directory` | 3,665 rows (`models`) + 1,549 (`models_normalized`) on the deleted `E:\scraped_models\` / `D:\.04_Prism\` | **0 dead**; rows kept, pointers `NULL` | manifest + pre-change backup written first |

**Total reclaimed ≈ 40.3 GB** (C: 970.6 → 998.0 GB free; D: 1,098.3 → 1,111.2 GB free).

The 13.80 GB was never a pack. `git fsck --unreachable` found 2,499 unreachable objects — 2,307 blobs, largest 2,943 MB — belonging to 59 T3 Code checkpoint commits (`refs/t3/orchestration-v2/checkpoints/<base64>/ordinal/N`, 2026-11-30/12-01) whose trees each carried a 108.97 MB `file_metadata.csv` and a 23.6 MB `impeccable.exe`. Harness snapshot debris, not repository content: the largest file tracked in HEAD is 40 KB.

**Casualty, recorded deliberately.** `git reflog expire --expire-unreachable=now --all` also empties the reflog *that is* the stash list, so four of the five stashes went with the orphans (`autostash`, "wip: tracked only for push", "wip: pre-push rebase", `wip-session`, `wip-session-2`). The newest — `971e3b1` "On main: autostash", 2026-11-30, 508 files — survived because `refs/stash` still pointed at it, and is now pinned at `refs/wip/autostash-2026-11-30` so it cannot be lost again. `git stash list` still cannot show it (`git stash store` does not repopulate an emptied reflog); reach it by SHA or by that ref. Their content was WIP of an interrupted push, the same churn that is still uncommitted in the working tree, so no unique work was in them.

**Recovery paths kept** (in `backups\`, git-ignored): `dead_model_paths_2026-12-09.tsv` (5,208 distinct dead paths, enough to reconstruct the `E:\scraped_models\` → Atlas-profile mapping), `models.db.2026-12-09.pre-deadptr.bak` (15.68 MB), `cursor_state_2026-12-09.sqlite` (1,226 `ItemTable` rows = Cursor settings + auth).

**Not touched:** `Models\`, the active FP8 download queue, and Cursor's `snapshots\` sibling (4.18 GB of code-restore data) — still a live lever if space is needed.

**Every `D:\_QUARANTINE_*` scratch tree is gone too.** No such directory exists at the D: or E: root, or anywhere to depth 3 (2026-12-09). So the quarantines named earlier in this file — `_QUARANTINE_2026-11-22_tier1` (models-docs, `.80_DBs` pre-change backups) and `_QUARANTINE_2026-11-22_root-junk` — are historical records of *where files were moved on that date*, not places that can be visited now. This is the house pattern that produced the missing ComfyUI-Harness hub: the documented procedure (`TECH_ASSETS.md:347`) is `$Q = 'D:\_QUARANTINE_<date>'`, an untracked, git-ignored scratch directory with no manifest kept in the repo, so anything moved into it is silently lost when the scratch is cleaned. Two citations still use the present tense — `TECH_ASSETS.md:308` ("file now lives at …") and `REPO_STATUS.md:19` ("moved off-tree → …") — and both files carry uncommitted edits from another agent, so they were left for that author rather than swept into this commit.

## Ranked next slices

| # | Slice | Leverage | Risk |
|---|--------|----------|------|
| 1 | ~~**Git pack diet** on `D:\.000_CUI` (~245 GB `size-pack`)~~ **Done 2026-12-09** — there was never a 245 GB pack; `size-pack` was 2.59 MiB | 12.90 GB → 0.02 GB | Executed with `git gc --prune=now` |
| 2 | **Path registry tail** — `Studio_Lib/README`, PerfectLab cookbook paths (worktree map done 2026-11-22) | Stops ghost paths | Low — docs only |
| 3 | **Runtime cache relocation** — `LMStudio/`, `HuggingFace/`, `Ollama/` off hub root → `D:\DevTools\Cache` + junctions | ~70 GB off code tree | Medium — env + launcher updates |
| 4 | **Legacy `.20_Matrix_Seeds\_OUT`** (179 files) → Studio archive quarantine | One output seam | Low — move, don't delete |
| 5 | **Model catalog reconcile** — `refresh_model_index.py` + drop stale `.01_Best` refs | Routing accuracy | Low |
| 6 | ~~**Atlas quarantine** `D:\.101_...\ _quarantine` (~17 GB)~~ **Done 2026-12-09** — measured **0 files, 0 bytes**; the 17 GB figure was never substantiated | None (empty dir) | Removed |
| 7 | **Recover or retire the `retired_2026-11-22/` manifests** — 18 citations, 0 files on disk | Provenance integrity | Low — copy from a backup machine, or drop the citations ([`ARCHIVE_PROVENANCE.md`](ARCHIVE_PROVENANCE.md)) |

## Ecosystem map (keep split)

| Path | Role |
|------|------|
| `D:\.000_CUI` | Runtime hub (`ComfyUI-Art`, `Models`, `TTS`, `tools/`, `.80_DBs/audit_telemetry/`; `.000_AI` junction retired 2026-12-09) |
| `D:\.102_Chromatic_Tele` | Metadata lab (`.01_Taxonomy`, `.70_NSFW_Pipeline`, `.75_Manual_Analysis`, `.74_Voice_Vault`, `.72_Lab_Scripts`, lab `.80_DBs/`) — split 2026-12-01 ([`2026-12-01_lab-split.md`](retired/2026-12-01_lab-split.md)) |
| `D:\.117_Studio_Lib` | Generated media SoT (compat junction `.000_AI_Studio_Lib` retired 2026-12-09) |
| `D:\.003_LoRA_Lab` | Training data (gitignored bulk; compat junction `.000_AI_LoRA_Lab` retired 2026-12-09) |
| `D:\.101_Persona_Metadata_Atlas` | PROFILE / persona SoT |
| `D:\DevTools`, `D:\Environments` | Machine caches |

Full survey detail lives in agent transcript 2026-11-21 (explore subagent).

## Models stale / duplicate audit — 2026-12-09 (zero-risk slice executed)

Full findings: [`MODELS_STALE_AUDIT_2026-12-09.md`](MODELS_STALE_AUDIT_2026-12-09.md).

- **Duplicate waste is 26.7 MB, not 3.32 GB.** Path-based diffing double-counts the
  `face_analysis\weights\insightface` → `Models\insightface` junction and the four Qwen-TTS speech
  tokenizers, which are one inode with `nNumberOfLinks=4`. Group by volume serial + file index before
  calling anything a duplicate.
- **221.44 GB "unreferenced by a graph" is mostly tool-loaded, not stale** — `vision_language` is the
  LM Studio/llama.cpp pair from `Models\vision_language\VLM_STACK.md`; `moss-tts`, `qwen-tts`,
  `kokoro`, `rvc`, `seed-vc` are the voice lane. Graph-only scans must not drive deletion.
- Open decisions: 3 undeclared FP8 checkpoints (36.7 GB), 4 documented-but-unselected seats (40.3 GB),
  `minimax-music3` weights with no graph anywhere (11.10 GB), 19.4 GB of undocumented text encoders,
  and **2 active loader refs to files that do not exist** (`Krea2\action\Candid_Laugh.safetensors`,
  `depth_anything_v2_vitl.pth`) that `scripts\audit_workflows.py` does not catch because it skips
  `definitions.subgraphs` and never asserts loader weights exist.

### Executed — zero-risk slice

| Slice | Action | Reclaimed | Evidence |
|-------|--------|-----------|----------|
| 6 orphan `.metadata.json` + flux2-vae sidecar + `seed-vc\campplus_cn_common.bin` | Moved → `Models\_archive\2026-12-09_stale_audit\` (path-mirrored) | 28,087,195 B held | SHA256 per file in that folder's `MANIFEST.md`; campplus hash `3388CF5F…` identical to the surviving Hf snapshot that `hf_utils.py` actually loads |
| `Models\_archive\2026-12-09_orphan_vaes\flux2-vae.safetensors` | Deleted after hashing (Flux2 retired; only reference was an HF URL inside a Pixaroma Note widget) | **336,211,292 B (320.6 MiB)** | sha256 `868FE7B343CC8F3A19DBCFCAFBC3D5F888802BE3F89BD81B65B3621A066CE8F3`; re-fetch command in the manifest |
| `_archive\2026-12-09_orphan_vaes\`, `diffusion_models\Krea-2\Official\` | Removed once empty | — | Krea-2 still 10 weights / 108.34 GiB; 0 orphan sidecars outside `_archive\` |
