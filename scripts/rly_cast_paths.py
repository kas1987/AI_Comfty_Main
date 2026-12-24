"""Resolve staying-lab cast paths across the Veil RLY split.

Pure stdlib. When ``VEIL_RLY_ROOT`` is unset or blank, every helper resolves
under the sibling ``<REPO_ROOT.parent>/.135_Veil_RLY/cast/`` tree. An explicit
``VEIL_RLY_ROOT`` still wins. Helpers never fall back to this repository's
``docs/rly/`` mirror. Drive letters are never hardcoded.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any
from urllib.parse import quote

REPO_ROOT = Path(__file__).resolve().parents[1]
_DEFAULT_VEIL_DIRNAME = ".135_Veil_RLY"
# Matches scripts/rly_active_roster.py ARCHIVED_UNDER_21: the live archive is
# gitignored, so staying bust runners keep a static withheld set when the
# default roster file is absent. A present-but-malformed roster still fails
# closed. Parsed slugs are always unioned with this floor so a partial
# valid roster cannot silently drop a withheld identity.
_STATIC_ARCHIVED_UNDER_21 = frozenset({"georgia", "ione", "taliya", "winnie"})
# Matches rly_lab_readiness._is_safe_slug: lowercase [a-z0-9_], no leading
# or trailing underscore, no separators or control characters.
_SLUG_CHARS = frozenset("abcdefghijklmnopqrstuvwxyz0123456789_")
_DRIVE_ABS_RE = re.compile(r"^[A-Za-z]:[\\/]")
_SEPARATORS_RE = re.compile(r"[\\/]+")


class CastPathError(ValueError):
    """Raised when VEIL_RLY_ROOT cannot be used as a cast root."""


def _validate_veil_rly_root(text: str) -> Path:
    """Reject UNC, extended, traversal, relative, and NUL roots before disk I/O.

    Matches ``pipeline/config.py`` ``validate_drive_path`` and HITL ``roots.rs``:
    an explicitly set root must be an absolute local drive path on Windows, or
    a POSIX absolute path on non-Windows.
    """
    if "\x00" in text:
        raise CastPathError("VEIL_RLY_ROOT must not contain NUL")
    unified = text.replace("/", "\\")
    if (
        text.startswith(("\\\\?\\", "\\\\.\\", "//?/", "//./"))
        or unified.startswith(("\\\\?\\", "\\\\.\\", "\\??\\"))
        or "\\?\\" in unified
        or "\\.\\" in unified
    ):
        raise CastPathError("VEIL_RLY_ROOT must not be an extended or device path")
    if (
        text.startswith(("\\\\", "//", "\\/", "/\\"))
        or unified.startswith("\\\\")
    ):
        raise CastPathError("VEIL_RLY_ROOT must not be a UNC path")
    if any(part == ".." for part in _SEPARATORS_RE.split(text)):
        raise CastPathError("VEIL_RLY_ROOT must not contain '..'")
    if os.name == "nt":
        if not _DRIVE_ABS_RE.match(text):
            raise CastPathError(
                "VEIL_RLY_ROOT must be an absolute local drive path"
            )
    elif not text.startswith("/"):
        raise CastPathError("VEIL_RLY_ROOT must be an absolute POSIX path")
    path = Path(text)
    if not path.is_absolute():
        raise CastPathError("VEIL_RLY_ROOT must be an absolute path")
    return path


def veil_rly_root_explicit() -> bool:
    """True when ``VEIL_RLY_ROOT`` is set to a non-blank value."""
    raw = os.environ.get("VEIL_RLY_ROOT")
    if raw is None:
        return False
    return bool(str(raw).strip())


def default_veil_rly_root() -> Path:
    """Sibling Veil checkout next to this repository root.

    Uses ``REPO_ROOT.parent / ".135_Veil_RLY"`` so a main checkout at
    ``D:\\.000_CUI`` resolves to ``D:\\.135_Veil_RLY``. A ``.wt`` worktree
    parent is ``D:\\.wt\\.000_CUI``, so callers there should set
    ``VEIL_RLY_ROOT`` to the live sibling.
    """
    sibling = REPO_ROOT.parent / _DEFAULT_VEIL_DIRNAME
    return _validate_veil_rly_root(str(sibling))


def veil_rly_root() -> Path:
    """Return the configured Veil root, or the sibling default when unset/blank."""
    raw = os.environ.get("VEIL_RLY_ROOT")
    if raw is None:
        return default_veil_rly_root()
    text = str(raw).strip()
    if not text:
        return default_veil_rly_root()
    return _validate_veil_rly_root(text)


def prompt_alignments_path() -> Path:
    return veil_rly_root() / "cast" / "registries" / "prompt_alignments.json"


def profiles_dir() -> Path:
    return veil_rly_root() / "cast" / "profiles"


def under21_archive_dir() -> Path:
    return veil_rly_root() / "cast" / "archive" / "under_21"


def under21_roster_path() -> Path:
    return under21_archive_dir() / "roster.json"


def excluded_under_21_path() -> Path:
    """Clean-clone exclusion registry under the resolved Veil root."""
    return veil_rly_root() / "cast" / "registries" / "excluded_under_21.json"


def veil_bust_baseline_db_path() -> Path:
    """Rebuildable bust-baseline SQLite projection under the Veil root."""
    return veil_rly_root() / "dbs" / "rly_bust_baseline" / "rly_bust_baseline.db"


def under21_exclusion_path() -> Path:
    """Preferred under-21 source: excluded registry if present, else roster.json."""
    excluded = excluded_under_21_path()
    if excluded.is_file():
        return excluded
    return under21_roster_path()


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Fail closed on duplicate JSON keys. Matches lab-readiness parsing."""
    out: dict[str, Any] = {}
    for key, value in pairs:
        if key in out:
            raise ValueError(f"duplicate JSON key: {key!r}")
        out[key] = value
    return out


def _is_safe_slug(value: str) -> bool:
    return (
        bool(value)
        and value == value.lower()
        and all(ch in _SLUG_CHARS for ch in value)
        and not value.startswith("_")
        and not value.endswith("_")
    )


def _load_slug_object(path: Path, *, label: str) -> dict[str, Any]:
    try:
        payload = json.loads(
            path.read_text(encoding="utf-8-sig"),
            object_pairs_hook=_reject_duplicate_keys,
        )
    except json.JSONDecodeError as exc:
        raise ValueError(f"{label} is malformed: {path}") from exc
    except ValueError as exc:
        if "duplicate JSON key" in str(exc):
            raise ValueError(f"{label} has a duplicate JSON key: {path}") from exc
        raise ValueError(f"{label} is malformed: {path}") from exc
    except (OSError, UnicodeError, RecursionError) as exc:
        raise ValueError(f"{label} is malformed: {path}") from exc
    if not isinstance(payload, dict):
        raise ValueError(f"{label} must be a JSON object: {path}")
    return payload


def _slugs_from_roster(path: Path) -> set[str]:
    payload = _load_slug_object(path, label="under-21 roster")
    slugs = payload.get("slugs")
    if not isinstance(slugs, list) or not slugs:
        raise ValueError(f"under-21 roster is missing a slugs list: {path}")
    out: set[str] = set()
    for item in slugs:
        if not isinstance(item, str) or not item.strip():
            raise ValueError(f"under-21 roster has an invalid slug: {path}")
        slug = item.strip().lower()
        if not _is_safe_slug(slug):
            raise ValueError(f"under-21 roster has an invalid slug: {path}")
        out.add(slug)
    return out


def _slugs_from_excluded_registry(path: Path) -> set[str]:
    payload = _load_slug_object(path, label="excluded under-21 registry")
    slugs = payload.get("slugs")
    if not isinstance(slugs, list) or not slugs:
        raise ValueError(f"excluded under-21 registry is missing a slugs list: {path}")
    out: set[str] = set()
    for item in slugs:
        if not isinstance(item, str):
            raise ValueError(f"excluded under-21 registry has an invalid slug: {path}")
        slug = item.strip()
        if not _is_safe_slug(slug):
            raise ValueError(f"excluded under-21 registry has an invalid slug: {path}")
        out.add(slug)
    return out


def archived_under_21_slugs(roster_path: Path | None = None) -> frozenset[str]:
    """Return archived under-21 slugs from roster.json or the clean-clone registry.

    ``rly_active_roster.ARCHIVED_UNDER_21`` is a static frozenset and does not
    read disk. When the default sibling roster is missing and
    ``VEIL_RLY_ROOT`` is unset, this helper returns that same static set so
    staying bust runners keep importing in worktrees whose parent is not the
    live drive root. An explicit path, an explicit ``VEIL_RLY_ROOT``, or a
    present-but-malformed roster fails closed. When
    ``cast/registries/excluded_under_21.json`` exists, that registry is read
    instead of ``archive/under_21/roster.json``. A valid source is unioned
    with the static floor so a partial ``slugs`` list cannot drop a withheld
    identity.
    """
    explicit = roster_path is not None
    configured = veil_rly_root_explicit()
    if explicit:
        path = Path(roster_path)
        if not path.is_file():
            raise FileNotFoundError(f"under-21 roster not found: {path}")
        return frozenset(_STATIC_ARCHIVED_UNDER_21 | _slugs_from_roster(path))
    excluded = excluded_under_21_path()
    if excluded.is_file():
        return frozenset(_STATIC_ARCHIVED_UNDER_21 | _slugs_from_excluded_registry(excluded))
    path = under21_roster_path()
    if not path.is_file():
        if configured:
            raise FileNotFoundError(f"under-21 roster not found: {path}")
        return _STATIC_ARCHIVED_UNDER_21
    return frozenset(_STATIC_ARCHIVED_UNDER_21 | _slugs_from_roster(path))


def ro_sqlite_uri(path: Path) -> str:
    """Read-only SQLite file URI. Matches ``rly_atlas_db._ro_uri``."""
    resolved = Path(path).resolve().as_posix()
    encoded = quote(resolved, safe="/:")
    return f"file:{encoded}?mode=ro"
