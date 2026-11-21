"""Bridge consumer and industry words onto ptosis axes.

A phrase is split into axes. Each axis keeps its own prompt clause.
A cup letter stays a garment label. A hang word does not choose a grade
or a cup. At CFG 1 every clause has to live in the positive prompt.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

CUP_TOKENS = (
    "HHH", "HH", "GG", "FF", "DDD", "DD",
    "H", "G", "F", "E", "D", "C", "B", "A", "AA",
)

LEXICON = (
    {
        "axis": "tissue",
        "industry": "natural or enhanced",
        "phrases": ("natural", "real", "enhanced", "implant", "augmented"),
        "validates_with": "the character profile tissue word, or a gallery tag of that same word",
    },
    {
        "axis": "volume_class",
        "industry": "bra cup",
        "phrases": ("cup",) + tuple(token.lower() for token in CUP_TOKENS),
        "validates_with": "the cup letter on CHARACTER_PROFILE.json",
    },
    {
        "axis": "ptosis",
        "industry": "ptosis, sag, glandular ptosis, pseudoptosis",
        "phrases": ("hang", "sag", "droop", "ptosis", "perky", "sits high", "below the fold"),
        "validates_with": "a Regnault grade once the inframammary fold and the nipple are both visible",
    },
    {
        "axis": "upper_pole",
        "industry": "upper pole fullness, upper pole slope",
        "phrases": ("upper slope", "upper pole", "empty on top", "full on top", "gentle upper"),
        "validates_with": "photo_column_upper_fraction on a breast crop, and upper_slope_deg for the skin edge",
    },
    {
        "axis": "lower_pole",
        "industry": "lower pole fullness, teardrop",
        "phrases": ("lower curve", "lower pole", "teardrop", "bottom heavy", "full lower"),
        "validates_with": "lower_curve on a breast crop",
    },
    {
        "axis": "nipple_direction",
        "industry": "nipple angle",
        "phrases": ("nipple up", "nipple pointing", "points up"),
        "validates_with": "nipple_angle_deg, which this pipeline does not yet measure",
    },
)


def cup_token(text: str) -> str | None:
    upper = text.upper()
    for token in CUP_TOKENS:
        if re.search(rf"\b{token}\b", upper):
            return token
    return None


def tissue_word(text: str) -> str | None:
    lower = text.lower()
    if "natural" in lower or re.search(r"\breal\b", lower):
        return "natural"
    if any(word in lower for word in ("enhanced", "implant", "augmented")):
        return "enhanced"
    return None


def axes_in(phrase: str) -> list[str]:
    lower = phrase.lower()
    found = []
    for entry in LEXICON:
        if entry["axis"] == "volume_class" and cup_token(phrase):
            found.append(entry["axis"])
            continue
        if any(hint in lower for hint in entry["phrases"]):
            found.append(entry["axis"])
    return found


def profile_lock(slug: str | None) -> dict | None:
    if not slug:
        return None
    path = Path(r"D:\.101_Persona_Metadata_Atlas\.01_Active_Atlas_Profiles") / slug / "metadata" / "profile" / "CHARACTER_PROFILE.json"
    if not path.is_file():
        return {"slug": slug, "present": False}
    physical = json.loads(path.read_text(encoding="utf-8")).get("physical") or {}
    return {
        "slug": slug,
        "present": True,
        "cup_letter": physical.get("cup_letter"),
        "cup_size_class": physical.get("cup_size_class"),
        "body_type": physical.get("body_type"),
    }


def clauses(phrase: str, lock: dict | None) -> list[dict]:
    present = set(axes_in(phrase))
    cup = cup_token(phrase)
    tissue = tissue_word(phrase)
    out = []
    if lock and lock.get("present"):
        out.append(
            {
                "axis": "identity_lock",
                "text": f"{lock['slug'].replace('_', ' ')}, {lock.get('cup_size_class') or 'cup unspecified'}, {lock.get('body_type') or 'body type unspecified'}",
                "serves": "who the still is for",
            }
        )
    if "tissue" in present and tissue:
        out.append({"axis": "tissue", "text": f"{tissue} breasts", "serves": "tissue word"})
    if "volume_class" in present and cup:
        same = None
        if lock and lock.get("present") and lock.get("cup_letter"):
            same = cup == str(lock["cup_letter"]).upper()
        out.append(
            {
                "axis": "volume_class",
                "text": f"{cup} cup",
                "serves": "garment label",
                "matches_profile_letter": same,
            }
        )
    if "ptosis" in present:
        perky = "perky" in phrase.lower() or "sits high" in phrase.lower()
        out.append(
            {
                "axis": "ptosis",
                "text": (
                    "the nipple sits above the inframammary fold and the fold is visible"
                    if perky
                    else "the breast hangs with the nipple, the inframammary fold, and the lowest contour all visible"
                ),
                "serves": "asks for the landmarks a Regnault grade needs",
                "assigns_grade": False,
            }
        )
    if "upper_pole" in present:
        out.append(
            {
                "axis": "upper_pole",
                "text": "gentle upper slope from the chest wall to the nipple, chest contour unobstructed",
                "serves": "upper pole shape in the positive prompt",
            }
        )
    if "lower_pole" in present:
        out.append(
            {
                "axis": "lower_pole",
                "text": "full lower curve, teardrop weight in the lower pole",
                "serves": "lower pole shape in the positive prompt",
            }
        )
    if "nipple_direction" in present:
        out.append(
            {
                "axis": "nipple_direction",
                "text": "nipple pointing slightly upward from the nipple line",
                "serves": "nipple direction; this pipeline cannot score that angle yet",
            }
        )
    return out


def positive_prompt(phrase: str, lock: dict | None) -> str:
    parts = [
        "Close-up studio photograph, crop from the upper chest to below the inframammary fold, solid dark grey backdrop."
    ]
    for clause in clauses(phrase, lock):
        if clause["axis"] == "identity_lock":
            parts.append(clause["text"] + ".")
        else:
            parts.append(clause["text"] + ".")
    parts.append("Soft diffused light, crisp skin pore texture, photorealistic, sharp focus.")
    return " ".join(parts)


def bridge(phrase: str, slug: str | None) -> dict:
    lock = profile_lock(slug)
    present = axes_in(phrase)
    return {
        "phrase": phrase,
        "axes": present,
        "profile_lock": lock,
        "clauses": clauses(phrase, lock),
        "positive_prompt": positive_prompt(phrase, lock),
        "cfg": 1,
        "cfg_note": "At CFG 1 the negative prompt has no weight. Every request is in the positive prompt.",
        "validation": [
            {
                "axis": entry["axis"],
                "industry": entry["industry"],
                "validates_with": entry["validates_with"],
                "requested": entry["axis"] in present,
            }
            for entry in LEXICON
        ],
    }


def render(card: dict) -> str:
    lines = [
        f"# Language bridge: {card['phrase']}",
        "",
        "Axes: " + (", ".join(card["axes"]) if card["axes"] else "none") + ".",
        "",
        card["cfg_note"],
        "",
        "## Positive prompt",
        "",
        card["positive_prompt"],
        "",
        "## Clauses",
        "",
    ]
    for clause in card["clauses"]:
        lines.append(f"- `{clause['axis']}`: {clause['text']}")
    lines.extend(["", "## What would confirm each axis", ""])
    for item in card["validation"]:
        if not item["requested"]:
            continue
        lines.append(f"- `{item['axis']}` ({item['industry']}): {item['validates_with']}.")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--phrase", required=True)
    parser.add_argument("--slug")
    parser.add_argument("--image", type=Path)
    parser.add_argument("--camera", choices=("front", "side", "three-quarter", "rear-side"))
    parser.add_argument("--anterior", choices=("left", "right"))
    args = parser.parse_args()
    card = bridge(args.phrase, args.slug)
    if args.image:
        from medical_ptosis import read_still

        card["still"] = read_still(args.image, args.camera, args.anterior)
    print(render(card))
    print(json.dumps(card, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
