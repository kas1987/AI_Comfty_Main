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
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

RLY_DIR = REPO_ROOT / "docs" / "rly"
BASE_DIR = RLY_DIR / "bust_baseline"
RECIPE_PATH = BASE_DIR / "recipe.json"
ROSTER_PATH = BASE_DIR / "roster.json"
BATCH_DIR = BASE_DIR / "batches"
DDL_PATH = RLY_DIR / "schema" / "rly_bust_baseline_v1.sql"
DB_PATH = REPO_ROOT / ".80_DBs" / "rly_bust_baseline" / "rly_bust_baseline.db"
_DB_PATH_AT_IMPORT = DB_PATH
SHELF = REPO_ROOT / "Models" / "loras" / "Krea2" / "characters" / "RLY_Thot"
MEDIA_ROOT = REPO_ROOT.parent / ".121_Studio_Media" / ".01_StudioShoot" / "rly_bust_baseline"
import rly_bust_render_kernel as render_kernel  # noqa: E402
import rly_cast_paths as cast_paths  # noqa: E402

_ALIGN_PATH_AT_IMPORT = cast_paths.prompt_alignments_path()
_PROFILE_DIR_AT_IMPORT = cast_paths.profiles_dir()
_WITHHELD_AT_IMPORT = set(cast_paths.archived_under_21_slugs())
ALIGN_PATH = _ALIGN_PATH_AT_IMPORT
PROFILE_DIR = _PROFILE_DIR_AT_IMPORT
WITHHELD = _WITHHELD_AT_IMPORT


def align_path() -> Path:
    """Resolve prompt alignments at call time, honoring ALIGN_PATH patches."""
    if ALIGN_PATH is not _ALIGN_PATH_AT_IMPORT:
        return Path(ALIGN_PATH)
    return cast_paths.prompt_alignments_path()


def profile_dir() -> Path:
    """Resolve the profiles directory at call time, honoring PROFILE_DIR patches."""
    if PROFILE_DIR is not _PROFILE_DIR_AT_IMPORT:
        return Path(PROFILE_DIR)
    return cast_paths.profiles_dir()


def withheld_slugs() -> set[str]:
    """Resolve withheld under-21 slugs at call time, honoring WITHHELD patches."""
    if WITHHELD is not _WITHHELD_AT_IMPORT:
        return set(WITHHELD)
    return set(cast_paths.archived_under_21_slugs())


def veil_bust_baseline_db_path() -> Path | None:
    """Phase 4 Veil DB location, or None when ``VEIL_RLY_ROOT`` is unset.

    Today's writer does not follow this path automatically. Callers that want
    the split-root projection pass ``--db-path`` or this helper's result.
    """
    root = cast_paths.veil_rly_root()
    if root is None:
        return None
    return root / "dbs" / "rly_bust_baseline" / "rly_bust_baseline.db"


def resolve_db_path(db_path: Path | str | None = None) -> Path:
    """Return the bust-baseline SQLite path.

    An explicit ``db_path`` / ``--db-path`` wins. Otherwise the writer stays
    on this hub's ``.80_DBs/rly_bust_baseline/rly_bust_baseline.db`` even when
    ``VEIL_RLY_ROOT`` is set, so dual-read sessions cannot surprise-write the
    Veil tree. Tests may patch ``DB_PATH``.
    """
    if db_path is not None:
        text = str(db_path).strip()
        if text:
            return Path(text)
    if DB_PATH is not _DB_PATH_AT_IMPORT:
        return Path(DB_PATH)
    return _DB_PATH_AT_IMPORT


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def author_card(name: str) -> dict[str, Any]:
    path = SHELF / name / "character.json"
    return load_json(path)


def profile_for(slug: str) -> dict[str, Any]:
    return load_json(profile_dir() / f"{slug}_profile.json")


def batch_id_for(index: int, batch_size: int) -> str:
    return f"batch_{index // batch_size + 1:02d}"


def emit_roster() -> dict[str, Any]:
    recipe = load_json(RECIPE_PATH)
    align = load_json(align_path())
    withheld_set = withheld_slugs()
    batch_size = int(recipe["batch_size"])
    characters = []
    adult_index = 0
    for row in align["characters"]:
        slug = row["slug"]
        card = author_card(row["name"])
        phys = ((card.get("physical") or {}).get("appearance") or {})
        profile = profile_for(slug)
        veil = ((profile.get("prompt_body") or {}).get("veil_target") or {})
        withheld = slug in withheld_set or row.get("age_gate") != "adult"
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


def render_batch(batch_id: str) -> dict[str, Any]:
    recipe = load_json(RECIPE_PATH)
    roster = load_json(ROSTER_PATH)
    members = [c for c in roster["characters"] if c.get("batch_id") == batch_id]
    if len(members) == 0:
        raise SystemExit(f"no characters in {batch_id}")
    render_kernel.check_comfy_idle()
    stills = []
    batch_path = BATCH_DIR / f"{batch_id}.json"
    for character in members:
        slug = character["slug"]
        result = render_kernel.render_still(
            name=character["name"],
            subject=recipe["subject_template"].format(trigger=character["trigger"]),
            action=f"{recipe['action']} {recipe['style']}",
            filename_prefix=f"rly_bust_baseline/{batch_id}/{slug}",
            recipe=recipe,
            reuse_dir=MEDIA_ROOT / batch_id,
            reuse_stem=slug,
            client_id="rly-bust-baseline",
        )
        stills.append(
            {
                "slug": character["slug"],
                "name": character["name"],
                "batch_id": batch_id,
                "recipe_id": recipe["recipe_id"],
                "prompt_id": result.prompt_id,
                "still_path": str(result.path),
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
        if result.reused:
            print(f"reuse {slug} -> {result.path}", flush=True)
            continue
        print(f"rendered {slug} -> {result.path}", flush=True)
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


def build_db(db_path: Path | str | None = None) -> Path:
    recipe = load_json(RECIPE_PATH)
    roster = load_json(ROSTER_PATH)
    stills = {}
    for batch in load_batches():
        for still in batch.get("stills") or []:
            stills[still["slug"]] = still
    target = resolve_db_path(db_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        target.unlink()
    con = sqlite3.connect(target)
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
    return target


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
    archived = [c["slug"] for c in roster["characters"] if c.get("slug") in withheld_slugs()]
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
    parser.add_argument(
        "--db-path",
        default=None,
        help=(
            "SQLite projection path. Defaults to "
            ".80_DBs/rly_bust_baseline/rly_bust_baseline.db. "
            "Phase 4 can point this at <VEIL_RLY_ROOT>/dbs/rly_bust_baseline/"
            "rly_bust_baseline.db without changing today's writer."
        ),
    )
    args = parser.parse_args(argv)
    if args.command == "emit-roster":
        roster = emit_roster()
        print(json.dumps(roster["counts"], indent=2))
        return 0
    if args.command == "render":
        render_batch(args.batch)
        return 0
    if args.command == "build-db":
        print(build_db(args.db_path))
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
