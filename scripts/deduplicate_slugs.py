"""
deduplicate_slugs.py
For each hyphenated model_slug that has a corresponding underscore slug in models:
  1. Migrate all FK child rows from hyphenated model_id to underscore model_id
  2. Delete the hyphenated model row (and any remaining child rows)

Usage:
    python deduplicate_slugs.py --dry-run   # preview only
    python deduplicate_slugs.py             # apply
"""
from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

DB_PATH = Path("D:/.000_AI/models.db")
SCRAPED_ROOT = Path("E:/scraped_models")

CHILD_TABLES = [
    "model_acts",
    "model_taxonomy_fact",
    "galleries",
    "aliases",
    "models_normalized",
    "model_professions",
    "galleries_normalized",
    "aliases_normalized",
    "model_tags",
    "models_summary",
]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    conn = sqlite3.connect(str(DB_PATH))
    cur = conn.cursor()

    cur.execute("SELECT model_id, model_slug FROM models WHERE model_slug LIKE '%-%'")
    rows = cur.fetchall()

    pairs = []
    for model_id, slug in rows:
        if slug.startswith("results-for-") or slug.startswith("."):
            continue
        underscore = slug.replace("-", "_")
        if not (SCRAPED_ROOT / underscore).exists():
            continue
        cur.execute("SELECT model_id FROM models WHERE model_slug = ?", (underscore,))
        row = cur.fetchone()
        if row:
            pairs.append((model_id, slug, row[0], underscore))

    print(f"Duplicate pairs to resolve: {len(pairs)}")

    migrated_rows = 0
    deleted_models = 0
    errors = 0

    for h_id, h_slug, u_id, u_slug in pairs:
        for table in CHILD_TABLES:
            # Check if table has model_id column
            cur.execute(f"PRAGMA table_info('{table}')")
            cols = [r[1] for r in cur.fetchall()]
            if "model_id" not in cols:
                continue

            cur.execute(f"SELECT COUNT(*) FROM {table} WHERE model_id = ?", (h_id,))
            n = cur.fetchone()[0]
            if n == 0:
                continue

            if args.dry_run:
                print(f"  WOULD MIGRATE {table}: {n} rows from id={h_id}({h_slug}) → id={u_id}({u_slug})")
            else:
                # For model_acts: delete from u_id first if exists, then migrate
                # (avoid duplicate FK rows if u_id already has data)
                if table in ("model_acts",):
                    cur.execute(f"SELECT COUNT(*) FROM {table} WHERE model_id = ?", (u_id,))
                    u_has = cur.fetchone()[0]
                    if u_has:
                        # Both have rows — delete hyphenated (underscore takes precedence)
                        cur.execute(f"DELETE FROM {table} WHERE model_id = ?", (h_id,))
                        migrated_rows += n
                        continue
                try:
                    cur.execute(f"UPDATE {table} SET model_id = ? WHERE model_id = ?", (u_id, h_id))
                    migrated_rows += n
                except Exception as e:
                    print(f"  ERROR migrating {table} for {h_slug}: {e}")
                    errors += 1

        if not args.dry_run:
            cur.execute("DELETE FROM models WHERE model_id = ?", (h_id,))
            deleted_models += 1

    if not args.dry_run:
        conn.commit()
        print(f"Migrated {migrated_rows} child rows | Deleted {deleted_models} duplicate model rows | Errors: {errors}")
    else:
        print(f"[DRY RUN] Would migrate child rows and delete {len(pairs)} duplicate model rows")

    conn.close()


if __name__ == "__main__":
    main()
