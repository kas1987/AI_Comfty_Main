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
| [`tests.yml`](../.github/workflows/tests.yml) | four suites (616 tests) against per-suite, per-environment quarantines; collection errors are fatal | `python scripts/check_pytest.py` |
| [`hygiene.yml`](../.github/workflows/hygiene.yml) | no tracked weights/DBs, nothing over 5 MB, no conflict markers, UTF-8 docs | `python scripts/check_hygiene.py` |

All three run on `windows-latest` with Python 3.11. Windows is not incidental: the harness asserts
Windows paths (`Path(r"D:\.000_AI_Studio_Lib\media")`), and this pipeline is Windows + NVIDIA by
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

A bare clone has no `Models/`, no `ComfyUI-Art/`, no `.80_DBs/`. Every check therefore declares which
world it is judging:

* **workstation** — real checkout on `D:\.000_AI`. Path claims are checked against disk.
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
* **Junction aliases.** `.01_Taxonomy/` is reachable on the workstation as both `.01_Taxonomy/` and
  `.70_NSFW_Pipeline/.01_Taxonomy/`, so the same content is committed at two depths — and in a clone
  those are two independent files. No single relative link can be correct from both, so the checker
  detects duplicated blobs and reports their internal links as advisory instead of failing a build on
  a contradiction nobody can resolve. Removing the duplicate from git would be the real fix.

## The test gate — four suites, each with its own quarantine

Four directories run without weights, a GPU or a live ComfyUI server, so all four are gated. Each
suite owns a quarantine file under `ci/quarantine/<env>/<suite>.txt`:

| Suite | Path | Needs | Known failures: workstation | clone |
|---|---|---|---:|---:|
| `harness` | [`.70_NSFW_Pipeline/comfyui_harness/tests`](../.70_NSFW_Pipeline/comfyui_harness/tests) | requests, Pillow, jsonschema | 14 | 43 |
| `pipeline-scripts` | [`.70_NSFW_Pipeline/scripts/tests`](../.70_NSFW_Pipeline/scripts/tests) | numpy, cloudscraper, beautifulsoup4 | 0 | 4 |
| `root-scripts` | [`scripts/tests`](../scripts/tests) | PyYAML | 0 | 0 |
| `voice-vault` | [`voice-vault/tests`](../voice-vault/tests) | soundfile, librosa, fastapi, httpx | 0 | 0 |

A workstation runs 296 + 208 + 105 + 7 = **616 tests**; a bare clone runs 574, and the two columns
differ in both directions for two separate reasons:

* the harness suite is **data-coupled** — it reads the git-ignored corpora, so a clone fails 29 more
  of the same tests that a workstation passes;
* a workstation has **untracked test modules** that no commit contains, so it runs 42 more tests. The
  clone column is what CI actually gates; the workstation column is what you see while developing.

The clone list must be recorded **on the runner**, not on a workstation worktree. Measured here, a
detached worktree at the same commit with the same pinned dependencies passed 25 harness tests that
the runner failed — same tree, same pins, different verdict. The tree and pins match, so the
difference is environmental (interpreter patch level or transitive packages) and invisible from here.
A locally measured clone list is therefore a hypothesis, not a fact. When the list and the runner
disagree, the runner wins. That has now happened twice in this repo, so the rule is: change the list,
push, and read the run.

[`requirements-ci.txt`](../requirements-ci.txt) pins exactly the dependencies those suites import;
`python -m pip install -r requirements-ci.txt` reproduces the CI environment locally. The pins are
load-bearing: `setuptools` must stay below 81, because librosa
imports `pkg_resources`, which setuptools removed in 81 — above that pin, four `voice-vault` tests
fail with a `ModuleNotFoundError` that looks like a code bug. When a suite fails for this reason the
gate prints the `pip install -r requirements-ci.txt` line instead of leaving you to guess.

**A collection error is never quarantinable.** A test module that cannot be imported is not a known
failure to be tolerated — it is a suite that has silently stopped running. The earlier version of
this gate parsed only `FAILED` lines, so a run that exited 3 with no tests at all still printed
`PASSED`. Closing that hole is the main reason this gate was rewritten.

Three of the four suites were unenforced until it covered them. `.70_NSFW_Pipeline/scripts/tests` and
`scripts/tests` held 196 passing tests that no workflow had ever executed, because the workflow named
the harness directory only; five modules in them could not even be imported (four because they named
`scripts/` as their own root while their subjects live in `.70_NSFW_Pipeline/scripts/`, one because it
crosses into `voice-vault`).

### Two environments, because the harness suite is workstation-coupled

The harness suite reads `.75_Manual_Analysis/`, `manual_analysis/`, the live taxonomy catalog and Hub
assets, none of which are committed, so the same commit legitimately fails a different number of
tests on a workstation and in a clone. One list would be wrong in one of them.

| Environment | Selected by | Files |
|---|---|---|
| workstation | `Models/` exists | `ci/quarantine/workstation/<suite>.txt` |
| bare clone (CI) | no `Models/` | `ci/quarantine/clone/<suite>.txt` |

The 14 workstation harness failures come from `CLAUDE.md` → *Known drift*: eleven import the stale
root `scripts/act_sweep.py`, which imports a `miga_client` module that no longer exists anywhere in
the tree (only a `.pyc` survives).

Failures are named individually rather than skipped, because both directions are gated:

* a failure **not** in the active file fails the build;
* an entry that **now passes** also fails the build, so a list cannot quietly become a lie.

`--env auto` (the default) picks the set from whether `Models/` exists. Regenerate after a deliberate
change:

```bash
python scripts/check_pytest.py --record                       # workstation lists
python scripts/check_pytest.py --record --env clone            # clone lists (run it on a clone)
python scripts/check_pytest.py --suite harness                 # one suite only
```

The honest summary: on a workstation the gate enforces **602 of 616** tests. A green run never means
the quarantined tests are fine — it means they failed the way the active file says they fail.

## Adding a check

1. Write it in `scripts/check_*.py` so it runs locally first — CI is not the only consumer.
2. Make it exit non-zero on error and print `ok`/`!!`/`XX` lines, matching the existing three.
3. Add a workflow step, or extend an existing workflow rather than adding a fourth one.
4. Add the script to the table above.
