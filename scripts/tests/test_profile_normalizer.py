"""
test_profile_normalizer.py — Tests for profile_normalizer.py

All paths use tmp_path (pytest fixture). No hardcoded absolute paths.
"""

import json
import sys
from pathlib import Path

import pytest

# ---------------------------------------------------------------------------
# Import the module under test
# ---------------------------------------------------------------------------
SCRIPTS_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS_DIR))

from profile_normalizer import (
    CORRELATOR_INFERRED_FIELDS,
    assess_folder,
    build_scoreable_fields,
    build_summary,
    classify_slug,
    load_template,
    merge_personality,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture()
def template_path(tmp_path) -> Path:
    """Write a minimal but representative template for tests."""
    tmpl = {
        "_meta": {"template_version": "1.0.0"},
        "_field_meta": {
            # identity — scoreable
            "slug":                    {"domain": "identity", "required": True,  "type": "string"},
            "display_name":            {"domain": "identity", "required": True,  "type": "string"},
            "trigger_word":            {"domain": "identity", "required": True,  "type": "string"},
            "aliases":                 {"domain": "identity", "required": False, "type": "array"},
            "confidence":              {"domain": "identity", "required": True,  "type": "string"},
            "content_level":           {"domain": "DOM_NSFW", "required": True,  "type": "string"},
            # geo — scoreable
            "nationality":             {"domain": "DOM_GEO",  "required": False, "type": "string"},
            "ethnicity":               {"domain": "DOM_GEO",  "required": False, "type": "string"},
            # body — scoreable
            "hair_color":              {"domain": "DOM_BODY", "required": False, "type": "string"},
            "eye_color":               {"domain": "DOM_BODY", "required": False, "type": "string"},
            "body_type":               {"domain": "DOM_BODY", "required": False, "type": "string"},
            "bra_cup":                 {"domain": "DOM_BODY", "required": False, "type": "string"},
            "cup_letter":              {"domain": "DOM_BODY", "required": False, "type": "string"},
            "cup_size_class":          {"domain": "DOM_BODY", "required": False, "type": "string"},
            "height_cm":               {"domain": "DOM_BODY", "required": False, "type": "number"},
            "weight_kg":               {"domain": "DOM_BODY", "required": False, "type": "number"},
            "bust_cm":                 {"domain": "DOM_BODY", "required": False, "type": "number"},
            "waist_cm":                {"domain": "DOM_BODY", "required": False, "type": "number"},
            "hip_cm":                  {"domain": "DOM_BODY", "required": False, "type": "number"},
            "underbust_cm":            {"domain": "DOM_BODY", "required": False, "type": "number"},
            # aurora — computed (excluded from score)
            "bpi":                     {"domain": "aurora",   "required": False, "type": "number", "computed": True},
            "whr":                     {"domain": "aurora",   "required": False, "type": "number", "computed": True},
            "bpi_g":                   {"domain": "aurora",   "required": False, "type": "number", "computed": True},
            "bmi":                     {"domain": "aurora",   "required": False, "type": "number", "computed": True},
            "whtr":                    {"domain": "aurora",   "required": False, "type": "number", "computed": True},
            "curve_index":             {"domain": "aurora",   "required": False, "type": "number", "computed": True},
            "aurora_tier":             {"domain": "aurora",   "required": False, "type": "string", "computed": True},
            "body_cluster":            {"domain": "aurora",   "required": False, "type": "string", "computed": True},
            "height_tier":             {"domain": "aurora",   "required": False, "type": "string", "computed": True},
            "aurora_confidence_grade": {"domain": "aurora",   "required": False, "type": "string", "computed": True},
            # aurora_quadrant is NOT computed
            "aurora_quadrant":         {"domain": "aurora",   "required": False, "type": "string", "computed": False},
            # provenance
            "source":                  {"domain": "provenance","required": True,  "type": "string"},
            "source_image_count":      {"domain": "provenance","required": False, "type": "number"},
            "scraped_at":              {"domain": "provenance","required": False, "type": "string"},
            # data_completeness_score is computed by this script — excluded
            "data_completeness_score": {"domain": "provenance","required": False, "type": "number", "computed": True},
            "bwh_missing":             {"domain": "provenance","required": False, "type": "boolean"},
            "aurora_needs_review":     {"domain": "provenance","required": False, "type": "boolean"},
            # face — scoreable
            "face_shape":              {"domain": "face",     "required": False, "type": "string"},
            "face_jaw":                {"domain": "face",     "required": False, "type": "string"},
            "face_cheekbones":         {"domain": "face",     "required": False, "type": "string"},
            "face_nose":               {"domain": "face",     "required": False, "type": "string"},
            "face_lips":               {"domain": "face",     "required": False, "type": "string"},
            "face_brows":              {"domain": "face",     "required": False, "type": "string"},
            "face_eye_shape":          {"domain": "face",     "required": False, "type": "string"},
            "face_eye_spacing":        {"domain": "face",     "required": False, "type": "string"},
            "face_shape_confidence":   {"domain": "face",     "required": False, "type": "number"},
            # personality — scoreable
            "archetype_primary":       {"domain": "personality","required": False, "type": "string"},
            "archetype_confidence":    {"domain": "personality","required": False, "type": "number"},
            "intimacy_tier":           {"domain": "personality","required": False, "type": "number"},
            "warmth_level":            {"domain": "personality","required": False, "type": "number"},
            "directness_level":        {"domain": "personality","required": False, "type": "number"},
            "playfulness_index":       {"domain": "personality","required": False, "type": "number"},
            "arc_key":                 {"domain": "personality","required": False, "type": "string"},
            "voice_preset":            {"domain": "personality","required": False, "type": "string"},
            "emotional_archetype":     {"domain": "personality","required": False, "type": "string"},
            # prompt / visual — scoreable
            "identity_tags":           {"domain": "DOM_PROMPT",    "required": False, "type": "array"},
            "face_generation_tags":    {"domain": "DOM_PROMPT",    "required": False, "type": "array"},
            "comfy_prompt_style":      {"domain": "DOM_PROMPT",    "required": False, "type": "string"},
            "visual_anchors":          {"domain": "DOM_VISUAL_TAX","required": False, "type": "array"},
            "ethnicity_folder":        {"domain": "DOM_VISUAL_TAX","required": False, "type": "string"},
            # profession / content
            "profession_primary":      {"domain": "DOM_PROFESSION","required": False, "type": "string"},
            "profession_tags":         {"domain": "DOM_PROFESSION","required": False, "type": "array"},
            "years_active":            {"domain": "DOM_PROFESSION","required": False, "type": "string"},
            "years_active_start":      {"domain": "DOM_PROFESSION","required": False, "type": "number"},
            "career_debut_age":        {"domain": "DOM_PROFESSION","required": False, "type": "number"},
            "nsfw_tier":               {"domain": "DOM_NSFW",      "required": False, "type": "string"},
            "performance_intensity_level": {"domain": "DOM_NSFW", "required": False, "type": "number"},
            "content_diversity_score": {"domain": "DOM_NSFW",      "required": False, "type": "number"},
            "acts":                    {"domain": "DOM_NSFW",      "required": False, "type": "array"},
            "specializations":         {"domain": "DOM_CONTENT",   "required": False, "type": "array"},
            "boobs_type":              {"domain": "DOM_BODY",      "required": False, "type": "string"},
            "pubic_hair":              {"domain": "DOM_BODY",      "required": False, "type": "string"},
            "sexuality":               {"domain": "DOM_BODY",      "required": False, "type": "string"},
            "birthplace":              {"domain": "DOM_GEO",       "required": False, "type": "string"},
            "region":                  {"domain": "DOM_GEO",       "required": False, "type": "string"},
            "continent":               {"domain": "DOM_GEO",       "required": False, "type": "string"},
            "subregion":               {"domain": "DOM_GEO",       "required": False, "type": "string"},
        },
    }
    p = tmp_path / "template.json"
    p.write_text(json.dumps(tmpl), encoding="utf-8")
    return p


@pytest.fixture()
def scoreable(template_path):
    field_meta, _ = load_template(template_path)
    scoreable_fields, _ = build_scoreable_fields(field_meta)
    return scoreable_fields


def _write_profile(folder: Path, profile: dict) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "CHARACTER_PROFILE.json").write_text(
        json.dumps(profile), encoding="utf-8"
    )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _full_profile(slug: str = "test_model") -> dict:
    """Return a CHARACTER_PROFILE that fills every scoreable field."""
    return {
        "character_name": slug,
        "trigger_word": slug.replace("_", " "),
        "aliases": ["alias1"],
        "confidence": "high",
        "content_level": "L4",
        "source": "models_db",
        "source_image_count": 100,
        "scraped_at": "2026-01-01T00:00:00Z",
        "identity_tags": ["tag1", "tag2"],
        "face_generation_tags": ["sharp jaw"],
        "visual_anchors": ["European"],
        "physical": {
            "nationality": "Czech",
            "ethnicity": "Caucasian",
            "hair_color": "Brown",
            "eye_color": "Blue",
            "body_type": "Slim",
            "boobs_type": "Natural",
            "pubic_hair": "Shaved",
            "sexuality": "Straight",
            "bra_cup": "34B",
            "cup_letter": "B",
            "cup_size_class": "B cup natural",
            "height_cm": 168,
            "weight_kg": 55,
            "bust": 88,
            "waist": 62,
            "hips": 90,
            "underbust_cm": 72,
        },
        "geo": {
            "region": "Central Europe",
            "continent": "Europe",
            "subregion": "Central Europe",
        },
        "face": {
            "face_shape": "oval",
            "face_shape_confidence": 0.9,
            "jaw": "soft",
            "cheekbones": "high",
            "nose": "medium",
            "lips": "full",
            "brows": "arched",
            "eyes": {"shape": "almond", "spacing": "average-set"},
        },
        "profession": {
            "primary": "Porn Star",
            "tags": ["model"],
            "years_active": "2018-present",
            "years_active_start": 2018,
            "career_debut_age": 20,
        },
        "content": {
            "nsfw_tier": "T2_Extreme_NSFW",
            "performance_intensity_level": 5,
            "content_diversity_score": 60,
            "acts": ["solo", "bj"],
            "specializations": ["POV"],
        },
        "prompt": {
            "comfy_prompt_style": "pony",
        },
        "visual_taxonomy": {
            "ethnicity_folder": "European/Czech",
        },
        "personality": {
            "archetype_primary": "Playmate",
            "archetype_confidence": 85,
            "intimacy_tier": 3,
            "warmth_level": 70,
            "directness_level": 60,
            "playfulness_index": 80,
            "arc_key": "sensual",
            "voice_preset": "warmth",
            "emotional_archetype": "nurturer",
        },
        "aurora": {"aurora_quadrant": "Q2"},
        "birthplace": "Prague",
    }


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestLoadTemplate:
    def test_returns_field_meta_and_version(self, template_path):
        field_meta, version = load_template(template_path)
        assert isinstance(field_meta, dict)
        assert len(field_meta) > 0
        assert version == "1.0.0"


class TestBuildScoreableFields:
    def test_computed_fields_excluded_from_scoreable(self, template_path):
        field_meta, _ = load_template(template_path)
        scoreable_fields, computed_fields = build_scoreable_fields(field_meta)
        assert "bpi" not in scoreable_fields
        assert "whr" not in scoreable_fields
        assert "aurora_tier" not in scoreable_fields
        assert "data_completeness_score" not in scoreable_fields

    def test_computed_fields_in_computed_list(self, template_path):
        field_meta, _ = load_template(template_path)
        _, computed_fields = build_scoreable_fields(field_meta)
        assert "bpi" in computed_fields
        assert "aurora_tier" in computed_fields

    def test_non_computed_fields_in_scoreable(self, template_path):
        field_meta, _ = load_template(template_path)
        scoreable_fields, _ = build_scoreable_fields(field_meta)
        assert "slug" in scoreable_fields
        assert "nationality" in scoreable_fields
        assert "hair_color" in scoreable_fields

    def test_aurora_quadrant_is_scoreable(self, template_path):
        """aurora_quadrant has computed=False — must be in scoreable."""
        field_meta, _ = load_template(template_path)
        scoreable_fields, _ = build_scoreable_fields(field_meta)
        assert "aurora_quadrant" in scoreable_fields


class TestClassifySlug:
    def test_ok_slug(self):
        assert classify_slug("alissa_foxy") == "ok"

    def test_capitalized_slug(self):
        assert classify_slug("Alissa_Foxy") == "capitalized"

    def test_hyphenated_slug(self):
        assert classify_slug("adriana-sweetblonde") == "hyphenated"

    def test_hyphenated_with_uppercase(self):
        # uppercase takes priority in classify_slug (checks uppercase first)
        result = classify_slug("Adriana-Sweet")
        assert result == "capitalized"

    def test_all_lowercase_no_hyphens(self):
        assert classify_slug("50alinnn") == "ok"


class TestFullFolder:
    """Folder with all fields populated -> completeness >= 90."""

    def test_fully_populated_score(self, tmp_path, scoreable):
        slug = "test_model"
        folder = tmp_path / slug
        _write_profile(folder, _full_profile(slug))
        result = assess_folder(folder, scoreable, "1.0.0")
        assert result is not None
        assert result["completeness_score"] >= 90.0

    def test_fully_populated_missing_fields_minimal(self, tmp_path, scoreable):
        slug = "test_model"
        folder = tmp_path / slug
        _write_profile(folder, _full_profile(slug))
        result = assess_folder(folder, scoreable, "1.0.0")
        # A well-populated profile should have very few missing fields
        assert len(result["missing_fields"]) <= 5

    def test_has_personality_false_when_file_absent(self, tmp_path, scoreable):
        slug = "test_model"
        folder = tmp_path / slug
        _write_profile(folder, _full_profile(slug))
        result = assess_folder(folder, scoreable, "1.0.0")
        assert result["has_personality_profile"] is False

    def test_has_face_taxonomy_false_when_absent(self, tmp_path, scoreable):
        slug = "test_model"
        folder = tmp_path / slug
        _write_profile(folder, _full_profile(slug))
        result = assess_folder(folder, scoreable, "1.0.0")
        assert result["has_face_taxonomy"] is False


class TestMinimalFolder:
    """Folder with only slug + name -> completeness < 20."""

    def _minimal_profile(self, slug: str) -> dict:
        return {
            "character_name": slug,
            "trigger_word": None,
            "confidence": None,
            "content_level": None,
            "source": None,
        }

    def test_minimal_score_below_20(self, tmp_path, scoreable):
        slug = "bare_model"
        folder = tmp_path / slug
        _write_profile(folder, self._minimal_profile(slug))
        result = assess_folder(folder, scoreable, "1.0.0")
        assert result is not None
        assert result["completeness_score"] < 20.0

    def test_minimal_has_many_missing_fields(self, tmp_path, scoreable):
        slug = "bare_model"
        folder = tmp_path / slug
        _write_profile(folder, self._minimal_profile(slug))
        result = assess_folder(folder, scoreable, "1.0.0")
        # Most fields should be missing
        assert len(result["missing_fields"]) > 20

    def test_slug_status_ok_for_lowercase(self, tmp_path, scoreable):
        slug = "bare_model"
        folder = tmp_path / slug
        _write_profile(folder, self._minimal_profile(slug))
        result = assess_folder(folder, scoreable, "1.0.0")
        assert result["slug_status"] == "ok"


class TestInferredFields:
    """aurora fields filled by measurement_correlator do not count as missing."""

    def test_bpi_whr_not_in_missing_when_bwh_present(self, tmp_path, scoreable):
        slug = "curvy_model"
        folder = tmp_path / slug
        profile = {
            "character_name": slug,
            "physical": {
                "bust": 96,
                "waist": 62,
                "hips": 90,
                "height_cm": 170,
                "weight_kg": 58,
            },
            "source": "models_db",
        }
        _write_profile(folder, profile)
        result = assess_folder(folder, scoreable, "1.0.0")
        assert "bpi" not in result["missing_fields"]
        assert "whr" not in result["missing_fields"]

    def test_bpi_whr_in_inferred_fields_when_bwh_present(self, tmp_path, scoreable):
        slug = "curvy_model"
        folder = tmp_path / slug
        profile = {
            "character_name": slug,
            "physical": {
                "bust": 96,
                "waist": 62,
                "hips": 90,
            },
        }
        _write_profile(folder, profile)
        result = assess_folder(folder, scoreable, "1.0.0")
        assert "bpi" in result["inferred_fields"]
        assert "whr" in result["inferred_fields"]

    def test_aurora_tier_not_missing_when_bwh_present(self, tmp_path, scoreable):
        slug = "model_with_bwh"
        folder = tmp_path / slug
        profile = {
            "character_name": slug,
            "physical": {
                "bust": 90,
                "waist": 65,
                "hips": 92,
            },
        }
        _write_profile(folder, profile)
        result = assess_folder(folder, scoreable, "1.0.0")
        assert "aurora_tier" not in result["missing_fields"]

    def test_inferred_improves_score_vs_no_measurements(self, tmp_path, scoreable):
        slug_bwh = "model_with_bwh"
        slug_bare = "model_no_bwh"

        folder_bwh = tmp_path / slug_bwh
        _write_profile(folder_bwh, {
            "character_name": slug_bwh,
            "physical": {"bust": 90, "waist": 65, "hips": 92},
        })

        folder_bare = tmp_path / slug_bare
        _write_profile(folder_bare, {"character_name": slug_bare})

        result_bwh = assess_folder(folder_bwh, scoreable, "1.0.0")
        result_bare = assess_folder(folder_bare, scoreable, "1.0.0")
        assert result_bwh["completeness_score"] > result_bare["completeness_score"]


class TestPersonalityProfile:
    def test_has_personality_profile_true_when_file_exists(self, tmp_path, scoreable):
        slug = "model_with_personality"
        folder = tmp_path / slug
        _write_profile(folder, {"character_name": slug})
        # Create personality file matching {slug}_personality_profile.json
        pp_file = folder / f"{slug}_personality_profile.json"
        pp_file.write_text(json.dumps({"personalityArchetype": {"primary": "Playmate"}}), encoding="utf-8")
        result = assess_folder(folder, scoreable, "1.0.0")
        assert result["has_personality_profile"] is True

    def test_personality_fields_merged_from_file(self, tmp_path, scoreable):
        slug = "model_pp"
        folder = tmp_path / slug
        _write_profile(folder, {"character_name": slug})
        pp_file = folder / f"{slug}_personality_profile.json"
        pp_file.write_text(json.dumps({
            "personalityArchetype": {"primary": "Seductress", "confidence": 90},
            "intimacyTier": {"intimacy_tier": 4},
            "traits": {"warmth_level": 75},
        }), encoding="utf-8")
        result = assess_folder(folder, scoreable, "1.0.0")
        # archetype_primary should be filled from personality file
        assert "archetype_primary" not in result["missing_fields"]

    def test_has_personality_profile_false_by_default(self, tmp_path, scoreable):
        slug = "model_no_pp"
        folder = tmp_path / slug
        _write_profile(folder, {"character_name": slug})
        result = assess_folder(folder, scoreable, "1.0.0")
        assert result["has_personality_profile"] is False


class TestFaceTaxonomy:
    def test_has_face_taxonomy_true_when_present(self, tmp_path, scoreable):
        slug = "face_model"
        folder = tmp_path / slug
        _write_profile(folder, {"character_name": slug})
        (folder / "FACE_TAXONOMY.json").write_text("{}", encoding="utf-8")
        result = assess_folder(folder, scoreable, "1.0.0")
        assert result["has_face_taxonomy"] is True

    def test_has_face_taxonomy_false_when_absent(self, tmp_path, scoreable):
        slug = "face_model_no_tax"
        folder = tmp_path / slug
        _write_profile(folder, {"character_name": slug})
        result = assess_folder(folder, scoreable, "1.0.0")
        assert result["has_face_taxonomy"] is False


class TestSlugStatus:
    def test_capitalized_slug_status(self, tmp_path, scoreable):
        slug = "Alissa_Foxy"
        folder = tmp_path / slug
        _write_profile(folder, {"character_name": slug})
        result = assess_folder(folder, scoreable, "1.0.0")
        assert result["slug_status"] == "capitalized"

    def test_hyphenated_slug_status(self, tmp_path, scoreable):
        slug = "adriana-sweetblonde"
        folder = tmp_path / slug
        _write_profile(folder, {"character_name": slug})
        result = assess_folder(folder, scoreable, "1.0.0")
        assert result["slug_status"] == "hyphenated"

    def test_ok_slug_status(self, tmp_path, scoreable):
        slug = "alissa_foxy"
        folder = tmp_path / slug
        _write_profile(folder, {"character_name": slug})
        result = assess_folder(folder, scoreable, "1.0.0")
        assert result["slug_status"] == "ok"


class TestMissingProfileJson:
    def test_returns_none_when_no_profile_json(self, tmp_path, scoreable):
        folder = tmp_path / "empty_folder"
        folder.mkdir()
        result = assess_folder(folder, scoreable, "1.0.0")
        assert result is None


class TestBuildSummary:
    def test_avg_completeness_calculated(self):
        results = [
            {"completeness_score": 80.0, "missing_fields": [], "inferred_fields": [],
             "has_personality_profile": True, "has_face_taxonomy": True, "slug_status": "ok"},
            {"completeness_score": 60.0, "missing_fields": ["aurora_tier"], "inferred_fields": [],
             "has_personality_profile": False, "has_face_taxonomy": False, "slug_status": "ok"},
        ]
        summary = build_summary(results, 2)
        assert summary["avg_completeness"] == 70.0

    def test_fully_complete_count(self):
        results = [
            {"completeness_score": 100.0, "missing_fields": [], "inferred_fields": [],
             "has_personality_profile": True, "has_face_taxonomy": True, "slug_status": "ok"},
            {"completeness_score": 85.0, "missing_fields": ["nationality"], "inferred_fields": [],
             "has_personality_profile": True, "has_face_taxonomy": False, "slug_status": "ok"},
        ]
        summary = build_summary(results, 2)
        assert summary["fully_complete"] == 1

    def test_missing_aurora_count(self):
        results = [
            {"completeness_score": 70.0, "missing_fields": ["aurora_tier", "nationality"],
             "inferred_fields": [], "has_personality_profile": False, "has_face_taxonomy": False,
             "slug_status": "ok"},
            {"completeness_score": 90.0, "missing_fields": [],
             "inferred_fields": ["aurora_tier"], "has_personality_profile": True,
             "has_face_taxonomy": True, "slug_status": "ok"},
        ]
        summary = build_summary(results, 2)
        assert summary["missing_aurora"] == 1

    def test_missing_personality_profile_count(self):
        results = [
            {"completeness_score": 80.0, "missing_fields": [], "inferred_fields": [],
             "has_personality_profile": False, "has_face_taxonomy": False, "slug_status": "ok"},
            {"completeness_score": 90.0, "missing_fields": [], "inferred_fields": [],
             "has_personality_profile": True, "has_face_taxonomy": True, "slug_status": "ok"},
        ]
        summary = build_summary(results, 2)
        assert summary["missing_personality_profile"] == 1

    def test_non_standard_slug_count(self):
        results = [
            {"completeness_score": 80.0, "missing_fields": [], "inferred_fields": [],
             "has_personality_profile": False, "has_face_taxonomy": False, "slug_status": "capitalized"},
            {"completeness_score": 70.0, "missing_fields": [], "inferred_fields": [],
             "has_personality_profile": False, "has_face_taxonomy": False, "slug_status": "hyphenated"},
            {"completeness_score": 90.0, "missing_fields": [], "inferred_fields": [],
             "has_personality_profile": True, "has_face_taxonomy": True, "slug_status": "ok"},
        ]
        summary = build_summary(results, 3)
        assert summary["non_standard_slug"] == 2

    def test_empty_results(self):
        summary = build_summary([], 0)
        assert summary["avg_completeness"] == 0.0
        assert summary["fully_complete"] == 0


class TestNoPaths:
    """Confirm no hardcoded absolute drive paths exist in the main script."""

    def _check_script_for_drive(self, drive_letter: str, allow_constant_names: bool = False) -> list[str]:
        """
        Read profile_normalizer.py and return lines that contain a hardcoded
        drive reference outside the configurable-constants block at the top.
        The constants block ends after SCRAPED_MODELS_ROOT / TEMPLATE_PATH /
        DEFAULT_OUTPUT definitions (first ~35 lines).
        """
        script = SCRIPTS_DIR / "profile_normalizer.py"
        content = script.read_text(encoding="utf-8")
        pat_fwd = drive_letter + ":/"
        pat_back = drive_letter + ":\\"
        # Allow lines that contain the UPPERCASE constant name definition (the
        # configurable block). Flag anything else referencing the drive letter.
        constant_names = {"SCRAPED_MODELS_ROOT", "TEMPLATE_PATH", "DEFAULT_OUTPUT", "LOGS_DIR"}
        offending = []
        for i, line in enumerate(content.splitlines(), start=1):
            stripped = line.strip()
            if pat_fwd in line or pat_back in line:
                # Skip lines that are the constant definition itself
                is_constant_def = any(stripped.startswith(name + " =") for name in constant_names)
                if not is_constant_def:
                    offending.append(f"line {i}: {stripped}")
        return offending

    def test_no_hardcoded_e_drive_below_constants(self):
        """E:/scraped_models only appears in the constants block, not scattered through code."""
        offending = self._check_script_for_drive("E")
        assert offending == [], f"Hardcoded E: path outside constants: {offending}"

    def test_no_hardcoded_d_drive_below_constants(self):
        """D drive path only appears in the constants block, not scattered through code."""
        offending = self._check_script_for_drive("D")
        assert offending == [], f"Hardcoded D: path outside constants: {offending}"

    def test_uses_path_file_for_sys_path(self):
        """sys.path.insert uses Path(__file__).resolve() not a hardcoded path."""
        script = SCRIPTS_DIR / "profile_normalizer.py"
        content = script.read_text(encoding="utf-8")
        assert "Path(__file__).resolve()" in content
