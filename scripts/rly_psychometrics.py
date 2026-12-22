#!/usr/bin/env python3
"""Deterministic RLY psychometric evaluation at micro and macro level (ADR 0025).

Stdlib-only. Scores are derived from authored hub profiles. They do not
rewrite author cards, identity locks, or profile canon. Same inputs always
produce the same integers.

These are studio character scores, not clinical assessments.

Usage:
    python scripts/rly_psychometrics.py build
    python scripts/rly_psychometrics.py validate
    python scripts/rly_psychometrics.py show aspen
    python scripts/rly_psychometrics.py macro
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
PROFILE_DIR = REPO_ROOT / "docs" / "rly" / "profiles"
OUTPUT_PATH = REPO_ROOT / "docs" / "rly" / "psychometrics.json"
FORMULA_VERSION = "rly.psychometrics.v2"
SCHEMA_CONST = "rly.psychometrics.v2"

AGREE_HINTS = (
    "warm(?:th|er|ly)?",
    "loyal(?:ty)?",
    "kind(?:ness|ly)?",
    "gentle(?:ness|r)?",
    "present",
    "soft(?:er|ly|ness)?",
    "(?<!done )car(?:e|es|ing)",
)
FRICTION_HINTS = (
    "sharp(?:ly)?",
    "jealous(?:y)?",
    "mean(?:er|ness)?",
    "hard(?:er|ness)?",
    "unwilling",
    "done caring",
)
STRAIN_HINTS = (
    "angry",
    "burned",
    "anxious",
    "grief",
    "griev(?:e|ing)",
    "leave",
    "alone",
    "broke",
    "replay",
)
SISTER_STRAIN = {
    "shadow": 8,
    "ashara": 6,
    "vael": 4,
    "nyth": 3,
    "witness": 2,
    "lyra": 1,
    "thessa": 0,
    "solenne": -2,
    "mira": -4,
}
OPEN_HINTS = (
    "travel(?:ing|s)?",
    "music(?:al)?",
    "art(?:s|ist|istic)?",
    "language(?:s)?",
    "occult",
    "dream(?:s|er|y)?",
)
DUTY_HINTS = (
    "training",
    "practice",
    "class(?:es)?",
    "shift(?:s)?",
    "service",
    "shop(?:keeper|front)?",
)


def _compile_hints(hints: tuple[str, ...]) -> tuple[re.Pattern[str], ...]:
    return tuple(re.compile(rf"\b(?:{hint})\b", re.IGNORECASE) for hint in hints)


AGREE_PATTERNS = _compile_hints(AGREE_HINTS)
FRICTION_PATTERNS = _compile_hints(FRICTION_HINTS)
STRAIN_PATTERNS = _compile_hints(STRAIN_HINTS)
OPEN_PATTERNS = _compile_hints(OPEN_HINTS)
DUTY_PATTERNS = _compile_hints(DUTY_HINTS)

SISTER_AGREE = {
    "mira": 8,
    "solenne": 8,
    "lyra": 4,
    "witness": 0,
    "thessa": -2,
    "shadow": -2,
    "ashara": -2,
    "nyth": -4,
    "vael": -8,
}
EDU_DUTY = {
    "completed": 8,
    "current": 4,
    "some": 0,
    "none": -4,
    "dropout": -8,
}


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _clamp(value: int) -> int:
    return max(0, min(100, int(value)))


def _mean(values: list[int]) -> int | None:
    if not values:
        return None
    return (sum(values) + (len(values) // 2)) // len(values)


def _median(values: list[int]) -> int | None:
    if not values:
        return None
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid] + 1) // 2


def _is_strict_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_under_21(age: Any) -> bool:
    return _is_strict_int(age) and age < 21


def _strict_equal(left: Any, right: Any) -> bool:
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        if left.keys() != right.keys():
            return False
        return all(_strict_equal(left[key], right[key]) for key in left)
    if isinstance(left, list):
        if len(left) != len(right):
            return False
        return all(_strict_equal(a, b) for a, b in zip(left, right))
    return left == right


def _text_blob(profile: dict[str, Any]) -> str:
    lived = profile.get("lived") if isinstance(profile.get("lived"), dict) else {}
    arc = lived.get("arc") if isinstance(lived.get("arc"), dict) else {}
    habits = lived.get("habits") if isinstance(lived.get("habits"), dict) else {}
    parts = [
        str(profile.get("personality") or ""),
        str((profile.get("personality_layers") or {}).get("primary") or ""),
        str((profile.get("personality_layers") or {}).get("tertiary") or ""),
        " ".join(str(item) for item in (profile.get("hobbies") or []) if isinstance(item, str)),
        " ".join(str(item) for item in (profile.get("likes") or []) if isinstance(item, str)),
        " ".join(str(item) for item in (profile.get("dislikes") or []) if isinstance(item, str)),
        str(arc.get("want") or ""),
        str(arc.get("problem") or ""),
        str(habits.get("stress") or ""),
        str((profile.get("lifestyle") or {}).get("daily_life") or ""),
    ]
    return " ".join(parts).lower()


def _hint_score(
    text: str, patterns: tuple[re.Pattern[str], ...], weight: int, cap: int
) -> int:
    return min(cap, weight * sum(1 for pattern in patterns if pattern.search(text)))


def _mbti_letter(profile: dict[str, Any], index: int, high: str) -> int:
    mbti = str((profile.get("mbti") or {}).get("type") or "")
    if len(mbti) != 4:
        return 50
    return 68 if mbti[index] == high else 32


def score_character(profile: dict[str, Any]) -> dict[str, Any]:
    """Return one deterministic micro psychometric record."""
    slug = str(profile.get("slug") or "")
    social = profile.get("social") if isinstance(profile.get("social"), dict) else {}
    desire = profile.get("desire") if isinstance(profile.get("desire"), dict) else {}
    lifestyle = profile.get("lifestyle") if isinstance(profile.get("lifestyle"), dict) else {}
    lived = profile.get("lived") if isinstance(profile.get("lived"), dict) else {}
    voice = lived.get("voice") if isinstance(lived.get("voice"), dict) else {}
    relationship = lived.get("relationship") if isinstance(lived.get("relationship"), dict) else {}
    bond = profile.get("veil_bond") if isinstance(profile.get("veil_bond"), dict) else {}
    vitals = profile.get("vitals") if isinstance(profile.get("vitals"), dict) else {}
    age_years = vitals.get("age_years")
    under_21 = _is_under_21(age_years)
    desire_allowed = _is_strict_int(age_years) and age_years >= 21
    text = _text_blob(profile)
    extraversion = social.get("extraversion")
    if not _is_strict_int(extraversion):
        extraversion = 50
    languages = voice.get("languages") if isinstance(voice.get("languages"), list) else []
    hobbies = profile.get("hobbies") if isinstance(profile.get("hobbies"), list) else []
    likes = profile.get("likes") if isinstance(profile.get("likes"), list) else []
    measures = desire.get("measures") if isinstance(desire.get("measures"), dict) else {}
    novelty = (
        measures.get("novelty")
        if desire_allowed and desire.get("status") == "authored"
        else None
    )
    openness = 50
    openness += 12 if _mbti_letter(profile, 1, "N") == 68 else -12
    openness += min(10, 2 * len({str(item).lower() for item in hobbies + likes}))
    openness += 6 if len(languages) > 1 else 0
    openness += 4 if voice.get("visual_alignment") == "lived_elsewhere" else 0
    openness += _hint_score(text, OPEN_PATTERNS, 3, 9)
    if _is_strict_int(novelty):
        openness += (novelty - 50) // 4
    conscientiousness = 50
    conscientiousness += 12 if _mbti_letter(profile, 3, "J") == 68 else -12
    conscientiousness += EDU_DUTY.get(str(lifestyle.get("education_status") or ""), 0)
    conscientiousness += _hint_score(text, DUTY_PATTERNS, 3, 9)
    gym = str(((lived.get("habits") or {}).get("gym") or "")).lower()
    if any(token in gym for token in ("regular", "daily", "training", "practice", "club")):
        conscientiousness += 6
    agreeableness = 50
    agreeableness += 10 if _mbti_letter(profile, 2, "F") == 68 else -10
    agreeableness += SISTER_AGREE.get(str(bond.get("sister") or ""), 0)
    agreeableness += _hint_score(text, AGREE_PATTERNS, 3, 9)
    agreeableness -= _hint_score(text, FRICTION_PATTERNS, 4, 12)
    neuroticism = 35
    neuroticism += 8 if relationship.get("status") == "complicated" else 0
    neuroticism += (50 - extraversion) // 3
    neuroticism += SISTER_STRAIN.get(str(bond.get("sister") or ""), 0)
    neuroticism += _hint_score(text, STRAIN_PATTERNS, 4, 12)
    debt = str(((lived.get("money") or {}).get("debt") or "")).lower()
    debt_positive = re.sub(r"\b(?:not|no|never)\s+crush(?:ing|ed)?\b", "", debt)
    if any(token in debt_positive for token in ("crush", "rent is the problem", "ignored")):
        neuroticism += 6
    desire_block: dict[str, Any] = {
        "status": "withheld" if not desire_allowed else desire.get("status"),
        "dominance": None,
        "novelty": None,
        "romance": None,
        "exhibition": None,
        "intensity": None,
    }
    if desire_allowed and desire.get("status") == "authored":
        for key in ("dominance", "novelty", "romance", "exhibition", "intensity"):
            value = measures.get(key)
            desire_block[key] = value if _is_strict_int(value) else None
    friends = social.get("friends") if isinstance(social.get("friends"), list) else []
    acquaintances = social.get("acquaintances") if isinstance(social.get("acquaintances"), list) else []
    circle = len(friends) + len(acquaintances)
    payload = json.dumps(profile, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return {
        "slug": slug,
        "sister": bond.get("sister"),
        "social_style": social.get("style"),
        "age_years": age_years,
        "mbti": (profile.get("mbti") or {}).get("type"),
        "profile_sha256": hashlib.sha256(payload.encode("utf-8")).hexdigest(),
        "big_five": {
            "openness": _clamp(openness),
            "conscientiousness": _clamp(conscientiousness),
            "extraversion": _clamp(extraversion),
            "agreeableness": _clamp(agreeableness),
            "neuroticism": _clamp(neuroticism),
        },
        "mbti_axes": {
            "ei": _clamp(extraversion),
            "sn": _mbti_letter(profile, 1, "N"),
            "tf": _mbti_letter(profile, 2, "F"),
            "jp": _mbti_letter(profile, 3, "J"),
        },
        "social": {
            "circle_size": circle,
            "friend_count": len(friends),
            "acquaintance_count": len(acquaintances),
            "ex_count": len(social.get("exes") or []),
        },
        "desire": desire_block,
    }


def _band(score: int) -> str:
    if score < 35:
        return "low"
    if score < 66:
        return "mid"
    return "high"


def _trait_macro(rows: list[dict[str, Any]], trait: str) -> dict[str, Any]:
    values = [int(row["big_five"][trait]) for row in rows]
    bands = {"low": 0, "mid": 0, "high": 0}
    for value in values:
        bands[_band(value)] += 1
    ranked = sorted(rows, key=lambda row: (row["big_five"][trait], row["slug"]))
    return {
        "n": len(values),
        "mean": _mean(values),
        "median": _median(values),
        "min": min(values) if values else None,
        "max": max(values) if values else None,
        "bands": bands,
        "lowest": [row["slug"] for row in ranked[:3]],
        "highest": [row["slug"] for row in ranked[-3:][::-1]],
    }


def _group_macro(rows: list[dict[str, Any]], key: str) -> dict[str, Any]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        groups[str(row.get(key) or "unset")].append(row)
    out: dict[str, Any] = {}
    for name in sorted(groups):
        members = groups[name]
        out[name] = {
            "n": len(members),
            "big_five_mean": {
                trait: _mean([int(row["big_five"][trait]) for row in members])
                for trait in ("openness", "conscientiousness", "extraversion", "agreeableness", "neuroticism")
            },
        }
    return out


def build_report(profiles: list[dict[str, Any]]) -> dict[str, Any]:
    rows = [score_character(profile) for profile in sorted(profiles, key=lambda item: str(item.get("slug") or ""))]
    desire_rows = [row for row in rows if row["desire"]["status"] == "authored"]
    under_21 = [row["slug"] for row in rows if _is_under_21(row.get("age_years"))]
    desire_authored: dict[str, dict[str, int | None]] = {}
    for key in ("dominance", "novelty", "romance", "exhibition", "intensity"):
        values = [
            row["desire"][key]
            for row in desire_rows
            if _is_strict_int(row["desire"].get(key))
        ]
        desire_authored[key] = {
            "n": len(values),
            "mean": _mean(values),
        }
    return {
        "schema": SCHEMA_CONST,
        "formula_version": FORMULA_VERSION,
        "measured": "2026-12-21",
        "note": (
            "Deterministic studio psychometric scores derived from authored RLY hub profiles. "
            "Not a clinical assessment. Under-21 desire measures stay null."
        ),
        "micro": rows,
        "macro": {
            "roster": {
                trait: _trait_macro(rows, trait)
                for trait in ("openness", "conscientiousness", "extraversion", "agreeableness", "neuroticism")
            },
            "by_sister": _group_macro(rows, "sister"),
            "by_social_style": _group_macro(rows, "social_style"),
            "by_age_band": _group_macro(
                [
                    {**row, "age_band": "under_21" if _is_under_21(row.get("age_years")) else "adult"}
                    for row in rows
                ],
                "age_band",
            ),
            "desire_authored": desire_authored,
            "withheld_desire": under_21,
        },
    }


def load_profiles(profile_dir: Path | None = None) -> list[dict[str, Any]]:
    root = profile_dir or PROFILE_DIR
    profiles = []
    for path in sorted(root.glob("*_profile.json")):
        payload = _load_json(path)
        if isinstance(payload, dict):
            profiles.append(payload)
    return profiles


def write_report(report: dict[str, Any], path: Path | None = None) -> None:
    target = path or OUTPUT_PATH
    payload = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    tmp = target.with_name(f".{target.name}.tmp")
    tmp.write_text(payload, encoding="utf-8")
    tmp.replace(target)


def validate_report(report: Any, profiles: list[dict[str, Any]]) -> list[str]:
    if not isinstance(report, dict):
        return ["report must be a JSON object"]
    errors: list[str] = []
    if report.get("schema") != SCHEMA_CONST:
        errors.append(f"schema must be {SCHEMA_CONST}")
    if report.get("formula_version") != FORMULA_VERSION:
        errors.append("formula_version mismatch")
    expected = build_report(profiles)
    if not _strict_equal(report, expected):
        errors.append("psychometrics.json does not match a fresh deterministic rebuild")
    micro = report.get("micro") if isinstance(report.get("micro"), list) else []
    if len(micro) != len(profiles):
        errors.append(f"expected {len(profiles)} micro rows, found {len(micro)}")
    for row in micro:
        if not isinstance(row, dict):
            errors.append("micro row must be an object")
            continue
        age = row.get("age_years")
        desire = row.get("desire") if isinstance(row.get("desire"), dict) else {}
        if _is_under_21(age):
            if desire.get("status") != "withheld":
                errors.append(f"{row.get('slug')}: under-21 desire must stay withheld")
            for key in ("dominance", "novelty", "romance", "exhibition", "intensity"):
                if desire.get(key) is not None:
                    errors.append(f"{row.get('slug')}: under-21 desire.{key} must stay null")
        big_five = row.get("big_five") if isinstance(row.get("big_five"), dict) else {}
        for trait in ("openness", "conscientiousness", "extraversion", "agreeableness", "neuroticism"):
            value = big_five.get(trait)
            if not _is_strict_int(value) or not 0 <= value <= 100:
                errors.append(f"{row.get('slug')}: big_five.{trait} must be an int 0-100")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("build", "validate", "show", "macro"))
    parser.add_argument("slug", nargs="?")
    parser.add_argument("--profile-dir", type=Path, default=None)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)
    profiles = load_profiles(args.profile_dir)
    if not profiles:
        print("REJECT: no profiles found")
        return 1
    report = build_report(profiles)
    out = args.out or OUTPUT_PATH
    if args.command == "build":
        write_report(report, out)
        print(f"wrote {out} ({len(report['micro'])} micro rows)")
        return 0
    if args.command == "validate":
        if not out.is_file():
            print(f"REJECT: missing {out}")
            return 1
        try:
            loaded = _load_json(out)
        except (OSError, json.JSONDecodeError) as exc:
            print(f"REJECT: failed to read {out}: {exc}")
            return 1
        if not isinstance(loaded, dict):
            print(f"REJECT: {out} must contain a JSON object")
            return 1
        errors = validate_report(loaded, profiles)
        if errors:
            for item in errors:
                print(f"REJECT: {item}")
            return 1
        print(f"OK: {out}")
        return 0
    if args.command == "show":
        if not args.slug:
            print("REJECT: show requires a slug")
            return 1
        row = next((item for item in report["micro"] if item["slug"] == args.slug), None)
        if row is None:
            print(f"REJECT: unknown slug {args.slug}")
            return 1
        print(json.dumps(row, indent=2, ensure_ascii=False))
        return 0
    print(json.dumps(report["macro"], indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
