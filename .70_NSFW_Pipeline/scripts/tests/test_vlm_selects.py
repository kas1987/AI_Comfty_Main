from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import vlm_selects as vs


def test_rank_prefers_u_hang_not_pretty_round():
    round_pretty = {
        "file": "round.png",
        "breast_shape": "round_globe",
        "hang_u_drop": 0,
        "size_kay": 2,
        "identity_kay": 2,
        "volume_at": "even",
        "select_eligible": False,
        "disqualify": {"extra_person": False, "sex_act": False, "melted_anatomy": False},
    }
    u = {
        "file": "u.png",
        "breast_shape": "u_hang",
        "hang_u_drop": 2,
        "size_kay": 1,
        "identity_kay": 2,
        "volume_at": "lower_pole",
        "select_eligible": True,
        "angle_ok": True,
        "disqualify": {"extra_person": False, "sex_act": False, "melted_anatomy": False},
    }
    ranked = vs.rank_set([round_pretty, u])
    assert [r["file"] for r in ranked] == ["u.png"]


def test_sex_act_never_selects():
    card = {
        "file": "act.png",
        "breast_shape": "u_hang",
        "hang_u_drop": 3,
        "size_kay": 3,
        "identity_kay": 1,
        "volume_at": "lower_pole",
        "select_eligible": True,
        "disqualify": {"extra_person": True, "sex_act": True, "melted_anatomy": False},
    }
    assert vs.rank_set([card]) == []


def test_past_sense_hang3_not_eligible():
    card = {
        "file": "h2.png",
        "breast_shape": "u_hang",
        "hang_u_drop": 3,
        "size_kay": 2,
        "identity_kay": 2,
        "volume_at": "lower_pole",
        "select_eligible": True,
        "disqualify": {"extra_person": False, "sex_act": False, "melted_anatomy": False},
    }
    assert vs.eligible(card) is False
