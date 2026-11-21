"""Summarize PNG metadata for a folder. Prefers recover_from_png (single adapter)."""
from __future__ import annotations

import csv
import os
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent
_PIPELINE = _SCRIPTS.parent
sys.path.insert(0, str(_SCRIPTS))
sys.path.insert(0, str(_PIPELINE))

from comfyui_harness.paths import MATRIX_SEEDS_OUT
from comfyui_harness.run_record import recover_from_png


def get_comfy_metadata(img_path: str | Path) -> dict:
    try:
        rec = recover_from_png(img_path)
        dims = ""
        if rec.get("width") and rec.get("height"):
            dims = f"{rec['width']}x{rec['height']}"
        return {
            "checkpoint": rec.get("checkpoint") or "Unknown",
            "positive_prompt": (rec.get("positive_prompt") or "").replace("\n", " ").strip(),
            "dimensions": dims,
        }
    except Exception as e:
        print(f"Error reading {img_path}: {e}")
        return {"checkpoint": "Unknown", "positive_prompt": "", "dimensions": ""}


def main() -> None:
    base_dir = MATRIX_SEEDS_OUT if MATRIX_SEEDS_OUT.is_dir() else _PIPELINE / "archive" / ".01_OUT"
    output_csv = base_dir / "00_Folders_Metadata_Summary.csv"
    rows = []
    for root, _dirs, files in os.walk(base_dir):
        for f in files:
            if not f.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                continue
            meta = get_comfy_metadata(Path(root) / f)
            rows.append(
                {
                    "folder": str(Path(root).relative_to(base_dir)),
                    "file": f,
                    "checkpoint": meta["checkpoint"],
                    "dimensions": meta["dimensions"],
                    "positive_prompt": meta["positive_prompt"][:200],
                }
            )
    if not rows:
        print(f"No images under {base_dir}")
        return
    with output_csv.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(
            fh, fieldnames=["folder", "file", "checkpoint", "dimensions", "positive_prompt"]
        )
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {len(rows)} rows -> {output_csv}")


if __name__ == "__main__":
    main()
