#!/usr/bin/env python3
"""Read-only RLY population, body-hypothesis, and psychometric alignment review.

Stdlib-only. Cross-references the 78 active adult hub profiles, frozen author
cards, psychometrics, Round 1 bust-baseline eye reads, prompt alignments, and
the voice roster. Proposed heights, WHR, band, and cup values are pre-HITL
agent hypotheses. They are not canon overwrites, not author-card edits, and
not Atlas Stage-1 mathematical measurements.

Usage:
    python scripts/rly_population_review.py build
    python scripts/rly_population_review.py validate
    python scripts/rly_population_review.py summary
    python scripts/rly_population_review.py emit-pass-v2
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import rly_analysis_history  # noqa: E402
from rly_active_roster import ACTIVE_COUNT, ARCHIVED_UNDER_21, is_archived_slug  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[1]
RLY_DIR = REPO_ROOT / "docs" / "rly"
PROFILE_DIR = RLY_DIR / "profiles"
SHELF = REPO_ROOT / "Models" / "loras" / "Krea2" / "characters" / "RLY_Thot"
PSYCH_PATH = RLY_DIR / "psychometrics.json"
ALIGN_PATH = RLY_DIR / "prompt_alignments.json"
VOICE_PATH = RLY_DIR / "voice_roster.json"
BASELINE_DIR = RLY_DIR / "bust_baseline" / "batches"
JSON_PATH = RLY_DIR / "population_alignment.json"
MD_PATH = RLY_DIR / "population_alignment.md"
PASS_V2_ID = "2026-12-22T0045-band-skeleton-v2"
PASS_V2_JSON = RLY_DIR / "analysis" / "passes" / f"{PASS_V2_ID}.json"
PASS_V2_MD = RLY_DIR / "reviews" / f"{PASS_V2_ID}-report.md"
PASS_V2_MEASURED_AT = "2026-12-22T00:45:00-05:00"
PASS_V2_KIND = "band_skeleton_v2"
PASS_V2_SCHEMA = "rly.analysis_pass.v1"

SCHEMA_CONST = "rly.population_alignment.v1"
EVIDENCE_SOURCE = "holistic_agent_review"
EVIDENCE_SOURCE_V2 = "skeleton_band_v2_review"
HYPOTHESIS_STATUS = "estimated_hypothesis"
V2_DISCLAIMER = (
    "Skeleton-anchored band/cup estimates in this pass are pre-HITL agent "
    "hypotheses to assist human review. Band stays locked to waist, ribcage, "
    "and frame. Cup volume does not grow the skeleton. They are NOT canon "
    "overwrites, NOT author card edits, and NOT Atlas Stage-1 mathematical "
    "measurements. The frozen v1 snapshot in docs/rly/population_alignment.json "
    "is unchanged."
)
FROZEN_V1_PATHS = frozenset(
    {
        JSON_PATH.resolve(),
        MD_PATH.resolve(),
        (RLY_DIR / "analysis" / "passes" / "2026-12-21T2311-bust-eval.json").resolve(),
        (RLY_DIR / "analysis" / "index.json").resolve(),
    }
)
DISCLAIMER = (
    "Estimated/proposed body measurements in this report are pre-HITL agent "
    "hypotheses to assist human review. They are NOT canon overwrites, NOT "
    "author card edits, and NOT Atlas Stage-1 mathematical measurements."
)

TEMPLATE_SEAMS = (
    "normal phone pace",
    "sounds like:",
    "local radio",
    "pays rent or housing from current work",
    "ordinary, not crushing",
    "no pet right now",
    "falls back on being",
    "a local spot in",
    "5'6\"",
)

ATHLETIC_GYM = frozenset(
    {
        "ballet daily",
        "swim practice",
        "boxing most days",
        "club training",
        "daily training",
        "volleyball training",
        "surf training",
        "surf and skate",
        "riding and training",
        "yoga daily",
        "regular training",
        "training",
        "shop strength",
    }
)
ATHLETIC_PATTERNS = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\bballet\b",
        r"\bballerina\b",
        r"\bgymnast(?:ics)?\b",
        r"\bswim(?:ming|mer)?\b",
        r"\bbox(?:ing|er)\b",
        r"\bfootballer\b",
        r"\bvolleyball\b",
        r"\bsurf(?:er|ing)?\b",
        r"\bskat(?:e|ing|er)\b",
        r"\byoga\b",
        r"\bclimb(?:ing|er)?\b",
        r"\bski(?:ing)?\b",
        r"\brow(?:ing|er)\b",
        r"\bathlete\b",
        r"\bathletic\b",
        r"\bfencing\b",
        r"\bbull rid",
        r"\bbasketball\b",
    )
)
NON_ATHLETIC_SURF = re.compile(r"couch-surf", re.IGNORECASE)
COMMENTARY_ONLY = re.compile(r"\bcommentat", re.IGNORECASE)
COARSE_ETHNICITY = frozenset(
    {
        "mixed",
        "asian",
        "latin american",
        "african american",
        "south asian",
        "unknown",
        "",
    }
)
DYED_HAIR_MARKERS = ("pink", "blue", "purple", "streak", "green", "red and")
HEIGHT_RE = re.compile(r"(\d)\s*'\s*(\d{1,2})")
CUP_RE = re.compile(r"^(\d{2})([A-Z]+)$")
BIG_FIVE = ("openness", "conscientiousness", "extraversion", "agreeableness", "neuroticism")
DESIRE_AXES = ("dominance", "novelty", "romance", "exhibition", "intensity")
BUST_ACTIONS = ("scale_larger", "slightly_smaller", "hold_adjust_shape")
HANG_TARGETS = (
    "natural_soft",
    "natural_full_drop",
    "relaxed_heavy_drop",
    "athletic_supported_natural",
)
CONFIDENCE_BANDS = ("high", "medium", "low", "below_floor")


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def write_json(path: Path, payload: Any) -> None:
    write_text(path, json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _as_list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _lower(value: Any) -> str:
    return _text(value).lower()


def _round2(value: float) -> float:
    return round(float(value) + 0.0, 2)


def _mean(values: list[float]) -> float | None:
    if not values:
        return None
    return _round2(sum(values) / len(values))


def _median(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return _round2(ordered[mid])
    return _round2((ordered[mid - 1] + ordered[mid]) / 2.0)


def _sd(values: list[float]) -> float | None:
    if len(values) < 2:
        return 0.0 if values else None
    mean = sum(values) / len(values)
    var = sum((item - mean) ** 2 for item in values) / (len(values) - 1)
    return _round2(math.sqrt(var))


def _stats(values: list[float]) -> dict[str, Any]:
    if not values:
        return {"n": 0, "mean": None, "sd": None, "min": None, "max": None}
    return {
        "n": len(values),
        "mean": _mean(values),
        "sd": _sd(values),
        "min": _round2(min(values)),
        "max": _round2(max(values)),
    }


def _counts(values: list[str]) -> dict[str, int]:
    counter = Counter(item if item else "unknown" for item in values)
    return dict(sorted(counter.items(), key=lambda pair: (-pair[1], pair[0])))


def load_profiles(profile_dir: Path | None = None) -> list[dict[str, Any]]:
    directory = profile_dir or PROFILE_DIR
    rows: list[dict[str, Any]] = []
    for path in sorted(directory.glob("*_profile.json")):
        payload = load_json(path)
        if not isinstance(payload, dict):
            continue
        slug = _lower(payload.get("slug") or path.name.replace("_profile.json", ""))
        if is_archived_slug(slug):
            continue
        rows.append(payload)
    rows.sort(key=lambda item: _lower(item.get("slug")))
    return rows


def load_author_card(name: str, shelf: Path | None = None) -> dict[str, Any]:
    path = (shelf or SHELF) / name / "character.json"
    if not path.is_file():
        return {}
    payload = load_json(path)
    return payload if isinstance(payload, dict) else {}


def load_baseline_reads(batch_dir: Path | None = None) -> dict[str, dict[str, Any]]:
    directory = batch_dir or BASELINE_DIR
    reads: dict[str, dict[str, Any]] = {}
    if not directory.is_dir():
        return reads
    for path in sorted(directory.glob("batch_*.json")):
        payload = load_json(path)
        stills = _as_list(_as_dict(payload).get("stills"))
        for still in stills:
            row = _as_dict(still)
            slug = _lower(row.get("slug"))
            if not slug or is_archived_slug(slug):
                continue
            reads[slug] = {
                "batch_id": row.get("batch_id") or payload.get("batch_id"),
                "author": _as_dict(row.get("author")),
                "baseline_read": _as_dict(row.get("baseline_read")),
            }
    return reads


def index_by_slug(rows: list[Any]) -> dict[str, dict[str, Any]]:
    indexed: dict[str, dict[str, Any]] = {}
    for row in rows:
        item = _as_dict(row)
        slug = _lower(item.get("slug"))
        if slug and not is_archived_slug(slug):
            indexed[slug] = item
    return indexed


def parse_height_inches(raw: str) -> int | None:
    match = HEIGHT_RE.search(raw or "")
    if not match:
        return None
    feet = int(match.group(1))
    inches = int(match.group(2))
    if inches >= 12:
        return None
    return feet * 12 + inches


def is_template_height(raw: str) -> bool:
    inches = parse_height_inches(raw)
    return inches == 66 or "5'6\"" in (raw or "")


def normalize_hair(raw: str) -> str:
    text = _lower(raw)
    if not text:
        return "unknown"
    if any(marker in text for marker in ("pink", "blue", "purple", "green")) or "streak" in text:
        return "dyed_or_multicolor"
    if "red" in text or "auburn" in text or "ginger" in text:
        return "red"
    if "blonde" in text or "blond" in text:
        return "blonde"
    if "black" in text:
        return "black"
    if "brown" in text:
        return "brown"
    return text.replace(" ", "_")


def normalize_eye(raw: str) -> str:
    text = _lower(raw)
    if not text:
        return "unknown"
    if "blue" in text:
        return "blue"
    if "green" in text:
        return "green"
    if "hazel" in text:
        return "hazel"
    if "brown" in text or "dark" in text:
        return "brown"
    return text.replace(" ", "_")


def normalize_skin(raw: str) -> str:
    text = _lower(raw)
    if not text:
        return "unknown"
    if "deep" in text or text == "dark" or "brown" in text:
        return "dark"
    if "tan" in text or "olive" in text:
        return "tan"
    if "medium" in text:
        return "medium"
    if "fair" in text:
        return "fair"
    if "light" in text or "pale" in text:
        return "light"
    return text.replace(" ", "_")


def normalize_ethnicity(raw: str) -> str:
    text = _lower(raw)
    mapping = {
        "white/caucasian": "white_caucasian",
        "caucasian": "white_caucasian",
        "white": "white_caucasian",
        "african american": "african_american",
        "latin american": "latin_american",
        "south asian": "south_asian",
        "asian": "asian",
        "mixed": "mixed",
    }
    if text in mapping:
        return mapping[text]
    if not text:
        return "unknown"
    return text.replace("/", "_").replace(" ", "_")


def is_coarse_appearance(hair_raw: str, ethnicity_raw: str, appearance_clause: str) -> bool:
    hair = _lower(hair_raw)
    ethnicity = _lower(ethnicity_raw)
    clause = _lower(appearance_clause)
    if ethnicity in COARSE_ETHNICITY:
        return True
    if any(marker in hair for marker in DYED_HAIR_MARKERS):
        return True
    if clause.startswith("trigger "):
        return True
    return False


def flatten_profile_text(profile: dict[str, Any], card: dict[str, Any]) -> str:
    chunks: list[str] = []

    def walk(value: Any) -> None:
        if isinstance(value, dict):
            for item in value.values():
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)
        elif value is not None:
            chunks.append(str(value))

    walk(profile)
    identity = _as_dict(card.get("identity"))
    walk(identity.get("biography"))
    walk(identity.get("summary"))
    return "\n".join(chunks)


def detect_template_seams(blob: str) -> list[str]:
    found: list[str] = []
    haystack = blob.lower()
    for seam in TEMPLATE_SEAMS:
        needle = seam.lower()
        if needle in haystack:
            found.append(seam)
    return found


def lifestyle_blob(profile: dict[str, Any], card: dict[str, Any]) -> str:
    lifestyle = _as_dict(profile.get("lifestyle"))
    lived = _as_dict(profile.get("lived"))
    habits = _as_dict(lived.get("habits"))
    parts = [
        _text(lifestyle.get("profession")),
        _text(lifestyle.get("daily_life")),
        _text(habits.get("gym")),
        " ".join(_text(item) for item in _as_list(profile.get("hobbies"))),
        _text(profile.get("personality")),
        _text(profile.get("vibe")),
        " ".join(_text(item) for item in _as_list(_as_dict(card.get("identity")).get("biography"))),
    ]
    return " ".join(parts).lower()


def is_athletic_persona(profile: dict[str, Any], card: dict[str, Any]) -> bool:
    gym = _lower(_as_dict(_as_dict(profile.get("lived")).get("habits")).get("gym"))
    if gym in ATHLETIC_GYM:
        return True
    blob = lifestyle_blob(profile, card)
    cleaned = NON_ATHLETIC_SURF.sub(" ", blob)
    if COMMENTARY_ONLY.search(cleaned) and not re.search(
        r"\b(footballer|plays football|playing football)\b", cleaned
    ):
        cleaned = re.sub(r"\bfootball\b", " ", cleaned)
    return any(pattern.search(cleaned) for pattern in ATHLETIC_PATTERNS)


def estimate_height(
    *,
    raw_height: str,
    ethnicity_bucket: str,
    frame_hint: str,
    athletic: bool,
    profession: str,
    birthplace: str,
) -> tuple[int, str]:
    parsed = parse_height_inches(raw_height)
    if parsed is not None and not is_template_height(raw_height):
        return parsed, "authored_specific"
    profession_l = profession.lower()
    birth_l = birthplace.lower()
    inches = 66
    if ethnicity_bucket in {"asian", "south_asian"}:
        inches = 64
    if any(token in birth_l for token in ("sweden", "stockholm", "norway", "denmark", "finland", "netherlands")):
        inches = 68
    if any(token in profession_l for token in ("model", "volleyball", "swim")):
        inches = max(inches, 68)
    if athletic and inches < 67:
        inches = 67
    if frame_hint in {"petite", "slim"} and ethnicity_bucket in {"asian", "south_asian"}:
        inches = min(inches, 63)
    if "ballerina" in profession_l or "ballet" in profession_l:
        inches = min(inches, 65)
    return inches, "estimated_hypothesis" if parsed is None or is_template_height(raw_height) else "authored_specific"


def propose_frame_build(
    *,
    body_type: str,
    athletic: bool,
    height_in: int,
    ethnicity_bucket: str,
) -> str:
    body = _lower(body_type)
    if height_in <= 64 and not athletic:
        return "petite"
    if athletic and height_in >= 68:
        return "tall_athletic"
    if athletic:
        return "athletic"
    if body == "slim":
        return "slim"
    if body in {"curvy", "voluptuous"}:
        return "voluptuous" if body == "voluptuous" else "curvy"
    if body == "hourglass":
        return "curvy"
    if ethnicity_bucket in {"asian", "south_asian"} and height_in <= 65:
        return "slim"
    return "average"


def propose_whr(frame_build: str) -> tuple[str, float, str]:
    table = {
        "petite": ("0.70–0.74", 0.72, "petite frame; modest waist-hip contrast"),
        "slim": ("0.72–0.76", 0.74, "slim author/build; narrower hip shelf"),
        "athletic": ("0.70–0.75", 0.73, "athletic training; firmer waist, moderate hips"),
        "tall_athletic": ("0.71–0.75", 0.73, "tall athletic frame; longer torso, moderate WHR"),
        "average": ("0.72–0.76", 0.74, "average untyped build"),
        "curvy": ("0.68–0.72", 0.70, "hourglass/curvy author silhouette"),
        "voluptuous": ("0.66–0.70", 0.68, "fuller hip and bust hypothesis"),
    }
    return table.get(frame_build, table["average"])


def propose_waist_hips(height_in: int, frame_build: str, whr_mid: float) -> tuple[int, int]:
    waist_factor = {
        "petite": 0.36,
        "slim": 0.36,
        "athletic": 0.37,
        "tall_athletic": 0.37,
        "average": 0.38,
        "curvy": 0.37,
        "voluptuous": 0.38,
    }.get(frame_build, 0.38)
    waist = max(22, min(34, int(round(height_in * waist_factor))))
    hips = max(waist + 4, int(round(waist / whr_mid)))
    return waist, hips


def propose_band(height_in: int, frame_build: str) -> str:
    """v1 band heuristic. Kept so the frozen population_alignment snapshot rebuilds."""
    if frame_build == "petite" or height_in <= 63:
        return "30"
    if frame_build in {"slim", "athletic"} and height_in <= 67:
        return "32"
    if frame_build == "tall_athletic":
        return "34"
    if frame_build == "voluptuous" or (frame_build == "curvy" and height_in >= 68):
        return "36"
    if frame_build == "curvy":
        return "34"
    if height_in >= 68:
        return "34"
    return "32"


def estimate_band_from_skeleton(waist_in: int, height_in: int, frame_build: str) -> str:
    """Anchor band to waist/ribcage. Cup volume and bust_action do not change band.

    A 25-inch waist pairs with a 30/32 band, never 36. Petite or short frames
    take the smaller of that pair. Height may nudge a 24-25 inch waist from 30
    to 32; it does not skip two band sizes.
    """
    waist = int(waist_in)
    height = int(height_in)
    frame = _lower(frame_build)
    compact = frame in {"petite", "slim"} or height <= 64

    if waist <= 23:
        band = 30
    elif waist <= 25:
        band = 30 if compact else 32
    elif waist <= 27:
        band = 32
    elif waist <= 29:
        band = 34
    elif waist <= 32:
        band = 36
    else:
        band = 38

    # Hard skeleton caps. Cup volume never lifts these.
    if waist <= 25:
        band = min(band, 32)
    elif waist <= 27:
        band = min(band, 34)
    if band % 2:
        band += 1
    return str(max(30, min(38, band)))


def recommend_bust_action(
    *,
    author_size: str,
    body_type: str,
    frame_build: str,
    athletic: bool,
    slim: bool,
    petite: bool,
) -> str:
    size = _lower(author_size)
    compact = athletic or slim or petite or frame_build in {
        "petite",
        "slim",
        "athletic",
        "tall_athletic",
    }
    if compact:
        return "slightly_smaller"
    if size in {"large", "medium"}:
        return "hold_adjust_shape"
    if size == "small" and _lower(body_type) in {"hourglass", "curvy", ""}:
        return "scale_larger"
    if size == "small":
        return "slightly_smaller"
    return "hold_adjust_shape"


def recommend_cup(band: str, action: str, author_size: str, frame_build: str) -> str:
    size = _lower(author_size)
    if action == "slightly_smaller":
        cup = "C" if band in {"32", "34"} else "B"
        if frame_build in {"athletic", "tall_athletic"} and band in {"32", "34"}:
            cup = "C"
        return f"{band}{cup}"
    if action == "hold_adjust_shape":
        if size == "large" or frame_build in {"curvy", "voluptuous"}:
            cup = "D"
        else:
            cup = "C"
        return f"{band}{cup}"
    cup = "D" if frame_build in {"curvy", "voluptuous"} else "C"
    return f"{band}{cup}"


def recommend_hang(action: str, frame_build: str, author_size: str) -> str:
    if frame_build in {"athletic", "tall_athletic"}:
        return "athletic_supported_natural"
    if action == "slightly_smaller" or frame_build in {"petite", "slim"}:
        return "natural_soft"
    if action == "hold_adjust_shape" and _lower(author_size) == "large":
        return "relaxed_heavy_drop"
    if action == "scale_larger":
        return "natural_full_drop"
    return "natural_soft"


def hang_notes(hang: str, action: str) -> tuple[str, str]:
    pole = {
        "athletic_supported_natural": "Keep pole modest and supported; avoid a long empty upper slope.",
        "relaxed_heavy_drop": "Allow a longer natural pole so the lower curve can carry the authored large class.",
        "natural_full_drop": "Let the pole lengthen slightly so added volume sits on the lower curve.",
        "natural_soft": "Keep a short-to-medium pole with a soft, unforced drop.",
    }[hang]
    imf = {
        "slightly_smaller": "IMF should stay visible but not carved; volume stays proportionate to the ribcage.",
        "hold_adjust_shape": "Hold size; define IMF and lower-curve fullness rather than adding more volume.",
        "scale_larger": "Add only enough lower-curve fullness for a natural C/D read; keep IMF readable.",
    }[action]
    return pole, imf


def build_rationale(
    *,
    name: str,
    action: str,
    profession: str,
    frame_build: str,
    author_size: str,
    athletic: bool,
    r1_size: str,
    r1_delta: str,
    cup_est: str,
) -> str:
    job = profession or "unspecified work"
    size = author_size or "unrecorded"
    bits = [
        f"{name} reads as a {frame_build} frame in {job}.",
        f"Author bust class is {size}.",
    ]
    if athletic:
        bits.append("Lifestyle includes regular athletic or dance training.")
    if r1_size:
        bits.append(f"Round 1 size read {r1_size}" + (f" ({r1_delta})" if r1_delta else "") + ".")
    if action == "slightly_smaller":
        bits.append(
            f"A house-large baseline looks heavy on this frame; propose {cup_est} with natural support."
        )
    elif action == "scale_larger":
        bits.append(
            f"Hourglass/curvy non-athletic frame can carry fuller natural volume than the author class; propose {cup_est}."
        )
    else:
        bits.append(
            f"Size class is already close; keep {cup_est} and spend the pass on hang, pole, and IMF."
        )
    return " ".join(bits)


def collect_contradictions(
    *,
    profile: dict[str, Any],
    card: dict[str, Any],
    alignment: dict[str, Any],
    voice: dict[str, Any],
    author_size: str,
    appearance_clause: str,
) -> list[str]:
    items: list[str] = []
    prompt_body = _as_dict(profile.get("prompt_body"))
    veil_target = _as_dict(prompt_body.get("veil_target"))
    identity_body = _text(_as_dict(profile.get("prompt_clauses")).get("body"))
    veil_body = _text(alignment.get("veil_body_clause") or _as_dict(card.get("veil")).get("body_clause"))
    if author_size and _lower(veil_target.get("bust_size_class")) and _lower(author_size) != _lower(
        veil_target.get("bust_size_class")
    ):
        items.append("author_bust_vs_veil_target")
    if identity_body and veil_body and identity_body != veil_body:
        items.append("identity_body_vs_veil_body")
    visual = _lower(voice.get("visual_alignment") or _as_dict(_as_dict(profile.get("lived")).get("voice")).get("visual_alignment"))
    if visual and visual != "aligned":
        items.append(f"visual_alignment:{visual}")
    if _lower(appearance_clause).startswith("trigger "):
        items.append("appearance_clause_trigger_only")
    if not author_size:
        items.append("missing_author_bust_size_class")
    face = card.get("face")
    if not isinstance(face, dict) or not isinstance(face.get("vlm_qualitative"), dict):
        items.append("missing_author_vlm_face")
    bio = " ".join(_text(item) for item in _as_list(_as_dict(card.get("identity")).get("biography"))).lower()
    ethnicity = _lower(_as_dict(_as_dict(card.get("physical")).get("appearance")).get("ethnicity_impression"))
    if "mexico" in bio and "caucasian" in ethnicity:
        items.append("bio_origin_vs_coarse_ethnicity_label")
    if "jamaica" in bio and "african american" in ethnicity:
        items.append("bio_origin_vs_coarse_ethnicity_label")
    return items


def score_confidence(
    *,
    has_vlm_face: bool,
    author_size: str,
    lock_status: str,
    identity_holds: str,
    height_source: str,
    seams: list[str],
    coarse_label: bool,
) -> tuple[float, str, dict[str, Any]]:
    score = 1.00
    penalties: list[dict[str, Any]] = []

    def apply(reason: str, amount: float) -> None:
        nonlocal score
        if amount <= 0:
            return
        score -= amount
        penalties.append({"reason": reason, "delta": _round2(-amount)})

    if not has_vlm_face:
        apply("missing_author_vlm_face", 0.20)
    if not author_size:
        apply("missing_author_bust_size_class", 0.12)
    if _lower(lock_status) == "blocked":
        apply("lock_status_blocked", 0.10)
    holds = _lower(identity_holds)
    if holds == "no":
        apply("round1_identity_no", 0.18)
    elif holds == "partial":
        apply("round1_identity_partial", 0.08)
    if height_source == "template_default_5_6" or height_source == "estimated_hypothesis":
        if height_source == "template_default_5_6":
            apply("height_template_default_5_6", 0.08)
    seam_penalty = min(0.16, 0.02 * len(seams))
    if seam_penalty:
        apply("template_seams", seam_penalty)
    if coarse_label:
        apply("coarse_or_ambiguous_appearance_label", 0.05)
    clamped = max(0.05, min(1.00, score))
    value = _round2(clamped)
    if value >= 0.85:
        band = "high"
    elif value >= 0.65:
        band = "medium"
    elif value >= 0.40:
        band = "low"
    else:
        band = "below_floor"
    breakdown = {
        "start": 1.00,
        "penalties": penalties,
        "unclamped": _round2(score),
        "clamped": value,
    }
    return value, band, breakdown


def look_from_sources(
    card: dict[str, Any],
    profile: dict[str, Any],
    alignment: dict[str, Any],
    baseline: dict[str, Any],
) -> dict[str, Any]:
    appearance = _as_dict(_as_dict(card.get("physical")).get("appearance"))
    clause = _text(
        alignment.get("appearance_clause")
        or _as_dict(card.get("veil")).get("appearance_clause")
        or _as_dict(profile.get("prompt_clauses")).get("appearance")
    )
    notes = _text(_as_dict(baseline.get("baseline_read")).get("notes"))
    hair_raw = _text(appearance.get("hair_color"))
    eye_raw = _text(appearance.get("eye_color"))
    skin_raw = _text(appearance.get("skin_tone"))
    ethnicity_raw = _text(appearance.get("ethnicity_impression"))
    if not hair_raw:
        for token, label in (
            ("blonde", "blonde"),
            ("brown", "brown"),
            ("black", "black"),
            ("red", "red"),
        ):
            if token in clause.lower() or token in notes.lower():
                hair_raw = label
                break
    if not skin_raw:
        for token in ("fair", "light", "medium", "tan", "dark"):
            if token in clause.lower() or token in notes.lower():
                skin_raw = token
                break
    if not eye_raw:
        for token in ("blue", "green", "brown", "hazel"):
            if f"{token} eyes" in clause.lower():
                eye_raw = token
                break
    face = card.get("face")
    has_vlm = isinstance(face, dict) and isinstance(face.get("vlm_qualitative"), dict)
    ethnicity_bucket = normalize_ethnicity(ethnicity_raw)
    return {
        "hair_color": {"bucket": normalize_hair(hair_raw), "raw": hair_raw or None},
        "eye_color": {"bucket": normalize_eye(eye_raw), "raw": eye_raw or None},
        "skin_tone": {"bucket": normalize_skin(skin_raw), "raw": skin_raw or None},
        "ethnicity_label": {
            "bucket": ethnicity_bucket,
            "raw": ethnicity_raw or None,
            "coarse": ethnicity_bucket
            in {"mixed", "asian", "latin_american", "african_american", "south_asian", "unknown"},
            "note": "Author ethnicity labels are coarse VLM impressions, not census categories.",
        },
        "author_body_type": appearance.get("body_type_reported"),
        "author_bust_size_class": appearance.get("bust_size_class"),
        "author_bust_shape_hang": appearance.get("bust_shape_hang"),
        "author_breast_status": appearance.get("breast_status_reported"),
        "has_vlm_face": has_vlm,
        "appearance_clause": clause or None,
        "coarse_appearance": is_coarse_appearance(hair_raw, ethnicity_raw, clause),
    }


def propose_body_profile(
    *,
    profile: dict[str, Any],
    card: dict[str, Any],
    look: dict[str, Any],
    baseline_read: dict[str, Any],
) -> dict[str, Any]:
    lived = _as_dict(profile.get("lived"))
    presence = _as_dict(lived.get("presence"))
    raw_height = _text(presence.get("height"))
    lifestyle = _as_dict(profile.get("lifestyle"))
    profession = _text(lifestyle.get("profession"))
    birthplace = _text(_as_dict(profile.get("vitals")).get("birthplace"))
    athletic = is_athletic_persona(profile, card)
    body_type = _text(look.get("author_body_type"))
    slim = _lower(body_type) == "slim"
    ethnicity_bucket = _text(_as_dict(look.get("ethnicity_label")).get("bucket"))
    parsed = parse_height_inches(raw_height)
    template = is_template_height(raw_height)
    if parsed is not None and not template:
        height_in = parsed
        height_source = "authored_specific"
    else:
        height_in, estimated_source = estimate_height(
            raw_height=raw_height,
            ethnicity_bucket=ethnicity_bucket,
            frame_hint="slim" if slim else "",
            athletic=athletic,
            profession=profession,
            birthplace=birthplace,
        )
        height_source = "template_default_5_6" if template or parsed == 66 else estimated_source
        if height_source == "template_default_5_6":
            # Keep the authored default visible, but still emit a plausible estimate.
            estimated, _ = estimate_height(
                raw_height="",
                ethnicity_bucket=ethnicity_bucket,
                frame_hint="slim" if slim else "",
                athletic=athletic,
                profession=profession,
                birthplace=birthplace,
            )
            height_in = estimated
    petite = height_in <= 64
    frame_build = propose_frame_build(
        body_type=body_type,
        athletic=athletic,
        height_in=height_in,
        ethnicity_bucket=ethnicity_bucket,
    )
    whr_range, whr_mid, whr_basis = propose_whr(frame_build)
    waist, hips = propose_waist_hips(height_in, frame_build, whr_mid)
    band = propose_band(height_in, frame_build)
    author_size = _text(look.get("author_bust_size_class"))
    action = recommend_bust_action(
        author_size=author_size,
        body_type=body_type,
        frame_build=frame_build,
        athletic=athletic,
        slim=slim,
        petite=petite,
    )
    cup_est = recommend_cup(band, action, author_size, frame_build)
    hang = recommend_hang(action, frame_build, author_size)
    pole_note, imf_note = hang_notes(hang, action)
    rationale = build_rationale(
        name=_text(profile.get("name")),
        action=action,
        profession=profession,
        frame_build=frame_build,
        author_size=author_size,
        athletic=athletic,
        r1_size=_text(baseline_read.get("size_read")),
        r1_delta=_text(baseline_read.get("size_delta")),
        cup_est=cup_est,
    )
    return {
        "status": HYPOTHESIS_STATUS,
        "evidence_source": EVIDENCE_SOURCE,
        "height_raw": raw_height or None,
        "height_in_est": height_in,
        "height_source": height_source,
        "athletic_persona": athletic,
        "frame_build": frame_build,
        "whr_estimate": whr_range,
        "whr_mid": whr_mid,
        "whr_basis": whr_basis,
        "waist_in_est": waist,
        "hips_in_est": hips,
        "band_est": band,
        "cup_est": cup_est,
        "bust_action": action,
        "recommended_hang_target": hang,
        "recommended_pole_note": pole_note,
        "recommended_imf_note": imf_note,
        "rationale": rationale,
        "atlas_stage1": False,
        "canon_overwrite": False,
    }


def build_character_card(
    profile: dict[str, Any],
    *,
    psych: dict[str, Any],
    alignment: dict[str, Any],
    voice: dict[str, Any],
    baseline: dict[str, Any],
    card: dict[str, Any],
) -> dict[str, Any]:
    slug = _lower(profile.get("slug"))
    vitals = _as_dict(profile.get("vitals"))
    look = look_from_sources(card, profile, alignment, baseline)
    baseline_read = _as_dict(baseline.get("baseline_read"))
    proposed = propose_body_profile(
        profile=profile, card=card, look=look, baseline_read=baseline_read
    )
    blob = flatten_profile_text(profile, card)
    seams = detect_template_seams(blob)
    contradictions = collect_contradictions(
        profile=profile,
        card=card,
        alignment=alignment,
        voice=voice,
        author_size=_text(look.get("author_bust_size_class")),
        appearance_clause=_text(look.get("appearance_clause")),
    )
    health_status = _lower(_as_dict(profile.get("health")).get("status"))
    service_status = _lower(_as_dict(profile.get("service")).get("status"))
    confidence, band, breakdown = score_confidence(
        has_vlm_face=bool(look.get("has_vlm_face")),
        author_size=_text(look.get("author_bust_size_class")),
        lock_status=_text(alignment.get("lock_status")),
        identity_holds=_text(baseline_read.get("identity_holds")),
        height_source=_text(proposed.get("height_source")),
        seams=seams,
        coarse_label=bool(look.get("coarse_appearance")),
    )
    desire = _as_dict(psych.get("desire"))
    return {
        "slug": slug,
        "name": profile.get("name"),
        "status": HYPOTHESIS_STATUS,
        "evidence_source": EVIDENCE_SOURCE,
        "demographics": {
            "age_years": vitals.get("age_years"),
            "age_bracket": vitals.get("age_bracket")
            or _as_dict(_as_dict(card.get("physical")).get("appearance")).get(
                "age_bracket_impression"
            )
            or (
                "20s"
                if isinstance(vitals.get("age_years"), int) and 20 <= vitals.get("age_years") <= 29
                else None
            ),
            "sister": _as_dict(profile.get("veil_bond")).get("sister"),
            "mbti": _as_dict(profile.get("mbti")).get("type") or psych.get("mbti"),
            "social_style": _as_dict(profile.get("social")).get("style") or psych.get("social_style"),
            "lifestyle_class": _as_dict(profile.get("lifestyle")).get("class"),
            "has_health_layer": health_status not in {"", "none"},
            "has_service_layer": service_status not in {"", "none"},
            "profession": _as_dict(profile.get("lifestyle")).get("profession"),
        },
        "look": look,
        "voice": {
            "accent": voice.get("accent"),
            "tts_language": voice.get("tts_language"),
            "visual_alignment": voice.get("visual_alignment"),
        },
        "lock_status": alignment.get("lock_status"),
        "round1_baseline": {
            "identity_holds": baseline_read.get("identity_holds"),
            "size_read": baseline_read.get("size_read"),
            "size_delta": baseline_read.get("size_delta"),
            "hang_read": baseline_read.get("hang_read"),
            "imf_read": baseline_read.get("imf_read"),
            "notes": baseline_read.get("notes"),
        },
        "proposed_body": proposed,
        "psychometrics": {
            "big_five": psych.get("big_five"),
            "mbti_axes": psych.get("mbti_axes"),
            "social": psych.get("social"),
            "desire": desire,
        },
        "template_seams": {"count": len(seams), "seams": seams},
        "contradictions": {"count": len(contradictions), "items": contradictions},
        "pre_hitl_confidence": confidence,
        "confidence_band": band,
        "confidence_breakdown": breakdown,
    }


def _group_numeric(
    cards: list[dict[str, Any]],
    key_fn,
    value_fn,
) -> dict[str, Any]:
    grouped: dict[str, list[float]] = defaultdict(list)
    for card in cards:
        key = _text(key_fn(card)) or "unknown"
        value = value_fn(card)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            grouped[key].append(float(value))
    return {key: _stats(vals) for key, vals in sorted(grouped.items())}


def _hold_rate(cards: list[dict[str, Any]], key_fn) -> dict[str, Any]:
    grouped: dict[str, Counter[str]] = defaultdict(Counter)
    for card in cards:
        key = _text(key_fn(card)) or "unknown"
        holds = _lower(_as_dict(card.get("round1_baseline")).get("identity_holds")) or "missing"
        grouped[key][holds] += 1
        grouped[key]["n"] += 1
    report: dict[str, Any] = {}
    for key, counter in sorted(grouped.items()):
        n = int(counter.get("n", 0))
        yes = int(counter.get("yes", 0))
        report[key] = {
            "n": n,
            "yes": yes,
            "partial": int(counter.get("partial", 0)),
            "no": int(counter.get("no", 0)),
            "hold_rate": _round2(yes / n) if n else None,
        }
    return report


def _height_bin(inches: int) -> str:
    if inches <= 63:
        return "<=63"
    if inches <= 65:
        return "64-65"
    if inches <= 67:
        return "66-67"
    if inches <= 69:
        return "68-69"
    return ">=70"


def _whr_bin(value: float) -> str:
    if value < 0.68:
        return "<0.68"
    if value <= 0.70:
        return "0.68-0.70"
    if value <= 0.73:
        return "0.71-0.73"
    if value <= 0.76:
        return "0.74-0.76"
    return ">0.76"


def build_aggregates(cards: list[dict[str, Any]]) -> dict[str, Any]:
    ages = [
        float(card["demographics"]["age_years"])
        for card in cards
        if isinstance(card.get("demographics", {}).get("age_years"), int)
    ]
    age_hist = _counts([str(int(age)) for age in ages])
    brackets = _counts([_text(card["demographics"].get("age_bracket")) or "unknown" for card in cards])
    band_cup: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for card in cards:
        proposed = _as_dict(card.get("proposed_body"))
        cup_est = _text(proposed.get("cup_est"))
        match = CUP_RE.match(cup_est)
        band = match.group(1) if match else _text(proposed.get("band_est")) or "unknown"
        cup = match.group(2) if match else "unknown"
        band_cup[band][cup] += 1
    matrix = {
        band: dict(sorted(cups.items()))
        for band, cups in sorted(band_cup.items(), key=lambda pair: pair[0])
    }
    big_five_overall = {
        trait: _stats(
            [
                float(_as_dict(_as_dict(card.get("psychometrics")).get("big_five")).get(trait))
                for card in cards
                if isinstance(_as_dict(_as_dict(card.get("psychometrics")).get("big_five")).get(trait), (int, float))
            ]
        )
        for trait in BIG_FIVE
    }
    desire_overall = {
        axis: _stats(
            [
                float(_as_dict(_as_dict(card.get("psychometrics")).get("desire")).get(axis))
                for card in cards
                if isinstance(_as_dict(_as_dict(card.get("psychometrics")).get("desire")).get(axis), (int, float))
            ]
        )
        for axis in DESIRE_AXES
    }
    grouped_big_five = {}
    for group_name, key_fn in (
        ("bust_action", lambda card: _as_dict(card.get("proposed_body")).get("bust_action")),
        ("author_body_type", lambda card: _as_dict(card.get("look")).get("author_body_type")),
        ("sister", lambda card: _as_dict(card.get("demographics")).get("sister")),
        ("social_style", lambda card: _as_dict(card.get("demographics")).get("social_style")),
        ("lifestyle_class", lambda card: _as_dict(card.get("demographics")).get("lifestyle_class")),
    ):
        grouped_big_five[group_name] = {
            trait: _group_numeric(
                cards,
                key_fn,
                lambda card, trait=trait: _as_dict(_as_dict(card.get("psychometrics")).get("big_five")).get(trait),
            )
            for trait in BIG_FIVE
        }
    ranked = sorted(
        cards,
        key=lambda card: (card.get("pre_hitl_confidence", 1.0), card.get("slug")),
    )
    top_low = [
        {
            "slug": card["slug"],
            "pre_hitl_confidence": card["pre_hitl_confidence"],
            "confidence_band": card["confidence_band"],
            "lock_status": card.get("lock_status"),
            "identity_holds": _as_dict(card.get("round1_baseline")).get("identity_holds"),
            "template_seam_count": _as_dict(card.get("template_seams")).get("count"),
            "contradiction_count": _as_dict(card.get("contradictions")).get("count"),
        }
        for card in ranked[:15]
    ]
    review_table = []
    for card in cards:
        look = _as_dict(card.get("look"))
        proposed = _as_dict(card.get("proposed_body"))
        review_table.append(
            {
                "slug": card["slug"],
                "age": _as_dict(card.get("demographics")).get("age_years"),
                "look": "/".join(
                    [
                        _text(_as_dict(look.get("hair_color")).get("bucket")),
                        _text(_as_dict(look.get("eye_color")).get("bucket")),
                        _text(_as_dict(look.get("skin_tone")).get("bucket")),
                    ]
                ),
                "body_ht_whr": (
                    f"{proposed.get('frame_build')}/{proposed.get('height_in_est')}in/"
                    f"{proposed.get('whr_estimate')}"
                ),
                "author_bust": look.get("author_bust_size_class"),
                "action": proposed.get("bust_action"),
                "est_band_cup": proposed.get("cup_est"),
                "hang_target": proposed.get("recommended_hang_target"),
                "r1_id": _as_dict(card.get("round1_baseline")).get("identity_holds"),
                "c_pre": card.get("pre_hitl_confidence"),
                "rationale": proposed.get("rationale"),
            }
        )
    return {
        "age": {
            "min": int(min(ages)) if ages else None,
            "max": int(max(ages)) if ages else None,
            "mean": _mean(ages),
            "median": _median(ages),
            "histogram_years": age_hist,
            "brackets": brackets,
        },
        "distributions": {
            "hair_color": _counts(
                [_text(_as_dict(_as_dict(card.get("look")).get("hair_color")).get("bucket")) for card in cards]
            ),
            "eye_color": _counts(
                [_text(_as_dict(_as_dict(card.get("look")).get("eye_color")).get("bucket")) for card in cards]
            ),
            "skin_tone": _counts(
                [_text(_as_dict(_as_dict(card.get("look")).get("skin_tone")).get("bucket")) for card in cards]
            ),
            "ethnicity_label": _counts(
                [_text(_as_dict(_as_dict(card.get("look")).get("ethnicity_label")).get("bucket")) for card in cards]
            ),
            "author_body_type": _counts(
                [_text(_as_dict(card.get("look")).get("author_body_type")) or "unknown" for card in cards]
            ),
            "author_bust_size_class": _counts(
                [_text(_as_dict(card.get("look")).get("author_bust_size_class")) or "unknown" for card in cards]
            ),
            "bust_action": _counts(
                [_text(_as_dict(card.get("proposed_body")).get("bust_action")) for card in cards]
            ),
            "band_est": _counts(
                [_text(_as_dict(card.get("proposed_body")).get("band_est")) for card in cards]
            ),
            "cup_est": _counts(
                [_text(_as_dict(card.get("proposed_body")).get("cup_est")) for card in cards]
            ),
            "band_x_cup": matrix,
            "height_in_est": _counts(
                [_height_bin(int(_as_dict(card.get("proposed_body")).get("height_in_est") or 0)) for card in cards]
            ),
            "whr_est": _counts(
                [_whr_bin(float(_as_dict(card.get("proposed_body")).get("whr_mid") or 0.0)) for card in cards]
            ),
            "confidence_band": _counts([_text(card.get("confidence_band")) for card in cards]),
            "height_source": _counts(
                [_text(_as_dict(card.get("proposed_body")).get("height_source")) for card in cards]
            ),
        },
        "round1_identity_hold_rate": {
            "overall": _hold_rate(cards, lambda _card: "all"),
            "by_hair_color": _hold_rate(
                cards, lambda card: _as_dict(_as_dict(card.get("look")).get("hair_color")).get("bucket")
            ),
            "by_eye_color": _hold_rate(
                cards, lambda card: _as_dict(_as_dict(card.get("look")).get("eye_color")).get("bucket")
            ),
            "by_skin_tone": _hold_rate(
                cards, lambda card: _as_dict(_as_dict(card.get("look")).get("skin_tone")).get("bucket")
            ),
            "by_author_bust_size_class": _hold_rate(
                cards, lambda card: _as_dict(card.get("look")).get("author_bust_size_class")
            ),
        },
        "psychometrics": {
            "big_five_overall": big_five_overall,
            "big_five_grouped": grouped_big_five,
            "mbti_counts": _counts(
                [_text(_as_dict(card.get("demographics")).get("mbti")) or "unknown" for card in cards]
            ),
            "desire_axes": desire_overall,
        },
        "pre_hitl_confidence": {
            "stats": _stats([float(card["pre_hitl_confidence"]) for card in cards]),
            "bands": _counts([_text(card.get("confidence_band")) for card in cards]),
            "top_15_lowest": top_low,
        },
        "review_table": review_table,
    }


def build_report(
    *,
    profile_dir: Path | None = None,
    shelf: Path | None = None,
    psych_path: Path | None = None,
    align_path: Path | None = None,
    voice_path: Path | None = None,
    batch_dir: Path | None = None,
) -> dict[str, Any]:
    profiles = load_profiles(profile_dir)
    psych_payload = load_json(psych_path or PSYCH_PATH)
    align_payload = load_json(align_path or ALIGN_PATH)
    voice_payload = load_json(voice_path or VOICE_PATH)
    psych_index = index_by_slug(_as_list(_as_dict(psych_payload).get("micro")))
    align_index = index_by_slug(_as_list(_as_dict(align_payload).get("characters")))
    voice_index = index_by_slug(_as_list(_as_dict(voice_payload).get("characters")))
    baseline_index = load_baseline_reads(batch_dir)
    cards: list[dict[str, Any]] = []
    for profile in profiles:
        slug = _lower(profile.get("slug"))
        name = _text(profile.get("name")) or slug.title()
        card = load_author_card(name, shelf)
        cards.append(
            build_character_card(
                profile,
                psych=psych_index.get(slug, {}),
                alignment=align_index.get(slug, {}),
                voice=voice_index.get(slug, {}),
                baseline=baseline_index.get(slug, {}),
                card=card,
            )
        )
    cards.sort(key=lambda item: item["slug"])
    slugs = [card["slug"] for card in cards]
    archived_hits = sorted(slug for slug in slugs if slug in ARCHIVED_UNDER_21)
    return {
        "schema": SCHEMA_CONST,
        "disclaimer": DISCLAIMER,
        "status": HYPOTHESIS_STATUS,
        "evidence_source": EVIDENCE_SOURCE,
        "atlas_stage1": False,
        "canon_overwrite": False,
        "author_card_edits": False,
        "roster": {
            "active_count": len(cards),
            "expected_active_count": ACTIVE_COUNT,
            "archived_excluded": sorted(ARCHIVED_UNDER_21),
            "archived_present": archived_hits,
            "adult_only": all(
                isinstance(card["demographics"].get("age_years"), int)
                and card["demographics"]["age_years"] >= 21
                for card in cards
            ),
        },
        "characters": cards,
        "aggregates": build_aggregates(cards),
    }


def _md_table(headers: list[str], rows: list[list[Any]]) -> str:
    line = "| " + " | ".join(headers) + " |"
    sep = "| " + " | ".join("---" for _ in headers) + " |"
    body = ["| " + " | ".join("" if cell is None else str(cell) for cell in row) + " |" for row in rows]
    return "\n".join([line, sep, *body])


def _md_counts(title: str, counts: dict[str, int]) -> str:
    rows = [[key, value] for key, value in counts.items()]
    return f"### {title}\n\n{_md_table(['Value', 'Count'], rows)}\n"


def render_markdown(report: dict[str, Any]) -> str:
    agg = _as_dict(report.get("aggregates"))
    dist = _as_dict(agg.get("distributions"))
    hold = _as_dict(agg.get("round1_identity_hold_rate"))
    psych = _as_dict(agg.get("psychometrics"))
    conf = _as_dict(agg.get("pre_hitl_confidence"))
    age = _as_dict(agg.get("age"))
    lines = [
        "# RLY holistic population, body-hypothesis, and psychometric alignment",
        "",
        f"**Disclaimer:** {DISCLAIMER}",
        "",
        f"- Schema: `{report.get('schema')}`",
        f"- Status: `{report.get('status')}`",
        f"- Evidence source: `{report.get('evidence_source')}`",
        f"- Atlas Stage-1: `{report.get('atlas_stage1')}`",
        f"- Active adult cards: `{_as_dict(report.get('roster')).get('active_count')}`",
        f"- Archived excluded: `{', '.join(_as_dict(report.get('roster')).get('archived_excluded') or [])}`",
        "",
        "## Age",
        "",
        (
            f"Min {age.get('min')}, max {age.get('max')}, mean {age.get('mean')}, "
            f"median {age.get('median')}."
        ),
        "",
        _md_counts("Age histogram (years)", _as_dict(age.get("histogram_years"))),
        _md_counts("Age brackets", _as_dict(age.get("brackets"))),
        "## Look and author body",
        "",
        _md_counts("Hair color", _as_dict(dist.get("hair_color"))),
        _md_counts("Eye color", _as_dict(dist.get("eye_color"))),
        _md_counts("Skin tone", _as_dict(dist.get("skin_tone"))),
        _md_counts("Ethnicity label (coarse)", _as_dict(dist.get("ethnicity_label"))),
        _md_counts("Author body type", _as_dict(dist.get("author_body_type"))),
        _md_counts("Author bust size class", _as_dict(dist.get("author_bust_size_class"))),
        "## Proposed bust action and estimated band/cup",
        "",
        "All band/cup/WHR/height figures below are `estimated_hypothesis` values.",
        "",
        _md_counts("Bust action", _as_dict(dist.get("bust_action"))),
        _md_counts("Estimated band", _as_dict(dist.get("band_est"))),
        _md_counts("Estimated cup cell", _as_dict(dist.get("cup_est"))),
        _md_counts("Estimated height bins (inches)", _as_dict(dist.get("height_in_est"))),
        _md_counts("Estimated WHR bins", _as_dict(dist.get("whr_est"))),
        _md_counts("Height source", _as_dict(dist.get("height_source"))),
        "### Band × cup matrix",
        "",
    ]
    matrix = _as_dict(dist.get("band_x_cup"))
    cups = sorted({cup for row in matrix.values() for cup in _as_dict(row)})
    matrix_rows = []
    for band, row in matrix.items():
        matrix_rows.append([band, *[_as_dict(row).get(cup, 0) for cup in cups]])
    lines.append(_md_table(["Band", *cups], matrix_rows) if cups else "_No cup cells._")
    lines.extend(["", "## Round 1 identity hold rate", ""])

    def hold_table(title: str, payload: dict[str, Any]) -> str:
        rows = []
        for key, item in payload.items():
            row = _as_dict(item)
            rows.append(
                [key, row.get("n"), row.get("yes"), row.get("partial"), row.get("no"), row.get("hold_rate")]
            )
        return f"### {title}\n\n{_md_table(['Group', 'N', 'Yes', 'Partial', 'No', 'Hold rate'], rows)}\n"

    lines.append(hold_table("Overall", _as_dict(hold.get("overall"))))
    lines.append(hold_table("By hair color", _as_dict(hold.get("by_hair_color"))))
    lines.append(hold_table("By eye color", _as_dict(hold.get("by_eye_color"))))
    lines.append(hold_table("By skin tone", _as_dict(hold.get("by_skin_tone"))))
    lines.append(hold_table("By author bust size class", _as_dict(hold.get("by_author_bust_size_class"))))
    lines.extend(["## Psychometrics", "", "### Big Five overall", ""])
    five_rows = []
    for trait, stats in _as_dict(psych.get("big_five_overall")).items():
        row = _as_dict(stats)
        five_rows.append([trait, row.get("n"), row.get("mean"), row.get("sd"), row.get("min"), row.get("max")])
    lines.append(_md_table(["Trait", "N", "Mean", "SD", "Min", "Max"], five_rows))
    lines.extend(["", "### Desire axes", ""])
    desire_rows = []
    for axis, stats in _as_dict(psych.get("desire_axes")).items():
        row = _as_dict(stats)
        desire_rows.append([axis, row.get("n"), row.get("mean"), row.get("sd"), row.get("min"), row.get("max")])
    lines.append(_md_table(["Axis", "N", "Mean", "SD", "Min", "Max"], desire_rows))
    lines.extend(["", _md_counts("MBTI types", _as_dict(psych.get("mbti_counts")))])
    grouped = _as_dict(psych.get("big_five_grouped"))
    for group_name, traits in grouped.items():
        lines.append(f"### Big Five by {group_name} (means)")
        lines.append("")
        group_keys = sorted({key for trait_map in _as_dict(traits).values() for key in _as_dict(trait_map)})
        rows = []
        for key in group_keys:
            row = [key]
            for trait in BIG_FIVE:
                row.append(_as_dict(_as_dict(_as_dict(traits).get(trait)).get(key)).get("mean"))
            rows.append(row)
        lines.append(_md_table(["Group", *BIG_FIVE], rows))
        lines.append("")
    lines.extend(
        [
            "## Pre-HITL confidence",
            "",
            (
                f"Mean { _as_dict(conf.get('stats')).get('mean') }, "
                f"min { _as_dict(conf.get('stats')).get('min') }, "
                f"max { _as_dict(conf.get('stats')).get('max') }."
            ),
            "",
            _md_counts("Confidence bands", _as_dict(conf.get("bands"))),
            "### Top 15 lowest-confidence cards",
            "",
        ]
    )
    low_rows = [
        [
            item.get("slug"),
            item.get("pre_hitl_confidence"),
            item.get("confidence_band"),
            item.get("lock_status"),
            item.get("identity_holds"),
            item.get("template_seam_count"),
            item.get("contradiction_count"),
        ]
        for item in _as_list(conf.get("top_15_lowest"))
    ]
    lines.append(
        _md_table(
            ["Slug", "C_pre", "Band", "Lock", "R1 ID", "Seams", "Contradictions"],
            low_rows,
        )
    )
    lines.extend(["", "## Per-character review table", ""])
    review_rows = [
        [
            row.get("slug"),
            row.get("age"),
            row.get("look"),
            row.get("body_ht_whr"),
            row.get("author_bust"),
            row.get("action"),
            row.get("est_band_cup"),
            row.get("hang_target"),
            row.get("r1_id"),
            row.get("c_pre"),
            row.get("rationale"),
        ]
        for row in _as_list(agg.get("review_table"))
    ]
    lines.append(
        _md_table(
            [
                "Slug",
                "Age",
                "Look (Hair/Eyes/Skin)",
                "Body/Ht/WHR(est)",
                "Author Bust",
                "Action",
                "Est Band/Cup",
                "Hang Target",
                "R1 ID",
                "C_pre",
                "Rationale",
            ],
            review_rows,
        )
    )
    lines.append("")
    return "\n".join(lines)


def _strict_equal(left: Any, right: Any) -> bool:
    return json.dumps(left, sort_keys=True, ensure_ascii=False) == json.dumps(
        right, sort_keys=True, ensure_ascii=False
    )


def _contains_timestamp(payload: Any) -> bool:
    stamp = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}")
    if isinstance(payload, dict):
        for key, value in payload.items():
            if str(key).lower() in {"measured", "generated_at", "timestamp", "updated_at"}:
                return True
            if _contains_timestamp(value):
                return True
        return False
    if isinstance(payload, list):
        return any(_contains_timestamp(item) for item in payload)
    if isinstance(payload, str) and stamp.search(payload):
        return True
    return False


def validate_report(report: Any, expected: dict[str, Any] | None = None) -> list[str]:
    errors: list[str] = []
    if not isinstance(report, dict):
        return ["report must be a JSON object"]
    if report.get("schema") != SCHEMA_CONST:
        errors.append(f"schema must be {SCHEMA_CONST}")
    if report.get("disclaimer") != DISCLAIMER:
        errors.append("disclaimer mismatch")
    if report.get("status") != HYPOTHESIS_STATUS:
        errors.append("top-level status must be estimated_hypothesis")
    if report.get("evidence_source") != EVIDENCE_SOURCE:
        errors.append("top-level evidence_source must be holistic_agent_review")
    if report.get("atlas_stage1") is not False:
        errors.append("atlas_stage1 must be false")
    if report.get("canon_overwrite") is not False:
        errors.append("canon_overwrite must be false")
    roster = _as_dict(report.get("roster"))
    characters = report.get("characters") if isinstance(report.get("characters"), list) else []
    if roster.get("active_count") != ACTIVE_COUNT or len(characters) != ACTIVE_COUNT:
        errors.append(f"expected {ACTIVE_COUNT} active adult cards")
    slugs = [_lower(_as_dict(card).get("slug")) for card in characters]
    if len(set(slugs)) != len(slugs):
        errors.append("duplicate slugs")
    for banned in sorted(ARCHIVED_UNDER_21):
        if banned in slugs:
            errors.append(f"archived slug present: {banned}")
    if roster.get("archived_present"):
        errors.append("archived_present must be empty")
    actions = Counter()
    for card in characters:
        row = _as_dict(card)
        slug = row.get("slug")
        proposed = _as_dict(row.get("proposed_body"))
        if proposed.get("status") != HYPOTHESIS_STATUS:
            errors.append(f"{slug}: proposed_body.status must be estimated_hypothesis")
        if proposed.get("evidence_source") != EVIDENCE_SOURCE:
            errors.append(f"{slug}: proposed_body.evidence_source must be holistic_agent_review")
        if proposed.get("atlas_stage1") is not False:
            errors.append(f"{slug}: atlas_stage1 must be false")
        action = proposed.get("bust_action")
        if action not in BUST_ACTIONS:
            errors.append(f"{slug}: invalid bust_action {action}")
        else:
            actions[action] += 1
        hang = proposed.get("recommended_hang_target")
        if hang not in HANG_TARGETS:
            errors.append(f"{slug}: invalid hang target {hang}")
        confidence = row.get("pre_hitl_confidence")
        if not isinstance(confidence, (int, float)) or isinstance(confidence, bool):
            errors.append(f"{slug}: pre_hitl_confidence must be numeric")
        else:
            if confidence < 0.05 or confidence > 1.00:
                errors.append(f"{slug}: pre_hitl_confidence out of bounds")
            band = row.get("confidence_band")
            if band not in CONFIDENCE_BANDS:
                errors.append(f"{slug}: invalid confidence_band")
            if confidence >= 0.85 and band != "high":
                errors.append(f"{slug}: confidence_band mismatch for high")
            elif 0.65 <= confidence < 0.85 and band != "medium":
                errors.append(f"{slug}: confidence_band mismatch for medium")
            elif 0.40 <= confidence < 0.65 and band != "low":
                errors.append(f"{slug}: confidence_band mismatch for low")
            elif confidence < 0.40 and band != "below_floor":
                errors.append(f"{slug}: confidence_band mismatch for below_floor")
        age = _as_dict(row.get("demographics")).get("age_years")
        if not isinstance(age, int) or age < 21:
            errors.append(f"{slug}: age_years must be an adult integer")
    for action in BUST_ACTIONS:
        if actions[action] == 0:
            errors.append(f"bust_action {action} is unpopulated")
    if _contains_timestamp(report):
        errors.append("computed report must not contain timestamps")
    if expected is not None and not _strict_equal(report, expected):
        errors.append("population_alignment.json does not match a fresh deterministic rebuild")
    review = _as_list(_as_dict(report.get("aggregates")).get("review_table"))
    if len(review) != ACTIVE_COUNT:
        errors.append("review_table must contain all 78 rows")
    return errors


def validate_markdown(text: str) -> list[str]:
    errors: list[str] = []
    if DISCLAIMER not in text:
        errors.append("markdown missing disclaimer")
    if "estimated_hypothesis" not in text:
        errors.append("markdown missing estimated_hypothesis marker")
    if "NOT Atlas Stage-1" not in text:
        errors.append("markdown missing non-Atlas marker")
    return errors


def summary_text(report: dict[str, Any]) -> str:
    agg = _as_dict(report.get("aggregates"))
    dist = _as_dict(agg.get("distributions"))
    conf = _as_dict(agg.get("pre_hitl_confidence"))
    hold = _as_dict(_as_dict(agg.get("round1_identity_hold_rate")).get("overall")).get("all", {})
    lines = [
        DISCLAIMER,
        f"active={_as_dict(report.get('roster')).get('active_count')}",
        f"bust_action={json.dumps(dist.get('bust_action'), sort_keys=True)}",
        f"confidence_bands={json.dumps(conf.get('bands'), sort_keys=True)}",
        f"round1_hold_rate={_as_dict(hold).get('hold_rate')}",
        f"age_mean={_as_dict(agg.get('age')).get('mean')}",
    ]
    return "\n".join(lines)


def load_frozen_v1_report(path: Path | None = None) -> dict[str, Any]:
    target = path or JSON_PATH
    if target.is_file():
        payload = load_json(target)
        if isinstance(payload, dict):
            return payload
    return build_report()


def _band_cup_counts(values: list[str]) -> dict[str, int]:
    return _counts(values)


def build_band_v2_pass(v1_report: dict[str, Any] | None = None) -> dict[str, Any]:
    source = v1_report if v1_report is not None else load_frozen_v1_report()
    characters_in = source.get("characters") if isinstance(source.get("characters"), list) else []
    rows: list[dict[str, Any]] = []
    v1_bands: list[str] = []
    v2_bands: list[str] = []
    v1_cups: list[str] = []
    v2_cups: list[str] = []
    shifted = 0
    petite_slim_rows: list[dict[str, Any]] = []
    aspen_row: dict[str, Any] | None = None
    incoherent_v1 = 0
    coherent_v2 = 0

    for card in characters_in:
        row = _as_dict(card)
        slug = _lower(row.get("slug"))
        if not slug or is_archived_slug(slug):
            continue
        proposed = _as_dict(row.get("proposed_body"))
        look = _as_dict(row.get("look"))
        age = _as_dict(row.get("demographics")).get("age_years")
        waist = int(proposed.get("waist_in_est") or 0)
        height = int(proposed.get("height_in_est") or 0)
        frame = _text(proposed.get("frame_build"))
        action = _text(proposed.get("bust_action"))
        author_size = _text(look.get("author_bust_size_class"))
        v1_band = _text(proposed.get("band_est"))
        v1_cup = _text(proposed.get("cup_est"))
        v2_band = estimate_band_from_skeleton(waist, height, frame)
        v2_cup = recommend_cup(v2_band, action, author_size, frame)
        band_shifted = v1_band != v2_band
        if band_shifted:
            shifted += 1
        if waist <= 25 and v1_band == "36":
            incoherent_v1 += 1
        if waist <= 25 and v2_band in {"30", "32"}:
            coherent_v2 += 1
        finding = {
            "status": HYPOTHESIS_STATUS,
            "evidence_source": EVIDENCE_SOURCE_V2,
            "atlas_stage1": False,
            "canon_overwrite": False,
            "height_in_est": height,
            "waist_in_est": waist,
            "frame_build": frame,
            "bust_action": action,
            "author_bust_size_class": author_size or None,
            "v1_band_est": v1_band,
            "v1_cup_est": v1_cup,
            "v2_band_est": v2_band,
            "v2_cup_est": v2_cup,
            "band_est": v2_band,
            "cup_est": v2_cup,
            "band_shifted": band_shifted,
            "band_delta": int(v2_band) - int(v1_band) if v1_band.isdigit() and v2_band.isdigit() else None,
            "waist_band_coherent": waist > 25 or v2_band in {"30", "32"},
            "rationale": (
                f"{_text(row.get('name')) or slug} keeps a {frame} skeleton at "
                f"{height}in / {waist}in waist. v1 read {v1_cup}; skeleton-anchored "
                f"v2 reads {v2_cup}. Cup volume does not change the band."
            ),
        }
        item = {
            "slug": slug,
            "name": row.get("name"),
            "age_years": age,
            "status": HYPOTHESIS_STATUS,
            "evidence_source": EVIDENCE_SOURCE_V2,
            "atlas_stage1": False,
            "canon_overwrite": False,
            "finding": finding,
        }
        rows.append(item)
        v1_bands.append(v1_band)
        v2_bands.append(v2_band)
        v1_cups.append(v1_cup)
        v2_cups.append(v2_cup)
        if frame in {"petite", "slim"}:
            petite_slim_rows.append(
                {
                    "slug": slug,
                    "frame_build": frame,
                    "waist_in_est": waist,
                    "v1_cup_est": v1_cup,
                    "v2_cup_est": v2_cup,
                    "band_shifted": band_shifted,
                }
            )
        if slug == "aspen":
            aspen_row = {
                "slug": "aspen",
                "height_in_est": height,
                "waist_in_est": waist,
                "frame_build": frame,
                "bust_action": action,
                "v1_band_est": v1_band,
                "v1_cup_est": v1_cup,
                "v2_band_est": v2_band,
                "v2_cup_est": v2_cup,
            }

    rows.sort(key=lambda item: item["slug"])
    petite_slim_rows.sort(key=lambda item: item["slug"])
    waist_le_25 = sum(1 for item in rows if int(_as_dict(item.get("finding")).get("waist_in_est") or 0) <= 25)
    return {
        "schema": PASS_V2_SCHEMA,
        "pass_id": PASS_V2_ID,
        "measured_at": PASS_V2_MEASURED_AT,
        "kind": PASS_V2_KIND,
        "status": HYPOTHESIS_STATUS,
        "canon_overwrite": False,
        "author_card_edits": False,
        "review_status_unchanged": True,
        "adult_only": True,
        "active_count": len(rows),
        "disclaimer": V2_DISCLAIMER,
        "reviewer": EVIDENCE_SOURCE_V2,
        "evidence_source": EVIDENCE_SOURCE_V2,
        "atlas_stage1": False,
        "sources": {
            "population_alignment_v1": "docs/rly/population_alignment.json",
            "rule": (
                "Band stays locked to waist, ribcage, height, and frame. "
                "A fuller cup does not grow the skeleton."
            ),
        },
        "roster_summary": {
            "active_count": len(rows),
            "expected_active_count": ACTIVE_COUNT,
            "band_shifted": shifted,
            "band_unchanged": len(rows) - shifted,
            "v1_band_est": _band_cup_counts(v1_bands),
            "v2_band_est": _band_cup_counts(v2_bands),
            "v1_cup_est": _band_cup_counts(v1_cups),
            "v2_cup_est": _band_cup_counts(v2_cups),
            "v1_waist_le_25_on_36_band": incoherent_v1,
            "v2_waist_le_25_on_30_or_32": coherent_v2,
            "waist_le_25_count": waist_le_25,
            "aspen": aspen_row,
            "petite_slim": petite_slim_rows,
        },
        "characters": rows,
    }


def render_band_v2_markdown(payload: dict[str, Any]) -> str:
    summary = _as_dict(payload.get("roster_summary"))
    aspen = _as_dict(summary.get("aspen"))
    v1_bands = _as_dict(summary.get("v1_band_est"))
    v2_bands = _as_dict(summary.get("v2_band_est"))
    band_keys = sorted(set(v1_bands) | set(v2_bands), key=lambda item: int(item) if str(item).isdigit() else 99)
    dist_rows = [
        [band, v1_bands.get(band, 0), v2_bands.get(band, 0), int(v2_bands.get(band, 0)) - int(v1_bands.get(band, 0))]
        for band in band_keys
    ]
    shifted_rows = []
    petite_rows = []
    all_rows = []
    for card in _as_list(payload.get("characters")):
        row = _as_dict(card)
        finding = _as_dict(row.get("finding"))
        table_row = [
            row.get("slug"),
            finding.get("frame_build"),
            finding.get("height_in_est"),
            finding.get("waist_in_est"),
            finding.get("bust_action"),
            finding.get("v1_cup_est"),
            finding.get("v2_cup_est"),
            "yes" if finding.get("band_shifted") else "no",
        ]
        all_rows.append(table_row)
        if finding.get("band_shifted"):
            shifted_rows.append(table_row)
        if finding.get("frame_build") in {"petite", "slim"}:
            petite_rows.append(table_row)

    lines = [
        "# RLY skeleton-anchored band calibration v2",
        "",
        f"**Disclaimer:** {V2_DISCLAIMER}",
        "",
        f"- Schema: `{payload.get('schema')}`",
        f"- Pass: `{payload.get('pass_id')}`",
        f"- Status: `{payload.get('status')}`",
        f"- Evidence source: `{payload.get('evidence_source')}`",
        f"- Atlas Stage-1: `{payload.get('atlas_stage1')}`",
        f"- Canon overwrite: `{payload.get('canon_overwrite')}`",
        f"- Author card edits: `{payload.get('author_card_edits')}`",
        f"- Review status unchanged: `{payload.get('review_status_unchanged')}`",
        f"- Active adult cards: `{payload.get('active_count')}`",
        f"- Frozen v1 snapshot: `docs/rly/population_alignment.json`",
        "",
        "## Anatomical rule",
        "",
        "Band stays locked to waist, ribcage, height, and frame. A fuller cup does",
        "not grow the skeleton. A 25-inch waist pairs with a 30/32 band, not 36.",
        "",
        "## Summary",
        "",
        f"- Cards whose band moved: **{summary.get('band_shifted')}** / {summary.get('active_count')}",
        f"- Cards whose band held: **{summary.get('band_unchanged')}**",
        (
            f"- v1 cards with waist ≤ 25 in on a 36 band: "
            f"**{summary.get('v1_waist_le_25_on_36_band')}**"
        ),
        (
            f"- v2 cards with waist ≤ 25 in on a 30/32 band: "
            f"**{summary.get('v2_waist_le_25_on_30_or_32')}** / {summary.get('waist_le_25_count')}"
        ),
        "",
        "### Aspen",
        "",
        (
            f"Aspen is {aspen.get('height_in_est')} in with a {aspen.get('waist_in_est')} in waist "
            f"and a {aspen.get('frame_build')} frame. Action stays `{aspen.get('bust_action')}`. "
            f"v1 read **{aspen.get('v1_cup_est')}**; v2 reads **{aspen.get('v2_cup_est')}**."
        ),
        "",
        "### Band distribution v1 → v2",
        "",
        _md_table(["Band", "v1 count", "v2 count", "Delta"], dist_rows),
        "",
        _md_counts("v1 estimated cup cell", _as_dict(summary.get("v1_cup_est"))),
        _md_counts("v2 estimated cup cell", _as_dict(summary.get("v2_cup_est"))),
        "## Petite and slim frames",
        "",
        "These cards keep the smaller skeleton. Band follows waist, not cup volume.",
        "",
        _md_table(
            ["Slug", "Frame", "Ht", "Waist", "Action", "v1", "v2", "Shifted"],
            petite_rows,
        )
        if petite_rows
        else "_No petite or slim frames._",
        "",
        "## Cards whose band moved",
        "",
        _md_table(
            ["Slug", "Frame", "Ht", "Waist", "Action", "v1", "v2", "Shifted"],
            shifted_rows,
        )
        if shifted_rows
        else "_No band shifts._",
        "",
        "## All 78 active adult cards",
        "",
        _md_table(
            ["Slug", "Frame", "Ht", "Waist", "Action", "v1", "v2", "Shifted"],
            all_rows,
        ),
        "",
    ]
    return "\n".join(lines)


def _refuse_frozen_write(path: Path) -> str | None:
    resolved = path.resolve()
    if resolved in FROZEN_V1_PATHS:
        return f"refusing to overwrite frozen snapshot {path}"
    analysis_root = (RLY_DIR / "analysis").resolve()
    try:
        resolved.relative_to(analysis_root)
    except ValueError:
        return None
    return f"refusing to modify existing analysis path {path}"


def emit_pass_v2(
    *,
    json_out: Path | None = None,
    md_out: Path | None = None,
    v1_path: Path | None = None,
) -> tuple[dict[str, Any], Path, Path]:
    json_path = json_out or PASS_V2_JSON
    md_path = md_out or PASS_V2_MD
    resolved_json = json_path.resolve()
    passes_dir = rly_analysis_history.passes_dir(rly_analysis_history.REPO_ROOT)
    canonical_pass = (
        resolved_json == PASS_V2_JSON.resolve() and resolved_json.parent == passes_dir.resolve()
    )
    if md_path.resolve() == resolved_json:
        raise ValueError("pass JSON and Markdown outputs must be different paths")
    if canonical_pass and json_path.exists():
        raise ValueError(f"refusing to overwrite frozen snapshot {json_path}")
    targets = (md_path,) if canonical_pass else (json_path, md_path)
    for target in targets:
        reason = _refuse_frozen_write(target)
        if reason:
            raise ValueError(reason)
    payload = build_band_v2_pass(load_frozen_v1_report(v1_path) if v1_path else None)
    if canonical_pass:
        json_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with json_path.open("x", encoding="utf-8") as stream:
                stream.write(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
        except FileExistsError as exc:
            raise ValueError(f"refusing to overwrite frozen snapshot {json_path}") from exc
    else:
        write_json(json_path, payload)
    write_text(md_path, render_band_v2_markdown(payload))
    if canonical_pass:
        errors = rly_analysis_history.rebuild()
        if errors:
            json_path.unlink(missing_ok=True)
            md_path.unlink(missing_ok=True)
            raise ValueError(f"analysis history rebuild failed: {'; '.join(errors)}")
    return payload, json_path, md_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("build", "validate", "summary", "emit-pass-v2"))
    parser.add_argument("--json-out", type=Path, default=None)
    parser.add_argument("--md-out", type=Path, default=None)
    args = parser.parse_args(argv)
    if args.command == "emit-pass-v2":
        try:
            payload, json_path, md_path = emit_pass_v2(json_out=args.json_out, md_out=args.md_out)
        except ValueError as exc:
            print(f"REJECT: {exc}")
            return 1
        summary = _as_dict(payload.get("roster_summary"))
        aspen = _as_dict(summary.get("aspen"))
        print(f"wrote {json_path} ({payload.get('active_count')} cards)")
        print(f"wrote {md_path}")
        print(f"band_shifted={summary.get('band_shifted')}")
        print(
            "aspen="
            f"{aspen.get('v1_cup_est')}->{aspen.get('v2_cup_est')}"
        )
        return 0
    json_out = args.json_out or JSON_PATH
    md_out = args.md_out or MD_PATH
    report = build_report()
    markdown = render_markdown(report)
    if args.command == "build":
        write_json(json_out, report)
        write_text(md_out, markdown)
        print(f"wrote {json_out} ({len(report['characters'])} cards)")
        print(f"wrote {md_out}")
        return 0
    if args.command == "summary":
        print(summary_text(report))
        return 0
    if not json_out.is_file():
        print(f"REJECT: missing {json_out}")
        return 1
    try:
        loaded = load_json(json_out)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"REJECT: failed to read {json_out}: {exc}")
        return 1
    errors = validate_report(loaded, expected=report)
    if md_out.is_file():
        errors.extend(validate_markdown(md_out.read_text(encoding="utf-8")))
    else:
        errors.append(f"missing {md_out}")
    if errors:
        for item in errors:
            print(f"REJECT: {item}")
        return 1
    print(f"OK: {json_out}")
    print(f"OK: {md_out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
