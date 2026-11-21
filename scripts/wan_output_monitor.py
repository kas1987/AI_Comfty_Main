"""
Monitor ComfyUI output for new NSFW videos and images.
Reports file sizes (motion proxy), auto-copies keepers.
Run: python wan_output_monitor.py
"""
import os, time, json
from pathlib import Path

OUTPUT_ROOT = Path("D:/.000_AI/.20_Matrix_Seeds/_OUT")
KEEPERS_DIR = Path("D:/.000_AI_Studio_Lib/media/curated/pipeline/enhanced_motion_batch")
KEEPERS_DIR.mkdir(parents=True, exist_ok=True)

API = "http://127.0.0.1:8188"
MOTION_THRESHOLD_MB = 0.8   # videos >= this are keepers
IMAGE_THRESHOLD_KB  = 900   # images >= this are keepers (not blank)

seen = set()
log_lines = []


def scan_new_outputs():
    results = []
    for f in OUTPUT_ROOT.rglob("*"):
        if f.is_file() and f not in seen:
            ext = f.suffix.lower()
            if ext in (".mp4", ".webp", ".png"):
                seen.add(f)
                sz = f.stat().st_size
                results.append((f, sz, ext))
    return sorted(results, key=lambda x: x[0].stat().st_mtime)


def classify(f: Path, sz: int, ext: str) -> str:
    mb = sz / 1_048_576
    kb = sz / 1024
    if ext == ".mp4":
        tag = "KEEPER" if mb >= MOTION_THRESHOLD_MB else "low-motion"
        return f"{tag} ({mb:.2f}MB)"
    else:
        tag = "OK" if kb >= IMAGE_THRESHOLD_KB else "small"
        return f"{tag} ({kb:.0f}KB)"


def check_queue() -> tuple[int, int]:
    try:
        import urllib.request
        with urllib.request.urlopen(f"{API}/queue", timeout=5) as r:
            d = json.loads(r.read())
        return len(d.get("queue_running", [])), len(d.get("queue_pending", []))
    except Exception:
        return -1, -1


def main():
    print(f"Monitoring: {OUTPUT_ROOT}")
    print(f"Keepers → {KEEPERS_DIR}\n")
    # Pre-populate seen with existing files
    for f in OUTPUT_ROOT.rglob("*"):
        if f.is_file():
            seen.add(f)
    print(f"Baseline: {len(seen)} existing files ignored.\n")

    while True:
        new = scan_new_outputs()
        for f, sz, ext in new:
            label = classify(f, sz, ext)
            msg = f"[NEW] {f.name} — {label}"
            print(msg)
            log_lines.append(msg)

            # Copy keepers
            if "KEEPER" in label or ("OK" in label and ext != ".mp4"):
                dst = KEEPERS_DIR / f.name
                import shutil
                shutil.copy2(f, dst)
                print(f"      → copied to keepers/")

        running, pending = check_queue()
        status = f"Queue: {running} running / {pending} pending"
        print(f"\r{status}     ", end="", flush=True)

        if running == 0 and pending == 0 and not new:
            print(f"\n\nQueue empty. All jobs complete.")
            break

        time.sleep(15)

    # Summary
    print("\n=== Session Summary ===")
    for line in log_lines:
        print(line)

    # Write findings log
    log_path = KEEPERS_DIR / "findings.txt"
    with open(log_path, "w") as fh:
        fh.write("\n".join(log_lines))
    print(f"\nFindings log: {log_path}")


if __name__ == "__main__":
    main()
