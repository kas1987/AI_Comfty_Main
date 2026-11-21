#!/usr/bin/env python3
"""Atlas domain scanner — init slots, inventory, audit report (issue #66)."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:
    print("PyYAML required", file=sys.stderr)
    sys.exit(1)

ROOT = Path(__file__).resolve().parents[1]
ATLAS = ROOT / "12_ATLAS"
CONTRACT = ATLAS / "00_REGISTRY" / "atlas-domain-contract.yaml"
STATE = ROOT / ".agents" / "state" / "atlas_scan_state.json"
REPORT = ATLAS / "06_AUDITS" / "atlas-scan-report.json"

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
META_EXT = {".json", ".yaml", ".yml", ".csv"}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _load_contract() -> dict[str, Any]:
    return yaml.safe_load(CONTRACT.read_text(encoding="utf-8")) or {}


def init_slots(contract: dict[str, Any]) -> list[str]:
    created: list[str] = []
    for slot_id in (contract.get("slots") or {}):
        path = ATLAS / slot_id
        if not path.is_dir():
            path.mkdir(parents=True, exist_ok=True)
            created.append(slot_id)
    return created


def _scan_slot(path: Path) -> dict[str, Any]:
    if not path.is_dir():
        return {"exists": False, "file_count": 0, "bytes": 0}
    files = [p for p in path.rglob("*") if p.is_file()]
    return {
        "exists": True,
        "file_count": len(files),
        "bytes": sum(p.stat().st_size for p in files),
        "images": sum(1 for p in files if p.suffix.lower() in IMAGE_EXT),
        "metadata_files": sum(1 for p in files if p.suffix.lower() in META_EXT),
    }


def run_scan(contract: dict[str, Any]) -> dict[str, Any]:
    slots: dict[str, Any] = {}
    for slot_id in (contract.get("slots") or {}):
        slots[slot_id] = _scan_slot(ATLAS / slot_id)
    total_files = sum(s.get("file_count", 0) for s in slots.values())
    return {
        "ok": True,
        "scanned_at": _utc_now(),
        "domain_id": contract.get("domain_id"),
        "physical_root": str(ATLAS),
        "slot_inventory": slots,
        "total_files": total_files,
        "governance_files_in_git_scope": slots.get("00_REGISTRY", {}).get("file_count", 0),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--init", action="store_true", help="Create Atlas slot directories")
    parser.add_argument("--write-report", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if not CONTRACT.is_file():
        print(json.dumps({"ok": False, "error": "missing atlas-domain-contract.yaml"}, indent=2))
        return 1

    contract = _load_contract()
    if args.dry_run:
        print(json.dumps({"ok": True, "slots": list((contract.get("slots") or {}).keys())}, indent=2))
        return 0

    if args.init:
        created = init_slots(contract)
        print(json.dumps({"ok": True, "created_slots": created}, indent=2))

    report = run_scan(contract)
    print(json.dumps(report, indent=2))
    if args.write_report:
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps({"last_scan_at": report["scanned_at"]}, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
