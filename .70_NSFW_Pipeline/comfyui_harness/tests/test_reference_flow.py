"""Branch rules for the atlas reference flow."""
from __future__ import annotations

import json

from comfyui_harness.reference_flow import (
    chest_anatomy_allowed,
    decide_passes,
    open_tiers,
    parse_act_json,
    parse_chest_json,
    parse_clothing_json,
    parse_face_json,
    parse_w0_json,
    pipeline_for,
    assemble_facts,
    w1_record,
)


def test_unknown_person_count_is_a_partial_path() -> None:
    decision = decide_passes(
        {"person_count": "unknown", "face_visible": "full", "usable_identity": True}
    )
    assert decision == {"gate": "partial", "run_clothing": False}


def test_partner_still_asks_clothing() -> None:
    decision = decide_passes(
        {"person_count": "2plus", "face_visible": "full", "usable_identity": True}
    )
    assert decision == {"gate": "partner", "run_clothing": True}


def test_solo_without_a_face_still_asks_clothing() -> None:
    decision = decide_passes(
        {"person_count": "1", "face_visible": "none", "usable_identity": False}
    )
    assert decision == {"gate": "solo", "run_clothing": True}


def test_w0_and_w1_open_named_paths() -> None:
    cases = [
        (("unknown", "unknown", "full", True, "nude"), ["content_review", "partial_frame"]),
        (("nsfw", "unknown", "none", False, "unknown"), ["nsfw_context", "partial_frame", "quality"]),
        (("sfw", "1", "full", True, "clothed"), ["face", "quality"]),
        (("sfw", "1", "full", True, "nude"), ["chest", "face", "quality"]),
        (("nsfw", "1", "full", True, "nude"), ["nsfw_context", "chest", "face", "quality"]),
        (("nsfw", "2plus", "full", False, "clothed"), ["nsfw_context", "face", "quality"]),
        (("sfw", "2plus", "none", False, "nude"), ["chest", "quality"]),
        (("unknown", "1", "full", True, "lingerie"), ["content_review", "face"]),
    ]
    for (content, person, face, usable, clothing), expected in cases:
        w0 = parse_w0_json(json.dumps({"content": content}))
        w1 = w1_record(
            {"person_count": person, "face_visible": face, "usable_identity": usable},
            clothing,
        )
        assert open_tiers(w1, w0) == expected


def test_solo_and_partner_share_one_fact_record() -> None:
    w0 = {"content": "nsfw"}
    w1 = w1_record(
        {"person_count": "1", "face_visible": "full", "usable_identity": True},
        "nude",
    )
    facts = assemble_facts(w0, "solo", w1, {"torso": "reclined"}, {"eyes": "open"})
    assert facts["content"] == "nsfw"
    assert facts["gate"] == "solo"
    assert facts["clothing"] == "nude"
    assert facts["chest"]["torso"] == "reclined"
    assert facts["face"]["eyes"] == "open"


def test_act_folder_skips_the_profile_questions() -> None:
    assert pipeline_for(r"D:\media\act_references\blowbang_bukkake") == "act"
    assert pipeline_for(r"D:\profiles\lolly_gartner\sources\pornpics") == "profile"
    parsed = parse_act_json(
        '{"fluid_on_face": "yes", "other_person_visible": "yes", "eyes": "closed"}'
    )
    assert parsed == {
        "fluid_on_face": "yes",
        "other_person_visible": "yes",
        "eyes": "closed",
    }
    assert parse_clothing_json('{"clothing": "lingerie"}') == "lingerie"
    assert chest_anatomy_allowed("nude") is True
    assert chest_anatomy_allowed("clothed") is False
    assert chest_anatomy_allowed("lingerie") is False
    assert chest_anatomy_allowed("unknown") is False


def test_chest_parser_splits_torso_from_view() -> None:
    parsed = parse_chest_json(
        '{"chest_visible": false, "torso": "upright", "view": "three-quarter", "occluded": false}'
    )
    assert parsed == {
        "chest_visible": False,
        "torso": "upright",
        "view": "three_quarter",
        "occluded": False,
    }


def test_face_parser_rejects_unknown_gaze() -> None:
    parsed = parse_face_json('{"eyes": "open", "gaze": "sideways", "face_large": false}')
    assert parsed["gaze"] == "unknown"
    assert parsed["face_large"] is False
