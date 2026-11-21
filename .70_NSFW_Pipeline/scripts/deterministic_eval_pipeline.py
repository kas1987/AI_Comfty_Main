"""Path contract and confidence tuples for a hang sheet.

The optical ruler stays in hang_ptosis_score.py. This module parses the filename
before the pixels are read, keeps side and rear-side asymmetry blank, and wraps
each measured number as value, confidence, and source.

It does not rescale texture, does not score a cell against a band built from
that same cell, and does not write a gallery database.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import hang_ptosis_score as scores  # noqa: E402

MACRO = {"side-tight", "side-crop"}


def metric(value, confidence: str, source: str, reason: str = "") -> dict:
    reliable = value is not None and confidence in {"high", "medium"}
    return {
        "value": value,
        "confidence": confidence,
        "reliable": reliable,
        "source": source if value is not None else "abstained",
        "reason": reason,
    }


def wrap(row: dict) -> dict:
    framing = row.get("framing") or "full"
    camera = row.get("camera")
    slope_conf = {"abstain": "abstained"}.get(row.get("upper_slope_confidence"), row.get("upper_slope_confidence"))
    if slope_conf not in {"high", "medium", "low", "abstained"}:
        slope_conf = "abstained" if row.get("upper_slope_deg") is None else "low"
    macro = framing in MACRO
    texture_conf = "medium" if macro else "high"
    texture_reason = (
        "full-torso 190 and 250 lines, macro crop left on that ruler"
        if macro
        else "full-torso Laplacian ruler"
    )
    drop_conf = "high" if row.get("nipple_drop") is not None else "abstained"
    if camera in {"side", "rear-side"}:
        asym = metric(None, "abstained", "abstained", "side and rear-side stay blank")
    elif row.get("asymmetry") is None:
        asym = metric(None, "abstained", "abstained", "front asymmetry was not measured")
    else:
        asym = metric(row.get("asymmetry"), "high", "cpu_geometry")
    view_conf = "high" if row.get("view") == "one_breast" and row.get("nipples_found") == 1 else "medium"
    return {
        "file": row.get("file"),
        "cohort": row.get("cohort"),
        "pose": row.get("pose"),
        "camera": camera,
        "framing": framing,
        "frame_idx": row.get("frame_idx"),
        "cell_key": row.get("cell_key"),
        "anterior": row.get("anterior"),
        "view": metric(None, view_conf, "cpu_geometry", str(row.get("view"))),
        "nipples_found": metric(
            row.get("nipples_found"),
            "high" if row.get("nipples_found") else "abstained",
            "cpu_geometry",
            "anterior half only" if row.get("anterior") == "left" else "both halves",
        ),
        "drop": metric(row.get("nipple_drop"), drop_conf, "cpu_geometry"),
        "upper_slope_deg": metric(row.get("upper_slope_deg"), slope_conf, "cpu_geometry"),
        "lower_curve": metric(
            row.get("lower_curve"),
            "high" if row.get("lower_curve") is not None else "abstained",
            "cpu_geometry",
        ),
        "texture": metric(row.get("texture"), texture_conf, "cpu_optics", texture_reason),
        "texture_norm": metric(row.get("texture_norm"), texture_conf, "cpu_optics", texture_reason),
        "specular_ratio": metric(row.get("specular_ratio"), "high", "cpu_optics"),
        "asymmetry": asym,
        "chest_to_lower": metric(
            row.get("chest_to_lower") if row.get("waist_in_frame") else None,
            "medium" if row.get("waist_in_frame") and row.get("chest_to_lower") is not None else "abstained",
            "cpu_geometry" if row.get("waist_in_frame") else "abstained",
            "chest width over the lower width in frame, not a waist-hip ratio",
        ),
        "status": row.get("status"),
        "vlm_requested": False,
    }


def evaluate_folder(folder: Path) -> dict:
    rows = []
    for path in sorted(folder.glob("*.png")):
        if path.name.endswith("_hang_grid.png"):
            continue
        row = scores.measure(path)
        rows.append(row)
    scores.annotate(rows, None)
    payload = {"folder": str(folder), "rows": [wrap(row) for row in rows]}
    dest = folder / "eval_contract.json"
    dest.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: deterministic_eval_pipeline.py <sheet-folder>", flush=True)
        return 2
    payload = evaluate_folder(Path(sys.argv[1]))
    for row in payload["rows"]:
        print(
            row["file"],
            row["cell_key"],
            row["view"]["reason"],
            "nipples",
            row["nipples_found"]["value"],
            "slope",
            row["upper_slope_deg"]["value"],
            row["upper_slope_deg"]["confidence"],
            "drop",
            row["drop"]["value"],
            "tex",
            row["texture"]["value"],
            row["status"],
            "vlm",
            row["vlm_requested"],
            flush=True,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
