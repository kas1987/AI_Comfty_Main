#!/usr/bin/env python3
"""Refuse measurement math and copied bust-gravity thresholds in this hub.

ADR 0004: this repository owns render inputs. `.101` policy values are
referenced by version. A `scripts/` file here does not compute a bust metric
and does not load the sibling range matrix.

Usage:
    python scripts/audit_generation_boundary.py
    python scripts/audit_generation_boundary.py --strict
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"

SKIP_DIR_NAMES = {"hub_tests", "tests", "__pycache__", "artifacts"}
ALLOW_FILES = {
    "audit_generation_boundary.py",
}

FORBIDDEN_PATTERNS = (
    (re.compile(r"\bMETRIC_REGISTRY\b"), "imports or names METRIC_REGISTRY"),
    (re.compile(r"\bHANG_LABEL_MIN_AUTHORITY\b"), "copies the hang-authority floor"),
    (re.compile(r"\brange_matrix\b"), "reads the sibling range matrix"),
    (re.compile(r"\bmin_coupling_r\b"), "copies a compliance-curve threshold"),
    (re.compile(r"\bnipple_drop_ratio\b"), "names a bust metric this hub must not compute"),
    (re.compile(r"\bupper_slope_deg\b"), "names a bust metric this hub must not compute"),
    (re.compile(r"\bspecular_ratio\b"), "copies a specular ceiling"),
    (re.compile(r"def\s+compute_.*(?:drop|slope|bust)"), "defines a bust-metric computer"),
)


def iter_script_files(scripts_dir: Path) -> list[Path]:
    files: list[Path] = []
    for path in sorted(scripts_dir.rglob("*.py")):
        if any(part in SKIP_DIR_NAMES for part in path.parts):
            continue
        if path.name in ALLOW_FILES:
            continue
        files.append(path)
    return files


def audit_generation_boundary(scripts_dir: Path) -> dict:
    findings: list[dict[str, str]] = []
    scanned = 0
    for path in iter_script_files(scripts_dir):
        scanned += 1
        text = path.read_text(encoding="utf-8", errors="replace")
        rel = path.relative_to(scripts_dir.parent).as_posix()
        for pattern, message in FORBIDDEN_PATTERNS:
            if pattern.search(text):
                findings.append({"severity": "error", "file": rel, "message": message})
    return {
        "scripts_dir": str(scripts_dir),
        "scanned": scanned,
        "findings": findings,
        "ok": not findings,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--scripts-dir", default=str(SCRIPTS_DIR))
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args(argv)

    report = audit_generation_boundary(Path(args.scripts_dir))
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"Generation boundary: {report['scanned']} scripts")
        if report["findings"]:
            for finding in report["findings"]:
                print(f"  [{finding['severity'].upper()}] {finding['file']}: {finding['message']}")
        else:
            print("Findings: clean")
    if args.strict and not report["ok"]:
        return 1
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
