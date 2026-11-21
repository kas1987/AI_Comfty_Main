"""Move pee and golden-shower performers out of the active atlas.

IAFD scene counts live in models.db model_acts. A count above zero for pee or
gs is enough. The profile folder moves to _quarantine/watersports. The model
row is marked excluded. Images stay on disk. Re-running finishes a partial move
and does not overwrite a different exclude_reason.

    python scripts/quarantine_watersports.py
"""
from __future__ import annotations

import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

_PIPELINE = Path(__file__).resolve().parents[1]
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))

from comfyui_harness.atlas_profile_paths import (  # noqa: E402
    ACTIVE_PROFILE_FOLDER,
    ATLAS_ROOT,
    WATERSPORTS_HOLD,
    watersports_manifest_path,
)

DB_PATH = Path(r"D:\.000_AI\models.db")


def _acts(raw: str | None) -> dict:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def candidates(conn: sqlite3.Connection) -> list[dict]:
    found = []
    for row in conn.execute(
        """
        SELECT m.model_id, m.model_slug, m.model_name, m.excluded, m.exclude_reason,
               a.acts_json, a.total_scenes
        FROM model_acts a
        JOIN models m ON m.model_id = a.model_id
        WHERE a.acts_json IS NOT NULL
        """
    ):
        acts = _acts(row[5])
        pee = int(acts.get("pee") or 0)
        gs = int(acts.get("gs") or 0)
        if pee <= 0 and gs <= 0:
            continue
        slug = row[1] or ""
        tags = [name for name, count in (("pee", pee), ("gs", gs)) if count > 0]
        found.append(
            {
                "model_id": row[0],
                "slug": slug,
                "name": row[2],
                "excluded": row[3],
                "exclude_reason": row[4],
                "pee": pee,
                "gs": gs,
                "tags": tags,
                "total_scenes": row[6] or 0,
            }
        )
    found.sort(key=lambda item: item["slug"])
    return found


def place(record: dict, active: Path, hold: Path) -> str:
    slug = record["slug"]
    if not slug:
        return "no_slug"
    source = active / slug
    dest = hold / slug
    if dest.is_dir() and not source.exists():
        return "already_held"
    if not source.is_dir():
        return "no_active_profile"
    if dest.exists():
        return "dest_exists"
    dest.parent.mkdir(parents=True, exist_ok=True)
    source.rename(dest)
    return "moved"


def mark(conn: sqlite3.Connection, record: dict) -> str:
    if record["excluded"] and record["exclude_reason"] not in (None, "", WATERSPORTS_HOLD):
        return "kept_prior_reason"
    flags = f"pee={record['pee']},gs={record['gs']}"
    conn.execute(
        """
        UPDATE models
        SET excluded = 1,
            exclude_reason = ?,
            content_flags = ?
        WHERE model_id = ?
          AND (excluded IS NULL OR excluded = 0 OR exclude_reason IS NULL OR exclude_reason = ?)
        """,
        (WATERSPORTS_HOLD, flags, record["model_id"], WATERSPORTS_HOLD),
    )
    return "flagged"


def main() -> None:
    active = ATLAS_ROOT / ACTIVE_PROFILE_FOLDER
    hold = watersports_manifest_path().parent
    conn = sqlite3.connect(DB_PATH)
    rows = candidates(conn)
    placed: dict[str, int] = {}
    flagged: dict[str, int] = {}
    performers = []
    for record in rows:
        status = place(record, active, hold)
        placed[status] = placed.get(status, 0) + 1
        flag = mark(conn, record)
        flagged[flag] = flagged.get(flag, 0) + 1
        performers.append(
            {
                "model_id": record["model_id"],
                "slug": record["slug"],
                "name": record["name"],
                "pee": record["pee"],
                "gs": record["gs"],
                "tags": record["tags"],
                "total_scenes": record["total_scenes"],
                "placement": status,
                "db_flag": flag,
            }
        )
    conn.commit()
    conn.close()
    payload = {
        "hold": WATERSPORTS_HOLD,
        "reason": (
            "IAFD pee or gs count is above zero. Profiles stay here until those "
            "scenes are removed from the gallery or the performer is deleted."
        ),
        "quarantined_at": datetime.now(timezone.utc).isoformat(),
        "counts": {"performers": len(performers), "placement": placed, "db_flag": flagged},
        "performers": performers,
    }
    hold.mkdir(parents=True, exist_ok=True)
    watersports_manifest_path().write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload["counts"], indent=2))


if __name__ == "__main__":
    main()
