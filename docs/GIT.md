# Git — D:\.000_CUI (governance plane)

This tree is the **runtime hub**; git tracks **governance + pipeline code only**. Weights, galleries, matrices, and ComfyUI-Art live on disk (or in nested repos), not in this object store.

## What belongs in git

| Track | Examples |
|-------|----------|
| Hub docs | `AGENTS.md`, `COMFYUI_HUB.md`, `REPO_STATUS.md`, `docs/retired/2026-12-01_lab-split.md` |
| Registry | `PROJECT_INDEX.json`, `09_REGISTRY/` asset-ingestion contracts and reports |
| Starters | `.00_Starter_BATs/` |
| Agent steering | `.cursor/rules/`, `.agents/` |
| Root `scripts/` | runtime-hub utilities (`audit_models.py`, `check_*.py`, weekly maintenance) |

> **Split note (2026-12-01):** Metadata-lab trees (`.01_Taxonomy/`, `.70_NSFW_Pipeline/`, `.75_Manual_Analysis/`, `voice-vault/`, `ci/quarantine/`, lab `scripts/`) now live in their own git repository at `D:\.102_Chromatic_Tele` and are untracked + gitignored here.

## What must never be committed

- `Models/`, checkpoints, `*.safetensors`, `*.ckpt`, `*.db`
- `ComfyUI-Art/` (nested product repo with its own `.git`)
- Moved metadata-lab trees (`.01_Taxonomy/`, `.70_NSFW_Pipeline/`, `.75_Manual_Analysis/`, `voice-vault/`, `.90_Pipeline/`)
- Telemetry DBs & weights under `.80_DBs/`, `.gitignore` raster rules

Full ignore list: [`.gitignore`](../.gitignore).

## Workflow (Matt / git-workflow)

1. **Branch:** `feat/<slug>`, `fix/<slug>`, `chore/<slug>` — lowercase, &lt;40 chars.
2. **Commits:** [Conventional Commits](https://www.conventionalcommits.org/) — `type(scope): imperative summary`, body explains *why*.
3. **Staging:** Prefer `git add <paths>` over `git add -A` unless the whole staged set is intentional.
4. **Hooks:** Never `--no-verify` unless you explicitly chose to skip checks that turn.
5. **Session end (when `origin` exists):** `git pull --rebase` → `git push` → `git status` clean and up to date.

**Control-plane sibling:** the harness workflows repo (`REPO-COMFY`) was **retired 2026-12-04**; `E:\.12_ComftyUI-Harness\comfyui-harness-workflows` does not exist, and the quarantine it was moved to is gone too — no copy remains on D: or E: as of 2026-12-09. Do not duplicate harness history into this repo.

## One-time setup on a new clone

```powershell
cd D:\.000_CUI
git config core.hooksPath .githooks
```

Hooks: `.githooks/pre-commit` blocks weights/DBs and files &gt; 5 MB.

## History note (2026-11-21)

Previous `.git` object store was removed (~246 GB checkpoint bloat). This repository started fresh with an empty history. Old blobs are not recoverable from git.

> **Do not read that 246 GB as the current pack — this note caused a costly misdiagnosis once already.** It was deleted 2026-11-21 and appears in no measurement since. On 2026-12-09 `.git` measured **12.90 GB** with a `size-pack` of only **2.59 MiB**: 12.61 GiB of *loose* objects — 2,499 unreachable blobs (13.80 GB) from 59 T3 checkpoint commits, each carrying a 108.97 MB CSV and a 23.6 MB `impeccable.exe` — plus 268 MB of `tmp_obj_*` garbage. `reflog expire --expire-unreachable=now` + `gc --prune=now` took it to **17.9 MB**, of which 14.90 MB is `.git/cursor/crepe/` (Cursor's rebuildable search index, not git data). Lessons: [`D_DRIVE_CLEANUP_BACKLOG.md`](D_DRIVE_CLEANUP_BACKLOG.md).

## Nested repos

- **`ComfyUI-Art/`** — separate git checkout; parent repo ignores the tree entirely.
- **Metadata lab (`D:\.102_Chromatic_Tele`)** — separate repository created 2026-12-01 (holds `.70_NSFW_Pipeline/`, `.74_Voice_Vault/`, `.01_Taxonomy/`, `.72_Lab_Scripts/`).

## Portfolio remote sizes (2026-12-09)

Question that prompted this: *are any of our remotes large?* **No.** Twenty repos are owned by `kas1987` and together they hold **522.7 MB** — the largest is 434 MB. None of the 12.9 GB reclaimed from this tree was ever pushed; it was local-only debris. Sizes come from an authenticated `gh api` (so private repos are included), compared against local `.git` sizes.

| Repo | Remote | Vis. | Last push | Local clone |
|------|-------:|------|-----------|-------------|
| `04-Prism` | **434.0 MB** | private | 2026-05-25 | **none** — `D:\.04_Prism` and `E:\.06_Prism_Autonomy_Harness` both gone, so the remote is the only copy (holds `prism_dssm_veil_engine/`, `harness/`, `sandbox_agent/`) |
| `120_Chromatic_Photo_Studio` | 33.8 MB | public | 2026-12-08 | `D:\.120_Chromatic_Photo_Studio` — `.git` 34.4 MB |
| `Viel-Small-Town` | 23.6 MB | private | 2026-06-02 | **none** — `E:\.71_Veil_Small_Town` gone; remote is the only copy, carries `00_harness/COMFYUI_HARNESS_MANIFEST.md` |
| `diagram-design` | 10.4 MB | public | 2026-09-16 | `E:\.000_Repos\_checkouts\diagram-design` |
| `.101_Persona_Metadata_Atlas` | 7.9 MB | private | 2026-12-08 | `D:\.101_Persona_Metadata_Atlas` — `.git` **84.2 MB**, 10× the remote |
| `Chromatic_Nodes` | 2.9 MB | private | 2026-12-08 | `D:\.110_Chromatic_Nodes` (18.0 MB), `D:\.111_Old_Nodes` (13.5 MB) |
| `The-Veil` | 2.8 MB | private | 2026-05-26 | none |
| `AI_Comfty_Main` | 2.4 MB | public | 2026-12-05 | `D:\.000_CUI` — this repo, `.git` 17.9 MB |
| `atlas-profile-viewer` | 1.4 MB | private | 2026-12-03 | none |
| `ComfyUI-Curation-Studio` | 1.0 MB | private | 2026-12-08 | `D:\.122_Studio_Lib` — `.git` 10.3 MB |
| `New_Veil` | 0.9 MB | public | 2026-12-08 | `E:\.30_Veil` — `.git` 5.4 MB. A *different* repo from `Viel-Small-Town` |
| `Chromatic_Reference_Studio` | 0.8 MB | public | 2026-12-08 | `D:\.115_Chromatic_Reference_Studio` — `.git` 6.2 MB |
| `125_RedNight_Studio` | 0.3 MB | private | 2026-12-05 | `D:\.125_RedNight_Studio` |
| `i-have-adhd` | 0.3 MB | public | 2026-08-12 | none |
| `Chromatic_Router` | 0.1 MB | private | — | `E:\.000_Repos\Chromatic_Router` — `.git` 0.2 MB |
| `fable-agent-orchestration` | 0.1 MB | public | — | `E:\.000_Repos\_checkouts\…`, whose `origin` is a local `.bundle`, not GitHub |
| `.50_PlexPipe` | ≈0 MB | public | — | `E:\.50_PlexPipe` — **82 GB on disk, all gitignored**; the remote holds code only |
| `9111_Game`, `chromatic-design-studios`, `plexpipe` | ≈0 MB | mixed | — | not cloned locally |

### Dead remotes — these trees have no offsite copy

Both `git ls-remote` and an authenticated `gh api` return **404 "Repository not found"** for these `origin` URLs, so they point at nothing. Treat the local trees as single-copy:

- **`D:\.003_LoRA_Lab`** → `kas1987/Atlas_LoRA_Lab.git` — 404. The git-side exposure is small: **4 commits, 25 tracked files**. The 87.46 GB in that tree is untracked working data that was never destined for a remote.
- **`E:\.20_Games\Corsair_Cove\cove`** and **`E:\.20_Games\.055_KAS_LAP_Cove\.05_Cove`** → `kas1987/CS_Cove.git` — 404, **2 commits / 40 tracked files** in each checkout (same repo, two clones).
- **`kas1987/ComfyUI-Harness`** (retired governance hub) → also 404. That one *is* unrecoverable: no local copy, no remote.

A disk failure would cost **65 files of code**, not 87 GB. Repointing the first two at a fresh remote takes minutes and removes the caveat; until then `git push` in those trees fails — do not read that failure as an auth problem.

### Local `.git` vs remote: several are fatter offline than online

`Atlas` 84.2 MB vs 7.9, `Chromatic_Nodes` 18.0 vs 2.9, `Studio_Lib` 10.3 vs 1.0, `New_Veil` 5.4 vs 0.9. The gap is loose-object accumulation, **not** unpushed content — each would shrink under `git gc --prune=now`. Worth ~100 MB in total, and it is the same failure mode that made `.000_CUI` look 12.9 GB heavy.
