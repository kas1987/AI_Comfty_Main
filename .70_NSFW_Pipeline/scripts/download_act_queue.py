"""
download_act_queue.py — Parse act_download_queue.txt and run yt-dlp per act.

Parses the structured queue (performer → act → URLs) and downloads each video
to the local `data/training/<act>/videos/` directory using yt-dlp. Deduplicates across acts using a
central manifest so the same video isn't re-downloaded if it appears in
multiple act sections.

Usage:
    python download_act_queue.py                          # download all acts
    python download_act_queue.py --acts anal,blowjob      # specific acts only
    python download_act_queue.py --performers "Cherry Kiss,Anissa Kate"
    python download_act_queue.py --dry-run                # show counts only
    python download_act_queue.py --stats                  # show queue breakdown
"""

import argparse
import json
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from training_paths import TRAINING_ROOT
from reference_media_paths import PIPELINE_RESULTS_ROOT

QUEUE_FILE  = PIPELINE_RESULTS_ROOT / "performer_rank" / "act_download_queue.txt"

TRAINING    = TRAINING_ROOT
MANIFEST    = PIPELINE_RESULTS_ROOT / "download_manifest.json"

YTDLP_FORMAT = "bestvideo[height>=1440]+bestaudio/bestvideo[height>=1080]+bestaudio/best"
YTDLP_OPTS   = [
    "--no-overwrites",
    "--retries", "3",
    "--fragment-retries", "3",
    "--sleep-interval", "2",
    "--max-sleep-interval", "5",
    "--merge-output-format", "mp4",
    "--restrict-filenames",
]


def parse_queue(path: Path) -> dict[str, dict[str, list[str]]]:
    """Parse queue into {performer: {act: [urls]}}."""
    result: dict[str, dict[str, list[str]]] = {}
    cur_performer = None
    cur_act = None
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip()
            m_perf = re.match(r"^## (.+?)\s+\(", line)
            if m_perf:
                cur_performer = m_perf.group(1)
                result[cur_performer] = {}
                cur_act = None
                continue
            m_act = re.match(r"^# --- (\w+) \(", line)
            if m_act and cur_performer:
                cur_act = m_act.group(1)
                result[cur_performer][cur_act] = []
                continue
            if line.startswith("https://") and cur_performer and cur_act:
                result[cur_performer][cur_act].append(line)
    return result


def load_manifest() -> dict[str, str]:
    """Load {url: local_path} manifest for dedup tracking."""
    if MANIFEST.exists():
        return json.loads(MANIFEST.read_text(encoding="utf-8"))
    return {}


def save_manifest(manifest: dict[str, str]):
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def download_url(url: str, out_dir: Path) -> Path | None:
    """Download one URL via yt-dlp. Returns output path on success."""
    out_dir.mkdir(parents=True, exist_ok=True)
    out_tpl = str(out_dir / "%(uploader)s__%(id)s__%(title)s.%(ext)s")
    r = subprocess.run(
        ["yt-dlp", *YTDLP_OPTS, "-f", YTDLP_FORMAT, "-o", out_tpl, url],
        capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    # Find output filename from yt-dlp stdout
    for line in r.stdout.split("\n"):
        m = re.search(r'\[Merger\] Merging formats into "(.*?)"', line)
        if m:
            return Path(m.group(1))
        m = re.search(r'\[download\] Destination: (.+)', line)
        if m:
            return Path(m.group(1).strip())
        m = re.search(r'\[download\] (.+?) has already been downloaded', line)
        if m:
            return Path(m.group(1).strip())
    if r.returncode == 0:
        return out_dir  # success but couldn't parse filename
    print(f"    ERROR: {r.stderr[-300:]}", flush=True)
    return None


def cmd_stats(queue: dict):
    """Print act/performer breakdown."""
    act_counts: dict[str, int] = defaultdict(int)
    all_urls: set[str] = set()
    for perf, acts in queue.items():
        for act, urls in acts.items():
            act_counts[act] += len(urls)
            all_urls.update(urls)
    print(f"\nQueue breakdown ({len(all_urls)} unique URLs):\n")
    for act, cnt in sorted(act_counts.items(), key=lambda x: -x[1]):
        print(f"  {act:25}  {cnt:4d} URLs")
    print(f"\n  Performers: {len(queue)}")


def main():
    p = argparse.ArgumentParser(description="Download act-organized yt-dlp queue")
    p.add_argument("--acts",       metavar="ACT,...", help="Comma-separated acts to download")
    p.add_argument("--performers", metavar="NAME,...", help="Comma-separated performers to download")
    p.add_argument("--dry-run",    action="store_true", help="Show counts only, no downloads")
    p.add_argument("--stats",      action="store_true", help="Show queue breakdown and exit")
    args = p.parse_args()

    queue = parse_queue(QUEUE_FILE)

    if args.stats:
        cmd_stats(queue)
        return

    filter_acts = {a.strip() for a in args.acts.split(",")} if args.acts else None
    filter_perfs = {n.strip() for n in args.performers.split(",")} if args.performers else None

    manifest = load_manifest()
    total_dl = 0
    total_skip = 0

    for performer, acts in queue.items():
        if filter_perfs and performer not in filter_perfs:
            continue
        print(f"\n{'='*60}")
        print(f"Performer: {performer}")

        for act, urls in acts.items():
            if filter_acts and act not in filter_acts:
                continue

            out_dir = TRAINING / act / "videos"
            pending = [u for u in urls if u not in manifest]

            print(f"\n  [{act}]  {len(urls)} queued, {len(pending)} not yet downloaded")
            if args.dry_run:
                continue

            for url in pending:
                print(f"    ↓ {url}", flush=True)
                dest = download_url(url, out_dir)
                if dest:
                    manifest[url] = str(dest)
                    save_manifest(manifest)
                    total_dl += 1
                    print(f"    ✓ → {dest}", flush=True)
                else:
                    total_skip += 1

            # For URLs already in manifest, create symlink/copy to this act's dir if needed
            for url in urls:
                if url in manifest and url not in pending:
                    src = Path(manifest[url])
                    if src.is_file() and src.parent != out_dir:
                        # Hardlink to avoid re-download
                        dest = out_dir / src.name
                        if not dest.exists():
                            out_dir.mkdir(parents=True, exist_ok=True)
                            try:
                                dest.hardlink_to(src)
                                print(f"    ↔ hardlink {src.name} → {act}/videos/", flush=True)
                            except OSError:
                                import shutil
                                shutil.copy2(src, dest)
                                print(f"    ⎘ copy {src.name} → {act}/videos/", flush=True)

    print(f"\n{'='*60}")
    print(f"Downloaded: {total_dl}  Skipped/errored: {total_skip}")
    save_manifest(manifest)


if __name__ == "__main__":
    main()
