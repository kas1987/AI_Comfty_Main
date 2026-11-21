from __future__ import annotations

import json
from pathlib import Path

from comfyui_harness.tag_map import (
    dry_run_observation,
    map_observation,
    recipe_from_mapped,
)
from comfyui_harness.vision_extract import (
    observation_from_dict,
    parse_fluid_confirm_json,
    parse_observation_json,
)

_FIXTURES = Path(__file__).resolve().parent / "fixtures" / "vision_observations.json"


def _fixtures() -> dict:
    return json.loads(_FIXTURES.read_text(encoding="utf-8"))


def test_parse_observation_strips_fences_and_validates():
    raw = """```json
    {"hair_color": "BROWN", "hair_length": "long", "eye_color": "blue",
     "skin_tone": "fair", "freckles": true, "clothing": "lingerie",
     "pose": "standing", "breast_size_band": "large",
     "fluid_present": false, "fluid_region": "none", "notes": "x"}
    ```"""
    obs = parse_observation_json(raw)
    assert obs.hair_color == "brown"
    assert obs.clothing == "lingerie"
    assert obs.freckles is True
    assert obs.fluid_region == "none"


def test_invalid_clothing_becomes_unknown():
    obs = observation_from_dict(
        {
            "hair_color": "brown",
            "clothing": "spacesuit",
            "breast_size_band": "medium",
            "fluid_present": False,
            "fluid_region": "face",
        }
    )
    assert obs.clothing == "unknown"
    # fluid_present false clears region
    assert obs.fluid_region == "none"


def test_map_kira_lingerie_fixture():
    fx = _fixtures()["kira_lingerie"]
    obs = observation_from_dict(fx["observation"])
    mapped = map_observation(obs)
    for tag in fx["expect_subject_contains"]:
        assert tag in mapped.subject_tags, mapped.subject_tags
    assert mapped.act_tags == []
    assert any(r.startswith("notes:") for r in mapped.rejected)


def test_map_kira_facial_fixture():
    fx = _fixtures()["kira_facial"]
    obs = observation_from_dict(fx["observation"])
    mapped = map_observation(obs)
    for tag in fx["expect_subject_contains"]:
        assert tag in mapped.subject_tags
    for tag in fx["expect_act_contains"]:
        assert tag in mapped.act_tags
    assert any("kneeling" in c for c in mapped.camera_tags)


def test_map_lived_in_clothed_fixture():
    fx = _fixtures()["lived_in_clothed"]
    obs = observation_from_dict(fx["observation"])
    mapped = map_observation(obs)
    for tag in fx["expect_subject_contains"]:
        assert tag in mapped.subject_tags
    for tag in fx["expect_subject_excludes"]:
        assert tag not in mapped.subject_tags
    assert any("standing" in c for c in mapped.camera_tags)


def test_recipe_dry_run_excludes_notes_and_uses_family_quality():
    fx = _fixtures()["kira_lingerie"]
    obs = observation_from_dict(fx["observation"])
    out = dry_run_observation(obs, family="pony")
    assert out["provisional"] is True
    assert out["recipe"]["quality"].startswith("score_9")
    assert "must not enter" not in out["positive"]
    assert "window light" not in out["positive"]
    assert "Brunette" in out["positive"]
    assert "Lingerie" in out["positive"]


def test_recipe_from_mapped_bsy_quality():
    fx = _fixtures()["kira_facial"]
    mapped = map_observation(observation_from_dict(fx["observation"]))
    recipe = recipe_from_mapped(mapped, family="bsy")
    pos, _neg = recipe.render()
    assert "Stable_Yogis_PDXL_Positives" not in pos
    assert "Cum On Face" in pos


def test_no_essay_sentences_in_positive():
    fx = _fixtures()["kira_lingerie"]
    out = dry_run_observation(observation_from_dict(fx["observation"]), family="bsy")
    # Comma-tag style: no multi-clause prose
    assert ". " not in out["positive"]
    assert "SUBJECT:" not in out["positive"]


def test_wet_bath_hard_negative_clears_fluid_act_tags():
    fx = _fixtures()["wet_bath_hard_negative"]
    obs = observation_from_dict(fx["observation"])
    assert obs.fluid_present is False
    assert obs.setting == "bath"
    mapped = map_observation(obs)
    for tag in fx["expect_subject_contains"]:
        assert tag in mapped.subject_tags
    for tag in fx["expect_act_excludes"]:
        assert tag not in mapped.act_tags
        assert tag not in mapped.high_risk_act_tags
    assert mapped.high_risk_act_tags == []
    for needle in fx["expect_rejected_contains"]:
        assert any(needle in r for r in mapped.rejected), mapped.rejected


def test_parse_fluid_confirm_json():
    r = parse_fluid_confirm_json(
        '{"confirm_fluid": false, "fluid_region": "chest", "reject_reason": "water"}'
    )
    assert r.confirm_fluid is False
    assert r.fluid_region == "none"
    assert "water" in r.reject_reason


def test_facial_high_risk_act_listed():
    fx = _fixtures()["kira_facial"]
    mapped = map_observation(observation_from_dict(fx["observation"]))
    assert "Cum On Face" in mapped.high_risk_act_tags


def test_black_hair_never_emits_ebony():
    """Kira Queen poison: hair black must not resolve to Ethnicity Ebony."""
    from comfyui_harness.tag_map import resolve_micro_tag

    obs = observation_from_dict(
        {
            "hair_color": "black",
            "hair_length": "long",
            "eye_color": "blue",
            "skin_tone": "fair",
            "freckles": False,
            "clothing": "lingerie",
            "pose": "standing",
            "setting": "indoor",
            "breast_size_band": "huge",
            "fluid_present": False,
            "fluid_region": "none",
        }
    )
    mapped = map_observation(obs)
    assert "Ebony" not in mapped.subject_tags, mapped.subject_tags
    assert "Black Hair" in mapped.subject_tags, mapped.subject_tags
    assert resolve_micro_tag("Black", category="Hair Color") == "Black"
    assert resolve_micro_tag("Black Hair", category="Hair Color") == "Black Hair"
    # Exact canonical tag names win over shared prompts (black≠Ebony)
    assert resolve_micro_tag("black") == "Black"
    assert resolve_micro_tag("ebony") == "Ebony"
    assert resolve_micro_tag("black", category="Ethnicity") == "Ebony"
