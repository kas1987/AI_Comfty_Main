"""Resolve Generation Run output paths against live OUT then archive."""
from __future__ import annotations

from pathlib import Path

from comfyui_harness.paths import ARCHIVE_OUT, LEGACY_MATRIX_OUT, MATRIX_SEEDS_OUT

# Prefixes that may appear on absolute stored paths.
_STRIP_PREFIXES = (
    MATRIX_SEEDS_OUT.as_posix().lower() + "/",
    str(MATRIX_SEEDS_OUT).replace("\\", "/").lower() + "/",
    LEGACY_MATRIX_OUT.as_posix().lower() + "/",
    str(LEGACY_MATRIX_OUT).replace("\\", "/").lower() + "/",
    ARCHIVE_OUT.as_posix().lower() + "/",
    str(ARCHIVE_OUT).replace("\\", "/").lower() + "/",
)


def normalize_rel_path(raw: str | None) -> str:
    if not raw:
        return ""
    p = str(raw).replace("\\", "/").strip().lstrip("/")
    low = p.lower()
    for prefix in _STRIP_PREFIXES:
        if low.startswith(prefix):
            p = p[len(prefix) :]
            break
    # Drop drive-absolute leftovers like D:/...
    if len(p) >= 2 and p[1] == ":":
        parts = Path(p).parts
        for i, part in enumerate(parts):
            if part in ("_OUT", ".01_OUT"):
                return "/".join(parts[i + 1 :])
        return Path(p).name
    return p


def resolve_media_file(
    raw: str | None,
    *,
    live_root: Path | None = None,
    archive_root: Path | None = None,
) -> Path | None:
    """Return an existing file under live then archive, or None."""
    rel = normalize_rel_path(raw)
    if not rel:
        return None
    live = (live_root or MATRIX_SEEDS_OUT).resolve()
    archive = (archive_root or ARCHIVE_OUT).resolve()
    roots = [live]
    if live_root is None:
        roots.append(LEGACY_MATRIX_OUT.resolve())
    roots.append(archive)
    for root in roots:
        candidate = (root / rel).resolve()
        try:
            candidate.relative_to(root)
        except ValueError:
            continue
        if candidate.is_file():
            return candidate
    return None
