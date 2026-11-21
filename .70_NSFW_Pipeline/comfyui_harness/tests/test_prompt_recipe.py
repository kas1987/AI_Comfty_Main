from __future__ import annotations

import sys
from pathlib import Path

import pytest

from comfyui_harness.prompt_recipe import PromptRecipe

_SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))


def test_render_joins_non_empty_parts():
    r = PromptRecipe(
        quality="q",
        subject="s",
        act="a",
        camera="c",
        negatives=["n1", "n2"],
    )
    assert r.render() == ("q, s, a, c", "n1, n2")


def test_render_skips_empty_parts():
    r = PromptRecipe(quality="q", act="a", negatives=["", "n"])
    assert r.render() == ("q, a", "n")


def test_render_camera_first_part_order():
    r = PromptRecipe(
        quality="q",
        subject="s",
        act="a",
        camera="c",
        part_order=("quality", "camera", "subject", "act"),
    )
    assert r.render() == ("q, c, s, a", "")
    assert r.parts_dict()["part_order"] == ["quality", "camera", "subject", "act"]


def test_find_repeated_chunks_across_parts():
    from comfyui_harness.prompt_recipe import find_repeated_chunks

    hits = dict(find_repeated_chunks("1girl, nude", "1girl, standing", "bedroom"))
    assert hits["1girl"] == 2
    assert "standing" not in hits


def test_dedupe_chunks_keeps_first_spelling():
    r = PromptRecipe(
        quality="score_9",
        subject="1girl, 25, fair skin, woman",
        act="1girl, nude, standing",
        camera="bedroom",
        dedupe_chunks=True,
    )
    pos, _ = r.render()
    assert pos == "score_9, 1girl, 25, fair skin, woman, nude, standing, bedroom"
    assert r.repeat_report() == [("1girl", 2)]


def test_parts_dict_round_trip():
    r = PromptRecipe(
        quality="q",
        subject="s",
        act="a",
        camera="c",
        negatives=["n"],
        extras={"char": "nordic"},
    )
    d = r.parts_dict()
    assert d["extras"]["char"] == "nordic"
    assert d["negatives"] == ["n"]
    d["negatives"].append("x")
    assert r.negatives == ["n"]


def test_act_sweep_render_parity():
    import act_sweep as a

    act = "dap"
    act_data = a.ACT_PROMPTS[act]
    recipe = PromptRecipe(
        quality=a.QUALITY,
        subject=a.CHARACTER,
        act=act_data["pos"],
        camera=a.CAMERA,
        negatives=[a.NEG_BASE, act_data["neg"]],
    )
    pos, neg = recipe.render()
    assert pos == f"{a.QUALITY}, {a.CHARACTER}, {act_data['pos']}, {a.CAMERA}"
    assert neg == f"{a.NEG_BASE}, {act_data['neg']}"
    run = a.make_run(act, 6000)
    assert run.positive_prompt == pos
    assert run.negative_prompt == neg
    assert run.metadata["prompt_parts"] == recipe.parts_dict()


def test_ethnicity_sweep_render_parity():
    import ethnicity_sweep as e

    char_key, act_key = "nordic_blonde", "dap"
    char, act = e.CHARACTERS[char_key], e.ACTS[act_key]
    recipe = PromptRecipe(
        quality=e.QUALITY,
        subject=char["char"],
        act=act["pos"],
        camera=e.CAMERA,
        negatives=[e.NEG_BASE, char["neg_char"], act["neg"]],
        extras={"char": char_key},
    )
    pos, neg = recipe.render()
    assert pos == f"{e.QUALITY}, {char['char']}, {act['pos']}, {e.CAMERA}"
    assert neg == f"{e.NEG_BASE}, {char['neg_char']}, {act['neg']}"
    run = e.make_run(char_key, act_key, 4000)
    assert run.positive_prompt == pos
    assert run.negative_prompt == neg
    assert run.metadata["prompt_parts"]["subject"] == char["char"]


def test_act_sweep_graph_unchanged_via_golden():
    import json
    import act_sweep as a
    from comfyui_harness.generation_run import build_graph

    golden = json.loads(
        (Path(__file__).parent / "golden" / "act_sweep_dap_6000.json").read_text(
            encoding="utf-8"
        )
    )
    assert build_graph(a.make_run("dap", 6000)) == golden["graph"]
