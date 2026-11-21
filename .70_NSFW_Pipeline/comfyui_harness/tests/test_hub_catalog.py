from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from comfyui_harness.generation_run import SCHEMA
from comfyui_harness.hub_catalog import (
    findings_index,
    list_contracts,
    load_lora_stacks,
    loras_summary,
    parse_glossary,
    parse_module_table,
    progress_snapshot,
    stack_to_locked_loras,
    walkthrough_stages,
)
from comfyui_harness.prompt_exercise import SCHEMA as EX_SCHEMA


SAMPLE_CONTEXT = """
## Language

**Generation Run**:
One image request with a seed.
_Avoid_: job, prompt

**Prompt Exercise**:
One hypothesis under test.
_Avoid_: open-ended sweep
"""

SAMPLE_AGENTS = """
| # | Module | State |
|---|---|---|
| 1 | **Generation Run** (`generation_run.py`) | done |
| 2 | **Prompt Recipe** (`prompt_recipe.py`) | done — ported |
| 6 | **Prompt Exercise** (`prompt_exercise.py` + `evidence_edge.py`) | done — board |
"""


def test_parse_glossary_fixture():
    terms = parse_glossary(SAMPLE_CONTEXT)
    assert len(terms) == 2
    assert terms[0].name == "Generation Run"
    assert "image request" in terms[0].definition
    assert terms[0].avoid == "job, prompt"
    assert terms[1].name == "Prompt Exercise"


def test_parse_glossary_live_context():
    terms = parse_glossary()
    names = {t.name for t in terms}
    assert "Generation Run" in names
    assert "Prompt Exercise" in names
    assert "Evidence Edge" in names


def test_parse_module_table():
    rows = parse_module_table(SAMPLE_AGENTS)
    assert len(rows) == 3
    assert rows[0]["name"] == "Generation Run"
    assert rows[0]["code"] == "generation_run.py"
    assert rows[0]["state"].startswith("done")


def test_walkthrough_stages_order():
    stages = walkthrough_stages()
    assert [s.id for s in stages] == [
        "orient",
        "recipe-seed",
        "run-record",
        "exercise",
        "score",
        "edges",
        "findings",
    ]


def test_list_contracts(tmp_path: Path):
    (tmp_path / "act_crosswalk.json").write_text("{}", encoding="utf-8")
    (tmp_path / "SCHEMA_REGISTRY.json").write_text(
        json.dumps({"version": 1, "hashes": {}}), encoding="utf-8"
    )
    items = list_contracts(tmp_path)
    assert len(items) == 2
    reg = next(i for i in items if i["name"] == "SCHEMA_REGISTRY.json")
    assert "version" in reg["summary"]["keys"]


def test_findings_index(tmp_path: Path):
    reg = {
        "status_legend": {"active": "ok"},
        "surfaces": [
            {
                "id": "x",
                "lane": "NSFW",
                "status": "active",
                "role": "test",
                "path": "/tmp/x",
                "claims": "c",
                "last_verified": "2026-01-01",
            }
        ],
    }
    reg_path = tmp_path / "findings_registry.json"
    reg_path.write_text(json.dumps(reg), encoding="utf-8")
    md = tmp_path / "FINDINGS_INDEX.md"
    md.write_text(
        "## Start here (live)\n\n"
        "| Need | Open | Status |\n"
        "|---|---|---|\n"
        "| Live runs | `db/miga.db` | active |\n",
        encoding="utf-8",
    )
    out = findings_index(registry_path=reg_path, index_md=md)
    assert out["surfaces"][0]["id"] == "x"
    assert out["start_here"][0]["need"] == "Live runs"


def test_loras_summary_and_stacks():
    summary = loras_summary(category="act")
    assert summary["total"] >= 1
    assert summary["filtered"] >= 1
    assert all(e["category"] == "act" for e in summary["loras"])
    stacks = load_lora_stacks()
    assert any(s["id"] == "ms_screening_pony" for s in stacks.get("stacks") or [])
    doggy = next(s for s in stacks["stacks"] if s["id"] == "ms_act_doggy")
    locked = stack_to_locked_loras(doggy)
    assert locked
    assert "name" in locked[0]


def test_progress_snapshot(tmp_path: Path):
    miga = tmp_path / "miga.db"
    conn = sqlite3.connect(str(miga))
    conn.executescript(SCHEMA)
    conn.execute(
        """INSERT INTO generation_runs
        (session_name, run_name, status, positive_prompt, negative_prompt, seed)
        VALUES ('s','r','pending','p','n',1)"""
    )
    conn.commit()
    conn.close()

    ex_db = tmp_path / "exercises.db"
    conn = sqlite3.connect(str(ex_db))
    conn.executescript(EX_SCHEMA)
    conn.execute(
        """INSERT INTO prompt_exercises
        (id, hypothesis, locked_checkpoint, locked_loras_json, locked_recipe_json,
         axis_name, axis_values_json, seed, session_name, status, created_at)
        VALUES ('e1','h','c','[]','{}','act','["a"]',1,'s','draft','t')"""
    )
    conn.execute(
        """INSERT INTO evidence_edges
        (id, exercise_id, from_node, to_node, direction, n, sources_json, status, notes, created_at, updated_at)
        VALUES ('ed1','e1','a','b','improves',1,'[]','proposed','','t','t')"""
    )
    conn.commit()
    conn.close()

    agents = tmp_path / "AGENTS.md"
    agents.write_text(SAMPLE_AGENTS, encoding="utf-8")
    contracts = tmp_path / "contracts"
    contracts.mkdir()
    (contracts / "x.json").write_text("{}", encoding="utf-8")

    snap = progress_snapshot(
        miga_db=miga,
        exercises_db=ex_db,
        agents_md=agents,
        contracts_dir=contracts,
    )
    assert snap["runs"] == 1
    assert snap["exercises"] == 1
    assert snap["exercises_by_status"]["draft"] == 1
    assert snap["edges_by_status"]["proposed"] == 1
    assert snap["modules_done"] == 3
    assert snap["contracts"] == 1
