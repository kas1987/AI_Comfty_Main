"""Resolve a hang sheet against the live Atlas databases, then write the HITL cards.

Opens the profile, body-evidence, and gallery databases read-only. A waist-hip
ratio is formed only when bust, waist, and hip have a normalized unit. Cup
letters are copied from a real evidence or projection row. A sheet with no
slug stays an unprofiled cohort.

Gallery observation rows are inserted only when an image_file row already
exists for that still. This script does not create image_file rows and does
not write the profile or evidence databases.

  python scripts/resolve_profile_and_translate.py <sheet-folder> [--slug SLUG]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from pathlib import Path

from narrative_translator import write_folder_narratives

PROFILE_DB = Path(r"D:\.101_Persona_Metadata_Atlas\.80_DBs\persona_metadata_atlas.db")
EVIDENCE_DB = Path(r"D:\.101_Persona_Metadata_Atlas\.80_DBs\persona_body_evidence.db")
GALLERY_DB = Path(r"D:\.101_Persona_Metadata_Atlas\.80_DBs\persona_gallery_observations.db")
MEASURE_FIELDS = ("physical.bust", "physical.waist", "physical.hips")
KNOWN_UNITS = {"cm", "in"}


def _ro(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _generation(conn: sqlite3.Connection) -> str | None:
    row = conn.execute(
        """
        SELECT generation_id
        FROM body_evidence_generation
        WHERE status = 'validated'
        ORDER BY accepted_profile_count DESC, created_at DESC
        LIMIT 1
        """
    ).fetchone()
    return None if row is None else row["generation_id"]


def _measurement(conn: sqlite3.Connection, generation: str, slug: str, field: str) -> sqlite3.Row | None:
    return conn.execute(
        """
        SELECT value_status, numeric_value, unit_status, normalized_unit
        FROM observed_measurement
        WHERE generation_id = ? AND model_slug = ? AND field_path = ?
        """,
        (generation, slug, field),
    ).fetchone()


def load_character_archetype(slug: str | None) -> dict:
    profile = _ro(PROFILE_DB)
    evidence = _ro(EVIDENCE_DB)
    gallery = _ro(GALLERY_DB)
    try:
        projection = None
        if slug:
            projection = profile.execute(
                "SELECT * FROM character_profile_projection WHERE model_slug = ?",
                (slug,),
            ).fetchone()
        generation = _generation(evidence)
        evidence_row = None
        measures = {}
        conflicts = 0
        if slug and generation:
            evidence_row = evidence.execute(
                """
                SELECT observed_body_type, observed_bra_cup, observed_cup_letter, observed_cup_size_class
                FROM body_profile_evidence
                WHERE generation_id = ? AND model_slug = ?
                """,
                (generation, slug),
            ).fetchone()
            for field in MEASURE_FIELDS:
                measures[field] = _measurement(evidence, generation, slug, field)
            conflicts = evidence.execute(
                """
                SELECT COUNT(*)
                FROM observed_measurement
                WHERE generation_id = ? AND model_slug = ? AND value_status = 'conflicting'
                """,
                (generation, slug),
            ).fetchone()[0]
        draft_conflicts = 0
        if slug:
            draft_conflicts = gallery.execute(
                """
                SELECT COUNT(*)
                FROM profile_consensus_draft
                WHERE slug = ?
                  AND meta_conflicts_json IS NOT NULL
                  AND trim(meta_conflicts_json) NOT IN ('', '[]', '{}', 'null')
                """,
                (slug,),
            ).fetchone()[0]
        image_files = 0
        if slug:
            image_files = gallery.execute(
                "SELECT COUNT(*) FROM image_file WHERE slug = ?",
                (slug,),
            ).fetchone()[0]
    finally:
        profile.close()
        evidence.close()
        gallery.close()

    waist = measures.get("physical.waist")
    hips = measures.get("physical.hips")
    units_known = bool(waist and hips) and waist["normalized_unit"] in KNOWN_UNITS and hips["normalized_unit"] in KNOWN_UNITS
    whr = None
    if units_known and waist["value_status"] == "observed" and hips["value_status"] == "observed" and hips["numeric_value"]:
        whr = round(float(waist["numeric_value"]) / float(hips["numeric_value"]), 3)
        whr_reason = "normalized_units"
    elif waist or hips:
        whr_reason = "units_unknown"
    else:
        whr_reason = "no_measurements"

    cup = None
    cup_letter = None
    cup_size_class = None
    body_type = None
    if projection is not None:
        cup = projection["bra_cup"]
        cup_letter = projection["cup_letter"]
        cup_size_class = projection["cup_size_class"]
        body_type = projection["body_type"]
    elif evidence_row is not None:
        cup = evidence_row["observed_bra_cup"]
        cup_letter = evidence_row["observed_cup_letter"]
        cup_size_class = evidence_row["observed_cup_size_class"]
        body_type = evidence_row["observed_body_type"]

    if not slug or (projection is None and evidence_row is None):
        archetype = "TYPE_C_EMPIRICAL_COHORT"
    elif conflicts or draft_conflicts:
        archetype = "TYPE_D_MULTI_ERA_CONFLICT"
    elif projection is not None and cup_letter and whr is not None:
        archetype = "TYPE_A_FULL_CANONICAL"
    else:
        archetype = "TYPE_B_PARTIAL_PRIOR"

    return {
        "archetype": archetype,
        "slug": slug,
        "evidence_generation": generation,
        "projection_row": projection is not None,
        "evidence_row": evidence_row is not None,
        "gallery_image_files": image_files,
        "bra_cup": cup,
        "cup_letter": cup_letter,
        "cup_size_class": cup_size_class,
        "body_type": body_type,
        "whr": whr,
        "whr_reason": whr_reason,
        "conflicting_measurements": conflicts,
        "consensus_conflicts": draft_conflicts,
    }


def _profile_for_cards(ctx: dict) -> dict | None:
    if ctx["archetype"] == "TYPE_C_EMPIRICAL_COHORT":
        return None
    cup = ctx.get("cup_size_class") or ctx.get("bra_cup")
    return {
        "physical": {"cup": cup, "body_type": ctx.get("body_type")},
        "body_type": ctx.get("body_type"),
        "whr_reason": None if ctx.get("whr") is not None else ctx.get("whr_reason"),
        "aurora_metrics": {"whr": ctx.get("whr")} if ctx.get("whr") is not None else {},
    }


def _observation_plan(folder: Path, ctx: dict) -> dict:
    scores = json.loads((folder / "ptosis_scores.json").read_text(encoding="utf-8"))
    gallery = _ro(GALLERY_DB)
    planned = []
    try:
        for row in scores.get("rows") or []:
            path = folder / row["file"]
            digest = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
            match = None
            if digest:
                match = gallery.execute(
                    "SELECT image_id, slug, relative_path FROM image_file WHERE sha256 = ?",
                    (digest,),
                ).fetchone()
            planned.append(
                {
                    "file": row["file"],
                    "sha256": digest,
                    "image_id": None if match is None else match["image_id"],
                    "insert": match is not None,
                }
            )
    finally:
        gallery.close()
    matched = sum(1 for item in planned if item["insert"])
    return {
        "database": str(GALLERY_DB),
        "extractor": "cpu_ptosis_optics_v1",
        "lane": "ptosis_eval",
        "status": "not_inserted",
        "reason": "no image_file row matches these stills" if matched == 0 else f"{matched} stills already have an image_file row",
        "rows": planned,
    }


def write_digest(folder: Path, ctx: dict, plan: dict) -> Path:
    payload = {"cohort": folder.name, "context": ctx, "observation_plan": plan}
    dest = folder / "archetype_digest.json"
    dest.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    lines = [
        f"# {folder.name}",
        "",
        f"Archetype `{ctx['archetype']}`.",
        "",
        f"Profile projection row: {ctx['projection_row']}. Body-evidence row: {ctx['evidence_row']}. Gallery image files for this slug: {ctx['gallery_image_files']}.",
        "",
        f"Cup on file: {ctx['bra_cup'] or 'abstained'}. Cup class: {ctx['cup_size_class'] or 'abstained'}. Body type: {ctx['body_type'] or 'abstained'}.",
        "",
        f"Waist-hip ratio: {ctx['whr'] if ctx['whr'] is not None else 'abstained'} ({ctx['whr_reason']}).",
        "",
        f"Gallery insert: {plan['status']}. {plan['reason']}.",
        "",
    ]
    (folder / "ARCHETYPE.md").write_text("\n".join(lines), encoding="utf-8")
    return dest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--slug")
    args = parser.parse_args()
    ctx = load_character_archetype(args.slug)
    plan = _observation_plan(args.folder, ctx)
    digest = write_digest(args.folder, ctx, plan)
    cards = write_folder_narratives(args.folder, _profile_for_cards(ctx), ctx)
    print(ctx["archetype"], "whr", ctx["whr"], ctx["whr_reason"], flush=True)
    print("wrote", digest, flush=True)
    print("wrote", cards, flush=True)
    print("observation", plan["status"], plan["reason"], flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
