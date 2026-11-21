#!/usr/bin/env python3
"""Extract and normalize PNG metadata from ComfyUI/A1111/InvokeAI outputs (#62)."""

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
    yaml = None  # type: ignore[assignment]

try:
    from PIL import Image
except ImportError:
    Image = None  # type: ignore[assignment]

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "09_REGISTRY" / "09.01_ASSET_INGESTION" / "asset-root-contract.yaml"
REG = ROOT / "09_REGISTRY" / "09.01_ASSET_INGESTION"

OUT_NORM = REG / "normalized_metadata.jsonl"
OUT_ERRORS = REG / "metadata_extraction_errors.json"
OUT_REPORT = REG / "metadata_quality_report.json"
OUT_SCHEMA = REG / "PNG_METADATA_SCHEMA.md"

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp"}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _load_output_dirs() -> list[Path]:
    dirs = [
        Path(r"D:\.000_AI_Studio_Lib\media\.01_StudioShoot"),
        ROOT / ".20_Matrix_Seeds" / "_OUT",
        ROOT / "ComfyUI" / "output",
        ROOT / ".70_NSFW_Pipeline" / "archive" / ".01_OUT",
        ROOT / "ComfyUI-Art" / "output",
        ROOT / "Output",
    ]
    if yaml and CONTRACT.is_file():
        doc = yaml.safe_load(CONTRACT.read_text(encoding="utf-8")) or {}
        slot = (doc.get("canonical_slots") or {}).get("05_OUTPUTS") or {}
        for rel in [slot.get("physical_path"), *(slot.get("physical_paths") or [])]:
            if rel:
                dirs.append(ROOT / str(rel))
    seen: set[str] = set()
    out: list[Path] = []
    for d in dirs:
        key = d.as_posix()
        if key not in seen and d.is_dir():
            seen.add(key)
            out.append(d)
    return out


def _parse_json(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            data = json.loads(raw)
            return data if isinstance(data, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


def _quality_score(rec: dict[str, Any]) -> int:
    score = 0
    if rec.get("format") != "unknown":
        score += 20
    if rec.get("checkpoint"):
        score += 20
    if rec.get("seed") is not None:
        score += 15
    if rec.get("positive_prompt"):
        score += 15
    if rec.get("sampler"):
        score += 10
    if rec.get("width") and rec.get("height"):
        score += 10
    if rec.get("workflow_present"):
        score += 10
    return min(score, 100)


def _normalize_comfy(info: dict[str, Any]) -> dict[str, Any]:
    prompt = _parse_json(info.get("prompt"))
    workflow = _parse_json(info.get("workflow"))
    rec: dict[str, Any] = {
        "format": "comfyui",
        "workflow_present": bool(workflow or prompt),
        "checkpoint": None,
        "seed": None,
        "cfg": None,
        "sampler": None,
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
            rec["checkpoint"] = inputs.get("ckpt_name")
        if ct == "KSampler":
            rec["seed"] = inputs.get("seed")
            rec["cfg"] = inputs.get("cfg")
            rec["sampler"] = inputs.get("sampler_name")
            rec["steps"] = inputs.get("steps")
        if ct in ("EmptyLatentImage", "EmptySD3LatentImage"):
            rec["width"] = inputs.get("width")
            rec["height"] = inputs.get("height")
        if ct == "CLIPTextEncode":
            text = inputs.get("text")
            title = str(node.get("_meta", {}).get("title", "")).lower()
            if "negative" in title and text:
                rec["negative_prompt"] = str(text)[:300]
            elif text and not rec["positive_prompt"]:
                rec["positive_prompt"] = str(text)[:300]
    return rec


def _normalize_a1111(parameters: str) -> dict[str, Any]:
    rec: dict[str, Any] = {
        "format": "a1111",
        "workflow_present": False,
        "checkpoint": None,
        "seed": None,
        "cfg": None,
        "sampler": None,
        "steps": None,
        "width": None,
        "height": None,
        "positive_prompt": None,
        "negative_prompt": None,
    }
    if "Steps:" in parameters:
        for part in parameters.split("\n"):
            if part.startswith("Steps:"):
                try:
                    rec["steps"] = int(part.split(":", 1)[1].strip().split(",")[0])
                except ValueError:
                    pass
            if part.startswith("Sampler:"):
                rec["sampler"] = part.split(":", 1)[1].strip()
            if part.startswith("Seed:"):
                try:
                    rec["seed"] = int(part.split(":", 1)[1].strip().split(",")[0])
                except ValueError:
                    pass
            if part.startswith("CFG scale:"):
                try:
                    rec["cfg"] = float(part.split(":", 1)[1].strip())
                except ValueError:
                    pass
            if part.startswith("Size:"):
                size = part.split(":", 1)[1].strip()
                if "x" in size:
                    w, h = size.split("x", 1)
                    rec["width"], rec["height"] = w.strip(), h.strip()
    lines = parameters.split("\n")
    if len(lines) >= 1:
        rec["positive_prompt"] = lines[0][:300]
    if len(lines) >= 2 and lines[1].strip() and not lines[1].startswith("Steps:"):
        rec["negative_prompt"] = lines[1][:300]
    return rec


def extract(path: Path) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    if Image is None:
        return None, {"path": path.as_posix(), "error": "PIL unavailable"}
    try:
        with Image.open(path) as img:
            info = img.info or {}
            if "prompt" in info or "workflow" in info:
                norm = _normalize_comfy(info)
            elif "parameters" in info and isinstance(info["parameters"], str):
                norm = _normalize_a1111(info["parameters"])
            elif "invokeai_metadata" in info:
                norm = {
                    "format": "invokeai",
                    "workflow_present": True,
                    "raw": str(info.get("invokeai_metadata"))[:200],
                }
            else:
                return None, {"path": path.as_posix(), "error": "unsupported_or_missing_metadata"}
            norm["output_path"] = path.as_posix()
            norm["quality_score"] = _quality_score(norm)
            norm["lineage_ref"] = path.as_posix()
            norm["extracted_at"] = _utc_now()
            return norm, None
    except Exception as exc:
        return None, {"path": path.as_posix(), "error": f"read_failed:{exc}"}


def run(*, max_files: int) -> dict[str, Any]:
    normalized: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    count = 0
    for base in _load_output_dirs():
        for path in sorted(base.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in IMAGE_EXT:
                continue
            count += 1
            if count > max_files:
                break
            rec, err = extract(path)
            if rec:
                normalized.append(rec)
            if err:
                errors.append(err)
        if count > max_files:
            break
    scores = [r.get("quality_score", 0) for r in normalized]
    avg = sum(scores) / len(scores) if scores else 0
    return {
        "ok": True,
        "scanned_at": _utc_now(),
        "files_scanned": count,
        "normalized_count": len(normalized),
        "error_count": len(errors),
        "avg_quality_score": round(avg, 1),
        "by_format": _count_by(normalized, "format"),
        "normalized": normalized,
        "errors": errors,
    }


def _count_by(rows: list[dict[str, Any]], key: str) -> dict[str, int]:
    out: dict[str, int] = {}
    for row in rows:
        k = str(row.get(key) or "unknown")
        out[k] = out.get(k, 0) + 1
    return out


def _write_schema(path: Path) -> None:
    path.write_text(
        """# PNG Metadata Normalized Schema (issue #62)

## Normalized record

| Field | Type | Description |
|-------|------|-------------|
| `output_path` | string | Source image path |
| `format` | enum | `comfyui`, `a1111`, `invokeai`, `unknown` |
| `quality_score` | int | 0-100 completeness score |
| `lineage_ref` | string | Key for workflow_lineage.json lookup |
| `checkpoint` | string | Model checkpoint when known |
| `seed` | int | Generation seed |
| `cfg` | float | CFG scale |
| `sampler` | string | Sampler name |
| `steps` | int | Step count |
| `width` / `height` | int | Latent dimensions |
| `positive_prompt` | string | Truncated prompt |
| `negative_prompt` | string | Truncated negative |
| `workflow_present` | bool | Workflow blob detected |

## Error record

| Field | Description |
|-------|-------------|
| `path` | Image path |
| `error` | `unsupported_or_missing_metadata`, `read_failed:*`, `PIL unavailable` |

## Integration

Feeds `workflow_lineage_engine.py` via shared `output_path` / `lineage_ref`.
""",
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-files", type=int, default=500)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if args.dry_run:
        print(json.dumps({"ok": True, "output_dirs": [d.as_posix() for d in _load_output_dirs()]}, indent=2))
        return 0

    result = run(max_files=args.max_files)
    summary = {k: v for k, v in result.items() if k not in ("normalized", "errors")}
    print(json.dumps(summary, indent=2))
    if args.write:
        REG.mkdir(parents=True, exist_ok=True)
        with OUT_NORM.open("w", encoding="utf-8") as f:
            for row in result["normalized"]:
                f.write(json.dumps(row) + "\n")
        OUT_ERRORS.write_text(json.dumps({"scanned_at": result["scanned_at"], "errors": result["errors"]}, indent=2) + "\n", encoding="utf-8")
        OUT_REPORT.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        _write_schema(OUT_SCHEMA)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
