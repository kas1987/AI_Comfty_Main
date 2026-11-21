"""Unit tests for Meta intake dual-unit + cup alias normalization."""
from __future__ import annotations

from comfyui_harness.meta_normalize import (
    conflict_matrix,
    cup_size_class,
    in_to_cm,
    normalize_cup_letter,
    normalize_observation,
    parse_bra,
    parse_height_cm,
    parse_measurements_in,
    parse_weight_kg,
)


def test_ddd_alias_to_f():
    assert normalize_cup_letter("DDD") == "F"
    assert normalize_cup_letter("ddd") == "F"
    assert parse_bra("34DDD") == (34, "F")
    assert parse_bra("32DD") == (32, "DD")


def test_cup_size_class_bridge_key():
    assert cup_size_class("F", True) == "f cup enhanced"
    assert cup_size_class("DD", False) == "dd cup natural"
    assert cup_size_class("F", None) is None


def test_normalize_observation_dual_units_and_cup():
    obs = normalize_observation(
        {
            "height_cm": 170,
            "weight_kg": 58,
            "measurements": "34DDD-26-36",
            "boobs": "Fake",
            "hair_color": "Black",
        }
    )
    assert obs["height_cm"] == 170
    assert obs["height_ft_in"] == "5'7\""
    assert obs["weight_lb"] == 127.9
    assert obs["bust_in"] == 34
    assert obs["waist_in"] == 26
    assert obs["hip_in"] == 36
    assert obs["cup_letter"] == "F"
    assert obs["bra_band"] == 34
    assert obs["breast_implant"] is True
    assert obs["cup_size_class"] == "f cup enhanced"
    assert abs(in_to_cm(34) - 86.4) < 0.05


def test_measurements_parse():
    m = parse_measurements_in("34DDD-26-36")
    assert m["cup_letter"] == "F"
    assert m["bust_in"] == 34


def test_dual_unit_text_parsers():
    assert parse_height_cm("5 feet, 7 inches (170 cm)") == 170.0
    assert parse_height_cm("5'5\" (or 165 cm)") == 165.0
    assert parse_height_cm("5 ft 7 in (1.70 m)") == 170.0
    assert parse_weight_kg("123 lbs (56 kg)") == 56.0
    assert parse_weight_kg("129 lbs (or 59 kg)") == 59.0
    assert parse_weight_kg("129 lb (59 kg)") == 59.0


def test_conflict_matrix_height_stable():
    rows = conflict_matrix(
        {
            "freeones": {"height_cm": 170.0, "cup_letter": "F"},
            "babepedia": {"height_cm": 165.0, "cup_letter": "DD"},
        },
        profile={"physical": {"height_cm": 165, "cup_letter": "F"}},
    )
    by_field = {r["field"]: r for r in rows}
    assert by_field["height_cm"]["stability"] == "stable"
    assert by_field["height_cm"]["status"] == "source_conflict"
    assert "cup_letter" in by_field
