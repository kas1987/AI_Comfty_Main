"""Hermetic tests for scripts/rly_bust_round2.py Round 2 contract fixes."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import rly_bust_angles as angles  # noqa: E402
import rly_bust_render_kernel as kernel  # noqa: E402
import rly_bust_round2 as round2  # noqa: E402
import rly_bust_side_series as side_series  # noqa: E402


def test_sanitize_appearance_clause_preserves_identity() -> None:
    identity = "a young woman (rlyamara), black long hair, brown eyes, dark skin"
    assert round2.sanitize_appearance_clause(identity, "rlyamara") == identity


def test_sanitize_appearance_clause_strips_bust_and_body_phrases() -> None:
    assert round2.sanitize_appearance_clause(
        "black long hair, full Bust, brown eyes, narrow hips, slim build",
        "rlyamara",
    ) == "black long hair, brown eyes"


@pytest.mark.parametrize("slug", ["chelsea", "cora", "raegan"])
def test_sanitize_appearance_clause_preserves_trigger_only_clause(slug: str) -> None:
    trigger = f"rly{slug}"
    for clause in (f"trigger {slug}", f"trigger {trigger}"):
        assert round2.sanitize_appearance_clause(clause, trigger) == clause


@pytest.mark.parametrize("clause", [None, "", "  \t ", "full bust, narrow hips"])
def test_sanitize_appearance_clause_falls_back_without_identity_cues(
    clause: str | None,
) -> None:
    assert round2.sanitize_appearance_clause(clause, "rlychelsea") == "a young woman (rlychelsea)"


def test_is_trigger_only_none_empty_and_exact_trigger_forms() -> None:
    assert round2.is_trigger_only_clause(None, slug="chelsea", trigger="rlychelsea")
    assert round2.is_trigger_only_clause("", slug="chelsea", trigger="rlychelsea")
    assert round2.is_trigger_only_clause("   ", slug="chelsea", trigger="rlychelsea")
    assert round2.is_trigger_only_clause(
        "trigger chelsea", slug="chelsea", trigger="rlychelsea"
    )
    assert round2.is_trigger_only_clause(
        "trigger rlychelsea", slug="chelsea", trigger="rlychelsea"
    )
    assert not round2.is_trigger_only_clause(
        "a young woman (rlychelsea), dark curly hair",
        slug="chelsea",
        trigger="rlychelsea",
    )
    assert not round2.is_trigger_only_clause(
        "trigger rlychelsea, glasses",
        slug="chelsea",
        trigger="rlychelsea",
    )


def test_build_plan_marks_trigger_only_cards(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    roster = {
        "characters": [
            {
                "slug": "chelsea",
                "name": "Chelsea",
                "trigger": "rlychelsea",
                "appearance_clause": "trigger rlychelsea",
            },
            {
                "slug": "amara",
                "name": "Amara",
                "trigger": "rlyamara",
                "appearance_clause": "black long hair, brown eyes, dark skin",
            },
        ]
    }
    recipe = {
        "host": "fake-host",
        "seed": 104100,
        "steps": 12,
        "cfg": 1.0,
        "sampler": "euler",
        "scheduler": "simple",
    }
    r1 = {
        "chelsea": {"baseline_read": {"identity_holds": "no", "notes": "no appearance"}},
        "amara": {"baseline_read": {"identity_holds": "no", "notes": "drift"}},
    }

    monkeypatch.setattr(round2, "ROUND2_DIR", tmp_path)
    monkeypatch.setattr(round2, "WITHHELD", set())
    monkeypatch.setattr(round2, "ANCHOR_SLUGS", [])
    monkeypatch.setattr(round2, "load_round1_index", lambda: r1)
    monkeypatch.setattr(
        round2,
        "load_json",
        lambda path: recipe if Path(path).name == "recipe.json" else roster,
    )

    plan = round2.build_plan()
    by_slug = {row["slug"]: row for row in plan["identity_recovery"]}
    assert by_slug["chelsea"]["is_trigger_only"] is True
    assert by_slug["chelsea"]["appearance_clause_used"] == "trigger rlychelsea"
    assert by_slug["amara"]["is_trigger_only"] is False
    assert round2.main(["plan"]) == 0
    written = json.loads((tmp_path / "plan.json").read_text(encoding="utf-8"))
    assert written["identity_recovery"][0]["slug"] == "amara"
    chelsea = next(row for row in written["identity_recovery"] if row["slug"] == "chelsea")
    assert chelsea["is_trigger_only"] is True


def test_render_fails_closed_on_malformed_queue(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def read_json(endpoint: str, *, timeout: float) -> dict:
        assert endpoint == "queue"
        return {"queue_running": []}

    monkeypatch.setattr(kernel, "_get_json", read_json)
    monkeypatch.setattr(round2, "ROUND2_DIR", tmp_path)

    with pytest.raises(RuntimeError, match="queue_running and queue_pending"):
        round2.run_identity_recovery()
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize(
    ("lane", "output_dir"),
    [(round2, "ROUND2_DIR"), (angles, "ANGLES_DIR"), (side_series, "OUT_DIR")],
)
@pytest.mark.parametrize("existing_plan", [False, True])
def test_status_preserves_plan(
    lane, output_dir, existing_plan, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(lane, output_dir, tmp_path)
    plan_path = tmp_path / "plan.json"
    if existing_plan:
        plan_path.write_bytes(b"{}\n")
        original_mtime = plan_path.stat().st_mtime_ns

    assert lane.main(["status"]) == 0

    if existing_plan:
        assert plan_path.read_bytes() == b"{}\n"
        assert plan_path.stat().st_mtime_ns == original_mtime
    else:
        assert not list(tmp_path.iterdir())
