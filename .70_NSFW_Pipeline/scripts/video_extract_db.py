"""Atlas Video Extract index.

One row per finished file in ``{slug}/Video/source``. Extract and parse
manifests stay on disk. This DB records which step is still open.

  python scripts/video_extract_db.py scan
  python scripts/video_extract_db.py show
  python scripts/video_extract_db.py show --slug lolly_gartner
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from db_paths import VIDEO_EXTRACT_DB

ATLAS_ROOT = Path(r"D:\.101_Persona_Metadata_Atlas")

SCHEMA = """
CREATE TABLE IF NOT EXISTS video_scan (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    scanned_at TEXT NOT NULL,
    atlas_root TEXT NOT NULL,
    profile_count INTEGER NOT NULL,
    source_count INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS video_source (
    slug TEXT NOT NULL,
    source_name TEXT NOT NULL,
    rel_path TEXT NOT NULL,
    bytes INTEGER NOT NULL,
    height_label TEXT NOT NULL,
    extract_name TEXT,
    extract_frames INTEGER,
    extract_method TEXT,
    parse_name TEXT,
    parse_frames INTEGER,
    vlm_face INTEGER,
    vlm_act INTEGER,
    vlm_skip INTEGER,
    vlm_other INTEGER,
    stage TEXT NOT NULL,
    next_step TEXT NOT NULL,
    PRIMARY KEY (slug, source_name)
);

CREATE TABLE IF NOT EXISTS video_pile (
    slug TEXT NOT NULL,
    pile_name TEXT NOT NULL,
    kind TEXT NOT NULL,
    frames INTEGER NOT NULL,
    note TEXT NOT NULL,
    PRIMARY KEY (slug, pile_name)
);

CREATE TABLE IF NOT EXISTS video_profile (
    slug TEXT PRIMARY KEY,
    source_count INTEGER NOT NULL,
    extracted_count INTEGER NOT NULL,
    parsed_count INTEGER NOT NULL,
    next_step TEXT NOT NULL,
    profile_need TEXT NOT NULL
);
"""

PROFILE_NEED = {
    "kira_queen": (
        "Identity lock is already 33 stills, with 12 face-lock rows in char_lora.db. "
        "Video frames are extra evidence. A person keeps one frame before it enters "
        "55_User_Reviewed or char_lora. Do not bulk-import the parsed face tags."
    ),
    "lolly_gartner": (
        "No character pack yet. One finished 4K source is in Video/source. "
        "Extract and parse are empty. Frames from that file stay a review pile "
        "until a person keeps them."
    ),
}

DEFAULT_NEED = (
    "Finished mp4 files belong in Video/source. Extract is a review pile. "
    "Parse is a face/act/skip sort. A person keeps a frame and writes the "
    "character caption before it enters 55_User_Reviewed or char_lora."
)


def connect(path: Path | None = None) -> sqlite3.Connection:
    db = path or VIDEO_EXTRACT_DB
    db.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def height_label(name: str) -> str:
    lower = name.lower()
    if "(2160)" in lower or "4k" in lower:
        return "2160"
    if "(1080)" in lower:
        return "1080"
    return "unknown"


def _read_json(path: Path) -> dict | None:
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _vlm_counts(frames: list[dict]) -> tuple[int, int, int, int]:
    face = act = skip = other = 0
    for row in frames:
        bucket = (row.get("vlm") or {}).get("bucket")
        if bucket == "face":
            face += 1
        elif bucket == "act":
            act += 1
        elif bucket == "skip":
            skip += 1
        elif bucket:
            other += 1
    return face, act, skip, other


def _next_step(stage: str, height: str) -> str:
    if stage == "source":
        return "extract when asked; leave the mp4 in source"
    if stage == "extracted" and height == "2160":
        return "refine when a person picks this 2160 source"
    if stage == "extracted":
        return "sample pile; refine only if a person picks it"
    return "human keep; do not copy into char_lora or 55"


def _profile_next(sources: list[dict], piles: list[dict]) -> str:
    if any(row["stage"] == "source" for row in sources):
        waiting = sum(1 for row in sources if row["stage"] == "source")
        return f"{waiting} source file(s) not extracted"
    if any(row["stage"] == "extracted" for row in sources):
        waiting = sum(1 for row in sources if row["stage"] == "extracted")
        tall = sum(
            1 for row in sources
            if row["stage"] == "extracted" and row["height_label"] == "2160"
        )
        if tall:
            return f"{waiting} extract pile(s) not parsed; {tall} are 2160"
        return f"{waiting} extract pile(s) not parsed"
    if sources and all(row["stage"] == "parsed" for row in sources):
        return "parsed; waiting on a person to keep frames"
    if piles and not sources:
        return "side pile only; not a character source"
    return "no Video/source files"


def scan_atlas(atlas_root: Path) -> dict:
    sources: list[dict] = []
    piles: list[dict] = []
    by_slug: dict[str, list[dict]] = {}
    piles_by_slug: dict[str, list[dict]] = {}

    for slug_dir in sorted(p for p in atlas_root.iterdir() if p.is_dir()):
        video = slug_dir / "Video"
        if not video.is_dir():
            continue
        slug = slug_dir.name
        source_dir = video / "source"
        files = sorted(source_dir.glob("*.mp4")) if source_dir.is_dir() else []
        extracts = _extract_index(video / "extract")
        parses = _parse_index(video / "parse")
        used_extract: set[str] = set()
        used_parse: set[str] = set()

        for src in files:
            extract = extracts.get(src.name)
            parse = parses.get(src.name)
            if extract:
                used_extract.add(extract["name"])
            if parse:
                used_parse.add(parse["name"])
            stage = "source"
            if parse:
                stage = "parsed"
            elif extract:
                stage = "extracted"
            height = height_label(src.name)
            row = {
                "slug": slug,
                "source_name": src.name,
                "rel_path": f"Video/source/{src.name}",
                "bytes": src.stat().st_size,
                "height_label": height,
                "extract_name": extract["name"] if extract else None,
                "extract_frames": extract["frames"] if extract else None,
                "extract_method": extract["method"] if extract else None,
                "parse_name": parse["name"] if parse else None,
                "parse_frames": parse["frames"] if parse else None,
                "vlm_face": parse["vlm_face"] if parse else None,
                "vlm_act": parse["vlm_act"] if parse else None,
                "vlm_skip": parse["vlm_skip"] if parse else None,
                "vlm_other": parse["vlm_other"] if parse else None,
                "stage": stage,
                "next_step": _next_step(stage, height),
            }
            sources.append(row)
            by_slug.setdefault(slug, []).append(row)

        for name, extract in extracts.items():
            if extract["name"] in used_extract:
                continue
            pile = {
                "slug": slug,
                "pile_name": extract["name"],
                "kind": "unmatched_extract",
                "frames": extract["frames"],
                "note": f"FRAMES.json names {name}, which is not a current source file.",
            }
            piles.append(pile)
            piles_by_slug.setdefault(slug, []).append(pile)

        extract_root = video / "extract"
        if extract_root.is_dir():
            for folder in sorted(p for p in extract_root.iterdir() if p.is_dir()):
                if (folder / "FRAMES.json").is_file():
                    continue
                kind = "fluid" if "fluid" in folder.name else "unmatched_extract"
                note = (
                    "Fluid strip. Parked. Not a character extract and not a train set."
                    if kind == "fluid"
                    else "Extract folder without FRAMES.json."
                )
                pile = {
                    "slug": slug,
                    "pile_name": folder.name,
                    "kind": kind,
                    "frames": len(list(folder.glob("*.jpg"))),
                    "note": note,
                }
                piles.append(pile)
                piles_by_slug.setdefault(slug, []).append(pile)

        for name, parse in parses.items():
            if parse["name"] in used_parse:
                continue
            pile = {
                "slug": slug,
                "pile_name": parse["name"],
                "kind": "unmatched_parse",
                "frames": parse["frames"],
                "note": f"PARSE.json names {name}, which is not a current source file.",
            }
            piles.append(pile)
            piles_by_slug.setdefault(slug, []).append(pile)

        by_slug.setdefault(slug, [])

    profiles = []
    for slug, rows in by_slug.items():
        profiles.append({
            "slug": slug,
            "source_count": len(rows),
            "extracted_count": sum(1 for row in rows if row["stage"] in {"extracted", "parsed"}),
            "parsed_count": sum(1 for row in rows if row["stage"] == "parsed"),
            "next_step": _profile_next(rows, piles_by_slug.get(slug, [])),
            "profile_need": PROFILE_NEED.get(slug, DEFAULT_NEED),
        })
    return {"sources": sources, "piles": piles, "profiles": profiles}


def _extract_index(root: Path) -> dict[str, dict]:
    found: dict[str, dict] = {}
    if not root.is_dir():
        return found
    for folder in root.iterdir():
        if not folder.is_dir():
            continue
        payload = _read_json(folder / "FRAMES.json")
        if not payload:
            continue
        source_name = payload.get("source") or ""
        found[source_name] = {
            "name": folder.name,
            "frames": int(payload.get("frame_count") or len(payload.get("frames") or [])),
            "method": payload.get("method") or "",
        }
    return found


def _parse_index(root: Path) -> dict[str, dict]:
    found: dict[str, dict] = {}
    if not root.is_dir():
        return found
    for folder in root.iterdir():
        if not folder.is_dir():
            continue
        payload = _read_json(folder / "PARSE.json")
        if not payload:
            continue
        frames = payload.get("frames") or []
        face, act, skip, other = _vlm_counts(frames)
        found[payload.get("video") or ""] = {
            "name": folder.name,
            "frames": int(payload.get("frame_count") or len(frames)),
            "vlm_face": face,
            "vlm_act": act,
            "vlm_skip": skip,
            "vlm_other": other,
        }
    return found


def write_scan(conn: sqlite3.Connection, atlas_root: Path, scanned: dict) -> None:
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    with conn:
        conn.execute("DELETE FROM video_source")
        conn.execute("DELETE FROM video_pile")
        conn.execute("DELETE FROM video_profile")
        conn.execute(
            """
            INSERT INTO video_scan (id, scanned_at, atlas_root, profile_count, source_count)
            VALUES (1, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                scanned_at = excluded.scanned_at,
                atlas_root = excluded.atlas_root,
                profile_count = excluded.profile_count,
                source_count = excluded.source_count
            """,
            (now, str(atlas_root), len(scanned["profiles"]), len(scanned["sources"])),
        )
        conn.executemany(
            """
            INSERT INTO video_source (
                slug, source_name, rel_path, bytes, height_label,
                extract_name, extract_frames, extract_method,
                parse_name, parse_frames,
                vlm_face, vlm_act, vlm_skip, vlm_other,
                stage, next_step
            ) VALUES (
                :slug, :source_name, :rel_path, :bytes, :height_label,
                :extract_name, :extract_frames, :extract_method,
                :parse_name, :parse_frames,
                :vlm_face, :vlm_act, :vlm_skip, :vlm_other,
                :stage, :next_step
            )
            """,
            scanned["sources"],
        )
        conn.executemany(
            """
            INSERT INTO video_pile (slug, pile_name, kind, frames, note)
            VALUES (:slug, :pile_name, :kind, :frames, :note)
            """,
            scanned["piles"],
        )
        conn.executemany(
            """
            INSERT INTO video_profile (
                slug, source_count, extracted_count, parsed_count, next_step, profile_need
            ) VALUES (
                :slug, :source_count, :extracted_count, :parsed_count, :next_step, :profile_need
            )
            """,
            scanned["profiles"],
        )


def format_show(conn: sqlite3.Connection, slug: str | None = None) -> str:
    scan = conn.execute("SELECT * FROM video_scan WHERE id = 1").fetchone()
    lines = []
    if scan:
        lines.append(
            f"scanned {scan['scanned_at']}  profiles {scan['profile_count']}  sources {scan['source_count']}"
        )
    profile_sql = "SELECT * FROM video_profile"
    source_sql = "SELECT * FROM video_source"
    pile_sql = "SELECT * FROM video_pile"
    args: tuple = ()
    if slug:
        profile_sql += " WHERE slug = ?"
        source_sql += " WHERE slug = ?"
        pile_sql += " WHERE slug = ?"
        args = (slug,)
    profiles = conn.execute(profile_sql + " ORDER BY slug", args).fetchall()
    if not profiles:
        return "no Video profiles" + (f" for {slug}" if slug else "")
    sources = conn.execute(source_sql + " ORDER BY slug, source_name", args).fetchall()
    piles = conn.execute(pile_sql + " ORDER BY slug, pile_name", args).fetchall()
    by_source: dict[str, list] = {}
    by_pile: dict[str, list] = {}
    for row in sources:
        by_source.setdefault(row["slug"], []).append(row)
    for row in piles:
        by_pile.setdefault(row["slug"], []).append(row)
    for profile in profiles:
        name = profile["slug"]
        lines.append("")
        lines.append(
            f"{name}  source {profile['source_count']}  "
            f"extracted {profile['extracted_count']}  parsed {profile['parsed_count']}"
        )
        lines.append(f"  next: {profile['next_step']}")
        lines.append(f"  need: {profile['profile_need']}")
        for row in by_source.get(name, []):
            extra = ""
            if row["stage"] == "parsed":
                extra = (
                    f"  parse {row['parse_frames']} "
                    f"(face {row['vlm_face']} act {row['vlm_act']} skip {row['vlm_skip']})"
                )
            elif row["stage"] == "extracted":
                extra = f"  extract {row['extract_frames']} {row['extract_method']}"
            lines.append(f"  [{row['stage']}] {row['height_label']}  {row['source_name']}{extra}")
            lines.append(f"    {row['next_step']}")
        for row in by_pile.get(name, []):
            lines.append(f"  [pile:{row['kind']}] {row['pile_name']}  frames {row['frames']}")
            lines.append(f"    {row['note']}")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    scan = sub.add_parser("scan", help="Rebuild the index from Atlas Video folders")
    scan.add_argument("--atlas", type=Path, default=ATLAS_ROOT)
    scan.add_argument("--db", type=Path, default=VIDEO_EXTRACT_DB)
    show = sub.add_parser("show", help="Print what remains")
    show.add_argument("--slug", default="")
    show.add_argument("--db", type=Path, default=VIDEO_EXTRACT_DB)
    args = ap.parse_args()
    if args.cmd == "scan":
        scanned = scan_atlas(args.atlas)
        conn = connect(args.db)
        write_scan(conn, args.atlas, scanned)
        print(format_show(conn))
        return
    conn = connect(args.db)
    print(format_show(conn, args.slug.strip() or None))


if __name__ == "__main__":
    main()
