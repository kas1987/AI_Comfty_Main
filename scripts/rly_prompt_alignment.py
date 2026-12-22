#!/usr/bin/env python3
"""Emit and validate tracked RLY prompt alignments (ADR 0030).

Stdlib-only. Each live LoRA gets a first-run identity prompt from the author
card. The Veil body target stays a separate intended clause. Repeatable body,
host, and strength stay unlocked until a controlled prompt pass writes them.

Usage:
    python scripts/rly_prompt_alignment.py census
    python scripts/rly_prompt_alignment.py emit
    python scripts/rly_prompt_alignment.py validate
    python scripts/rly_prompt_alignment.py validate --no-workstation
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
RLY_DIR = REPO_ROOT / "docs" / "rly"
PROFILE_DIR = RLY_DIR / "profiles"
SCHEMA_PATH = RLY_DIR / "prompt_alignment.schema.json"
ROSTER_PATH = RLY_DIR / "prompt_alignments.json"
ROSTER_INDEX_PATH = RLY_DIR / "roster_index.json"
SHELF = REPO_ROOT / "Models" / "loras" / "Krea2" / "characters" / "RLY_Thot"
from rly_active_roster import is_archived_folder, is_archived_slug  # noqa: E402
_DEFAULT_MEDIA = (
    REPO_ROOT.parent
    / ".121_Studio_Media"
    / ".01_StudioShoot"
    / "nsfw"
    / "characters"
)
MEDIA_ROOT = Path(os.environ.get("RLY_CHARACTER_MEDIA") or _DEFAULT_MEDIA)
_DEFAULT_BOARDS = REPO_ROOT.parent / ".122_Studio_Lib" / "seeds" / "photoshoot" / "boards"
BOARDS_DIR = Path(os.environ.get("RLY_PHOTOBOARD_DIR") or _DEFAULT_BOARDS)

SCHEMA_CONST = "rly.prompt_alignment.v1"
MEASURED = "2026-12-21"
NOTE = (
    "First-run identity prompts use the author-card trigger, appearance, and "
    "body clause. The Veil large heavy-teardrop body stays intended. Repeatable "
    "body, host, and LoRA strength stay unlocked until a controlled prompt pass."
)
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
AGE_UNDER_21 = 21


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _dump_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _nonempty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _optional_text(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    return text or None


def _join_prompt(appearance: str, body: str | None) -> str:
    if body:
        return f"{appearance}. {body}"
    return appearance


def _age_gate(age_years: Any) -> str:
    if not isinstance(age_years, int):
        return "unknown"
    if age_years < AGE_UNDER_21:
        return "under_21"
    return "adult"


def _count_stills(slug: str) -> tuple[int, int]:
    media_dir = MEDIA_ROOT / slug
    studio = 0
    examples = 0
    if not media_dir.is_dir():
        return 0, 0
    for item in media_dir.rglob("*"):
        if not item.is_file() or item.suffix.lower() not in IMAGE_SUFFIXES:
            continue
        if "examples" in item.parts:
            examples += 1
        else:
            studio += 1
    return studio, examples


def _run_status(studio: int, examples: int) -> str:
    if studio:
        return "studio_ran"
    if examples:
        return "examples_only"
    return "never_ran"


def _studio_first_run(age_gate: str, appearance_status: str, run_status: str) -> str:
    if age_gate == "under_21":
        return "withheld_under_21"
    if run_status == "studio_ran":
        return "already_ran"
    if appearance_status == "trigger_only":
        return "trigger_only"
    return "ready"


def _lora_files(folder: Path) -> list[Path]:
    return sorted(path for path in folder.glob("*.safetensors") if path.is_file())


def _board_conflicts(slug: str, appearance: str, identity_body: str | None) -> list[dict[str, str]]:
    path = BOARDS_DIR / f"{slug}.json"
    if not path.is_file():
        return []
    try:
        board = _load_json(path)
    except (OSError, json.JSONDecodeError):
        return []
    if not isinstance(board, dict):
        return []
    conflicts: list[dict[str, str]] = []
    board_appearance = board.get("appearance")
    if isinstance(board_appearance, dict):
        for field in ("eyes", "hair", "face", "skin"):
            other = _optional_text(board_appearance.get(field))
            if other and other.lower() not in appearance.lower():
                conflicts.append(
                    {
                        "source": str(path),
                        "field": field,
                        "lock_value": appearance,
                        "other_value": other,
                    }
                )
    board_body = _optional_text(board.get("body"))
    if board_body and identity_body and board_body != identity_body:
        conflicts.append(
            {
                "source": str(path),
                "field": "body",
                "lock_value": identity_body,
                "other_value": board_body,
            }
        )
    lora = board.get("lora")
    if isinstance(lora, dict) and lora.get("strength_model") is not None:
        conflicts.append(
            {
                "source": str(path),
                "field": "lora_strength",
                "lock_value": "unlocked",
                "other_value": str(lora.get("strength_model")),
            }
        )
    return conflicts


def build_character_row(
    folder: Path,
    profile: dict[str, Any],
    lock_status: str,
    *,
    measure_media: bool,
) -> dict[str, Any]:
    card = _load_json(folder / "character.json")
    if not isinstance(card, dict):
        raise ValueError(f"{folder.name} character.json is not an object")
    slug = str(card.get("slug") or profile.get("slug") or folder.name.lower())
    trigger = str(card.get("trigger") or "")
    veil = card.get("veil") if isinstance(card.get("veil"), dict) else {}
    civitai = card.get("civitai") if isinstance(card.get("civitai"), dict) else {}
    trained = [str(word) for word in (civitai.get("trained_words") or []) if _nonempty_str(word)]
    helper_words = [word for word in trained if word != trigger]
    appearance = _optional_text((profile.get("prompt_clauses") or {}).get("appearance"))
    veil_body = _optional_text((profile.get("prompt_clauses") or {}).get("body"))
    identity_body = _optional_text(veil.get("body_clause"))
    if not appearance:
        appearance = f"trigger {trigger}"
    if not veil_body:
        raise ValueError(f"{slug}: profile prompt_clauses.body is missing")
    appearance_status = "trigger_only" if appearance == f"trigger {trigger}" else "author_card"
    lora_name = str(card.get("lora") or "")
    lora_relpath = f"Krea2\\characters\\RLY_Thot\\{folder.name}\\{lora_name}"
    disk_loras = _lora_files(folder)
    alternate_loras = [
        f"Krea2\\characters\\RLY_Thot\\{folder.name}\\{path.name}"
        for path in disk_loras
        if path.name != lora_name
    ]
    studio, examples = _count_stills(slug) if measure_media else (0, 0)
    run_status = _run_status(studio, examples) if measure_media else "never_ran"
    age_years = (profile.get("vitals") or {}).get("age_years")
    if not isinstance(age_years, int):
        age_years = None
    age_gate = _age_gate(age_years)
    conflicts: list[dict[str, str]] = []
    filename_triggers = []
    for path in disk_loras:
        stem = path.stem
        if "-trigger-" in stem:
            filename_triggers.append(stem.split("-trigger-")[-1])
        elif stem.endswith(trigger):
            filename_triggers.append(trigger)
    if filename_triggers and trigger not in filename_triggers and not any(
        trigger in path.stem for path in disk_loras
    ):
        conflicts.append(
            {
                "source": disk_loras[0].name if disk_loras else lora_name,
                "field": "trigger",
                "lock_value": trigger,
                "other_value": filename_triggers[0] if filename_triggers else disk_loras[0].name,
            }
        )
    elif any(trigger not in path.stem for path in disk_loras):
        conflicts.append(
            {
                "source": next(path.name for path in disk_loras if trigger not in path.stem),
                "field": "trigger",
                "lock_value": trigger,
                "other_value": next(path.name for path in disk_loras if trigger not in path.stem),
            }
        )
    if identity_body and identity_body != veil_body:
        conflicts.append(
            {
                "source": "docs/rly/profiles/{slug}_profile.json#prompt_clauses.body".replace(
                    "{slug}", slug
                ),
                "field": "body",
                "lock_value": identity_body,
                "other_value": veil_body,
            }
        )
    if appearance_status == "trigger_only":
        conflicts.append(
            {
                "source": f"Models\\loras\\Krea2\\characters\\RLY_Thot\\{folder.name}\\character.json",
                "field": "appearance",
                "lock_value": appearance,
                "other_value": "no author appearance clause",
            }
        )
    for alt in alternate_loras:
        conflicts.append(
            {
                "source": alt,
                "field": "lora",
                "lock_value": lora_relpath,
                "other_value": alt,
            }
        )
    conflicts.extend(_board_conflicts(slug, appearance, identity_body))
    generated = (profile.get("prompt_body") or {}).get("generated_consensus") is not None
    return {
        "slug": slug,
        "name": str(card.get("name") or profile.get("name") or folder.name),
        "trigger": trigger,
        "helper_words": helper_words,
        "lora_relpath": lora_relpath,
        "alternate_loras": alternate_loras,
        "lock_status": lock_status,
        "age_years": age_years,
        "age_gate": age_gate,
        "appearance_status": appearance_status,
        "appearance_clause": appearance,
        "identity_body_clause": identity_body,
        "veil_body_clause": veil_body,
        "first_run_prompt": _join_prompt(appearance, identity_body),
        "veil_prompt": _join_prompt(appearance, veil_body),
        "run_status": run_status,
        "studio_stills": studio,
        "example_stills": examples,
        "generated_consensus": generated,
        "repeatable_status": "unlocked",
        "host": None,
        "lora_strength": None,
        "clip_strength": None,
        "studio_first_run": _studio_first_run(age_gate, appearance_status, run_status),
        "conflicts": conflicts,
    }


def _lock_status_map() -> dict[str, str]:
    roster = _load_json(ROSTER_INDEX_PATH)
    ready = {str(slug): "ready" for slug in roster.get("ready") or []}
    blocked = {str(row["slug"]): "blocked" for row in roster.get("blocked") or []}
    ready.update(blocked)
    return ready


def build_roster(*, measure_media: bool = True) -> dict[str, Any]:
    lock_status = _lock_status_map()
    rows: list[dict[str, Any]] = []
    for folder in sorted(path for path in SHELF.iterdir() if path.is_dir()):
        if is_archived_folder(folder.name):
            continue
        card_path = folder / "character.json"
        if not card_path.is_file():
            continue
        card = _load_json(card_path)
        slug = str(card.get("slug") or folder.name.lower())
        if is_archived_slug(slug):
            continue
        profile_path = PROFILE_DIR / f"{slug}_profile.json"
        profile = _load_json(profile_path)
        rows.append(
            build_character_row(
                folder,
                profile,
                lock_status.get(slug, "blocked"),
                measure_media=measure_media,
            )
        )
    rows.sort(key=lambda row: row["slug"])
    counts = {
        "characters": len(rows),
        "never_ran": sum(1 for row in rows if row["run_status"] == "never_ran"),
        "examples_only": sum(1 for row in rows if row["run_status"] == "examples_only"),
        "studio_ran": sum(1 for row in rows if row["run_status"] == "studio_ran"),
        "trigger_only": sum(1 for row in rows if row["appearance_status"] == "trigger_only"),
        "under_21": sum(1 for row in rows if row["age_gate"] == "under_21"),
        "identity_vs_veil_body": sum(
            1
            for row in rows
            if row["identity_body_clause"] and row["identity_body_clause"] != row["veil_body_clause"]
        ),
    }
    return {
        "schema": SCHEMA_CONST,
        "measured": MEASURED,
        "note": NOTE,
        "counts": counts,
        "characters": rows,
    }


def validate_roster(
    payload: dict[str, Any],
    *,
    workstation: bool = True,
    rly_dir: Path | None = None,
) -> list[str]:
    errors: list[str] = []
    root = Path(rly_dir).resolve() if rly_dir is not None else RLY_DIR
    profile_dir = root / "profiles"
    if payload.get("schema") != SCHEMA_CONST:
        errors.append(f"schema must be {SCHEMA_CONST}")
    characters = payload.get("characters")
    if not isinstance(characters, list) or not characters:
        errors.append("characters must be a non-empty array")
        return errors
    slugs: list[str] = []
    profile_slugs = sorted(path.name[: -len("_profile.json")] for path in profile_dir.glob("*_profile.json"))
    for index, row in enumerate(characters):
        prefix = f"characters[{index}]"
        if not isinstance(row, dict):
            errors.append(f"{prefix} must be an object")
            continue
        slug = row.get("slug")
        if not _nonempty_str(slug):
            errors.append(f"{prefix}.slug must be a non-empty string")
            continue
        slugs.append(str(slug))
        trigger = row.get("trigger")
        appearance = row.get("appearance_clause")
        if not _nonempty_str(trigger):
            errors.append(f"{slug}: trigger must be a non-empty string")
        if not _nonempty_str(appearance):
            errors.append(f"{slug}: appearance_clause must be a non-empty string")
        elif _nonempty_str(trigger) and trigger not in appearance:
            errors.append(f"{slug}: appearance_clause must contain trigger {trigger}")
        if row.get("repeatable_status") != "unlocked":
            errors.append(f"{slug}: repeatable_status must stay unlocked")
        for key in ("host", "lora_strength", "clip_strength"):
            if row.get(key) is not None:
                errors.append(f"{slug}: {key} must stay null until a graded pass")
        identity_body = row.get("identity_body_clause")
        veil_body = row.get("veil_body_clause")
        expected_first = _join_prompt(str(appearance), identity_body if isinstance(identity_body, str) else None)
        expected_veil = _join_prompt(str(appearance), str(veil_body) if veil_body else None)
        if row.get("first_run_prompt") != expected_first:
            errors.append(f"{slug}: first_run_prompt must use the identity body clause")
        if row.get("veil_prompt") != expected_veil:
            errors.append(f"{slug}: veil_prompt must use the Veil body clause")
        if row.get("appearance_status") == "trigger_only" and appearance != f"trigger {trigger}":
            errors.append(f"{slug}: trigger_only appearance must stay trigger-only")
        if row.get("appearance_status") == "author_card" and appearance == f"trigger {trigger}":
            errors.append(f"{slug}: author_card appearance must not collapse to trigger-only")
        age_gate = row.get("age_gate")
        if age_gate == "under_21" and row.get("studio_first_run") != "withheld_under_21":
            errors.append(f"{slug}: under-21 studio first run must stay withheld")
        if age_gate != "under_21" and row.get("studio_first_run") == "withheld_under_21":
            errors.append(f"{slug}: adult studio first run must not be withheld")
        lora_relpath = row.get("lora_relpath")
        if not _nonempty_str(lora_relpath) or "\\\\" in str(lora_relpath) or "/" in str(lora_relpath):
            errors.append(f"{slug}: lora_relpath must use single backslashes")
        profile_path = profile_dir / f"{slug}_profile.json"
        if profile_path.is_file():
            profile = _load_json(profile_path)
            if profile.get("trigger") != trigger:
                errors.append(f"{slug}: trigger must match the hub profile")
            clauses = profile.get("prompt_clauses") or {}
            if clauses.get("appearance") != appearance:
                errors.append(f"{slug}: appearance_clause must match the hub profile")
            if clauses.get("body") != veil_body:
                errors.append(f"{slug}: veil_body_clause must match the hub profile")
            repeatable = ((profile.get("prompt_body") or {}).get("repeatable") or {}).get("status")
            if repeatable != "unlocked":
                errors.append(f"{slug}: profile repeatable status must stay unlocked")
        if workstation:
            folder = None
            if SHELF.is_dir():
                for candidate in SHELF.iterdir():
                    card_path = candidate / "character.json"
                    if not card_path.is_file():
                        continue
                    card = _load_json(card_path)
                    if card.get("slug") == slug:
                        folder = candidate
                        break
            if folder is None:
                errors.append(f"{slug}: live card folder missing")
            else:
                card = _load_json(folder / "character.json")
                if card.get("trigger") != trigger:
                    errors.append(f"{slug}: trigger must match the live card")
                veil = card.get("veil") if isinstance(card.get("veil"), dict) else {}
                card_body = _optional_text(veil.get("body_clause"))
                if card_body != identity_body:
                    errors.append(f"{slug}: identity_body_clause must match the author card")
                lora_name = str(card.get("lora") or "")
                expected_rel = f"Krea2\\characters\\RLY_Thot\\{folder.name}\\{lora_name}"
                if lora_relpath != expected_rel:
                    errors.append(f"{slug}: lora_relpath must match the live card")
                disk = folder / lora_name
                if lora_name and not disk.is_file():
                    errors.append(f"{slug}: live LoRA file missing: {lora_name}")
    if len(slugs) != len(set(slugs)):
        errors.append("duplicate slug in characters")
    if slugs != sorted(slugs):
        errors.append("characters must be sorted by slug")
    missing = [slug for slug in profile_slugs if slug not in slugs]
    extra = [slug for slug in slugs if slug not in profile_slugs]
    if missing:
        errors.append("missing profile slug(s): " + ", ".join(missing))
    if extra:
        errors.append("unknown slug(s): " + ", ".join(extra))
    counts = payload.get("counts")
    if isinstance(counts, dict):
        expected_counts = {
            "characters": len(characters),
            "never_ran": sum(1 for row in characters if isinstance(row, dict) and row.get("run_status") == "never_ran"),
            "examples_only": sum(
                1 for row in characters if isinstance(row, dict) and row.get("run_status") == "examples_only"
            ),
            "studio_ran": sum(1 for row in characters if isinstance(row, dict) and row.get("run_status") == "studio_ran"),
            "trigger_only": sum(
                1 for row in characters if isinstance(row, dict) and row.get("appearance_status") == "trigger_only"
            ),
            "under_21": sum(1 for row in characters if isinstance(row, dict) and row.get("age_gate") == "under_21"),
            "identity_vs_veil_body": sum(
                1
                for row in characters
                if isinstance(row, dict)
                and row.get("identity_body_clause")
                and row.get("identity_body_clause") != row.get("veil_body_clause")
            ),
        }
        for key, value in expected_counts.items():
            if counts.get(key) != value:
                errors.append(f"counts.{key} is {counts.get(key)!r}, expected {value}")
    else:
        errors.append("counts must be an object")
    return errors


def census() -> dict[str, Any]:
    roster = build_roster(measure_media=True)
    counts = roster["counts"]
    print(
        "RLY prompt alignment census: "
        f"{counts['characters']} cards, "
        f"{counts['never_ran']} never ran, "
        f"{counts['examples_only']} examples only, "
        f"{counts['studio_ran']} studio ran, "
        f"{counts['trigger_only']} trigger-only, "
        f"{counts['under_21']} under 21, "
        f"{counts['identity_vs_veil_body']} identity/Veil body splits"
    )
    for row in roster["characters"]:
        print(
            f"{row['slug']:12} {row['run_status']:13} {row['studio_first_run']:18} "
            f"trig={row['trigger']} app={row['appearance_status']} "
            f"lock={row['lock_status']}"
        )
    return roster


def emit() -> dict[str, Any]:
    roster = build_roster(measure_media=True)
    errors = validate_roster(roster, workstation=True)
    if errors:
        raise ValueError("emit produced an invalid roster:\n  " + "\n  ".join(errors))
    _dump_json(ROSTER_PATH, roster)
    return roster


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("census", help="print live prompt-alignment census")
    sub.add_parser("emit", help="write docs/rly/prompt_alignments.json from live cards")
    validate_p = sub.add_parser("validate", help="validate the tracked prompt-alignment roster")
    validate_p.add_argument(
        "--no-workstation",
        action="store_true",
        help="skip live card and LoRA checks",
    )
    args = parser.parse_args(argv)

    if args.command == "census":
        census()
        return 0
    if args.command == "emit":
        try:
            roster = emit()
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            print(f"REJECT: {exc}")
            return 1
        counts = roster["counts"]
        print(f"wrote {ROSTER_PATH} ({counts['characters']} characters)")
        return 0

    try:
        payload = _load_json(ROSTER_PATH)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"REJECT: unable to load roster: {exc}")
        return 1
    if not isinstance(payload, dict):
        print("REJECT: roster must be a JSON object")
        return 1
    errors = validate_roster(payload, workstation=not args.no_workstation)
    if errors:
        print(f"REJECT: {ROSTER_PATH}")
        for error in errors:
            print(f"  {error}")
        return 1
    print(f"OK: {ROSTER_PATH} ({len(payload.get('characters') or [])} characters)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
