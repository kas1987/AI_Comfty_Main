#!/usr/bin/env python3
"""Report trust/age for findings surfaces in library/findings_registry.json."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
REGISTRY = PIPELINE / "library" / "findings_registry.json"

# Days since last_verified (or mtime) before we flag drift for each status
STALE_AFTER = {
    "active": 45,
    "provisional": 21,
    "stale": 0,
    "legacy": 9999,
    "noise": 9999,
}


def _mtime(path: Path) -> datetime | None:
    """File mtime, or shallow dir mtime (no deep rglob — Atlas galleries are huge)."""
    if not path.exists():
        return None
    try:
        return datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
    except OSError:
        return None


def _parse_day(s: str | None) -> date | None:
    if not s:
        return None
    try:
        return date.fromisoformat(s[:10])
    except ValueError:
        return None


def report(filter_status: str | None = None, write_verified: str | None = None) -> int:
    if not REGISTRY.exists():
        print(f"ERROR missing {REGISTRY}")
        return 1
    reg = json.loads(REGISTRY.read_text(encoding="utf-8"))
    today = date.today()
    rows = []
    problems = 0

    if write_verified:
        found = False
        for s in reg.get("surfaces") or []:
            if s.get("id") == write_verified:
                s["last_verified"] = today.isoformat()
                if s.get("status") == "stale":
                    s["status"] = "provisional"
                found = True
                break
        if not found:
            print(f"ERROR unknown surface id: {write_verified}")
            return 1
        reg["updated_at"] = today.isoformat()
        REGISTRY.write_text(json.dumps(reg, indent=2) + "\n", encoding="utf-8")
        print(f"updated last_verified for {write_verified} → {today.isoformat()}")

    print(f"{'STATUS':<12} {'AGE_D':>5} {'MTIME_D':>7}  {'ID':<28}  PATH")
    print("-" * 100)
    for s in reg.get("surfaces") or []:
        status = s.get("status") or "?"
        if filter_status and status != filter_status:
            continue
        path = Path(s["path"])
        mt = _mtime(path)
        mtime_days = (today - mt.date()).days if mt else None
        verified = _parse_day(s.get("last_verified"))
        age = (today - verified).days if verified else None
        threshold = STALE_AFTER.get(status, 30)
        flag = ""
        if status in ("active", "provisional") and age is not None and age > threshold:
            flag = "  << REVERIFY"
            problems += 1
        if status == "stale":
            flag = "  << STALE"
            problems += 1
        if not path.exists():
            flag = "  << MISSING"
            problems += 1
        age_s = f"{age}" if age is not None else "?"
        mt_s = f"{mtime_days}" if mtime_days is not None else "?"
        print(f"{status:<12} {age_s:>5} {mt_s:>7}  {s.get('id', '?'):<28}  {path}")
        if flag:
            print(f"{'':>26}{flag}  verify: {s.get('verify_how', '')[:90]}")
        rows.append(s)

    print("-" * 100)
    print(f"surfaces={len(rows)} flags={problems}")
    print(f"registry={REGISTRY}")
    print("protocol: see FINDINGS_INDEX.md / findings_registry.update_protocol")
    return 1 if problems and filter_status is None else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--status", choices=["active", "provisional", "stale", "legacy", "noise"])
    ap.add_argument(
        "--mark-verified",
        metavar="ID",
        help="Set last_verified=today for surface id (stale→provisional)",
    )
    ap.add_argument(
        "--strict",
        action="store_true",
        help="Exit 1 when any active/provisional/stale flags fire (default: always list)",
    )
    args = ap.parse_args()
    code = report(filter_status=args.status, write_verified=args.mark_verified)
    if args.strict:
        return code
    return 0


if __name__ == "__main__":
    sys.exit(main())
