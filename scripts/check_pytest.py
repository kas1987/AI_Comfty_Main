#!/usr/bin/env python3
"""Run the ComfyUI harness suite and compare it against a known-failure quarantine.

The harness suite runs without weights, a GPU or ComfyUI itself, so it is the one part of this repo
CI can actually execute. Fourteen of its tests fail for reasons recorded in ``CLAUDE.md`` ->
"Known drift" (mostly ``scripts/act_sweep.py`` importing a module that no longer exists). Rather than
skip them silently or leave the build red, they are named individually in
``ci/pytest_quarantine.txt``:

* a failure that is **not** in the file fails the build;
* an entry that now **passes** also fails the build, so the list cannot rot into a lie.

Usage:
    python scripts/check_pytest.py              # gate, exit 1 on any surprise
    python scripts/check_pytest.py --record     # rewrite the quarantine from this run
    python scripts/check_pytest.py --allow-stale  # tolerate entries that now pass
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
QUARANTINE_DIR = REPO_ROOT / "ci"
DEFAULT_TARGET = ".70_NSFW_Pipeline/comfyui_harness/tests"

HEADER = """# Known harness failures, one pytest node id per line.
# Regenerate with: python scripts/check_pytest.py --record
# An entry that starts passing fails the gate, so remove it when it is fixed.
"""

HEADER_WS = """# Why these fail: most import the stale root scripts/act_sweep.py, which imports a
# miga_client module that no longer exists (CLAUDE.md -> Known drift).
"""

HEADER_CLONE = """# Why these also fail in CI: the suite reads corpora this repo does not version
# (.75_Manual_Analysis/, manual_analysis/, the live taxonomy catalog, Hub assets). Those
# trees are git-ignored, so a bare clone has no data for them. This file is measured on a
# runner, not guessed — see docs/CI.md.
#
"""


def detect_env(explicit: str) -> str:
    """A workstation has the git-ignored trees; a clone does not."""
    if explicit in ("workstation", "clone"):
        return explicit
    return "workstation" if (REPO_ROOT / "Models").is_dir() else "clone"


def quarantine_path(env: str) -> Path:
    name = "pytest_quarantine.txt" if env == "workstation" else "pytest_quarantine.cloned.txt"
    return QUARANTINE_DIR / name


def read_quarantine(path: Path) -> list[str]:
    if not path.exists():
        return []
    entries = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            entries.append(line)
    return entries


def write_quarantine(path: Path, entries: list[str], env: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    header = HEADER + (HEADER_WS if env == "workstation" else HEADER_CLONE)
    path.write_text(header + "\n".join(entries) + "\n", encoding="utf-8")


def run_pytest(target: str) -> tuple[int, list[str], str]:
    cmd = [sys.executable, "-m", "pytest", target, "-q", "--tb=no", "-p", "no:cacheprovider"]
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
    failures: list[str] = []
    for line in output.splitlines():
        if not line.startswith("FAILED "):
            continue
        rest = line[len("FAILED ") :]
        node_id = rest.split(" - ", 1)[0].strip()
        if node_id:
            failures.append(node_id)
    return proc.returncode, failures, output


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Gate the harness suite against a failure quarantine.")
    parser.add_argument("--target", default=DEFAULT_TARGET, help="pytest target (default: harness tests)")
    parser.add_argument("--env", default="auto", choices=["auto", "workstation", "clone"])
    parser.add_argument("--record", action="store_true", help="rewrite the quarantine from this run")
    parser.add_argument("--allow-stale", action="store_true", help="do not fail on entries that now pass")
    args = parser.parse_args(argv)

    env = detect_env(args.env)
    path = quarantine_path(env)
    print(f"pytest gate — {args.target} ({env})")

    code, failures, output = run_pytest(args.target)
    tail = [ln for ln in output.splitlines() if "passed" in ln or "failed" in ln or "error" in ln]
    if tail:
        print(f"  {tail[-1].strip()}")

    if code == 5:
        print("  no tests collected — check the target path")
        return 1

    if args.record:
        write_quarantine(path, sorted(failures), env)
        print(f"  recorded {len(failures)} known failure(s) -> {path.relative_to(REPO_ROOT)}")
        return 0

    known = set(read_quarantine(path))
    observed = set(failures)

    unexpected = sorted(observed - known)
    stale = sorted(known - observed)

    if stale:
        label = "warning" if args.allow_stale else "XX"
        for node in stale:
            print(f"  {label}  [stale] quarantined but passing now: {node}")
    for node in unexpected:
        print(f"  XX  [new] failure not in quarantine: {node}")

    blocking = bool(unexpected) or (bool(stale) and not args.allow_stale)
    if blocking:
        print(f"\nFAILED — {len(unexpected)} new failure(s), {len(stale)} stale entry(ies)")
        return 1
    print(f"\nPASSED — {len(observed)} quarantined failure(s), no new ones")
    return 0


if __name__ == "__main__":
    sys.exit(main())
