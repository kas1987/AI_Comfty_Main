"""Validate VLM lane tags, then place each image in one folder.

The VLM writes one JSON object per image and votes every analysis. It does not
choose a folder. This script runs after that. It checks the object against
lane_tag_schema.json. Act is the folder when a penis, semen, or partner is
visible, when an act is ready, or when no measurement lane is ready. Otherwise
Face wins whenever face is ready. Otherwise Ptosis covers frame or
ptosis, including a vaginal vote. A standalone vulva view and a creampie
live in Act/Vaginal. Penetration stays in Act/Sex. It does not
call the VLM, delete files, or edit the Character Profile.

JSONL line:
    {"schema_version":"1.0.0","relative_path":"stages/10_dup_clean/name.jpg","tag":{...}}

    python scripts/profile_lane_parse.py --self-check
    python scripts/profile_lane_parse.py --prompt
    python scripts/profile_lane_parse.py --slug whitney_westgate --jsonl PATH
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

_PIPELINE = Path(__file__).resolve().parents[1]
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))

from comfyui_harness.atlas_profile_paths import metadata_root  # noqa: E402

SCHEMA_PATH = Path(__file__).resolve().parent / "lane_tag_schema.json"
CROSSWALK_PATH = Path(__file__).resolve().parents[1] / ".01_Taxonomy" / "contracts" / "image_act_crosswalk_v2.json"
ACT_FOLDERS = ("Blowjob", "Cumshot", "Sex", "Other")
CUMSHOT_ACTS = {
    "ejaculation_on_face",
    "oral_ingestion_semen",
    "semen_exchange_oral",
}
VAGINAL_VIEW_ACTS = {"visible_internal_ejaculation"}
BLOWJOB_ACTS = {"oral_penetration_penis", "hand_stimulation"}
KIND_ACTS = {
    "oral": {"oral_penetration_penis", "cunnilingus", "oral_ingestion_semen", "semen_exchange_oral"},
    "vaginal": {"double_vaginal_penetration", "triple_vaginal_penetration", "visible_internal_ejaculation"},
    "anal": {
        "anal_penetration",
        "anal_toy_penetration",
        "ass_to_mouth_contact",
        "double_anal_penetration",
        "triple_anal_penetration",
    },
    "hand": {"hand_stimulation", "fisting", "foot_stimulation", "solo_masturbation"},
}


def act_bucket(lane: dict, sdxl: dict | None) -> str:
    """Named act subfolder. A frame with no caption stays Other. Lane kind does not choose the folder."""
    del lane
    act = (sdxl or {}).get("visual_act") or ""
    if act in VAGINAL_VIEW_ACTS:
        return "Vaginal"
    if act in CUMSHOT_ACTS:
        return "Cumshot"
    if act in BLOWJOB_ACTS:
        return "Blowjob"
    if act and act != "none":
        return "Sex"
    return "Other"


FACE_LOCK_MIN_AREA = 0.06
FACE_LOCK_MIN_DET = 0.7
# Head pose is pitch, yaw, roll in degrees. The likeness plate itself sits near
# 15 to 20 degrees of yaw and negative pitch, so a tighter turn band would drop it.
# Positive pitch is the camera below her face. The from-below plate sits at +23.
PORTRAIT_MAX_YAW = 28.0
PORTRAIT_MAX_ROLL = 35.0
PORTRAIT_MAX_PITCH = 12.0
PORTRAIT_MAX_JAW = 0.25
PORTRAIT_MAX_SMILE = 0.45


def face_lock_gate(measure: dict, lane: dict | None) -> tuple[str, str]:
    """Pass only a single sharp open face. Anything else leaves Face for Ptosis."""
    partner = (lane or {}).get("partner")
    eyes = ((lane or {}).get("face") or {}).get("eyes")
    if partner == "visible":
        return "fail", "partner in frame"
    if eyes == "closed":
        return "fail", "eyes closed"
    faces = int(measure.get("faces") or 0)
    area = float(measure.get("area") or 0)
    det = float(measure.get("det") or 0)
    if faces != 1 or area < FACE_LOCK_MIN_AREA or det < FACE_LOCK_MIN_DET:
        return "fail", "face too small or not single"
    return "pass", "insightface agrees"


def _abs_roll(roll: float) -> float:
    """Fold roll into 0–180. A head on its side and an upside-down frame both count."""
    return abs(((float(roll) + 180.0) % 360.0) - 180.0)


def portrait_decision(measure: dict, lane: dict | None) -> tuple[str, str]:
    """Face_Lock keeps a still for face-metadata. Face_Other stays in Face and stays out of that average."""
    reasons: list[str] = []
    status, reason = face_lock_gate(measure, lane)
    if status != "pass":
        reasons.append(reason)
    yaw = measure.get("yaw")
    roll = measure.get("roll")
    pitch = measure.get("pitch")
    if yaw is None or abs(float(yaw)) > PORTRAIT_MAX_YAW:
        reasons.append("head turned")
    if roll is None or _abs_roll(float(roll)) > PORTRAIT_MAX_ROLL:
        reasons.append("head rolled")
    if pitch is None or float(pitch) > PORTRAIT_MAX_PITCH:
        reasons.append("camera below")
    jaw = measure.get("jaw_open")
    if jaw is None:
        reasons.append("expression unread")
    elif float(jaw) > PORTRAIT_MAX_JAW:
        reasons.append("mouth open")
    smile = measure.get("smile")
    if smile is not None and float(smile) > PORTRAIT_MAX_SMILE:
        reasons.append("smile")
    if reasons:
        return "other", ", ".join(reasons)
    return "lock", "neutral portrait"


def review_folder(lane: dict, sdxl: dict | None) -> str:
    """One review folder. Creampie and a standalone vulva view live in Act/Vaginal. Penetration stays in Sex."""
    act = (sdxl or {}).get("visual_act") or ""
    if act and act != "none":
        return f"Act/{act_bucket(lane, sdxl)}"
    home = measurement_home(lane, sdxl)
    if home == "Vaginal":
        return "Act/Vaginal"
    if home:
        return home
    return "Act/Other"


def measurement_home(lane: dict, sdxl: dict | None) -> str | None:
    """Send a captioned non-act back to Face, Ptosis, or Vaginal. A partner or named act stays in Act."""
    act = (sdxl or {}).get("visual_act") or ""
    if act and act != "none":
        return None
    folder = extract(lane)["folder"]
    if folder == "Act":
        return None
    return folder
ANALYSES = ("face", "frame", "ptosis", "vaginal", "act")
VLM_MODEL = "qwen3-vl-8b-nsfw-caption-v4.5"
VLM_API = "http://127.0.0.1:1234/v1/chat/completions"
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}

PARSE_SQL = """
CREATE TABLE IF NOT EXISTS lane_parse (
  relative_path TEXT PRIMARY KEY,
  schema_version TEXT NOT NULL,
  analyses TEXT NOT NULL,
  blockers TEXT NOT NULL,
  ready TEXT NOT NULL,
  held TEXT NOT NULL,
  folder TEXT NOT NULL,
  tag_json TEXT NOT NULL,
  parsed_at TEXT NOT NULL
);
"""


def load_schema(path: Path = SCHEMA_PATH) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _enum(spec: dict) -> set[str]:
    return set(spec["enum"])


def validate_tag(tag: dict, schema: dict | None = None) -> None:
    """Raise ValueError when the VLM object misses a key or leaves the enums."""
    document = schema or load_schema()
    spec = document["tag"]
    if not isinstance(tag, dict):
        raise ValueError("tag must be an object")
    extra = set(tag) - set(spec["required"])
    missing = [key for key in spec["required"] if key not in tag]
    if missing or extra:
        raise ValueError(f"tag keys missing={missing} extra={sorted(extra)}")
    properties = spec["properties"]
    for name, field in properties.items():
        value = tag[name]
        if "enum" in field:
            if value not in _enum(field):
                raise ValueError(f"{name} must be one of {sorted(_enum(field))}")
            continue
        allowed = set(field["required"])
        if not isinstance(value, dict) or set(value) != allowed:
            raise ValueError(f"{name} must contain {sorted(allowed)}")
        for key, child in field["properties"].items():
            if value[key] not in _enum(child):
                raise ValueError(f"{name}.{key} must be one of {sorted(_enum(child))}")


def _blocked(tag: dict, schema: dict) -> list[str]:
    return [name for name in schema["parse"]["blockers"] if tag[name] == "visible"]


def _matches(value: str, expected: str | list[str]) -> bool:
    if isinstance(expected, list):
        return value in expected
    return value == expected


def extract(tag: dict, schema: dict | None = None) -> dict[str, list[str]]:
    """Split one VLM object into voted analyses, blockers, ready lanes, and holds."""
    document = schema or load_schema()
    validate_tag(tag, document)
    blockers = _blocked(tag, document)
    blocker_set = set(blockers)
    analyses: list[str] = []
    ready: list[str] = []
    held: list[str] = []
    rules = document["parse"]["ready"]
    for name in ANALYSES:
        group = tag[name]
        if group["usable"] != "yes":
            continue
        analyses.append(name)
        rule = rules[name]
        reasons: list[str] = []
        for key, expected in rule.items():
            if key == "blockers":
                if expected == "none" and blocker_set:
                    reasons.extend(f"{name}:{item}" for item in blockers)
                continue
            if key == "kind_not":
                if group["kind"] == expected:
                    reasons.append(f"{name}:kind")
                continue
            if not _matches(group[key], expected):
                reasons.append(f"{name}:{key}")
        if reasons:
            held.extend(reasons)
        else:
            ready.append(name)
    return {
        "analyses": analyses,
        "blockers": blockers,
        "ready": ready,
        "held": held,
        "folder": _folder(ready, blockers, document),
    }


def _folder(ready: list[str], blockers: list[str], schema: dict) -> str:
    """Four buckets. Act wins. Then Face, then Ptosis, then Vaginal."""
    rule = schema["parse"]["folder"]
    if blockers or "act" in ready:
        return rule["default"]
    if "face" in ready:
        return rule["face"]
    if "frame" in ready or "ptosis" in ready:
        return rule["frame_ptosis"]
    if "vaginal" in ready:
        return rule["vaginal"]
    return rule["default"]


def visual_act_ids() -> list[str]:
    acts = json.loads(CROSSWALK_PATH.read_text(encoding="utf-8"))["visual_acts"]
    return ["none", *sorted(acts)]


def pass_schema(schema: dict | None = None) -> dict:
    document = json.loads(json.dumps(schema or load_schema()))
    document["sdxl_tag"]["properties"]["visual_act"]["enum"] = visual_act_ids()
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["lane_tag", "sdxl_tag"],
        "properties": {
            "lane_tag": document["tag"],
            "sdxl_tag": document["sdxl_tag"],
        },
    }


def validate_sdxl(tag: dict, act_ids: list[str] | None = None) -> None:
    spec = load_schema()["sdxl_tag"]
    allowed = set(act_ids or visual_act_ids())
    if not isinstance(tag, dict) or set(tag) != set(spec["required"]):
        raise ValueError("sdxl_tag keys do not match the schema")
    if tag["visual_act"] not in allowed:
        raise ValueError("sdxl_tag.visual_act is outside the crosswalk")
    for key, child in spec["properties"].items():
        if key == "visual_act":
            continue
        if tag[key] not in _enum(child):
            raise ValueError(f"sdxl_tag.{key} must be one of {sorted(_enum(child))}")


def confidence_checks(lane: dict, sdxl: dict, caption: str) -> list[str]:
    """Named pass or fail. These compare fields. They are not a single score."""
    checks: list[str] = []

    def mark(name: str, ok: bool) -> None:
        checks.append(f"{name}:{'pass' if ok else 'fail'}")

    mark("penis", lane["penis"] == sdxl["penis"])
    mark("semen", lane["semen"] == sdxl["semen"])
    mark("partner", lane["partner"] == sdxl["partner"])
    kind = lane["act"]["kind"]
    act = sdxl["visual_act"]
    if kind == "none":
        act_ok = act == "none"
    elif kind == "other":
        act_ok = act != "none"
    else:
        act_ok = act in KIND_ACTS[kind]
    mark("act", act_ok)
    text = caption.lower()
    mark("caption", "1girl" in text and bool(caption.strip()))
    if lane["penis"] == "visible":
        mark("caption_penis", "penis" in text)
    if lane["partner"] == "visible":
        mark("caption_partner", "1boy" in text)
    return checks


def prompt_text(schema: dict | None = None) -> str:
    document = schema or load_schema()
    return (
        "Look at this one adult image. Return only a JSON object with a vote for every analysis. "
        "Fill face, frame, ptosis, vaginal, and act, plus penis, semen, and partner. "
        "Use only the enums in this schema. Vote every analysis. Do not choose a folder. "
        "usable is yes only when that analysis can be read from this frame. "
        "penis, semen, and partner are visible or not_visible. Do not describe the picture in prose.\n"
        + json.dumps(document["tag"], indent=2)
    )


def compose_caption(trigger: str, sdxl: dict) -> str:
    """Build the .txt from the SDXL object and the Micro tags. Skip enum leftovers such as other."""
    crosswalk = json.loads(CROSSWALK_PATH.read_text(encoding="utf-8"))["visual_acts"]
    parts = [trigger, "1girl"]
    if sdxl["partner"] == "visible":
        parts.append("1boy")
    parts.extend(crosswalk.get(sdxl["visual_act"], {}).get("micro_tags") or [])
    for key in ("shot", "view", "clothing", "setting"):
        value = sdxl[key]
        if value and value != "other":
            parts.append(value)
    return ", ".join(parts)


def pass_prompt(trigger: str) -> str:
    spec = pass_schema()
    return (
        "Look at this one adult image. Return only one JSON object with lane_tag and sdxl_tag. "
        "lane_tag votes every analysis. sdxl_tag.visual_act is one id from the enum, or none. "
        "Do not choose a folder. Do not write a caption.\n"
        + json.dumps(spec, indent=2)
    )


def parse_jsonl(path: Path, schema: dict | None = None) -> list[dict]:
    document = schema or load_schema()
    version = document["schema_version"]
    rows = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        item = json.loads(line)
        if item.get("schema_version") != version:
            raise ValueError(f"line {line_number} schema_version must be {version}")
        relative = str(item.get("relative_path") or "").strip()
        if not relative:
            raise ValueError(f"line {line_number} needs relative_path")
        parsed = extract(item["tag"], document)
        rows.append({"relative_path": relative, "schema_version": version, "tag": item["tag"], **parsed})
    return rows


def db_path(slug: str) -> Path:
    return metadata_root(slug) / "derived" / "databases" / "galleries" / "current.db"


def write_parse(slug: str, rows: list[dict]) -> dict:
    path = db_path(slug)
    if not path.is_file():
        raise FileNotFoundError(path)
    now = datetime.now(timezone.utc).isoformat()
    con = sqlite3.connect(path)
    try:
        con.executescript(PARSE_SQL)
        con.executemany(
            """
            INSERT INTO lane_parse (
              relative_path, schema_version, analyses, blockers, ready, held, folder, tag_json, parsed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(relative_path) DO UPDATE SET
              schema_version=excluded.schema_version,
              analyses=excluded.analyses,
              blockers=excluded.blockers,
              ready=excluded.ready,
              held=excluded.held,
              folder=excluded.folder,
              tag_json=excluded.tag_json,
              parsed_at=excluded.parsed_at
            """,
            [
                (
                    row["relative_path"],
                    row["schema_version"],
                    ",".join(row["analyses"]),
                    ",".join(row["blockers"]),
                    ",".join(row["ready"]),
                    ",".join(row["held"]),
                    row["folder"],
                    json.dumps(row["tag"], separators=(",", ":")),
                    now,
                )
                for row in rows
            ],
        )
        con.commit()
    finally:
        con.close()
    return {"db": str(path), "parsed": len(rows)}


def _self_check() -> dict:
    schema = load_schema()
    oral = {
        "face": {"usable": "yes", "count": "1", "eyes": "open"},
        "frame": {"usable": "no", "span": "face"},
        "ptosis": {"usable": "no", "support": "not_visible", "pose": "not_visible"},
        "vaginal": {"usable": "no", "visible": "no"},
        "act": {"usable": "yes", "kind": "oral"},
        "penis": "visible",
        "semen": "not_visible",
        "partner": "visible",
    }
    crop = {
        "face": {"usable": "no", "count": "0", "eyes": "not_visible"},
        "frame": {"usable": "no", "span": "genital_crop"},
        "ptosis": {"usable": "no", "support": "not_visible", "pose": "not_visible"},
        "vaginal": {"usable": "yes", "visible": "yes"},
        "act": {"usable": "no", "kind": "none"},
        "penis": "not_visible",
        "semen": "not_visible",
        "partner": "not_visible",
    }
    hang = {
        "face": {"usable": "no", "count": "1", "eyes": "open"},
        "frame": {"usable": "yes", "span": "torso"},
        "ptosis": {"usable": "yes", "support": "free", "pose": "upright"},
        "vaginal": {"usable": "no", "visible": "no"},
        "act": {"usable": "no", "kind": "none"},
        "penis": "not_visible",
        "semen": "not_visible",
        "partner": "not_visible",
    }
    bra = dict(hang)
    bra["ptosis"] = {"usable": "yes", "support": "bra", "pose": "upright"}
    face = dict(crop)
    face["face"] = {"usable": "yes", "count": "1", "eyes": "open"}
    face["frame"] = {"usable": "no", "span": "face"}
    face["vaginal"] = {"usable": "no", "visible": "no"}
    semen = dict(face)
    semen["semen"] = "visible"
    blank = dict(crop)
    blank["vaginal"] = {"usable": "no", "visible": "no"}
    combo = dict(face)
    combo["frame"] = {"usable": "yes", "span": "torso"}
    combo["ptosis"] = {"usable": "yes", "support": "free", "pose": "upright"}
    combo["vaginal"] = {"usable": "yes", "visible": "yes"}
    oral_out = extract(oral, schema)
    crop_out = extract(crop, schema)
    hang_out = extract(hang, schema)
    bra_out = extract(bra, schema)
    face_out = extract(face, schema)
    semen_out = extract(semen, schema)
    blank_out = extract(blank, schema)
    combo_out = extract(combo, schema)
    expected = {
        "oral": "Act",
        "crop": "Vaginal",
        "hang": "Ptosis",
        "bra": "Ptosis",
        "face": "Face",
        "semen": "Act",
        "blank": "Act",
        "combo": "Face",
    }
    actual = {
        "oral": oral_out["folder"],
        "crop": crop_out["folder"],
        "hang": hang_out["folder"],
        "bra": bra_out["folder"],
        "face": face_out["folder"],
        "semen": semen_out["folder"],
        "blank": blank_out["folder"],
        "combo": combo_out["folder"],
    }
    if actual != expected:
        raise SystemExit(json.dumps({"expected": expected, "actual": actual}, indent=2))
    oral_checks = confidence_checks(
        oral,
        {
            "visual_act": "oral_penetration_penis",
            "shot": "close-up",
            "view": "looking at viewer",
            "clothing": "nude",
            "setting": "indoor",
            "partner": "visible",
            "penis": "visible",
            "semen": "not_visible",
        },
        "whitney westgate, 1girl, close-up, looking at viewer, oral, penis, 1boy, indoor",
    )
    if "act:pass" not in oral_checks or "penis:pass" not in oral_checks or "caption_penis:pass" not in oral_checks:
        raise SystemExit(json.dumps(oral_checks))
    buckets = {
        "blowjob": act_bucket(oral, {"visual_act": "oral_penetration_penis"}),
        "hand": act_bucket(oral, {"visual_act": "hand_stimulation"}),
        "cum": act_bucket(oral, {"visual_act": "oral_ingestion_semen"}),
        "sex": act_bucket(oral, {"visual_act": "cunnilingus"}),
        "other": act_bucket(blank, None),
        "oral_without_caption": act_bucket(oral, None),
    }
    if buckets != {
        "blowjob": "Blowjob",
        "hand": "Blowjob",
        "cum": "Cumshot",
        "sex": "Sex",
        "other": "Other",
        "oral_without_caption": "Other",
    }:
        raise SystemExit(json.dumps(buckets))
    homes = {
        "nude": measurement_home(combo, {"visual_act": "none"}),
        "partner": measurement_home(oral, {"visual_act": "none"}),
        "named": measurement_home(combo, {"visual_act": "oral_penetration_penis"}),
    }
    if homes != {"nude": "Face", "partner": None, "named": None}:
        raise SystemExit(json.dumps(homes))
    placed = {
        "nude": review_folder(combo, {"visual_act": "none"}),
        "blowjob": review_folder(oral, {"visual_act": "oral_penetration_penis"}),
        "partner": review_folder(oral, {"visual_act": "none"}),
        "hang": review_folder(hang, {"visual_act": "none"}),
        "vaginal": review_folder(crop, {"visual_act": "none"}),
        "creampie": review_folder(crop, {"visual_act": "visible_internal_ejaculation"}),
    }
    if placed != {
        "nude": "Face",
        "blowjob": "Act/Blowjob",
        "partner": "Act/Other",
        "hang": "Ptosis",
        "vaginal": "Act/Vaginal",
        "creampie": "Act/Vaginal",
    }:
        raise SystemExit(json.dumps(placed))
    gate = face_lock_gate({"faces": 1, "area": 0.2, "det": 0.9}, combo)
    small = face_lock_gate({"faces": 1, "area": 0.03, "det": 0.9}, combo)
    if gate != ("pass", "insightface agrees") or small[0] != "fail":
        raise SystemExit(json.dumps({"gate": gate, "small": small}))
    level = portrait_decision(
        {"faces": 1, "area": 0.2, "det": 0.9, "pitch": -18.2, "yaw": -15.4, "roll": -21.1, "jaw_open": 0.1, "smile": 0.37},
        combo,
    )
    smile = portrait_decision(
        {"faces": 1, "area": 0.16, "det": 0.8, "pitch": -11.5, "yaw": -15.0, "roll": -21.0, "jaw_open": 0.05, "smile": 0.59},
        combo,
    )
    below = portrait_decision(
        {"faces": 1, "area": 0.09, "det": 0.83, "pitch": 22.9, "yaw": 0.1, "roll": -7.7, "jaw_open": 0.12, "smile": 0.06},
        combo,
    )
    if level != ("lock", "neutral portrait") or smile != ("other", "smile") or below != ("other", "camera below"):
        raise SystemExit(json.dumps({"level": level, "smile": smile, "below": below}))
    try:
        validate_tag({"face": oral["face"]}, schema)
    except ValueError:
        return {"self_check": "ok", "cases": actual}
    raise SystemExit("incomplete tag was accepted")


def _filename_index(slug: str) -> dict[str, str]:
    """Map a filename to its parent row.

    A second name for the same still (a review link, an archive copy) must not
    win. The dup-clean path is the database key the rest of the pass stores.
    """
    con = sqlite3.connect(db_path(slug))
    try:
        rows = list(con.execute("SELECT filename, relative_path FROM image"))
    finally:
        con.close()
    index: dict[str, str] = {}
    for name, relative in rows:
        current = index.get(name)
        if current is None or (
            relative.startswith("stages/10_dup_clean/")
            and not current.startswith("stages/10_dup_clean/")
        ):
            index[name] = relative
    return index


def _parsed_paths(slug: str) -> set[str]:
    path = db_path(slug)
    con = sqlite3.connect(path)
    try:
        tables = {row[0] for row in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "lane_parse" not in tables:
            return set()
        return {row[0] for row in con.execute("SELECT relative_path FROM lane_parse")}
    finally:
        con.close()


def _vlm_tag(image: Path, prompt: str, schema: dict) -> dict:
    from comfyui_harness.vision_extract import _chat_image, _strip_fences

    attempts = ({"response_schema": schema["tag"]}, {"response_schema": None})
    last_error: Exception | None = None
    for attempt in attempts:
        try:
            text = _chat_image(
                image,
                prompt,
                model=VLM_MODEL,
                api=VLM_API,
                timeout=180,
                max_tokens=500,
                temperature=0,
                response_schema=attempt["response_schema"],
            )
            tag = json.loads(_strip_fences(text))
            validate_tag(tag, schema)
            return tag
        except (RuntimeError, json.JSONDecodeError, ValueError, KeyError) as exc:
            last_error = exc
    raise RuntimeError(str(last_error))


def _ensure_pass_columns(con: sqlite3.Connection) -> None:
    con.executescript(PARSE_SQL)
    have = {row[1] for row in con.execute("PRAGMA table_info(lane_parse)")}
    for name in ("sdxl_json", "caption", "confidence"):
        if name not in have:
            con.execute(f"ALTER TABLE lane_parse ADD COLUMN {name} TEXT NOT NULL DEFAULT ''")


def _store_pass(slug: str, row: dict) -> None:
    write_parse(slug, [row])
    con = sqlite3.connect(db_path(slug))
    try:
        _ensure_pass_columns(con)
        con.execute(
            """
            UPDATE lane_parse
            SET sdxl_json=?, caption=?, confidence=?
            WHERE relative_path=?
            """,
            (
                json.dumps(row["sdxl_tag"], separators=(",", ":")),
                row["caption"],
                ",".join(row["confidence"]),
                row["relative_path"],
            ),
        )
        con.commit()
    finally:
        con.close()


def _vlm_pass(image: Path, prompt: str, schema: dict) -> dict:
    from comfyui_harness.vision_extract import _chat_image, _strip_fences

    spec = pass_schema(schema)
    attempts = ({"response_schema": spec}, {"response_schema": None})
    last_error: Exception | None = None
    for attempt in attempts:
        try:
            text = _chat_image(
                image,
                prompt,
                model=VLM_MODEL,
                api=VLM_API,
                timeout=180,
                max_tokens=700,
                temperature=0,
                response_schema=attempt["response_schema"],
            )
            payload = json.loads(_strip_fences(text))
            validate_tag(payload["lane_tag"], schema)
            validate_sdxl(payload["sdxl_tag"])
            return payload
        except (RuntimeError, json.JSONDecodeError, ValueError, KeyError, TypeError) as exc:
            last_error = exc
    raise RuntimeError(str(last_error))


def tag_act_sample(slug: str, act_dir: Path, limit: int) -> dict:
    """One VLM response per Act still: caption .txt, lane parse, and SDXL confidence."""
    schema = load_schema()
    trigger = slug.replace("_", " ")
    prompt = pass_prompt(trigger)
    index = _filename_index(slug)
    on_disk = {path.name: path for path in act_dir.glob("*") if path.suffix.lower() in IMAGE_EXT}
    con = sqlite3.connect(db_path(slug))
    try:
        ranked = [
            name
            for (name,) in con.execute(
                """
                SELECT i.filename
                FROM lane_parse p
                JOIN image i ON i.relative_path = p.relative_path
                WHERE p.folder = 'Act' AND p.tag_json LIKE '%"penis":"visible"%'
                ORDER BY i.filename
                """
            )
        ]
    finally:
        con.close()
    chosen = [on_disk[name] for name in ranked if name in on_disk][:limit]
    if len(chosen) < limit:
        have = {path.name for path in chosen}
        chosen.extend(path for name, path in sorted(on_disk.items()) if name not in have)
        chosen = chosen[:limit]
    images = chosen
    jsonl = metadata_root(slug) / "derived" / "lane_tags" / "vlm_pass.jsonl"
    jsonl.parent.mkdir(parents=True, exist_ok=True)
    results = []
    failed: list[dict[str, str]] = []
    for number, image in enumerate(images, start=1):
        if image.with_suffix(".txt").is_file():
            continue
        relative = index.get(image.name)
        if relative is None:
            failed.append({"file": image.name, "error": "no current.db row"})
            continue
        try:
            payload = _vlm_pass(image, prompt, schema)
            parsed = extract(payload["lane_tag"], schema)
            caption = compose_caption(trigger, payload["sdxl_tag"])
            checks = confidence_checks(payload["lane_tag"], payload["sdxl_tag"], caption)
        except (RuntimeError, OSError) as exc:
            failed.append({"file": image.name, "error": str(exc)})
            print(f"fail {image.name} {exc}", flush=True)
            continue
        image.with_suffix(".txt").write_text(caption + "\n", encoding="utf-8")
        row = {
            "relative_path": relative,
            "schema_version": schema["schema_version"],
            "tag": payload["lane_tag"],
            "sdxl_tag": payload["sdxl_tag"],
            "caption": caption,
            "confidence": checks,
            **parsed,
        }
        _store_pass(slug, row)
        with jsonl.open("a", encoding="utf-8") as handle:
            handle.write(
                json.dumps(
                    {
                        "schema_version": schema["schema_version"],
                        "relative_path": relative,
                        "model": VLM_MODEL,
                        "lane_tag": payload["lane_tag"],
                        "sdxl_tag": payload["sdxl_tag"],
                        "caption": caption,
                        "confidence": checks,
                        "folder": parsed["folder"],
                    }
                )
                + "\n"
            )
        results.append({"file": image.name, "folder": parsed["folder"], "confidence": checks, "caption": caption})
        print(f"{number}/{len(images)} {image.name} -> {parsed['folder']} {','.join(checks)}", flush=True)
    return {"tested": len(results), "failed": failed, "results": results}


def tag_review_tree(slug: str, source: Path) -> dict:
    """Tag every still under one review tree and move it into Face, Ptosis, Vaginal, or Act."""
    import shutil

    schema = load_schema()
    trigger = slug.replace("_", " ")
    prompt = pass_prompt(trigger)
    index = _filename_index(slug)
    review = source.parent
    images = sorted(path for path in source.rglob("*") if path.suffix.lower() in IMAGE_EXT)
    pending = [path for path in images if not path.with_suffix(".txt").is_file()]
    jsonl = metadata_root(slug) / "derived" / "lane_tags" / "vlm_pass.jsonl"
    jsonl.parent.mkdir(parents=True, exist_ok=True)
    counts: dict[str, int] = {}
    failed: list[dict[str, str]] = []
    print(f"pending {len(pending)} of {len(images)}", flush=True)
    for number, image in enumerate(pending, start=1):
        relative = index.get(image.name)
        if relative is None:
            failed.append({"file": image.name, "error": "no current.db row"})
            print(f"skip {image.name}", flush=True)
            continue
        try:
            payload = _vlm_pass(image, prompt, schema)
            parsed = extract(payload["lane_tag"], schema)
            caption = compose_caption(trigger, payload["sdxl_tag"])
            checks = confidence_checks(payload["lane_tag"], payload["sdxl_tag"], caption)
            folder = review_folder(payload["lane_tag"], payload["sdxl_tag"])
        except (RuntimeError, OSError) as exc:
            failed.append({"file": image.name, "error": str(exc)})
            print(f"fail {image.name} {exc}", flush=True)
            continue
        dest = review.joinpath(*folder.split("/"), image.name)
        same_home = dest.resolve() == image.resolve()
        if dest.exists() and not same_home:
            failed.append({"file": image.name, "error": "destination exists"})
            print(f"fail {image.name} destination exists", flush=True)
            continue
        sidecar = image.with_suffix(".txt")
        sidecar.write_text(caption + "\n", encoding="utf-8")
        row = {
            "relative_path": relative,
            "schema_version": schema["schema_version"],
            "tag": payload["lane_tag"],
            "sdxl_tag": payload["sdxl_tag"],
            "caption": caption,
            "confidence": checks,
            **parsed,
            "folder": folder,
        }
        _store_pass(slug, row)
        with jsonl.open("a", encoding="utf-8") as handle:
            handle.write(
                json.dumps(
                    {
                        "schema_version": schema["schema_version"],
                        "relative_path": relative,
                        "model": VLM_MODEL,
                        "lane_tag": payload["lane_tag"],
                        "sdxl_tag": payload["sdxl_tag"],
                        "caption": caption,
                        "confidence": checks,
                        "folder": folder,
                    }
                )
                + "\n"
            )
        if not same_home:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(image, dest)
            shutil.move(sidecar, dest.with_suffix(".txt"))
        counts[folder] = counts.get(folder, 0) + 1
        print(f"{number}/{len(pending)} {image.name} -> {folder} {','.join(checks)}", flush=True)
    for path in sorted((item for item in source.rglob("*") if item.is_dir()), key=lambda item: len(item.parts), reverse=True):
        if not any(path.iterdir()):
            path.rmdir()
    remaining = sum(1 for path in source.rglob("*") if path.suffix.lower() in IMAGE_EXT)
    return {"tested": sum(counts.values()), "failed": failed, "folders": counts, "remaining": remaining}


def _ensure_face_lock_columns(con: sqlite3.Connection) -> None:
    _ensure_pass_columns(con)
    have = {row[1] for row in con.execute("PRAGMA table_info(lane_parse)")}
    alters = {
        "face_lock": "TEXT NOT NULL DEFAULT ''",
        "face_lock_reason": "TEXT NOT NULL DEFAULT ''",
        "face_count": "INTEGER",
        "face_area": "REAL",
        "face_det": "REAL",
    }
    for name, declaration in alters.items():
        if name not in have:
            con.execute(f"ALTER TABLE lane_parse ADD COLUMN {name} {declaration}")


def _insightface_measure(app, image: Path) -> dict:
    import cv2

    img = cv2.imread(str(image))
    if img is None:
        return {"faces": 0, "area": 0.0, "det": 0.0}
    height, width = img.shape[:2]
    long_side = max(height, width)
    if long_side > 1600:
        scale = 1600 / long_side
        img = cv2.resize(img, (int(width * scale), int(height * scale)))
        height, width = img.shape[:2]
    found = app.get(img)
    if not found:
        return {"faces": 0, "area": 0.0, "det": 0.0}
    face = max(found, key=lambda item: float((item.bbox[2] - item.bbox[0]) * (item.bbox[3] - item.bbox[1])))
    box_w = float(face.bbox[2] - face.bbox[0])
    box_h = float(face.bbox[3] - face.bbox[1])
    return {
        "faces": len(found),
        "area": (box_w * box_h) / float(height * width),
        "det": float(face.det_score),
    }


def face_lock_review(slug: str, face_dir: Path) -> dict:
    """Measure Face with InsightFace. A failed lock moves the still and its caption to Ptosis."""
    import shutil

    from face_taxonomy_analyzer import get_insightface_app

    app = get_insightface_app()
    providers: list[str] = []
    for model in getattr(app, "models", []):
        session = getattr(model, "session", None)
        if session is not None:
            providers.extend(session.get_providers())
    index = _filename_index(slug)
    con = sqlite3.connect(db_path(slug))
    con.row_factory = sqlite3.Row
    try:
        _ensure_face_lock_columns(con)
        con.commit()
        saved = {
            row["filename"]: row
            for row in con.execute(
                """
                SELECT i.filename, p.relative_path, p.tag_json, p.face_lock
                FROM lane_parse p
                JOIN image i ON i.relative_path = p.relative_path
                """
            )
        }
    finally:
        con.close()
    images = sorted(path for path in face_dir.glob("*") if path.suffix.lower() in IMAGE_EXT)
    pending = []
    for image in images:
        row = saved.get(image.name)
        if row is not None and row["face_lock"] in {"pass", "fail"}:
            continue
        pending.append(image)
    counts = {"pass": 0, "fail": 0}
    reasons: dict[str, int] = {}
    failed: list[dict[str, str]] = []
    print(f"pending {len(pending)} of {len(images)} providers {sorted(set(providers))}", flush=True)
    for number, image in enumerate(pending, start=1):
        row = saved.get(image.name)
        relative = "" if row is None else row["relative_path"]
        if relative == "":
            relative = index.get(image.name, "")
        lane = json.loads(row["tag_json"]) if row is not None and row["tag_json"] else None
        try:
            measure = _insightface_measure(app, image)
        except OSError as exc:
            failed.append({"file": image.name, "error": str(exc)})
            print(f"fail {image.name} {exc}", flush=True)
            continue
        status, reason = face_lock_gate(measure, lane)
        if relative:
            con = sqlite3.connect(db_path(slug))
            try:
                _ensure_face_lock_columns(con)
                folder = "Face" if status == "pass" else "Ptosis"
                con.execute(
                    """
                    UPDATE lane_parse
                    SET folder=?, face_lock=?, face_lock_reason=?, face_count=?, face_area=?, face_det=?
                    WHERE relative_path=?
                    """,
                    (folder, status, reason, measure["faces"], measure["area"], measure["det"], relative),
                )
                con.commit()
            finally:
                con.close()
        if status == "fail":
            dest = face_dir.parent / "Ptosis" / image.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists():
                failed.append({"file": image.name, "error": "destination exists"})
                print(f"fail {image.name} destination exists", flush=True)
                continue
            shutil.move(image, dest)
            sidecar = image.with_suffix(".txt")
            if sidecar.is_file():
                shutil.move(sidecar, dest.with_suffix(".txt"))
        counts[status] = counts.get(status, 0) + 1
        reasons[reason] = reasons.get(reason, 0) + 1
        print(
            f"{number}/{len(pending)} {image.name} -> {status} {reason} faces={measure['faces']} area={measure['area']:.3f} det={measure['det']:.3f}",
            flush=True,
        )
    return {"providers": sorted(set(providers)), "counts": counts, "reasons": reasons, "failed": failed}


def _ensure_portrait_columns(con: sqlite3.Connection) -> None:
    _ensure_face_lock_columns(con)
    have = {row[1] for row in con.execute("PRAGMA table_info(lane_parse)")}
    alters = {
        "face_set": "TEXT NOT NULL DEFAULT ''",
        "face_set_reason": "TEXT NOT NULL DEFAULT ''",
        "face_pitch": "REAL",
        "face_yaw": "REAL",
        "face_roll": "REAL",
        "face_jaw_open": "REAL",
        "face_smile": "REAL",
    }
    for name, declaration in alters.items():
        if name not in have:
            con.execute(f"ALTER TABLE lane_parse ADD COLUMN {name} {declaration}")


def _portrait_measure(app, detector, image: Path) -> dict:
    """Full-frame pose plus expression on the face crop. The crop is not the folder gate."""
    import cv2
    import mediapipe as mp

    measure = _insightface_measure(app, image)
    img = cv2.imread(str(image))
    if img is None or not measure["faces"]:
        return measure
    height, width = img.shape[:2]
    long_side = max(height, width)
    if long_side > 1600:
        scale = 1600 / long_side
        img = cv2.resize(img, (int(width * scale), int(height * scale)))
    found = app.get(img)
    if not found:
        return measure
    face = max(found, key=lambda item: float((item.bbox[2] - item.bbox[0]) * (item.bbox[3] - item.bbox[1])))
    pose = getattr(face, "pose", None)
    if pose is not None:
        measure["pitch"] = round(float(pose[0]), 1)
        measure["yaw"] = round(float(pose[1]), 1)
        measure["roll"] = round(float(pose[2]), 1)
    box_w = float(face.bbox[2] - face.bbox[0])
    box_h = float(face.bbox[3] - face.bbox[1])
    cx = (float(face.bbox[0]) + float(face.bbox[2])) / 2.0
    cy = (float(face.bbox[1]) + float(face.bbox[3])) / 2.0
    side = max(box_w, box_h) * 1.8
    frame_h, frame_w = img.shape[:2]
    xa, ya = max(0, int(cx - side / 2)), max(0, int(cy - side / 2))
    xb, yb = min(frame_w, int(cx + side / 2)), min(frame_h, int(cy + side / 2))
    crop = img[ya:yb, xa:xb]
    if crop.size == 0:
        return measure
    ch, cw = crop.shape[:2]
    if max(ch, cw) > 640:
        scale = 640 / max(ch, cw)
        crop = cv2.resize(crop, (int(cw * scale), int(ch * scale)))
    rgb = cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)
    result = detector.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))
    if not result.face_blendshapes:
        return measure
    scores = {item.category_name: float(item.score) for item in result.face_blendshapes[0]}
    measure["jaw_open"] = round(scores.get("jawOpen", 0.0), 3)
    measure["smile"] = round(max(scores.get("mouthSmileLeft", 0.0), scores.get("mouthSmileRight", 0.0)), 3)
    return measure


def face_portrait_review(slug: str, face_dir: Path) -> dict:
    """Split Face into Face_Lock and Face_Other. Nothing in this pass moves to Ptosis."""
    import shutil

    from mediapipe.tasks import python as mp_python
    from mediapipe.tasks.python import vision as mp_vision

    from face_taxonomy_analyzer import FACE_MODEL, get_insightface_app

    app = get_insightface_app()
    detector = mp_vision.FaceLandmarker.create_from_options(
        mp_vision.FaceLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_path=str(FACE_MODEL)),
            num_faces=1,
            min_face_detection_confidence=0.35,
            output_face_blendshapes=True,
        )
    )
    index = _filename_index(slug)
    con = sqlite3.connect(db_path(slug))
    con.row_factory = sqlite3.Row
    try:
        _ensure_portrait_columns(con)
        con.commit()
        saved = {
            row["filename"]: row
            for row in con.execute(
                """
                SELECT i.filename, p.relative_path, p.tag_json
                FROM lane_parse p
                JOIN image i ON i.relative_path = p.relative_path
                """
            )
        }
    finally:
        con.close()
    roots = [face_dir, face_dir / "Face_Lock", face_dir / "Face_Other"]
    images = sorted(
        path
        for root in roots
        if root.is_dir()
        for path in root.glob("*")
        if path.suffix.lower() in IMAGE_EXT
    )
    jsonl = metadata_root(slug) / "derived" / "lane_tags" / "face_portrait.jsonl"
    jsonl.parent.mkdir(parents=True, exist_ok=True)
    counts = {"lock": 0, "other": 0}
    failed: list[dict[str, str]] = []
    lines: list[str] = []
    print(f"face portrait {len(images)}", flush=True)
    for number, image in enumerate(images, start=1):
        row = saved.get(image.name)
        relative = "" if row is None else row["relative_path"]
        if relative == "":
            relative = index.get(image.name, "")
        lane = json.loads(row["tag_json"]) if row is not None and row["tag_json"] else None
        try:
            measure = _portrait_measure(app, detector, image)
        except OSError as exc:
            failed.append({"file": image.name, "error": str(exc)})
            print(f"fail {image.name} {exc}", flush=True)
            continue
        kind, reason = portrait_decision(measure, lane)
        folder = f"Face/Face_{'Lock' if kind == 'lock' else 'Other'}"
        dest_dir = face_dir / ("Face_Lock" if kind == "lock" else "Face_Other")
        dest = dest_dir / image.name
        if dest.exists() and dest.resolve() != image.resolve():
            failed.append({"file": image.name, "error": "destination exists"})
            print(f"fail {image.name} destination exists", flush=True)
            continue
        if relative:
            con = sqlite3.connect(db_path(slug))
            try:
                _ensure_portrait_columns(con)
                con.execute(
                    """
                    UPDATE lane_parse
                    SET folder=?, face_set=?, face_set_reason=?,
                        face_count=?, face_area=?, face_det=?,
                        face_pitch=?, face_yaw=?, face_roll=?,
                        face_jaw_open=?, face_smile=?
                    WHERE relative_path=?
                    """,
                    (
                        folder,
                        kind,
                        reason,
                        measure.get("faces"),
                        measure.get("area"),
                        measure.get("det"),
                        measure.get("pitch"),
                        measure.get("yaw"),
                        measure.get("roll"),
                        measure.get("jaw_open"),
                        measure.get("smile"),
                        relative,
                    ),
                )
                con.commit()
            finally:
                con.close()
        dest_dir.mkdir(parents=True, exist_ok=True)
        if image.resolve() != dest.resolve():
            shutil.move(str(image), str(dest))
            sidecar = image.with_suffix(".txt")
            if sidecar.is_file():
                shutil.move(str(sidecar), str(dest.with_suffix(".txt")))
        counts[kind] += 1
        record = {"file": image.name, "folder": folder, "reason": reason, **{key: measure.get(key) for key in ("faces", "area", "det", "pitch", "yaw", "roll", "jaw_open", "smile")}}
        lines.append(json.dumps(record))
        print(f"{number}/{len(images)} {image.name} -> {folder} {reason}", flush=True)
    jsonl.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    for path in (face_dir / "Face_Lock", face_dir / "Face_Other"):
        if path.is_dir() and not any(path.iterdir()):
            path.rmdir()
    return {"counts": counts, "failed": failed}


def face_crop_geometry(slug: str, face_dir: Path) -> dict:
    """Crop each Face still and run MediaPipe geometry. Does not move files."""
    import cv2

    from face_taxonomy_analyzer import crop_face_bgr, extract_geometry, get_insightface_app, get_mediapipe_detector

    app = get_insightface_app()
    detector = get_mediapipe_detector()
    images = sorted(path for path in face_dir.glob("*") if path.suffix.lower() in IMAGE_EXT)
    con = sqlite3.connect(db_path(slug))
    con.row_factory = sqlite3.Row
    saved = {
        row["filename"]: row
        for row in con.execute(
            """
            SELECT i.filename, p.relative_path, p.face_lock, p.face_area, p.face_det, p.face_count
            FROM lane_parse p
            JOIN image i ON i.relative_path = p.relative_path
            """
        )
    }
    con.close()
    jsonl = metadata_root(slug) / "derived" / "lane_tags" / "face_crop_geometry.jsonl"
    jsonl.parent.mkdir(parents=True, exist_ok=True)
    bands = {
        "under_3pct": {"n": 0, "crop": 0, "geometry": 0},
        "3_to_6pct": {"n": 0, "crop": 0, "geometry": 0},
        "6_to_10pct": {"n": 0, "crop": 0, "geometry": 0},
        "10pct_up": {"n": 0, "crop": 0, "geometry": 0},
    }
    missing = []
    print(f"face {len(images)}", flush=True)
    with jsonl.open("w", encoding="utf-8") as handle:
        for number, image in enumerate(images, start=1):
            row = saved.get(image.name)
            area = float(row["face_area"] or 0) if row is not None else 0.0
            band = "under_3pct" if area < 0.03 else "3_to_6pct" if area < 0.06 else "6_to_10pct" if area < 0.10 else "10pct_up"
            bands[band]["n"] += 1
            record = {
                "file": image.name,
                "face_lock": None if row is None else row["face_lock"],
                "area": area,
                "det": None if row is None else row["face_det"],
                "band": band,
                "crop": False,
                "geometry": False,
            }
            if row is None:
                missing.append(image.name)
            img = cv2.imread(str(image))
            if img is not None:
                height, width = img.shape[:2]
                long_side = max(height, width)
                if long_side > 1600:
                    scale = 1600 / long_side
                    img = cv2.resize(img, (int(width * scale), int(height * scale)))
            crop, meta = crop_face_bgr(img, app)
            if crop is None:
                record["crop_reason"] = meta
            else:
                record["crop"] = True
                record["crop_wh"] = meta.get("crop_wh")
                bands[band]["crop"] += 1
                geometry = extract_geometry(crop, detector)
                if geometry:
                    record["geometry"] = True
                    record["aspect"] = geometry.get("aspect")
                    record["jaw_ratio"] = geometry.get("jaw_ratio")
                    record["eye_aspect"] = geometry.get("eye_aspect")
                    bands[band]["geometry"] += 1
            handle.write(json.dumps(record) + "\n")
            print(f"{number}/{len(images)} {image.name} {band} crop={record['crop']} geometry={record['geometry']}", flush=True)
    return {"bands": bands, "missing": missing, "jsonl": str(jsonl)}


def place_act_folders(slug: str, act_dir: Path) -> dict:
    """Move Act stills into Blowjob, Cumshot, Sex, or Other. No caption file means Other."""
    import shutil

    con = sqlite3.connect(db_path(slug))
    con.row_factory = sqlite3.Row
    by_name = {
        row["filename"]: row
        for row in con.execute(
            """
            SELECT i.filename, p.relative_path, p.tag_json, p.sdxl_json
            FROM lane_parse p
            JOIN image i ON i.relative_path = p.relative_path
            """
        )
    }
    con.close()
    counts: dict[str, int] = {}
    images = sorted(
        path
        for path in act_dir.rglob("*")
        if path.suffix.lower() in IMAGE_EXT and len(path.relative_to(act_dir).parts) <= 2
    )
    for image in images:
        row = by_name.get(image.name)
        sidecar = image.with_suffix(".txt")
        if row is None or not sidecar.is_file():
            home = None
            bucket = "Other"
            relative = "" if row is None else row["relative_path"]
        else:
            lane = json.loads(row["tag_json"])
            sdxl = json.loads(row["sdxl_json"]) if row["sdxl_json"] else None
            home = measurement_home(lane, sdxl)
            bucket = act_bucket(lane, sdxl)
            relative = row["relative_path"]
        if home == "Vaginal":
            dest = act_dir / "Vaginal" / image.name
            folder = "Act/Vaginal"
        elif home:
            dest = act_dir.parent / home / image.name
            folder = home
        else:
            dest = act_dir / bucket / image.name
            folder = f"Act/{bucket}"
        dest.parent.mkdir(parents=True, exist_ok=True)
        if image != dest:
            shutil.move(image, dest)
            if sidecar.is_file():
                shutil.move(sidecar, dest.with_suffix(".txt"))
        if relative:
            con = sqlite3.connect(db_path(slug))
            con.execute(
                "UPDATE lane_parse SET folder=? WHERE relative_path=?",
                (folder, relative),
            )
            con.commit()
            con.close()
        counts[folder] = counts.get(folder, 0) + 1
    return {"folders": counts}


def tag_directory(slug: str, directory: Path) -> dict:
    """Vote every image in one folder and write each result into current.db immediately."""
    schema = load_schema()
    prompt = prompt_text(schema)
    index = _filename_index(slug)
    done = _parsed_paths(slug)
    images = sorted(path for path in directory.rglob("*") if path.suffix.lower() in IMAGE_EXT)
    pending = [path for path in images if index.get(path.name) not in done]
    jsonl = metadata_root(slug) / "derived" / "lane_tags" / "vlm.jsonl"
    jsonl.parent.mkdir(parents=True, exist_ok=True)
    folders: dict[str, int] = {}
    failed: list[dict[str, str]] = []
    print(f"pending {len(pending)} of {len(images)}", flush=True)
    for number, image in enumerate(pending, start=1):
        relative = index.get(image.name)
        if relative is None:
            failed.append({"file": image.name, "error": "no current.db row"})
            print(f"skip {image.name}", flush=True)
            continue
        if relative in done:
            continue
        try:
            tag = _vlm_tag(image, prompt, schema)
            parsed = extract(tag, schema)
        except (RuntimeError, OSError) as exc:
            failed.append({"file": image.name, "error": str(exc)})
            print(f"fail {image.name} {exc}", flush=True)
            continue
        row = {
            "relative_path": relative,
            "schema_version": schema["schema_version"],
            "tag": tag,
            **parsed,
        }
        write_parse(slug, [row])
        with jsonl.open("a", encoding="utf-8") as handle:
            handle.write(
                json.dumps(
                    {
                        "schema_version": schema["schema_version"],
                        "relative_path": relative,
                        "model": VLM_MODEL,
                        "tag": tag,
                    }
                )
                + "\n"
            )
        folders[parsed["folder"]] = folders.get(parsed["folder"], 0) + 1
        print(f"{number}/{len(pending)} {image.name} -> {parsed['folder']}", flush=True)
    return {
        "db": str(db_path(slug)),
        "tagged": sum(folders.values()),
        "folders": folders,
        "failed": failed,
    }


def place_review(slug: str, review: Path) -> dict:
    """Rewrite folder from the saved VLM tags and move those review files into the four buckets."""
    import shutil

    schema = load_schema()
    con = sqlite3.connect(db_path(slug))
    con.row_factory = sqlite3.Row
    saved = con.execute(
        """
        SELECT p.relative_path, p.tag_json, p.sdxl_json, i.filename
        FROM lane_parse p
        JOIN image i ON i.relative_path = p.relative_path
        """
    ).fetchall()
    con.close()
    by_name = {path.name: path for path in review.rglob("*") if path.is_file()}
    folders: dict[str, int] = {}
    moved = 0
    kept = 0
    missing: list[str] = []
    for row in saved:
        tag = json.loads(row["tag_json"])
        parsed = extract(tag, schema)
        folder = parsed["folder"]
        src = by_name.get(row["filename"])
        if folder == "Act":
            has_caption = src is not None and src.with_suffix(".txt").is_file()
            sdxl = json.loads(row["sdxl_json"]) if has_caption and row["sdxl_json"] else None
            folder = f"Act/{act_bucket(tag, sdxl)}"
        write_parse(
            slug,
            [{
                "relative_path": row["relative_path"],
                "schema_version": schema["schema_version"],
                "tag": tag,
                **{**parsed, "folder": folder},
            }],
        )
        folders[folder] = folders.get(folder, 0) + 1
        dest = review / folder / row["filename"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        if src is None:
            missing.append(row["filename"])
            continue
        if src == dest:
            kept += 1
            continue
        if dest.exists():
            missing.append(row["filename"])
            continue
        shutil.move(src, dest)
        sidecar = src.with_suffix(".txt")
        if sidecar.is_file():
            shutil.move(sidecar, dest.with_suffix(".txt"))
        moved += 1
    return {
        "db": str(db_path(slug)),
        "folders": folders,
        "moved": moved,
        "kept": kept,
        "missing": missing,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--slug")
    parser.add_argument("--jsonl", type=Path)
    parser.add_argument("--tag-dir", type=Path)
    parser.add_argument("--place-dir", type=Path)
    parser.add_argument("--act-sample", type=int)
    parser.add_argument("--place-act", action="store_true")
    parser.add_argument("--tag-review", action="store_true")
    parser.add_argument("--face-lock", action="store_true")
    parser.add_argument("--face-portrait", action="store_true")
    parser.add_argument("--face-geometry", action="store_true")
    parser.add_argument("--prompt", action="store_true")
    parser.add_argument("--self-check", action="store_true")
    args = parser.parse_args()
    if args.self_check:
        print(json.dumps(_self_check(), indent=2))
        return
    if args.prompt:
        print(prompt_text())
        return
    if args.place_act:
        if not args.slug or args.tag_dir is None:
            parser.error("--place-act requires --slug and --tag-dir")
        print(json.dumps(place_act_folders(args.slug, args.tag_dir), indent=2))
        return
    if args.tag_review:
        if not args.slug or args.tag_dir is None:
            parser.error("--tag-review requires --slug and --tag-dir")
        print(json.dumps(tag_review_tree(args.slug, args.tag_dir), indent=2))
        return
    if args.face_lock:
        if not args.slug or args.tag_dir is None:
            parser.error("--face-lock requires --slug and --tag-dir")
        print(json.dumps(face_lock_review(args.slug, args.tag_dir), indent=2))
        return
    if args.face_portrait:
        if not args.slug or args.tag_dir is None:
            parser.error("--face-portrait requires --slug and --tag-dir")
        print(json.dumps(face_portrait_review(args.slug, args.tag_dir), indent=2))
        return
    if args.face_geometry:
        if not args.slug or args.tag_dir is None:
            parser.error("--face-geometry requires --slug and --tag-dir")
        print(json.dumps(face_crop_geometry(args.slug, args.tag_dir), indent=2))
        return
    if args.act_sample is not None:
        if not args.slug or args.tag_dir is None:
            parser.error("--act-sample requires --slug and --tag-dir")
        print(json.dumps(tag_act_sample(args.slug, args.tag_dir, args.act_sample), indent=2))
        return
    if args.place_dir is not None:
        if not args.slug:
            parser.error("--place-dir requires --slug")
        print(json.dumps(place_review(args.slug, args.place_dir), indent=2))
        return
    if args.tag_dir is not None:
        if not args.slug:
            parser.error("--tag-dir requires --slug")
        print(json.dumps(tag_directory(args.slug, args.tag_dir), indent=2))
        return
    if not args.slug or args.jsonl is None:
        parser.error("pass --self-check, --prompt, or both --slug and --jsonl")
    print(json.dumps(write_parse(args.slug, parse_jsonl(args.jsonl)), indent=2))


if __name__ == "__main__":
    main()
