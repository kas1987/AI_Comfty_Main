#!/usr/bin/env python3
"""Incremental inventory scan for D:\\.000_AI asset ingestion root (issue #59)."""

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
    print("PyYAML required: pip install pyyaml", file=sys.stderr)
    sys.exit(1)

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "09_REGISTRY" / "09.01_ASSET_INGESTION" / "asset-root-contract.yaml"
STATE_PATH = ROOT / ".agents" / "state" / "asset_scan_state.json"
REPORT_PATH = ROOT / "09_REGISTRY" / "09.01_ASSET_INGESTION" / "scan-report.json"

MODEL_EXT = {".safetensors", ".ckpt", ".pt", ".pth", ".bin"}
WORKFLOW_EXT = {".json"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp"}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _load_contract(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def _slot_paths(slot: dict[str, Any]) -> list[Path]:
    paths: list[Path] = []
    if slot.get("physical_path"):
        paths.append(ROOT / str(slot["physical_path"]))
    for rel in slot.get("physical_paths") or []:
        paths.append(ROOT / str(rel))
    return paths


def _load_state(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {"files": {}}
    return json.loads(path.read_text(encoding="utf-8"))


def _save_state(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def _classify(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in MODEL_EXT:
        return "model"
    if ext in WORKFLOW_EXT:
        return "workflow"
    if ext in IMAGE_EXT:
        return "image"
    return "other"


def scan_slot(
    slot_id: str,
    slot: dict[str, Any],
    *,
    state: dict[str, Any],
    full: bool,
    max_files: int,
    counts: dict[str, int],
) -> None:
    known = state.setdefault("files", {})
    for base in _slot_paths(slot):
        if not base.is_dir():
            continue
        for path in base.rglob("*"):
            if not path.is_file():
                continue
            if counts["total"] >= max_files:
                return
            key = path.as_posix()
            stat = path.stat()
            fingerprint = f"{stat.st_mtime_ns}:{stat.st_size}"
            if not full and known.get(key) == fingerprint:
                counts["skipped"] += 1
                continue
            known[key] = fingerprint
            kind = _classify(path)
            counts[kind] = counts.get(kind, 0) + 1
            counts["total"] += 1
            counts.setdefault("by_slot", {}).setdefault(slot_id, 0)
            counts["by_slot"][slot_id] += 1


def run_scan(
    contract: dict[str, Any],
    *,
    full: bool,
    max_files: int,
) -> dict[str, Any]:
    state = _load_state(STATE_PATH)
    counts: dict[str, Any] = {"total": 0, "skipped": 0, "by_slot": {}}
    for slot_id, slot in (contract.get("canonical_slots") or {}).items():
        if not isinstance(slot, dict):
            continue
        scan_slot(slot_id, slot, state=state, full=full, max_files=max_files, counts=counts)
        if counts["total"] >= max_files:
            break
    state["last_scan_at"] = _utc_now()
    _save_state(STATE_PATH, state)
    return {
        "ok": True,
        "scanned_at": _utc_now(),
        "canonical_root": contract.get("canonical_root"),
        "incremental": not full,
        "file_count": counts["total"],
        "skipped_unchanged": counts["skipped"],
        "by_kind": {k: v for k, v in counts.items() if k not in ("total", "skipped", "by_slot")},
        "by_slot": counts.get("by_slot", {}),
        "state_file": str(STATE_PATH),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract", default=str(CONTRACT))
    parser.add_argument("--max-files", type=int, default=5000)
    parser.add_argument("--full", action="store_true", help="Rescan all files (ignore state)")
    parser.add_argument("--write-report", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    contract = _load_contract(Path(args.contract))
    if args.dry_run:
        slots = list((contract.get("canonical_slots") or {}).keys())
        print(json.dumps({"ok": True, "dry_run": True, "slots": slots}, indent=2))
        return 0

    report = run_scan(contract, full=args.full, max_files=args.max_files)
    print(json.dumps(report, indent=2))
    if args.write_report:
        REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
        REPORT_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
