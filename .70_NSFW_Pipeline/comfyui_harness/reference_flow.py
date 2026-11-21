"""Closed-tag reference flow for one atlas still.

W0 is the first split: sfw, nsfw, or unknown.
Solo and partner are the next split, and both use the same fact record.
A visible face is asked for solo and for partner. W0 keeps those results apart.
Chest shape runs only for nude. Quality is reserved and not asked yet.
"""
from __future__ import annotations

import json
from typing import Any

from comfyui_harness.gallery_organize import SOLO_CLASSIFY_PROMPT, parse_solo_classify_json
from comfyui_harness.vision_extract import _strip_fences

CLOTHING = ("clothed", "lingerie", "nude", "unknown")
CONTENT = ("sfw", "nsfw", "unknown")
RESERVED_PATHS = ("content_review", "nsfw_context", "partial_frame", "quality")
ASKED_TIERS = ("chest", "face")
TORSOS = ("upright", "reclined", "forward", "unknown")
VIEWS = ("front", "three_quarter", "side", "rear", "unknown")
EYES = ("open", "closed", "unknown")
GAZES = ("camera", "away", "closed", "unknown")
YES_NO = ("yes", "no", "unknown")

ACT_PROMPT = """\
Return ONLY a JSON object (no markdown) with exactly these keys:
  "fluid_on_face": "yes" | "no" | "unknown"
  "other_person_visible": "yes" | "no" | "unknown"
  "eyes": "open" | "closed" | "unknown"

Rules:
- fluid_on_face is yes only when sexual fluid is visible on the face.
- other_person_visible is yes when any part of another person is in frame, including a hand.
- Do not describe body shape, clothing, or identity.
"""

W0_PROMPT = """\
Return ONLY a JSON object (no markdown) with exactly this key:
  "content": "sfw" | "nsfw" | "unknown"

Rules:
- nsfw when any of these are visible: bare breasts, genitals, a sex act, or sexual fluid.
- sfw when the breasts are covered and none of those are visible.
- unknown when the crop does not show enough to tell.
- Do not name the person or describe the act.
"""

CLOTHING_PROMPT = """\
Return ONLY a JSON object (no markdown) with exactly this key:
  "clothing": "clothed" | "lingerie" | "nude" | "unknown"

Rules:
- Judge only whether the adult woman's breasts are covered.
- clothed: a dress, shirt, top, or other outer garment covers the breasts.
- lingerie: a bra covers the breasts. Panties, stockings, or a necklace do not by themselves make this lingerie.
- nude: the breasts are bare. Panties, stockings, or jewelry can still be present.
- unknown when the chest cannot be seen well enough to tell.
- Do not name the person or describe pose.
"""

CHEST_PROMPT = """\
Return ONLY a JSON object (no markdown) with exactly these keys:
  "chest_visible": true | false
  "torso": "upright" | "reclined" | "forward" | "unknown"
  "view": "front" | "three_quarter" | "side" | "rear" | "unknown"
  "occluded": true | false

Rules:
- Judge the adult woman. Another person in frame does not change her torso.
- chest_visible is true only when bare breast shape can be judged. A bra, dress, top, or other clothing means false.
- torso is the angle of her torso, not her arms and not the camera:
  - upright: torso is vertical, including kneeling or sitting upright.
  - reclined: her back or shoulders rest on a surface and her torso is more horizontal than vertical.
  - forward: her torso is hinged forward so the chest hangs downward, including all-fours.
  - unknown when none of those is clear.
- view is the camera angle: front, three_quarter, side, or rear.
- occluded is true when an arm, hand, partner, or crop hides the lower curve. Clothing is chest_visible false, not occluded.
- Do not name the person, estimate cup size, or judge style.
"""

FACE_PROMPT = """\
Return ONLY a JSON object (no markdown) with exactly these keys:
  "eyes": "open" | "closed" | "unknown"
  "gaze": "camera" | "away" | "closed" | "unknown"
  "face_large": true | false

Rules:
- face_large is true only when the head and shoulders fill most of the frame.
- A full-body frame is face_large false even when the face is sharp.
- gaze is "closed" when the eyes are closed.
- Do not name the person or describe hair, cup size, or style.
"""


def _bool(value: object) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes"}


def _enum(value: object, allowed: tuple[str, ...]) -> str:
    token = str(value or "unknown").strip().lower().replace("-", "_").replace(" ", "_")
    if token == "threequarter":
        token = "three_quarter"
    return token if token in allowed else "unknown"


def parse_w0_json(text: str) -> dict[str, str]:
    payload = json.loads(_strip_fences(text))
    if not isinstance(payload, dict):
        raise ValueError("w0 root must be an object")
    return {"content": _enum(payload.get("content"), CONTENT)}


def parse_act_json(text: str) -> dict[str, str]:
    payload = json.loads(_strip_fences(text))
    if not isinstance(payload, dict):
        raise ValueError("act root must be an object")
    return {
        "fluid_on_face": _enum(payload.get("fluid_on_face"), YES_NO),
        "other_person_visible": _enum(payload.get("other_person_visible"), YES_NO),
        "eyes": _enum(payload.get("eyes"), EYES),
    }


def pipeline_for(folder: str) -> str:
    """Act-reference folders do not take the profile chest and face questions."""
    text = folder.replace("\\", "/").lower()
    if "/act_references/" in f"/{text}/" or text.endswith("/act_references"):
        return "act"
    return "profile"


def parse_clothing_json(text: str) -> str:
    payload = json.loads(_strip_fences(text))
    if not isinstance(payload, dict):
        raise ValueError("clothing root must be an object")
    return _enum(payload.get("clothing"), CLOTHING)


def chest_anatomy_allowed(clothing: str) -> bool:
    """Chest shape is only asked when the breasts are bare."""
    return clothing == "nude"


def parse_chest_json(text: str) -> dict[str, Any]:
    payload = json.loads(_strip_fences(text))
    if not isinstance(payload, dict):
        raise ValueError("chest root must be an object")
    return {
        "chest_visible": _bool(payload.get("chest_visible")),
        "torso": _enum(payload.get("torso"), TORSOS),
        "view": _enum(payload.get("view"), VIEWS),
        "occluded": _bool(payload.get("occluded")),
    }


def parse_face_json(text: str) -> dict[str, Any]:
    payload = json.loads(_strip_fences(text))
    if not isinstance(payload, dict):
        raise ValueError("face root must be an object")
    return {
        "eyes": _enum(payload.get("eyes"), EYES),
        "gaze": _enum(payload.get("gaze"), GAZES),
        "face_large": _bool(payload.get("face_large")),
    }


def w1_record(pass1: dict[str, Any], clothing: str = "unknown") -> dict[str, Any]:
    """Branch facts for one still. Chest shape and face detail are not W1."""
    clothing_value = clothing if clothing in CLOTHING else "unknown"
    return {
        "person_count": str(pass1.get("person_count") or "unknown"),
        "face_visible": str(pass1.get("face_visible") or "none"),
        "usable_identity": pass1.get("usable_identity") is True,
        "clothing": clothing_value,
    }


def open_tiers(w1: dict[str, Any], w0: dict[str, Any] | None = None) -> list[str]:
    """Paths opened by W0 plus W1. Reserved names are included and not asked yet."""
    content = "unknown"
    if isinstance(w0, dict):
        content = str(w0.get("content") or "unknown")
        if content not in CONTENT:
            content = "unknown"
    opened: list[str] = []
    if w0 is not None and content == "unknown":
        opened.append("content_review")
    if content == "nsfw":
        opened.append("nsfw_context")
    person = str(w1.get("person_count") or "unknown")
    if person == "unknown":
        opened.append("partial_frame")
    else:
        if w1.get("clothing") == "nude":
            opened.append("chest")
        if str(w1.get("face_visible") or "none") in {"full", "partial"}:
            opened.append("face")
    if content in {"sfw", "nsfw"}:
        opened.append("quality")
    return opened


def assemble_facts(
    w0: dict[str, Any] | None,
    gate: str,
    w1: dict[str, Any] | None,
    chest: dict[str, Any] | None = None,
    face: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """One fact record for a solo or partner still. Partial uses the same keys."""
    record = w1 if isinstance(w1, dict) else {}
    branch = gate if gate in {"solo", "partner", "partial"} else "partial"
    content = "unknown"
    if isinstance(w0, dict):
        content = str(w0.get("content") or "unknown")
        if content not in CONTENT:
            content = "unknown"
    facts: dict[str, Any] = {
        "content": content,
        "gate": branch,
        "person_count": str(record.get("person_count") or "unknown"),
        "face_visible": str(record.get("face_visible") or "none"),
        "usable_identity": record.get("usable_identity") is True,
        "clothing": str(record.get("clothing") or "unknown"),
    }
    if isinstance(chest, dict):
        facts["chest"] = chest
    if isinstance(face, dict):
        facts["face"] = face
    return facts


def decide_passes(pass1: dict[str, Any]) -> dict[str, Any]:
    """Whether W1 should ask clothing. Does not choose the face tier."""
    person = str(pass1.get("person_count") or "unknown")
    if person == "unknown":
        return {"gate": "partial", "run_clothing": False}
    return {
        "gate": "solo" if person == "1" else "partner",
        "run_clothing": True,
    }


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    content: dict[str, int] = {}
    gate: dict[str, int] = {}
    clothing: dict[str, int] = {}
    torso: dict[str, int] = {}
    view: dict[str, int] = {}
    face_n = 0
    chest_visible = 0
    opened: dict[str, int] = {}
    errors = 0
    for row in rows:
        gate[str(row.get("gate") or "error")] = gate.get(str(row.get("gate") or "error"), 0) + 1
        w0 = row.get("w0")
        if isinstance(w0, dict) and w0.get("content"):
            content[str(w0["content"])] = content.get(str(w0["content"]), 0) + 1
        for tier in row.get("opened") or []:
            opened[str(tier)] = opened.get(str(tier), 0) + 1
        if row.get("clothing"):
            clothing[str(row["clothing"])] = clothing.get(str(row["clothing"]), 0) + 1
        if row.get("error"):
            errors += 1
        chest = row.get("chest")
        if isinstance(chest, dict):
            torso[str(chest.get("torso"))] = torso.get(str(chest.get("torso")), 0) + 1
            view[str(chest.get("view"))] = view.get(str(chest.get("view")), 0) + 1
            if chest.get("chest_visible") is True:
                chest_visible += 1
        if isinstance(row.get("face"), dict):
            face_n += 1
    return {
        "images": len(rows),
        "content": content,
        "gate": gate,
        "clothing": clothing,
        "chest_visible": chest_visible,
        "torso": torso,
        "view": view,
        "opened": opened,
        "face_pass": face_n,
        "errors": errors,
    }


__all__ = [
    "ACT_PROMPT",
    "ASKED_TIERS",
    "CHEST_PROMPT",
    "CLOTHING_PROMPT",
    "FACE_PROMPT",
    "RESERVED_PATHS",
    "SOLO_CLASSIFY_PROMPT",
    "W0_PROMPT",
    "chest_anatomy_allowed",
    "decide_passes",
    "open_tiers",
    "parse_act_json",
    "parse_chest_json",
    "parse_clothing_json",
    "parse_face_json",
    "parse_solo_classify_json",
    "parse_w0_json",
    "assemble_facts",
    "pipeline_for",
    "summarize",
    "w1_record",
]
