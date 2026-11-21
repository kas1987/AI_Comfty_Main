from __future__ import annotations

import json
from pathlib import Path

from comfyui_harness.gallery_waves import (
    apply_w4_gates,
    normalize_waves,
    parse_wave_list,
    validate_wave_payload,
    wave_prompt,
)

_FX = Path(__file__).resolve().parent / "fixtures" / "gallery_wave_fixtures.json"


def _fixtures() -> dict:
    return json.loads(_FX.read_text(encoding="utf-8"))


def test_parse_wave_list_default():
    assert parse_wave_list("") == ["w1", "w2"]
    assert parse_wave_list("w1,w2,w4") == ["w1", "w2", "w4"]


def test_wave_prompt_mentions_keys():
    p = wave_prompt("w1")
    assert "hair_color" in p
    assert "ethnicity" not in p.lower() or "Do NOT include ethnicity" in p


def test_kira_black_hair_no_ebony():
    case = _fixtures()["kira_queen_w1_w2_black_hair"]
    waves = {w: validate_wave_payload(w, payload) for w, payload in case["waves"].items()}
    status = {w: "ok" for w in waves}
    norm = normalize_waves(case["slug"], waves, status, family="pony")
    assert "Ebony" not in norm.subject_tags
    assert "Ebony" not in norm.positive
    assert "Black Hair" in norm.subject_tags
    assert norm.poison == []


def test_addison_blonde_control():
    case = _fixtures()["addison_ivy_w1_w2_blonde"]
    waves = {w: validate_wave_payload(w, payload) for w, payload in case["waves"].items()}
    status = {w: "ok" for w in waves}
    norm = normalize_waves(case["slug"], waves, status, family="pony")
    assert "Ebony" not in norm.subject_tags
    assert "African" not in norm.subject_tags
    assert "Blonde" in norm.subject_tags
    assert norm.trigger_word == "addison ivy"


def test_w5_skip_no_fluid_tags():
    case = _fixtures()["kira_w4_no_fluid_skips_w5"]
    waves = {w: validate_wave_payload(w, payload) for w, payload in case["waves"].items()}
    status = dict(case["wave_status"])
    norm = normalize_waves(case["slug"], waves, status, family="pony")
    assert norm.fluid_tags == []
    assert "Cum On Pussy" not in norm.positive
    # hjonly should map to some oral/hand micro if present
    assert status["w5"] == "skipped_no_fluid"


def test_validate_w4_clears_acts_when_not_visible():
    cleaned = validate_wave_payload(
        "w4",
        {
            "act_visible": False,
            "acts": ["facial", "bogus"],
            "act_confidence": "high",
            "partners": "solo",
            "toys_visible": False,
            "fluid_cue": True,
            "notes": "",
        },
    )
    assert cleaned["acts"] == []
    assert cleaned["act_visible"] is False
    assert cleaned["act_confidence"] == "low"
    assert cleaned["fluid_cue"] is False


def test_w4_high_conf_forbidden_when_not_visible():
    out = apply_w4_gates(
        {
            "act_visible": False,
            "acts": ["blowjob_only"],
            "act_confidence": "high",
            "partners": "hetero_pair",
            "fluid_cue": False,
        }
    )
    assert out["acts"] == []
    assert out["act_visible"] is False
    assert out["act_confidence"] == "low"


def test_w4_role_acts_never_emit_piv_micro():
    waves = {
        "w4": validate_wave_payload(
            "w4",
            {
                "act_visible": True,
                "acts": ["anal", "bottom"],
                "act_confidence": "high",
                "partners": "hetero_pair",
                "toys_visible": False,
                "fluid_cue": False,
            },
        )
    }
    norm = normalize_waves("kira_queen", waves, {"w4": "ok"}, family="pony")
    assert "anal" in (waves["w4"]["acts"])
    assert "bottom" in (waves["w4"]["acts"])  # kept as role flag with penetration
    assert "Vaginal Sex" not in norm.act_tags
    assert "Penis In Vagina" not in norm.act_tags


def test_w4_gates_drop_facial_without_fluid_cue():
    out = apply_w4_gates(
        {
            "act_visible": True,
            "acts": ["blowjob_only", "facial"],
            "act_confidence": "high",
            "partners": "hetero_pair",
            "fluid_cue": False,
        }
    )
    assert out["acts"] == ["blowjob_only"]
    assert out["act_visible"] is True


def test_w4_gates_drop_role_without_penetration():
    out = apply_w4_gates(
        {
            "act_visible": True,
            "acts": ["blowjob_only", "bottom", "top"],
            "act_confidence": "high",
            "partners": "hetero_pair",
            "fluid_cue": False,
        }
    )
    assert out["acts"] == ["blowjob_only"]


def test_w4_gates_keep_role_with_anal():
    out = apply_w4_gates(
        {
            "act_visible": True,
            "acts": ["anal", "bottom"],
            "act_confidence": "high",
            "partners": "hetero_pair",
            "fluid_cue": False,
        }
    )
    assert out["acts"] == ["anal", "bottom"]


def test_w4_gates_single_primary_when_not_high_conf():
    out = apply_w4_gates(
        {
            "act_visible": True,
            "acts": ["blowjob_only", "footjob"],
            "act_confidence": "medium",
            "partners": "hetero_pair",
            "fluid_cue": False,
        }
    )
    assert out["acts"] == ["blowjob_only"]


def test_w4_gates_clear_fluid_cue_when_no_acts():
    out = apply_w4_gates(
        {
            "act_visible": False,
            "acts": ["facial"],
            "act_confidence": "high",
            "partners": "hetero_pair",
            "fluid_cue": True,
        }
    )
    assert out["acts"] == []
    assert out["fluid_cue"] is False
    assert out["act_confidence"] == "low"


def test_normalize_gated_blowjob_no_piv_micro():
    waves = {
        "w4": validate_wave_payload(
            "w4",
            {
                "act_visible": True,
                "acts": ["blowjob_only", "top"],
                "act_confidence": "high",
                "partners": "hetero_pair",
                "toys_visible": False,
                "fluid_cue": False,
            },
        )
    }
    norm = normalize_waves("kira_queen", waves, {"w4": "ok"}, family="pony")
    assert "Blowjob" in norm.act_tags
    assert "Vaginal Sex" not in norm.act_tags
    assert "Penis In Vagina" not in norm.act_tags
