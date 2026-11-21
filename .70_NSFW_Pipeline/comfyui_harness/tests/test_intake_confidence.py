"""Tests for multi-source intake confidence."""
from __future__ import annotations

from comfyui_harness.intake_confidence import score_field, score_probe


def test_two_source_agreement_marks_profile_wrong():
    obs = {
        "freeones": {"height_cm": 170.0},
        "babepedia": {"height_cm": 170.0},
        "boobpedia": {"height_cm": 165.0},
    }
    r = score_field("height_cm", obs, profile_value=165)
    assert r is not None
    assert r["action"] == "profile_likely_wrong"
    assert r["recommended"] == 170.0
    assert r["n_agree"] == 2
    assert r["confidence"] >= 0.72


def test_three_source_higher_confidence():
    obs = {
        "freeones": {"height_cm": 170.0},
        "babepedia": {"height_cm": 170.0},
        "boobpedia": {"height_cm": 170.0},
    }
    r = score_field("height_cm", obs, profile_value=165)
    assert r["n_agree"] == 3
    assert r["confidence"] >= 0.88


def test_confirm_when_profile_matches():
    obs = {
        "freeones": {"cup_letter": "F"},
        "boobpedia": {"cup_letter": "F"},
    }
    r = score_field("cup_letter", obs, profile_value="F")
    assert r["action"] == "confirm"


def test_null_fill():
    obs = {
        "freeones": {"cup_size_class": "f cup enhanced"},
        "babepedia": {"cup_size_class": "f cup enhanced"},
    }
    r = score_field("cup_size_class", obs, profile_value=None)
    assert r["action"] == "null_fill"
    assert r["confidence"] >= 0.68


def test_single_source_no_overturn():
    obs = {"babepedia": {"height_cm": 170.0}}
    assert score_field("height_cm", obs, profile_value=165) is None


def test_score_probe_smoke():
    probe = {
        "slug": "demo",
        "sources": {
            "freeones": {
                "http_status": 200,
                "normalized": {"height_cm": 170.0, "cup_letter": "F"},
            },
            "babepedia": {
                "http_status": 200,
                "normalized": {"height_cm": 170.0, "cup_letter": "F"},
            },
        },
        "profile_physical": {"height_cm": 165, "cup_letter": "DD"},
        "conflicts": [],
        "cup_size_class_candidates": {},
    }
    s = score_probe(probe)
    assert s["summary"]["profile_likely_wrong"] >= 1
