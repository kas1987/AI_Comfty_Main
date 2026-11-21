import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scorer import ACT_BASELINES, ScoreResult, pick_scorer, score_metadata


def test_pick_scorer_returns_metadata_when_nothing_available():
    result = pick_scorer(
        lmstudio_url="http://127.0.0.1:19999",
        ollama_url="http://127.0.0.1:19998",
        priority=["lmstudio", "ollama", "metadata"],
    )
    assert result == "metadata"


def test_score_metadata_produces_valid_result():
    result = score_metadata(Path("dap_s6000_00001_.png"))
    assert isinstance(result, ScoreResult)
    assert 0.0 <= result.score_value <= 10.0
    assert result.scorer_type == "metadata"
    assert result.confidence == "low"
    assert result.rationale != ""


def test_score_metadata_known_act_uses_baseline():
    result = score_metadata(Path("facial_s6000_00001_.png"))
    assert result.score_value == ACT_BASELINES["facial"]


def test_score_metadata_unknown_act_defaults_to_five():
    result = score_metadata(Path("unknown_image.png"))
    assert result.score_value == 5.0


def test_score_result_letter_grade_s_plus():
    r = ScoreResult(
        scorer_type="metadata", score_value=9.5, confidence="low", rationale="x"
    )
    assert r.letter_grade == "S+"


def test_score_result_letter_grade_s():
    r = ScoreResult(
        scorer_type="metadata", score_value=8.0, confidence="low", rationale="x"
    )
    assert r.letter_grade == "S"


def test_score_result_letter_grade_b_plus():
    r = ScoreResult(
        scorer_type="metadata", score_value=7.0, confidence="low", rationale="x"
    )
    assert r.letter_grade == "B+"


def test_score_result_letter_grade_f():
    r = ScoreResult(
        scorer_type="metadata", score_value=3.0, confidence="low", rationale="x"
    )
    assert r.letter_grade == "F"
