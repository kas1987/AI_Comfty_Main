#!/usr/bin/env python3
"""Census RLY Thot character folders for identity-lock readiness.

Thin delegate wrapper around ``rly_identity_lock.census_folder`` and
``rly_identity_lock.census_roster``. Read-only; does not write locks or queue
GPU work.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from rly_identity_lock import census_folder, census_roster  # noqa: E402

__all__ = ["census_folder", "census_roster", "main"]


def main() -> int:
    rows = census_roster()
    if not rows:
        print("REJECT: live RLY shelf is not on this machine")
        return 1
    ready = [row for row in rows if row["ready"]]
    print(f"folders {len(rows)} ready {len(ready)} blocked {len(rows) - len(ready)}")
    blocker_counts: dict[str, int] = {}
    for row in rows:
        for blocker in row["blockers"]:
            blocker_counts[blocker] = blocker_counts.get(blocker, 0) + 1
    print("blockers", json.dumps(blocker_counts, sort_keys=True))
    print("ready_slugs", " ".join(row["slug"] or row["folder"] for row in ready))
    for row in rows:
        if not row["ready"]:
            print(
                f"BLOCK {row['folder']}: {','.join(row['blockers'])} "
                f"trusted={len(row['trusted_frames'])} author={len(row['author_frames'])}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
