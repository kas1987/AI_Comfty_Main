"""
Extract reference frames from all K3nk videos.
Wan video generation is retired (D:\\.000_AI\\Models\\VIDEO.md). A WanVideo filename bucket is only a source-clip label, not an installed model.
Organizes by type prefix: IN, COMB, UPIN, OG, FramePack, WanVideo, vid, etc.
Output: D:/.000_AI_Studio_Lib/media/reference-library/pipeline/k3nk_references/<type>/<stem>_t<time>.png
"""
import subprocess, shutil
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

K3NK_DIR  = Path("E:/.01_MultiMedia/K3nk")
from reference_media_paths import K3NK_REFERENCES

OUT_ROOT  = K3NK_REFERENCES
WORKERS   = 4
FRAME_TIME = 1.5  # seconds in — sharp before motion blur builds


def get_type_bucket(stem: str) -> str:
    s = stem.upper()
    if "_IN_"        in s: return "IN"
    if "_UPIN_"      in s: return "UPIN"
    if "_COMB_"      in s: return "COMB"
    if "_OG_"        in s: return "OG"
    if "FRAMEPACK"   in s: return "FramePack"
    if "WANVIDEO"    in s: return "WanVideo"
    if stem.startswith("vid") or stem.startswith("2025_"): return "vid"
    return "other"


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


def extract_frame(mp4: Path) -> tuple[str, str]:
    duration = get_duration(mp4)
    if duration <= 0:
        return mp4.name, "skip (unreadable)"

    t = min(FRAME_TIME, duration * 0.15)  # 15% in or 1.5s, whichever is earlier
    bucket = get_type_bucket(mp4.stem)
    out_dir = OUT_ROOT / bucket
    out_dir.mkdir(parents=True, exist_ok=True)

    out_png = out_dir / f"{mp4.stem}_t{t:.1f}.png"
    if out_png.exists():
        return mp4.name, f"exists ({out_png.stat().st_size // 1024}KB)"

    r = subprocess.run(
        ["ffmpeg", "-ss", str(t), "-i", str(mp4),
         "-frames:v", "1", "-update", "1", "-q:v", "2", str(out_png), "-y"],
        capture_output=True
    )
    if r.returncode == 0 and out_png.exists():
        sz = out_png.stat().st_size // 1024
        return mp4.name, f"ok → {bucket}/{out_png.name} ({sz}KB)"
    else:
        return mp4.name, f"FAILED: {r.stderr[-100:]}"


def main():
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    mp4s = sorted(K3NK_DIR.glob("*.mp4"))
    print(f"Extracting frames from {len(mp4s)} videos → {OUT_ROOT}\n")

    results = {}
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futures = {ex.submit(extract_frame, f): f for f in mp4s}
        done = 0
        for fut in as_completed(futures):
            name, status = fut.result()
            results[name] = status
            done += 1
            if done % 20 == 0 or done == len(mp4s):
                print(f"  [{done}/{len(mp4s)}] {name} — {status}")

    # Summary by bucket
    print("\n=== Summary by type ===")
    buckets = {}
    for name, status in results.items():
        bucket = get_type_bucket(Path(name).stem)
        buckets.setdefault(bucket, []).append(status)

    for bucket, statuses in sorted(buckets.items()):
        ok    = sum(1 for s in statuses if s.startswith("ok") or s.startswith("exists"))
        fails = sum(1 for s in statuses if s.startswith("FAILED"))
        print(f"  {bucket:12s}: {ok} extracted, {fails} failed, {len(statuses)} total")

    print(f"\nReference frames → {OUT_ROOT}")
    print("Subfolders: IN / UPIN / COMB / OG / FramePack / WanVideo / vid / other")


if __name__ == "__main__":
    main()
