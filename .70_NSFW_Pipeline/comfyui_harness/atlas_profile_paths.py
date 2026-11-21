"""Canonical paths for Atlas profiles after the media/metadata layout migration."""
from __future__ import annotations

import re
from pathlib import Path

ATLAS_ROOT = Path(r"D:\.101_Persona_Metadata_Atlas")
ACTIVE_PROFILE_FOLDER = ".01_Active_Atlas_Profiles"
WATERSPORTS_HOLD = "watersports_hold"
_HOLD_CACHE: dict[str, tuple[int, dict[str, dict]]] = {}


def atlas_root_from(root: str | Path | None = None) -> Path:
    path = Path(root or ATLAS_ROOT).resolve()
    if path.name == ACTIVE_PROFILE_FOLDER:
        return path.parent
    return path


def watersports_manifest_path(root: str | Path | None = None) -> Path:
    return atlas_root_from(root) / "_quarantine" / "watersports" / "MANIFEST.json"


def watersports_record(slug: str, root: str | Path | None = None) -> dict | None:
    """A performer with an IAFD pee or golden-shower scene stays out of the active set."""
    path = watersports_manifest_path(root)
    if not path.is_file():
        return None
    key = str(path)
    stamp = path.stat().st_mtime_ns
    cached = _HOLD_CACHE.get(key)
    if cached is None or cached[0] != stamp:
        import json

        payload = json.loads(path.read_text(encoding="utf-8"))
        rows = {
            row["slug"]: row
            for row in payload.get("performers") or []
            if row.get("slug")
        }
        _HOLD_CACHE[key] = (stamp, rows)
        cached = _HOLD_CACHE[key]
    return cached[1].get(slug)


def profiles_root(root: str | Path | None = None) -> Path:
    """Accept either the Atlas repository root or its active-profile root."""
    path = Path(root or ATLAS_ROOT).resolve()
    active = path / ACTIVE_PROFILE_FOLDER
    return active if active.is_dir() else path


def profile_dir(slug: str, root: str | Path | None = None) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", slug) or slug.startswith((".", "_")):
        raise ValueError(f"Invalid Atlas profile slug: {slug!r}")
    held = watersports_record(slug, root)
    if held:
        tags = ",".join(held.get("tags") or [])
        raise FileNotFoundError(
            f"Atlas profile is on the watersports hold: {slug} ({tags}). "
            "Pee and golden-shower scenes stay unparsed until that performer is released or deleted."
        )
    profiles = profiles_root(root).resolve()
    profile = profiles / slug
    if profile.is_symlink() or profile.resolve().parent != profiles or not profile.is_dir():
        raise FileNotFoundError(f"Atlas profile not found: {slug}")
    return profile.resolve()


def images_root(slug: str, root: str | Path | None = None) -> Path:
    return profile_dir(slug, root) / "media" / "images"


def videos_root(slug: str, root: str | Path | None = None) -> Path:
    return profile_dir(slug, root) / "media" / "videos"


def metadata_root(slug: str, root: str | Path | None = None) -> Path:
    return profile_dir(slug, root) / "metadata"


def profile_metadata_path(slug: str, name: str, root: str | Path | None = None) -> Path:
    """Resolve canonical profile metadata, with root-level read fallback for legacy records."""
    profile = profile_dir(slug, root)
    canonical = profile / "metadata" / "profile" / name
    if canonical.is_file() or (profile / "metadata").is_dir():
        return canonical
    return profile / name


def face_metadata_path(slug: str, name: str = "FACE_TAXONOMY.json", root: str | Path | None = None) -> Path:
    profile = profile_dir(slug, root)
    canonical = profile / "metadata" / "face" / name
    historical = profile / "metadata" / "face" / "legacy" / name
    if canonical.is_file():
        return canonical
    if historical.is_file():
        return historical
    if canonical.parent.is_dir():
        return canonical
    return profile / name


def canonical_profile_files(root: str | Path | None = None) -> list[Path]:
    """Return canonical profile files from direct active-profile children."""
    profiles = profiles_root(root)
    if not profiles.is_dir():
        return []
    result = []
    for folder in sorted(profiles.iterdir(), key=lambda item: item.name.casefold()):
        if not folder.is_dir() or folder.is_symlink() or folder.name.startswith((".", "_")):
            continue
        try:
            path = profile_metadata_path(folder.name, "CHARACTER_PROFILE.json", profiles)
        except (ValueError, FileNotFoundError):
            continue
        if path.is_file():
            result.append(path)
    return result


def stage_dir(slug: str, stage: str, root: str | Path | None = None) -> Path:
    return images_root(slug, root) / "stages" / stage
