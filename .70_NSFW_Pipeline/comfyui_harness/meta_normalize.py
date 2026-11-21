"""Normalize Meta intake observations: dual units + cup aliases → cup_size_class."""
from __future__ import annotations

import re
from typing import Any

IN_TO_CM = 2.54
LB_TO_KG = 0.45359237

# US bra cup aliases → canonical letter used by physical_crosswalk cup_size_class keys.
CUP_LETTER_ALIASES = {
    "aa": "AA",
    "a": "A",
    "b": "B",
    "c": "C",
    "d": "D",
    "dd": "DD",
    "ddd": "F",  # US: DDD ≈ F
    "e": "E",
    "ee": "F",
    "eee": "F",
    "f": "F",
    "ff": "G",
    "g": "G",
    "gg": "H",
    "h": "H",
    "hh": "I",
    "i": "I",
    "ii": "J",
    "j": "J",
    "jj": "K",
    "k": "K",
}

STABLE_FIELDS = frozenset(
    {
        "height_cm",
        "birth_date",
        "ethnicity",
        "nationality",
        "eye_color",
    }
)
MUTABLE_FIELDS = frozenset(
    {
        "weight_kg",
        "bust_cm",
        "waist_cm",
        "hip_cm",
        "bra_band",
        "cup_letter",
        "breast_implant",
        "hair_color",
        "body_type",
    }
)


def cm_to_ft_in(cm: float | None) -> str | None:
    if cm is None:
        return None
    total_in = cm / IN_TO_CM
    feet = int(total_in // 12)
    inches = int(round(total_in - feet * 12))
    if inches == 12:
        feet += 1
        inches = 0
    return f"{feet}'{inches}\""


def kg_to_lb(kg: float | None) -> float | None:
    if kg is None:
        return None
    return round(kg / LB_TO_KG, 1)


def lb_to_kg(lb: float | None) -> float | None:
    if lb is None:
        return None
    return round(lb * LB_TO_KG, 1)


def in_to_cm(inches: float | None) -> float | None:
    if inches is None:
        return None
    return round(inches * IN_TO_CM, 1)


def cm_to_in(cm: float | None) -> float | None:
    if cm is None:
        return None
    return round(cm / IN_TO_CM, 1)


def parse_ft_in(text: str) -> float | None:
    s = (text or "").strip()
    m = re.search(r"(\d+)\s*['′]\s*(\d+)?", s)
    if not m:
        m = re.search(r"(\d+)\s*ft\s*(\d+)?", s, re.I)
    if not m:
        return None
    feet = int(m.group(1))
    inches = int(m.group(2) or 0)
    return round(feet * 30.48 + inches * IN_TO_CM, 1)


def parse_number(text: str | None) -> float | None:
    if text is None:
        return None
    m = re.search(r"(\d+(?:\.\d+)?)", str(text))
    return float(m.group(1)) if m else None


def parse_height_cm(text: str | None) -> float | None:
    """Prefer explicit cm/m; else ft/in. Handles '5 feet, 7 inches (170 cm)'."""
    if not text:
        return None
    s = str(text)
    m = re.search(r"(\d+(?:\.\d+)?)\s*cm", s, re.I)
    if m:
        return float(m.group(1))
    m = re.search(r"(\d+(?:\.\d+)?)\s*m\b", s, re.I)
    if m:
        meters = float(m.group(1))
        if meters < 3:  # 1.70 m, not bare inches mislabeled
            return round(meters * 100, 1)
    return parse_ft_in(s)


def parse_weight_kg(text: str | None) -> float | None:
    """Prefer explicit kg when both lb and kg appear (e.g. '123 lbs (56 kg)')."""
    if not text:
        return None
    s = str(text)
    m = re.search(r"(\d+(?:\.\d+)?)\s*kg", s, re.I)
    if m:
        return float(m.group(1))
    m = re.search(r"(\d+(?:\.\d+)?)\s*lb", s, re.I)
    if m:
        return lb_to_kg(float(m.group(1)))
    return None


def normalize_cup_letter(raw: str | None) -> str | None:
    if not raw:
        return None
    key = re.sub(r"[^a-z]", "", str(raw).strip().lower())
    if not key:
        return None
    return CUP_LETTER_ALIASES.get(key, key.upper())


def parse_bra(text: str | None) -> tuple[int | None, str | None]:
    """Parse '34F', '34DDD', '32DD' → (band, canonical_letter)."""
    if not text:
        return None, None
    m = re.search(r"(\d{2})\s*([A-Za-z]{1,3})", str(text))
    if not m:
        letter = normalize_cup_letter(text)
        return None, letter
    return int(m.group(1)), normalize_cup_letter(m.group(2))


def parse_measurements_in(text: str | None) -> dict[str, Any]:
    """Parse '34DDD-26-36' or '34-26-36' (inches)."""
    out: dict[str, Any] = {}
    if not text:
        return out
    m = re.search(
        r"(\d{2})\s*([A-Za-z]{1,3})?\s*[-–]\s*(\d{2})\s*[-–]\s*(\d{2})",
        str(text),
    )
    if not m:
        return out
    bust_in = int(m.group(1))
    cup = m.group(2)
    waist_in = int(m.group(3))
    hip_in = int(m.group(4))
    out["bust_in"] = bust_in
    out["waist_in"] = waist_in
    out["hip_in"] = hip_in
    out["bust_cm"] = in_to_cm(bust_in)
    out["waist_cm"] = in_to_cm(waist_in)
    out["hip_cm"] = in_to_cm(hip_in)
    if cup:
        out["cup_letter"] = normalize_cup_letter(cup)
        out["bra_band"] = bust_in  # common convention when band omitted separately
    return out


def implant_from_text(text: str | None) -> bool | None:
    if not text:
        return None
    t = text.lower()
    if any(x in t for x in ("fake", "enhanced", "implant", "silicone")):
        return True
    if any(x in t for x in ("natural", "real")) and "fake" not in t:
        return False
    return None


def cup_size_class(cup_letter: str | None, breast_implant: bool | None) -> str | None:
    if not cup_letter:
        return None
    letter = cup_letter.lower()
    if breast_implant is True:
        kind = "enhanced"
    elif breast_implant is False:
        kind = "natural"
    else:
        return None
    return f"{letter} cup {kind}"


def dual_units_from_metric(
    *,
    height_cm: float | None = None,
    weight_kg: float | None = None,
    bust_cm: float | None = None,
    waist_cm: float | None = None,
    hip_cm: float | None = None,
) -> dict[str, Any]:
    return {
        "height_cm": height_cm,
        "height_ft_in": cm_to_ft_in(height_cm),
        "weight_kg": weight_kg,
        "weight_lb": kg_to_lb(weight_kg),
        "bust_cm": bust_cm,
        "bust_in": cm_to_in(bust_cm) if bust_cm is not None else None,
        "waist_cm": waist_cm,
        "waist_in": cm_to_in(waist_cm) if waist_cm is not None else None,
        "hip_cm": hip_cm,
        "hip_in": cm_to_in(hip_cm) if hip_cm is not None else None,
    }


def normalize_observation(raw: dict[str, Any]) -> dict[str, Any]:
    """
    Build a normalized observation from a flat raw dict.
    Accepted raw keys (any subset): height_cm, height_text, weight_kg, weight_lb,
    weight_text, bust_cm, waist_cm, hip_cm, measurements, bra, cup, boobs,
    hair_color, eye_color, ethnicity, nationality, birth_date, body_type.
    """
    height_cm = raw.get("height_cm")
    if height_cm is None and raw.get("height_text"):
        height_cm = parse_height_cm(str(raw["height_text"]))

    weight_kg = raw.get("weight_kg")
    if weight_kg is None and raw.get("weight_lb") is not None:
        weight_kg = lb_to_kg(float(raw["weight_lb"]))
    if weight_kg is None and raw.get("weight_text"):
        weight_kg = parse_weight_kg(str(raw["weight_text"]))

    bust_cm = raw.get("bust_cm")
    waist_cm = raw.get("waist_cm")
    hip_cm = raw.get("hip_cm")
    bra_band = raw.get("bra_band")
    cup_letter = normalize_cup_letter(raw.get("cup_letter") or raw.get("cup"))

    if raw.get("bra"):
        band, letter = parse_bra(str(raw["bra"]))
        bra_band = bra_band or band
        cup_letter = cup_letter or letter

    meas = parse_measurements_in(raw.get("measurements"))
    if meas:
        bust_cm = bust_cm if bust_cm is not None else meas.get("bust_cm")
        waist_cm = waist_cm if waist_cm is not None else meas.get("waist_cm")
        hip_cm = hip_cm if hip_cm is not None else meas.get("hip_cm")
        cup_letter = cup_letter or meas.get("cup_letter")
        if bra_band is None and meas.get("bra_band") is not None:
            bra_band = meas.get("bra_band")

    implant = raw.get("breast_implant")
    if implant is None:
        implant = implant_from_text(raw.get("boobs") or raw.get("boobs_text"))

    units = dual_units_from_metric(
        height_cm=float(height_cm) if height_cm is not None else None,
        weight_kg=float(weight_kg) if weight_kg is not None else None,
        bust_cm=float(bust_cm) if bust_cm is not None else None,
        waist_cm=float(waist_cm) if waist_cm is not None else None,
        hip_cm=float(hip_cm) if hip_cm is not None else None,
    )
    # Prefer integer inches from tape when present
    if meas.get("bust_in") is not None:
        units["bust_in"] = meas["bust_in"]
    if meas.get("waist_in") is not None:
        units["waist_in"] = meas["waist_in"]
    if meas.get("hip_in") is not None:
        units["hip_in"] = meas["hip_in"]

    csc = cup_size_class(cup_letter, implant)
    return {
        **units,
        "bra_band": bra_band,
        "cup_letter": cup_letter,
        "cup_letter_raw": raw.get("cup") or raw.get("cup_letter"),
        "breast_implant": implant,
        "cup_size_class": csc,
        "hair_color": (str(raw["hair_color"]).strip().lower() if raw.get("hair_color") else None),
        "eye_color": (str(raw["eye_color"]).strip().lower() if raw.get("eye_color") else None),
        "ethnicity": raw.get("ethnicity"),
        "nationality": raw.get("nationality"),
        "birth_date": raw.get("birth_date"),
        "body_type": (str(raw["body_type"]).strip().lower() if raw.get("body_type") else None),
        "aliases": list(raw.get("aliases") or []),
    }


def conflict_matrix(
    observations: dict[str, dict[str, Any]],
    *,
    profile: dict[str, Any] | None = None,
    fields: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Compare normalized observations (+ optional PROFILE) for listed fields."""
    keys = fields or [
        "height_cm",
        "weight_kg",
        "cup_letter",
        "cup_size_class",
        "bra_band",
        "hair_color",
        "eye_color",
        "bust_in",
        "waist_in",
        "hip_in",
    ]
    rows: list[dict[str, Any]] = []
    for key in keys:
        values: dict[str, Any] = {}
        if profile is not None:
            phys = profile.get("physical") or {}
            if key == "cup_letter":
                values["PROFILE"] = phys.get("cup_letter") or (
                    parse_bra(phys.get("bra_cup") or "")[1]
                )
            elif key == "cup_size_class":
                values["PROFILE"] = phys.get("cup_size_class")
            elif key == "bra_band":
                values["PROFILE"] = parse_bra(phys.get("bra_cup") or "")[0]
            elif key in ("bust_in", "waist_in", "hip_in"):
                src = {"bust_in": "bust", "waist_in": "waist", "hip_in": "hips"}[key]
                values["PROFILE"] = phys.get(src)
            else:
                values["PROFILE"] = phys.get(key)
        for src, obs in observations.items():
            values[src] = (obs or {}).get(key)
        present = {k: v for k, v in values.items() if v is not None and v != ""}
        uniq = {str(v).lower() for v in present.values()}
        if len(uniq) <= 1:
            continue
        rows.append(
            {
                "field": key,
                "stability": "stable" if key in STABLE_FIELDS or key == "height_cm" else "mutable",
                "values": values,
                "status": "source_conflict",
            }
        )
    return rows
