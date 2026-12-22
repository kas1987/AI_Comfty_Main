#!/usr/bin/env python3
"""Validate, emit, and author tracked RLY character profiles (ADR 0010-0027).

Stdlib-only. Profiles hold background, personality, Veil vitals, sister
alignment, social circle, and prompt-body evidence. They do not replace
the identity lock and they do not rewrite the author card.

Usage:
    python scripts/rly_character_profile.py validate
    python scripts/rly_character_profile.py validate --all
    python scripts/rly_character_profile.py emit --all
    python scripts/rly_character_profile.py author --all
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
PROFILE_DIR = REPO_ROOT / "docs" / "rly" / "profiles"
DEFAULT_SCHEMA = REPO_ROOT / "docs" / "rly" / "character_profile.schema.json"
DEFAULT_PROFILE = PROFILE_DIR / "aspen_profile.json"
CANON_PATH = REPO_ROOT / "docs" / "rly" / "veil_canon_build_set.json"
SISTERS_PATH = REPO_ROOT / "docs" / "rly" / "veil_sisters.json"
SISTER_MAP_PATH = REPO_ROOT / "docs" / "rly" / "veil_sister_map.json"
SOCIAL_GRAPH_PATH = REPO_ROOT / "docs" / "rly" / "social_graph.json"
SHELF = REPO_ROOT / "Models" / "loras" / "Krea2" / "characters" / "RLY_Thot"
from rly_active_roster import is_archived_folder  # noqa: E402
_DEFAULT_ASPEN_GENERATED = (
    REPO_ROOT.parent
    / ".121_Studio_Media"
    / ".01_StudioShoot"
    / "nsfw"
    / "characters"
    / "aspen"
    / "2026-12"
    / "rly_characters"
    / "vlm_aspen_generations_summary.json"
)
ASPEN_GENERATED = Path(os.environ.get("RLY_ASPEN_GENERATED") or _DEFAULT_ASPEN_GENERATED)

SCHEMA_CONST = "rly.character_profile.v2"
LIVE_CARD_SCHEMA = "rly.character.v2"
REVIEW_STATUSES = frozenset({"unreviewed", "reviewed"})
PROFILE_REQUIRED = (
    "schema",
    "slug",
    "name",
    "trigger",
    "background",
    "personality",
    "personality_layers",
    "vibe",
    "archetype",
    "motifs",
    "hobbies",
    "likes",
    "dislikes",
    "vitals",
    "social",
    "desire",
    "lifestyle",
    "lived",
    "mbti",
    "health",
    "service",
    "veil_bond",
    "prompt_clauses",
    "prompt_body",
    "canon_status",
    "review_status",
)
LIST_FIELDS = ("background", "motifs", "hobbies", "likes", "dislikes")
NULLABLE_STRINGS = ("personality", "vibe", "archetype")
BODY_KEYS = ("body_type", "bust_size_class", "bust_shape_hang", "breast_status")
LIFESTYLE_FIELDS = ("hobbies", "likes", "dislikes")
VITALS_REQUIRED = (
    "age_years",
    "age_bracket",
    "birthday",
    "sign",
    "birthplace",
    "current_residence",
    "family_members",
    "lives_with_family",
    "sexuality",
    "sexuality_note",
)
AGE_RES = (
    re.compile(r"\b(\d{2})\s*y/?o\b", re.I),
    re.compile(r"\b(\d{2})\s*years?[- ]old\b", re.I),
    re.compile(r"\b(\d{2})-year-old\b", re.I),
    re.compile(r",\s*(\d{2}),"),
)
FALSE_ORIGINS = frozenset({"The", "Las", "San", "Salt", "New", "Nordstrom", "North"})
SEXUALITY_WORDS = ("bisexual", "lesbian", "gay", "queer", "pansexual")
SLUG_RE = re.compile(r"^[a-z0-9_-]+$")
LIVED_SUB_KEYS: dict[str, frozenset[str]] = {
    "home": frozenset({"neighborhood", "dwelling", "lives_with"}),
    "money": frozenset({"income_band", "housing", "debt", "split"}),
    "rhythm": frozenset({"weekday", "weekend", "sleep", "commute", "obligation"}),
    "relationship": frozenset({"status", "note"}),
    "voice": frozenset(
        {
            "accent",
            "languages",
            "texting",
            "tell",
            "dialect",
            "tts_language",
            "moss_language",
            "sample",
            "sample_language",
            "clone_note",
            "visual_alignment",
            "visual_note",
        }
    ),
    "habits": frozenset({"drink", "smoke", "gym", "stress", "ritual"}),
    "food": frozenset({"likes", "avoids"}),
    "media": frozenset({"music", "watch", "avoids"}),
    "pets": frozenset({"status", "detail"}),
    "arc": frozenset({"want", "problem"}),
    "family_life": frozenset({"closeness", "notes"}),
    "presence": frozenset({"height", "hair_weekday", "marks"}),
    "phone": frozenset({"posting", "privacy"}),
}


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def profile_path_for_slug(slug: str) -> Path:
    if not isinstance(slug, str) or not SLUG_RE.fullmatch(slug):
        raise ValueError(f"invalid profile slug: {slug!r}")
    return PROFILE_DIR / f"{slug}_profile.json"


def _nonempty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _nullable_str(value: Any) -> bool:
    return value is None or _nonempty_str(value)


def _string_list(errors: list[str], value: Any, field: str, *, allow_empty: bool) -> None:
    if not isinstance(value, list):
        errors.append(f"{field} must be an array")
        return
    if not allow_empty and not value:
        errors.append(f"{field} must be a non-empty array")
        return
    for index, item in enumerate(value):
        if not _nonempty_str(item):
            errors.append(f"{field}[{index}] must be a non-empty string")


def _check_body_block(errors: list[str], block: Any, prefix: str, *, allow_null: bool) -> None:
    if not isinstance(block, dict):
        errors.append(f"{prefix} must be an object")
        return
    extras = sorted(key for key in block if key not in BODY_KEYS)
    if extras:
        errors.append(f"{prefix} unexpected keys: " + ", ".join(extras))
    for key in BODY_KEYS:
        if key not in block:
            errors.append(f"{prefix}.{key} is required")
            continue
        value = block[key]
        if allow_null:
            if not _nullable_str(value):
                errors.append(f"{prefix}.{key} must be a string or null")
        elif not _nonempty_str(value):
            errors.append(f"{prefix}.{key} must be a non-empty string")


def _check_extra_keys(
    errors: list[str],
    block: dict[str, Any],
    allowed: set[str] | frozenset[str] | tuple[str, ...],
    prefix: str,
) -> None:
    extras = sorted(key for key in block if key not in allowed)
    if extras:
        errors.append(f"{prefix} unexpected keys: " + ", ".join(extras))


def validate_profile(
    profile: dict,
    schema: dict | None = None,
    *,
    sisters: set[str] | frozenset[str] | None = None,
) -> list[str]:
    errors: list[str] = []
    if not isinstance(profile, dict):
        return ["profile must be a JSON object"]
    if schema is None:
        try:
            schema = _load_json(DEFAULT_SCHEMA)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            return [f"unable to load default schema: {exc}"]
    elif not isinstance(schema, dict):
        return ["schema must be a JSON object"]

    for key in PROFILE_REQUIRED:
        if key not in profile:
            errors.append(f"missing required key: {key}")

    if profile.get("schema") != SCHEMA_CONST:
        errors.append(f"schema must be {SCHEMA_CONST}")
    for key in ("slug", "name", "trigger"):
        if key in profile and not _nonempty_str(profile[key]):
            errors.append(f"{key} must be a non-empty string")

    _string_list(errors, profile.get("background"), "background", allow_empty=True)
    for field in ("motifs", "hobbies", "likes", "dislikes"):
        _string_list(errors, profile.get(field), field, allow_empty=True)
    for key in NULLABLE_STRINGS:
        if key in profile and not _nullable_str(profile[key]):
            errors.append(f"{key} must be a string or null")

    layers = profile.get("personality_layers")
    if not isinstance(layers, dict):
        errors.append("personality_layers must be an object")
    else:
        extras = sorted(
            key
            for key in layers
            if key not in {"primary", "tertiary", "sister_primary", "sister_tertiary"}
        )
        if extras:
            errors.append("personality_layers unexpected keys: " + ", ".join(extras))
        for key in ("primary", "tertiary", "sister_primary", "sister_tertiary"):
            if key not in layers:
                errors.append(f"personality_layers.{key} is required")
            elif not _nullable_str(layers[key]):
                errors.append(f"personality_layers.{key} must be a string or null")
        if profile.get("canon_status") == "authored":
            for key in ("primary", "tertiary", "sister_primary", "sister_tertiary"):
                if not _nonempty_str(layers.get(key)):
                    errors.append(f"personality_layers.{key} must be set when authored")
            if layers.get("primary") and layers.get("tertiary") and layers["primary"] == layers["tertiary"]:
                errors.append("personality_layers.tertiary must differ from primary")
            if profile.get("personality") and layers.get("primary") and profile["personality"] != layers["primary"]:
                errors.append("personality must match personality_layers.primary")

    clauses = profile.get("prompt_clauses")
    if not isinstance(clauses, dict):
        errors.append("prompt_clauses must be an object")
    else:
        extras = sorted(key for key in clauses if key not in {"appearance", "body"})
        if extras:
            errors.append("prompt_clauses unexpected keys: " + ", ".join(extras))
        for key in ("appearance", "body"):
            if key not in clauses:
                errors.append(f"prompt_clauses.{key} is required")
            elif not _nullable_str(clauses[key]):
                errors.append(f"prompt_clauses.{key} must be a string or null")

    prompt_body = profile.get("prompt_body")
    if not isinstance(prompt_body, dict):
        errors.append("prompt_body must be an object")
    else:
        extras = sorted(
            key
            for key in prompt_body
            if key not in {"author_card", "generated_consensus", "repeatable", "measurement_ranges", "veil_target"}
        )
        if extras:
            errors.append("prompt_body unexpected keys: " + ", ".join(extras))
        _check_body_block(errors, prompt_body.get("author_card"), "prompt_body.author_card", allow_null=True)
        generated = prompt_body.get("generated_consensus")
        if generated is not None:
            if not isinstance(generated, dict):
                errors.append("prompt_body.generated_consensus must be an object or null")
            else:
                _check_extra_keys(
                    errors,
                    generated,
                    {"source", "n", "bust_size", "body_type", "bust_shape_hang"},
                    "prompt_body.generated_consensus",
                )
                if not _nonempty_str(generated.get("source")):
                    errors.append("prompt_body.generated_consensus.source must be a non-empty string")
                n = generated.get("n")
                if not isinstance(n, int) or isinstance(n, bool) or n < 1:
                    errors.append("prompt_body.generated_consensus.n must be an integer >= 1")
                for key in ("bust_size", "body_type", "bust_shape_hang"):
                    if not isinstance(generated.get(key), dict):
                        errors.append(f"prompt_body.generated_consensus.{key} must be an object")
        repeatable = prompt_body.get("repeatable")
        if not isinstance(repeatable, dict):
            errors.append("prompt_body.repeatable must be an object")
        else:
            _check_extra_keys(
                errors,
                repeatable,
                {"status", *BODY_KEYS},
                "prompt_body.repeatable",
            )
            status = repeatable.get("status")
            if status not in {"unlocked", "locked"}:
                errors.append("prompt_body.repeatable.status must be unlocked or locked")
            _check_body_block(
                errors,
                {key: repeatable.get(key) for key in BODY_KEYS},
                "prompt_body.repeatable",
                allow_null=True,
            )
            if status == "unlocked":
                for key in BODY_KEYS:
                    if repeatable.get(key) is not None:
                        errors.append(
                            f"prompt_body.repeatable.{key} must stay null until a repeat prompt pass locks it"
                        )
            if status == "locked":
                for key in BODY_KEYS:
                    if not _nonempty_str(repeatable.get(key)):
                        errors.append(f"prompt_body.repeatable.{key} must be pinned when locked")
        target = prompt_body.get("veil_target")
        if not isinstance(target, dict):
            errors.append("prompt_body.veil_target must be an object")
        else:
            _check_extra_keys(
                errors,
                target,
                {"status", "breast_status", "bust_size_class", "bust_shape_hang"},
                "prompt_body.veil_target",
            )
            if target.get("status") not in {"unset", "intended", "locked"}:
                errors.append("prompt_body.veil_target.status must be unset, intended, or locked")
            if target.get("status") == "unset":
                for key in ("breast_status", "bust_size_class", "bust_shape_hang"):
                    if target.get(key) is not None:
                        errors.append(f"prompt_body.veil_target.{key} must stay null while unset")
            if target.get("status") in {"intended", "locked"}:
                for key in ("breast_status", "bust_size_class", "bust_shape_hang"):
                    if not _nonempty_str(target.get(key)):
                        errors.append(f"prompt_body.veil_target.{key} must be set when {target.get('status')}")
        ranges = prompt_body.get("measurement_ranges")
        if not isinstance(ranges, dict):
            errors.append("prompt_body.measurement_ranges must be an object")
        else:
            _check_extra_keys(
                errors,
                ranges,
                {"status", "class_source", "body_type", "bust_size_class", "numeric"},
                "prompt_body.measurement_ranges",
            )
            if ranges.get("status") not in {"unlocked", "locked", "authored"}:
                errors.append("prompt_body.measurement_ranges.status must be unlocked, locked, or authored")
            numeric = ranges.get("numeric")
            if not isinstance(numeric, dict):
                errors.append("prompt_body.measurement_ranges.numeric must be an object")
            else:
                _check_extra_keys(
                    errors,
                    numeric,
                    {"units", "bust", "waist", "hips"},
                    "prompt_body.measurement_ranges.numeric",
                )
                if ranges.get("status") == "unlocked":
                    for key in ("units", "bust", "waist", "hips"):
                        if numeric.get(key) is not None:
                            errors.append(
                                "prompt_body.measurement_ranges.numeric."
                                f"{key} must stay null until a sourced tape, authored canon, or repeat pass writes it"
                            )
                elif ranges.get("status") == "authored":
                    for key in ("units", "bust", "waist", "hips"):
                        if not _nonempty_str(numeric.get(key)):
                            errors.append(
                                f"prompt_body.measurement_ranges.numeric.{key} must be set when authored"
                            )

    vitals = profile.get("vitals")
    if not isinstance(vitals, dict):
        errors.append("vitals must be an object")
    else:
        extras = sorted(key for key in vitals if key not in VITALS_REQUIRED)
        if extras:
            errors.append("vitals unexpected keys: " + ", ".join(extras))
        for key in VITALS_REQUIRED:
            if key not in vitals:
                errors.append(f"vitals.{key} is required")
        age = vitals.get("age_years")
        if age is not None and (not isinstance(age, int) or isinstance(age, bool) or age < 18):
            errors.append("vitals.age_years must be an integer >= 18 or null")
        for key in ("age_bracket", "birthday", "sign", "birthplace", "current_residence", "sexuality", "sexuality_note"):
            if key in vitals and not _nullable_str(vitals[key]):
                errors.append(f"vitals.{key} must be a string or null")
        if vitals.get("birthday") and not vitals.get("sign"):
            errors.append("vitals.sign must be set when birthday is set")
        if vitals.get("sign") and not vitals.get("birthday"):
            errors.append("vitals.sign must stay null until a birthday is set")
        birthday = vitals.get("birthday")
        if birthday is not None:
            if not isinstance(birthday, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", birthday):
                errors.append("vitals.birthday must be YYYY-MM-DD or null")
            else:
                try:
                    datetime.date.fromisoformat(birthday)
                except ValueError:
                    errors.append("vitals.birthday must be a valid calendar date")
                else:
                    if vitals.get("sign") and vitals.get("sign") != sun_sign(birthday):
                        errors.append("vitals.sign must match the birthday")
        _string_list(errors, vitals.get("family_members"), "vitals.family_members", allow_empty=True)
        lives = vitals.get("lives_with_family")
        if lives not in {None, "with", "near", "away"}:
            errors.append("vitals.lives_with_family must be with, near, away, or null")

    bond = profile.get("veil_bond")
    if not isinstance(bond, dict):
        errors.append("veil_bond must be an object")
    else:
        extras = sorted(key for key in bond if key not in {"status", "sister", "role", "traits", "direction"})
        if extras:
            errors.append("veil_bond unexpected keys: " + ", ".join(extras))
        if bond.get("status") not in {"unassigned", "assigned"}:
            errors.append("veil_bond.status must be unassigned or assigned")
        _string_list(errors, bond.get("traits"), "veil_bond.traits", allow_empty=True)
        if bond.get("status") == "unassigned":
            if bond.get("sister") is not None or bond.get("role") is not None or bond.get("direction") is not None:
                errors.append("veil_bond sister fields must stay null while unassigned")
            if bond.get("traits"):
                errors.append("veil_bond.traits must stay empty while unassigned")
        if bond.get("status") == "assigned":
            for key in ("sister", "role", "direction"):
                if not _nonempty_str(bond.get(key)):
                    errors.append(f"veil_bond.{key} must be set when assigned")
            if not bond.get("traits"):
                errors.append("veil_bond.traits must be set when assigned")
            sister = bond.get("sister")
            if isinstance(sister, str):
                known_ids: set[str] | frozenset[str] | None = None
                if sisters is not None:
                    known_ids = sisters
                elif not SISTERS_PATH.is_file():
                    errors.append(f"unable to load Veil sisters: missing {SISTERS_PATH}")
                else:
                    try:
                        known_ids = set(load_sisters())
                    except (OSError, ValueError, json.JSONDecodeError) as exc:
                        errors.append(f"unable to load Veil sisters: {exc}")
                if known_ids is not None and sister not in known_ids:
                    errors.append(f"veil_bond.sister must be one of the Veil sisters, not {sister}")

    social = profile.get("social")
    if not isinstance(social, dict):
        errors.append("social must be an object")
    else:
        extras = sorted(
            key
            for key in social
            if key not in {"style", "extraversion", "circle_size", "friends", "acquaintances", "exes"}
        )
        if extras:
            errors.append("social unexpected keys: " + ", ".join(extras))
        if social.get("style") not in {None, "introvert", "ambivert", "extrovert"}:
            errors.append("social.style must be introvert, ambivert, extrovert, or null")
        extraversion = social.get("extraversion")
        if extraversion is not None and (
            not isinstance(extraversion, int) or isinstance(extraversion, bool) or not 0 <= extraversion <= 100
        ):
            errors.append("social.extraversion must be an integer 0-100 or null")
        _string_list(errors, social.get("friends"), "social.friends", allow_empty=True)
        _string_list(errors, social.get("acquaintances"), "social.acquaintances", allow_empty=True)
        _string_list(errors, social.get("exes"), "social.exes", allow_empty=True)
        for field in ("friends", "acquaintances", "exes"):
            items = social.get(field)
            if isinstance(items, list):
                seen: set[str] = set()
                dups: list[str] = []
                for item in items:
                    if not isinstance(item, str):
                        continue
                    if item in seen and item not in dups:
                        dups.append(item)
                    seen.add(item)
                if dups:
                    errors.append(f"social.{field} contains duplicate entries: " + ", ".join(dups))
        friends = [item for item in (social.get("friends") if isinstance(social.get("friends"), list) else []) if isinstance(item, str)]
        acquaintances = [item for item in (social.get("acquaintances") if isinstance(social.get("acquaintances"), list) else []) if isinstance(item, str)]
        friends_raw = social.get("friends") if isinstance(social.get("friends"), list) else []
        acq_raw = social.get("acquaintances") if isinstance(social.get("acquaintances"), list) else []
        overlap = sorted(set(friends) & set(acquaintances))
        if overlap:
            errors.append("social friends and acquaintances must not overlap: " + ", ".join(overlap))
        circle = social.get("circle_size")
        if circle is not None:
            if not isinstance(circle, int) or isinstance(circle, bool):
                errors.append("social.circle_size must be an integer or null")
            elif circle != len(friends_raw) + len(acq_raw):
                errors.append("social.circle_size must equal friends plus acquaintances")
        if profile.get("canon_status") == "authored":
            if social.get("style") not in {"introvert", "ambivert", "extrovert"}:
                errors.append("social.style must be set when authored")
            if not isinstance(extraversion, int) or isinstance(extraversion, bool):
                errors.append("social.extraversion must be set when authored")
            if not isinstance(circle, int) or isinstance(circle, bool) or not 2 <= circle <= 15:
                errors.append("social.circle_size must be 2-15 when authored")
            slug = profile.get("slug")
            if isinstance(slug, str) and slug in friends + acquaintances:
                errors.append("social circle must not include the character herself")
            exes = [item for item in (social.get("exes") if isinstance(social.get("exes"), list) else []) if isinstance(item, str)]
            if isinstance(slug, str) and slug in exes:
                errors.append("social.exes must not include the character herself")
            if set(exes) & set(friends):
                errors.append("social.exes must not also be listed as friends")

    desire = profile.get("desire")
    if not isinstance(desire, dict):
        errors.append("desire must be an object")
    else:
        extras = sorted(
            key
            for key in desire
            if key not in {"status", "experience", "attracted_to", "turn_ons", "turn_offs", "kinks", "measures"}
        )
        if extras:
            errors.append("desire unexpected keys: " + ", ".join(extras))
        if desire.get("status") not in {"unset", "withheld", "authored"}:
            errors.append("desire.status must be unset, withheld, or authored")
        if desire.get("experience") not in {None, "virgin", "inexperienced", "experienced", "very_experienced"}:
            errors.append("desire.experience must be virgin, inexperienced, experienced, very_experienced, or null")
        for field in ("attracted_to", "turn_ons", "turn_offs", "kinks"):
            _string_list(errors, desire.get(field), f"desire.{field}", allow_empty=True)
        measures = desire.get("measures")
        if not isinstance(measures, dict):
            errors.append("desire.measures must be an object")
        else:
            measure_extras = sorted(
                key for key in measures if key not in {"dominance", "novelty", "romance", "exhibition", "intensity"}
            )
            if measure_extras:
                errors.append("desire.measures unexpected keys: " + ", ".join(measure_extras))
            for key in ("dominance", "novelty", "romance", "exhibition", "intensity"):
                value = measures.get(key)
                if value is not None and (
                    not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= 100
                ):
                    errors.append(f"desire.measures.{key} must be an integer 0-100 or null")
        age = None
        vitals = profile.get("vitals")
        if isinstance(vitals, dict):
            age = vitals.get("age_years")
        if profile.get("canon_status") == "authored" and age is None:
            errors.append("vitals.age_years must be set when authored")
        if desire.get("experience") == "virgin" and desire.get("kinks"):
            errors.append("desire.kinks must stay empty when experience is virgin")
        if isinstance(age, int) and not isinstance(age, bool) and age < 21:
            if desire.get("status") != "withheld":
                errors.append("desire.status must be withheld when age_years is under 21")
            if desire.get("experience") is not None:
                errors.append("desire.experience must stay null when age_years is under 21")
            for field in ("attracted_to", "turn_ons", "turn_offs", "kinks"):
                if desire.get(field):
                    errors.append(f"desire.{field} must stay empty when age_years is under 21")
            if isinstance(measures, dict):
                for key in ("dominance", "novelty", "romance", "exhibition", "intensity"):
                    if measures.get(key) is not None:
                        errors.append(f"desire.measures.{key} must stay null when age_years is under 21")
        if profile.get("canon_status") == "authored" and isinstance(age, int) and not isinstance(age, bool) and age >= 21:
            if desire.get("status") != "authored":
                errors.append("desire.status must be authored when age_years is 21 or older")
            if desire.get("experience") not in {"virgin", "inexperienced", "experienced", "very_experienced"}:
                errors.append("desire.experience must be set when desire is authored")
            for field in ("attracted_to", "turn_ons", "turn_offs"):
                if not desire.get(field):
                    errors.append(f"desire.{field} must be set when desire is authored")
            if isinstance(measures, dict):
                for key in ("dominance", "novelty", "romance", "exhibition", "intensity"):
                    if not isinstance(measures.get(key), int) or isinstance(measures.get(key), bool):
                        errors.append(f"desire.measures.{key} must be set when desire is authored")

    lifestyle = profile.get("lifestyle")
    if not isinstance(lifestyle, dict):
        errors.append("lifestyle must be an object")
    else:
        extras = sorted(
            key
            for key in lifestyle
            if key
            not in {
                "class",
                "upbringing",
                "religion_upbringing",
                "education_status",
                "college",
                "field",
                "profession",
                "past_jobs",
                "clothes",
                "car",
                "daily_life",
            }
        )
        if extras:
            errors.append("lifestyle unexpected keys: " + ", ".join(extras))
        if lifestyle.get("class") not in {None, "working", "lower_middle", "middle", "upper_middle", "wealthy", "elite"}:
            errors.append("lifestyle.class must be a known class or null")
        if lifestyle.get("education_status") not in {None, "none", "some", "current", "completed", "dropout"}:
            errors.append("lifestyle.education_status must be none, some, current, completed, dropout, or null")
        for key in ("upbringing", "religion_upbringing", "college", "field", "profession", "car", "daily_life"):
            if key in lifestyle and not _nullable_str(lifestyle[key]):
                errors.append(f"lifestyle.{key} must be a string or null")
        _string_list(errors, lifestyle.get("past_jobs"), "lifestyle.past_jobs", allow_empty=True)
        _string_list(errors, lifestyle.get("clothes"), "lifestyle.clothes", allow_empty=True)
        if profile.get("canon_status") == "authored":
            for key in ("class", "upbringing", "education_status", "profession", "car", "daily_life"):
                if not _nonempty_str(lifestyle.get(key)):
                    errors.append(f"lifestyle.{key} must be set when authored")
            if not lifestyle.get("clothes"):
                errors.append("lifestyle.clothes must be set when authored")

    lived = profile.get("lived")
    if not isinstance(lived, dict):
        errors.append("lived must be an object")
    else:
        lived_keys = {
            "home",
            "money",
            "rhythm",
            "relationship",
            "voice",
            "habits",
            "food",
            "media",
            "pets",
            "arc",
            "family_life",
            "places",
            "presence",
            "phone",
        }
        extras = sorted(key for key in lived if key not in lived_keys)
        if extras:
            errors.append("lived unexpected keys: " + ", ".join(extras))
        for key in lived_keys:
            if key not in lived:
                errors.append(f"lived.{key} is required")
        for sub_key, allowed in LIVED_SUB_KEYS.items():
            if sub_key not in lived:
                continue
            sub_val = lived[sub_key]
            if not isinstance(sub_val, dict):
                errors.append(f"lived.{sub_key} must be an object")
            else:
                _check_extra_keys(errors, sub_val, allowed, f"lived.{sub_key}")
        if "places" in lived:
            _string_list(errors, lived.get("places"), "lived.places", allow_empty=True)
        voice_obj = lived.get("voice")
        if isinstance(voice_obj, dict) and "languages" in voice_obj:
            _string_list(errors, voice_obj.get("languages"), "lived.voice.languages", allow_empty=True)
        food_obj = lived.get("food")
        if isinstance(food_obj, dict):
            for list_key in ("likes", "avoids"):
                if list_key in food_obj:
                    _string_list(errors, food_obj.get(list_key), f"lived.food.{list_key}", allow_empty=True)
        media_obj = lived.get("media")
        if isinstance(media_obj, dict):
            for list_key in ("music", "watch", "avoids"):
                if list_key in media_obj:
                    _string_list(errors, media_obj.get(list_key), f"lived.media.{list_key}", allow_empty=True)
        presence_obj = lived.get("presence")
        if isinstance(presence_obj, dict) and "marks" in presence_obj:
            _string_list(errors, presence_obj.get("marks"), "lived.presence.marks", allow_empty=True)
        if profile.get("canon_status") == "authored":
            home = lived.get("home") if isinstance(lived.get("home"), dict) else {}
            money = lived.get("money") if isinstance(lived.get("money"), dict) else {}
            rhythm = lived.get("rhythm") if isinstance(lived.get("rhythm"), dict) else {}
            relationship = lived.get("relationship") if isinstance(lived.get("relationship"), dict) else {}
            voice = lived.get("voice") if isinstance(lived.get("voice"), dict) else {}
            habits = lived.get("habits") if isinstance(lived.get("habits"), dict) else {}
            food = lived.get("food") if isinstance(lived.get("food"), dict) else {}
            media = lived.get("media") if isinstance(lived.get("media"), dict) else {}
            pets = lived.get("pets") if isinstance(lived.get("pets"), dict) else {}
            arc = lived.get("arc") if isinstance(lived.get("arc"), dict) else {}
            family_life = lived.get("family_life") if isinstance(lived.get("family_life"), dict) else {}
            presence = lived.get("presence") if isinstance(lived.get("presence"), dict) else {}
            phone = lived.get("phone") if isinstance(lived.get("phone"), dict) else {}
            for key in ("neighborhood", "dwelling", "lives_with"):
                if not _nonempty_str(home.get(key)):
                    errors.append(f"lived.home.{key} must be set when authored")
            for key in ("income_band", "housing", "debt", "split"):
                if not _nonempty_str(money.get(key)):
                    errors.append(f"lived.money.{key} must be set when authored")
            for key in ("weekday", "weekend", "sleep", "commute", "obligation"):
                if not _nonempty_str(rhythm.get(key)):
                    errors.append(f"lived.rhythm.{key} must be set when authored")
            if relationship.get("status") not in {"single", "dating", "situationship", "complicated"}:
                errors.append("lived.relationship.status must be set when authored")
            if not _nonempty_str(relationship.get("note")):
                errors.append("lived.relationship.note must be set when authored")
            for key in (
                "accent",
                "texting",
                "tell",
                "dialect",
                "tts_language",
                "moss_language",
                "sample",
                "sample_language",
                "clone_note",
                "visual_alignment",
                "visual_note",
            ):
                if not _nonempty_str(voice.get(key)):
                    errors.append(f"lived.voice.{key} must be set when authored")
            if voice.get("accent") == "local":
                errors.append("lived.voice.accent must be a specific accent, not local")
            if voice.get("tts_language") not in {
                "en",
                "es",
                "fr",
                "de",
                "it",
                "pt",
                "pl",
                "tr",
                "ru",
                "nl",
                "cs",
                "ar",
                "zh-cn",
                "ja",
                "hu",
                "ko",
                "hi",
            }:
                errors.append("lived.voice.tts_language must be an XTTS language code")
            if voice.get("visual_alignment") not in {"aligned", "lived_elsewhere", "look_differs"}:
                errors.append("lived.voice.visual_alignment must be aligned, lived_elsewhere, or look_differs")
            if not voice.get("languages"):
                errors.append("lived.voice.languages must be set when authored")
            for key in ("drink", "smoke", "gym", "stress", "ritual"):
                if not _nonempty_str(habits.get(key)):
                    errors.append(f"lived.habits.{key} must be set when authored")
            if not food.get("likes") or not food.get("avoids"):
                errors.append("lived.food likes and avoids must be set when authored")
            if not media.get("music") or not media.get("watch") or not media.get("avoids"):
                errors.append("lived.media music, watch, and avoids must be set when authored")
            if pets.get("status") not in {"none", "has", "wants"}:
                errors.append("lived.pets.status must be set when authored")
            if not _nonempty_str(pets.get("detail")):
                errors.append("lived.pets.detail must be set when authored")
            for key in ("want", "problem"):
                if not _nonempty_str(arc.get(key)):
                    errors.append(f"lived.arc.{key} must be set when authored")
            for key in ("closeness", "notes"):
                if not _nonempty_str(family_life.get(key)):
                    errors.append(f"lived.family_life.{key} must be set when authored")
            if not lived.get("places"):
                errors.append("lived.places must be set when authored")
            for key in ("height", "hair_weekday"):
                if not _nonempty_str(presence.get(key)):
                    errors.append(f"lived.presence.{key} must be set when authored")
            if not presence.get("marks"):
                errors.append("lived.presence.marks must be set when authored")
            for key in ("posting", "privacy"):
                if not _nonempty_str(phone.get(key)):
                    errors.append(f"lived.phone.{key} must be set when authored")

    mbti = profile.get("mbti")
    known_mbti = {
        "ISTJ",
        "ISFJ",
        "INFJ",
        "INTJ",
        "ISTP",
        "ISFP",
        "INFP",
        "INTP",
        "ESTP",
        "ESFP",
        "ENFP",
        "ENTP",
        "ESTJ",
        "ESFJ",
        "ENFJ",
        "ENTJ",
    }
    if not isinstance(mbti, dict):
        errors.append("mbti must be an object")
    else:
        extras = sorted(key for key in mbti if key not in {"type", "inspiration", "borrowed", "why"})
        if extras:
            errors.append("mbti unexpected keys: " + ", ".join(extras))
        if mbti.get("type") not in known_mbti | {None}:
            errors.append("mbti.type must be a known type or null")
        for key in ("inspiration", "borrowed", "why"):
            if key in mbti and not _nullable_str(mbti[key]):
                errors.append(f"mbti.{key} must be a string or null")
        if profile.get("canon_status") == "authored":
            if mbti.get("type") not in known_mbti:
                errors.append("mbti.type must be set when authored")
            for key in ("inspiration", "borrowed", "why"):
                if not _nonempty_str(mbti.get(key)):
                    errors.append(f"mbti.{key} must be set when authored")
            style = (profile.get("social") or {}).get("style")
            mbti_type = mbti.get("type")
            if style == "introvert" and isinstance(mbti_type, str) and not mbti_type.startswith("I"):
                errors.append("introvert social style must keep an I MBTI type")
            if style == "extrovert" and isinstance(mbti_type, str) and not mbti_type.startswith("E"):
                errors.append("extrovert social style must keep an E MBTI type")

    health = profile.get("health")
    if not isinstance(health, dict):
        errors.append("health must be an object")
    else:
        extras = sorted(key for key in health if key not in {"status", "conditions", "notes"})
        if extras:
            errors.append("health unexpected keys: " + ", ".join(extras))
        if health.get("status") not in {"none", "authored"}:
            errors.append("health.status must be none or authored")
        if "notes" in health and not _nullable_str(health.get("notes")):
            errors.append("health.notes must be a string or null")
        conditions = health.get("conditions")
        if not isinstance(conditions, list):
            errors.append("health.conditions must be an array")
            conditions = []
        kinds = set()
        for index, item in enumerate(conditions):
            if not isinstance(item, dict):
                errors.append(f"health.conditions[{index}] must be an object")
                continue
            if item.get("kind") not in {"mental", "medical", "unevaluated"}:
                errors.append(f"health.conditions[{index}].kind must be mental, medical, or unevaluated")
            if not _nonempty_str(item.get("name")) or not _nonempty_str(item.get("note")):
                errors.append(f"health.conditions[{index}] name and note must be set")
            if not isinstance(item.get("evaluated"), bool):
                errors.append(f"health.conditions[{index}].evaluated must be a boolean")
            if item.get("course") not in {"active", "managed", "recovering", "chronic"}:
                errors.append(f"health.conditions[{index}].course must be active, managed, recovering, or chronic")
            if item.get("kind") == "unevaluated" and item.get("evaluated") is not False:
                errors.append(f"health.conditions[{index}] unevaluated conditions must set evaluated false")
            if item.get("kind") in {"mental", "medical"} and item.get("evaluated") is not True:
                errors.append(f"health.conditions[{index}] mental and medical conditions must set evaluated true")
            kinds.add(item.get("kind"))
        if health.get("status") == "none" and conditions:
            errors.append("health.conditions must stay empty while status is none")
        if health.get("status") == "authored" and not conditions:
            errors.append("health.conditions must be set when health is authored")
        age = (profile.get("vitals") or {}).get("age_years")
        if isinstance(age, int) and age < 21 and health.get("status") != "none":
            errors.append("under-21 health stays none")

    service = profile.get("service")
    if not isinstance(service, dict):
        errors.append("service must be an object")
    else:
        extras = sorted(key for key in service if key not in {"status", "country", "kind", "role", "years", "note"})
        if extras:
            errors.append("service unexpected keys: " + ", ".join(extras))
        if service.get("status") not in {"none", "authored"}:
            errors.append("service.status must be none or authored")
        for key in ("country", "kind", "role", "years", "note"):
            if key in service and not _nullable_str(service.get(key)):
                errors.append(f"service.{key} must be a string or null")
        if service.get("status") == "none":
            for key in ("country", "kind", "role", "years", "note"):
                if service.get(key) is not None:
                    errors.append(f"service.{key} must stay null while status is none")
        if service.get("status") == "authored":
            for key in ("country", "kind", "role", "years", "note"):
                if not _nonempty_str(service.get(key)):
                    errors.append(f"service.{key} must be set when service is authored")
        age = (profile.get("vitals") or {}).get("age_years")
        if isinstance(age, int) and age < 21 and service.get("status") != "none":
            errors.append("under-21 service stays none")

    if "canon_status" in profile and profile["canon_status"] not in {"extracted", "authored"}:
        errors.append("canon_status must be extracted or authored")

    if "review_status" in profile and profile["review_status"] not in REVIEW_STATUSES:
        errors.append("review_status must be unreviewed or reviewed")

    if schema.get("additionalProperties") is False:
        extras = sorted(key for key in profile if key not in PROFILE_REQUIRED)
        if extras:
            errors.append("unexpected keys: " + ", ".join(extras))
    return errors


def _optional_text(value: Any) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def _clean_place(value: str) -> str | None:
    text = " ".join(value.replace(" ,", ",").split()).strip(" .,")
    if not text:
        return None
    first = text.split(",", 1)[0].split()[0]
    if first in FALSE_ORIGINS:
        return None
    if text.lower().startswith("the "):
        return None
    return text


def sun_sign(birthday: str) -> str:
    _year, month, day = (int(part) for part in birthday.split("-"))
    edges = (
        (1, 20, "capricorn"),
        (2, 19, "aquarius"),
        (3, 21, "pisces"),
        (4, 20, "aries"),
        (5, 21, "taurus"),
        (6, 21, "gemini"),
        (7, 23, "cancer"),
        (8, 23, "leo"),
        (9, 23, "virgo"),
        (10, 23, "libra"),
        (11, 22, "scorpio"),
        (12, 22, "sagittarius"),
        (12, 32, "capricorn"),
    )
    for edge_month, edge_day, sign in edges:
        if (month, day) < (edge_month, edge_day):
            return sign
    return "capricorn"


def extract_age_years(bio: str) -> int | None:
    for pattern in AGE_RES:
        match = pattern.search(bio)
        if match:
            age = int(match.group(1))
            if age >= 18:
                return age
    return None


def extract_birthplace(bio: str) -> str | None:
    adopted = re.search(r"adopted from ([A-Za-z]+)", bio, re.I)
    if adopted:
        return _clean_place(adopted.group(1))
    original = re.search(r"originally from ([^.]+)", bio, re.I)
    if original:
        place = original.group(1)
        place = re.split(r", and |\. ", place, maxsplit=1)[0]
        return _clean_place(place)
    match = re.search(r"\bfrom ([A-Z][A-Za-z]+(?:,\s*[A-Z][A-Za-z]+|,\s*[A-Z]{2})?)", bio)
    if match:
        return _clean_place(match.group(1))
    return None


def extract_residence(bio: str) -> str | None:
    match = re.search(
        r"(?:living in|lives in|currently living in)\s+([A-Z][A-Za-z]+(?:,\s*[A-Z][A-Za-z]+|,\s*[A-Z]{2})?)",
        bio,
    )
    if match:
        return _clean_place(match.group(1))
    return None


def extract_family(bio: str) -> tuple[list[str], str | None]:
    members: list[str] = []
    lowered = bio.lower()
    sister = re.search(r"sister of ([A-Z][A-Za-z]+)", bio, re.I)
    if sister:
        members.append(f"sister: {sister.group(1)}")
    half = re.search(r"([A-Z][A-Za-z]+)'s half-sister", bio, re.I)
    if half:
        members.append(f"half-sister: {half.group(1)}")
    older = re.search(r"([A-Z][A-Za-z]+)'s older sister", bio, re.I)
    if older:
        members.append(f"sister: {older.group(1)}")
    no_family = "doesn't appear to have any family" in lowered or "no parents, no siblings" in lowered
    if no_family:
        members.append("none recorded")
    else:
        if re.search(r"\bmother\b", lowered):
            members.append("mother")
        if re.search(r"\bfather\b|\bdad\b", lowered):
            members.append("father")
        if re.search(r"\bparents\b", lowered):
            members.append("parents")
        if "adopted" in lowered:
            members.append("adoptive family")
        elif re.search(r"\bfamily\b", lowered) and not members:
            members.append("family")
    lives = None
    if "moved to the other side of the country" in lowered or "basically disowned" in lowered:
        lives = "away"
    elif "couch-surfing" in lowered:
        lives = "away"
    elif "family's florist" in lowered or "family's ranch" in lowered:
        lives = "near" if "moved" not in lowered else "away"
    return members, lives


def extract_sexuality(bio: str) -> tuple[str | None, str | None]:
    lowered = bio.lower()
    for word in SEXUALITY_WORDS:
        if re.search(rf"\b{word}\b", lowered):
            return word, None
    if "claims she is straight" in lowered:
        return None, "publicly claims straight; biography also records a prior partner who was a woman"
    return None, None


def build_vitals(bio: str, appearance: dict[str, Any]) -> dict[str, Any]:
    family, lives = extract_family(bio)
    sexuality, note = extract_sexuality(bio)
    return {
        "age_years": extract_age_years(bio),
        "age_bracket": _optional_text(appearance.get("age_bracket_impression")),
        "birthday": None,
        "sign": None,
        "birthplace": extract_birthplace(bio),
        "current_residence": extract_residence(bio),
        "family_members": family,
        "lives_with_family": lives,
        "sexuality": sexuality,
        "sexuality_note": note,
    }


def _generated_consensus_for(slug: str) -> dict[str, Any] | None:
    if slug != "aspen" or not ASPEN_GENERATED.is_file():
        return None
    try:
        payload = _load_json(ASPEN_GENERATED)
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(payload, dict):
        return None
    n = payload.get("scored") or payload.get("total_images")
    if not isinstance(n, int) or isinstance(n, bool) or n < 1:
        return None
    return {
        "source": str(ASPEN_GENERATED),
        "n": n,
        "bust_size": payload.get("bust_size") if isinstance(payload.get("bust_size"), dict) else {},
        "body_type": payload.get("body_type") if isinstance(payload.get("body_type"), dict) else {},
        "bust_shape_hang": payload.get("bust_shape_hang")
        if isinstance(payload.get("bust_shape_hang"), dict)
        else {},
    }


def build_profile_from_card(folder: Path) -> dict[str, Any]:
    card = _load_json(folder / "character.json")
    if not isinstance(card, dict) or card.get("schema") != LIVE_CARD_SCHEMA:
        raise ValueError(f"{folder.name} is not an rly.character.v2 card")
    identity = card.get("identity") if isinstance(card.get("identity"), dict) else {}
    signature = card.get("signature") if isinstance(card.get("signature"), dict) else {}
    veil = card.get("veil") if isinstance(card.get("veil"), dict) else {}
    physical = card.get("physical") if isinstance(card.get("physical"), dict) else {}
    appearance = physical.get("appearance") if isinstance(physical.get("appearance"), dict) else {}
    biography = identity.get("biography") if isinstance(identity.get("biography"), list) else []
    background = [str(item).strip() for item in biography if isinstance(item, str) and item.strip()]
    evidence = signature.get("evidence") if isinstance(signature.get("evidence"), list) else []
    motifs = [str(item).strip() for item in evidence if isinstance(item, str) and item.strip()]
    return {
        "schema": SCHEMA_CONST,
        "slug": card["slug"],
        "name": card["name"],
        "trigger": card["trigger"],
        "background": background,
        "personality": _optional_text(signature.get("personality")),
        "personality_layers": {
            "primary": None,
            "tertiary": None,
            "sister_primary": None,
            "sister_tertiary": None,
        },
        "social": {
            "style": None,
            "extraversion": None,
            "circle_size": None,
            "friends": [],
            "acquaintances": [],
            "exes": [],
        },
        "desire": {
            "status": "unset",
            "experience": None,
            "attracted_to": [],
            "turn_ons": [],
            "turn_offs": [],
            "kinks": [],
            "measures": {
                "dominance": None,
                "novelty": None,
                "romance": None,
                "exhibition": None,
                "intensity": None,
            },
        },
        "lifestyle": {
            "class": None,
            "upbringing": None,
            "religion_upbringing": None,
            "education_status": None,
            "college": None,
            "field": None,
            "profession": None,
            "past_jobs": [],
            "clothes": [],
            "car": None,
            "daily_life": None,
        },
        "lived": {
            "home": {"neighborhood": None, "dwelling": None, "lives_with": None},
            "money": {"income_band": None, "housing": None, "debt": None, "split": None},
            "rhythm": {
                "weekday": None,
                "weekend": None,
                "sleep": None,
                "commute": None,
                "obligation": None,
            },
            "relationship": {"status": None, "note": None},
            "voice": {
                "accent": None,
                "languages": [],
                "texting": None,
                "tell": None,
                "dialect": None,
                "tts_language": None,
                "moss_language": None,
                "sample": None,
                "sample_language": None,
                "clone_note": None,
                "visual_alignment": None,
                "visual_note": None,
            },
            "habits": {"drink": None, "smoke": None, "gym": None, "stress": None, "ritual": None},
            "food": {"likes": [], "avoids": []},
            "media": {"music": [], "watch": [], "avoids": []},
            "pets": {"status": None, "detail": None},
            "arc": {"want": None, "problem": None},
            "family_life": {"closeness": None, "notes": None},
            "places": [],
            "presence": {"height": None, "hair_weekday": None, "marks": []},
            "phone": {"posting": None, "privacy": None},
        },
        "mbti": {
            "type": None,
            "inspiration": None,
            "borrowed": None,
            "why": None,
        },
        "health": {
            "status": "none",
            "conditions": [],
            "notes": None,
        },
        "service": {
            "status": "none",
            "country": None,
            "kind": None,
            "role": None,
            "years": None,
            "note": None,
        },
        "vibe": _optional_text(signature.get("vibe") or veil.get("vibe")),
        "archetype": None
        if str(veil.get("archetype") or "").strip() in {"", "Unscored"}
        else _optional_text(veil.get("archetype")),
        "motifs": motifs,
        "hobbies": [],
        "likes": [],
        "dislikes": [],
        "vitals": build_vitals(" ".join(background), appearance),
        "veil_bond": {
            "status": "unassigned",
            "sister": None,
            "role": None,
            "traits": [],
            "direction": None,
        },
        "prompt_clauses": {
            "appearance": _optional_text(veil.get("appearance_clause")),
            "body": _optional_text(veil.get("body_clause")),
        },
        "prompt_body": {
            "author_card": {
                "body_type": _optional_text(appearance.get("body_type_reported")),
                "bust_size_class": _optional_text(appearance.get("bust_size_class")),
                "bust_shape_hang": _optional_text(appearance.get("bust_shape_hang")),
                "breast_status": _optional_text(appearance.get("breast_status_reported")),
            },
            "generated_consensus": _generated_consensus_for(str(card["slug"])),
            "repeatable": {
                "status": "unlocked",
                "body_type": None,
                "bust_size_class": None,
                "bust_shape_hang": None,
                "breast_status": None,
            },
            "measurement_ranges": {
                "status": "unlocked",
                "class_source": "author_card",
                "body_type": _optional_text(appearance.get("body_type_reported")),
                "bust_size_class": _optional_text(appearance.get("bust_size_class")),
                "numeric": {
                    "units": None,
                    "bust": None,
                    "waist": None,
                    "hips": None,
                },
            },
            "veil_target": {
                "status": "unset",
                "breast_status": None,
                "bust_size_class": None,
                "bust_shape_hang": None,
            },
        },
        "canon_status": "extracted",
        "review_status": "unreviewed",
    }


def preserve_lifestyle_fields(profile: dict[str, Any], existing_path: Path) -> dict[str, Any]:
    """Keep authored Veil canon and sourced lifestyle lists across a card re-emit."""
    if not existing_path.is_file():
        return profile
    try:
        existing = _load_json(existing_path)
    except (OSError, json.JSONDecodeError):
        return profile
    if not isinstance(existing, dict):
        return profile
    for field in LIFESTYLE_FIELDS:
        value = existing.get(field)
        if isinstance(value, list) and value:
            profile[field] = [str(item) for item in value if isinstance(item, str) and item.strip()]
    if existing.get("canon_status") == "authored":
        profile["canon_status"] = "authored"
        if isinstance(existing.get("vitals"), dict):
            profile["vitals"] = existing["vitals"]
        if isinstance(existing.get("personality"), str) or existing.get("personality") is None:
            if existing.get("personality"):
                profile["personality"] = existing["personality"]
        if isinstance(existing.get("personality_layers"), dict):
            profile["personality_layers"] = existing["personality_layers"]
        if isinstance(existing.get("background"), list) and existing.get("background"):
            profile["background"] = [
                str(item) for item in existing["background"] if isinstance(item, str) and item.strip()
            ]
        existing_body = existing.get("prompt_body")
        if isinstance(existing_body, dict):
            profile.setdefault("prompt_body", {})
            if isinstance(profile["prompt_body"], dict):
                for key in ("measurement_ranges", "veil_target", "generated_consensus", "repeatable"):
                    if isinstance(existing_body.get(key), dict):
                        profile["prompt_body"][key] = existing_body[key]
        if existing.get("review_status") in REVIEW_STATUSES:
            profile["review_status"] = existing["review_status"]
        if isinstance(existing.get("prompt_clauses"), dict):
            profile["prompt_clauses"] = existing["prompt_clauses"]
        if isinstance(existing.get("veil_bond"), dict):
            profile["veil_bond"] = existing["veil_bond"]
        if isinstance(existing.get("social"), dict):
            profile["social"] = existing["social"]
        if isinstance(existing.get("desire"), dict):
            profile["desire"] = existing["desire"]
        if isinstance(existing.get("lifestyle"), dict):
            profile["lifestyle"] = existing["lifestyle"]
        if isinstance(existing.get("lived"), dict):
            profile["lived"] = existing["lived"]
        if isinstance(existing.get("mbti"), dict):
            profile["mbti"] = existing["mbti"]
        if isinstance(existing.get("health"), dict):
            profile["health"] = existing["health"]
        if isinstance(existing.get("service"), dict):
            profile["service"] = existing["service"]
    return profile


def apply_veil_canon(profile: dict[str, Any], canon: dict[str, Any]) -> dict[str, Any]:
    """Write authored Veil canon onto a profile. Does not touch the author card."""
    slug = profile.get("slug")
    characters = canon.get("characters") if isinstance(canon.get("characters"), dict) else {}
    authored = characters.get(slug) if isinstance(slug, str) else None
    if not isinstance(authored, dict):
        return profile
    vitals = dict(profile.get("vitals") or {})
    birthday = authored.get("birthday")
    vitals.update(
        {
            "age_years": authored.get("age_years", vitals.get("age_years")),
            "age_bracket": authored.get("age_bracket", vitals.get("age_bracket")),
            "birthday": birthday,
            "sign": sun_sign(birthday) if isinstance(birthday, str) else None,
            "birthplace": authored.get("birthplace", vitals.get("birthplace")),
            "current_residence": authored.get("current_residence", vitals.get("current_residence")),
            "family_members": list(authored.get("family_members") or []),
            "lives_with_family": authored.get("lives_with_family", vitals.get("lives_with_family")),
            "sexuality": authored.get("sexuality", vitals.get("sexuality")),
            "sexuality_note": authored.get("sexuality_note", vitals.get("sexuality_note")),
        }
    )
    profile["vitals"] = vitals
    for field in LIFESTYLE_FIELDS:
        if field in authored:
            profile[field] = list(authored[field])
    if isinstance(authored.get("personality_layers"), dict):
        profile["personality_layers"] = authored["personality_layers"]
        if authored["personality_layers"].get("primary"):
            profile["personality"] = authored["personality_layers"]["primary"]
        elif authored.get("personality"):
            profile["personality"] = authored["personality"]
    elif authored.get("personality"):
        profile["personality"] = authored["personality"]
    if isinstance(authored.get("background"), list) and authored.get("background"):
        profile["background"] = [
            str(item) for item in authored["background"] if isinstance(item, str) and item.strip()
        ]
    measurements = authored.get("measurements") if isinstance(authored.get("measurements"), dict) else {}
    prompt_body = profile.setdefault("prompt_body", {})
    if isinstance(prompt_body, dict):
        ranges = dict(prompt_body.get("measurement_ranges") or {})
        ranges["status"] = "authored"
        ranges["class_source"] = "veil_canon"
        ranges["bust_size_class"] = "large"
        ranges["numeric"] = {
            "units": measurements.get("units"),
            "bust": measurements.get("bust"),
            "waist": measurements.get("waist"),
            "hips": measurements.get("hips"),
        }
        prompt_body["measurement_ranges"] = ranges
        prompt_body["veil_target"] = {
            "status": "intended",
            "breast_status": "natural",
            "bust_size_class": "large",
            "bust_shape_hang": "heavy_teardrop",
        }
        prompt_clauses = profile.get("prompt_clauses")
        if isinstance(prompt_clauses, dict):
            body_type = ranges.get("body_type") or "hourglass"
            prompt_clauses["body"] = (
                f"{body_type} build. large bust, heavy teardrop. natural breasts."
            )
    if isinstance(authored.get("veil_bond"), dict):
        profile["veil_bond"] = authored["veil_bond"]
    if isinstance(authored.get("social"), dict):
        profile["social"] = authored["social"]
    if isinstance(authored.get("desire"), dict):
        profile["desire"] = authored["desire"]
    if isinstance(authored.get("lifestyle"), dict):
        profile["lifestyle"] = authored["lifestyle"]
    if isinstance(authored.get("lived"), dict):
        profile["lived"] = authored["lived"]
    if isinstance(authored.get("mbti"), dict):
        profile["mbti"] = authored["mbti"]
    if isinstance(authored.get("health"), dict):
        profile["health"] = authored["health"]
    if isinstance(authored.get("service"), dict):
        profile["service"] = authored["service"]
    profile["canon_status"] = "authored"
    return profile


def load_sisters() -> dict[str, dict[str, Any]]:
    payload = _load_json(SISTERS_PATH)
    sisters = payload.get("sisters") if isinstance(payload, dict) else None
    if not isinstance(sisters, list):
        raise ValueError("veil_sisters.json must contain a sisters array")
    out: dict[str, dict[str, Any]] = {}
    for item in sisters:
        if isinstance(item, dict) and isinstance(item.get("id"), str):
            out[item["id"]] = item
    return out


FAMILY_PAIRS = (
    ("aspen", "irena"),
    ("irena", "helena"),
    ("cora", "xara"),
    ("gabbie", "jada"),
    ("fallon", "sam"),
    ("rayven", "solana"),
)
EX_PAIRS = (
    ("skye", "zoe"),
    ("layla", "chelsea"),
    ("farrah", "bea"),
)
SISTER_EXTRAVERSION = {
    "mira": 74,
    "solenne": 46,
    "vael": 58,
    "lyra": 63,
    "shadow": 27,
    "ashara": 36,
    "nyth": 41,
    "thessa": 51,
    "witness": 34,
}
SOCIAL_OVERRIDES = {
    "marin": 22,
    "nell": 26,
    "taliya": 18,
    "helga": 24,
    "phoenix": 25,
    "jada": 28,
    "amelia": 32,
    "esha": 30,
    "christine": 29,
    "qingyi": 31,
    "skye": 92,
    "fallon": 88,
    "sable": 86,
    "carolina": 84,
    "paige": 83,
    "bea": 80,
    "melanie": 78,
    "khaira": 76,
    "zoe": 70,
    "farrah": 78,
    "starr": 82,
    "alessia": 72,
    "helena": 58,
    "sienna": 55,
    "sloan": 62,
    "leona": 45,
    "roxy": 70,
    "luna": 64,
}
INTROVERT_HINTS = (
    "quiet",
    "insular",
    "private",
    "loner",
    "sparse",
    "stoic",
    "guarded",
    "peripheral",
    "mystery",
    "unwilling to narrate",
)
EXTROVERT_HINTS = (
    "warm",
    "friendly",
    "party",
    "loud",
    "social",
    "center",
    "golden",
    "hang",
    "welcome",
    "life of",
    "uncontained",
)


def _slug_int(slug: str) -> int:
    return int(hashlib.sha256(slug.encode("utf-8")).hexdigest()[:8], 16)


def _pair_int(left: str, right: str) -> int:
    a, b = sorted((left, right))
    return int(hashlib.sha256(f"{a}|{b}".encode("utf-8")).hexdigest()[:8], 16)


def _city_key(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        return ""
    return value.split(",")[0].strip().lower()


def score_extraversion(profile: dict[str, Any]) -> int:
    slug = str(profile.get("slug") or "")
    if slug in SOCIAL_OVERRIDES:
        return SOCIAL_OVERRIDES[slug]
    sister = ""
    bond = profile.get("veil_bond")
    if isinstance(bond, dict) and isinstance(bond.get("sister"), str):
        sister = bond["sister"]
    score = SISTER_EXTRAVERSION.get(sister, 50)
    text = " ".join(
        [
            str(profile.get("personality") or ""),
            str((profile.get("personality_layers") or {}).get("primary") or ""),
            " ".join(profile.get("background") or []),
            " ".join(profile.get("hobbies") or []),
        ]
    ).lower()
    score += 4 * sum(1 for hint in EXTROVERT_HINTS if hint in text)
    score -= 5 * sum(1 for hint in INTROVERT_HINTS if hint in text)
    score += (_slug_int(slug) % 7) - 3
    return max(8, min(96, score))


def social_style(extraversion: int) -> str:
    if extraversion < 40:
        return "introvert"
    if extraversion < 68:
        return "ambivert"
    return "extrovert"


def target_circle_size(slug: str, extraversion: int) -> int:
    jitter = _slug_int(slug) % 3
    if extraversion < 40:
        return 2 + jitter
    if extraversion < 55:
        return 4 + jitter
    if extraversion < 68:
        return 6 + jitter
    if extraversion < 82:
        return 9 + jitter
    if extraversion >= 90 or slug in {"skye", "raquel", "zoe", "carolina"}:
        return 15
    return 12 + jitter


def _family_map() -> dict[str, set[str]]:
    family: dict[str, set[str]] = {}
    for left, right in FAMILY_PAIRS:
        family.setdefault(left, set()).add(right)
        family.setdefault(right, set()).add(left)
    return family


def affinity(left: dict[str, Any], right: dict[str, Any], family: dict[str, set[str]]) -> int:
    left_slug = str(left["slug"])
    right_slug = str(right["slug"])
    score = _pair_int(left_slug, right_slug) % 3
    if right_slug in family.get(left_slug, set()):
        score += 8
    left_city = _city_key((left.get("vitals") or {}).get("current_residence"))
    right_city = _city_key((right.get("vitals") or {}).get("current_residence"))
    if left_city and left_city == right_city:
        score += 4
    left_sister = (left.get("veil_bond") or {}).get("sister")
    right_sister = (right.get("veil_bond") or {}).get("sister")
    if left_sister and left_sister == right_sister:
        score += 2
    left_hobbies = {str(item).lower() for item in left.get("hobbies") or []}
    right_hobbies = {str(item).lower() for item in right.get("hobbies") or []}
    if left_hobbies & right_hobbies:
        score += 2
    left_score = score_extraversion(left)
    right_score = score_extraversion(right)
    if abs(left_score - right_score) <= 15:
        score += 1
    return score


def build_roster_social_graph(profiles: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    by_slug = {str(profile["slug"]): profile for profile in profiles}
    family = _family_map()
    extraversion = {slug: score_extraversion(profile) for slug, profile in by_slug.items()}
    targets = {slug: min(15, target_circle_size(slug, extraversion[slug])) for slug in by_slug}
    neighbors: dict[str, set[str]] = {slug: set() for slug in by_slug}
    pair_score: dict[tuple[str, str], int] = {}

    def add_edge(left: str, right: str) -> None:
        if left == right:
            return
        neighbors[left].add(right)
        neighbors[right].add(left)
        pair_score[tuple(sorted((left, right)))] = affinity(by_slug[left], by_slug[right], family)

    for left, right in FAMILY_PAIRS:
        if left in by_slug and right in by_slug:
            add_edge(left, right)

    changed = True
    while changed:
        changed = False
        needy = sorted(
            (slug for slug in by_slug if len(neighbors[slug]) < targets[slug]),
            key=lambda slug: (targets[slug] - len(neighbors[slug]), extraversion[slug], slug),
            reverse=True,
        )
        for slug in needy:
            if len(neighbors[slug]) >= targets[slug]:
                continue
            candidates = []
            for other in by_slug:
                if other == slug or other in neighbors[slug]:
                    continue
                if len(neighbors[other]) >= 15:
                    continue
                if len(neighbors[other]) >= targets[other] and len(neighbors[slug]) >= 2:
                    continue
                candidates.append((affinity(by_slug[slug], by_slug[other], family), other))
            if not candidates:
                continue
            candidates.sort(key=lambda item: (item[0], item[1]), reverse=True)
            add_edge(slug, candidates[0][1])
            changed = True

    graph: dict[str, dict[str, Any]] = {}
    for slug, profile in by_slug.items():
        ranked = sorted(
            neighbors[slug],
            key=lambda other: (pair_score[tuple(sorted((slug, other)))], other),
            reverse=True,
        )
        friend_cap = 2 if extraversion[slug] < 40 else 3 if extraversion[slug] < 68 else 5
        friends = ranked[: min(friend_cap, len(ranked))]
        acquaintances = ranked[len(friends) :]
        graph[slug] = {
            "style": social_style(extraversion[slug]),
            "extraversion": extraversion[slug],
            "circle_size": len(ranked),
            "friends": friends,
            "acquaintances": acquaintances,
            "exes": [],
        }
    for left, right in EX_PAIRS:
        if left not in graph or right not in graph:
            continue
        graph[left]["exes"].append(right)
        graph[right]["exes"].append(left)
        for slug, other in ((left, right), (right, left)):
            if other in graph[slug]["friends"]:
                graph[slug]["friends"].remove(other)
                if other not in graph[slug]["acquaintances"]:
                    graph[slug]["acquaintances"].append(other)
            graph[slug]["circle_size"] = len(graph[slug]["friends"]) + len(graph[slug]["acquaintances"])
    return graph


def apply_social_graph(*, expected_count: int | None = None) -> tuple[int, list[str]]:
    profiles: list[dict[str, Any]] = []
    errors: list[str] = []
    for path in sorted(PROFILE_DIR.glob("*_profile.json")):
        try:
            payload = _load_json(path)
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"{path.name}: {exc}")
            continue
        if isinstance(payload, dict):
            profiles.append(payload)
    if not profiles:
        errors.append("no profiles found")
        return 0, errors
    if expected_count is not None and len(profiles) != expected_count:
        errors.append(f"expected {expected_count} profiles, found {len(profiles)}")
        return 0, errors
    graph = build_roster_social_graph(profiles)
    written = 0
    for profile in profiles:
        slug = str(profile["slug"])
        profile["social"] = graph[slug]
        profile_path_for_slug(slug).write_text(json.dumps(profile, indent=2) + "\n", encoding="utf-8")
        written += 1
    SOCIAL_GRAPH_PATH.write_text(
        json.dumps(
            {
                "schema": "rly.social_graph.v1",
                "measured": "2026-12-21",
                "note": "Shared RLY friend and acquaintance graph. Circle size follows extraversion. Edges are mutual. A few bisexual characters have former partners listed as exes.",
                "characters": graph,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    if CANON_PATH.is_file():
        try:
            canon = _load_json(CANON_PATH)
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"unable to update canon social: {exc}")
            return written, errors
        if isinstance(canon, dict) and isinstance(canon.get("characters"), dict):
            for slug, social in graph.items():
                if slug in canon["characters"] and isinstance(canon["characters"][slug], dict):
                    canon["characters"][slug]["social"] = social
            CANON_PATH.write_text(json.dumps(canon, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return written, errors


def author_all_profiles() -> tuple[int, list[str]]:
    """Apply the tracked full-roster Veil canon, then rebuild the social graph."""
    written, errors = apply_build_set_canon()
    social_written, social_errors = apply_social_graph()
    errors.extend(social_errors)
    return social_written or written, errors


def apply_build_set_canon() -> tuple[int, list[str]]:
    try:
        canon = _load_json(CANON_PATH)
    except (OSError, json.JSONDecodeError) as exc:
        return 0, [f"unable to load Veil canon: {exc}"]
    if not isinstance(canon, dict):
        return 0, ["Veil canon must be a JSON object"]
    written = 0
    errors: list[str] = []
    characters = canon.get("characters") if isinstance(canon.get("characters"), dict) else {}
    for slug in characters:
        path = profile_path_for_slug(str(slug))
        if not path.is_file():
            errors.append(f"missing profile for {slug}")
            continue
        try:
            profile = _load_json(path)
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"{slug}: {exc}")
            continue
        if not isinstance(profile, dict):
            errors.append(f"{slug}: profile is not an object")
            continue
        path.write_text(json.dumps(apply_veil_canon(profile, canon), indent=2) + "\n", encoding="utf-8")
        written += 1
    return written, errors


def emit_all_profiles() -> tuple[int, list[str]]:
    if not SHELF.is_dir():
        return 0, ["live RLY shelf is not on this machine"]
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    written = 0
    errors: list[str] = []
    for folder in sorted(path for path in SHELF.iterdir() if path.is_dir()):
        if is_archived_folder(folder.name):
            continue
        card_path = folder / "character.json"
        if not card_path.is_file():
            errors.append(f"{folder.name}: missing character.json")
            continue
        try:
            profile = build_profile_from_card(folder)
        except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
            errors.append(f"{folder.name}: {exc}")
            continue
        path = profile_path_for_slug(str(profile["slug"]))
        profile = preserve_lifestyle_fields(profile, path)
        path.write_text(json.dumps(profile, indent=2) + "\n", encoding="utf-8")
        written += 1
    return written, errors


def _print_findings(path: Path, errors: list[str]) -> None:
    print(f"{'OK' if not errors else 'REJECT'}: {path}")
    for error in errors:
        print(f"  {error}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    validate_p = sub.add_parser("validate", help="validate tracked character profiles")
    validate_p.add_argument("--profile", type=Path, default=None)
    validate_p.add_argument("--schema", type=Path, default=None)
    validate_p.add_argument("--all", action="store_true")
    emit_p = sub.add_parser("emit", help="write profiles from live cards")
    emit_p.add_argument("--all", action="store_true")
    canon_p = sub.add_parser("author", help="apply authored Veil canon")
    canon_p.add_argument("--build-set", action="store_true")
    canon_p.add_argument("--all", action="store_true")
    args = parser.parse_args(argv)

    if args.command == "emit":
        if not args.all:
            print("REJECT: emit requires --all")
            return 1
        written, errors = emit_all_profiles()
        print(f"wrote {written} profile(s) under {PROFILE_DIR}")
        for error in errors:
            print(f"  {error}")
        return 1 if errors else 0

    if args.command == "author":
        if args.all:
            written, errors = author_all_profiles()
            print(f"authored {written} profile(s) with Veil sister bonds")
            for error in errors:
                print(f"  {error}")
            return 1 if errors else 0
        if not args.build_set:
            print("REJECT: author requires --build-set or --all")
            return 1
        written, errors = apply_build_set_canon()
        print(f"authored {written} profile(s) from {CANON_PATH}")
        for error in errors:
            print(f"  {error}")
        return 1 if errors else 0

    schema_path = args.schema if args.schema is not None else DEFAULT_SCHEMA
    try:
        schema = _load_json(schema_path)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"REJECT: unable to load schema: {exc}")
        return 1

    paths = sorted(PROFILE_DIR.glob("*_profile.json")) if args.all else [
        args.profile if args.profile is not None else DEFAULT_PROFILE
    ]
    if args.all and not paths:
        print("REJECT: no tracked character profiles")
        return 1
    failed = 0
    for path in paths:
        try:
            payload = _load_json(path)
        except (OSError, json.JSONDecodeError) as exc:
            _print_findings(path, [f"unable to load profile: {exc}"])
            failed += 1
            continue
        if not isinstance(payload, dict):
            errors = ["profile must be a JSON object"]
        else:
            errors = validate_profile(payload, schema)
        _print_findings(path, errors)
        if errors:
            failed += 1
    if args.all:
        print(f"{'OK' if failed == 0 else 'REJECT'}: {len(paths) - failed}/{len(paths)} profiles")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
