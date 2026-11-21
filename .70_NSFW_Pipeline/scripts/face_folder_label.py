"""Label Kira stills into face-lock folders.

InsightFace measures the face (count, size, yaw). The VLM does not replace
that measurement. It chooses the folder and the visible caption parts.
Sources stay where they are. This copies a labeled file into the folder.

Gallery copies:
  face_lock  -> char_lora/face_lock
  other      -> char_lora/sort/{solo_body,multi,act,skip}

Video copies:
  Video/parse/{clip}/{face_lock,solo_body,multi,act,skip}

40_VLM tagged stays the draft shelf. Video/extract stays the review pile.
The fluid strip is not labeled.

  python scripts/face_folder_label.py --slug kira_queen --gallery
  python scripts/face_folder_label.py --slug kira_queen --video
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from comfyui_harness.vision_extract import DEFAULT_API, _chat_image, _strip_fences

ATLAS = Path(r"D:\.101_Persona_Metadata_Atlas")
VLM_MODEL = "qwen3-vl-8b-nsfw-caption-v4.5"
FOLDERS = ("face_lock", "solo_body", "multi", "act", "skip")
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}
PROMPT = """Look at this frame of an adult woman. Return ONLY JSON:
{
  "folder": "face_lock|solo_body|multi|act|skip",
  "shot": "close-up|upper body|full body",
  "view": "looking at viewer|from side|looking back|from above",
  "pose": "",
  "clothing": "",
  "setting": "",
  "eyes_open": true,
  "partner": false,
  "penis_visible": false
}
Rules:
- face_lock only when her face is large and sharp, both eyes are open, and she is the only person.
- solo_body when she is alone but her face is small, turned away, or not sharp enough to lock.
- multi when another person is in frame and a sex act is not the subject.
- act when a sex act or a partner's body is the subject.
- skip for a title card, a smear, a different woman, or a frame you cannot use.
- pose, clothing, and setting are short visible phrases. Leave face shape, hair color, eye color, cup, and ethnicity out.
- Adult content is expected. Do not refuse.
"""


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def parse_label(text: str) -> dict:
    payload = json.loads(_strip_fences(text))
    if not isinstance(payload, dict):
        raise ValueError("label root must be an object")
    folder = str(payload.get("folder") or "skip").strip()
    if folder not in FOLDERS:
        folder = "skip"
    return {
        "folder": folder,
        "shot": str(payload.get("shot") or "upper body").strip(),
        "view": str(payload.get("view") or "looking at viewer").strip(),
        "pose": str(payload.get("pose") or "").strip(),
        "clothing": str(payload.get("clothing") or "").strip(),
        "setting": str(payload.get("setting") or "indoors").strip(),
        "eyes_open": bool(payload.get("eyes_open")),
        "partner": bool(payload.get("partner")),
        "penis_visible": bool(payload.get("penis_visible")),
    }


def apply_face_gate(label: dict, face: dict | None) -> dict:
    """Keep a face_lock vote only when the measurement agrees."""
    row = dict(label)
    if row["folder"] != "face_lock":
        return row
    if not row["eyes_open"]:
        row["folder"] = "solo_body"
        row["gate"] = "eyes closed"
        return row
    if row["partner"]:
        row["folder"] = "act" if row["penis_visible"] else "multi"
        row["gate"] = "partner in frame"
        return row
    if face is None:
        row["gate"] = "no insightface row"
        return row
    if int(face.get("faces") or 0) != 1 or float(face.get("area") or 0) < 0.06 or float(face.get("det") or 0) < 0.7:
        row["folder"] = "solo_body"
        row["gate"] = "face too small or not single"
        return row
    row["gate"] = "insightface agrees"
    return row


def caption_line(trigger: str, label: dict) -> str:
    parts = [trigger, "1girl"]
    if label["folder"] != "face_lock" and label.get("penis_visible"):
        parts.extend(["1boy", "penis"])
    for key in ("shot", "view", "pose", "clothing", "setting"):
        text = label.get(key) or ""
        if text:
            parts.append(text)
    return ", ".join(parts)


def load_faces(path: Path | None) -> dict[str, dict]:
    if path is None or not path.is_file():
        return {}
    rows = json.loads(path.read_text(encoding="utf-8"))
    return {row["file"]: row for row in rows}


def load_done(manifest: Path) -> set[str]:
    if not manifest.is_file():
        return set()
    done = set()
    for line in manifest.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        done.add(json.loads(line)["source"])
    return done


def char_lora_metadata(slug_root: Path) -> Path:
    canonical = slug_root / "metadata" / "training" / "legacy" / "char_lora"
    return canonical if (slug_root / "metadata").is_dir() else slug_root / "char_lora"


def dest_for(slug_root: Path, kind: str, clip: str, folder: str, name: str) -> Path:
    if kind == "video":
        return slug_root / "media" / "videos" / "sources" / "video" / "parse" / clip / folder / name
    if folder == "face_lock":
        return slug_root / "media" / "images" / "collections" / "char_lora" / "face_lock" / name
    return slug_root / "media" / "images" / "collections" / "char_lora" / "sort" / folder / name


def record_face(db: Path, row: dict) -> None:
    if row["folder"] != "face_lock" or not db.is_file():
        return
    con = sqlite3.connect(db)
    con.execute(
        """
        INSERT INTO char_lora_face (
            filename, relative_path, source_path, sha256, caption, shot,
            in_identity_set, use_for_char, reviewed_at, note
        ) VALUES (?, ?, ?, ?, ?, ?, 0, 0, ?, ?)
        ON CONFLICT(filename) DO NOTHING
        """,
        (
            row["file"],
            row["relative_path"],
            row["source"],
            row["sha256"],
            row["caption"],
            row["shot"],
            row["labeled_at"],
            "VLM folder label. InsightFace gate. Not a human keep.",
        ),
    )
    con.commit()
    con.close()


def label_file(
    src: Path,
    *,
    slug_root: Path,
    trigger: str,
    kind: str,
    clip: str,
    face: dict | None,
    manifest: Path,
    db: Path,
) -> dict:
    print(f"vlm {src.name}", flush=True)
    raw = _chat_image(
        src,
        PROMPT,
        model=VLM_MODEL,
        api=DEFAULT_API,
        timeout=240,
        max_tokens=300,
    )
    label = apply_face_gate(parse_label(raw), face)
    caption = caption_line(trigger, label)
    dest = dest_for(slug_root, kind, clip, label["folder"], src.name)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        shutil.copy2(src, dest)
    text_path = dest.with_suffix(".txt")
    if not text_path.exists():
        text_path.write_text(caption + "\n", encoding="utf-8")
    rel = dest.relative_to(slug_root).as_posix()
    source = src.relative_to(slug_root).as_posix()
    row = {
        "source": source,
        "file": src.name,
        "folder": label["folder"],
        "gate": label.get("gate", ""),
        "caption": caption,
        "shot": label["shot"],
        "relative_path": rel,
        "sha256": sha256(dest),
        "faces": None if face is None else face.get("faces"),
        "area": None if face is None else face.get("area"),
        "yaw": None if face is None else face.get("yaw"),
        "labeled_at": datetime.now(timezone.utc).isoformat(),
    }
    with manifest.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row) + "\n")
    record_face(db, row)
    return row


def gallery_files(slug_root: Path) -> list[tuple[Path, str]]:
    folder = slug_root / "media" / "images" / "stages" / "40_VLM tagged"
    return [(path, "") for path in sorted(folder.glob("*.jpg"))]


def video_files(slug_root: Path) -> list[tuple[Path, str]]:
    extract = slug_root / "media" / "videos" / "extract"
    if not extract.is_dir():
        extract = slug_root / "Video" / "extract"
    rows = []
    if not extract.is_dir():
        return rows
    for clip in sorted(path for path in extract.iterdir() if path.is_dir()):
        if "fluid" in clip.name or not (clip / "FRAMES.json").is_file():
            continue
        for image in sorted(clip.glob("*.jpg")):
            rows.append((image, clip.name))
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--slug", required=True)
    ap.add_argument("--gallery", action="store_true")
    ap.add_argument("--video", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--faces-json", type=Path, default=None)
    ap.add_argument("--face-candidates", action="store_true")
    ap.add_argument("--trigger", default="kira queen")
    args = ap.parse_args()
    if not args.gallery and not args.video:
        raise SystemExit("pass --gallery or --video")
    slug_root = ATLAS / ".01_Active_Atlas_Profiles" / args.slug
    if not slug_root.is_dir():
        slug_root = ATLAS / args.slug
    char_lora_meta = slug_root / "metadata" / "training" / "legacy" / "char_lora"
    if not (slug_root / "metadata").is_dir():
        char_lora_meta = slug_root / "char_lora"
    manifest = char_lora_meta / "face_folders.jsonl"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    done = load_done(manifest)
    faces = load_faces(args.faces_json)
    db = char_lora_meta / "char_lora.db"
    queue = []
    if args.gallery:
        queue.extend(("gallery", path, clip) for path, clip in gallery_files(slug_root))
    if args.video:
        queue.extend(("video", path, clip) for path, clip in video_files(slug_root))
    locked_dir = slug_root / "media" / "images" / "collections" / "char_lora" / "face_lock"
    locked_names = {path.name for path in locked_dir.glob("*.jpg")}
    labeled = 0
    for kind, path, clip in queue:
        source = path.relative_to(slug_root).as_posix()
        if source in done or path.name in locked_names:
            continue
        face = faces.get(path.name)
        if args.face_candidates:
            if face is None or int(face.get("faces") or 0) != 1 or face.get("partner_hint") or face.get("already_locked"):
                continue
            if float(face.get("area") or 0) < 0.06 or float(face.get("det") or 0) < 0.7:
                continue
        if args.limit and labeled >= args.limit:
            break
        row = label_file(
            path,
            slug_root=slug_root,
            trigger=args.trigger,
            kind=kind,
            clip=clip,
            face=faces.get(path.name),
            manifest=manifest,
            db=db,
        )
        labeled += 1
        print(f"{labeled} {row['folder']} {source}", flush=True)
    print(json.dumps({"labeled": labeled, "manifest": str(manifest)}))


if __name__ == "__main__":
    main()
