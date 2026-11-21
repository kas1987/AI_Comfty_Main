"""Turn hang-sheet measurements into locked review sentences.

The sentences quote the CPU record. They do not invent a cup size, a waist-hip
ratio, an Aurora quadrant, or a directional score. Those appear only when the
sheet record and an optional profile both carry them.

  python scripts/narrative_translator.py <sheet-folder> [--profile PATH]

Writes hitl_narratives.json and HITL.md beside the stills. It does not write
CHARACTER_PROFILE.json and it does not write a gallery database.
"""
from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional


HANG_STAND_LOW = 0.34
HANG_STAND_MID = 0.52
SYMMETRY_NEAR = 0.08
SYMMETRY_ORGANIC = 0.20
SYMMETRY_PRONOUNCED = 0.24
YAW_GATE = 15.0
BLUR_REJECT = 190.0
CURVE_FLAT = 1.05
CURVE_JAGGED = 3.0
ALIGNMENT_DEEP = 0.65


@dataclass
class HitlNarrativeCard:
    file: str
    headline: str
    cup_class: str
    cup_impression: str
    hang_class: str
    hang_classification: str
    frame_class: str
    torso_proportion_note: str
    symmetry_class: str
    realism_class: str
    realism_assessment: str
    full_hitl_narrative: str
    review_priority: str
    directional_score: Optional[float]


def _num(record: dict, *keys: str) -> Optional[float]:
    for key in keys:
        value = record.get(key)
        if isinstance(value, (int, float)):
            return float(value)
    return None


def _atlas_facts(profile: Optional[dict]) -> dict:
    if not isinstance(profile, dict):
        return {"cup": None, "implant": None, "quadrant": None, "whr": None}
    physical = profile.get("physical") if isinstance(profile.get("physical"), dict) else {}
    body = profile.get("body") if isinstance(profile.get("body"), dict) else {}
    bra = body.get("bra") if isinstance(body.get("bra"), dict) else {}
    cup = physical.get("cup")
    if not isinstance(cup, str) or not cup.strip():
        band = bra.get("band") or ""
        bra_cup = bra.get("cup") or ""
        cup = f"{band}{bra_cup}".strip() or None
    aurora = profile.get("aurora_metrics") if isinstance(profile.get("aurora_metrics"), dict) else {}
    measurements = physical.get("measurements") if isinstance(physical.get("measurements"), dict) else {}
    whr = aurora.get("whr")
    if not isinstance(whr, (int, float)):
        whr = measurements.get("whr") if isinstance(measurements.get("whr"), (int, float)) else None
    quadrant = aurora.get("quadrant") or profile.get("aurora_quadrant")
    if not isinstance(quadrant, str) or not quadrant.strip():
        quadrant = None
    implant = bra.get("implant") if "implant" in bra else physical.get("implant")
    if not isinstance(implant, bool):
        implant = None
    body_type = physical.get("body_type") or profile.get("body_type")
    if not isinstance(body_type, str) or not body_type.strip():
        body_type = None
    whr_reason = profile.get("whr_reason") if isinstance(profile.get("whr_reason"), str) else None
    return {
        "cup": cup,
        "implant": implant,
        "quadrant": quadrant,
        "whr": whr,
        "body_type": body_type,
        "whr_reason": whr_reason,
    }


def _curve_clause(curve: Optional[float]) -> str:
    if curve is None:
        return "Lower-contour arc/chord was not measured."
    if curve <= CURVE_FLAT:
        return f"Lower-contour arc/chord is {curve:.3f}, a flat sampled edge, so this card does not claim a lower-pole fold."
    if curve >= CURVE_JAGGED:
        return f"Lower-contour arc/chord is {curve:.3f}, too long to treat as a fold grade."
    return f"Lower-contour arc/chord is {curve:.3f}."


def _hang(pose: str, camera: str, drop: Optional[float], curve: Optional[float]) -> tuple[str, str]:
    curve_clause = _curve_clause(curve)
    if drop is None:
        return "ungraded", f"Drop was not measured. {curve_clause}"
    if pose != "stand":
        return (
            "pose_displaced_gravity",
            f"{pose} drop {drop:.3f} is pose-displaced gravity, not a standing ptosis grade. {curve_clause}",
        )
    if camera != "front":
        return (
            "camera_projected",
            f"stand {camera} drop {drop:.3f} is a camera projection, not the frontal standing grade. {curve_clause}",
        )
    if drop < HANG_STAND_LOW:
        label = "high_self_supporting"
        band = f"under {HANG_STAND_LOW:.2f}"
    elif drop <= HANG_STAND_MID:
        label = "natural_teardrop_hang"
        band = f"inside {HANG_STAND_LOW:.2f}–{HANG_STAND_MID:.2f}"
    else:
        label = "heavy_pendulous_ptosis"
        band = f"above {HANG_STAND_MID:.2f}"
    return (
        label,
        f"Standing drop {drop:.3f} is {band}, so the hang class is {label} from drop alone. {curve_clause}",
    )


def _symmetry(record: dict, asymmetry: Optional[float], yaw: Optional[float]) -> tuple[str, str]:
    camera = record.get("camera") or "unknown"
    if camera != "front" or asymmetry is None:
        return "not_applicable", f"Asymmetry is blank on {camera}."
    if yaw is not None and abs(yaw) > YAW_GATE:
        return "not_applicable", f"Front yaw {yaw:.1f} degrees exceeds {YAW_GATE:.0f}, so asymmetry is blank."
    yaw_clause = (
        f"Front yaw {yaw:.1f} degrees stays inside {YAW_GATE:.0f}."
        if yaw is not None
        else "Pose yaw was not measured, so the yaw blank did not fire."
    )
    if asymmetry < SYMMETRY_NEAR:
        label = "near_symmetrical"
        detail = f"under {SYMMETRY_NEAR:.2f}"
    elif asymmetry <= SYMMETRY_ORGANIC:
        label = "organic_natural_variance"
        detail = f"inside {SYMMETRY_NEAR:.2f}–{SYMMETRY_ORGANIC:.2f}"
    elif asymmetry <= SYMMETRY_PRONOUNCED:
        label = "elevated_variance"
        detail = f"above the organic band ({SYMMETRY_ORGANIC:.2f}) and at or under the pronounced cutoff ({SYMMETRY_PRONOUNCED:.2f})"
    else:
        label = "pronounced_imbalance"
        detail = f"above {SYMMETRY_PRONOUNCED:.2f}"
    return label, f"{yaw_clause} Asymmetry {asymmetry:.3f} is {detail}, class {label}."


def _surface(record: dict, texture_norm: Optional[float], specular: Optional[float]) -> tuple[str, str]:
    flags = set(record.get("flags") or [])
    texture = _num(record, "texture", "texture_raw")
    specular_text = "not measured" if specular is None else f"{specular:.4f}"
    norm_text = "not measured" if texture_norm is None else f"{texture_norm:.3f}"
    soft = "SOFT_FOCUS_OR_OVERDENOISED" in flags
    wash = "SPECULAR_WASH" in flags or "SPECULAR_WASH_LOW_TEX" in flags
    if record.get("status") == "rejected_blur" or (soft and texture is not None and texture < BLUR_REJECT):
        label = "synthetic_drift_artifact"
        return label, (
            f"Texture {texture} is under the {BLUR_REJECT:.0f} reject floor and specular ratio is {specular_text}, "
            f"so the surface class is {label}. Texture norm is {norm_text}."
        )
    if wash or soft:
        label = "soft_glamour_finish"
        return label, (
            f"Surface flag is present, specular ratio is {specular_text}, and texture norm is {norm_text}, "
            f"so the surface class is {label}."
        )
    label = "photoreal_organic"
    return label, (
        f"No surface flag. Texture {texture}, texture norm {norm_text}, specular ratio {specular_text}. "
        f"Surface class is {label} on pore energy only."
    )


def _volume(facts: dict) -> tuple[str, str]:
    cup = facts.get("cup")
    if cup:
        return "ungraded", f"Profile lists {cup}. No chest-area ratio was measured against it, so volume stays ungraded."
    return "ungraded", "No band/cup prior was supplied, and chest area was not measured, so volume stays ungraded."


def _frame(record: dict, facts: dict) -> tuple[str, str]:
    ratio = _num(record, "chest_to_lower")
    waist = record.get("waist_in_frame")
    quadrant = facts.get("quadrant")
    whr = facts.get("whr")
    measured = ""
    if waist and ratio is not None:
        measured = f"Chest width is {ratio:.2f} times the lower skin width in this frame. "
    elif ratio is None:
        measured = "Chest-to-lower width was not measured. "
    else:
        measured = f"Chest-to-lower width is {ratio:.2f}, and the waist line is not marked in frame. "
    if isinstance(whr, (int, float)):
        return "width_ratio_only", (
            f"{measured}Waist-hip ratio on file is {whr:.3f}. It is not a bust-to-waist grade for this still."
        )
    if facts.get("whr_reason") == "units_unknown":
        body_type = facts.get("body_type") or "unrecorded"
        return "ungraded", (
            f"{measured}Body type on file is {body_type}. "
            "Waist-hip ratio is abstained because bust, waist, and hip units are unknown."
        )
    if quadrant:
        return "ungraded", f"{measured}Quadrant on file is {quadrant}. Waist-hip ratio is abstained."
    return "ungraded", measured + "No waist-hip prior with a known unit was supplied, so frame class stays ungraded."


def _vlm_clause(vlm_record: Optional[dict]) -> str:
    if not isinstance(vlm_record, dict):
        return ""
    gravity = vlm_record.get("gravity_state")
    skin = vlm_record.get("skin_diagnosis")
    if not isinstance(gravity, str) or not isinstance(skin, str):
        return ""
    return f" VLM tags on file: gravity {gravity}, skin {skin}."


def _priority(record: dict, symmetry_class: str, realism_class: str, alignment: Optional[float]) -> str:
    if record.get("status") == "rejected_blur" or realism_class == "synthetic_drift_artifact":
        return "deep_inspect"
    if alignment is not None and alignment < ALIGNMENT_DEEP:
        return "deep_inspect"
    if record.get("status") == "needs_review" or symmetry_class in {"elevated_variance", "pronounced_imbalance"}:
        return "quick_glance"
    return "auto_pass"


def translate_to_hitl_narrative(
    eval_record: dict,
    atlas_profile: Optional[dict] = None,
    vlm_record: Optional[dict] = None,
) -> HitlNarrativeCard:
    facts = _atlas_facts(atlas_profile)
    pose = eval_record.get("pose") or "unknown"
    camera = eval_record.get("camera") or "unknown"
    drop = _num(eval_record, "nipple_drop", "drop")
    asymmetry = _num(eval_record, "asymmetry")
    yaw = _num(eval_record, "yaw_deg")
    texture_norm = _num(eval_record, "texture_norm")
    specular = _num(eval_record, "specular_ratio")
    curve = _num(eval_record, "lower_curve")
    alignment = _num(eval_record, "sheet_alignment", "directional_score")

    cup_class, cup_impression = _volume(facts)
    hang_class, hang_classification = _hang(pose, camera, drop, curve)
    frame_class, torso_proportion_note = _frame(eval_record, facts)
    symmetry_class, symmetry_text = _symmetry(eval_record, asymmetry, yaw)
    realism_class, surface_text = _surface(eval_record, texture_norm, specular)
    realism_assessment = f"{symmetry_text} {surface_text}{_vlm_clause(vlm_record)}"
    priority = _priority(eval_record, symmetry_class, realism_class, alignment)

    if priority == "deep_inspect":
        headline = f"[DEEP INSPECT] {pose}, {camera} — {realism_class}"
    elif priority == "quick_glance":
        headline = f"[QUICK GLANCE] {pose}, {camera} — {symmetry_class}"
    else:
        headline = f"[AUTO PASS] {pose}, {camera} — {hang_class}"

    full = f"{hang_classification} {realism_assessment} {cup_impression} {torso_proportion_note}"
    return HitlNarrativeCard(
        file=eval_record.get("file") or "unknown",
        headline=headline,
        cup_class=cup_class,
        cup_impression=cup_impression,
        hang_class=hang_class,
        hang_classification=hang_classification,
        frame_class=frame_class,
        torso_proportion_note=torso_proportion_note,
        symmetry_class=symmetry_class,
        realism_class=realism_class,
        realism_assessment=realism_assessment,
        full_hitl_narrative=full,
        review_priority=priority,
        directional_score=alignment,
    )


def _load_vlm(folder: Path) -> dict[str, dict]:
    path = folder / "vlm_pass.jsonl"
    if not path.is_file():
        return {}
    found = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        row = json.loads(line)
        if isinstance(row, dict) and isinstance(row.get("file"), str):
            found[row["file"]] = row
    return found


def write_folder_narratives(folder: Path, profile: Optional[dict] = None, archetype: Optional[dict] = None) -> Path:
    scores = json.loads((folder / "ptosis_scores.json").read_text(encoding="utf-8"))
    vlm = _load_vlm(folder)
    cards = [
        translate_to_hitl_narrative(row, profile, vlm.get(row.get("file")))
        for row in scores.get("rows") or []
    ]
    payload = {
        "folder": folder.name,
        "profile": None if profile is None else "supplied",
        "archetype": None if archetype is None else archetype.get("archetype"),
        "vlm_merged": bool(vlm),
        "cards": [asdict(card) for card in cards],
    }
    (folder / "hitl_narratives.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    lines = [
        f"# {folder.name}",
        "",
        "Review cards from `ptosis_scores.json`. A missing cup prior, quadrant, or directional score stays ungraded.",
        "",
    ]
    if archetype:
        slug = archetype.get("slug") or "no slug"
        whr = archetype.get("whr")
        whr_text = "abstained" if whr is None else str(whr)
        lines.extend(
            [
                f"Archetype `{archetype.get('archetype')}` for {slug}. "
                f"Waist-hip ratio {whr_text} ({archetype.get('whr_reason')}).",
                "",
            ]
        )
    for card in cards:
        lines.extend(
            [
                f"## {card.file}",
                "",
                card.headline,
                "",
                card.full_hitl_narrative,
                "",
                f"`{card.review_priority}` · hang `{card.hang_class}` · symmetry `{card.symmetry_class}` · surface `{card.realism_class}` · volume `{card.cup_class}` · frame `{card.frame_class}`",
                "",
            ]
        )
    dest = folder / "HITL.md"
    dest.write_text("\n".join(lines), encoding="utf-8")
    return dest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("folders", nargs="+", type=Path)
    parser.add_argument("--profile", type=Path)
    args = parser.parse_args()
    profile = None
    if args.profile:
        profile = json.loads(args.profile.read_text(encoding="utf-8"))
    for folder in args.folders:
        dest = write_folder_narratives(folder, profile)
        print("wrote", dest, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
