#!/usr/bin/env python3
"""ComfyUI asset ingestion pipeline — hash, dedup, workflow deps, PNG metadata (#60)."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:
    print("PyYAML required: pip install pyyaml", file=sys.stderr)
    sys.exit(1)

try:
    from PIL import Image
except ImportError:
    Image = None  # type: ignore[misc, assignment]

ROOT = Path(__file__).resolve().parents[1]
REG_DIR = ROOT / "09_REGISTRY" / "09.01_ASSET_INGESTION"
CONTRACT = REG_DIR / "asset-root-contract.yaml"
STATE_PATH = ROOT / ".agents" / "state" / "asset_ingest_pipeline.json"

OUT_HASH = REG_DIR / "hash_registry.json"
OUT_DEDUP = REG_DIR / "dedup-report.json"
OUT_WF_GRAPH = REG_DIR / "workflow_dependency_graph.json"
OUT_LEDGER = REG_DIR / "asset_inventory_ledger.csv"
OUT_PNG = REG_DIR / "png_metadata.jsonl"
OUT_SUMMARY = REG_DIR / "pipeline-report.json"

MODEL_EXT = {".safetensors", ".ckpt", ".pt", ".pth", ".bin"}
WORKFLOW_EXT = {".json"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp"}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _load_yaml(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def _load_state() -> dict[str, Any]:
    if not STATE_PATH.is_file():
        return {"files": {}}
    return json.loads(STATE_PATH.read_text(encoding="utf-8"))


def _save_state(state: dict[str, Any]) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    state["last_run_at"] = _utc_now()
    STATE_PATH.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def _fingerprint(path: Path) -> str:
    st = path.stat()
    return f"{st.st_mtime_ns}:{st.st_size}"


def _sha256(path: Path, chunk: int = 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while block := f.read(chunk):
            h.update(block)
    return h.hexdigest()


def _slot_paths(contract: dict[str, Any], *slot_ids: str) -> list[Path]:
    slots = contract.get("canonical_slots") or {}
    paths: list[Path] = []
    for sid in slot_ids:
        slot = slots.get(sid) or {}
        if slot.get("physical_path"):
            paths.append(ROOT / str(slot["physical_path"]))
        for rel in slot.get("physical_paths") or []:
            paths.append(ROOT / str(rel))
    return paths


def _iter_files(bases: list[Path], extensions: set[str], limit: int) -> list[Path]:
    found: list[Path] = []
    for base in bases:
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*")):
            if path.is_file() and path.suffix.lower() in extensions:
                found.append(path)
                if len(found) >= limit:
                    return found
    return found


def _needs_rescan(path: Path, state: dict[str, Any], full: bool) -> bool:
    if full:
        return True
    fp = _fingerprint(path)
    prev = (state.get("files") or {}).get(path.as_posix())
    return not isinstance(prev, dict) or prev.get("fingerprint") != fp


def _record_file(state: dict[str, Any], path: Path, extra: dict[str, Any]) -> None:
    files = state.setdefault("files", {})
    entry = {"fingerprint": _fingerprint(path), **extra}
    files[path.as_posix()] = entry


def _parse_workflow(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {"ok": False, "path": path.as_posix(), "error": "parse_failed"}

    deps: dict[str, list[str]] = {"checkpoints": [], "loras": [], "vaes": []}
    nodes: list[Any] = []

    if isinstance(data, dict):
        if "nodes" in data and isinstance(data["nodes"], list):
            nodes = data["nodes"]
        else:
            nodes = [v for v in data.values() if isinstance(v, dict) and "class_type" in v]

    for node in nodes:
        if not isinstance(node, dict):
            continue
        class_type = str(node.get("type") or node.get("class_type") or "")
        inputs = node.get("inputs") if isinstance(node.get("inputs"), dict) else {}
        widgets = node.get("widgets_values") or []
        if "CheckpointLoader" in class_type:
            ckpt = inputs.get("ckpt_name")
            if not ckpt and widgets:
                ckpt = widgets[0]
            if ckpt:
                deps["checkpoints"].append(str(ckpt))
        if "LoraLoader" in class_type or class_type == "LoraLoader":
            lora = inputs.get("lora_name")
            if not lora and widgets:
                lora = widgets[0]
            if lora:
                deps["loras"].append(str(lora))
        if "VAELoader" in class_type:
            vae = inputs.get("vae_name")
            if vae:
                deps["vaes"].append(str(vae))

    return {
        "ok": True,
        "path": path.as_posix(),
        "node_count": len(nodes),
        "dependencies": deps,
    }


def _png_metadata(path: Path) -> dict[str, Any]:
    if Image is None:
        return {"path": path.as_posix(), "has_metadata": False, "reason": "PIL unavailable"}
    try:
        with Image.open(path) as img:
            info = img.info or {}
            prompt_raw = info.get("prompt")
            workflow_raw = info.get("workflow")
            has = bool(prompt_raw or workflow_raw)
            out: dict[str, Any] = {"path": path.as_posix(), "has_metadata": has}
            if isinstance(prompt_raw, str) and prompt_raw.strip():
                try:
                    out["prompt_keys"] = list(json.loads(prompt_raw).keys())[:10]
                except json.JSONDecodeError:
                    out["prompt_keys"] = []
            if isinstance(workflow_raw, str) and workflow_raw.strip():
                try:
                    wf = json.loads(workflow_raw)
                    out["workflow_node_count"] = len(wf) if isinstance(wf, dict) else 0
                except json.JSONDecodeError:
                    out["workflow_node_count"] = 0
            return out
    except Exception as exc:
        return {"path": path.as_posix(), "has_metadata": False, "error": str(exc)}


def run_pipeline(
    contract: dict[str, Any],
    *,
    max_models: int,
    max_workflows: int,
    max_images: int,
    hash_files: bool,
    full: bool,
) -> dict[str, Any]:
    state = _load_state()
    hash_index: dict[str, list[str]] = defaultdict(list)
    ledger_rows: list[dict[str, str]] = []
    workflows: list[dict[str, Any]] = []
    png_rows: list[dict[str, Any]] = []

    model_bases = _slot_paths(contract, "01_MODELS", "02_LORAS", "03_EMBEDDINGS")
    wf_bases = _slot_paths(contract, "04_WORKFLOWS")
    img_bases = _slot_paths(contract, "05_OUTPUTS")

    for path in _iter_files(model_bases, MODEL_EXT, max_models):
        if not _needs_rescan(path, state, full):
            prev = state["files"][path.as_posix()]
            digest = prev.get("sha256")
        else:
            digest = _sha256(path) if hash_files else ""
            _record_file(state, path, {"kind": "model", "sha256": digest})
        if digest:
            hash_index[digest].append(path.as_posix())
        ledger_rows.append(
            {
                "asset_id": path.stem,
                "kind": "model",
                "path": path.as_posix(),
                "sha256": digest or "pending",
                "size_bytes": str(path.stat().st_size),
            }
        )

    for path in _iter_files(wf_bases, WORKFLOW_EXT, max_workflows):
        parsed = _parse_workflow(path)
        workflows.append(parsed)
        _record_file(state, path, {"kind": "workflow", "ok": parsed.get("ok", False)})
        ledger_rows.append(
            {
                "asset_id": path.stem,
                "kind": "workflow",
                "path": path.as_posix(),
                "sha256": "",
                "size_bytes": str(path.stat().st_size),
            }
        )

    for path in _iter_files(img_bases, IMAGE_EXT, max_images):
        meta = _png_metadata(path)
        if meta.get("has_metadata"):
            png_rows.append(meta)
        _record_file(state, path, {"kind": "image", "has_metadata": meta.get("has_metadata", False)})
        ledger_rows.append(
            {
                "asset_id": path.stem,
                "kind": "image",
                "path": path.as_posix(),
                "sha256": "",
                "size_bytes": str(path.stat().st_size),
            }
        )

    duplicates = [
        {"sha256": digest, "paths": paths}
        for digest, paths in hash_index.items()
        if len(paths) > 1
    ]

    _save_state(state)

    wf_ok = sum(1 for w in workflows if w.get("ok"))
    return {
        "ok": True,
        "scanned_at": _utc_now(),
        "incremental": not full,
        "models_scanned": sum(1 for r in ledger_rows if r["kind"] == "model"),
        "workflows_scanned": len(workflows),
        "workflows_parsed": wf_ok,
        "images_scanned": sum(1 for r in ledger_rows if r["kind"] == "image"),
        "png_with_metadata": len(png_rows),
        "duplicate_hash_groups": len(duplicates),
        "outputs": {
            "hash_registry": str(OUT_HASH),
            "dedup_report": str(OUT_DEDUP),
            "workflow_graph": str(OUT_WF_GRAPH),
            "ledger_csv": str(OUT_LEDGER),
            "png_metadata": str(OUT_PNG),
        },
        "_hash_index": dict(hash_index),
        "_duplicates": duplicates,
        "_workflows": workflows,
        "_ledger_rows": ledger_rows,
        "_png_rows": png_rows,
    }


def _write_outputs(report: dict[str, Any]) -> None:
    REG_DIR.mkdir(parents=True, exist_ok=True)
    hash_reg = {
        digest: {"paths": paths, "count": len(paths)}
        for digest, paths in report.pop("_hash_index", {}).items()
    }
    OUT_HASH.write_text(json.dumps(hash_reg, indent=2) + "\n", encoding="utf-8")
    OUT_DEDUP.write_text(
        json.dumps(
            {"scanned_at": report["scanned_at"], "duplicates": report.pop("_duplicates", [])},
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    OUT_WF_GRAPH.write_text(
        json.dumps(
            {"scanned_at": report["scanned_at"], "workflows": report.pop("_workflows", [])},
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    rows = report.pop("_ledger_rows", [])
    with OUT_LEDGER.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["asset_id", "kind", "path", "sha256", "size_bytes"])
        writer.writeheader()
        writer.writerows(rows)
    png_rows = report.pop("_png_rows", [])
    with OUT_PNG.open("w", encoding="utf-8") as f:
        for row in png_rows:
            f.write(json.dumps(row) + "\n")
    OUT_SUMMARY.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract", default=str(CONTRACT))
    parser.add_argument("--max-models", type=int, default=150)
    parser.add_argument("--max-workflows", type=int, default=300)
    parser.add_argument("--max-images", type=int, default=100)
    parser.add_argument("--hash", action="store_true", help="Compute sha256 for models")
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    contract = _load_yaml(Path(args.contract))
    if args.dry_run:
        print(json.dumps({"ok": True, "dry_run": True, "contract": str(CONTRACT)}, indent=2))
        return 0

    report = run_pipeline(
        contract,
        max_models=args.max_models,
        max_workflows=args.max_workflows,
        max_images=args.max_images,
        hash_files=args.hash,
        full=args.full,
    )
    if args.write:
        _write_outputs(report)
    print(json.dumps({k: v for k, v in report.items() if not k.startswith("_")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
