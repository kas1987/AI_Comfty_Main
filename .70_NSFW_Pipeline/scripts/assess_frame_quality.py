"""
assess_frame_quality.py — Measure sharpness + detail of extracted frames.

Uses Laplacian variance (standard blur detection) to score each frame.
High variance = sharp/detailed. Low variance = blurry/upscaled/flat.

Usage:
    python assess_frame_quality.py --cat goon         # assess all goon refs
    python assess_frame_quality.py --cat goon --n 20  # sample 20 frames
    python assess_frame_quality.py --compare goon onlyfans  # side-by-side comparison
    python assess_frame_quality.py --cat goon --delete-blurry 50  # delete frames below threshold 50
"""

import argparse
import random
from pathlib import Path
from training_paths import TRAINING_ROOT

import cv2
import numpy as np


TRAINING = TRAINING_ROOT


def laplacian_variance(path: Path) -> float:
    img = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if img is None:
        return 0.0
    return float(cv2.Laplacian(img, cv2.CV_64F).var())


def assess_dir(refs_dir: Path, sample_n: int | None = None) -> list[tuple[float, Path]]:
    jpgs = sorted(refs_dir.glob("*.jpg"))
    if sample_n and len(jpgs) > sample_n:
        jpgs = random.sample(jpgs, sample_n)
    results = []
    for p in jpgs:
        score = laplacian_variance(p)
        results.append((score, p))
    return sorted(results, reverse=True)  # highest sharpness first


def print_assessment(cat: str, results: list[tuple[float, Path]]):
    scores = [s for s, _ in results]
    print(f"\n  [{cat}]  n={len(scores)}")
    print(f"    Mean sharpness : {np.mean(scores):.1f}")
    print(f"    Median         : {np.median(scores):.1f}")
    print(f"    Min            : {np.min(scores):.1f}")
    print(f"    Max            : {np.max(scores):.1f}")
    print(f"    Pct < 50       : {sum(1 for s in scores if s < 50) / len(scores) * 100:.0f}% (blurry/flat)")
    print(f"    Pct > 200      : {sum(1 for s in scores if s > 200) / len(scores) * 100:.0f}% (sharp/detailed)")
    print(f"\n  Top 5 sharpest:")
    for score, p in results[:5]:
        print(f"    {score:8.1f}  {p.name[:65]}")
    print(f"\n  Bottom 5 (blurriest):")
    for score, p in results[-5:]:
        print(f"    {score:8.1f}  {p.name[:65]}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cat",    metavar="CATEGORY",    help="Assess single category refs")
    p.add_argument("--compare", nargs="+", metavar="CAT", help="Compare multiple categories")
    p.add_argument("--n",      type=int, default=None, help="Sample N frames per category")
    p.add_argument("--delete-blurry", type=float, metavar="THRESHOLD",
                   help="Delete frames with sharpness below THRESHOLD (e.g. 50)")
    args = p.parse_args()

    cats = []
    if args.compare:
        cats = args.compare
    elif args.cat:
        cats = [args.cat]
    else:
        cats = [d.name for d in sorted(TRAINING.iterdir()) if d.is_dir() and (d / "refs").exists()]

    print("\nFrame Sharpness Assessment (Laplacian Variance)")
    print("  > 200  = sharp, LORA-ready")
    print("  50-200 = moderate, may be ok")
    print("  < 50   = blurry/flat, likely upscaled or transition")
    print("=" * 65)

    for cat in cats:
        refs = TRAINING / cat / "refs"
        if not refs.exists():
            continue
        results = assess_dir(refs, args.n)
        if not results:
            continue
        print_assessment(cat, results)

        if args.delete_blurry is not None:
            to_delete = [p for s, p in results if s < args.delete_blurry]
            if to_delete:
                print(f"\n  Deleting {len(to_delete)} blurry frames (< {args.delete_blurry})...")
                for f in to_delete:
                    f.unlink()
                print(f"  Done. {len(results) - len(to_delete)} remain.")


if __name__ == "__main__":
    main()
