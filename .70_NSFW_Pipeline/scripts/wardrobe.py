"""Wardrobe inventory: garments, outfits, and the prompt the LoRA stack does not own.

Visual fields (color, material, fit, condition) compile into prompt text.
recommended_lora_trigger stays on the execution side and is never pasted into that prompt.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path

from db_paths import WARDROBE_DB, WARDROBE_SQL

CATEGORIES = ("top", "bottom", "outerwear", "footwear", "accessory", "undergarment", "one_piece")


def connect(path: Path | None = None) -> sqlite3.Connection:
    db = path or WARDROBE_DB
    db.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(path: Path | None = None) -> Path:
    db = path or WARDROBE_DB
    sql = WARDROBE_SQL.read_text(encoding="utf-8")
    with connect(db) as conn:
        conn.executescript(sql)
    return db


def _dump(value) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False)


def _load_list(raw: str | None) -> list:
    if not raw:
        return []
    parsed = json.loads(raw)
    if not isinstance(parsed, list):
        raise ValueError("expected a JSON list")
    return parsed


def _check_item(item: dict) -> None:
    if not str(item.get("item_id") or "").strip():
        raise ValueError("item_id is required")
    if not str(item.get("name") or "").strip():
        raise ValueError("name is required")
    if item.get("category") not in CATEGORIES:
        raise ValueError(f"category must be one of {', '.join(CATEGORIES)}")
    layer = int(item.get("layer_order", item.get("layer", 1)))
    if layer < 0 or layer > 4:
        raise ValueError("layer_order must be 0..4")
    colors = item.get("color_palette", item.get("color"))
    if not isinstance(colors, list) or not colors:
        raise ValueError("color_palette must be a non-empty list")
    prompt = item.get("prompt_tokens", item.get("prompt_snippet"))
    if not str(prompt or "").strip():
        raise ValueError("prompt_tokens is required")


def upsert_item(conn: sqlite3.Connection, item: dict) -> None:
    _check_item(item)
    layer = int(item.get("layer_order", item.get("layer", 1)))
    colors = item.get("color_palette", item.get("color"))
    prompt = item.get("prompt_tokens", item.get("prompt_snippet"))
    conn.execute(
        """
        INSERT INTO wardrobe_items (
            item_id, name, category, sub_category, layer_order, color_palette, materials,
            fit_silhouette, condition_wear, formality_tier, prompt_tokens, negative_tokens,
            recommended_lora_trigger, metadata
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(item_id) DO UPDATE SET
            name = excluded.name,
            category = excluded.category,
            sub_category = excluded.sub_category,
            layer_order = excluded.layer_order,
            color_palette = excluded.color_palette,
            materials = excluded.materials,
            fit_silhouette = excluded.fit_silhouette,
            condition_wear = excluded.condition_wear,
            formality_tier = excluded.formality_tier,
            prompt_tokens = excluded.prompt_tokens,
            negative_tokens = excluded.negative_tokens,
            recommended_lora_trigger = excluded.recommended_lora_trigger,
            metadata = excluded.metadata
        """,
        (
            item["item_id"],
            item.get("name") or item["item_id"],
            item["category"],
            item.get("sub_category"),
            layer,
            _dump(colors),
            _dump(item.get("materials") or []),
            item.get("fit_silhouette", item.get("fit")),
            item.get("condition_wear", item.get("condition")),
            item.get("formality_tier"),
            prompt,
            item.get("negative_tokens"),
            item.get("recommended_lora_trigger"),
            _dump(item.get("metadata") or {}),
        ),
    )


def upsert_outfit(conn: sqlite3.Connection, outfit: dict) -> None:
    if not str(outfit.get("outfit_id") or "").strip():
        raise ValueError("outfit_id is required")
    if not str(outfit.get("name") or "").strip():
        raise ValueError("outfit name is required")
    conn.execute(
        """
        INSERT INTO outfits (
            outfit_id, name, aesthetic_theme, context_season, default_vibe,
            compiled_prompt_override, metadata
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(outfit_id) DO UPDATE SET
            name = excluded.name,
            aesthetic_theme = excluded.aesthetic_theme,
            context_season = excluded.context_season,
            default_vibe = excluded.default_vibe,
            compiled_prompt_override = excluded.compiled_prompt_override,
            metadata = excluded.metadata
        """,
        (
            outfit["outfit_id"],
            outfit["name"],
            outfit.get("aesthetic_theme", outfit.get("theme")),
            outfit.get("context_season"),
            outfit.get("default_vibe"),
            outfit.get("compiled_prompt_override"),
            _dump(outfit.get("metadata") or {}),
        ),
    )


def set_components(conn: sqlite3.Connection, outfit_id: str, items: list[dict], order: list[str] | None) -> None:
    sequence = order or [row["item_id"] for row in items]
    rank = {item_id: index for index, item_id in enumerate(sequence)}
    conn.execute("DELETE FROM outfit_components WHERE outfit_id = ?", (outfit_id,))
    for item in items:
        conn.execute(
            """
            INSERT INTO outfit_components (outfit_id, item_id, is_optional, layer_override, sort_index)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                outfit_id,
                item["item_id"],
                1 if item.get("is_optional") else 0,
                item.get("layer_override"),
                rank.get(item["item_id"], 10_000),
            ),
        )


def set_characters(conn: sqlite3.Connection, outfit_id: str, character_ids: list[str], signature: bool, fit: str | None = None) -> None:
    conn.execute("DELETE FROM character_wardrobes WHERE outfit_id = ?", (outfit_id,))
    for character_id in character_ids:
        conn.execute(
            """
            INSERT INTO character_wardrobes (character_id, outfit_id, is_signature_look, fit_adjustments)
            VALUES (?, ?, ?, ?)
            """,
            (character_id, outfit_id, 1 if signature else 0, fit),
        )


def import_jsonl(path: Path, db: Path | None = None) -> int:
    init_db(db)
    count = 0
    with connect(db) as conn:
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            record = json.loads(line)
            for item in record.get("items") or []:
                upsert_item(conn, item)
            upsert_outfit(conn, record)
            set_components(conn, record["outfit_id"], record.get("items") or [], record.get("compiled_prompt_order"))
            set_characters(
                conn,
                record["outfit_id"],
                list(record.get("assigned_character_ids") or []),
                bool(record.get("signature_look")),
                record.get("fit_adjustments"),
            )
            count += 1
    return count


def compile_outfit(conn: sqlite3.Connection, outfit_id: str, *, include_optional: bool = False) -> dict:
    outfit = conn.execute("SELECT * FROM outfits WHERE outfit_id = ?", (outfit_id,)).fetchone()
    if outfit is None:
        raise KeyError(outfit_id)
    rows = conn.execute(
        """
        SELECT c.is_optional, c.layer_override, c.sort_index, i.*
        FROM outfit_components c
        JOIN wardrobe_items i ON i.item_id = c.item_id
        WHERE c.outfit_id = ?
        """,
        (outfit_id,),
    ).fetchall()
    chosen = []
    for row in rows:
        if row["is_optional"] and not include_optional:
            continue
        layer = row["layer_override"] if row["layer_override"] is not None else row["layer_order"]
        chosen.append((-(layer), row["sort_index"], row))
    chosen.sort(key=lambda pair: (pair[0], pair[1]))
    ordered = [row for _, _, row in chosen]
    prompts = [row["prompt_tokens"].strip() for row in ordered if (row["prompt_tokens"] or "").strip()]
    negatives = [row["negative_tokens"].strip() for row in ordered if (row["negative_tokens"] or "").strip()]
    triggers = [row["recommended_lora_trigger"].strip() for row in ordered if (row["recommended_lora_trigger"] or "").strip()]
    compiled = outfit["compiled_prompt_override"] or ", ".join(prompts)
    characters = conn.execute(
        "SELECT character_id, is_signature_look, fit_adjustments FROM character_wardrobes WHERE outfit_id = ? ORDER BY character_id",
        (outfit_id,),
    ).fetchall()
    return {
        "outfit_id": outfit["outfit_id"],
        "name": outfit["name"],
        "theme": outfit["aesthetic_theme"],
        "prompt": compiled,
        "negative": ", ".join(negatives),
        "lora_triggers": triggers,
        "compiled_prompt_order": [row["item_id"] for row in ordered],
        "assigned_character_ids": [row["character_id"] for row in characters],
        "signature_look": any(row["is_signature_look"] for row in characters),
    }


def _item_record(row: sqlite3.Row, component: sqlite3.Row) -> dict:
    layer = component["layer_override"] if component["layer_override"] is not None else row["layer_order"]
    return {
        "item_id": row["item_id"],
        "name": row["name"],
        "category": row["category"],
        "sub_category": row["sub_category"],
        "layer": layer,
        "materials": _load_list(row["materials"]),
        "color": _load_list(row["color_palette"]),
        "fit": row["fit_silhouette"],
        "condition": row["condition_wear"],
        "formality_tier": row["formality_tier"],
        "prompt_snippet": row["prompt_tokens"],
        "negative_tokens": row["negative_tokens"],
        "recommended_lora_trigger": row["recommended_lora_trigger"],
        "is_optional": bool(component["is_optional"]),
    }


def export_jsonl(conn: sqlite3.Connection) -> list[dict]:
    records = []
    outfits = conn.execute("SELECT * FROM outfits ORDER BY outfit_id").fetchall()
    for outfit in outfits:
        compiled = compile_outfit(conn, outfit["outfit_id"], include_optional=True)
        components = conn.execute(
            """
            SELECT c.*, i.item_id AS iid
            FROM outfit_components c
            JOIN wardrobe_items i ON i.item_id = c.item_id
            WHERE c.outfit_id = ?
            ORDER BY c.sort_index, c.item_id
            """,
            (outfit["outfit_id"],),
        ).fetchall()
        items = []
        for component in components:
            item = conn.execute("SELECT * FROM wardrobe_items WHERE item_id = ?", (component["item_id"],)).fetchone()
            items.append(_item_record(item, component))
        by_id = {item["item_id"]: item for item in items}
        ordered = [by_id[item_id] for item_id in compiled["compiled_prompt_order"] if item_id in by_id]
        records.append({
            "outfit_id": outfit["outfit_id"],
            "name": outfit["name"],
            "theme": outfit["aesthetic_theme"],
            "context_season": outfit["context_season"],
            "default_vibe": outfit["default_vibe"],
            "assigned_character_ids": compiled["assigned_character_ids"],
            "signature_look": compiled["signature_look"],
            "items": ordered,
            "compiled_prompt_order": compiled["compiled_prompt_order"],
        })
    return records


def main() -> None:
    parser = argparse.ArgumentParser(description="Wardrobe items, outfits, and compiled prompts")
    parser.add_argument("--db", type=Path, default=WARDROBE_DB)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")
    imp = sub.add_parser("import")
    imp.add_argument("path", type=Path)
    exp = sub.add_parser("export")
    exp.add_argument("path", type=Path)
    comp = sub.add_parser("compile")
    comp.add_argument("outfit_id")
    comp.add_argument("--optional", action="store_true")
    args = parser.parse_args()
    if args.cmd == "init":
        print(init_db(args.db))
        return
    if args.cmd == "import":
        print(import_jsonl(args.path, args.db))
        return
    init_db(args.db)
    with connect(args.db) as conn:
        if args.cmd == "export":
            records = export_jsonl(conn)
            args.path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in records), encoding="utf-8")
            print(len(records))
            return
        print(json.dumps(compile_outfit(conn, args.outfit_id, include_optional=args.optional), indent=2))


if __name__ == "__main__":
    main()
