import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from wardrobe import compile_outfit, connect, export_jsonl, import_jsonl, init_db


RECORD = {
    "outfit_id": "outfit_trench_noir_01",
    "name": "Mid-Century Sleuth Ensemble",
    "theme": "neo_noir_investigator",
    "assigned_character_ids": ["char_elena_vance"],
    "signature_look": True,
    "items": [
        {
            "item_id": "outer_trench_004",
            "name": "Charcoal trench",
            "category": "outerwear",
            "sub_category": "trench_coat",
            "layer": 3,
            "materials": ["heavy wool gabardine"],
            "color": ["washed charcoal"],
            "fit": "structured double-breasted",
            "condition": "rain-soaked matte",
            "prompt_snippet": "charcoal heavy wool trench coat, wide lapels, belted waist",
            "recommended_lora_trigger": "trenchlora",
        },
        {
            "item_id": "top_silk_shirt_012",
            "name": "Silk shirt",
            "category": "top",
            "layer": 1,
            "materials": ["silk crepe"],
            "color": ["eggshell white"],
            "fit": "relaxed unbuttoned collar",
            "prompt_snippet": "eggshell white unbuttoned silk shirt",
        },
        {
            "item_id": "bot_tailored_trousers_003",
            "name": "Slate trousers",
            "category": "bottom",
            "layer": 1,
            "materials": ["worsted wool"],
            "color": ["deep slate"],
            "prompt_snippet": "slate high-waisted pleated wool trousers",
            "negative_tokens": "sweatpants",
        },
        {
            "item_id": "acc_shoulder_holster_001",
            "name": "Shoulder holster",
            "category": "accessory",
            "layer": 2,
            "materials": ["distressed harness leather"],
            "color": ["cognac brown"],
            "prompt_snippet": "worn cognac leather underarm shoulder holster harness",
        },
        {
            "item_id": "acc_optional_pin_001",
            "name": "Lapel pin",
            "category": "accessory",
            "layer": 4,
            "color": ["brass"],
            "prompt_snippet": "small brass lapel pin",
            "is_optional": True,
        },
    ],
    "compiled_prompt_order": [
        "outer_trench_004",
        "acc_shoulder_holster_001",
        "top_silk_shirt_012",
        "bot_tailored_trousers_003",
        "acc_optional_pin_001",
    ],
}


def test_compile_puts_outer_before_inner_and_keeps_the_trigger_out(tmp_path: Path):
    db = tmp_path / "wardrobe.db"
    source = tmp_path / "in.jsonl"
    source.write_text(json.dumps(RECORD) + "\n", encoding="utf-8")
    assert import_jsonl(source, db) == 1
    with connect(db) as conn:
        compiled = compile_outfit(conn, "outfit_trench_noir_01")
    assert compiled["compiled_prompt_order"] == [
        "outer_trench_004",
        "acc_shoulder_holster_001",
        "top_silk_shirt_012",
        "bot_tailored_trousers_003",
    ]
    assert compiled["prompt"].startswith("charcoal heavy wool trench coat")
    assert "trenchlora" not in compiled["prompt"]
    assert compiled["lora_triggers"] == ["trenchlora"]
    assert compiled["negative"] == "sweatpants"
    assert "lapel pin" not in compiled["prompt"]
    assert compiled["signature_look"] is True


def test_jsonl_roundtrip_keeps_prompt_order(tmp_path: Path):
    db = tmp_path / "wardrobe.db"
    source = tmp_path / "in.jsonl"
    source.write_text(json.dumps(RECORD) + "\n", encoding="utf-8")
    import_jsonl(source, db)
    with connect(db) as conn:
        exported = export_jsonl(conn)
    assert exported[0]["compiled_prompt_order"][0] == "acc_optional_pin_001"
    assert exported[0]["compiled_prompt_order"][1] == "outer_trench_004"
    trench = next(item for item in exported[0]["items"] if item["item_id"] == "outer_trench_004")
    assert trench["recommended_lora_trigger"] == "trenchlora"
    assert trench["color"] == ["washed charcoal"]


def test_an_item_in_an_outfit_cannot_be_deleted(tmp_path: Path):
    db = tmp_path / "wardrobe.db"
    init_db(db)
    source = tmp_path / "in.jsonl"
    source.write_text(json.dumps(RECORD) + "\n", encoding="utf-8")
    import_jsonl(source, db)
    with connect(db) as conn:
        try:
            conn.execute("DELETE FROM wardrobe_items WHERE item_id = ?", ("outer_trench_004",))
        except sqlite3.IntegrityError:
            return
    raise AssertionError("deleting a worn garment should be restricted")
