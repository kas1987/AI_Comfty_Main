#!/usr/bin/env python3
"""Workflow lineage engine — trace outputs to workflow, models, prompts (#61)."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:
    yaml = None  # type: ignore[assignment]

try:
    from PIL import Image
except ImportError:
    Image = None  # type: ignore[assignment]

ROOT = Path(__file__).resolve().parents[1]
REG = ROOT / "09_REGISTRY" / "09.01_ASSET_INGESTION"
PNG_META = REG / "png_metadata.jsonl"
WF_GRAPH = REG / "workflow_dependency_graph.json"
COMFY_MANIFEST = Path(
    "e:/.12_ComftyUI-Harness/comfyui-harness-workflows/04_RUNS/run_manifest.jsonl"
)

OUT_JSON = REG / "workflow_lineage.json"
OUT_CSV = REG / "workflow_lineage.csv"
OUT_UNRESOLVED = REG / "unresolved_lineage.json"
OUT_SCHEMA = REG / "WORKFLOW_LINEAGE_SCHEMA.md"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _parse_json_blob(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            data = json.loads(raw)
            return data if isinstance(data, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


def _lineage_from_prompt(prompt: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {
        "checkpoint": None,
        "loras": [],
        "vae": None,
        "seed": None,
        "cfg": None,
        "sampler": None,
        "scheduler": None,
        "steps": None,
        "width": None,
        "height": None,
        "positive_prompt": None,
        "negative_prompt": None,
    }
    for node in prompt.values():
        if not isinstance(node, dict):
            continue
        ct = str(node.get("class_type") or "")
        inputs = node.get("inputs") if isinstance(node.get("inputs"), dict) else {}
        if "CheckpointLoader" in ct:
            out["checkpoint"] = inputs.get("ckpt_name")
        if "LoraLoader" in ct:
            lora = inputs.get("lora_name")
            if lora:
                out["loras"].append(str(lora))
        if "VAELoader" in ct:
            out["vae"] = inputs.get("vae_name")
        if ct == "KSampler":
            out["seed"] = inputs.get("seed")
            out["cfg"] = inputs.get("cfg")
            out["sampler"] = inputs.get("sampler_name")
            out["scheduler"] = inputs.get("scheduler")
            out["steps"] = inputs.get("steps")
        if ct in ("EmptyLatentImage", "EmptySD3LatentImage"):
            out["width"] = inputs.get("width")
            out["height"] = inputs.get("height")
        if ct == "CLIPTextEncode":
            text = inputs.get("text")
            title = str(node.get("_meta", {}).get("title", "")).lower()
            if "negative" in title and text:
                out["negative_prompt"] = str(text)[:500]
            elif text and not out["positive_prompt"]:
                out["positive_prompt"] = str(text)[:500]
    return out


def _png_lineage(path: Path) -> dict[str, Any]:
    base = {"output_path": path.as_posix(), "resolved": False}
    if Image is None:
        base["reason"] = "PIL unavailable"
        return base
    try:
        with Image.open(path) as img:
            info = img.info or {}
            prompt = _parse_json_blob(info.get("prompt"))
            workflow = _parse_json_blob(info.get("workflow"))
            if not prompt and not workflow:
                base["reason"] = "no_png_metadata"
                return base
            extracted = _lineage_from_prompt(prompt)
            base.update(extracted)
            base["resolved"] = bool(extracted.get("checkpoint") or extracted.get("seed") or prompt)
            base["workflow_node_count"] = len(workflow) if workflow else len(prompt)
            base["source"] = "png_metadata"
            return base
    except Exception as exc:
        base["reason"] = f"read_error:{exc}"
        return base


def _load_png_paths(limit: int) -> list[Path]:
    paths: list[Path] = []
    if PNG_META.is_file():
        for line in PNG_META.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            p = Path(str(row.get("path", "")))
            if p.is_file():
                paths.append(p)
            if len(paths) >= limit:
                return paths
    out_dir = ROOT / "ComfyUI" / "output"
    if out_dir.is_dir():
        for p in sorted(out_dir.glob("*.png")):
            paths.append(p)
            if len(paths) >= limit:
                break
    return paths


def _load_wf_index() -> dict[str, dict[str, Any]]:
    if not WF_GRAPH.is_file():
        return {}
    data = json.loads(WF_GRAPH.read_text(encoding="utf-8"))
    index: dict[str, dict[str, Any]] = {}
    for wf in data.get("workflows") or []:
        if wf.get("ok") and wf.get("path"):
            index[Path(str(wf["path"])).name] = wf
    return index


def _load_manifest_runs(limit: int) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if not COMFY_MANIFEST.is_file():
        return rows
    for line in COMFY_MANIFEST.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
        if len(rows) >= limit:
            break
    return rows


def _match_workflow_asset(lineage: dict[str, Any], wf_index: dict[str, dict[str, Any]]) -> None:
    ckpt = lineage.get("checkpoint")
    if not ckpt:
        return
    ckpt_name = Path(str(ckpt)).name
    for wf in wf_index.values():
        deps = wf.get("dependencies") or {}
        for c in deps.get("checkpoints") or []:
            if Path(str(c)).name == ckpt_name or str(c) == str(ckpt):
                lineage["matched_workflow"] = wf.get("path")
                lineage["workflow_dependencies"] = deps
                return


def build_lineage(*, max_images: int, max_manifest: int) -> dict[str, Any]:
    wf_index = _load_wf_index()
    records: list[dict[str, Any]] = []
    unresolved: list[dict[str, Any]] = []

    for path in _load_png_paths(max_images):
        rec = _png_lineage(path)
        _match_workflow_asset(rec, wf_index)
        if rec.get("resolved"):
            records.append(rec)
        else:
            unresolved.append(rec)

    for row in _load_manifest_runs(max_manifest):
        out_path = str(row.get("output_path") or "")
        records.append(
            {
                "output_path": out_path,
                "resolved": bool(out_path),
                "source": "run_manifest",
                "run_id": row.get("run_id"),
                "workflow_hash": row.get("workflow_hash"),
                "workflow_id": row.get("workflow_id"),
                "seed": row.get("seed"),
                "checkpoint": row.get("model") or row.get("ckpt_name"),
            }
        )

    return {
        "generated_at": _utc_now(),
        "lineage_records": records,
        "resolved_count": sum(1 for r in records if r.get("resolved")),
        "unresolved_count": len(unresolved),
        "unresolved": unresolved,
        "workflow_index_size": len(wf_index),
    }


def _write_csv(records: list[dict[str, Any]], path: Path) -> None:
    fields = [
        "output_path",
        "resolved",
        "source",
        "checkpoint",
        "seed",
        "cfg",
        "sampler",
        "steps",
        "width",
        "height",
        "matched_workflow",
        "run_id",
    ]
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for rec in records:
            writer.writerow({k: rec.get(k, "") for k in fields})


def _write_schema(path: Path) -> None:
    path.write_text(
        """# Workflow Lineage Schema (issue #61)

Each lineage record traces an output image to generation parameters and model assets.

## Required fields (resolved records)

| Field | Type | Description |
|-------|------|-------------|
| `output_path` | string | Absolute path to PNG/output |
| `resolved` | bool | True when metadata or manifest provides trace |
| `source` | string | `png_metadata` or `run_manifest` |
| `checkpoint` | string | Checkpoint filename from prompt |
| `seed` | int/string | KSampler seed when present |
| `loras` | array | LoRA filenames loaded |

## Optional fields

| Field | Description |
|-------|-------------|
| `matched_workflow` | Workflow JSON path matched via dependency graph |
| `workflow_dependencies` | Checkpoints/loras/vaes from graph |
| `positive_prompt` | Truncated CLIP encode text |
| `unresolved.reason` | Why lineage could not be resolved |

## Outputs

- `workflow_lineage.json` — full records + unresolved list
- `workflow_lineage.csv` — agent-readable flat export
- `unresolved_lineage.json` — outputs missing metadata (not guessed)

## Integration

Reads from `asset_ingest_pipeline.py` outputs (`png_metadata.jsonl`, `workflow_dependency_graph.json`)
and REPO-COMFY `run_manifest.jsonl`.
""",
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-images", type=int, default=200)
    parser.add_argument("--max-manifest", type=int, default=500)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if args.dry_run:
        print(json.dumps({"ok": True, "dry_run": True}, indent=2))
        return 0

    payload = build_lineage(max_images=args.max_images, max_manifest=args.max_manifest)
    summary = {
        "ok": True,
        "resolved_count": payload["resolved_count"],
        "unresolved_count": payload["unresolved_count"],
        "total_records": len(payload["lineage_records"]),
        "workflow_index_size": payload["workflow_index_size"],
    }
    print(json.dumps(summary, indent=2))
    if args.write:
        REG.mkdir(parents=True, exist_ok=True)
        OUT_JSON.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        _write_csv(payload["lineage_records"], OUT_CSV)
        OUT_UNRESOLVED.write_text(
            json.dumps(
                {
                    "generated_at": payload["generated_at"],
                    "unresolved": payload["unresolved"],
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        _write_schema(OUT_SCHEMA)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
