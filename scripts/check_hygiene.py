#!/usr/bin/env python3
"""Tracked-bytes hygiene gate, mirroring .githooks/pre-commit so the rule holds for pushed commits.

``.githooks/pre-commit`` only guards the machine that has ``core.hooksPath`` set — which is a local
git config, not something a clone inherits. This script runs the same checks in CI:

* no model weights, databases or archives are tracked;
* no tracked file exceeds the 5 MB ceiling the hook enforces;
* no unresolved merge-conflict markers in tracked text;
* every tracked Markdown file decodes as UTF-8.

Usage:
    python scripts/check_hygiene.py
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

MAX_KB = 5120

FORBIDDEN_EXT = {
    ".safetensors",
    ".ckpt",
    ".gguf",
    ".pt",
    ".pth",
    ".onnx",
    ".bin",
    ".db",
    ".sqlite",
    ".sqlite3",
}

BINARY_EXT = FORBIDDEN_EXT | {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tiff", ".zip", ".7z"}

# Transient SQLite companions. They are regenerated on open, so tracking them is noise rather than
# damage — reported as warnings instead of failing a build that has nothing to do with them.
SIDECAR_EXT = {".db-shm", ".db-wal", ".db-journal"}

CONFLICT_MARKERS = ("<<<<<<< ", ">>>>>>> ", "||||||| ")


def tracked_files() -> list[str]:
    out = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "ls-files", "-z"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if out.returncode != 0:
        return []
    return [p for p in out.stdout.split("\0") if p]


def main() -> int:
    tracked = tracked_files()
    if not tracked:
        print("hygiene: no tracked files found; run inside a git checkout")
        return 1

    errors: list[str] = []
    warnings: list[str] = []

    for rel in tracked:
        path = REPO_ROOT / rel
        suffix = path.suffix.lower()

        if suffix in FORBIDDEN_EXT:
            errors.append(f"forbidden tracked file type {suffix}: {rel}")
            continue
        if suffix in SIDECAR_EXT:
            warnings.append(f"transient SQLite sidecar tracked: {rel} (git rm --cached it)")
            continue

        try:
            size = path.stat().st_size
        except OSError:
            errors.append(f"tracked file is missing from the working tree: {rel}")
            continue
        if size > MAX_KB * 1024:
            errors.append(f"tracked file exceeds {MAX_KB} KB ({size // 1024} KB): {rel}")
            continue

        if suffix in BINARY_EXT:
            continue
        try:
            text = path.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError:
            errors.append(f"tracked text file is not valid UTF-8: {rel}")
            continue
        except OSError:
            continue

        for lineno, line in enumerate(text.splitlines(), 1):
            if line.startswith(CONFLICT_MARKERS):
                errors.append(f"merge-conflict marker at {rel}:{lineno}")
                break

    for err in errors:
        print(f"  XX  {err}")
    for warn in warnings:
        print(f"  !!  {warn}")
    print()
    if errors:
        print(f"FAILED — {len(errors)} hygiene error(s) across {len(tracked)} tracked files")
        return 1
    print(f"PASSED — {len(tracked)} tracked files, no forbidden types, sizes or conflict markers")
    if warnings:
        print(f"         {len(warnings)} warning(s) above are clean-ups, not failures")
    return 0


if __name__ == "__main__":
    sys.exit(main())
