"""Hermetic tests for scripts/rly_psychometrics.py (ADR 0025)."""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from rly_psychometrics import (  # noqa: E402
    AGREE_PATTERNS,
    DUTY_PATTERNS,
    FORMULA_VERSION,
    FRICTION_PATTERNS,
    OPEN_PATTERNS,
    SCHEMA_CONST,
    STRAIN_PATTERNS,
    _hint_score,
    build_report,
    load_profiles,
    main,
    score_character,
    validate_report,
)

REPO_ROOT = SCRIPTS_DIR.parent
PROFILE_DIR = REPO_ROOT / "docs" / "rly" / "profiles"
REPORT_PATH = REPO_ROOT / "docs" / "rly" / "psychometrics.json"


def _minimal_profile(
    *,
    slug: str = "tester",
    age_years: object = 25,
    mbti: str = "INTJ",
    gym: str = "",
    desire_status: str = "authored",
    measures: dict[str, object] | None = None,
) -> dict[str, object]:
    return {
        "slug": slug,
        "vitals": {"age_years": age_years},
        "mbti": {"type": mbti},
        "veil_bond": {"sister": "thessa"},
        "social": {
            "style": "ambivert",
            "extraversion": 50,
            "friends": [],
            "acquaintances": [],
            "exes": [],
        },
        "lifestyle": {"education_status": "some", "daily_life": ""},
        "lived": {
            "arc": {"want": "", "problem": ""},
            "habits": {"stress": "", "gym": gym},
            "money": {"debt": ""},
            "relationship": {"status": "single"},
            "voice": {"languages": ["en"], "visual_alignment": ""},
        },
        "hobbies": [],
        "likes": [],
        "dislikes": [],
        "personality": "",
        "personality_layers": {"primary": "", "tertiary": ""},
        "desire": {
            "status": desire_status,
            "measures": measures
            if measures is not None
            else {
                "dominance": 50,
                "novelty": 50,
                "romance": 50,
                "exhibition": 50,
                "intensity": 50,
            },
        },
    }


def test_score_character_is_deterministic() -> None:
    profile = json.loads((PROFILE_DIR / "aspen_profile.json").read_text(encoding="utf-8"))
    assert score_character(profile) == score_character(profile)


def test_live_psychometrics_rebuild_matches_tracked_report() -> None:
    profiles = load_profiles()
    report = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
    assert validate_report(report, profiles) == []
    assert len(report["micro"]) == 82
    assert report["macro"]["roster"]["extraversion"]["n"] == 82


def test_build_report_uses_v2_schema_and_formula() -> None:
    assert SCHEMA_CONST == "rly.psychometrics.v2"
    assert FORMULA_VERSION == "rly.psychometrics.v2"
    report = build_report(load_profiles())
    assert report["schema"] == "rly.psychometrics.v2"
    assert report["formula_version"] == "rly.psychometrics.v2"
    assert validate_report(report, load_profiles()) == []


def test_under_21_desire_stays_null() -> None:
    report = build_report(load_profiles())
    withheld = set(report["macro"]["withheld_desire"])
    assert withheld == {"georgia", "ione", "taliya", "winnie"}
    for row in report["micro"]:
        if row["slug"] in withheld:
            assert row["desire"]["status"] == "withheld"
            assert row["desire"]["dominance"] is None


def test_macro_groups_cover_sisters_and_styles() -> None:
    report = build_report(load_profiles())
    assert set(report["macro"]["by_sister"]) == {
        "ashara",
        "lyra",
        "mira",
        "nyth",
        "shadow",
        "solenne",
        "thessa",
        "vael",
        "witness",
    }
    assert set(report["macro"]["by_social_style"]) == {"ambivert", "extrovert", "introvert"}
    assert report["macro"]["by_sister"]["mira"]["n"] == 10
    assert report["macro"]["desire_authored"]["romance"]["n"] == 78
    neuroticism = report["macro"]["roster"]["neuroticism"]
    assert neuroticism["max"] - neuroticism["min"] >= 20
    assert neuroticism["bands"]["low"] + neuroticism["bands"]["high"] > 0


def test_hint_regexes_reject_substring_false_positives() -> None:
    text = "party with partners in an apartment, scared of hardwood and software, replaying leaves"
    assert _hint_score(text, OPEN_PATTERNS, 3, 9) == 0
    assert _hint_score(text, AGREE_PATTERNS, 3, 9) == 0
    assert _hint_score(text, FRICTION_PATTERNS, 4, 12) == 0
    assert _hint_score(text, STRAIN_PATTERNS, 4, 12) == 0
    assert _hint_score("classic shopping", DUTY_PATTERNS, 3, 9) == 0


def test_hint_regexes_match_expected_stems() -> None:
    text = "warmth, loyal, kindness, art, artist, travel"
    # warmth + loyal + kindness = 3 agree stems (3 * 3 = 9)
    assert _hint_score(text, AGREE_PATTERNS, 3, 9) == 9
    # art/artist counts once (same pattern) + travel = 2 open stems (2 * 3 = 6)
    assert _hint_score(text, OPEN_PATTERNS, 3, 9) == 6
    assert _hint_score("grieving and careful? no, caring!", STRAIN_PATTERNS, 4, 12) == 4
    assert _hint_score("caring and career", AGREE_PATTERNS, 3, 9) == 3
    assert _hint_score("quiet night", STRAIN_PATTERNS, 4, 12) == 0


def test_gym_training_does_not_double_count_duty_hints() -> None:
    no_gym = score_character(_minimal_profile(gym=""))
    regular_gym = score_character(_minimal_profile(gym="regular"))
    training_gym = score_character(_minimal_profile(gym="daily training"))
    assert regular_gym["big_five"]["conscientiousness"] == no_gym["big_five"]["conscientiousness"] + 6
    assert training_gym["big_five"]["conscientiousness"] == regular_gym["big_five"]["conscientiousness"]


def test_under_21_authored_desire_fails_closed() -> None:
    malformed = _minimal_profile(
        slug="minor-bad",
        age_years=19,
        desire_status="authored",
        measures={
            "dominance": 80,
            "novelty": 80,
            "romance": 80,
            "exhibition": 80,
            "intensity": 80,
        },
    )
    withheld_ref = _minimal_profile(
        slug="minor-bad",
        age_years=19,
        desire_status="withheld",
        measures={},
    )
    row = score_character(malformed)
    ref_row = score_character(withheld_ref)
    assert row["desire"]["status"] == "withheld"
    for key in ("dominance", "novelty", "romance", "exhibition", "intensity"):
        assert row["desire"][key] is None
    assert row["big_five"]["openness"] == ref_row["big_five"]["openness"]


def test_bool_age_is_not_treated_as_under_21() -> None:
    profile = _minimal_profile(slug="bool-age", age_years=True)
    report = build_report([profile])
    assert report["macro"]["withheld_desire"] == []
    assert "under_21" not in report["macro"]["by_age_band"]
    assert report["macro"]["by_age_band"]["adult"]["n"] == 1
    assert report["micro"][0]["desire"]["status"] == "withheld"
    assert report["micro"][0]["desire"]["novelty"] is None
    assert validate_report(report, [profile]) == []


def test_debt_negation_and_done_caring_and_none_list_items() -> None:
    negated = _minimal_profile(slug="neg")
    negated["hobbies"] = [None, "travel"]
    negated["lived"]["money"] = {"debt": "ordinary, not crushing"}
    negated["personality"] = "done caring about noise"
    base = _minimal_profile(slug="base")
    base["hobbies"] = ["travel"]
    base["lived"]["money"] = {"debt": "none"}
    base["personality"] = "calm"
    row_neg = score_character(negated)
    row_base = score_character(base)
    assert row_neg["big_five"]["neuroticism"] == row_base["big_five"]["neuroticism"]
    assert row_neg["big_five"]["agreeableness"] < row_base["big_five"]["agreeableness"]


def test_none_age_withholds_desire() -> None:
    profile = _minimal_profile(slug="no-age", age_years=None, desire_status="authored", measures={"dominance": 90})
    row = score_character(profile)
    assert row["desire"]["status"] == "withheld"
    assert row["desire"]["dominance"] is None


def test_validate_report_rejects_bool_as_int_and_non_dict() -> None:
    profile = _minimal_profile(slug="high-o", mbti="INTJ")
    report = build_report([profile])
    assert report["macro"]["roster"]["openness"]["bands"]["low"] == 0
    tampered = copy.deepcopy(report)
    tampered["macro"]["roster"]["openness"]["bands"]["low"] = False
    errors = validate_report(tampered, [profile])
    assert errors
    assert validate_report([], [profile]) == ["report must be a JSON object"]


def test_desire_authored_counts_non_null_ints_per_measure() -> None:
    p1 = _minimal_profile(
        slug="one",
        measures={
            "dominance": 60,
            "novelty": None,
            "romance": 40,
            "exhibition": True,
            "intensity": 50,
        },
    )
    p2 = _minimal_profile(
        slug="two",
        measures={
            "dominance": 80,
            "novelty": 70,
            "romance": 60,
            "exhibition": 50,
            "intensity": 90,
        },
    )
    report = build_report([p1, p2])
    authored = report["macro"]["desire_authored"]
    assert authored["dominance"]["n"] == 2
    assert authored["romance"]["n"] == 2
    assert authored["novelty"] == {"n": 1, "mean": 70}
    assert authored["exhibition"] == {"n": 1, "mean": 50}
    assert authored["intensity"] == {"n": 2, "mean": 70}


def test_cli_validate_handles_missing_corrupt_and_array_json(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    missing = tmp_path / "missing.json"
    assert main(["validate", "--out", str(missing)]) == 1
    out = capsys.readouterr().out
    assert "REJECT:" in out
    assert "Traceback" not in out

    corrupt = tmp_path / "corrupt.json"
    corrupt.write_text("{not json", encoding="utf-8")
    assert main(["validate", "--out", str(corrupt)]) == 1
    out = capsys.readouterr().out
    assert "REJECT:" in out
    assert "Traceback" not in out

    array_json = tmp_path / "array.json"
    array_json.write_text("[]", encoding="utf-8")
    assert main(["validate", "--out", str(array_json)]) == 1
    out = capsys.readouterr().out
    assert "REJECT:" in out
    assert "Traceback" not in out


def test_cli_show_and_macro(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["show", "unknown"]) == 1
    err_out = capsys.readouterr().out
    assert "REJECT:" in err_out

    assert main(["show", "aspen"]) == 0
    aspen = json.loads(capsys.readouterr().out)
    assert aspen["slug"] == "aspen"
    assert "big_five" in aspen

    assert main(["macro"]) == 0
    macro = json.loads(capsys.readouterr().out)
    assert macro["roster"]["extraversion"]["n"] == 82
