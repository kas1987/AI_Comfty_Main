"""
Act reference frame extractor — Downloads folder.
Categorizes videos by act type, extracts frames at scaled intervals.
Output: D:/.000_AI_Studio_Lib/media/reference-library/pipeline/act_references/<category>/
"""
import subprocess, re
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

DOWNLOADS  = Path("C:/Users/kas41/Downloads")
from reference_media_paths import ACT_REFERENCES

OUT_ROOT   = ACT_REFERENCES

# Keyword → category mapping (checked in order, first match wins)
CATEGORIES = [
    ("doggy",               ["doggy"]),
    ("blowbang_bukkake",    ["blowbang", "bukk", "blowb"]),
    ("cumshot_facial",      ["cumshot", "facial", "finishing on her face", "alina lopez"]),
    ("pov",                 ["pov", "point of view"]),
    ("cowgirl",             ["cowgirl", "riding"]),
    ("blonde_natural",      ["blonde", "natural", "big tit"]),
    ("onlyfans",            ["onlyfans", "cas summer", "c4s", "hotel"]),
    ("step_scenario",       ["step", "mom", "son"]),
    ("goon",                ["goon"]),
    ("ai_generated",        ["openart", "openart-video"]),
    ("misc",                []),  # catch-all
]

# Interval strategy based on duration
def frame_interval(duration_s: float) -> float:
    if duration_s > 2000:  return 25.0   # 77min comp → ~185 frames
    if duration_s > 1000:  return 15.0   # 17-42min → ~100-165 frames
    if duration_s > 300:   return 8.0    # 5-17min → ~37-125 frames
    if duration_s > 30:    return 4.0    # 30s-5min → ~7-75 frames
    return None  # short clips: use fixed 3 frames


def categorize(filename: str) -> str:
    name_lower = filename.lower()
    for cat, keywords in CATEGORIES:
        if not keywords:
            return cat  # catch-all
        if any(kw in name_lower for kw in keywords):
            return cat
    return "misc"


def get_duration(path: Path) -> float:
    r = subprocess.run(
        ["ffprobe", "-v", "quiet", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(path)],
        capture_output=True, text=True
    )
    try:
        return float(r.stdout.strip().split("\n")[0])
    except Exception:
        return 0.0


def extract_frames(mp4: Path) -> tuple[str, int, str]:
    duration = get_duration(mp4)
    if duration <= 0:
        return mp4.name, 0, "unreadable"

    category = categorize(mp4.name)
    out_dir = OUT_ROOT / category
    out_dir.mkdir(parents=True, exist_ok=True)

    stem = re.sub(r'[^\w\-]', '_', mp4.stem)[:40]
    interval = frame_interval(duration)

    if interval is None:
        # Short clip: 3 frames at 20/50/80% in
        timestamps = [duration * p for p in (0.2, 0.5, 0.8)]
    else:
        timestamps = [i for i in range(int(interval), int(duration) - 1, int(interval))]

    extracted = 0
    for t in timestamps:
        out_png = out_dir / f"{stem}_t{int(t):05d}.jpg"
        if out_png.exists():
            extracted += 1
            continue
        r = subprocess.run(
            ["ffmpeg", "-ss", str(t), "-i", str(mp4),
             "-frames:v", "1", "-update", "1", "-q:v", "3",
             "-vf", "scale=768:-2",  # normalize width, keep aspect
             str(out_png), "-y"],
            capture_output=True
        )
        if r.returncode == 0 and out_png.exists():
            extracted += 1

    return mp4.name, extracted, category


def main():
    # Find all relevant videos — skip AI short clips and obvious non-act content
    videos = [
        f for f in DOWNLOADS.glob("*.mp4")
        if get_duration(f) > 30  # skip very short clips
    ]
    videos += list(DOWNLOADS.glob("*.webm"))
    videos = [v for v in videos if "openart" not in v.name.lower()]

    print(f"Processing {len(videos)} videos → {OUT_ROOT}\n")

    results = {}
    with ThreadPoolExecutor(max_workers=3) as ex:
        futures = {ex.submit(extract_frames, f): f for f in videos}
        done = 0
        for fut in as_completed(futures):
            name, count, cat = fut.result()
            results[name] = (count, cat)
            done += 1
            print(f"  [{done}/{len(videos)}] {cat:20s} {count:4d} frames ← {name[:60]}")

    print("\n=== Summary by category ===")
    by_cat = {}
    for name, (count, cat) in results.items():
        by_cat.setdefault(cat, []).append(count)
    for cat, counts in sorted(by_cat.items()):
        total = sum(counts)
        print(f"  {cat:25s}: {total:5d} frames from {len(counts)} video(s)")

    print(f"\nBrowse at: {OUT_ROOT}")
    print("Pick frames → copy to ComfyUI input → use as I2V source")


if __name__ == "__main__":
    main()
