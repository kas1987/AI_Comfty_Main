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
| [`tests.yml`](../.github/workflows/tests.yml) | `.70_NSFW_Pipeline/comfyui_harness` suite against a known-failure quarantine | `python scripts/check_pytest.py` |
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

## The test quarantine — two lists, because there are two worlds

The suite is **workstation-coupled**: it reads `.75_Manual_Analysis/`, `manual_analysis/`, the live
taxonomy catalog and Hub assets, none of which are committed. So the same commit legitimately fails a
different number of tests in each environment, and one list would be wrong in one of them.

| File | Environment | Failures |
|---|---|---:|
| [`ci/pytest_quarantine.txt`](../ci/pytest_quarantine.txt) | workstation (`Models/` present) | 14 |
| [`ci/pytest_quarantine.cloned.txt`](../ci/pytest_quarantine.cloned.txt) | bare clone (CI) | 43 |

The 14 workstation failures come from `CLAUDE.md` → *Known drift*: eleven import the stale root
`scripts/act_sweep.py`, which imports a `miga_client` module that no longer exists anywhere in the
tree (only a `.pyc` survives). The 29 additional clone failures are the data-dependent tests above —
measured on a runner, not guessed.

Failures are named individually rather than skipped, because both directions are gated:

* a failure **not** in the active file fails the build;
* an entry that **now passes** also fails the build, so a list cannot quietly become a lie.

`--env auto` (the default) picks the list from whether `Models/` exists. Regenerate after a
deliberate change:

```bash
python scripts/check_pytest.py --record                       # workstation list
python scripts/check_pytest.py --record --env clone            # clone list (run it on a clone)
```

The honest summary: CI enforces 253 of 296 harness tests. A green run does not mean the other 43 are
fine — it means they failed the way this file says they fail.

## Adding a check

1. Write it in `scripts/check_*.py` so it runs locally first — CI is not the only consumer.
2. Make it exit non-zero on error and print `ok`/`!!`/`XX` lines, matching the existing three.
3. Add a workflow step, or extend an existing workflow rather than adding a fourth one.
4. Add the script to the table above.
