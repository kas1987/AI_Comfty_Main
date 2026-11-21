"""
migrate_scraped_models.py
Normalize E:/scraped_models character folder names and sync models.db.

Usage:
    python migrate_scraped_models.py --dry-run            # print plan, no changes
    python migrate_scraped_models.py                      # execute capitalized renames only
    python migrate_scraped_models.py --normalize-hyphens  # also rename hyphenated folders
    python migrate_scraped_models.py --rename-lora-dir    # also rename "LoRA Build Set" subdirs
    python migrate_scraped_models.py --backup             # ZIP affected folders before rename

State file (idempotency): D:/.000_AI/logs/migration-state-YYYY-MM-DD.json
"""

import argparse
import json
import logging
import os
import shutil
import sqlite3
import sys
import zipfile
from datetime import date
from pathlib import Path

# ---------------------------------------------------------------------------
# Configurable constants (override via env var or edit here, no hardcoded drives)
# ---------------------------------------------------------------------------
SCRAPED_MODELS_DIR = Path(os.environ.get("SCRAPED_MODELS_DIR", r"E:\scraped_models"))
DB_PATH = Path(os.environ.get("MODELS_DB_PATH", r"D:\.000_AI\models.db"))
LOGS_DIR = Path(os.environ.get("MIGRATION_LOGS_DIR", r"D:\.000_AI\logs"))

STATE_FILE = LOGS_DIR / f"migration-state-{date.today().isoformat()}.json"

LORA_OLD = "LoRA Build Set"
LORA_NEW = "lora_build_set"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Detection helpers
# ---------------------------------------------------------------------------

def is_capitalized_underscore(name: str) -> bool:
    """True if folder name starts with an uppercase letter and contains underscores."""
    return bool(name) and name[0].isupper() and "_" in name


def is_hyphenated_lowercase(name: str) -> bool:
    """True if folder name is all-lowercase with hyphens (no uppercase, has hyphen)."""
    return "-" in name and name == name.lower() and "_" not in name


def collect_renames(
    base: Path,
    normalize_hyphens: bool,
) -> list[dict]:
    """
    Return a list of rename operations for character folders.
    Each entry: {old_name, new_name, old_path, new_path, reason}
    """
    ops = []
    for entry in sorted(base.iterdir()):
        if not entry.is_dir():
            continue
        name = entry.name
        if is_capitalized_underscore(name):
            new_name = name.lower()
            ops.append({
                "old_name": name,
                "new_name": new_name,
                "old_path": str(entry),
                "new_path": str(base / new_name),
                "reason": "capitalized_underscore",
            })
        elif normalize_hyphens and is_hyphenated_lowercase(name):
            new_name = name.replace("-", "_")
            ops.append({
                "old_name": name,
                "new_name": new_name,
                "old_path": str(entry),
                "new_path": str(base / new_name),
                "reason": "hyphenated_lowercase",
            })
    return ops


def collect_lora_renames(base: Path, folder_name: str) -> list[dict]:
    """Return rename ops for 'LoRA Build Set' subdirs inside a character folder."""
    ops = []
    lora_old = base / folder_name / LORA_OLD
    if lora_old.is_dir():
        ops.append({
            "old_name": LORA_OLD,
            "new_name": LORA_NEW,
            "old_path": str(lora_old),
            "new_path": str(base / folder_name / LORA_NEW),
            "reason": "lora_build_set",
        })
    return ops


# ---------------------------------------------------------------------------
# Internal-file rename helpers
# ---------------------------------------------------------------------------

def internal_file_renames(folder: Path, old_slug: str, new_slug: str) -> list[tuple[Path, Path]]:
    """
    Collect (src, dst) pairs for files inside `folder` that match:
        {old_slug}_*.json  or  {old_slug}_*.md
    """
    pairs = []
    prefix = old_slug + "_"
    for child in folder.iterdir():
        if child.is_file() and child.name.startswith(prefix):
            suffix = child.name[len(prefix):]
            if suffix.endswith(".json") or suffix.endswith(".md"):
                new_name = new_slug + "_" + suffix
                pairs.append((child, folder / new_name))
    return pairs


# ---------------------------------------------------------------------------
# State file (idempotency)
# ---------------------------------------------------------------------------

def load_state(state_file: Path) -> dict:
    if state_file.exists():
        try:
            return json.loads(state_file.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def save_state(state_file: Path, state: dict) -> None:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    state_file.write_text(json.dumps(state, indent=2), encoding="utf-8")


# ---------------------------------------------------------------------------
# Backup
# ---------------------------------------------------------------------------

def backup_folder(folder: Path) -> Path:
    zip_path = LOGS_DIR / f"backup_{folder.name}_{date.today().isoformat()}.zip"
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for file in folder.rglob("*"):
            if file.is_file():
                zf.write(file, file.relative_to(folder.parent))
    log.info("Backup written: %s", zip_path)
    return zip_path


# ---------------------------------------------------------------------------
# Database update
# ---------------------------------------------------------------------------

def db_update_directory(
    db_path: Path,
    old_slug: str,
    new_directory: str,
    dry_run: bool,
) -> bool:
    """
    Update model_directory for the row whose model_slug matches old_slug (case-insensitive).
    The slug is already lowercase in the DB, so we match on LOWER(model_slug).
    Returns True if a row was found/updated (or would be in dry-run).
    """
    if not db_path.exists():
        log.warning("DB not found at %s — skipping DB update", db_path)
        return False

    conn = sqlite3.connect(str(db_path))
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT model_slug, model_directory FROM models WHERE LOWER(model_slug) = ?",
            (old_slug.lower(),),
        )
        row = cur.fetchone()
        if row is None:
            log.warning("No DB row for slug '%s' — skipping DB update", old_slug)
            return False

        current_slug, current_dir = row
        log.info(
            "DB: model_slug='%s'  directory: '%s' -> '%s'%s",
            current_slug,
            current_dir,
            new_directory,
            "  [DRY-RUN]" if dry_run else "",
        )

        if not dry_run:
            cur.execute(
                "UPDATE models SET model_directory = ?, updated_at = datetime('now')"
                " WHERE LOWER(model_slug) = ?",
                (new_directory, old_slug.lower()),
            )
            conn.commit()
        return True
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Core execution
# ---------------------------------------------------------------------------

def execute_rename(op: dict, base: Path, state: dict, dry_run: bool, do_backup: bool) -> bool:
    """
    Execute one folder rename operation. Returns True if action taken (or would be in dry-run).
    Skips if destination already exists or op already in state.
    """
    old_name = op["old_name"]
    new_name = op["new_name"]
    old_path = Path(op["old_path"])
    new_path = Path(op["new_path"])

    # Idempotency: already done
    state_key = f"{op['reason']}:{old_name}"
    if state_key in state:
        log.info("SKIP (already done): %s", old_name)
        return False

    # Destination already exists
    if new_path.exists() and not old_path.exists():
        log.info("SKIP (dest exists, source gone): %s -> %s", old_name, new_name)
        state[state_key] = {"status": "skipped_dest_exists", "new_name": new_name}
        return False

    if new_path.exists() and old_path.exists():
        log.warning("SKIP (both src and dst exist — manual resolution needed): %s", old_name)
        return False

    if not old_path.exists():
        log.warning("SKIP (source not found): %s", old_name)
        return False

    # Determine internal file renames (only for character folder renames, not lora subdirs)
    file_pairs: list[tuple[Path, Path]] = []
    if op["reason"] in ("capitalized_underscore", "hyphenated_lowercase"):
        file_pairs = internal_file_renames(old_path, old_name, new_name)

    # Print plan
    log.info(
        "%s: %s -> %s  [%s]%s",
        "DRY-RUN" if dry_run else "RENAME",
        old_path,
        new_path,
        op["reason"],
        "" if not file_pairs else f"  (+{len(file_pairs)} internal files)",
    )
    for src, dst in file_pairs:
        log.info("  file: %s -> %s", src.name, dst.name)

    if dry_run:
        return True

    # Backup before touching anything
    if do_backup:
        backup_folder(old_path)

    # Rename internal files first (while folder still has old name)
    for src, dst in file_pairs:
        if dst.exists():
            log.warning("  SKIP file (dest exists): %s", dst.name)
            continue
        try:
            src.rename(dst)
            log.info("  renamed file: %s -> %s", src.name, dst.name)
        except OSError as exc:
            log.error("  FAILED file rename %s: %s", src.name, exc)
            return False

    # Rename the folder
    try:
        old_path.rename(new_path)
        log.info("Renamed folder: %s -> %s", old_name, new_name)
    except OSError as exc:
        log.error("FAILED folder rename %s: %s", old_name, exc)
        return False

    state[state_key] = {"status": "done", "new_name": new_name}
    return True


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Normalize scraped_models folder names.")
    p.add_argument("--dry-run", action="store_true", help="Print plan without making changes")
    p.add_argument("--normalize-hyphens", action="store_true",
                   help="Also rename hyphenated-lowercase folders to underscore")
    p.add_argument("--rename-lora-dir", action="store_true",
                   help="Also rename 'LoRA Build Set' subdirs to 'lora_build_set'")
    p.add_argument("--backup", action="store_true",
                   help="ZIP each affected folder before renaming")
    p.add_argument(
        "--base-dir", type=Path, default=SCRAPED_MODELS_DIR,
        help=f"Base scraped_models directory (default: {SCRAPED_MODELS_DIR})",
    )
    p.add_argument(
        "--db-path", type=Path, default=DB_PATH,
        help=f"Path to models.db (default: {DB_PATH})",
    )
    return p


def main() -> int:
    parser = build_arg_parser()
    args = parser.parse_args()

    base: Path = args.base_dir
    db_path: Path = args.db_path

    if not base.is_dir():
        log.error("scraped_models directory not found: %s", base)
        return 1

    state = load_state(STATE_FILE)
    log.info("State file: %s  (%d entries loaded)", STATE_FILE, len(state))

    # Collect folder-level rename ops
    folder_ops = collect_renames(base, normalize_hyphens=args.normalize_hyphens)

    # Optionally append LoRA subdir ops for every character folder that currently
    # exists under its original name (we look in old_path if not yet renamed, else new_path)
    lora_ops: list[dict] = []
    if args.rename_lora_dir:
        for folder in sorted(base.iterdir()):
            if folder.is_dir():
                lora_ops.extend(collect_lora_renames(base, folder.name))

    all_ops = folder_ops + lora_ops

    if not all_ops:
        log.info("No rename operations needed.")
        return 0

    log.info(
        "Plan: %d folder op(s)%s",
        len(folder_ops),
        f" + {len(lora_ops)} LoRA subdir op(s)" if lora_ops else "",
    )

    errors = 0
    for op in all_ops:
        acted = execute_rename(
            op=op,
            base=base,
            state=state,
            dry_run=args.dry_run,
            do_backup=args.backup,
        )

        # Update DB for character folder renames
        if acted and not args.dry_run and op["reason"] in ("capitalized_underscore", "hyphenated_lowercase"):
            new_dir = str(base / op["new_name"])
            # For capitalized renames: DB slug is already lowercase (== new_name).
            # For hyphenated renames: DB slug has hyphens (== old_name), so must use old_name as lookup key.
            db_old_slug = op["new_name"] if op["reason"] == "capitalized_underscore" else op["old_name"]
            ok = db_update_directory(
                db_path=db_path,
                old_slug=db_old_slug,
                new_directory=new_dir,
                dry_run=False,
            )
            if not ok:
                errors += 1

    if not args.dry_run:
        save_state(STATE_FILE, state)
        log.info("State saved: %s", STATE_FILE)

    if errors:
        log.error("%d DB update(s) failed.", errors)
        return 1

    log.info("Done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
