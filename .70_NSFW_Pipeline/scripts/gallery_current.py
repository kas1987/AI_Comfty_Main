"""Current folder and tags for one Atlas gallery. No move history.

The row is replaced when a file moves. A .txt beside the image is the tag
string. Tags already stored for that file are kept when the sidecar is absent.

    python scripts/gallery_current.py refresh --slug kira_queen
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

ATLAS = Path(r"D:\.101_Persona_Metadata_Atlas")
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from comfyui_harness.atlas_profile_paths import images_root, metadata_root
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}
SKIP_DIRS = {"_composition_sort", "archive", "duplicates"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS image (
  relative_path TEXT PRIMARY KEY,
  sha256 TEXT NOT NULL,
  filename TEXT NOT NULL,
  folder TEXT NOT NULL,
  tags TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
"""


def gallery_root(slug: str) -> Path:
    root = images_root(slug, ATLAS)
    if not root.is_dir():
        raise SystemExit(f"no galleries folder: {root}")
    return root


def db_path(slug: str) -> Path:
    path = metadata_root(slug, ATLAS) / "observations" / "gallery-tags" / "current.db"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def sidecar_tags(path: Path) -> str:
    txt = path.with_suffix(".txt")
    if not txt.is_file():
        return ""
    return txt.read_text(encoding="utf-8").strip()


def composition_tags(slug: str) -> dict[str, str]:
    report = metadata_root(slug, ATLAS) / "observations" / "gallery-tags" / "composition_sort" / "REPORT.json"
    if not report.is_file():
        return {}
    data = json.loads(report.read_text(encoding="utf-8"))
    out = {}
    for row in data.get("files") or []:
        parts = []
        reason = row.get("reason") or ""
        if reason and reason != "stay":
            parts.append(reason)
        parts.extend(row.get("angles") or [])
        if not parts:
            continue
        name = row.get("dest_name") or row.get("file")
        if name:
            out[name] = ", ".join(parts)
    return out


def images(galleries: Path) -> list[Path]:
    found = []
    for path in galleries.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in IMAGE_EXT:
            continue
        if any(part in SKIP_DIRS for part in path.relative_to(galleries).parts):
            continue
        found.append(path)
    return found


def refresh(slug: str) -> dict:
    galleries = gallery_root(slug)
    path = db_path(slug)
    now = datetime.now(timezone.utc).isoformat()
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)
    prior = con.execute("SELECT relative_path, sha256, tags FROM image").fetchall()
    con.execute("DROP TABLE IF EXISTS image")
    con.executescript(SCHEMA)
    seeded = composition_tags(slug)
    by_sha: dict[str, list[tuple[str, str]]] = {}
    for rel, digest, tags in prior:
        by_sha.setdefault(digest, []).append((rel, tags))
    rows = []
    present = set()
    scanned = []
    for image in images(galleries):
        rel = image.relative_to(galleries).as_posix()
        present.add(rel)
        scanned.append((image, rel, sha256(image)))
    for image, rel, digest in scanned:
        tags = sidecar_tags(image)
        if not tags:
            same_path = [tags for old, tags in by_sha.get(digest, []) if old == rel and tags]
            moved = [
                tags
                for old, tags in by_sha.get(digest, [])
                if old not in present and tags
            ]
            tags = (same_path or moved or [seeded.get(image.name) or ""])[0]
        rows.append((rel, digest, image.name, image.parent.name, tags, now))
    con.executemany(
        """
        INSERT INTO image (relative_path, sha256, filename, folder, tags, updated_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        rows,
    )
    con.commit()
    folders = dict(con.execute("SELECT folder, COUNT(*) FROM image GROUP BY folder ORDER BY folder"))
    tagged = con.execute("SELECT COUNT(*) FROM image WHERE tags != ''").fetchone()[0]
    con.close()
    return {"db": str(path), "images": len(rows), "tagged": tagged, "folders": folders}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    ref = sub.add_parser("refresh", help="Rewrite current folder and tags from the gallery tree")
    ref.add_argument("--slug", required=True)
    args = ap.parse_args()
    if args.cmd == "refresh":
        print(json.dumps(refresh(args.slug), indent=2))


if __name__ == "__main__":
    main()
