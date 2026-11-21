from __future__ import annotations

from comfyui_harness.gallery_quality import (
    WARN_MULTI_COMPONENT,
    WARN_WEAK_IDENTITY,
    apply_multi_component_corrections,
    score_observation_quality,
)
from comfyui_harness.gallery_waves import normalize_waves


def test_multi_component_corrections_from_penis_pose():
    waves = {
        "w3": {
            "multi_person": False,
            "pose": "kneeling holding a penis",
            "setting": "bedroom",
            "notes": "",
        },
        "w4": {
            "acts": ["facial"],
            "partners": "solo",
            "act_confidence": "high",
            "fluid_cue": True,
        },
    }
    notes = apply_multi_component_corrections(waves)
    assert waves["w3"]["multi_person"] is True
    assert waves["w4"]["partners"] != "solo"
    assert notes


def test_solo_multi_component_routes_to_31():
    waves = {
        "w1": {"face_visible": "full", "gaze": "camera", "hair_color": "black"},
        "w3": {
            "multi_person": True,
            "pose": "oral",
            "setting": "bedroom",
            "clothing": "nude",
        },
        "w4": {
            "acts": ["facial"],
            "partners": "hetero_pair",
            "act_confidence": "high",
            "fluid_cue": True,
        },
    }
    report = score_observation_quality(
        waves=waves,
        wave_status={"w1": "ok", "w3": "ok", "w4": "ok"},
        meta_conflicts=[],
        body_conflicts=[],
        face_conflicts=[],
        poison=[],
        lane="solo_char",
    )
    assert report.multi_component
    assert WARN_MULTI_COMPONENT in report.codes()
    assert report.route == "multi_act"
    assert report.route_stage == "31_wave_multi_act"
    assert report.needs_second_pass


def test_weak_identity_routes_to_32():
    waves = {
        "w1": {"face_visible": "none", "gaze": "away"},
        "w3": {"multi_person": False, "setting": "outdoor", "pose": "walking"},
        "w4": {"acts": [], "partners": "solo", "act_confidence": "low"},
    }
    report = score_observation_quality(
        waves=waves,
        wave_status={"w1": "ok", "w3": "ok", "w4": "ok"},
        meta_conflicts=[],
        body_conflicts=[],
        face_conflicts=[],
        poison=[],
        lane="solo_char",
    )
    assert WARN_WEAK_IDENTITY in report.codes()
    assert report.route == "second_pass"
    assert report.route_stage == "32_second_pass"


def test_group_hint_sets_partners_group():
    waves = {
        "w3": {
            "multi_person": True,
            "pose": "threesome on bed",
            "setting": "bedroom",
            "notes": "",
        },
        "w4": {
            "acts": ["blowjob_only"],
            "partners": "hetero_pair",
            "act_confidence": "high",
            "fluid_cue": False,
        },
    }
    notes = apply_multi_component_corrections(waves)
    assert waves["w4"]["partners"] == "group"
    assert any("group" in n for n in notes)


def test_bare_multi_flag_routes_to_32_not_31():
    waves = {
        "w1": {"face_visible": "full", "gaze": "at_viewer"},
        "w3": {
            "multi_person": True,
            "setting": "indoor",
            "pose": "walking while looking at phone",
        },
        "w4": {"acts": [], "partners": "solo", "act_confidence": "low"},
    }
    report = score_observation_quality(
        waves=waves,
        wave_status={"w1": "ok", "w3": "ok", "w4": "ok"},
        meta_conflicts=[],
        body_conflicts=[],
        face_conflicts=[],
        poison=[],
        lane="solo_char",
    )
    assert not report.multi_component
    assert report.route == "second_pass"
    assert report.route_stage == "32_second_pass"


def test_ethnicity_obs_warns_but_keeps():
    waves = {
        "w1": {"face_visible": "full", "gaze": "camera", "hair_color": "black"},
        "w2": {"ethnicity_obs": "latina", "breast_size_band": "large"},
        "w3": {"multi_person": False, "setting": "indoor", "clothing": "lingerie"},
        "w4": {"acts": [], "partners": "solo", "act_confidence": "low"},
    }
    report = score_observation_quality(
        waves=waves,
        wave_status={w: "ok" for w in waves},
        meta_conflicts=[{"field": "ethnicity", "observation": "latina"}],
        body_conflicts=[],
        face_conflicts=[],
        poison=[],
        lane="solo_char",
    )
    assert report.confidence == "medium"
    assert report.route == "keep"
    assert not report.needs_second_pass


def test_normalize_strips_partnered_acts_from_solo_caption():
    waves = {
        "w1": {
            "face_visible": "full",
            "gaze": "camera",
            "hair_color": "black",
            "hair_length": "long",
            "eye_color": "blue",
            "skin_tone": "light",
        },
        "w3": {
            "multi_person": True,
            "pose": "holding penis",
            "setting": "bedroom",
            "clothing": "nude",
        },
        "w4": {
            "act_visible": True,
            "acts": ["facial"],
            "partners": "hetero_pair",
            "act_confidence": "high",
            "fluid_cue": True,
            "toys_visible": False,
        },
    }
    status = {w: "ok" for w in waves}
    norm = normalize_waves("kira_queen", waves, status, family="pony", lane="solo_char")
    assert norm.quality is not None
    assert norm.quality.route == "multi_act"
    # Research act_tags may still hold Micro; identity positive must not
    pos = norm.positive.lower()
    assert "blowjob" not in pos
    assert "cum on" not in pos
    assert "facial" not in pos
