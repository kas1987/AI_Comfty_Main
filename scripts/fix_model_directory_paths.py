"""
fix_model_directory_paths.py
Wave 1 / Issue 2: Update model_directory in models.db from D:\.000_AI\scraped_models → E:\scraped_models

Run:
    python fix_model_directory_paths.py --dry-run   # preview
    python fix_model_directory_paths.py             # execute with backup
"""
import sqlite3
import shutil
import sys
from pathlib import Path
from datetime import date

DB_PATH = Path("D:/.000_AI/models.db")
BACKUP_PATH = Path(f"D:/.000_AI/models.db.bak-{date.today()}")
OLD_PREFIX = r"D:\.000_AI\scraped_models"
NEW_PREFIX = r"E:\scraped_models"

dry_run = "--dry-run" in sys.argv


def main():
    if not DB_PATH.exists():
        print(f"ERROR: DB not found at {DB_PATH}")
        sys.exit(1)

    conn = sqlite3.connect(str(DB_PATH))
    cur = conn.cursor()

    cur.execute("SELECT COUNT(*) FROM models WHERE model_directory LIKE 'D:%'")
    stale_count = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM models WHERE model_directory IS NOT NULL")
    total_count = cur.fetchone()[0]

    print(f"Stale D:\\ rows: {stale_count} / {total_count} total non-null rows")

    if stale_count == 0:
        print("Nothing to update — all rows already on E:\\ or null.")
        conn.close()
        return

    if dry_run:
        cur.execute(
            "SELECT model_slug, model_directory FROM models WHERE model_directory LIKE 'D:%' LIMIT 5"
        )
        print("\nSample rows that will be updated (dry-run):")
        for row in cur.fetchall():
            old = row[1]
            new = old.replace(OLD_PREFIX, NEW_PREFIX) if old else old
            print(f"  {row[0]}: {old}  →  {new}")
        print(f"\n[DRY RUN] Would update {stale_count} rows. Run without --dry-run to apply.")
        conn.close()
        return

    # Real run: backup first
    if BACKUP_PATH.exists():
        print(f"Backup already exists at {BACKUP_PATH} — skipping backup creation.")
    else:
        print(f"Creating backup at {BACKUP_PATH}...")
        try:
            shutil.copy2(str(DB_PATH), str(BACKUP_PATH))
            print("Backup created.")
        except Exception as e:
            print(f"ERROR: Backup failed: {e}")
            conn.close()
            sys.exit(1)

    # Transaction-wrapped UPDATE
    print("Applying UPDATE inside transaction...")
    try:
        conn.execute("BEGIN")
        conn.execute(
            "UPDATE models SET model_directory = REPLACE(model_directory, ?, ?) WHERE model_directory LIKE 'D:%'",
            (OLD_PREFIX, NEW_PREFIX),
        )
        updated = conn.total_changes
        conn.execute("COMMIT")
        print(f"COMMIT OK — {updated} rows updated.")
    except Exception as e:
        conn.execute("ROLLBACK")
        print(f"ERROR: UPDATE failed, rolled back: {e}")
        conn.close()
        sys.exit(1)

    # Verify
    cur.execute("SELECT COUNT(*) FROM models WHERE model_directory LIKE 'D:%'")
    remaining = cur.fetchone()[0]
    if remaining > 0:
        print(f"WARNING: {remaining} D:\\ rows remain — investigate manually.")
        sys.exit(1)
    else:
        print(f"Verification PASS — 0 stale D:\\ rows remain.")

    conn.close()


if __name__ == "__main__":
    main()
