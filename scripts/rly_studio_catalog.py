#!/usr/bin/env python3
"""Read-only studio catalog: workflows, character LoRAs, and Ref_Media challenges.

Joins three operator surfaces that currently live apart:

* live ComfyUI-Art workflow lanes
* adult RLY character LoRAs from ``docs/rly/prompt_alignments.json``
* ``D:\\.116_Ref_Media`` catalog plates, prompt fragments, and pose/depth maps

The Ref_Media database is opened ``?mode=ro``. This script never writes that
tree, never queues ComfyUI, and never opens plate pixels.

Usage:
    python scripts/rly_studio_catalog.py census
    python scripts/rly_studio_catalog.py challenges --act body_only --body-view clothed
    python scripts/rly_studio_catalog.py emit-plan --slug aspen --challenge ID --out PLAN.json
    python scripts/rly_studio_catalog.py emit-plan --slug aspen --challenge ID --include-partner --out PLAN.json
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import rly_cast_paths as cast_paths  # noqa: E402

ALIGNMENTS_REL = Path("docs") / "rly" / "prompt_alignments.json"
WORKFLOWS_REL = Path("ComfyUI-Art") / "user" / "default" / "workflows"
SHELF_REL = Path("Models") / "loras" / "Krea2" / "characters" / "RLY_Thot"
DEFAULT_HOST = r"Krea-2\NSFW\INT\CyberRealistic_Krea2_V4.0_int8_convrot.safetensors"
DEFAULT_REALISM = r"Krea2\style\realism\realism_engine_krea2_v3.1.safetensors"
DEFAULT_RES_ARM = "R0_1mp"
DEFAULT_SAMPLER_ARM = "S2_christine_2stage"
FENCED_PROFILES = frozenset({"georgia_metart", "ines_cudna", "eliza_ibarra"})
SKIP_WORKFLOW_NAMES = frozenset({".index.json", "RANGES.json"})
HEADROOM = (
    "Generous empty headroom above the crown of her head, complete head and "
    "shoulders visible, clean portrait framing."
)
PARTNER_RE = re.compile(r"\b1boy\b", re.IGNORECASE)
GIRL_RE = re.compile(r"\b1girl\b,?\s*", re.IGNORECASE)


class CatalogError(ValueError):
    """Raised when a catalog query cannot be answered safely."""


def ref_media_root(explicit: Path | None = None) -> Path:
    if explicit is not None:
        return explicit
    env = os.environ.get("REFERENCE_LIBRARY_ROOT")
    if env:
        return Path(env)
    return REPO_ROOT.parent / ".116_Ref_Media"


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _alignments_file(root: Path) -> Path:
    if Path(root).resolve() == REPO_ROOT.resolve():
        return cast_paths.prompt_alignments_path()
    return Path(root) / ALIGNMENTS_REL


def load_alignments(root: Path = REPO_ROOT) -> list[dict[str, Any]]:
    payload = _load_json(_alignments_file(root))
    rows = payload.get("characters")
    if not isinstance(rows, list):
        raise CatalogError("prompt_alignments.json is missing a characters list")
    return [row for row in rows if isinstance(row, dict)]


def _author_txt_count(slug: str, folder: Path) -> int:
    result = cast_paths.resolve_author_dir_result(slug, folder, warn=False)
    if result.status == "rejected":
        raise cast_paths.CastPathError(
            result.reason
            or f"vault author directory for {slug!r} failed containment"
        )
    if result.status == "missing":
        return 0
    if result.author_dir is None or result.containment_root is None:
        raise cast_paths.CastPathError(
            f"author directory resolution for {slug!r} is incomplete"
        )
    # vault_hit (including an empty slug dir) never merges shelf files.
    author_dir = result.author_dir
    containment_root = result.containment_root
    try:
        containment = Path(containment_root).resolve()
        entries = list(author_dir.glob("*.txt"))
    except OSError:
        return 0
    count = 0
    for path in entries:
        try:
            if path.is_file() and path.resolve().is_relative_to(containment):
                count += 1
        except OSError:
            continue
    return count


def adult_characters(root: Path = REPO_ROOT) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    shelf = root / SHELF_REL
    for row in load_alignments(root):
        slug = row.get("slug")
        if not isinstance(slug, str) or not slug:
            continue
        if row.get("age_gate") != "adult":
            continue
        age = row.get("age_years")
        if type(age) is not int or age < 21:
            continue
        rel = row.get("lora_relpath")
        lora_path = (root / "Models" / "loras" / Path(str(rel).replace("\\", "/"))) if rel else None
        folder = shelf / str(row.get("name") or slug.title())
        out.append(
            {
                "slug": slug,
                "name": row.get("name"),
                "trigger": row.get("trigger"),
                "helper_words": list(row.get("helper_words") or []),
                "lora_relpath": rel,
                "lora_on_disk": bool(lora_path and lora_path.is_file()),
                "lock_status": row.get("lock_status"),
                "run_status": row.get("run_status"),
                "age_years": age,
                "author_txt": _author_txt_count(slug, folder),
            }
        )
    return out


def list_workflows(root: Path = REPO_ROOT) -> list[dict[str, Any]]:
    base = root / WORKFLOWS_REL
    if not base.is_dir():
        return []
    rows: list[dict[str, Any]] = []
    for path in sorted(base.rglob("*.json")):
        if path.name in SKIP_WORKFLOW_NAMES:
            continue
        rel = path.relative_to(base).as_posix()
        lane = rel.split("/", 1)[0]
        rows.append(
            {
                "rel": rel,
                "lane": lane,
                "name": path.stem,
                "reflib": "RefLib" in path.name or "ref_lib" in path.name.lower(),
                "rly": "RLY" in path.parts or path.name.startswith("RLY_"),
            }
        )
    return rows


def _connect_ro(db_path: Path) -> sqlite3.Connection:
    if not db_path.is_file():
        raise CatalogError(f"reference library is missing: {db_path}")
    con = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def load_catalog_plates(media_root: Path) -> list[dict[str, Any]]:
    db_path = media_root / "reference_library.db"
    con = _connect_ro(db_path)
    try:
        rows = list(
            con.execute(
                """
                SELECT id, canonical_slug, act_group, visual_act, body_view, framing,
                       expression, setting, styling, plate_file, pose_file, depth_file,
                       source_profile, prompt_fragment
                FROM plates
                ORDER BY act_group, id
                """
            )
        )
    finally:
        con.close()
    plates: list[dict[str, Any]] = []
    for row in rows:
        profile = str(row["source_profile"] or "")
        prompt = str(row["prompt_fragment"] or "")
        plates.append(
            {
                "id": row["id"],
                "slug": row["canonical_slug"],
                "act_group": row["act_group"],
                "visual_act": row["visual_act"],
                "body_view": row["body_view"],
                "framing": row["framing"],
                "expression": row["expression"],
                "setting": row["setting"],
                "styling": row["styling"],
                "plate_file": row["plate_file"],
                "pose_file": row["pose_file"],
                "depth_file": row["depth_file"],
                "source_profile": profile,
                "prompt_fragment": prompt,
                "fenced": profile in FENCED_PROFILES,
                "partner": bool(PARTNER_RE.search(prompt)),
                "pose_on_disk": bool(row["pose_file"] and (media_root / row["pose_file"]).is_file()),
                "depth_on_disk": bool(
                    row["depth_file"] and (media_root / row["depth_file"]).is_file()
                ),
            }
        )
    return plates


def media_census(media_root: Path) -> dict[str, Any]:
    db_path = media_root / "reference_library.db"
    if not db_path.is_file():
        return {"available": False, "root": str(media_root)}
    con = _connect_ro(db_path)
    try:
        counts = {
            name: con.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
            for name in ("plates", "shoots", "shoot_plates", "plate_depth_tags")
        }
        acts = {
            row[0]: row[1]
            for row in con.execute(
                "SELECT act_group, COUNT(*) FROM plates GROUP BY 1 ORDER BY 1"
            )
        }
    finally:
        con.close()
    plates = load_catalog_plates(media_root)
    return {
        "available": True,
        "root": str(media_root),
        "counts": counts,
        "acts": acts,
        "prompt_fragments": sum(1 for p in plates if p["prompt_fragment"]),
        "fenced_plates": sum(1 for p in plates if p["fenced"]),
        "partner_plates": sum(1 for p in plates if p["partner"]),
        "maps_ready": sum(1 for p in plates if p["pose_on_disk"] and p["depth_on_disk"]),
    }


def census(root: Path = REPO_ROOT, media_root: Path | None = None) -> dict[str, Any]:
    media = ref_media_root(media_root)
    workflows = list_workflows(root)
    characters = adult_characters(root)
    return {
        "schema": "rly.studio_catalog.v1",
        "workflows": {
            "available": (root / WORKFLOWS_REL).is_dir(),
            "count": len(workflows),
            "reflib": sum(1 for row in workflows if row["reflib"]),
            "rly": sum(1 for row in workflows if row["rly"]),
            "lanes": _count_by(workflows, "lane"),
        },
        "characters": {
            "count": len(characters),
            "lora_on_disk": sum(1 for row in characters if row["lora_on_disk"]),
            "lock_ready": sum(1 for row in characters if row["lock_status"] == "ready"),
            "author_txt": sum(row["author_txt"] for row in characters),
        },
        "ref_media": media_census(media),
    }


def _count_by(rows: Sequence[Mapping[str, Any]], key: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for row in rows:
        value = str(row.get(key) or "")
        counts[value] = counts.get(value, 0) + 1
    return dict(sorted(counts.items()))


def filter_challenges(
    plates: Iterable[Mapping[str, Any]],
    *,
    act: str | None = None,
    body_view: str | None = None,
    include_fenced: bool = False,
    include_partner: bool = False,
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for plate in plates:
        if act and plate.get("act_group") != act:
            continue
        if body_view and plate.get("body_view") != body_view:
            continue
        if plate.get("fenced") and not include_fenced:
            continue
        if plate.get("partner") and not include_partner:
            continue
        if not plate.get("prompt_fragment"):
            continue
        out.append(dict(plate))
    return out


def character_by_slug(slug: str, root: Path = REPO_ROOT) -> dict[str, Any]:
    for row in adult_characters(root):
        if row["slug"] == slug:
            return row
    raise CatalogError(f"slug is not on the adult character roster: {slug}")


def _strip_performer_name(text: str, profile: str) -> str:
    cleaned = text
    names = []
    spaced = profile.replace("_", " ").strip()
    if spaced:
        names.append(spaced)
    raw = profile.strip()
    if raw and raw.lower() not in {name.lower() for name in names}:
        names.append(raw)
    for name in names:
        cleaned = re.sub(rf"\b{re.escape(name)}\b", " ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*,\s*,+", ", ", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned)
    return cleaned.strip(" ,")


def rewrite_challenge_prompt(character: Mapping[str, Any], plate: Mapping[str, Any]) -> str:
    fragment = str(plate.get("prompt_fragment") or "").strip()
    profile = str(plate.get("source_profile") or "").strip()
    cleaned = _strip_performer_name(fragment, profile)
    cleaned = GIRL_RE.sub("", cleaned).strip(" ,")
    clauses = [part.strip() for part in cleaned.split(",") if part.strip()]
    scene = ", ".join(clauses) if clauses else "natural pose"
    trigger = str(character.get("trigger") or "")
    helpers = [str(w) for w in character.get("helper_words") or [] if str(w).strip()]
    helper_clause = f", {', '.join(helpers)}" if helpers else ""
    framing = str(plate.get("framing") or "portrait").replace("_", " ")
    return (
        f"Candid natural-light photograph of a young woman ({trigger}){helper_clause}. "
        f"The challenge is {scene}, framed as a {framing} shot with natural skin texture. "
        f"{HEADROOM}"
    )


def emit_plan(
    *,
    slug: str,
    challenge_ids: Sequence[str],
    root: Path = REPO_ROOT,
    media_root: Path | None = None,
    host: str = DEFAULT_HOST,
    seed: int = 104200,
    realism: bool = True,
    include_partner: bool = False,
) -> dict[str, Any]:
    character = character_by_slug(slug, root)
    if not character.get("lora_relpath") or not character.get("lora_on_disk"):
        raise CatalogError(f"character LoRA is missing on disk for {slug}")
    plates = {row["id"]: row for row in load_catalog_plates(ref_media_root(media_root))}
    cells: list[dict[str, Any]] = []
    for index, challenge_id in enumerate(challenge_ids):
        plate = plates.get(challenge_id)
        if plate is None:
            raise CatalogError(f"unknown challenge id: {challenge_id}")
        if plate["fenced"]:
            raise CatalogError(f"challenge is fenced: {challenge_id}")
        if plate["partner"] and not include_partner:
            raise CatalogError(f"challenge is a partner plate: {challenge_id}")
        prompt = rewrite_challenge_prompt(character, plate)
        cell: dict[str, Any] = {
            "id": f"{slug}_{index + 1:02d}",
            "slug": slug,
            "host": host,
            "res_arm": DEFAULT_RES_ARM,
            "sampler_arm": DEFAULT_SAMPLER_ARM,
            "seed": seed + index,
            "prompt_arm": f"ref{index + 1:02d}",
            "prompt": prompt,
            "lora": character["lora_relpath"],
            "lora_strength": 1.0,
        }
        if realism:
            cell["lora2"] = DEFAULT_REALISM
            cell["lora2_strength"] = 0.6
        cells.append(cell)
    return {
        "schema": "rly.lab_bench_plan.v1",
        "title": f"Ref_Media challenge try — {slug}",
        "description": (
            "Rewritten catalog prompt_fragment challenges with the source performer "
            "name removed. Pose/depth maps stay listed on the challenge rows; this "
            "plan is the T2I prompt try."
        ),
        "cells": cells,
    }


def _print_json(payload: Any) -> None:
    json.dump(payload, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=REPO_ROOT)
    parser.add_argument("--media-root", type=Path, default=None)
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("census", help="Join workflows, character LoRAs, and Ref_Media")

    chal = sub.add_parser("challenges", help="List catalog prompt challenges")
    chal.add_argument("--act", default=None)
    chal.add_argument("--body-view", default=None)
    chal.add_argument("--include-fenced", action="store_true")
    chal.add_argument("--include-partner", action="store_true")

    plan = sub.add_parser("emit-plan", help="Write a lab bench plan from challenges")
    plan.add_argument("--slug", required=True)
    plan.add_argument("--challenge", action="append", required=True)
    plan.add_argument("--out", type=Path, required=True)
    plan.add_argument("--host", default=DEFAULT_HOST)
    plan.add_argument("--seed", type=int, default=104200)
    plan.add_argument("--no-realism", action="store_true")
    plan.add_argument("--include-partner", action="store_true")

    args = parser.parse_args(argv)
    try:
        if args.cmd == "census":
            _print_json(census(args.root, args.media_root))
            return 0
        if args.cmd == "challenges":
            plates = load_catalog_plates(ref_media_root(args.media_root))
            rows = filter_challenges(
                plates,
                act=args.act,
                body_view=args.body_view,
                include_fenced=args.include_fenced,
                include_partner=args.include_partner,
            )
            _print_json({"count": len(rows), "challenges": rows})
            return 0
        payload = emit_plan(
            slug=args.slug,
            challenge_ids=args.challenge,
            root=args.root,
            media_root=args.media_root,
            host=args.host,
            seed=args.seed,
            realism=not args.no_realism,
            include_partner=args.include_partner,
        )
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"wrote {args.out} cells={len(payload['cells'])}")
        return 0
    except (CatalogError, cast_paths.CastPathError) as exc:
        print(f"REJECT: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
