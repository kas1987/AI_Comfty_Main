"""Cut review frames from one Atlas video into Video/extract.

A hard cut keeps a frame. A video that barely cuts, such as a POV, falls
back to a steady sample and then drops frames that still look the same.
The jpegs are a review pile, not a train set and not a Kohya caption.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageChops, ImageStat

SCENE = 0.48
MIN_GAP_SEC = 2.5
SAMPLE_EVERY_SEC = 8
MIN_SCENE_FRAMES = 12
TARGET_MAX = 72
PTS_RE = re.compile(r"pts_time:([0-9.]+)")


def _safe_stem(path: Path) -> str:
    text = path.stem.lower()
    text = re.sub(r"[^a-z0-9]+", "_", text).strip("_")
    return text[:80] or "video"


def _run_ffmpeg(src: Path, dest: Path, vf: str) -> str:
    dest.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-y",
            "-i",
            str(src),
            "-an",
            "-vf",
            vf,
            "-q:v",
            "2",
            str(dest / "f_%04d.jpg"),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise SystemExit(proc.stderr[-2000:] or f"ffmpeg exited {proc.returncode}")
    return proc.stderr


def _diff(left: Path, right: Path) -> float:
    with Image.open(left) as a, Image.open(right) as b:
        a_small = a.convert("L").resize((64, 36))
        b_small = b.convert("L").resize((64, 36))
        stat = ImageStat.Stat(ImageChops.difference(a_small, b_small))
    return float(stat.mean[0])


def _keep_changed(frames: list[Path], every_sec: float, target_max: int) -> list[dict]:
    threshold = 8.0
    chosen: list[Path] = []
    while threshold <= 36:
        chosen = []
        last: Path | None = None
        for frame in frames:
            if last is None or _diff(last, frame) >= threshold:
                chosen.append(frame)
                last = frame
        if len(chosen) <= target_max:
            break
        threshold += 2.0
    if len(chosen) > target_max:
        step = len(chosen) / target_max
        chosen = [chosen[min(len(chosen) - 1, int(i * step))] for i in range(target_max)]
    kept = set(chosen)
    rows = []
    for index, frame in enumerate(frames):
        if frame in kept:
            rows.append({
                "src": frame,
                "pts_sec": round(index * every_sec, 3),
                "diff_threshold": threshold,
            })
    return rows


def extract(src: Path, dest: Path, method: str, every_sec: int, target_max: int) -> dict:
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    select = (
        f"select='gt(scene,{SCENE})*(isnan(prev_selected_t)"
        f"+gte(t-prev_selected_t,{MIN_GAP_SEC}))',showinfo"
    )
    with tempfile.TemporaryDirectory(prefix="kira_scene_") as tmp:
        scene_frames: list[Path] = []
        times: list[float] = []
        if method != "sample":
            scene_dir = Path(tmp) / "scene"
            err = _run_ffmpeg(src, scene_dir, select)
            times = [float(match) for match in PTS_RE.findall(err)]
            scene_frames = sorted(scene_dir.glob("f_*.jpg"))
        if (
            method != "sample"
            and len(scene_frames) >= MIN_SCENE_FRAMES
            and len(times) == len(scene_frames)
        ):
            rows = []
            for frame, pts in zip(scene_frames, times):
                target = dest / frame.name
                shutil.copy2(frame, target)
                rows.append({"file": target.name, "pts_sec": round(pts, 3)})
            return {"method": "scene", "scene": SCENE, "min_gap_sec": MIN_GAP_SEC, "frames": rows}

        sample_dir = Path(tmp) / "sample"
        _run_ffmpeg(src, sample_dir, f"fps=1/{every_sec}")
        sampled = sorted(sample_dir.glob("f_*.jpg"))
        kept = _keep_changed(sampled, every_sec, target_max)
        rows = []
        for ordinal, row in enumerate(kept, start=1):
            name = f"f_{ordinal:04d}.jpg"
            shutil.copy2(row["src"], dest / name)
            rows.append({
                "file": name,
                "pts_sec": row["pts_sec"],
                "diff_threshold": row["diff_threshold"],
            })
        return {
            "method": "sample",
            "every_sec": every_sec,
            "scene_frames_rejected": len(scene_frames),
            "sampled": len(sampled),
            "frames": rows,
        }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--video", type=Path, required=True)
    ap.add_argument("--extract-root", type=Path, required=True)
    ap.add_argument("--name", default="")
    ap.add_argument("--method", choices=("auto", "sample"), default="auto")
    ap.add_argument("--every-sec", type=int, default=SAMPLE_EVERY_SEC)
    ap.add_argument("--max-frames", type=int, default=TARGET_MAX)
    args = ap.parse_args()
    src = args.video.resolve()
    if not src.is_file():
        raise SystemExit(f"missing video: {src}")
    if src.suffix.lower() != ".mp4":
        raise SystemExit(f"not a finished video: {src.name}")
    folder = args.name.strip() or _safe_stem(src)
    dest = args.extract_root.resolve() / folder
    result = extract(src, dest, args.method, args.every_sec, args.max_frames)
    frames = result.pop("frames")
    manifest = {
        "source": src.name,
        "frame_count": len(frames),
        "frames": frames,
        "note": "Review pile. Not face_lock, not the act set, and not a train caption.",
        **result,
    }
    (dest / "FRAMES.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"dir": str(dest), "method": result["method"], "frames": len(frames)}, indent=2))


if __name__ == "__main__":
    main()
