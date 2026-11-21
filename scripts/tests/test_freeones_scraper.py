"""
test_freeones_scraper.py — Unit tests for freeones_scraper.py

Uses fixture HTML strings and tmp_path. No live HTTP.
"""
import json
import sqlite3
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS_DIR))

from freeones_scraper import (
    ft_in_to_cm,
    lbs_to_kg,
    merge_into_profile,
    parse_bio_page,
    parse_measurements,
)

# ---------------------------------------------------------------------------
# Fixture HTML
# ---------------------------------------------------------------------------

_HTML_FULL_BIO = """
<html><body>
<dl>
  <dt>Height</dt><dd>170 cm</dd>
  <dt>Weight</dt><dd>55 kg</dd>
  <dt>Measurements</dt><dd>34B-24-36</dd>
  <dt>Eye Color</dt><dd>Blue</dd>
  <dt>Hair Color</dt><dd>Blonde</dd>
  <dt>Ethnicity</dt><dd>Caucasian</dd>
  <dt>Nationality</dt><dd>American</dd>
  <dt>Date of Birth</dt><dd>1990-05-15</dd>
  <dt>Career Start</dt><dd>2012</dd>
  <dt>Also Known As</dt><dd>Dee W, Dee Williams</dd>
</dl>
<a href="https://www.pornpics.com/galleries/dee-williams-hot-123456/">Gallery</a>
<a href="https://onlyfans.com/deewilliams">OnlyFans</a>
</body></html>
"""

_HTML_PARTIAL_BIO = """
<html><body>
<dl>
  <dt>Height</dt><dd>5'7"</dd>
  <dt>Weight</dt><dd>130 lbs</dd>
  <dt>Hair Color</dt><dd>Brunette</dd>
</dl>
</body></html>
"""

_HTML_NO_DATA = """
<html><body><p>Profile not found.</p></body></html>
"""

_HTML_IMPERIAL = """
<html><body>
<dl>
  <dt>Height</dt><dd>5ft 7in</dd>
  <dt>Weight</dt><dd>130 lbs</dd>
</dl>
</body></html>
"""


# ---------------------------------------------------------------------------
# Unit conversion tests
# ---------------------------------------------------------------------------

class TestUnitConversions:
    def test_parse_height_metric_cm(self):
        assert ft_in_to_cm("170 cm") is None  # metric goes through parse_cm not ft_in_to_cm
        from freeones_scraper import parse_cm
        assert parse_cm("170 cm") == 170.0

    def test_parse_height_imperial_feet_inches(self):
        result = ft_in_to_cm("5'7\"")
        assert result is not None
        assert abs(result - 170.2) < 1.0

    def test_parse_height_imperial_ft_in(self):
        result = ft_in_to_cm("5ft 7in")
        assert result is not None
        assert abs(result - 170.2) < 1.0

    def test_parse_weight_kg_direct(self):
        result = lbs_to_kg("130 lbs")
        assert result is not None
        assert abs(result - 59.0) < 1.0

    def test_parse_weight_lb_abbrev(self):
        result = lbs_to_kg("130lb")
        assert result is not None

    def test_parse_weight_returns_none_for_kg_string(self):
        # lbs_to_kg should not parse kg strings (that's parse_cm's job)
        result = lbs_to_kg("55 kg")
        assert result is None


# ---------------------------------------------------------------------------
# parse_measurements tests
# ---------------------------------------------------------------------------

class TestParseMeasurements:
    def test_full_measurement_with_cup(self):
        result = parse_measurements("34B-24-36")
        assert result["bust_cm"] == pytest.approx(34 * 2.54, abs=0.1)
        assert result["waist_cm"] == pytest.approx(24 * 2.54, abs=0.1)
        assert result["hip_cm"] == pytest.approx(36 * 2.54, abs=0.1)
        assert result["bra_cup"] == "B"

    def test_measurement_without_cup(self):
        result = parse_measurements("34-24-36")
        assert "bust_cm" in result
        assert "bra_cup" not in result

    def test_measurement_uppercase_cup(self):
        result = parse_measurements("36DD-28-38")
        assert result["bra_cup"] == "DD"

    def test_measurement_returns_empty_on_garbage(self):
        result = parse_measurements("no measurements here")
        assert result == {}


# ---------------------------------------------------------------------------
# parse_bio_page tests
# ---------------------------------------------------------------------------

class TestParseBioPage:
    SOURCE = "https://www.freeones.com/dee-williams"

    def test_full_extraction(self):
        result = parse_bio_page(_HTML_FULL_BIO, self.SOURCE)
        assert result["height_cm"] == 170.0
        assert result["weight_kg"] == 55.0
        assert result["bra_cup"] == "B"
        assert result["eye_color"] == "Blue"
        assert result["hair_color"] == "Blonde"
        assert result["nationality"] == "American"
        assert result["birth_date"] == "1990-05-15"
        assert result["career_start"] == 2012
        assert "dee_williams" in result["aliases"][-1].lower() or "Dee" in result["aliases"][0]
        assert result["gallery_id"] == "dee-williams-hot-123456"
        assert "onlyfans.com" in result["onlyfans_url"]
        assert result["freeones_url"] == self.SOURCE

    def test_partial_extraction_imperial(self):
        result = parse_bio_page(_HTML_PARTIAL_BIO, self.SOURCE)
        assert result["height_cm"] is not None
        assert abs(result["height_cm"] - 170.2) < 1.0
        assert result["weight_kg"] is not None
        assert abs(result["weight_kg"] - 59.0) < 1.0
        assert result["hair_color"] == "Brunette"
        assert result.get("eye_color") is None

    def test_no_data_page_returns_provenance_only(self):
        result = parse_bio_page(_HTML_NO_DATA, self.SOURCE)
        # Only freeones_url should be set (provenance always written)
        assert result["freeones_url"] == self.SOURCE
        assert result.get("height_cm") is None
        assert result.get("gallery_id") is None


# ---------------------------------------------------------------------------
# merge_into_profile tests
# ---------------------------------------------------------------------------

class TestMergeIntoProfile:
    def _extracted(self, **overrides):
        base = {
            "height_cm": 170.0,
            "hair_color": "Blonde",
            "freeones_url": "https://freeones.com/test",
        }
        base.update(overrides)
        return base

    def test_set_nested_not_overwrite_existing(self):
        profile = {"physical": {"height_cm": 165.0}}
        updated, changed = merge_into_profile(profile, self._extracted())
        # Existing value preserved
        assert updated["physical"]["height_cm"] == 165.0
        assert "height_cm" not in changed

    def test_fills_empty_field(self):
        profile = {}
        updated, changed = merge_into_profile(profile, self._extracted())
        assert updated["physical"]["height_cm"] == 170.0
        assert "height_cm" in changed

    def test_overwrites_none(self):
        profile = {"physical": {"hair_color": None}}
        updated, changed = merge_into_profile(profile, self._extracted())
        assert updated["physical"]["hair_color"] == "Blonde"
        assert "hair_color" in changed

    def test_dry_run_original_not_mutated(self):
        profile = {"physical": {}}
        original = {"physical": {}}
        merge_into_profile(profile, self._extracted())
        assert profile == original

    def test_none_extracted_values_skipped(self):
        extracted = {"height_cm": None, "hair_color": "Brown"}
        profile = {}
        updated, changed = merge_into_profile(profile, extracted)
        assert "height_cm" not in changed
        assert "hair_color" in changed
