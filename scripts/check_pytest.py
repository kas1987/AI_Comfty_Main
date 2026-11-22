#!/usr/bin/env python3
"""Run every executable test suite in this repo and compare each against a known-failure quarantine.

Four directories can run without weights, a GPU or a live ComfyUI server, so these are the only
suites CI executes:

    harness            .70_NSFW_Pipeline/comfyui_harness/tests   requests, Pillow
    pipeline-scripts   .70_NSFW_Pipeline/scripts/tests           numpy, requests (+ voice-vault)
    root-scripts       scripts/tests                             PyYAML
    voice-vault        voice-vault/tests                         soundfile, librosa, fastapi, httpx

Gating one suite and calling the result "the tests are green" is how roughly a hundred passing tests
sat unexecuted while the build showed a tick, so every suite is gated here. Each owns a quarantine
file at ``ci/quarantine/<env>/<suite>.txt``:

* a failure that is not listed fails the build;
* an entry that starts passing also fails the build, so the list cannot rot into a lie;
* a **collection error** — a test module that cannot even be imported — is never quarantinable.
  That is the failure mode where a whole suite disappears and the run still reports "passed".

The environment picks the quarantine set: a workstation has the git-ignored corpora some tests read
and a bare clone does not.

Usage:
    python scripts/check_pytest.py                    # gate every suite
    python scripts/check_pytest.py --suite harness    # gate one suite
    python scripts/check_pytest.py --record           # rewrite every quarantine from this run
    python scripts/check_pytest.py --record --env clone
    python scripts/check_pytest.py --allow-stale      # tolerate entries that now pass
"""

from __future__ import annotations

import argparse
import platform
import subprocess
import sys
from importlib import metadata
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
QUARANTINE_DIR = REPO_ROOT / "ci" / "quarantine"

# suite name -> (path, third-party dependencies the suite needs installed)
SUITES: dict[str, tuple[str, str]] = {
    "harness": (".70_NSFW_Pipeline/comfyui_harness/tests", "requests, Pillow"),
    "pipeline-scripts": (".70_NSFW_Pipeline/scripts/tests", "numpy, requests (+ voice-vault)"),
    "root-scripts": ("scripts/tests", "PyYAML"),
    "voice-vault": ("voice-vault/tests", "soundfile, librosa, fastapi, httpx"),
}


def detect_env(explicit: str) -> str:
    """A workstation has the git-ignored trees; a bare clone does not."""
    if explicit in ("workstation", "clone"):
        return explicit
    return "workstation" if (REPO_ROOT / "Models").is_dir() else "clone"


def quarantine_path(env: str, suite: str) -> Path:
    return QUARANTINE_DIR / env / f"{suite}.txt"


def header(env: str, suite: str, target: str) -> str:
    where = (
        "this workstation, which has the git-ignored corpora some tests read"
        if env == "workstation"
        else "a bare clone, which has no git-ignored corpora"
    )
    return (
        f"# Known failures for the '{suite}' suite ({target}) on {where}.\n"
        "# One pytest node id per line. Measured, never guessed.\n"
        f"# Regenerate with: python scripts/check_pytest.py --record --env {env}\n"
        "# An entry that starts passing fails the gate, so delete it once it is fixed.\n"
        "# Collection errors are never recorded here: an unimportable suite always fails the build.\n"
        "#\n"
    )


def read_quarantine(path: Path) -> list[str]:
    if not path.exists():
        return []
    entries = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            entries.append(line)
    return entries


def write_quarantine(path: Path, entries: list[str], env: str, suite: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    target = SUITES[suite][0]
    body = "\n".join(entries)
    path.write_text(header(env, suite, target) + (body + "\n" if body else ""), encoding="utf-8")



def node_id(line: str, prefix: str) -> str:
    """Extract one node id from a pytest short-summary line, normalised to forward slashes."""
    rest = line[len(prefix) :]
    return rest.split(" - ", 1)[0].strip().replace("\\", "/")


def parse_nodes(output: str) -> tuple[list[str], list[str]]:
    """Split the short summary into failures and collection errors, order preserved, de-duplicated."""
    failed: list[str] = []
    errored: list[str] = []
    for line in output.splitlines():
        if line.startswith("FAILED "):
            failed.append(node_id(line, "FAILED "))
        elif line.startswith("ERROR "):
            errored.append(node_id(line, "ERROR "))
    return list(dict.fromkeys(failed)), list(dict.fromkeys(errored))


def run_suite(suite: str) -> tuple[int, list[str], list[str], str]:
    target = SUITES[suite][0]
    cmd = [sys.executable, "-m", "pytest", target, "-q", "--tb=short", "-p", "no:cacheprovider"]
    proc = subprocess.run(
        cmd,
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    output = proc.stdout + proc.stderr
    failed, errored = parse_nodes(output)
    return proc.returncode, failed, errored, output


def tally(output: str, code: int) -> str:
    for line in reversed(output.splitlines()):
        stripped = line.strip()
        if " passed" in stripped or " failed" in stripped or " error" in stripped:
            return stripped.strip("= ")
    return f"pytest exited {code}"


def gate_suite(suite: str, env: str, record: bool, allow_stale: bool) -> bool:
    """Return True when this suite is acceptable; print the reason when it is not."""
    target = SUITES[suite][0]
    code, failed, errored, output = run_suite(suite)
    path = quarantine_path(env, suite)

    print(f"\n{suite}")
    print(f"  target: {target}")
    print(f"  {tally(output, code)}")

    if record:
        write_quarantine(path, sorted(failed), env, suite)
        print(f"  recorded {len(failed)} known failure(s) -> {path.relative_to(REPO_ROOT).as_posix()}")
        for node in errored:
            print(f"  XX  [collect] not quarantinable: {node}")
        return not errored and code != 5

    problems: list[str] = []

    if code == 5:
        problems.append("pytest collected no tests — the target path no longer exists")

    for node in errored:
        print(f"  XX  [collect] collection error, never quarantinable: {node}")
    if errored:
        problems.append(f"{len(errored)} test module(s) cannot be imported")

    if code != 0 and not failed and not errored:
        problems.append(f"pytest exited {code} without reporting a failure — treat as broken")

    known = set(read_quarantine(path))
    observed = set(failed)
    unexpected = sorted(observed - known)
    stale = sorted(known - observed)

    for node in unexpected:
        print(f"  XX  [new] failure not in quarantine: {node}")
    if unexpected:
        problems.append(f"{len(unexpected)} new failure(s)")

    for node in stale:
        label = "warning" if allow_stale else "XX"
        print(f"  {label}  [stale] quarantined but passing now: {node}")
    if stale and not allow_stale:
        problems.append(f"{len(stale)} stale quarantine entry(ies)")

    if problems:
        if "ModuleNotFoundError" in output or "Missing dependency" in output:
            print("  hint: a dependency is missing — run: python -m pip install -r requirements-ci.txt")
        print(f"  FAILED — {'; '.join(problems)}")
        # A node id alone is not a diagnosis: print the tail of pytest's own output so the CI log
        # explains the failure without a second round trip.
        print("  --- pytest output (tail) ---")
        for line in [ln for ln in output.splitlines() if ln.strip()][-120:]:
            print(f"  | {line}")
        return False

    print(f"  PASSED — {len(observed)} quarantined failure(s), no new ones")
    return True


def runner_version() -> str:
    """Name the interpreter and runner so a green run here is comparable to a green run in CI."""
    try:
        pytest_version = metadata.version("pytest")
    except metadata.PackageNotFoundError:
        pytest_version = "not installed"
    return f"python {platform.python_version()} / pytest {pytest_version}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Gate every test suite against a failure quarantine.")
    parser.add_argument(
        "--suite",
        action="append",
        choices=sorted(SUITES),
        help="limit the run to one suite (repeatable); default is every suite",
    )
    parser.add_argument("--env", default="auto", choices=["auto", "workstation", "clone"])
    parser.add_argument("--record", action="store_true", help="rewrite quarantines from this run")
    parser.add_argument("--allow-stale", action="store_true", help="do not fail on entries that now pass")
    args = parser.parse_args(argv)

    env = detect_env(args.env)
    suites = args.suite or list(SUITES)

    print(f"pytest gate — {len(suites)} suite(s), {env} quarantine set")
    print(f"  quarantine: {QUARANTINE_DIR.relative_to(REPO_ROOT).as_posix()}/{env}/")
    print(f"  runner: {runner_version()}")

    results = {name: gate_suite(name, env, args.record, args.allow_stale) for name in suites}

    bad = [name for name, ok in results.items() if not ok]
    print()
    if bad:
        print(f"FAILED — {len(bad)} of {len(results)} suite(s) unacceptable: {', '.join(bad)}")
        return 1
    print(f"PASSED — {len(results)} suite(s) acceptable")
    return 0


if __name__ == "__main__":
    sys.exit(main())
