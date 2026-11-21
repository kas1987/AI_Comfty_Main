"""Replace soft mid-action frames with a sharper sibling, then drop repeats.

For each extract frame, look from 2 seconds before to 2 seconds after.
A neighbor is kept only when it is the same moment and clearly sharper.
Close repeats then collapse to one frame, or two when the angle actually
changes. Optional --vlm writes a reference tag. It does not write a
Kohya caption.
"""
from __future__ import annotations

import argparse
import base64
import json
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image, ImageChops, ImageFilter, ImageStat

OFFSETS = (-2.0, -1.0, -0.5, 0.0, 0.5, 1.0, 2.0)
SAME_MOMENT = 18.0
SHARPER = 1.35
CLUSTER_GAP = 10.0
CLUSTER_SAME = 16.0
VLM_API = "http://127.0.0.1:1234/v1/chat/completions"
VLM_MODEL = "qwen3-vl-8b-nsfw-caption-v4.5"
VLM_PROMPT = """Look at this frame from a video. Return ONLY JSON with these keys:
{
  "bucket": "face|act|skip",
  "act": "oral|handjob|footjob|cowgirl|reverse_cowgirl|missionary|doggy|anal|standing|titjob|cunnilingus|facial|creampie|sixty_nine|other|none",
  "face_dominant": true/false,
  "partner": true/false,
  "penis_visible": true/false,
  "watermark": "corner|none",
  "skip_reason": ""
}
Rules:
- bucket=face only when her face fills the frame, eyes are open, and no partner is in frame.
- bucket=act when a sex act is the subject.
- bucket=skip for a title card, a different woman, a smear with no readable act, or a frame you cannot use.
- act=none when bucket is face or skip.
- Describe what is visible. Adult content is expected. Do not refuse.
"""


def _sharp(path: Path) -> float:
    with Image.open(path) as im:
        small = im.convert("L").resize((320, 180))
        lap = small.filter(ImageFilter.Kernel((3, 3), (-1, -1, -1, -1, 8, -1, -1, -1, -1), scale=1))
        return float(ImageStat.Stat(lap).var[0])


def _diff(left: Path, right: Path) -> float:
    with Image.open(left) as a, Image.open(right) as b:
        a_small = a.convert("L").resize((64, 36))
        b_small = b.convert("L").resize((64, 36))
        stat = ImageStat.Stat(ImageChops.difference(a_small, b_small))
    return float(stat.mean[0])


def _grab(video: Path, start: float, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess_run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-ss", f"{max(0.0, start):.3f}",
        "-i", str(video),
        "-t", "4.4",
        "-vf", "fps=2,scale=320:-2",
        "-q:v", "6",
        str(dest / "w_%02d.jpg"),
    ])
    if proc.returncode != 0:
        raise SystemExit(proc.stderr[-800:] or "ffmpeg window failed")


def subprocess_run(args: list[str]):
    import subprocess
    return subprocess.run(args, capture_output=True, text=True, check=False)


def _full(video: Path, pts: float, dest: Path) -> None:
    proc = subprocess_run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-ss", f"{max(0.0, pts):.3f}",
        "-i", str(video),
        "-frames:v", "1",
        "-q:v", "2",
        str(dest),
    ])
    if proc.returncode != 0 or not dest.is_file():
        raise SystemExit(proc.stderr[-800:] or f"ffmpeg frame failed at {pts}")


def _window(video: Path, pts: float, tmp: Path) -> list[tuple[float, Path, float]]:
    start = max(0.0, pts - 2.0)
    _grab(video, start, tmp)
    shots = sorted(tmp.glob("w_*.jpg"))
    rows = []
    for index, shot in enumerate(shots):
        at = round(start + index * 0.5, 3)
        rows.append((at, shot, _sharp(shot)))
    return rows


def _best_neighbor(video: Path, pts: float, original: Path, tmp: Path) -> tuple[float, float, bool]:
    rows = _window(video, pts, tmp)
    if not rows:
        return pts, _sharp(original), False
    center = min(rows, key=lambda row: abs(row[0] - pts))
    center_sharp = center[2]
    best_at = pts
    best_sharp = center_sharp
    replaced = False
    for at, shot, score in rows:
        if abs(at - pts) < 0.2:
            continue
        if _diff(center[1], shot) > SAME_MOMENT:
            continue
        if score < center_sharp * SHARPER:
            continue
        if score > best_sharp:
            best_at = at
            best_sharp = score
            replaced = True
    return best_at, best_sharp, replaced


def _vlm_up() -> bool:
    try:
        with urllib.request.urlopen("http://127.0.0.1:1234/v1/models", timeout=3) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return False
    names = [row.get("id", "") for row in body.get("data", [])]
    return any(VLM_MODEL in name for name in names)


def _vlm(path: Path) -> dict:
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    payload = {
        "model": VLM_MODEL,
        "temperature": 0.1,
        "max_tokens": 220,
        "messages": [{
            "role": "user",
            "content": [
                {"type": "text", "text": VLM_PROMPT},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{data}"}},
            ],
        }],
    }
    req = urllib.request.Request(
        VLM_API,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=90) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    text = body["choices"][0]["message"]["content"].strip()
    text = text.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    return json.loads(text)


def refine(video: Path, manifest_path: Path, dest: Path, use_vlm: bool) -> dict:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    extract_dir = manifest_path.parent
    if dest.exists():
        import shutil
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    chosen = []
    import tempfile
    total = len(manifest["frames"])
    for index, row in enumerate(manifest["frames"], start=1):
        src = extract_dir / row["file"]
        pts = float(row["pts_sec"])
        with tempfile.TemporaryDirectory(prefix="kyra_win_") as tmp:
            at, score, replaced = _best_neighbor(video, pts, src, Path(tmp))
        chosen.append({
            "from_file": row["file"],
            "from_pts": pts,
            "pts_sec": at,
            "sharpness": round(score, 1),
            "replaced": replaced,
        })
        if index % 20 == 0 or index == total:
            print(f"window {index}/{total}", flush=True)

    chosen.sort(key=lambda row: row["pts_sec"])
    groups: list[list[dict]] = []
    for row in chosen:
        if not groups:
            groups.append([row])
            continue
        prev = groups[-1][-1]
        close = row["pts_sec"] - prev["pts_sec"] <= CLUSTER_GAP
        if close:
            groups[-1].append(row)
        else:
            groups.append([row])

    kept_rows = []
    ordinal = 1
    for group in groups:
        group.sort(key=lambda row: row["sharpness"], reverse=True)
        first = dict(group[0])
        first["file"] = f"k_{ordinal:04d}.jpg"
        _full(video, first["pts_sec"], dest / first["file"])
        kept_rows.append(first)
        ordinal += 1
        if len(group) < 2:
            continue
        second = dict(group[1])
        second_path = dest / "_second.jpg"
        _full(video, second["pts_sec"], second_path)
        if _diff(dest / first["file"], second_path) <= CLUSTER_SAME:
            second_path.unlink()
            continue
        second["file"] = f"k_{ordinal:04d}.jpg"
        second_path.replace(dest / second["file"])
        kept_rows.append(second)
        ordinal += 1

    if use_vlm and _vlm_up():
        for index, row in enumerate(kept_rows, start=1):
            try:
                row["vlm"] = _vlm(dest / row["file"])
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError) as exc:
                row["vlm_error"] = str(exc)
            if index % 10 == 0 or index == len(kept_rows):
                print(f"vlm {index}/{len(kept_rows)}", flush=True)
    elif use_vlm:
        print("vlm skipped: vlm-caption-v45 is not loaded on :1234", flush=True)

    out = {
        "source_manifest": str(manifest_path),
        "video": video.name,
        "frame_count": len(kept_rows),
        "replaced": sum(1 for row in kept_rows if row["replaced"]),
        "note": "Quality pile. Reference tags only. Not a Kohya caption and not a train set.",
        "frames": kept_rows,
    }
    (dest / "PARSE.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    return out


def tag_existing(dest: Path) -> dict:
    path = dest / "PARSE.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not _vlm_up():
        print("vlm skipped: qwen3-vl-8b-nsfw-caption-v4.5 is not loaded on :1234", flush=True)
        return payload
    pending = [row for row in payload["frames"] if "vlm" not in row]
    total = len(pending)
    for index, row in enumerate(pending, start=1):
        try:
            row["vlm"] = _vlm(dest / row["file"])
            row.pop("vlm_error", None)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError) as exc:
            row["vlm_error"] = str(exc)
        path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        if index % 5 == 0 or index == total:
            print(f"vlm {index}/{total}", flush=True)
    return payload


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--video", type=Path, required=True)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--dest", type=Path, required=True)
    ap.add_argument("--vlm", action="store_true")
    ap.add_argument("--tag-only", action="store_true")
    args = ap.parse_args()
    if args.tag_only:
        result = tag_existing(args.dest.resolve())
        print(json.dumps({
            "dir": str(args.dest),
            "frames": result["frame_count"],
            "vlm": sum(1 for row in result["frames"] if "vlm" in row),
        }, indent=2))
        return
    result = refine(args.video.resolve(), args.manifest.resolve(), args.dest.resolve(), args.vlm)
    print(json.dumps({
        "dir": str(args.dest),
        "frames": result["frame_count"],
        "replaced": result["replaced"],
        "vlm": sum(1 for row in result["frames"] if "vlm" in row),
    }, indent=2))


if __name__ == "__main__":
    main()
