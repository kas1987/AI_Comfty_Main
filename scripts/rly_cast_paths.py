"""Resolve staying-lab cast paths across the Veil RLY split.

Pure stdlib. When ``VEIL_RLY_ROOT`` is unset or blank, every helper resolves
under the sibling ``<REPO_ROOT.parent>/.135_Veil_RLY/cast/`` tree. An explicit
``VEIL_RLY_ROOT`` still wins. Helpers never fall back to this repository's
``docs/rly/`` mirror. Drive letters are never hardcoded.

Author-media vault resolution (``VEIL_RLY_MEDIA_ROOT`` / ``paths.media_root``):

* Blank ``VEIL_RLY_ROOT`` is treated as unset (sibling default).
* If ``VEIL_RLY_MEDIA_ROOT`` is present in the environment, a blank, invalid,
  or non-directory value fails closed — matching ``pipeline/config.py``,
  Veil ``rly_cast_config.media_root()``, HITL ``roots.rs``, and ADR 0052.
  Config defaults keep the same shape checks and may be absent on disk so
  isolated worktrees and CI still load.
* When the env override is unset and ``cast_paths.toml`` is missing,
  ``configured_media_root()`` returns ``None`` so isolated worktrees keep
  reading shelf ``author/``. A present-but-malformed ``cast_paths.toml``
  fails closed. ``paths.author_rel`` defaults to ``"author"`` when omitted.
"""

from __future__ import annotations

import json
import os
import re
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal
from urllib.parse import quote

REPO_ROOT = Path(__file__).resolve().parents[1]
_DEFAULT_VEIL_DIRNAME = ".135_Veil_RLY"
_REF_MEDIA_DIRNAME = ".116_Ref_Media"
# Matches .135 pipeline/config.py and rly_cast_config.py.
FORBIDDEN_MEDIA_DIR_NAMES = frozenset({".121_studio_media", ".116_ref_media"})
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
_DEFAULT_AUTHOR_REL = "author"


class CastPathError(ValueError):
    """Raised when VEIL_RLY_ROOT cannot be used as a cast root."""


@dataclass(frozen=True)
class AuthorDirResolution:
    """Structured author-folder lookup. Separates missing from unsafe escape."""

    status: Literal["vault_hit", "shelf_fallback", "missing", "rejected"]
    author_dir: Path | None
    containment_root: Path | None
    source: Literal["vault", "shelf"] | None
    reason: str | None = None


def _validate_abs_drive_path(text: str, *, label: str) -> Path:
    """Reject UNC, extended, traversal, relative, and NUL roots before disk I/O.

    Matches ``pipeline/config.py`` ``validate_drive_path`` and HITL ``roots.rs``:
    an explicitly set root must be an absolute local drive path on Windows, or
    a POSIX absolute path on non-Windows.
    """
    if "\x00" in text:
        raise CastPathError(f"{label} must not contain NUL")
    unified = text.replace("/", "\\")
    if (
        text.startswith(("\\\\?\\", "\\\\.\\", "//?/", "//./"))
        or unified.startswith(("\\\\?\\", "\\\\.\\", "\\??\\"))
        or "\\?\\" in unified
        or "\\.\\" in unified
    ):
        raise CastPathError(f"{label} must not be an extended or device path")
    if (
        text.startswith(("\\\\", "//", "\\/", "/\\"))
        or unified.startswith("\\\\")
    ):
        raise CastPathError(f"{label} must not be a UNC path")
    if any(part == ".." for part in _SEPARATORS_RE.split(text)):
        raise CastPathError(f"{label} must not contain '..'")
    if os.name == "nt":
        if not _DRIVE_ABS_RE.match(text):
            raise CastPathError(f"{label} must be an absolute local drive path")
    elif not text.startswith("/"):
        raise CastPathError(f"{label} must be an absolute POSIX path")
    path = Path(text)
    if not path.is_absolute():
        raise CastPathError(f"{label} must be an absolute path")
    return path


def _validate_veil_rly_root(text: str) -> Path:
    """Reject UNC, extended, traversal, relative, and NUL Veil roots."""
    return _validate_abs_drive_path(text, label="VEIL_RLY_ROOT")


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


def is_safe_slug(slug: str) -> bool:
    """True when ``slug`` is a lowercase ``[a-z0-9_]`` identity token."""
    return (
        isinstance(slug, str)
        and bool(slug)
        and slug == slug.lower()
        and all(ch in _SLUG_CHARS for ch in slug)
        and not slug.startswith("_")
        and not slug.endswith("_")
    )


# Compatibility alias for callers that have not migrated off the private name.
_is_safe_slug = is_safe_slug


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
        if not is_safe_slug(slug):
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
        if not is_safe_slug(slug):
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


def _validate_author_rel(value: Any) -> str:
    """Return a safe relative ``author_rel``; fail closed on escape tokens."""
    if not isinstance(value, str) or not value.strip():
        raise CastPathError("paths.author_rel must be a non-empty relative path")
    text = value.strip()
    if "\x00" in text:
        raise CastPathError("paths.author_rel must not contain NUL")
    unified = text.replace("/", "\\")
    if (
        text.startswith(("\\\\?\\", "\\\\.\\", "//?/", "//./", "\\\\", "//", "\\/", "/\\"))
        or unified.startswith(("\\\\?\\", "\\\\.\\", "\\??\\", "\\\\"))
        or "\\?\\" in unified
        or "\\.\\" in unified
    ):
        raise CastPathError("paths.author_rel must not be a UNC or extended path")
    if Path(text).is_absolute() or _DRIVE_ABS_RE.match(text) or text.startswith(("/", "\\")):
        raise CastPathError("paths.author_rel must be a relative path")
    if any(part == ".." for part in _SEPARATORS_RE.split(text)):
        raise CastPathError("paths.author_rel must not contain '..'")
    return text


def _cast_paths_toml_path() -> Path:
    return veil_rly_root() / "cast_paths.toml"


def _load_cast_paths_toml() -> dict[str, Any] | None:
    """Parse ``cast_paths.toml``. ``None`` means the file is absent."""
    path = _cast_paths_toml_path()
    if not path.is_file():
        return None
    try:
        with path.open("rb") as handle:
            data = tomllib.load(handle)
    except (OSError, UnicodeError, tomllib.TOMLDecodeError) as exc:
        raise CastPathError(f"cast_paths.toml is malformed: {path}") from exc
    if not isinstance(data, dict):
        raise CastPathError(f"cast_paths.toml must be a table: {path}")
    return data


def _paths_table(data: dict[str, Any]) -> dict[str, Any]:
    paths = data.get("paths")
    if not isinstance(paths, dict):
        raise CastPathError("cast_paths.toml is missing a [paths] table")
    return paths


def _configured_author_rel() -> str:
    data = _load_cast_paths_toml()
    if data is None:
        return _DEFAULT_AUTHOR_REL
    paths = _paths_table(data)
    if "author_rel" not in paths:
        return _DEFAULT_AUTHOR_REL
    return _validate_author_rel(paths.get("author_rel"))


def _path_is_relative_to(path: Path, root: Path) -> bool:
    try:
        resolved_path = path.resolve()
        resolved_root = root.resolve()
    except OSError as exc:
        raise CastPathError(
            f"Cannot resolve media_root containment check for {path}: {exc}"
        ) from exc
    return resolved_path == resolved_root or resolved_path.is_relative_to(resolved_root)


def _forbidden_media_part(path: Path) -> str | None:
    try:
        parts = path.resolve().parts
    except OSError:
        parts = path.parts
    for part in parts:
        if part.lower() in FORBIDDEN_MEDIA_DIR_NAMES:
            return part
    return None


def _reject_unusable_media_root(path: Path) -> Path:
    """Fail closed when ``path`` nests with hub, Veil, or forbidden media trees."""
    hub = REPO_ROOT
    veil = veil_rly_root()
    sibling_veil = REPO_ROOT.parent / _DEFAULT_VEIL_DIRNAME
    ref_media = REPO_ROOT.parent / _REF_MEDIA_DIRNAME
    if _path_is_relative_to(path, hub):
        raise CastPathError(
            f"media_root must not resolve inside the CUI hub: {path}"
        )
    if _path_is_relative_to(hub, path):
        raise CastPathError(
            f"CUI hub must not resolve inside media_root: {path}"
        )
    if _path_is_relative_to(path, veil) or _path_is_relative_to(path, sibling_veil):
        raise CastPathError(
            f"media_root must not resolve inside the Veil RLY git repo: {path}"
        )
    if _path_is_relative_to(veil, path) or _path_is_relative_to(sibling_veil, path):
        raise CastPathError(
            f"Veil RLY git repo must not resolve inside media_root: {path}"
        )
    if _path_is_relative_to(path, ref_media):
        raise CastPathError(
            f"media_root must not resolve inside {_REF_MEDIA_DIRNAME}: {path}"
        )
    if _path_is_relative_to(ref_media, path):
        raise CastPathError(
            f"{_REF_MEDIA_DIRNAME} must not resolve inside media_root: {path}"
        )
    forbidden = _forbidden_media_part(path)
    if forbidden is not None:
        raise CastPathError(
            f"media_root must not resolve inside forbidden media directory {forbidden!r}"
        )
    return path


def configured_media_root() -> Path | None:
    """Return the configured media vault root, or ``None`` when unconfigured.

    ``VEIL_RLY_MEDIA_ROOT`` wins when present. A blank override fails closed.
    After shape checks, a set override must name an existing directory.
    Otherwise ``paths.media_root`` is read from ``cast_paths.toml``. When the
    env override is unset and the TOML file is missing, return ``None`` so
    callers can fall back to shelf ``author/``. A present TOML file that is
    malformed, missing ``[paths]``, or missing ``media_root`` fails closed.
    A TOML ``media_root`` that exists on disk as a file also fails closed.
    Config defaults may be absent on disk so isolated worktrees and CI still
    load. Nested or forbidden vaults (hub, Veil, ``.116_Ref_Media``, and
    ``FORBIDDEN_MEDIA_DIR_NAMES``) fail closed.
    """
    if "VEIL_RLY_MEDIA_ROOT" in os.environ:
        raw = os.environ.get("VEIL_RLY_MEDIA_ROOT")
        if not isinstance(raw, str) or not raw.strip():
            raise CastPathError(
                "VEIL_RLY_MEDIA_ROOT is set but empty; refusing silent fallback"
            )
        path = _validate_abs_drive_path(raw.strip(), label="VEIL_RLY_MEDIA_ROOT")
        if not path.is_dir():
            raise CastPathError(
                f"VEIL_RLY_MEDIA_ROOT is not a directory: {path}"
            )
        return _reject_unusable_media_root(path)
    data = _load_cast_paths_toml()
    if data is None:
        return None
    paths = _paths_table(data)
    media = paths.get("media_root")
    if not isinstance(media, str) or not media.strip():
        raise CastPathError(
            "cast_paths.toml [paths].media_root must be a non-empty string"
        )
    path = _validate_abs_drive_path(media.strip(), label="paths.media_root")
    if path.exists() and not path.is_dir():
        raise CastPathError(f"paths.media_root is not a directory: {path}")
    return _reject_unusable_media_root(path)


def media_author_root() -> Path | None:
    """Return ``media_root / author_rel`` when a media vault is configured."""
    root = configured_media_root()
    if root is None:
        return None
    rel = _configured_author_rel()
    author_root = root / rel
    try:
        resolved_root = root.resolve()
        resolved_author = author_root.resolve()
    except OSError as exc:
        raise CastPathError(f"media author root cannot be resolved: {author_root}") from exc
    if resolved_author != resolved_root and not resolved_author.is_relative_to(resolved_root):
        raise CastPathError("paths.author_rel must stay inside media_root")
    return author_root


def _lexists(path: Path) -> bool:
    return os.path.lexists(path)


def _resolved_contained_dir(path: Path, root: Path) -> Path | None:
    """Return the resolved directory iff it stays strictly inside ``root``."""
    try:
        if not path.exists() or not path.is_dir():
            return None
        resolved = path.resolve()
        root_resolved = root.resolve()
    except OSError:
        return None
    if resolved == root_resolved or not resolved.is_relative_to(root_resolved):
        return None
    return resolved


def _slug_is_archived_under_21(slug: str) -> bool:
    """True when ``slug`` is withheld, or when the under-21 source fails closed."""
    try:
        return slug in archived_under_21_slugs()
    except (OSError, ValueError, CastPathError):
        return True


def resolve_author_dir_result(
    slug: str, shelf_folder: Path, *, warn: bool = True
) -> AuthorDirResolution:
    """Resolve one character's author-media folder with an explicit status.

    Whole-folder precedence: a present vault slug directory that stays strictly
    inside ``media_author_root()`` is a ``vault_hit`` even when empty. Shelf
    fallback happens only when that vault slug directory is absent. A vault
    slug path that exists (including a symlink or junction) and escapes
    containment is ``rejected`` with no shelf fallback. Archived under-21
    slugs never return a vault hit.
    """
    shelf_folder = Path(shelf_folder)
    primary_root = media_author_root()
    safe = isinstance(slug, str) and is_safe_slug(slug)
    archived = bool(safe and _slug_is_archived_under_21(slug))

    if primary_root is not None and safe and not archived:
        primary = primary_root / slug
        if _lexists(primary):
            contained = _resolved_contained_dir(primary, primary_root)
            if contained is None:
                return AuthorDirResolution(
                    status="rejected",
                    author_dir=None,
                    containment_root=None,
                    source=None,
                    reason=(
                        f"vault author directory for {slug!r} escapes "
                        f"{primary_root} or failed containment: {primary}"
                    ),
                )
            return AuthorDirResolution(
                status="vault_hit",
                author_dir=contained,
                containment_root=contained,
                source="vault",
            )

    fallback = shelf_folder / "author"
    if _lexists(fallback):
        contained = _resolved_contained_dir(fallback, shelf_folder)
        if contained is not None:
            if warn and primary_root is not None:
                print(
                    f"warning: author media for {slug!r} missing under {primary_root}; "
                    f"falling back to {contained}",
                    file=sys.stderr,
                )
            try:
                containment = shelf_folder.resolve()
            except OSError:
                containment = shelf_folder
            return AuthorDirResolution(
                status="shelf_fallback",
                author_dir=contained,
                containment_root=containment,
                source="shelf",
            )
    return AuthorDirResolution(
        status="missing",
        author_dir=None,
        containment_root=None,
        source=None,
        reason=f"no usable author directory for {slug!r}",
    )


def resolve_author_dir(
    slug: str, shelf_folder: Path, *, warn: bool = True
) -> tuple[Path, Path] | None:
    """Resolve one character's author-media folder.

    Returns ``(chosen_author_dir, containment_root)``. ``containment_root`` is
    the directory that harvested files must stay inside: the resolved slug
    directory for a vault hit (per-slug containment), or ``shelf_folder`` for
    a shelf fallback.

    Compatibility wrapper around ``resolve_author_dir_result()``. Raises
    ``CastPathError`` when the vault slug directory exists but fails
    containment. Returns ``None`` when neither folder is usable.
    """
    result = resolve_author_dir_result(slug, shelf_folder, warn=warn)
    if result.status == "rejected":
        raise CastPathError(
            result.reason
            or f"vault author directory for {slug!r} failed containment"
        )
    if result.status == "missing":
        return None
    if result.author_dir is None or result.containment_root is None:
        raise CastPathError(
            f"author directory resolution for {slug!r} is incomplete"
        )
    return result.author_dir, result.containment_root
