# CI — what is gated, and what is not

This repo is a **governance and scripts plane** on a Windows workstation: it tracks documents,
contracts and code, and deliberately does not track weights, media or the ComfyUI checkouts. That
shape decides what CI can honestly assert.

CI exists here for one reason: `TECH_ASSETS.md` §10 records four incidents where a tracked document
told a session to use a checkpoint that had been deleted. The cost was not a failed build — it was a
wasted session building prompts against weights that could not load. Diffs on prose are cheap to
review and easy to get wrong; these gates make the mechanical part automatic.

| Workflow | Gate | Local equivalent |
|---|---|---|
| [`knowledge.yml`](../.github/workflows/knowledge.yml) | JSON/JSONL/YAML parse, `PROJECT_INDEX` shape, relative links, host citations, retired-host tokens | `python scripts/check_knowledge.py` |
| [`tests.yml`](../.github/workflows/tests.yml) | Hub pytest gate stub (`0` suites in hub; 4 metadata-lab suites moved 2026-12-01 to `D:\.102_Chromatic_Tele\scripts\check_pytest.py`) | `python scripts/check_pytest.py` |
| [`hygiene.yml`](../.github/workflows/hygiene.yml) | no tracked weights/DBs, nothing over 5 MB, no conflict markers, UTF-8 docs | `python scripts/check_hygiene.py` |

All three run on `windows-latest` with Python 3.11. Windows is not incidental: the harness asserts
Windows paths (`Path(r"D:\.117_Studio_Lib\media")`), and this pipeline is Windows + NVIDIA by
design. They trigger on `push` to `main`, `Main`, `chore/**`, `feat/**` and `fix/**`, on every pull
request, and on manual dispatch.

## The gate that matters: host citations

`scripts/check_knowledge.py` reads `MODEL_HOSTS.md` for every declared `Models\...` path, then
requires that any such path cited in `AGENTS.md`, `CLAUDE.md`, `REPO_STATUS.md` or `COMFYUI_HUB.md`
resolves — against the filesystem on a workstation, or against tracked-or-declared paths in a bare
clone. Writing a workflow note that names a checkpoint nobody has fails the build.

It also enforces [`docs/HF_CACHE.md`](HF_CACHE.md): on a workstation, `HuggingFace/models--krea--Krea-2-Raw`
must not exist, and tracked scripts under `scripts/` / `.00_Starter_BATs/` must not invoke HF downloads
for `krea/Krea-2-Raw`.

It also refuses to let a purged family return unqualified: a line mentioning `ponyRealism_V23`,
`CyberRealisticPony`, `cyberrealisticXL` or `BSY_` must also say *purged*, *retired*, *gone*,
*never* or similar. The retirement is allowed to be discussed; it is not allowed to be offered again.

## Two environments, deliberately

A bare clone has no `Models/`, no `ComfyUI-Art/`, no `.80_DBs/audit_telemetry/`. Every check therefore declares which
world it is judging:

* **workstation** — real checkout on `D:\.000_CUI` (compat `D:\.000_AI`). Path claims are checked against disk.
* **ci** — bare clone (`--ci`). Only *committed* paths count: a file is not accepted merely because
  it happens to exist on the machine running the check, so `--ci` is a genuine rehearsal of the
  runner's verdict. A cited path must be tracked, declared in `MODEL_HOSTS.md`, inside a tree
  `.gitignore` excludes, or inside a tree this repo does not version (the last two are advisory).

Anything that cannot be checked in the bare clone is reported as skipped, never as passed. A green
CI run is a statement about *documents*, not about weights.

## What CI cannot check

Being explicit here matters more than the checks themselves:

* **Whether a weight exists.** `Models/` is git-ignored; only a workstation run sees it.
* **Whether a host still generates**. No GPU, no ComfyUI, no queueing in CI.
* **Whether a document is true.** Only internally consistent, and consistent with declared paths.
* **Line endings.** `.gitattributes` normalises on commit; a one-off `git add --renormalize .` sweep
  is still outstanding (see `docs/D_DRIVE_CLEANUP_BACKLOG.md`).
* **Junction aliases (historical).** Before the 2026-12-01 lab split ([`retired/2026-12-01_lab-split.md`](retired/2026-12-01_lab-split.md)), `.01_Taxonomy/` was committed at two depths via junction. Both trees now live in `D:\.102_Chromatic_Tele`, though `check_knowledge.py` retains `duplicate_tracked_paths()` advisory handling for any duplicated blob.

## The test gate — split to `D:\.102_Chromatic_Tele` (2026-12-01)

The four Python test suites (`harness`, `pipeline-scripts`, `lab-scripts` formerly `root-scripts`, and `voice-vault`) and their `ci/quarantine/<env>/<suite>.txt` manifests moved on **2026-12-01** to `D:\.102_Chromatic_Tele`.

Run the gated test suites in the metadata lab repo:

```bash
python D:\.102_Chromatic_Tele\scripts\check_pytest.py --suite pipeline-scripts
python D:\.102_Chromatic_Tele\scripts\check_pytest.py --suite lab-scripts
python D:\.102_Chromatic_Tele\scripts\check_pytest.py
```

`D:\.000_CUI\scripts\check_pytest.py` keeps `SUITES = {}` so [`tests.yml`](../.github/workflows/tests.yml) passes cleanly (`exit 0`) with a pointer to `D:\.102_Chromatic_Tele` until runtime-hub-specific unit tests are added here. For full quarantine design rules and [`requirements-ci.txt`](../requirements-ci.txt) version pins (`setuptools<81` for `librosa`/`voice-vault`), see `D:\.102_Chromatic_Tele\scripts\check_pytest.py` and [`retired/2026-12-01_lab-split.md`](retired/2026-12-01_lab-split.md).

## Adding a check

1. Write it in `scripts/check_*.py` so it runs locally first — CI is not the only consumer.
2. Make it exit non-zero on error and print `ok`/`!!`/`XX` lines, matching the existing three.
3. Add a workflow step, or extend an existing workflow rather than adding a fourth one.
4. Add the script to the table above.
