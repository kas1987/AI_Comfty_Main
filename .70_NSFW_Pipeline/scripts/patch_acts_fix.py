"""
patch_acts_fix.py
One-off patch: re-write content.acts for all CHARACTER_PROFILE.json files
where acts_list is empty but the DB has correct dict-format acts data.

Usage:
    python patch_acts_fix.py --dry-run   # preview
    python patch_acts_fix.py             # apply
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from datetime import date
from pathlib import Path

DB_PATH = Path("D:/.000_AI/models.db")
SCRAPED_ROOT = Path("E:/scraped_models")


def _load_acts(conn: sqlite3.Connection) -> dict[str, dict]:
    cur = conn.cursor()
    cur.execute("""
        SELECT m.model_slug, a.acts_json, a.acts_summary, a.total_scenes
        FROM model_acts a
        JOIN models m ON a.model_id = m.model_id
        WHERE (a.not_found = 0 OR a.not_found IS NULL)
    """)
    result: dict[str, dict] = {}
    for slug, acts_json_raw, acts_summary, total_scenes in cur.fetchall():
        if not slug or not acts_json_raw:
            continue
        try:
            parsed = json.loads(acts_json_raw)
        except (json.JSONDecodeError, ValueError):
            continue
        acts_list: list = []
        acts_counts: dict = {}
        if isinstance(parsed, dict) and parsed:
            acts_counts = parsed
            acts_list = sorted(parsed.keys(), key=lambda k: parsed[k], reverse=True)
        elif isinstance(parsed, list) and parsed:
            acts_list = parsed
        if acts_list or acts_summary or acts_counts:
            result[slug] = {
                "acts_list": acts_list,
                "acts_counts": acts_counts,
                "acts_summary": acts_summary,
                "total_scenes": total_scenes,
            }
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    conn = sqlite3.connect(str(DB_PATH))
    acts_by_slug = _load_acts(conn)
    conn.close()
    print(f"DB acts loaded: {len(acts_by_slug)} models")

    updated = skipped_current = skipped_no_db = skipped_no_profile = errors = 0

    for slug, acts_data in acts_by_slug.items():
        folder = SCRAPED_ROOT / slug
        cp_path = folder / "CHARACTER_PROFILE.json"
        if not cp_path.exists():
            skipped_no_profile += 1
            continue
        try:
            profile = json.loads(cp_path.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"  ERROR reading {slug}: {e}")
            errors += 1
            continue

        existing_acts = profile.get("content", {}).get("acts")
        existing_list = (existing_acts or {}).get("acts_list", []) if isinstance(existing_acts, dict) else []

        # Only patch if acts_list is empty/missing and DB has data
        if existing_list:
            skipped_current += 1
            continue

        if not args.dry_run:
            profile.setdefault("content", {})["acts"] = acts_data
            try:
                cp_path.write_text(json.dumps(profile, indent=2, ensure_ascii=False), encoding="utf-8")
            except Exception as e:
                print(f"  ERROR writing {slug}: {e}")
                errors += 1
                continue

        updated += 1
        if args.dry_run and updated <= 5:
            print(f"  WOULD UPDATE {slug}: acts_list={acts_data['acts_list'][:3]}... total_scenes={acts_data['total_scenes']}")

    label = "[DRY RUN] " if args.dry_run else ""
    print(f"{label}Updated: {updated} | Already current: {skipped_current} | No profile: {skipped_no_profile} | Errors: {errors}")


if __name__ == "__main__":
    main()
