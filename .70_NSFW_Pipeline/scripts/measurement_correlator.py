"""
measurement_correlator.py — Aurora math: infer missing physical measurements.

Given a partial character record, computes all derivable Aurora metrics.
Missing inputs produce null outputs — no fabrication.
stdlib only, no external dependencies.
"""
from __future__ import annotations

from pathlib import Path

# ---------------------------------------------------------------------------
# Bra cup → projection lookup tables (copied inline, not imported)
# ---------------------------------------------------------------------------

CUP_PROJECTION: dict[str, float] = {
    "A": 2.5,
    "B": 3.0,
    "C": 3.5,
    "D": 4.0,
    "DD": 4.5,
    "E": 4.5,
    "F": 5.0,
    "FF": 5.5,
    "G": 5.5,
}

BAND_ADJUSTMENTS: dict[int, float] = {
    32: +0.2,
    34:  0.0,
    36:  0.0,
    38: -0.1,
    40: -0.2,
}

# ---------------------------------------------------------------------------
# Aurora tier table — CANONICAL (WHR-based)
# Matches models.db aurora_tier column and nsfw-body prompt skill.
# Source: nsfw-body SKILL.md §1 "Aurora Tier → Uber Rendering Confidence"
# ---------------------------------------------------------------------------

AURORA_TIERS: list[dict] = [
    # Order matters — classifier selects first match. Non-overlapping WHR bands.
    {"name": "Below Range", "whr_max": 0.640},                         # whr ≤ 0.640
    {"name": "Elite",       "whr_min": 0.641, "whr_max": 0.735},       # 0.641 ≤ whr ≤ 0.735 (76.7% of DB)
    {"name": "Standard",    "whr_min": 0.736, "whr_max": 0.795},       # 0.736 ≤ whr ≤ 0.795 (12.0%)
    {"name": "Athletic",    "whr_min": 0.796},                         # whr ≥ 0.796 (3.9%)
]

# ---------------------------------------------------------------------------
# BPI-based silhouette tier (auxiliary — body-shape classification, not Aurora)
# Stored separately as `bpi_silhouette`, NOT `aurora_tier`.
# ---------------------------------------------------------------------------

BPI_SILHOUETTE_TIERS: list[dict] = [
    {"name": "Athletic",         "bpi_min": 1.2,  "bpi_max": 1.3},
    {"name": "Fashion",          "bpi_min": 1.3,  "bpi_max": 1.4},
    {"name": "Hourglass",        "bpi_min": 1.35, "bpi_max": 1.45},
    {"name": "Stylized",         "bpi_min": 1.5,  "bpi_max": 1.7},
    {"name": "Extreme-Stylized", "bpi_min": 1.7,  "bpi_max": 2.0},
    {"name": "Doll",             "bpi_min": 2.0,  "bpi_max": 2.5},
]


# ---------------------------------------------------------------------------
# Bra parsing helpers
# ---------------------------------------------------------------------------

def parse_bra_cup(bra_cup_str: str) -> tuple[int, str] | tuple[None, None]:
    """Parse '34D' → (34, 'D').  Returns (None, None) on failure."""
    if not bra_cup_str or not isinstance(bra_cup_str, str):
        return None, None
    s = bra_cup_str.strip().upper()
    # Band is the leading digits; cup is the trailing letters
    i = 0
    while i < len(s) and s[i].isdigit():
        i += 1
    band_str = s[:i]
    cup_str = s[i:]
    if not band_str or not cup_str:
        return None, None
    try:
        band = int(band_str)
    except ValueError:
        return None, None
    if cup_str not in CUP_PROJECTION:
        return None, None
    return band, cup_str


def cup_letter_to_projection(band: int, cup: str) -> float | None:
    """Estimate projection_cm from bra size."""
    base = CUP_PROJECTION.get(cup)
    if base is None:
        return None
    adjustment = BAND_ADJUSTMENTS.get(band, 0.0)
    return round(base + adjustment, 4)


# ---------------------------------------------------------------------------
# Height tier
# ---------------------------------------------------------------------------

def classify_height_tier(h: float) -> str:
    if h <= 158:
        return "H1"
    if h <= 166:
        return "H2"
    if h <= 175:
        return "H3"
    if h <= 185:
        return "H4"
    return "H5"


# ---------------------------------------------------------------------------
# Aurora tier from WHR (canonical — matches models.db aurora_tier column)
# ---------------------------------------------------------------------------

def classify_aurora_tier(whr: float) -> str | None:
    """Classify WHR into canonical Aurora tier (Elite/Standard/Athletic/Below Range)."""
    if whr is None:
        return None
    for tier in AURORA_TIERS:
        lo = tier.get("whr_min", float("-inf"))
        hi = tier.get("whr_max", float("inf"))
        if lo <= whr <= hi:
            return tier["name"]
    return None


def classify_bpi_silhouette(bpi: float) -> str | None:
    """Classify BPI into body-silhouette tier (Athletic/Fashion/Hourglass/Stylized/...)."""
    if bpi is None:
        return None
    result = None
    for tier in BPI_SILHOUETTE_TIERS:
        if bpi >= tier["bpi_min"]:
            result = tier["name"]
    return result


# ---------------------------------------------------------------------------
# Confidence grade
# ---------------------------------------------------------------------------

def _aurora_confidence_grade(
    bust: float | None,
    waist: float | None,
    hip: float | None,
    bra_cup: str | None,
) -> str:
    """
    A: bust + waist + hip all present
    B: 2 of 3 BWH + bra_cup can fill the gap
    C: bra_cup only (projection estimated, WHR/BPI partial)
    D: no measurements at all
    """
    present = sum(x is not None for x in (bust, waist, hip))
    if present == 3:
        return "A"
    if present == 2 and bra_cup:
        return "B"
    if bra_cup:
        return "C"
    return "D"


# ---------------------------------------------------------------------------
# Main correlator
# ---------------------------------------------------------------------------

def correlate(record: dict) -> dict:
    """
    Given a partial character record, compute all derivable Aurora metrics.
    Returns enriched record. Missing inputs produce null outputs — no fabrication.
    Modifies and returns a copy of the input dict.
    """
    out = dict(record)

    # Pull raw inputs
    bust: float | None = out.get("bust_cm")
    waist: float | None = out.get("waist_cm")
    hip: float | None = out.get("hip_cm")
    underbust: float | None = out.get("underbust_cm")  # available for future use
    height: float | None = out.get("height_cm")
    weight: float | None = out.get("weight_kg")
    bra_cup_raw: str | None = out.get("bra_cup")

    # ----- bra_cup parsing (always attempt) --------------------------------
    band, cup = parse_bra_cup(bra_cup_raw) if bra_cup_raw else (None, None)
    projection: float | None = None
    if band is not None and cup is not None:
        projection = cup_letter_to_projection(band, cup)

    # ----- BWH completeness flag -------------------------------------------
    bwh_missing = not all(x is not None for x in (bust, waist, hip))
    out["bwh_missing"] = bwh_missing

    # ----- BPI = bust / waist ----------------------------------------------
    bpi: float | None = None
    if bust is not None and waist is not None and waist != 0:
        bpi = round(bust / waist, 4)
    out["bpi"] = bpi

    # ----- WHR = waist / hip -----------------------------------------------
    whr: float | None = None
    if waist is not None and hip is not None and hip != 0:
        whr = round(waist / hip, 4)
    out["whr"] = whr

    # ----- BPI_G = hip / waist ---------------------------------------------
    bpi_g: float | None = None
    if hip is not None and waist is not None and waist != 0:
        bpi_g = round(hip / waist, 4)
    out["bpi_g"] = bpi_g

    # ----- BMI = weight / (height_m)^2 ------------------------------------
    bmi: float | None = None
    if weight is not None and height is not None and height != 0:
        height_m = height / 100.0
        bmi = round(weight / (height_m ** 2), 4)
    out["bmi"] = bmi

    # ----- WHtR = waist / height -------------------------------------------
    whtr: float | None = None
    if waist is not None and height is not None and height != 0:
        whtr = round(waist / height, 4)
    out["whtr"] = whtr

    # ----- Curve Index = ((bust-waist) + (hip-waist)) / waist --------------
    curve_index: float | None = None
    if bust is not None and waist is not None and hip is not None and waist != 0:
        curve_index = round(((bust - waist) + (hip - waist)) / waist, 4)
    out["curve_index"] = curve_index

    # ----- Aurora tier from WHR (canonical — matches models.db) -----------
    out["aurora_tier"] = classify_aurora_tier(whr) if whr is not None else None

    # ----- BPI silhouette (auxiliary body-shape label) --------------------
    out["bpi_silhouette"] = classify_bpi_silhouette(bpi) if bpi is not None else None

    # ----- Height tier -----------------------------------------------------
    height_tier: str | None = None
    if height is not None:
        height_tier = classify_height_tier(height)
    out["height_tier"] = height_tier

    # ----- Confidence grade ------------------------------------------------
    out["aurora_confidence_grade"] = _aurora_confidence_grade(bust, waist, hip, bra_cup_raw)

    return out


# ---------------------------------------------------------------------------
# Module self-location (required by rules)
# ---------------------------------------------------------------------------

_HERE = Path(__file__).resolve().parent
