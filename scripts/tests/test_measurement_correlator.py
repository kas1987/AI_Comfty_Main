"""
test_measurement_correlator.py — Tests for measurement_correlator.py

Run with: pytest D:/.000_AI/scripts/tests/test_measurement_correlator.py -v
"""
from __future__ import annotations

import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Path setup — no hardcoded absolute paths
# ---------------------------------------------------------------------------

_TESTS_DIR = Path(__file__).resolve().parent
_SCRIPTS_DIR = _TESTS_DIR.parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

import measurement_correlator as mc
from measurement_correlator import (
    correlate,
    parse_bra_cup,
    cup_letter_to_projection,
    classify_height_tier,
    classify_aurora_tier,
    classify_bpi_silhouette,
)


# ---------------------------------------------------------------------------
# WHR
# ---------------------------------------------------------------------------

class TestWHR:
    def test_whr_basic(self):
        rec = correlate({"waist_cm": 80.0, "hip_cm": 100.0})
        assert rec["whr"] == 0.8

    def test_whr_missing_hip(self):
        rec = correlate({"waist_cm": 80.0})
        assert rec["whr"] is None

    def test_whr_missing_waist(self):
        rec = correlate({"hip_cm": 100.0})
        assert rec["whr"] is None


# ---------------------------------------------------------------------------
# BPI
# ---------------------------------------------------------------------------

class TestBPI:
    def test_bpi_basic(self):
        rec = correlate({"bust_cm": 90.0, "waist_cm": 65.0})
        # 90 / 65 = 1.384615... → rounded to 4dp
        assert rec["bpi"] == round(90 / 65, 4)

    def test_bpi_value(self):
        rec = correlate({"bust_cm": 90.0, "waist_cm": 65.0})
        assert abs(rec["bpi"] - 1.3846) < 0.0001

    def test_bpi_missing_bust(self):
        rec = correlate({"waist_cm": 65.0})
        assert rec["bpi"] is None


# ---------------------------------------------------------------------------
# BMI
# ---------------------------------------------------------------------------

class TestBMI:
    def test_bmi_basic(self):
        rec = correlate({"weight_kg": 55.0, "height_cm": 162.0})
        # 55 / 1.62^2 = 55 / 2.6244 = 20.9564...
        expected = round(55 / (1.62 ** 2), 4)
        assert rec["bmi"] == expected

    def test_bmi_approx_20_95(self):
        rec = correlate({"weight_kg": 55.0, "height_cm": 162.0})
        assert abs(rec["bmi"] - 20.95) < 0.01

    def test_bmi_missing_weight(self):
        rec = correlate({"height_cm": 162.0})
        assert rec["bmi"] is None

    def test_bmi_missing_height(self):
        rec = correlate({"weight_kg": 55.0})
        assert rec["bmi"] is None


# ---------------------------------------------------------------------------
# Aurora tier
# ---------------------------------------------------------------------------

class TestAuroraTier:
    """aurora_tier is WHR-based — canonical, matches models.db column."""

    def test_elite_whr(self):
        # 0.689 is Elite centroid per nsfw-body skill
        assert classify_aurora_tier(0.689) == "Elite"

    def test_elite_edge_low(self):
        assert classify_aurora_tier(0.641) == "Elite"

    def test_elite_edge_high(self):
        assert classify_aurora_tier(0.735) == "Elite"

    def test_standard_whr(self):
        assert classify_aurora_tier(0.760) == "Standard"

    def test_athletic_whr(self):
        assert classify_aurora_tier(0.820) == "Athletic"

    def test_below_range_whr(self):
        assert classify_aurora_tier(0.620) == "Below Range"

    def test_elite_via_correlate(self):
        # waist/hip = 65/95 ≈ 0.684 → Elite
        rec = correlate({"bust_cm": 90.0, "waist_cm": 65.0, "hip_cm": 95.0})
        assert rec["aurora_tier"] == "Elite"

    def test_aurora_tier_none_when_waist_or_hip_missing(self):
        rec = correlate({"bust_cm": 90.0, "hip_cm": 100.0})  # no waist
        assert rec["aurora_tier"] is None

    def test_none_input(self):
        assert classify_aurora_tier(None) is None


class TestBpiSilhouette:
    """bpi_silhouette is BPI-based — auxiliary, body-shape label."""

    def test_hourglass_from_bpi_1_38(self):
        # 1.38 >= 1.35 but < 1.5 → Hourglass
        assert classify_bpi_silhouette(1.38) == "Hourglass"

    def test_hourglass_via_correlate(self):
        # bust/waist = 90/65 ≈ 1.385 → Hourglass
        rec = correlate({"bust_cm": 90.0, "waist_cm": 65.0, "hip_cm": 100.0})
        assert rec["bpi_silhouette"] == "Hourglass"

    def test_athletic_silhouette(self):
        assert classify_bpi_silhouette(1.25) == "Athletic"

    def test_doll_silhouette(self):
        assert classify_bpi_silhouette(2.1) == "Doll"

    def test_below_all_silhouette_tiers(self):
        assert classify_bpi_silhouette(1.0) is None

    def test_none_input(self):
        assert classify_bpi_silhouette(None) is None


# ---------------------------------------------------------------------------
# bwh_missing flag
# ---------------------------------------------------------------------------

class TestBwhMissing:
    def test_bwh_missing_when_bust_absent(self):
        rec = correlate({"waist_cm": 65.0, "hip_cm": 100.0})
        assert rec["bwh_missing"] is True

    def test_bwh_not_missing_when_all_present(self):
        rec = correlate({"bust_cm": 90.0, "waist_cm": 65.0, "hip_cm": 100.0})
        assert rec["bwh_missing"] is False

    def test_bwh_missing_but_aurora_tier_still_computed(self):
        # aurora_tier needs only waist+hip (WHR), so can compute even when bust missing.
        # bpi_silhouette needs bust, so it's None here.
        rec = correlate({"waist_cm": 65.0, "hip_cm": 100.0})
        assert rec["bwh_missing"] is True
        assert rec["aurora_tier"] is not None  # WHR = 0.65 → Elite (edge)
        assert rec["bpi_silhouette"] is None   # no bust → no BPI


# ---------------------------------------------------------------------------
# parse_bra_cup
# ---------------------------------------------------------------------------

class TestParseBraCup:
    def test_parse_34d(self):
        band, cup = parse_bra_cup("34D")
        assert band == 34
        assert cup == "D"

    def test_parse_lowercase(self):
        band, cup = parse_bra_cup("34d")
        assert band == 34
        assert cup == "D"

    def test_parse_double_cup(self):
        band, cup = parse_bra_cup("36DD")
        assert band == 36
        assert cup == "DD"

    def test_parse_invalid_returns_none(self):
        band, cup = parse_bra_cup("invalid")
        assert band is None
        assert cup is None

    def test_parse_empty_returns_none(self):
        band, cup = parse_bra_cup("")
        assert band is None
        assert cup is None

    def test_parse_none_input_returns_none(self):
        band, cup = parse_bra_cup(None)
        assert band is None
        assert cup is None

    def test_parse_unknown_cup_letter(self):
        # "Z" is not a valid cup letter
        band, cup = parse_bra_cup("34Z")
        assert band is None
        assert cup is None


# ---------------------------------------------------------------------------
# cup_letter_to_projection
# ---------------------------------------------------------------------------

class TestCupLetterToProjection:
    def test_34d_returns_4_0(self):
        result = cup_letter_to_projection(34, "D")
        assert result == 4.0

    def test_32a_adjustment(self):
        # A base=2.5, band 32 adjustment=+0.2 → 2.7
        result = cup_letter_to_projection(32, "A")
        assert result == 2.7

    def test_38d_adjustment(self):
        # D base=4.0, band 38 adjustment=-0.1 → 3.9
        result = cup_letter_to_projection(38, "D")
        assert result == 3.9

    def test_unknown_cup_returns_none(self):
        result = cup_letter_to_projection(34, "Z")
        assert result is None

    def test_unknown_band_uses_zero_adjustment(self):
        # Band 44 not in BAND_ADJUSTMENTS → adjustment=0.0
        result = cup_letter_to_projection(44, "C")
        assert result == 3.5  # C base=3.5, no adjustment


# ---------------------------------------------------------------------------
# All fields null → grade D
# ---------------------------------------------------------------------------

class TestEmptyRecord:
    def test_all_fields_null(self):
        rec = correlate({})
        assert rec["bpi"] is None
        assert rec["whr"] is None
        assert rec["bpi_g"] is None
        assert rec["bmi"] is None
        assert rec["whtr"] is None
        assert rec["curve_index"] is None
        assert rec["aurora_tier"] is None
        assert rec["height_tier"] is None
        assert rec["aurora_confidence_grade"] == "D"
        assert rec["bwh_missing"] is True

    def test_grade_d_with_none_values(self):
        rec = correlate({"bust_cm": None, "waist_cm": None, "hip_cm": None})
        assert rec["aurora_confidence_grade"] == "D"


# ---------------------------------------------------------------------------
# Confidence grade
# ---------------------------------------------------------------------------

class TestConfidenceGrade:
    def test_grade_a_all_bwh_present(self):
        rec = correlate({"bust_cm": 90.0, "waist_cm": 65.0, "hip_cm": 100.0})
        assert rec["aurora_confidence_grade"] == "A"

    def test_grade_b_two_bwh_plus_bra(self):
        rec = correlate({"waist_cm": 65.0, "hip_cm": 100.0, "bra_cup": "34D"})
        assert rec["aurora_confidence_grade"] == "B"

    def test_grade_c_bra_only(self):
        rec = correlate({"bra_cup": "34D"})
        assert rec["aurora_confidence_grade"] == "C"

    def test_grade_d_no_measurements(self):
        rec = correlate({})
        assert rec["aurora_confidence_grade"] == "D"


# ---------------------------------------------------------------------------
# Rounding
# ---------------------------------------------------------------------------

class TestRounding:
    def test_all_numerics_are_4dp(self):
        rec = correlate({
            "bust_cm": 91.3,
            "waist_cm": 63.7,
            "hip_cm": 97.1,
            "height_cm": 165.0,
            "weight_kg": 58.2,
        })
        numeric_keys = ["bpi", "whr", "bpi_g", "bmi", "whtr", "curve_index"]
        for key in numeric_keys:
            val = rec[key]
            assert val is not None, f"{key} should not be None"
            # Check at most 4 decimal places
            s = str(val)
            if "." in s:
                decimals = len(s.split(".")[1])
                assert decimals <= 4, f"{key}={val} has more than 4 decimal places"


# ---------------------------------------------------------------------------
# No hardcoded paths guard
# ---------------------------------------------------------------------------

class TestNoPaths:
    def test_module_path_is_relative(self):
        # Confirm the module uses __file__ resolution, not a hardcoded drive path
        src = Path(mc.__file__).read_text(encoding="utf-8")
        assert "C:\\" not in src
        assert "D:\\" not in src
