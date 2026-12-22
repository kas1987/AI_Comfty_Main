"""Build 420px-wide WebP thumbnail cache for the RLY HITL viewer.

Reads author plates read-only from Models/loras/Krea2/characters/RLY_Thot/*/author/
and writes cached thumbnails into apps/rly-hitl/.cache/thumbs/{slug}/{name}.webp.
Never modifies source files. Safe to re-run (skips fresh thumbnails).
"""

from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from PIL import Image, ImageOps

MAX_WIDTH = 440
QUALITY = 78


def hub_root() -> Path:
    return Path(__file__).resolve().parents[3]


def is_image(path: Path) -> bool:
    try:
        head = path.read_bytes()[:16]
    except OSError:
        return False
    return (
        head.startswith(b"\xff\xd8\xff")
        or head.startswith(b"\x89PNG")
        or (len(head) >= 12 and head[8:12] == b"WEBP")
    )


def build_one(src: Path, dst: Path) -> str:
    try:
        if dst.exists() and dst.stat().st_mtime >= src.stat().st_mtime:
            return "skip"
        if not is_image(src):
            return "video"
        dst.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(src) as img:
            img = ImageOps.exif_transpose(img)
            if img.mode not in ("RGB", "RGBA"):
                img = img.convert("RGB")
            elif img.mode == "RGBA":
                bg = Image.new("RGB", img.size, (16, 16, 20))
                bg.paste(img, mask=img.split()[-1])
                img = bg
            w, h = img.size
            if w > MAX_WIDTH:
                new_h = max(1, int(round(h * (MAX_WIDTH / w))))
                img = img.resize((MAX_WIDTH, new_h), Image.Resampling.LANCZOS)
            img.save(dst, "WEBP", quality=QUALITY, method=4)
        return "built"
    except Exception as exc:  # noqa: BLE001
        return f"err:{exc}"


def main() -> int:
    root = hub_root()
    profiles_dir = root / "docs" / "rly" / "profiles"
    shelf_dir = root / "Models" / "loras" / "Krea2" / "characters" / "RLY_Thot"
    cache_dir = root / "apps" / "rly-hitl" / ".cache" / "thumbs"

    tasks: list[tuple[Path, Path]] = []
    for pfile in sorted(profiles_dir.glob("*.json")):
        try:
            data = json.loads(pfile.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        slug = str(data.get("slug") or "").strip()
        name = str(data.get("name") or "").strip()
        if not slug or not name:
            continue
        author_dir = shelf_dir / name / "author"
        if not author_dir.is_dir():
            continue
        for src in sorted(author_dir.iterdir()):
            if not src.is_file() or not src.name.lower().endswith(".jpg"):
                continue
            dst = cache_dir / slug / f"{src.name}.webp"
            tasks.append((src, dst))

    counts = {"built": 0, "skip": 0, "video": 0, "err": 0}
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(build_one, s, d) for s, d in tasks]
        for fut in as_completed(futures):
            res = fut.result()
            if res in counts:
                counts[res] += 1
            else:
                counts["err"] += 1

    total_bytes = sum(p.stat().st_size for p in cache_dir.rglob("*.webp")) if cache_dir.exists() else 0
    print(
        f"thumbs: {counts['built']} built, {counts['skip']} skipped, "
        f"{counts['video']} non-image, {counts['err']} errors | "
        f"cache size: {total_bytes / 1024 / 1024:.2f} MB"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
