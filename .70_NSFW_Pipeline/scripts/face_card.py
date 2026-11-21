"""Read a profile FACE_TAXONOMY.json into a human face card.

The JSON stays the source. This script does not rewrite it, and it does not
touch CHARACTER_PROFILE.json. A SQLite row is a review copy.

    python scripts/face_card.py show abbey_brooks
    python scripts/face_card.py html abbey_brooks
    python scripts/face_card.py project abbey_brooks
"""
from __future__ import annotations

import argparse
import html
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from comfyui_harness.atlas_profile_paths import face_metadata_path

import db_paths

ATLAS = Path(r"D:\.101_Persona_Metadata_Atlas")
REVIEW_DIR = db_paths.MANUAL_ANALYSIS / "face_review"
SCHEMA = """
CREATE TABLE IF NOT EXISTS face_card (
    slug TEXT PRIMARY KEY,
    analyzed_at TEXT,
    images_analyzed INTEGER,
    images_attempted INTEGER,
    face_shape TEXT,
    face_shape_confidence REAL,
    jaw TEXT,
    cheekbones TEXT,
    nose TEXT,
    lips TEXT,
    eye_shape TEXT,
    eye_spacing TEXT,
    brows TEXT,
    third_upper REAL,
    third_middle REAL,
    third_lower REAL,
    narrative TEXT,
    review_status TEXT,
    source_path TEXT,
    projected_at TEXT
);
CREATE TABLE IF NOT EXISTS face_check (
    id INTEGER PRIMARY KEY,
    slug TEXT NOT NULL,
    image_path TEXT NOT NULL,
    source_kind TEXT,
    passed_screen INTEGER,
    geometry_json TEXT,
    label_json TEXT,
    agrees TEXT,
    note TEXT,
    checked_at TEXT
);
"""


def taxonomy_path(slug: str) -> Path:
    return face_metadata_path(slug, root=ATLAS)


def _third_word(value: float) -> str:
    if value < 0.20 or value > 0.50:
        return "out of a normal band"
    if value < 0.30:
        return "short"
    if value > 0.38:
        return "long"
    return "even"


def review_status(doc: dict) -> str:
    thirds = doc.get("facial_thirds") or {}
    analyzed = int(doc.get("images_analyzed") or 0)
    conf = float(doc.get("face_shape_confidence") or 0)
    odd_third = any(
        (thirds.get(k) is not None) and (float(thirds[k]) < 0.20 or float(thirds[k]) > 0.50)
        for k in ("upper", "middle", "lower")
    )
    if analyzed < 3 or conf < 0.5 or odd_third:
        return "needs_review"
    return "recorded"


def narrative(doc: dict) -> str:
    eyes = doc.get("eyes") or {}
    thirds = doc.get("facial_thirds") or {}
    upper = float(thirds.get("upper") or 0)
    middle = float(thirds.get("middle") or 0)
    lower = float(thirds.get("lower") or 0)
    status = review_status(doc)
    lead = (
        f"{_cap(doc.get('face_shape'))} face, {_word(doc.get('jaw'))} jaw, "
        f"{_word(doc.get('cheekbones'))} cheekbones. "
        f"{_cap(doc.get('nose'))} nose, {_word(doc.get('lips'))} lips. "
        f"{_cap(eyes.get('shape'))} eyes, {_word(eyes.get('spacing'))}. "
        f"{_cap(doc.get('brows'))} brows."
    )
    balance = (
        f" Forehead reads {_third_word(upper)}, midface {_third_word(middle)}, "
        f"lower face {_third_word(lower)}."
    )
    count = (
        f" Taken from {doc.get('images_analyzed')} of {doc.get('images_attempted')} "
        f"images on {doc.get('analyzed_at')}."
    )
    caveat = (
        " These words rank the face inside this collection, not against the general population."
    )
    if status == "needs_review":
        caveat += " This card needs a person before anyone treats it as the profile face."
    return lead + balance + count + caveat


def _word(value) -> str:
    return str(value or "unlabeled").replace("-", " ")


def _cap(value) -> str:
    text = _word(value)
    return text[:1].upper() + text[1:] if text else "Unlabeled"


def load_doc(slug: str) -> dict:
    path = taxonomy_path(slug)
    if not path.is_file():
        raise SystemExit(f"No FACE_TAXONOMY.json for {slug}")
    return json.loads(path.read_text(encoding="utf-8"))


def card_text(slug: str, doc: dict) -> str:
    eyes = doc.get("eyes") or {}
    thirds = doc.get("facial_thirds") or {}
    lines = [
        f"{slug}  [{review_status(doc)}]",
        narrative(doc),
        "",
        f"shape {doc.get('face_shape')} ({doc.get('face_shape_confidence')})",
        f"jaw {doc.get('jaw')}   cheeks {doc.get('cheekbones')}   nose {doc.get('nose')}   lips {doc.get('lips')}",
        f"eyes {eyes.get('shape')} / {eyes.get('spacing')}   brows {doc.get('brows')}",
        f"thirds {thirds.get('upper')} / {thirds.get('middle')} / {thirds.get('lower')}",
        "",
        "Prompt words stay on the JSON. They are not this card.",
    ]
    return "\n".join(lines)


def write_html(slug: str, doc: dict) -> Path:
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    eyes = doc.get("eyes") or {}
    thirds = doc.get("facial_thirds") or {}
    status = review_status(doc)
    rows = [
        ("Shape", f"{doc.get('face_shape')} ({doc.get('face_shape_confidence')})"),
        ("Jaw", doc.get("jaw")),
        ("Cheekbones", doc.get("cheekbones")),
        ("Nose", doc.get("nose")),
        ("Lips", doc.get("lips")),
        ("Eyes", f"{eyes.get('shape')}, {eyes.get('spacing')}"),
        ("Brows", doc.get("brows")),
        ("Thirds", f"upper {thirds.get('upper')} · mid {thirds.get('middle')} · lower {thirds.get('lower')}"),
        ("Images", f"{doc.get('images_analyzed')} kept of {doc.get('images_attempted')} tried"),
    ]
    body = "\n".join(
        f"<tr><th>{html.escape(str(k))}</th><td>{html.escape(str(v))}</td></tr>"
        for k, v in rows
    )
    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{html.escape(slug)} face card</title>
<style>
body {{ font: 16px/1.45 system-ui, sans-serif; max-width: 42rem; margin: 2rem auto; color: #1c1917; }}
h1 {{ font-size: 1.4rem; }}
.status {{ display: inline-block; padding: 0.15rem 0.5rem; border-radius: 999px; background: #f5f0e8; }}
p {{ font-size: 1.05rem; }}
table {{ border-collapse: collapse; width: 100%; }}
th, td {{ text-align: left; padding: 0.35rem 0.5rem; border-bottom: 1px solid #e7e5e4; }}
th {{ width: 8rem; color: #57534e; font-weight: 600; }}
.note {{ color: #57534e; font-size: 0.9rem; }}
</style>
</head>
<body>
<h1>{html.escape(slug.replace('_', ' '))} <span class="status">{html.escape(status)}</span></h1>
<p>{html.escape(narrative(doc))}</p>
<table>{body}</table>
<p class="note">Source is FACE_TAXONOMY.json. Prompt tag strings are a generation aid and are not shown here. This page does not update the profile.</p>
</body>
</html>
"""
    out = REVIEW_DIR / f"{slug}.html"
    out.write_text(page, encoding="utf-8")
    return out


def project(slug: str, doc: dict) -> None:
    db_paths.FACE_REVIEW_DB.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_paths.FACE_REVIEW_DB)
    try:
        con.executescript(SCHEMA)
        eyes = doc.get("eyes") or {}
        thirds = doc.get("facial_thirds") or {}
        con.execute(
            """
            INSERT INTO face_card (
                slug, analyzed_at, images_analyzed, images_attempted,
                face_shape, face_shape_confidence, jaw, cheekbones, nose, lips,
                eye_shape, eye_spacing, brows,
                third_upper, third_middle, third_lower,
                narrative, review_status, source_path, projected_at
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(slug) DO UPDATE SET
                analyzed_at=excluded.analyzed_at,
                images_analyzed=excluded.images_analyzed,
                images_attempted=excluded.images_attempted,
                face_shape=excluded.face_shape,
                face_shape_confidence=excluded.face_shape_confidence,
                jaw=excluded.jaw,
                cheekbones=excluded.cheekbones,
                nose=excluded.nose,
                lips=excluded.lips,
                eye_shape=excluded.eye_shape,
                eye_spacing=excluded.eye_spacing,
                brows=excluded.brows,
                third_upper=excluded.third_upper,
                third_middle=excluded.third_middle,
                third_lower=excluded.third_lower,
                narrative=excluded.narrative,
                review_status=excluded.review_status,
                source_path=excluded.source_path,
                projected_at=excluded.projected_at
            """,
            (
                slug,
                doc.get("analyzed_at"),
                doc.get("images_analyzed"),
                doc.get("images_attempted"),
                doc.get("face_shape"),
                doc.get("face_shape_confidence"),
                doc.get("jaw"),
                doc.get("cheekbones"),
                doc.get("nose"),
                doc.get("lips"),
                eyes.get("shape"),
                eyes.get("spacing"),
                doc.get("brows"),
                thirds.get("upper"),
                thirds.get("middle"),
                thirds.get("lower"),
                narrative(doc),
                review_status(doc),
                str(taxonomy_path(slug)),
                datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            ),
        )
        con.commit()
    finally:
        con.close()


def main() -> None:
    p = argparse.ArgumentParser(description="Human face card from FACE_TAXONOMY.json")
    p.add_argument("command", choices=("show", "html", "project"))
    p.add_argument("slug")
    args = p.parse_args()
    doc = load_doc(args.slug)
    if args.command == "show":
        print(card_text(args.slug, doc))
    elif args.command == "html":
        print(write_html(args.slug, doc))
    else:
        project(args.slug, doc)
        print(db_paths.FACE_REVIEW_DB)


if __name__ == "__main__":
    main()
