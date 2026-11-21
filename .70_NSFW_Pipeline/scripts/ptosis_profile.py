"""Project a ptosis profile from a user goal or a character file.

The character cup and body type come from CHARACTER_PROFILE.json.
Checkpoint numbers come from cui_realism_calibration.db.
A gallery VLM tag is reported as a tag. It is not a cup letter.
Drop and upper slope are not turned into a cup. Waist and hip numbers
without a unit are not turned into a waist-hip ratio.
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
from collections import Counter
from pathlib import Path

ATLAS = Path(r"D:\.101_Persona_Metadata_Atlas")
PROFILES = ATLAS / ".01_Active_Atlas_Profiles"
GALLERY = ATLAS / ".80_DBs" / "persona_gallery_observations.db"
CAL = ATLAS / ".80_DBs" / "cui_realism_calibration.db"
OUT = Path(
    r"D:\.000_AI_Studio_Lib\media\.01_StudioShoot\NSFW\.15_Model_Lab"
    r"\krea2_xy\.01_Hang_analysis\.03_v3\profiles"
)
CUP_TOKENS = (
    "HHH", "HH", "GG", "FF", "DDD", "DD", "AA",
    "H", "G", "F", "E", "D", "C", "B", "A",
)


def cup_token(text: str | None) -> str | None:
    if not text:
        return None
    upper = text.upper()
    for token in CUP_TOKENS:
        if re.search(rf"\b{token}\b", upper):
            return token
    return None


def tissue_word(text: str | None) -> str | None:
    if not text:
        return None
    lower = text.lower()
    if "natural" in lower:
        return "natural"
    if "enhanced" in lower or "implant" in lower:
        return "enhanced"
    return None


def read_profile(slug: str) -> dict:
    path = PROFILES / slug / "metadata" / "profile" / "CHARACTER_PROFILE.json"
    if not path.is_file():
        nearby = sorted(p.name for p in PROFILES.glob(slug + "*") if p.is_dir() and p.name != slug)
        return {"slug": slug, "present": False, "nearby_folders": nearby}
    data = json.loads(path.read_text(encoding="utf-8"))
    physical = data.get("physical") if isinstance(data.get("physical"), dict) else {}
    bust, waist, hips = physical.get("bust"), physical.get("waist"), physical.get("hips")
    return {
        "slug": slug,
        "present": True,
        "character_name": data.get("character_name"),
        "cup_letter": physical.get("cup_letter") or None,
        "bra_cup": physical.get("bra_cup") or None,
        "cup_size_class": physical.get("cup_size_class") or None,
        "body_type": physical.get("body_type") or None,
        "bust": bust,
        "waist": waist,
        "hips": hips,
        "bust_waist_hips_unit": None,
        "waist_hip_ratio": None,
        "waist_hip_ratio_reason": "bust, waist, and hips are on the file without a unit",
        "height_cm": physical.get("height_cm"),
        "weight_kg": physical.get("weight_kg"),
    }


def label_alignment(goal_cup: str | None, goal_tissue: str | None, profile: dict) -> dict:
    if not profile.get("present"):
        return {"cup": "abstained", "tissue": "abstained", "reason": "no character profile"}
    file_cup = cup_token(str(profile.get("cup_letter") or ""))
    file_tissue = tissue_word(profile.get("cup_size_class"))
    cup = "abstained"
    if goal_cup and file_cup:
        cup = "same_label" if goal_cup == file_cup else "different_label"
    elif goal_cup or file_cup:
        cup = "abstained"
    tissue = "abstained"
    if goal_tissue and file_tissue:
        tissue = "same_label" if goal_tissue == file_tissue else "different_label"
    return {
        "cup": cup,
        "goal_cup": goal_cup,
        "file_cup": file_cup,
        "tissue": tissue,
        "goal_tissue": goal_tissue,
        "file_tissue": file_tissue,
        "reason": "labels only; drop and slope do not choose a cup",
    }


def median(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return round(ordered[mid], 3)
    return round((ordered[mid - 1] + ordered[mid]) / 2, 3)


def checkpoint_cells(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute(
        """
        SELECT s.cell_key, s.review_status, r.workflow_hash, r.cfg_scale, r.width, r.height,
               r.checkpoint_name, m.metric_name, m.metric_value, m.reliable
        FROM still_calibration_metric m
        JOIN cui_generated_still s ON s.still_id = m.still_id
        JOIN cui_execution_run r ON r.run_id = s.run_id
        WHERE m.metric_name IN ('drop', 'upper_slope_deg', 'lower_curve', 'asymmetry', 'texture', 'chest_to_lower')
        """
    ).fetchall()
    grouped: dict[str, dict[str, list]] = {}
    status: dict[str, Counter] = {}
    run_meta: dict[str, dict] = {}
    for row in rows:
        grouped.setdefault(row["cell_key"], {}).setdefault(row["metric_name"], []).append(row)
        run_meta[row["cell_key"]] = {
            "checkpoint_name": row["checkpoint_name"],
            "workflow_hash": row["workflow_hash"],
            "cfg_scale": row["cfg_scale"],
            "width": row["width"],
            "height": row["height"],
        }
    stills = conn.execute("SELECT cell_key, review_status FROM cui_generated_still").fetchall()
    for row in stills:
        status.setdefault(row["cell_key"], Counter())[row["review_status"]] += 1
    cells = []
    for cell_key, metrics in sorted(grouped.items()):
        summary = {}
        for name, items in metrics.items():
            kept = [item for item in items if item["review_status"] != "rejected_blur"]
            usable = [item["metric_value"] for item in kept if item["reliable"] and item["metric_value"] is not None]
            committed = [
                item["metric_value"]
                for item in kept
                if item["review_status"] == "committed" and item["reliable"] and item["metric_value"] is not None
            ]
            summary[name] = {
                "usable_n": len(usable),
                "median": median(usable),
                "committed_n": len(committed),
                "committed_median": median(committed),
                "low_n": sum(1 for item in kept if item["reliable"] == 0 and item["metric_value"] is not None),
                "abstained_n": sum(1 for item in kept if item["metric_value"] is None),
                "withheld_rejected_blur_n": sum(1 for item in items if item["review_status"] == "rejected_blur"),
            }
        cells.append(
            {
                "cell_key": cell_key,
                "review_status": dict(status.get(cell_key, {})),
                "run": run_meta[cell_key],
                "metrics": summary,
                "note": "Usable medians leave out rejected_blur frames. These stills are not photographs of the character.",
            }
        )
    return cells


def gallery_channel(slug: str) -> dict:
    if not GALLERY.is_file():
        return {"files": 0, "observations": 0}
    conn = sqlite3.connect(f"file:{GALLERY}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    files = conn.execute("SELECT COUNT(*) FROM image_file WHERE slug=?", (slug,)).fetchone()[0]
    obs_rows = conn.execute(
        """
        SELECT o.mapped_json FROM image_observation o
        JOIN image_file f ON f.image_id = o.image_id
        WHERE f.slug = ?
        """,
        (slug,),
    ).fetchall()
    conn.close()
    bands: Counter = Counter()
    poses: Counter = Counter()
    for row in obs_rows:
        mapped = json.loads(row["mapped_json"]).get("mapped") or {}
        for tag in mapped.get("breast_size_band") or []:
            bands[tag] += 1
        for tag in mapped.get("pose") or []:
            poses[tag] += 1
    return {
        "files": files,
        "observations": len(obs_rows),
        "breast_size_band_counts": dict(bands),
        "pose_counts": dict(poses),
        "note": "A breast size band is a VLM tag. It is not the profile cup letter.",
    }


def character_images(slug: str | None) -> dict | None:
    if not slug:
        return None
    path = OUT / "character_images" / slug / "summary.json"
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def build(goal: str | None, slug: str | None) -> dict:
    profile = read_profile(slug) if slug else {"present": False, "slug": None}
    goal_cup = cup_token(goal)
    goal_tissue = tissue_word(goal)
    cal = sqlite3.connect(f"file:{CAL}?mode=ro", uri=True)
    cal.row_factory = sqlite3.Row
    audits = cal.execute("SELECT COUNT(*) FROM still_vlm_audit").fetchone()[0]
    cells = checkpoint_cells(cal)
    cal.close()
    return {
        "goal": {
            "text": goal,
            "cup_label": goal_cup,
            "tissue_label": goal_tissue,
        },
        "character": profile,
        "label_alignment": label_alignment(goal_cup, goal_tissue, profile),
        "checkpoint_cells": cells,
        "character_images": character_images(slug),
        "gallery": gallery_channel(slug) if slug else {"files": 0, "observations": 0},
        "vlm_audits_on_checkpoint_stills": audits,
        "abstentions": [
            "Drop and upper slope are not a cup.",
            "Waist and hip numbers without a unit are not a waist-hip ratio.",
            "Checkpoint stills are not this character's photographs.",
            "No visual-language audit has been stored on the checkpoint stills.",
        ],
    }


def render(card: dict) -> str:
    lines = ["# Ptosis profile", ""]
    goal = card["goal"]
    if goal["text"]:
        lines.append(f"Goal label: {goal['text']}.")
        lines.append(
            f"Parsed cup label: {goal['cup_label'] or 'none'}. Tissue label: {goal['tissue_label'] or 'none'}."
        )
    else:
        lines.append("No user goal label.")
    lines.append("")
    character = card["character"]
    if character.get("present"):
        lines.append(f"Character file: `{character['slug']}` {character.get('character_name') or ''}.")
        lines.append(
            f"Cup letter `{character.get('cup_letter') or 'empty'}`, bra `{character.get('bra_cup') or 'empty'}`, "
            f"class `{character.get('cup_size_class') or 'empty'}`, body type `{character.get('body_type') or 'empty'}`."
        )
        lines.append(
            f"Bust {character.get('bust')}, waist {character.get('waist')}, hips {character.get('hips')}. "
            f"{character.get('waist_hip_ratio_reason')}."
        )
    elif character.get("slug"):
        nearby = ", ".join(character.get("nearby_folders") or []) or "none"
        lines.append(f"Character file for `{character['slug']}` is absent. Nearby folders: {nearby}.")
    else:
        lines.append("No character selected.")
    align = card["label_alignment"]
    lines.append("")
    lines.append(
        f"Label alignment: cup {align.get('cup')}, tissue {align.get('tissue')}. {align.get('reason', '')}"
    )
    lines.append("")
    lines.append("## Checkpoint cells")
    lines.append("")
    for cell in card["checkpoint_cells"]:
        metrics = cell["metrics"]
        drop = metrics.get("drop", {})
        slope = metrics.get("upper_slope_deg", {})
        run = cell["run"]
        lines.append(
            f"- `{cell['cell_key']}` {run['width']}x{run['height']} CFG {run['cfg_scale']}, "
            f"workflow `{run['workflow_hash'][:12]}`, status {cell['review_status']}. "
            f"Drop median {drop.get('median')} on {drop.get('usable_n')} non-rejected frames, "
            f"committed median {drop.get('committed_median')} on {drop.get('committed_n')}. "
            f"Upper slope median {slope.get('median')} on {slope.get('usable_n')}, "
            f"committed median {slope.get('committed_median')} on {slope.get('committed_n')}, "
            f"{slope.get('low_n')} low, {slope.get('abstained_n')} abstained, "
            f"{slope.get('withheld_rejected_blur_n')} withheld for blur."
        )
    images = card.get("character_images")
    lines.append("")
    lines.append("## Character photographs")
    lines.append("")
    if not images:
        lines.append("No CPU measurement of this character's photographs is stored yet.")
    elif not images.get("source"):
        lines.append("This slug has no still folder, so no photograph was measured.")
    else:
        summary = images["summary"]
        lines.append(
            f"Measured {summary['frames']} stills from `{images['source']}`. "
            f"A nipple was found on {summary['nipples_found']}. No skin mask on {summary['no_skin']}."
        )
        for camera, block in summary.get("by_camera", {}).items():
            lines.append(
                f"- `{camera}` frames {block['frames']} status {block['status']}. "
                f"Drop median {block['drop']['median']} on {block['drop']['n']}. "
                f"Committed drop {block['committed_drop']['median']} on {block['committed_drop']['n']}. "
                f"Upper slope median {block['upper_slope_deg']['median']} on {block['upper_slope_deg']['n']}."
            )
        supported = summary.get("vlm_supported_drop") or {}
        lines.append(
            f"Photograph VLM queue: {len(summary.get('vlm_queue') or [])}. Completed: {images.get('vlm_done')}. "
            f"Frames the VLM called unassisted hang: drop median {supported.get('median')} on {supported.get('n', 0)}."
        )
    lines.append("")
    gallery = card["gallery"]
    lines.append(
        f"Gallery files {gallery.get('files', 0)}, VLM observations {gallery.get('observations', 0)}."
    )
    if gallery.get("breast_size_band_counts"):
        lines.append(f"Breast size band tags: {gallery['breast_size_band_counts']}.")
    lines.append(f"Checkpoint still VLM audits: {card['vlm_audits_on_checkpoint_stills']}.")
    lines.append("")
    for item in card["abstentions"]:
        lines.append(f"- {item}")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--goal")
    parser.add_argument("--slug")
    args = parser.parse_args()
    if not args.goal and not args.slug:
        parser.error("pass --goal, --slug, or both")
    card = build(args.goal, args.slug)
    OUT.mkdir(parents=True, exist_ok=True)
    stem = "_".join(part for part in (args.slug, cup_token(args.goal), tissue_word(args.goal), "goal" if args.goal and not args.slug else None) if part)
    (OUT / f"{stem}.json").write_text(json.dumps(card, indent=2), encoding="utf-8")
    text = render(card)
    (OUT / f"{stem}.md").write_text(text, encoding="utf-8")
    print(text)
    print("wrote", OUT / f"{stem}.md", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
