#!/usr/bin/env python3
"""Emit, render, and project the adult RLY bust baseline.

JSON under ``docs/rly/bust_baseline/`` is the source of truth. The SQLite
file at ``.80_DBs/rly_bust_baseline/rly_bust_baseline.db`` is a rebuildable
projection. This script records author-card classes and eye reads. It does
not compute a bust metric.

Usage:
    python scripts/rly_bust_baseline.py emit-roster
    python scripts/rly_bust_baseline.py render --batch batch_01
    python scripts/rly_bust_baseline.py build-db
    python scripts/rly_bust_baseline.py validate
    python scripts/rly_bust_baseline.py show --batch batch_01
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = Path(__file__).resolve().parent
SCRATCH = REPO_ROOT / ".scratch"
if str(SCRATCH) not in sys.path:
    sys.path.insert(0, str(SCRATCH))
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

RLY_DIR = REPO_ROOT / "docs" / "rly"
BASE_DIR = RLY_DIR / "bust_baseline"
RECIPE_PATH = BASE_DIR / "recipe.json"
ROSTER_PATH = BASE_DIR / "roster.json"
BATCH_DIR = BASE_DIR / "batches"
DDL_PATH = RLY_DIR / "schema" / "rly_bust_baseline_v1.sql"
DB_PATH = REPO_ROOT / ".80_DBs" / "rly_bust_baseline" / "rly_bust_baseline.db"
ALIGN_PATH = RLY_DIR / "prompt_alignments.json"
PROFILE_DIR = RLY_DIR / "profiles"
SHELF = REPO_ROOT / "Models" / "loras" / "Krea2" / "characters" / "RLY_Thot"
WORKFLOW = (
    REPO_ROOT
    / "ComfyUI-Art"
    / "user"
    / "default"
    / "workflows"
    / "Bench"
    / "RLY"
    / "RLY_Character_Still.json"
)
ART = "http://127.0.0.1:8188"
MEDIA_ROOT = REPO_ROOT.parent / ".121_Studio_Media" / ".01_StudioShoot" / "rly_bust_baseline"
from rly_active_roster import ARCHIVED_UNDER_21  # noqa: E402

WITHHELD = set(ARCHIVED_UNDER_21)


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def author_card(name: str) -> dict[str, Any]:
    path = SHELF / name / "character.json"
    return load_json(path)


def profile_for(slug: str) -> dict[str, Any]:
    return load_json(PROFILE_DIR / f"{slug}_profile.json")


def batch_id_for(index: int, batch_size: int) -> str:
    return f"batch_{index // batch_size + 1:02d}"


def emit_roster() -> dict[str, Any]:
    recipe = load_json(RECIPE_PATH)
    align = load_json(ALIGN_PATH)
    batch_size = int(recipe["batch_size"])
    characters = []
    adult_index = 0
    for row in align["characters"]:
        slug = row["slug"]
        card = author_card(row["name"])
        phys = ((card.get("physical") or {}).get("appearance") or {})
        profile = profile_for(slug)
        veil = ((profile.get("prompt_body") or {}).get("veil_target") or {})
        withheld = slug in WITHHELD or row.get("age_gate") != "adult"
        batch_id = None
        if not withheld:
            batch_id = batch_id_for(adult_index, batch_size)
            adult_index += 1
        characters.append(
            {
                "slug": slug,
                "name": row["name"],
                "trigger": row["trigger"],
                "age_years": row.get("age_years"),
                "age_gate": row.get("age_gate"),
                "lock_status": row.get("lock_status"),
                "appearance_clause": row.get("appearance_clause"),
                "batch_id": batch_id,
                "withheld": withheld,
                "author": {
                    "bust_size_class": phys.get("bust_size_class"),
                    "bust_shape_hang": phys.get("bust_shape_hang"),
                    "breast_status": phys.get("breast_status_reported"),
                    "body_type": phys.get("body_type_reported"),
                    "cup": None,
                    "band": None,
                    "body_clause": (card.get("veil") or {}).get("body_clause"),
                    "bust_shelf_call": (card.get("veil") or {}).get("bust_shelf_call"),
                },
                "veil_target": {
                    "bust_size_class": veil.get("bust_size_class"),
                    "bust_shape_hang": veil.get("bust_shape_hang"),
                    "breast_status": veil.get("breast_status"),
                },
            }
        )
    roster = {
        "schema": "rly.bust_baseline.roster.v1",
        "recipe_id": recipe["recipe_id"],
        "measured": recipe["measured"],
        "counts": {
            "characters": len(characters),
            "adult": sum(1 for c in characters if not c["withheld"]),
            "withheld": sum(1 for c in characters if c["withheld"]),
            "author_cup_present": 0,
            "batches": (adult_index + batch_size - 1) // batch_size,
        },
        "characters": characters,
    }
    write_json(ROSTER_PATH, roster)
    return roster


def fetch_info() -> dict[str, Any]:
    return json.loads(urllib.request.urlopen(f"{ART}/object_info", timeout=30).read().decode())


def convert_workflow() -> dict[str, Any]:
    from workflow_ui_to_api import convert_path

    return convert_path(WORKFLOW, fetch_info())


def post_prompt(prompt: dict[str, Any]) -> dict[str, Any]:
    payload = json.dumps({"prompt": prompt, "client_id": "rly-bust-baseline"}).encode()
    req = urllib.request.Request(
        f"{ART}/prompt",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(body[:2000]) from exc


def wait_prompt(prompt_id: str, timeout: float = 900.0) -> dict[str, Any]:
    t0 = time.time()
    while time.time() - t0 < timeout:
        hist = json.loads(
            urllib.request.urlopen(f"{ART}/history/{prompt_id}", timeout=30).read().decode()
        )
        if prompt_id in hist:
            entry = hist[prompt_id]
            status = entry.get("status") or {}
            if status.get("status_str") == "error":
                raise RuntimeError(json.dumps(status)[:2000])
            if status.get("completed") or entry.get("outputs"):
                return entry
        time.sleep(2)
    raise TimeoutError(prompt_id)


def output_paths(entry: dict[str, Any]) -> list[Path]:
    paths: list[Path] = []
    media = REPO_ROOT.parent / ".121_Studio_Media" / ".01_StudioShoot"
    comfy_out = REPO_ROOT / "ComfyUI-Art" / "output"
    for node_out in (entry.get("outputs") or {}).values():
        for item in node_out.get("images") or []:
            rel = Path(item.get("subfolder") or "") / item["filename"]
            for root in (media, comfy_out):
                candidate = root / rel
                if candidate.is_file():
                    paths.append(candidate)
                    break
            else:
                paths.append(media / rel)
    return paths


def first_valid_plate(name: str) -> str:
    author = SHELF / name / "author"
    if not author.is_dir():
        return "01.jpg"
    try:
        from PIL import Image
    except ImportError:
        Image = None  # type: ignore[assignment]
    for path in sorted(author.iterdir()):
        if path.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
            continue
        if Image is None:
            return path.name
        try:
            with Image.open(path) as image:
                image.verify()
            return path.name
        except Exception:
            continue
    return "01.jpg"


def patch_baseline_prompt(
    prompt: dict[str, Any],
    character: dict[str, Any],
    recipe: dict[str, Any],
    batch_id: str,
) -> dict[str, Any]:
    subject = recipe["subject_template"].format(trigger=character["trigger"])
    for node in prompt.values():
        class_type = node.get("class_type")
        inputs = node.setdefault("inputs", {})
        if class_type == "Chromatic_RLYCharacter":
            inputs["character"] = character["name"]
            inputs["strength"] = recipe["lora_strength"]
            inputs["plate"] = first_valid_plate(character["name"])
        elif class_type == "Chromatic_PromptSlot":
            slot = inputs.get("slot")
            if slot == "subject":
                inputs["text"] = subject
            elif slot == "action":
                inputs["text"] = f"{recipe['action']} {recipe['style']}"
        elif class_type == "KSampler":
            inputs["seed"] = recipe["seed"]
            inputs["steps"] = recipe["steps"]
            inputs["cfg"] = recipe["cfg"]
            inputs["sampler_name"] = recipe["sampler"]
            inputs["scheduler"] = recipe["scheduler"]
        elif class_type == "EmptySD3LatentImage":
            inputs["width"] = recipe["width"]
            inputs["height"] = recipe["height"]
        elif class_type == "SaveImage":
            inputs["filename_prefix"] = f"rly_bust_baseline/{batch_id}/{character['slug']}"
    return prompt


def render_batch(batch_id: str) -> dict[str, Any]:
    recipe = load_json(RECIPE_PATH)
    roster = load_json(ROSTER_PATH)
    members = [c for c in roster["characters"] if c.get("batch_id") == batch_id]
    if len(members) == 0:
        raise SystemExit(f"no characters in {batch_id}")
    base_prompt = convert_workflow()
    stills = []
    batch_path = BATCH_DIR / f"{batch_id}.json"
    for character in members:
        existing_matches = sorted((MEDIA_ROOT / batch_id).glob(f"{character['slug']}_*.png"))
        existing = existing_matches[-1] if existing_matches else None
        if existing is not None and existing.is_file():
            stills.append(
                {
                    "slug": character["slug"],
                    "name": character["name"],
                    "batch_id": batch_id,
                    "recipe_id": recipe["recipe_id"],
                    "prompt_id": None,
                    "still_path": str(existing),
                    "seed": recipe["seed"],
                    "author": character["author"],
                    "baseline_read": {
                        "identity_holds": None,
                        "size_read": None,
                        "hang_read": None,
                        "imf_read": None,
                        "cup_estimate": None,
                        "size_delta": None,
                        "hang_delta": None,
                        "review_status": "unreviewed",
                        "notes": None,
                    },
                }
            )
            print(f"reuse {character['slug']} -> {existing}", flush=True)
            continue
        prompt = patch_baseline_prompt(json.loads(json.dumps(base_prompt)), character, recipe, batch_id)
        queued = post_prompt(prompt)
        if queued.get("error") or queued.get("node_errors"):
            raise RuntimeError(json.dumps(queued)[:2000])
        entry = wait_prompt(queued["prompt_id"])
        paths = output_paths(entry)
        stills.append(
            {
                "slug": character["slug"],
                "name": character["name"],
                "batch_id": batch_id,
                "recipe_id": recipe["recipe_id"],
                "prompt_id": queued["prompt_id"],
                "still_path": str(paths[0]) if paths else None,
                "seed": recipe["seed"],
                "author": character["author"],
                "baseline_read": {
                    "identity_holds": None,
                    "size_read": None,
                    "hang_read": None,
                    "imf_read": None,
                    "cup_estimate": None,
                    "size_delta": None,
                    "hang_delta": None,
                    "review_status": "unreviewed",
                    "notes": None,
                },
            }
        )
        print(f"rendered {character['slug']} -> {stills[-1]['still_path']}", flush=True)
        write_json(
            batch_path,
            {
                "schema": "rly.bust_baseline.batch.v1",
                "batch_id": batch_id,
                "recipe_id": recipe["recipe_id"],
                "shared_action": recipe["action"],
                "shared_style": recipe["style"],
                "stills": stills,
            },
        )
    batch = {
        "schema": "rly.bust_baseline.batch.v1",
        "batch_id": batch_id,
        "recipe_id": recipe["recipe_id"],
        "shared_action": recipe["action"],
        "shared_style": recipe["style"],
        "stills": stills,
    }
    write_json(BATCH_DIR / f"{batch_id}.json", batch)
    return batch


def load_batches() -> list[dict[str, Any]]:
    if not BATCH_DIR.is_dir():
        return []
    return [load_json(path) for path in sorted(BATCH_DIR.glob("batch_*.json"))]


def build_db() -> Path:
    recipe = load_json(RECIPE_PATH)
    roster = load_json(ROSTER_PATH)
    stills = {}
    for batch in load_batches():
        for still in batch.get("stills") or []:
            stills[still["slug"]] = still
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()
    con = sqlite3.connect(DB_PATH)
    try:
        con.executescript(DDL_PATH.read_text(encoding="utf-8"))
        con.execute(
            "INSERT INTO baseline_meta(id, schema_version, recipe_id, character_count, rendered_count) VALUES (1, ?, ?, ?, ?)",
            ("rly.bust_baseline.v1", recipe["recipe_id"], len(roster["characters"]), len(stills)),
        )
        for character in roster["characters"]:
            author = character["author"]
            veil = character["veil_target"]
            con.execute(
                """
                INSERT INTO baseline_character(
                    slug, name, age_years, age_gate, lock_status, batch_id,
                    author_bust_size_class, author_bust_shape_hang, author_breast_status,
                    author_body_type, author_cup, author_band, author_body_clause,
                    veil_bust_size_class, veil_bust_shape_hang
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    character["slug"],
                    character["name"],
                    character.get("age_years"),
                    character.get("age_gate"),
                    character.get("lock_status"),
                    character.get("batch_id"),
                    author.get("bust_size_class"),
                    author.get("bust_shape_hang"),
                    author.get("breast_status"),
                    author.get("body_type"),
                    author.get("cup"),
                    author.get("band"),
                    author.get("body_clause"),
                    veil.get("bust_size_class"),
                    veil.get("bust_shape_hang"),
                ),
            )
        for slug, still in stills.items():
            read = still.get("baseline_read") or {}
            con.execute(
                """
                INSERT INTO baseline_still(
                    slug, batch_id, recipe_id, still_path, seed, identity_holds,
                    baseline_size_read, baseline_hang_read, baseline_imf_read,
                    baseline_cup_estimate, size_delta, hang_delta, review_status, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    slug,
                    still["batch_id"],
                    still["recipe_id"],
                    still.get("still_path"),
                    still["seed"],
                    read.get("identity_holds"),
                    read.get("size_read"),
                    read.get("hang_read"),
                    read.get("imf_read"),
                    read.get("cup_estimate"),
                    read.get("size_delta"),
                    read.get("hang_delta"),
                    read.get("review_status") or "unreviewed",
                    read.get("notes"),
                ),
            )
        con.commit()
    finally:
        con.close()
    return DB_PATH


def validate() -> list[str]:
    errors: list[str] = []
    recipe = load_json(RECIPE_PATH)
    if recipe.get("schema") != "rly.bust_baseline.recipe.v1":
        errors.append("recipe schema mismatch")
    if not ROSTER_PATH.is_file():
        errors.append("roster missing")
        return errors
    roster = load_json(ROSTER_PATH)
    if roster.get("counts", {}).get("characters") != 78:
        errors.append("roster must cover the 78 active adult characters")
    archived = [c["slug"] for c in roster["characters"] if c.get("slug") in WITHHELD]
    if archived:
        errors.append(f"archived under-21 slugs leaked into the live roster: {archived}")
    cups = [c["slug"] for c in roster["characters"] if (c.get("author") or {}).get("cup")]
    if cups:
        errors.append("author cup should stay null until a card actually has one")
    for batch in load_batches():
        if len(batch.get("stills") or []) > recipe["batch_size"]:
            errors.append(f"{batch['batch_id']} exceeds batch size")
        for still in batch.get("stills") or []:
            path = still.get("still_path")
            if path and not Path(path).is_file():
                errors.append(f"missing still {path}")
    return errors


def show_batch(batch_id: str) -> None:
    path = BATCH_DIR / f"{batch_id}.json"
    batch = load_json(path)
    roster = {c["slug"]: c for c in load_json(ROSTER_PATH)["characters"]}
    print(f"{batch_id} {batch['recipe_id']}")
    for still in batch["stills"]:
        author = roster[still["slug"]]["author"]
        read = still.get("baseline_read") or {}
        print(
            f"{still['slug']:12} author={author.get('bust_size_class')}/{author.get('bust_shape_hang')} "
            f"cup={author.get('cup')} read={read.get('size_read')}/{read.get('hang_read')} "
            f"delta={read.get('size_delta')} {read.get('review_status')}"
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("emit-roster", "render", "build-db", "validate", "show"))
    parser.add_argument("--batch", default="batch_01")
    args = parser.parse_args(argv)
    if args.command == "emit-roster":
        roster = emit_roster()
        print(json.dumps(roster["counts"], indent=2))
        return 0
    if args.command == "render":
        render_batch(args.batch)
        return 0
    if args.command == "build-db":
        print(build_db())
        return 0
    if args.command == "show":
        show_batch(args.batch)
        return 0
    errors = validate()
    if errors:
        for item in errors:
            print(item)
        return 1
    print("rly bust baseline: clean")
    return 0


if __name__ == "__main__":
    sys.exit(main())
