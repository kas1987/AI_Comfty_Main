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
        "black long hair, full Bust, brown eyes, narrow hips, slim build, C-cup, big boobs, nice ass",
        "rlyamara",
    ) == "black long hair, brown eyes"


def test_sanitize_appearance_clause_uses_word_boundaries() -> None:
    clause = "glasses, classic oval face, whispered smile, brass earrings, full bust, wide hips"
    assert (
        round2.sanitize_appearance_clause(clause, "rlyamara")
        == "glasses, classic oval face, whispered smile, brass earrings"
    )
    assert round2.sanitize_appearance_clause("hips, ass, cup, boob, bust", "rlyamara") == "a young woman (rlyamara)"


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
    assert round2.is_trigger_only_clause(
        "Trigger Chelsea", slug="chelsea", trigger="rlychelsea"
    )
    assert round2.is_trigger_only_clause(
        "TRIGGER RLYCHELSEA", slug="chelsea", trigger="rlychelsea"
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
    monkeypatch.setattr(round2, "MEDIA_ROOT", tmp_path / "media")

    with pytest.raises(RuntimeError, match="queue_running and queue_pending"):
        round2.run_identity_recovery()
    assert not list(tmp_path.iterdir())


def test_run_identity_recovery_uses_manifest_lane_and_guards_plan(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plan_file = tmp_path / "plan.json"
    plan_file.write_text('{"sentinel": true}\n', encoding="utf-8")
    out_file = tmp_path / "identity_recovery.json"
    out_file.write_text(
        json.dumps(
            {
                "schema": "rly.bust_round2.identity_recovery.v1",
                "recipe_id": round2.RECIPE_V2_ID,
                "guard": {"router_holder": "idle"},
                "count": 2,
                "stills": [
                    {
                        "slug": "amara",
                        "prompt_id": "orig-p1",
                        "elapsed_s": 12.4,
                        "subject_prompt": "orig subject",
                        "review_status": "approved",
                        "still_path": "old.png",
                    },
                    {
                        "slug": "chelsea",
                        "prompt_id": "orig-p2",
                        "elapsed_s": 9.1,
                        "review_status": "flagged",
                        "still_path": "chelsea.png",
                    },
                ],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    fake_plan = {
        "schema": "rly.bust_round2.plan.v1",
        "identity_recovery": [
            {
                "slug": "amara",
                "name": "Amara",
                "trigger": "rlyamara",
                "appearance_clause_used": "glasses, classic oval face",
            },
            {
                "slug": "chelsea",
                "name": "Chelsea",
                "trigger": "rlychelsea",
                "appearance_clause_used": "trigger rlychelsea",
            },
        ],
        "side_pole_sweep": [],
    }
    monkeypatch.setattr(round2, "ROUND2_DIR", tmp_path)
    monkeypatch.setattr(round2, "MEDIA_ROOT", tmp_path / "media")
    monkeypatch.setattr(round2, "build_plan", lambda: fake_plan)
    monkeypatch.setattr(
        kernel,
        "check_comfy_idle",
        lambda: (_ for _ in ()).throw(AssertionError("check_comfy_idle should not run on pure reuse")),
    )
    calls: list[dict] = []

    def fake_render_still(**kwargs):
        calls.append(kwargs)
        return kernel.StillResult(
            kwargs["name"],
            tmp_path / "media" / f"{kwargs['reuse_stem']}_00001_.png",
            None,
            reused=True,
            elapsed_s=0.0,
            verified=True,
        )

    monkeypatch.setattr(kernel, "render_still", fake_render_still)

    res = round2.run_identity_recovery(only_slug="amara")
    assert len(calls) == 1
    assert calls[0]["expected_size"] == (832, 1216)
    assert res["guard"] == {"router_holder": "idle"}
    assert res["count"] == 2
    by_slug = {row["slug"]: row for row in res["stills"]}
    assert by_slug["amara"]["prompt_id"] == "orig-p1"
    assert by_slug["amara"]["elapsed_s"] == 12.4
    assert by_slug["amara"]["subject_prompt"] == "orig subject"
    assert by_slug["amara"]["review_status"] == "approved"
    assert by_slug["chelsea"]["prompt_id"] == "orig-p2"
    assert json.loads(plan_file.read_text(encoding="utf-8")) == {"sentinel": True}


def test_run_side_pole_sweep_preserves_metadata_on_reuse(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plan_file = tmp_path / "plan.json"
    plan_file.write_text('{"sentinel": true}\n', encoding="utf-8")
    out_file = tmp_path / "side_pole_sweep.json"
    out_file.write_text(
        json.dumps(
            {
                "schema": "rly.bust_round2.side_pole_sweep.v1",
                "recipe_id": round2.SIDE_RECIPE_ID,
                "guard": {"router_holder": "comfy"},
                "count": 1,
                "stills": [
                    {
                        "slug": "aspen",
                        "style_id": "house",
                        "prompt_id": "sp-1",
                        "elapsed_s": 8.0,
                        "subject_prompt": "sp subject",
                        "review_status": "approved",
                    }
                ],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    fake_plan = {
        "schema": "rly.bust_round2.plan.v1",
        "identity_recovery": [],
        "side_pole_sweep": [
            {
                "slug": "aspen",
                "name": "Aspen",
                "trigger": "rlyaspen",
                "style_id": "house",
                "style_sentence": "Her breasts rest naturally.",
                "appearance_clause_used": "brown hair",
            }
        ],
    }
    monkeypatch.setattr(round2, "ROUND2_DIR", tmp_path)
    monkeypatch.setattr(round2, "MEDIA_ROOT", tmp_path / "media")
    monkeypatch.setattr(round2, "build_plan", lambda: fake_plan)
    monkeypatch.setattr(
        kernel,
        "check_comfy_idle",
        lambda: (_ for _ in ()).throw(AssertionError("check_comfy_idle should not run on pure reuse")),
    )
    calls: list[dict] = []

    def fake_render_still(**kwargs):
        calls.append(kwargs)
        return kernel.StillResult(
            kwargs["name"],
            tmp_path / "media" / "house_00001_.png",
            None,
            reused=True,
            elapsed_s=0.0,
            verified=True,
        )

    monkeypatch.setattr(kernel, "render_still", fake_render_still)

    res = round2.run_side_pole_sweep(limit=1)
    assert len(calls) == 1
    assert calls[0]["expected_size"] == (832, 1216)
    assert res["guard"] == {"router_holder": "comfy"}
    assert res["stills"][0]["prompt_id"] == "sp-1"
    assert res["stills"][0]["elapsed_s"] == 8.0
    assert res["stills"][0]["subject_prompt"] == "sp subject"
    assert res["stills"][0]["review_status"] == "approved"
    assert json.loads(plan_file.read_text(encoding="utf-8")) == {"sentinel": True}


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


def test_round2_bails_early_when_no_items(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(round2, "ROUND2_DIR", tmp_path)
    monkeypatch.setattr(
        kernel,
        "render_still",
        lambda **kwargs: (_ for _ in ()).throw(AssertionError("render_still should not be called")),
    )
    ir = round2.run_identity_recovery(only_slug="nonexistent-slug")
    sp = round2.run_side_pole_sweep(only_slug="nonexistent-slug")
    assert ir["count"] == 0 and ir["stills"] == []
    assert sp["count"] == 0 and sp["stills"] == []
    assert not list(tmp_path.iterdir())


def test_round2_rejects_negative_limit() -> None:
    with pytest.raises(ValueError, match="limit must be >= 0"):
        round2.run_identity_recovery(limit=-1)
    with pytest.raises(ValueError, match="limit must be >= 0"):
        round2.run_side_pole_sweep(limit=-1)


def test_reused_row_includes_subject_prompt_when_existing_lacks_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_plan = {
        "schema": "rly.bust_round2.plan.v1",
        "identity_recovery": [
            {
                "slug": "amara",
                "name": "Amara",
                "trigger": "rlyamara",
                "appearance_clause_used": "glasses, classic oval face",
            }
        ],
        "side_pole_sweep": [],
    }
    monkeypatch.setattr(round2, "ROUND2_DIR", tmp_path)
    monkeypatch.setattr(round2, "MEDIA_ROOT", tmp_path / "media")
    monkeypatch.setattr(round2, "build_plan", lambda: fake_plan)
    monkeypatch.setattr(
        kernel,
        "render_still",
        lambda **kwargs: kernel.StillResult(
            kwargs["name"],
            tmp_path / "media" / "amara_00001_.png",
            None,
            reused=True,
            elapsed_s=0.0,
            verified=True,
        ),
    )
    res = round2.run_identity_recovery(only_slug="amara")
    assert "glasses, classic oval face" in res["stills"][0]["subject_prompt"]
