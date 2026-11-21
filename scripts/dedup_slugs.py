"""
dedup_slugs.py — Wave 2 / Issue 3
Migrate FK references from Capitalized duplicate model_ids to lowercase model_ids,
then delete the capitalized duplicates.

All operations in a single transaction. Safe to re-run (idempotent).
"""
import sqlite3
import json
from pathlib import Path
from datetime import date
import sys

DB_PATH = Path("D:/.000_AI/models.db")
LOG_PATH = Path(f"D:/.000_AI/logs/dedup-{date.today()}.json")
DRY_RUN = "--dry-run" in sys.argv

FK_TABLES_WITH_MODEL_ID = [
    "galleries", "aliases", "pipeline_events", "generation_seeds",
    "model_acts", "model_tags", "model_taxonomy_fact",
    "taxonomy_review_queue", "prompt_templates",
]


def find_duplicates(cur):
    cur.execute("""
        SELECT a.model_id AS stale_id, a.model_slug AS stale_slug,
               b.model_id AS keep_id,  b.model_slug AS keep_slug
        FROM models a
        JOIN models b ON LOWER(a.model_slug) = LOWER(b.model_slug)
                     AND a.model_id != b.model_id
        WHERE a.model_slug GLOB '*[A-Z]*'
          AND b.model_slug = LOWER(b.model_slug)
        ORDER BY a.model_slug
    """)
    return cur.fetchall()


def get_fk_columns(cur, table):
    cur.execute(f"PRAGMA table_info({table})")
    return [r[1] for r in cur.fetchall()]


def main():
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    cur = conn.cursor()

    pairs = find_duplicates(cur)
    print(f"Found {len(pairs)} duplicate slug pairs")

    if not pairs:
        print("Nothing to dedup — clean.")
        conn.close()
        return

    log = {"date": str(date.today()), "pairs": [], "fk_migrations": [], "deletions": []}

    stale_ids = [p[0] for p in pairs]
    id_map = {p[0]: p[2] for p in pairs}  # stale_id → keep_id

    for p in pairs:
        log["pairs"].append({
            "stale_id": p[0], "stale_slug": p[1],
            "keep_id": p[2], "keep_slug": p[3]
        })

    # FK migration plan
    migration_ops = []
    for table in FK_TABLES_WITH_MODEL_ID:
        cols = get_fk_columns(cur, table)
        if "model_id" not in cols:
            continue
        placeholders = ",".join("?" * len(stale_ids))
        cur.execute(
            f"SELECT COUNT(*) FROM {table} WHERE model_id IN ({placeholders})", stale_ids
        )
        count = cur.fetchone()[0]
        if count > 0:
            migration_ops.append((table, count))
            print(f"  {table}: {count} rows need model_id migration")

    if DRY_RUN:
        print(f"\n[DRY RUN] Would migrate FKs in {len(migration_ops)} tables, delete {len(stale_ids)} rows.")
        conn.close()
        return

    # Execute in single transaction
    try:
        conn.execute("BEGIN")

        for table, _ in migration_ops:
            placeholders = ",".join("?" * len(stale_ids))
            # Update each stale_id → keep_id individually
            for stale_id, keep_id in id_map.items():
                conn.execute(
                    f"UPDATE {table} SET model_id = ? WHERE model_id = ?",
                    (keep_id, stale_id)
                )
                log["fk_migrations"].append(
                    {"table": table, "from_id": stale_id, "to_id": keep_id}
                )

        # Delete stale rows from models table
        placeholders = ",".join("?" * len(stale_ids))
        conn.execute(
            f"DELETE FROM models WHERE model_id IN ({placeholders})", stale_ids
        )
        log["deletions"] = stale_ids
        print(f"  Deleted {len(stale_ids)} stale model rows")

        conn.execute("COMMIT")
        print("COMMIT OK")

    except Exception as e:
        conn.execute("ROLLBACK")
        print(f"ERROR — ROLLBACK: {e}")
        conn.close()
        sys.exit(1)

    # Verification
    cur.execute(
        "SELECT COUNT(*) FROM models WHERE model_slug GLOB '*[A-Z]*' AND model_id NOT IN (SELECT model_id FROM models WHERE model_slug = LOWER(model_slug))"
    )
    # Simpler: check no capitalized slug has a lowercase equivalent still present
    cur.execute("""
        SELECT COUNT(*) FROM models a
        JOIN models b ON LOWER(a.model_slug) = LOWER(b.model_slug) AND a.model_id != b.model_id
        WHERE a.model_slug GLOB '*[A-Z]*'
    """)
    remaining_dupes = cur.fetchone()[0]
    print(f"Remaining duplicate pairs: {remaining_dupes}")
    assert remaining_dupes == 0, "Dedup incomplete!"

    LOG_PATH.write_text(json.dumps(log, indent=2))
    print(f"Log written to {LOG_PATH}")
    conn.close()


if __name__ == "__main__":
    main()
