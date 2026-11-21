"""File a profile's POV library: face bins, facial plates, and the pose on each plate.

The gallery database stays the lane-parse store. This writes a separate sqlite
next to that profile, plus a json view and a dated log the Comfy notes can cite.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

ATLAS = Path(r"D:\.101_Persona_Metadata_Atlas\.01_Active_Atlas_Profiles")
STUDIO_POV = Path(r"D:\.000_AI_Studio_Lib\docs\comfyui\pov")
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}
PLATE_SHAPES = {"strand", "pool", "smear"}
PLATE_PLACES = {"face", "mouth"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS process_log (
  id INTEGER PRIMARY KEY,
  slug TEXT NOT NULL,
  step TEXT NOT NULL,
  detail TEXT NOT NULL,
  logged_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS node_ref (
  class_type TEXT PRIMARY KEY,
  pack TEXT NOT NULL,
  category TEXT NOT NULL,
  role TEXT NOT NULL,
  workflow TEXT NOT NULL,
  notes TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS face_bin (
  slug TEXT NOT NULL,
  yaw_bin INTEGER NOT NULL,
  pitch_bin INTEGER NOT NULL,
  file TEXT NOT NULL,
  yaw REAL,
  pitch REAL,
  area REAL,
  det REAL,
  jaw_open REAL,
  smile REAL,
  alts INTEGER NOT NULL,
  PRIMARY KEY (slug, yaw_bin, pitch_bin)
);
CREATE TABLE IF NOT EXISTS plate (
  slug TEXT NOT NULL,
  relative_path TEXT NOT NULL,
  file TEXT NOT NULL,
  resolved_path TEXT,
  sha256 TEXT,
  shape TEXT,
  place TEXT,
  prior_act TEXT,
  note TEXT,
  faces INTEGER,
  area REAL,
  det REAL,
  pitch REAL,
  yaw REAL,
  roll REAL,
  jaw_open REAL,
  smile REAL,
  yaw_bin INTEGER,
  pitch_bin INTEGER,
  duplicate_of TEXT,
  status TEXT NOT NULL,
  measured_at TEXT,
  PRIMARY KEY (slug, relative_path)
);
"""

NODE_REFS = (
    (
        "CumPlate",
        "ComfyUI-CumPlate",
        "atlas/cum",
        "Load one measured still and its denoise. Pick 0 is the strongest plate, which is the heavy deposit.",
        "docs/comfyui/pov/workflows/kira_cumplate_pick0.api.json",
        "D:\\.000_AI\\ComfyUI-Art\\custom_nodes\\ComfyUI-CumPlate\\nodes.py. Strand and pool score 6, so denoise is 0.35. Smear scores 4, so denoise is 0.45. Pick 0 is the diagnostic, not the plate to use on every frame.",
    ),
    (
        "FaceLockHold",
        "ComfyUI-FaceLock",
        "face lock",
        "Read the angle the sampler already drew. Paste a keeper only inside the yaw and pitch gap.",
        "docs/comfyui/pov/workflows/kira_face_lock_score.api.json",
        "D:\\.000_AI\\ComfyUI-Art\\custom_nodes\\ComfyUI-FaceLock\\nodes.py. mode=score never pastes. On a facial plate, hold strength is 0.35, not the default 0.65.",
    ),
    (
        "LoadImage",
        "core",
        "image",
        "Bring one filed plate into the graph after it has been copied into the Comfy input folder.",
        "docs/comfyui/pov/workflows/kira_facial_hold.api.json",
        "Same upload path as queue_trinity_face_lock.py. The plate path in the POV database is the source file.",
    ),
    (
        "SaveImage",
        "core",
        "image",
        "Write the scored or held frame.",
        "docs/comfyui/pov/workflows/kira_face_lock_score.api.json",
        "Prefix kira_queen/pov so a test run stays out of the story folders.",
    ),
)


def db_path(slug: str) -> Path:
    return ATLAS / slug / "metadata" / "derived" / "databases" / "pov" / "pov_library.sqlite"


def tags_dir(slug: str) -> Path:
    return ATLAS / slug / "metadata" / "derived" / "lane_tags"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _load_jsonl(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _bin(value: float, step: float) -> int:
    return int(round(value / step) * step)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _resolve(slug: str, relative: str) -> Path | None:
    root = ATLAS / slug / "media" / "images"
    direct = root / Path(relative)
    if direct.is_file():
        return direct
    name = Path(relative).name
    hits = [path for path in root.rglob(name) if path.suffix.lower() in IMAGE_EXT]
    return sorted(hits)[0] if hits else None


def face_bins(slug: str) -> list[dict]:
    rows = [
        row
        for row in _load_jsonl(tags_dir(slug) / "face_portrait.jsonl")
        if row.get("folder") == "Face/Face_Lock" and row.get("faces") == 1 and (row.get("area") or 0) >= 0.06
        and row.get("yaw") is not None and row.get("pitch") is not None
    ]
    grouped: dict[tuple[int, int], list[dict]] = {}
    for row in rows:
        key = (_bin(float(row["yaw"]), 18), _bin(float(row["pitch"]), 15))
        grouped.setdefault(key, []).append(row)
    chosen = []
    for key, group in sorted(grouped.items()):
        best = max(group, key=lambda item: item.get("det") or 0)
        chosen.append(
            {
                "yaw_bin": key[0],
                "pitch_bin": key[1],
                "file": best["file"],
                "yaw": best["yaw"],
                "pitch": best["pitch"],
                "area": round(float(best["area"]), 4),
                "det": round(float(best["det"]), 3),
                "jaw_open": best.get("jaw_open"),
                "smile": best.get("smile"),
                "alts": len(group) - 1,
            }
        )
    return chosen


def plate_sources(slug: str) -> list[dict]:
    rows = []
    for row in _load_jsonl(tags_dir(slug) / "cum_metrics.jsonl"):
        if row.get("readable") != "yes":
            continue
        if row.get("place") not in PLATE_PLACES or row.get("shape") not in PLATE_SHAPES:
            continue
        relative = row.get("relative_path") or ""
        if not relative:
            continue
        rows.append(row)
    return rows


def measure_plates(slug: str) -> list[dict]:
    from mediapipe.tasks import python as mp_python
    from mediapipe.tasks.python import vision as mp_vision

    from face_taxonomy_analyzer import FACE_MODEL, get_insightface_app
    from profile_lane_parse import _portrait_measure

    app = get_insightface_app()
    detector = mp_vision.FaceLandmarker.create_from_options(
        mp_vision.FaceLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_path=str(FACE_MODEL)),
            num_faces=1,
            min_face_detection_confidence=0.35,
            output_face_blendshapes=True,
        )
    )
    measured = []
    seen_hash: dict[str, str] = {}
    when = _now()
    for row in plate_sources(slug):
        relative = row["relative_path"]
        path = _resolve(slug, relative)
        item = {
            "relative_path": relative,
            "file": Path(relative).name,
            "resolved_path": "" if path is None else str(path),
            "sha256": None,
            "shape": row.get("shape"),
            "place": row.get("place"),
            "prior_act": row.get("prior_act"),
            "note": row.get("note"),
            "faces": None,
            "area": None,
            "det": None,
            "pitch": None,
            "yaw": None,
            "roll": None,
            "jaw_open": None,
            "smile": None,
            "yaw_bin": None,
            "pitch_bin": None,
            "duplicate_of": None,
            "status": "missing",
            "measured_at": when,
        }
        if path is not None:
            item["sha256"] = _sha256(path)
            earlier = seen_hash.get(item["sha256"])
            if earlier:
                item["duplicate_of"] = earlier
                item["status"] = "duplicate"
            else:
                seen_hash[item["sha256"]] = relative
                pose = _portrait_measure(app, detector, path)
                item.update(
                    {
                        "faces": pose.get("faces"),
                        "area": pose.get("area"),
                        "det": pose.get("det"),
                        "pitch": pose.get("pitch"),
                        "yaw": pose.get("yaw"),
                        "roll": pose.get("roll"),
                        "jaw_open": pose.get("jaw_open"),
                        "smile": pose.get("smile"),
                    }
                )
                if pose.get("yaw") is None or pose.get("pitch") is None:
                    item["status"] = "no_pose"
                else:
                    item["yaw_bin"] = _bin(float(pose["yaw"]), 18)
                    item["pitch_bin"] = _bin(float(pose["pitch"]), 15)
                    item["status"] = "measured"
        measured.append(item)
        print(
            f"{item['status']} {item['shape']} {item['place']} yaw={item['yaw']} pitch={item['pitch']} {item['file']}",
            flush=True,
        )
    return measured


def write_db(slug: str, bins: list[dict], plates: list[dict], log_detail: str) -> Path:
    path = db_path(slug)
    path.parent.mkdir(parents=True, exist_ok=True)
    when = _now()
    con = sqlite3.connect(path)
    try:
        con.executescript(SCHEMA)
        con.execute("DELETE FROM face_bin WHERE slug=?", (slug,))
        con.execute("DELETE FROM plate WHERE slug=?", (slug,))
        con.execute("DELETE FROM node_ref")
        con.executemany(
            """
            INSERT INTO face_bin (
              slug, yaw_bin, pitch_bin, file, yaw, pitch, area, det, jaw_open, smile, alts
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    slug,
                    row["yaw_bin"],
                    row["pitch_bin"],
                    row["file"],
                    row["yaw"],
                    row["pitch"],
                    row["area"],
                    row["det"],
                    row["jaw_open"],
                    row["smile"],
                    row["alts"],
                )
                for row in bins
            ],
        )
        con.executemany(
            """
            INSERT INTO plate (
              slug, relative_path, file, resolved_path, sha256, shape, place, prior_act, note,
              faces, area, det, pitch, yaw, roll, jaw_open, smile, yaw_bin, pitch_bin,
              duplicate_of, status, measured_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    slug,
                    row["relative_path"],
                    row["file"],
                    row["resolved_path"],
                    row["sha256"],
                    row["shape"],
                    row["place"],
                    row["prior_act"],
                    row["note"],
                    row["faces"],
                    row["area"],
                    row["det"],
                    row["pitch"],
                    row["yaw"],
                    row["roll"],
                    row["jaw_open"],
                    row["smile"],
                    row["yaw_bin"],
                    row["pitch_bin"],
                    row["duplicate_of"],
                    row["status"],
                    row["measured_at"],
                )
                for row in plates
            ],
        )
        con.executemany(
            """
            INSERT INTO node_ref (class_type, pack, category, role, workflow, notes)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            NODE_REFS,
        )
        con.execute(
            "INSERT INTO process_log (slug, step, detail, logged_at) VALUES (?, ?, ?, ?)",
            (slug, "measure_facial_plates", log_detail, when),
        )
        con.commit()
    finally:
        con.close()
    return path


def write_json_view(slug: str, bins: list[dict], plates: list[dict], database: Path) -> Path:
    active = [row for row in plates if row["status"] != "duplicate"]
    view = {
        "slug": slug,
        "database": str(database),
        "source": "lane_review tags plus a buffalo_l pose pass on the facial plates",
        "counts": {
            "face_bins": len(bins),
            "facial_plates": len(active),
            "duplicates": sum(1 for row in plates if row["status"] == "duplicate"),
            "measured": sum(1 for row in plates if row["status"] == "measured"),
        },
        "face_bins": bins,
        "facial_plates": [
            {
                "shape": row["shape"],
                "place": row["place"],
                "relative_path": row["relative_path"],
                "yaw": row["yaw"],
                "pitch": row["pitch"],
                "roll": row["roll"],
                "area": None if row["area"] is None else round(float(row["area"]), 4),
                "yaw_bin": row["yaw_bin"],
                "pitch_bin": row["pitch_bin"],
                "status": row["status"],
                "duplicate_of": row["duplicate_of"],
                "note": row["note"],
            }
            for row in plates
        ],
    }
    dest = tags_dir(slug) / "pov_library.json"
    dest.write_text(json.dumps(view, indent=2), encoding="utf-8")
    return dest


def write_log(slug: str, database: Path, plates: list[dict]) -> Path:
    STUDIO_POV.mkdir(parents=True, exist_ok=True)
    log_dir = STUDIO_POV / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    day = datetime.now().strftime("%Y-%m-%d")
    dest = log_dir / f"{day}-{slug}-pose.md"
    lines = [
        f"# {slug} facial plate pose",
        "",
        f"Database: `{database}`",
        "",
        "Measure is `profile_lane_parse._portrait_measure`: InsightFace buffalo_l pose on the full frame, then MediaPipe jaw and smile on the face crop. The gallery `current.db` was not updated.",
        "",
        "| shape | place | yaw | pitch | area | file | status |",
        "| --- | --- | ---: | ---: | ---: | --- | --- |",
    ]
    for row in plates:
        area = "" if row["area"] is None else f"{float(row['area']):.3f}"
        yaw = "" if row["yaw"] is None else row["yaw"]
        pitch = "" if row["pitch"] is None else row["pitch"]
        lines.append(
            f"| {row['shape']} | {row['place']} | {yaw} | {pitch} | {area} | `{row['file']}` | {row['status']} |"
        )
    lines.extend(
        [
            "",
            "Nodes cited by `node_ref` in that database:",
            "",
            "- `CumPlate` in `ComfyUI-CumPlate`. Example: `docs/comfyui/pov/workflows/kira_facial_hold.api.json`.",
            "- `FaceLockHold` in `ComfyUI-FaceLock`. Example: `docs/comfyui/pov/workflows/kira_face_lock_score.api.json`.",
            "- `LoadImage` and `SaveImage` are core. The score graph is the one to run first. It does not paste.",
            "",
        ]
    )
    dest.write_text("\n".join(lines), encoding="utf-8")
    return dest


def build(slug: str) -> dict:
    bins = face_bins(slug)
    plates = measure_plates(slug)
    measured = sum(1 for row in plates if row["status"] == "measured")
    duplicates = sum(1 for row in plates if row["status"] == "duplicate")
    detail = f"plates={len(plates)} measured={measured} duplicates={duplicates} face_bins={len(bins)}"
    database = write_db(slug, bins, plates, detail)
    view = write_json_view(slug, bins, plates, database)
    log = write_log(slug, database, plates)
    return {"database": str(database), "view": str(view), "log": str(log), "detail": detail}


if __name__ == "__main__":
    import sys

    print(json.dumps(build(sys.argv[1] if len(sys.argv) > 1 else "kira_queen"), indent=2))
