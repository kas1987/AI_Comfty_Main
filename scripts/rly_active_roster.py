"""Active RLY roster helpers. Under-21 cards live in the archive, not here."""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
RLY_DIR = REPO_ROOT / "docs" / "rly"
ARCHIVE_DIR = RLY_DIR / "archive" / "under_21"
ARCHIVE_INDEX = ARCHIVE_DIR / "roster.json"
ARCHIVED_UNDER_21 = frozenset({"georgia", "ione", "taliya", "winnie"})
ARCHIVED_FOLDERS = frozenset({"Georgia", "Ione", "Taliya", "Winnie"})
ACTIVE_COUNT = 78
ACTIVE_LOCK_READY = 47
SHELF_ARCHIVE = (
    REPO_ROOT / "Models" / "loras" / "Krea2" / "characters" / "_archive_rly_under_21"
)


def is_archived_slug(slug: str | None) -> bool:
    return str(slug or "").strip().lower() in ARCHIVED_UNDER_21


def is_archived_folder(name: str | None) -> bool:
    return str(name or "").strip() in ARCHIVED_FOLDERS
