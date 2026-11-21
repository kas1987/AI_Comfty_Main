from pathlib import Path
import sys

_SCRIPTS = Path(__file__).resolve().parents[1]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from _gen_manual_lora_compare_workflow import build_workflow  # noqa: E402


def test_three_independent_lora_arms():
    graph = build_workflow()
    by_id = {n["id"]: n for n in graph["nodes"]}
    loras = [n for n in graph["nodes"] if n["type"] == "LoraLoader"]
    assert [n["id"] for n in loras] == [10, 20, 30]
    ckpt_model_links = set(by_id[1]["outputs"][0]["links"])
    for lora in loras:
        src = lora["inputs"][0]["link"]
        assert src in ckpt_model_links, "each LoRA must fan out from the checkpoint, not another LoRA"
        incoming = [row for row in graph["links"] if row[0] == src]
        assert incoming[0][1] == 1
        assert incoming[0][2] == 0


def test_shared_prompt_and_seed():
    graph = build_workflow()
    pos = next(n for n in graph["nodes"] if n["type"] == "PrimitiveStringMultiline" and "Positive" in n["title"])
    seed = next(n for n in graph["nodes"] if n["type"] == "PrimitiveInt")
    assert len(pos["outputs"][0]["links"]) == 3
    assert len(seed["outputs"][0]["links"]) == 3
    saves = [n["widgets_values"][0] for n in graph["nodes"] if n["type"] == "SaveImage"]
    assert saves == [
        "manual/lora_compare/a",
        "manual/lora_compare/b",
        "manual/lora_compare/c",
    ]
