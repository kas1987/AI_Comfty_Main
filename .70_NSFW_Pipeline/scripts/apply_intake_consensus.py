#!/usr/bin/env python3
"""Apply intake consensus recommendations to CHARACTER_PROFILE.json (batch)."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

_PIPELINE = Path(__file__).resolve().parents[1]
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))

from comfyui_harness.atlas_profile_paths import metadata_root, profile_metadata_path, profiles_root  # noqa: E402

from comfyui_harness.intake_confidence import score_probe  # noqa: E402

ATLAS = Path(r"D:\.101_Persona_Metadata_Atlas")



def latest_probe(slug_dir: Path) -> Path | None:
    probes = sorted(slug_dir.glob("probe_*.json"))
    return probes[-1] if probes else None


def load_profile(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def profile_physical(data: dict) -> dict:
    phys = dict(data.get("physical") or {})
    # Expose inches for scorer (normalize cm-like legacy values)
    for src, dst in (("bust", "bust_in"), ("waist", "waist_in"), ("hips", "hip_in")):
        if phys.get(src) is not None:
            phys[dst] = _tape_inches(phys[src])
    return phys


def apply_field(phys: dict, field: str, value) -> list[str]:
    """Mutate physical dict; return list of changed key paths."""
    changed: list[str] = []
    if field == "height_cm":
        if phys.get("height_cm") != value:
            phys["height_cm"] = value
            changed.append("height_cm")
    elif field == "weight_kg":
        if phys.get("weight_kg") != value:
            phys["weight_kg"] = value
            changed.append("weight_kg")
    elif field == "cup_letter":
        letter = str(value).upper()
        if phys.get("cup_letter") != letter:
            phys["cup_letter"] = letter
            changed.append("cup_letter")
    elif field == "cup_size_class":
        csc = str(value).strip().lower()
        if (phys.get("cup_size_class") or "").lower() != csc:
            phys["cup_size_class"] = csc
            changed.append("cup_size_class")
        # implant flag from class
        if "enhanced" in csc:
            if phys.get("breast_implant") is not True:
                phys["breast_implant"] = True
                changed.append("breast_implant")
        elif "natural" in csc:
            if phys.get("breast_implant") is not False:
                phys["breast_implant"] = False
                changed.append("breast_implant")
    elif field == "bra_band":
        band = int(value)
        if phys.get("bra_band") != band:
            phys["bra_band"] = band
            changed.append("bra_band")
    elif field == "hair_color":
        hair = str(value).strip().lower()
        if phys.get("hair_color") != hair:
            phys["hair_color"] = hair
            changed.append("hair_color")
        colors = list(phys.get("hair_colors") or [])
        if hair and hair not in colors:
            colors.append(hair)
            phys["hair_colors"] = colors
            changed.append("hair_colors")
    elif field == "eye_color":
        eye = str(value).strip().lower()
        if (phys.get("eye_color") or "").lower() != eye:
            phys["eye_color"] = eye
            changed.append("eye_color")
    elif field == "bust_in":
        v = int(value)
        # Always persist inches (legacy PROFILE often stored cm; equality on converted
        # value must not skip the write or cm remains on disk).
        if phys.get("bust") != v:
            phys["bust"] = v
            changed.append("bust")
    elif field == "waist_in":
        v = int(value)
        if phys.get("waist") != v:
            phys["waist"] = v
            changed.append("waist")
    elif field == "hip_in":
        v = int(value)
        if phys.get("hips") != v:
            phys["hips"] = v
            changed.append("hips")
    return changed


def _tape_inches(v) -> int | None:
    """PROFILE bust/waist/hips are inches; values >50 are treated as misplaced cm."""
    if v is None:
        return None
    try:
        n = float(v)
    except (TypeError, ValueError):
        return None
    if n > 50:
        return int(round(n / 2.54))
    return int(round(n))


def sync_bra_cup(phys: dict) -> None:
    band = phys.get("bra_band")
    letter = phys.get("cup_letter")
    if band is not None and letter:
        phys["bra_cup"] = f"{int(band)}{str(letter).upper()}"
    elif letter and phys.get("bra_cup"):
        # keep band from existing bra_cup if possible
        pass


def sync_identity_tags(data: dict, phys: dict) -> None:
    tags = list(data.get("identity_tags") or [])
    # Rebuild hair / eyes / cup tags from physical
    filtered = [
        t
        for t in tags
        if not (
            t.endswith(" hair")
            or t.endswith(" eyes")
            or " cup " in t.lower()
            or t.lower().endswith(" cup natural")
            or t.lower().endswith(" cup enhanced")
        )
    ]
    hair_colors = phys.get("hair_colors") or (
        [phys["hair_color"]] if phys.get("hair_color") else []
    )
    for h in hair_colors:
        tag = f"{h} hair"
        if tag not in filtered:
            filtered.append(tag)
    if phys.get("eye_color"):
        filtered.append(f"{phys['eye_color']} eyes")
    if phys.get("cup_size_class"):
        filtered.append(str(phys["cup_size_class"]).lower())
    data["identity_tags"] = filtered


def write_profile_md(slug_dir: Path, data: dict) -> None:
    phys = data.get("physical") or {}
    tags = ", ".join(data.get("identity_tags") or [])
    hair = phys.get("hair_color") or ""
    if phys.get("hair_colors"):
        hair = " / ".join(phys["hair_colors"])
    md = f"""# Character Profile: {data.get('trigger_word') or slug_dir.name}

**Trigger word:** `{data.get('trigger_word') or slug_dir.name}`
**Identity tags:** {tags}
**Content level:** {data.get('content_level') or ''}
**Confidence:** {data.get('confidence') or ''}

## LoRA Caption Template
Every image caption MUST start with:
`{tags}, [SITUATIONAL_TAGS]`

## Physical Summary
- Hair: {hair}
- Eyes: {phys.get('eye_color')}
- Ethnicity: {phys.get('ethnicity')}
- Nationality: {phys.get('nationality')}
- Cup size: {phys.get('cup_size_class')} ({phys.get('bra_cup') or phys.get('cup_letter') or ''})
- Body type: {phys.get('body_type')}
- Height: {phys.get('height_cm')} cm
- Weight: {phys.get('weight_kg')} kg
- Measurements: {phys.get('bust')}-{phys.get('waist')}-{phys.get('hips')}

## Source
- Intake consensus merge: see `metadata/intake/CONSENSUS_MERGE.md`
"""
    (slug_dir / "CHARACTER_PROFILE.md").write_text(md, encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--cohort",
        type=Path,
        default=ATLAS / "_intake_cohorts" / "top100_freeones_rank.json",
    )
    ap.add_argument("--atlas", type=Path, default=ATLAS)
    ap.add_argument(
        "--actions",
        default="profile_likely_wrong,null_fill",
        help="Comma list of actions to apply",
    )
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    want = {a.strip() for a in args.actions.split(",") if a.strip()}
    cohort = json.loads(args.cohort.read_text(encoding="utf-8"))
    slugs = [m["slug"] for m in cohort.get("members") or []]

    batch_log: list[dict] = []
    n_profiles = 0
    n_fields = 0

    for slug in slugs:
        slug_dir = args.atlas / slug
        probe_path = latest_probe(metadata_root(slug_dir.name, args.atlas) / "intake")
        profile_path = profile_metadata_path(slug_dir.name, "CHARACTER_PROFILE.json", args.atlas)
        if not probe_path or not profile_path.is_file():
            continue
        probe = json.loads(probe_path.read_text(encoding="utf-8"))
        data = load_profile(profile_path)
        probe["profile_physical"] = profile_physical(data)
        scored = score_probe(probe)
        recs = [r for r in scored["recommendations"] if r["action"] in want]
        if not recs:
            continue

        phys = dict(data.get("physical") or {})
        applied = []
        for r in recs:
            ch = apply_field(phys, r["field"], r["recommended"])
            if ch:
                applied.append(
                    {
                        "field": r["field"],
                        "action": r["action"],
                        "from": r.get("profile"),
                        "to": r["recommended"],
                        "confidence": r["confidence"],
                        "sources": r["agreeing_sources"],
                        "keys": ch,
                    }
                )
                n_fields += len(ch)

        if not applied:
            continue

        # Normalize any leftover cm-like tape values to inches on disk
        for k in ("bust", "waist", "hips"):
            v = phys.get(k)
            if isinstance(v, (int, float)) and v > 50:
                phys[k] = int(round(float(v) / 2.54))
                applied.append(
                    {
                        "field": f"{k}_cm_to_in",
                        "action": "unit_repair",
                        "from": v,
                        "to": phys[k],
                        "confidence": 1.0,
                        "sources": ["unit_heuristic"],
                        "keys": [k],
                    }
                )
        sync_bra_cup(phys)
        data["physical"] = phys
        sync_identity_tags(data, phys)
        prov = data.get("provenance") or {}
        prov["intake_consensus_at"] = datetime.now(timezone.utc).isoformat()
        prov["intake_consensus_probe"] = probe_path.name
        prov["intake_consensus_actions"] = [
            {k: a[k] for k in ("field", "action", "from", "to", "confidence", "sources")}
            for a in applied
        ]
        data["provenance"] = prov

        n_profiles += 1
        entry = {"slug": slug, "applied": applied, "probe": probe_path.name}
        batch_log.append(entry)

        if args.dry_run:
            print(f"DRY {slug}: {len(applied)} changes")
            continue

        profile_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        write_profile_md(slug_dir, data)
        # per-slug merge log
        lines = [
            f"# Consensus merge — `{slug}`",
            "",
            f"When: {prov['intake_consensus_at']}",
            f"Probe: `{probe_path.name}`",
            "PROFILE mutated: **yes**",
            "",
            "| field | action | from | to | p | sources |",
            "|---|---|---|---|---|---|",
        ]
        for a in applied:
            lines.append(
                f"| `{a['field']}` | {a['action']} | {a['from']!r} | {a['to']!r} | "
                f"{a['confidence']} | {', '.join(a['sources'])} |"
            )
        lines.append("")
        (metadata_root(slug_dir.name, args.atlas) / "intake" / "CONSENSUS_MERGE.md").write_text(
            "\n".join(lines), encoding="utf-8"
        )
        print(f"OK {slug}: {len(applied)} field updates")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    summary = {
        "built_at": datetime.now(timezone.utc).isoformat(),
        "cohort": str(args.cohort),
        "dry_run": args.dry_run,
        "actions": sorted(want),
        "n_profiles_updated": n_profiles,
        "n_field_keys_touched": n_fields,
        "slugs": batch_log,
    }
    out = args.atlas / "_intake_cohorts" / f"CONSENSUS_APPLY_{stamp}.json"
    latest = args.atlas / "_intake_cohorts" / "CONSENSUS_APPLY_latest.json"
    text = json.dumps(summary, indent=2)
    if not args.dry_run:
        out.write_text(text, encoding="utf-8")
        latest.write_text(text, encoding="utf-8")
        md = [
            f"# Consensus apply — {stamp}",
            "",
            f"Profiles updated: **{n_profiles}**",
            f"Field key touches: **{n_fields}**",
            f"Actions: {', '.join(sorted(want))}",
            "",
            "| slug | n changes |",
            "|---|---|",
        ]
        for e in batch_log:
            md.append(f"| `{e['slug']}` | {len(e['applied'])} |")
        md.append("")
        (args.atlas / "_intake_cohorts" / "CONSENSUS_APPLY_latest.md").write_text(
            "\n".join(md), encoding="utf-8"
        )
        print(f"Wrote {latest}")
    else:
        print(json.dumps({"n_profiles": n_profiles, "n_fields": n_fields}, indent=2))

    print(f"Profiles: {n_profiles}  field-keys: {n_fields}  dry_run={args.dry_run}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
