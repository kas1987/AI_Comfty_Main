#!/usr/bin/env python3
"""Scan E:/scraped_models for model/character folders with zero image files
and move them to E:/To_Scrap. Top-level files (READMEs, JSONs) are ignored.

Image extensions counted: jpg jpeg png webp gif bmp tiff tif avif heic heif
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

SRC = Path(r"E:\scraped_models")
DST = Path(r"E:\To_Scrap")
IMG_EXT = {
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
    ".gif",
    ".bmp",
    ".tiff",
    ".tif",
    ".avif",
    ".heic",
    ".heif",
}


def count_images(folder: Path) -> int:
    n = 0
    try:
        for p in folder.rglob("*"):
            if p.is_file() and p.suffix.lower() in IMG_EXT:
                n += 1
                if n >= 1:
                    return n
    except (PermissionError, OSError):
        pass
    return n


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--apply",
        action="store_true",
        help="Actually move folders (default: dry-run)",
    )
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    if not SRC.exists():
        print(f"[ERROR] Source not found: {SRC}", file=sys.stderr)
        return 1
    DST.mkdir(parents=True, exist_ok=True)

    candidates = [
        p for p in SRC.iterdir() if p.is_dir() and not p.name.startswith((".", "_"))
    ]
    candidates.sort(key=lambda p: p.name.lower())
    print(f"Scanning {len(candidates)} folders in {SRC}\n")

    zero_image = []
    for i, folder in enumerate(candidates, 1):
        if args.limit and len(zero_image) >= args.limit:
            break
        n = count_images(folder)
        if n == 0:
            zero_image.append(folder)
        if i % 200 == 0:
            print(
                f"  scanned {i}/{len(candidates)}  zero-img so far: {len(zero_image)}",
            )

    print(f"\nZero-image folders: {len(zero_image)}")
    if not zero_image:
        return 0

    print("\nFirst 20 examples:")
    for f in zero_image[:20]:
        print(f"  {f.name}")
    if len(zero_image) > 20:
        print(f"  ... and {len(zero_image) - 20} more")

    if not args.apply:
        print("\n[DRY-RUN] Pass --apply to move them to", DST)
        return 0

    print(f"\nMoving {len(zero_image)} folders to {DST} ...")
    moved = failed = 0
    for f in zero_image:
        target = DST / f.name
        if target.exists():
            target = DST / f"{f.name}__dup_{moved}"
        try:
            shutil.move(str(f), str(target))
            moved += 1
        except Exception as e:
            failed += 1
            print(f"  FAIL: {f.name}: {e}")
    print(f"\nDone. moved={moved} failed={failed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
