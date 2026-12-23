#!/usr/bin/env python3
"""Tracked-bytes hygiene gate, mirroring .githooks/pre-commit so the rule holds for pushed commits.

``.githooks/pre-commit`` only guards the machine that has ``core.hooksPath`` set, which is a local
git config rather than something a clone inherits. This script runs the same checks in CI:

* no model weights, databases or archives are tracked;
* no tracked file exceeds the 5 MB ceiling the hook enforces;
* no unresolved merge-conflict markers in tracked text;
* every tracked Markdown/text file decodes as UTF-8.

Content is read from the git index (``git cat-file --batch`` on ``:<path>`` revisions), never from
the working tree. That distinction is the whole point: a file already corrected on disk but not yet
committed must still be reported, otherwise the gate agrees with the workstation and disagrees with
the commit it claims to judge. ``scripts/check_knowledge.py`` reads the index the same way.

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


def read_index_blobs(paths: list[str]) -> dict[str, bytes | None]:
    """Return {path: committed bytes} for the index, in one git process.

    A path whose blob is missing (deleted in the index, or an unmerged stage) maps to None.
    """
    if not paths:
        return {}
    payload = "\n".join(f":{p}" for p in paths).encode("utf-8", "surrogateescape")
    proc = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "cat-file", "--batch"],
        input=payload,
        capture_output=True,
        check=False,
    )
    data = proc.stdout
    blobs: dict[str, bytes | None] = {}
    pos = 0
    for path in paths:
        nl = data.find(b"\n", pos)
        if nl < 0:
            blobs[path] = None
            continue
        head = data[pos:nl].split(b" ")
        pos = nl + 1
        if len(head) < 3 or head[1] in (b"missing", b"ambiguous"):
            blobs[path] = None
            continue
        try:
            size = int(head[2])
        except ValueError:
            blobs[path] = None
            continue
        blobs[path] = data[pos : pos + size]
        pos += size + 1  # each object's payload is followed by a newline
    return blobs


def main() -> int:
    tracked = tracked_files()
    if not tracked:
        print("hygiene: no tracked files found; run inside a git checkout")
        return 1

    errors: list[str] = []
    warnings: list[str] = []
    checked = 0

    # Binary types still need index bytes so the 5 MB ceiling can be judged from the
    # commit, not the working tree. UTF-8 / conflict-marker checks skip BINARY_EXT later.
    blob_paths = [
        rel
        for rel in tracked
        if Path(rel).suffix.lower() not in FORBIDDEN_EXT | SIDECAR_EXT
    ]
    blobs = read_index_blobs(blob_paths)

    for rel in tracked:
        suffix = Path(rel).suffix.lower()

        if suffix in FORBIDDEN_EXT:
            errors.append(f"forbidden tracked file type {suffix}: {rel}")
            continue
        if suffix in SIDECAR_EXT:
            warnings.append(f"transient SQLite sidecar tracked: {rel} (git rm --cached it)")
            continue

        raw = blobs.get(rel)
        if raw is None:
            errors.append(f"tracked path has no blob in the index: {rel}")
            continue

        if len(raw) > MAX_KB * 1024:
            errors.append(f"tracked file exceeds {MAX_KB} KB ({len(raw) // 1024} KB): {rel}")
            continue
        if suffix in BINARY_EXT:
            continue

        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            errors.append(f"tracked text file is not valid UTF-8: {rel}")
            continue

        checked += 1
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
    print(f"PASSED — {len(tracked)} tracked files, {checked} text files decoded from the index")
    if warnings:
        print(f"         {len(warnings)} warning(s) above are clean-ups, not failures")
    return 0


if __name__ == "__main__":
    sys.exit(main())
