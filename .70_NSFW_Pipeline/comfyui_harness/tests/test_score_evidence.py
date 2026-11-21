from __future__ import annotations

import json
import sqlite3
import sys
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from comfyui_harness.generation_run import SCHEMA as RUNS_DDL
from comfyui_harness.score_evidence import (
    Evidence,
    from_human,
    from_score_result,
    letter_grade,
    list_evidence,
    record_atlas_target_fit,
    record_evidence,
    record_evidence_for_image,
    review_record_provenance,
)

_SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))


@dataclass
class _FakeScore:
    scorer_type: str = "lmstudio"
    score_value: float = 8.2
    confidence: str = "high"
    rationale: str = "ok"
    dimensions: dict = field(default_factory=lambda: {"anatomy": 8.0, "hands": 7.5})
    model_used: str = "vlm-instruct"

    @property
    def letter_grade(self) -> str:
        return letter_grade(self.score_value)


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    p = tmp_path / "miga.db"
    conn = sqlite3.connect(str(p))
    conn.execute(RUNS_DDL)
    conn.execute(
        """INSERT INTO generation_runs
           (run_name, positive_prompt, negative_prompt, seed, status, output_path, metadata)
           VALUES ('r1','pos','neg',1,'completed','act_sweep/r1_00001_.png',?)""",
        (json.dumps({
            "atlas_slug": "sample_persona",
            "atlas_context": {
                "snapshot_sha256": "context-hash",
                "aurora": {"metrics": {"quadrant": "Q4", "soft_size": "large"}},
            },
        }),),
    )
    conn.commit()
    conn.close()
    return p


def test_letter_grade_matches_scorer():
    from scorer import ScoreResult

    for v, g in ((9.0, "S+"), (8.0, "S"), (7.0, "B+"), (6.0, "B"), (5.0, "F")):
        assert letter_grade(v) == g
        assert ScoreResult("metadata", v, "low", "").letter_grade == g


def test_from_score_result_and_round_trip(db_path: Path):
    ev = from_score_result(1, _FakeScore())
    assert ev.source == "lmstudio"
    assert ev.traits["anatomy"] == 8.0
    row_id = record_evidence(db_path, ev)
    conn = sqlite3.connect(str(db_path))
    row = conn.execute("SELECT * FROM run_scores WHERE id=?", (row_id,)).fetchone()
    conn.close()
    assert row is not None
    # live CHECK maps auto scorers to ollama column
    assert row[2] == "ollama"
    assert row[4] == "S"
    assert row[5] == 8.2
    dims = json.loads(row[6])
    assert dims["_source"] == "lmstudio"
    assert dims["anatomy"] == 8.0
    assert row[3] == "vlm-instruct"
    assert row[8] == "ok"
    assert json.loads(row[7])["model_used"] == "vlm-instruct"


def test_from_human_maps_to_user_scorer(db_path: Path):
    ev = from_human(1, 9.5, traits={"likeness": 9.0}, notes="nice")
    row_id = record_evidence(db_path, ev)
    conn = sqlite3.connect(str(db_path))
    scorer, grade = conn.execute(
        "SELECT scorer, letter_grade FROM run_scores WHERE id=?", (row_id,)
    ).fetchone()
    conn.close()
    assert scorer == "user"
    assert grade == "S+"


def test_review_record_provenance_survives_score_import(db_path: Path):
    source = {"reviewer": "agent_visual", "source": "human", "reviewed_at": "2026-10-03T17:00:00Z"}
    provenance = review_record_provenance(
        source, source_ref="manual_analysis/matrices/example/SCORES.json"
    )
    evidence = from_human(1, 8.5, traits={"ethnicity": 8.0}, provenance=provenance)
    row_id = record_evidence(db_path, evidence)

    conn = sqlite3.connect(str(db_path))
    artifacts, dimensions = conn.execute(
        "SELECT artifacts, dimensions FROM run_scores WHERE id=?", (row_id,)
    ).fetchone()
    conn.close()
    assert json.loads(artifacts) == {
        "reviewer": "agent_visual",
        "source": "human",
        "reviewed_at": "2026-10-03T17:00:00Z",
        "score_record": "manual_analysis/matrices/example/SCORES.json",
    }
    assert json.loads(dimensions)["_source"] == "human"


def test_unknown_source_rejected(db_path: Path):
    with pytest.raises(ValueError, match="unknown evidence source"):
        record_evidence(
            db_path, Evidence(run_id=1, source="magic", overall=5.0)
        )


def test_record_evidence_for_image(db_path: Path, tmp_path: Path):
    img = tmp_path / "r1_00001_.png"
    img.write_bytes(b"x")
    rid = record_evidence_for_image(db_path, img, _FakeScore())
    assert rid is not None
    assert record_evidence_for_image(db_path, tmp_path / "missing.png", _FakeScore()) is None


def test_atlas_target_fit_records_rubric_and_snapshot_provenance(db_path: Path):
    score_id = record_atlas_target_fit(
        db_path,
        1,
        {
            "aurora_quadrant_fit": 8,
            "soft_size_fit": 7.5,
            "checkpoint_prompt_fit": 9,
            "technical_quality": 8.5,
        },
        notes="Q4 read is clear; size is close.",
    )
    evidence = list_evidence(db_path, 1)[0]
    assert evidence["id"] == score_id
    assert evidence["source"] == "human"
    assert evidence["numeric_score"] == 8.25
    assert evidence["dimensions"]["aurora_quadrant_fit"] == 8.0
    assert evidence["artifacts"]["rubric_version"] == "atlas-target-fit/v1"
    assert evidence["artifacts"]["context_snapshot"] == "context-hash"
    assert evidence["artifacts"]["target_aurora"] == {"quadrant": "Q4", "soft_size": "large"}
    assert evidence["notes"] == "Q4 read is clear; size is close."


def test_atlas_target_fit_rejects_unpinned_run_and_out_of_range_scores(db_path: Path):
    required = {
        "aurora_quadrant_fit": 8,
        "soft_size_fit": 7,
        "checkpoint_prompt_fit": 9,
        "technical_quality": 8,
    }
    with pytest.raises(ValueError, match="0 to 10"):
        record_atlas_target_fit(db_path, 1, {**required, "soft_size_fit": 11})
    with pytest.raises(ValueError, match="requires a recorded Aurora hang target"):
        record_atlas_target_fit(db_path, 1, {**required, "hang_fit": 6})

    conn = sqlite3.connect(str(db_path))
    conn.execute(
        "INSERT INTO generation_runs (run_name, positive_prompt, seed, status, output_path, metadata) VALUES ('no-context','p',2,'completed','NSFW/no-context.png','{}')"
    )
    conn.commit()
    conn.close()
    with pytest.raises(ValueError, match="no pinned"):
        record_atlas_target_fit(db_path, 2, required)
