# Models audit + zero-risk cleanup — run report

**Stamp:** 2026-12-09T18:35−05:00 (verification pass; cleanup ran 18:20–18:35)
**Surface:** `SURFACE-000-AI` (`D:\.000_CUI`) · **Harness:** Cline in VS Code (optional adapter)
**Audit doc:** [`MODELS_STALE_AUDIT_2026-12-09.md`](MODELS_STALE_AUDIT_2026-12-09.md) · **Undo manifest:** `Models\_archive\2026-12-09_stale_audit\MANIFEST.md` · **Backlog:** [`D_DRIVE_CLEANUP_BACKLOG.md`](D_DRIVE_CLEANUP_BACKLOG.md)

Scope: `Models\` (Comfy weight SoT) — stale weights, duplicates, orphaned sidecars. Reference ground
truth = loader nodes in live graphs, subgraph-aware. Nothing was deleted that any graph, script, or doc loads.

## Numbers

| Metric | Before | After |
|---|---:|---:|
| `Models\` size (no `.venv`, no `__pycache__`) | 274.62 GB | **274.31 GB** |
| File count | 12,769 | 12,769 (−1 weight, +1 manifest) |
| Weight files | 355 / 269.29 GB (audit inventory, taken *before* the same-day MOSS-image + aux retirements) | **343 / 266.89 GiB** (measured 18:40) |
| Loaded by live graphs | 31 files / 47.85 GB | 31 / 47.85 GB (unchanged — none of them were touched) |
| Real duplicates | 26.7 MB | 0 |

Rows 1–2 (size, file count) are directly comparable — same extension set, same exclusions — so they carry
this slice's true footprint: **−320.6 MiB**. Row 3's before-figure spans the whole audit day, so it also
absorbs the MOSS-image + aux weight deletions archived earlier under `Models\_archive\2026-12-09_retired_*`;
do **not** read 355 → 343 as this cleanup's doing (it removed exactly one weight).

`D:` free after cleanup: **1,145.8 GB**.

## Executed (zero-risk slice)

| Stamp | Action | Bytes |
|---|---|---:|
| 18:2x | 6 orphan `.metadata.json` + flux2-vae sidecar + `seed-vc\campplus_cn_common.bin` → moved, path-mirrored, into `Models\_archive\2026-12-09_stale_audit\` (SHA256 per file in its `MANIFEST.md`) | 28,087,195 held |
| 18:2x | `_archive\2026-12-09_orphan_vaes\flux2-vae.safetensors` deleted after hashing (sha256 `868FE7B3…CE8F3`; Flux2 retired — its only reference anywhere was an HF URL inside a Pixaroma Note widget) | **336,211,292 deleted** |
| 18:2x | Emptied + removed `_archive\2026-12-09_orphan_vaes\` and `diffusion_models\Krea-2\Official\` | — |
| 18:35 | Verification: 0 orphan sidecars outside `_archive\`; Krea-2 still 10 weights / 108.34 GiB; surviving `campplus` snapshot hashes `3388CF5F…D5ADA8` = the removed copy | — |

**Reclaimed 320.6 MiB.** Duplicate proof: `Models\seed-vc\hf_utils.py` loads
`hf_hub_download(cache_dir="./checkpoints")` → the HF snapshot, so the loose root copy was the spare.

## Findings

| # | Finding | Size | Verdict |
|---|---|---:|---|
| F1 | One real duplicate pair (`campplus_cn_common.bin`); the "3.32 GB" from path/size diff was **phantom** — `face_analysis\weights\insightface` is a junction, and 4 Qwen-TTS tokenizers are one inode with `nNumberOfLinks=4` | 26.7 MB | **done** |
| F2 | 2 loader refs with no file on disk: `Krea2\action\Candid_Laugh.safetensors`, `depth_anything_v2_vitl.pth` (`mode=0`, active) | — | **open — breaks graphs** |
| F3 | 6 orphan `.metadata.json` + vestigial `Krea-2\Official\` lane | ~4 KB | **done** |
| F4 | Routing doc undercounted Krea-2: 7 / 71.62 GB → **10 / 108.33 GB** (3 undeclared FP8s) | 36.7 GB | docs fixed; delete-vs-keep = user |
| F5 | Undocumented text encoders, unreferenced by graphs | 19.4 GB | user decision |
| F6 | `minimax-music3` weights + docs but **no graph anywhere** | 11.10 GB | user decision |
| F7 | 4 documented seats no graph selects (incl. `lustify…_3002352.gguf` = same Civitai version as the fp8 21 graphs load) | 40.3 GB | user decision |
| F8 | 324 graph-unloaded weights are **not stale** — speech + VLM lanes | 221.44 GB | keep (recorded) |
| F9 | `audit_workflows.py` blind spot: skips `definitions.subgraphs[]`, never checks weight existence | — | open |
| F10 | 5 regenerable `.venv`s live inside `Models\` | 17.6 GB | user decision |

## Method traps worth remembering

1. Path/size/hash dedup is **wrong on this drive** — group by volume serial + file index, or junctions and
   hardlinks inflate the "duplicate" number ~125×.
2. Subgraph traversal matters — ignoring `definitions.subgraphs[].nodes` undercounted loaded weights 27 → 31;
   `Candid_Laugh` lives inside a subgraph.
3. Note/Markdown widgets contain filenames — a template "referenced" `flux2-vae.safetensors` via a download
   **link**, not a `VAELoader`.
4. Graph-only "unreferenced" would have destroyed ~20 GB of speech and ~31 GB of VLM capability.

## Reproduce

```powershell
# inventory (excludes .venv/__pycache__)
Get-ChildItem D:\.000_CUI\Models -Recurse -File | Where-Object { $_.FullName -notmatch '\\.venv|__pycache__' }
# duplicate identity — must be by index, not path
fsutil file queryfileid 'D:\.000_CUI\Models\...'
# orphan sidecars: a `.metadata.json` whose weight name has no sibling weight
python scripts\audit_models.py
python scripts\check_knowledge.py
```

## For the next session

- Two live graphs are broken (F2) and the audit script cannot see them — highest-value remaining fix.
- Undo paths for `Models\` are **disk-only** (tree is git-ignored); the manifest is duplicated into the tracked
  audit doc so a clone keeps it.
- This cleanup invalidated one doc claim: `MODEL_HOSTS.md` pointed at the deleted
  `Models\_archive\2026-12-09_orphan_vaes\`. `python scripts\check_knowledge.py` caught it (`disk` check,
  5 errors) — the row now points at the surviving manifest and the gate is **green (8 checks, 2 pre-existing
  warnings)** on the staged doc set. Note the checker reads the **git index**, not the working tree.
- `AGENTS.md`, `MODEL_HOSTS.md`, `REPO_STATUS.md`, `TECH_ASSETS.md`, `COMFYUI_HUB.md`, the backlog,
  `FOLDER_HUB_AUDIT.md`, `WORKFLOW_LIBRARY.md`, this report and the audit doc are **staged, not committed**.
- Do not funnel reports to `.clinerules\` or `.cline\`: both are pointer-only by design (`docs/CLINE_WIRING.md`).
