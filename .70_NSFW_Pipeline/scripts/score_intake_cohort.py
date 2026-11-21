#!/usr/bin/env python3
"""Score cohort probes: multi-source consensus confidence vs PROFILE."""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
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


def load_profile_physical(atlas: Path, slug: str) -> dict:
    path = profile_metadata_path(slug, "CHARACTER_PROFILE.json", atlas)
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    phys = dict(data.get("physical") or {})
    # tape inches often under bust/waist/hips
    if "bust_in" not in phys and phys.get("bust") is not None:
        phys["bust_in"] = phys["bust"]
    if "waist_in" not in phys and phys.get("waist") is not None:
        phys["waist_in"] = phys["waist"]
    if "hip_in" not in phys and phys.get("hips") is not None:
        phys["hip_in"] = phys["hips"]
    return phys


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--cohort",
        type=Path,
        default=ATLAS / "_intake_cohorts" / "top100_freeones_rank.json",
    )
    ap.add_argument("--atlas", type=Path, default=ATLAS)
    ap.add_argument(
        "--min-confidence",
        type=float,
        default=0.80,
        help="Highlight overturns at or above this confidence",
    )
    args = ap.parse_args()

    cohort = json.loads(args.cohort.read_text(encoding="utf-8"))
    slugs = [m["slug"] for m in cohort.get("members") or []]

    per_slug = []
    action_counts = Counter()
    field_overturn = Counter()
    high = []

    for slug in slugs:
        path = latest_probe(metadata_root(slug, args.atlas) / "intake")
        if not path:
            continue
        probe = json.loads(path.read_text(encoding="utf-8"))
        probe["profile_physical"] = load_profile_physical(args.atlas, slug)
        scored = score_probe(probe)
        scored["probe_file"] = path.name
        per_slug.append(scored)
        for r in scored["recommendations"]:
            action_counts[r["action"]] += 1
            if r["action"] == "profile_likely_wrong":
                field_overturn[r["field"]] += 1
                if r["confidence"] >= args.min_confidence:
                    high.append({"slug": slug, **r})

    # Sort high-confidence overturns
    high.sort(key=lambda r: (-r["confidence"], r["slug"], r["field"]))

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    report = {
        "cohort": str(args.cohort),
        "built_at": datetime.now(timezone.utc).isoformat(),
        "rule": (
            "If 2+ intake sources agree (weighted) and PROFILE differs, "
            "action=profile_likely_wrong with confidence heuristic; "
            "3-way agreement ~0.88–0.95. Never auto-merge."
        ),
        "weights": {"iafd": 1.25, "freeones": 1.0, "boobpedia": 0.75, "babepedia": 0.70},
        "n_scored": len(per_slug),
        "action_totals": dict(action_counts),
        "overturn_by_field": dict(field_overturn.most_common()),
        "high_confidence_overturns": high,
        "high_confidence_threshold": args.min_confidence,
        "slugs": per_slug,
    }

    out_dir = args.atlas / "_intake_cohorts"
    out_dir.mkdir(parents=True, exist_ok=True)
    latest_json = out_dir / "CONFIDENCE_REPORT_latest.json"
    latest_md = out_dir / "CONFIDENCE_REPORT_latest.md"
    stamped = out_dir / f"CONFIDENCE_REPORT_{stamp}.json"
    latest_json.write_text(json.dumps(report, indent=2), encoding="utf-8")
    stamped.write_text(json.dumps(report, indent=2), encoding="utf-8")

    lines = [
        "# Intake consensus confidence report",
        "",
        f"When: `{report['built_at']}`",
        f"Cohort: `{Path(args.cohort).name}` — **{report['n_scored']}** slugs",
        "",
        "## Rule",
        "",
        report["rule"],
        "",
        "| Source | Weight |",
        "|---|---|",
        "| IAFD | 1.25 |",
        "| FreeOnes | 1.00 |",
        "| Boobpedia | 0.75 |",
        "| Babepedia | 0.70 |",
        "",
        "Confidence (PROFILE disagrees with consensus):",
        "",
        "- **2 sources** agree → ~0.72–0.82 (higher if FO/IAFD + stable field)",
        "- **3 sources** agree → ~0.88–0.95",
        "- Cap **0.95** — human review still required before PROFILE merge",
        "",
        "## Totals",
        "",
        f"- `profile_likely_wrong`: **{action_counts.get('profile_likely_wrong', 0)}**",
        f"- `null_fill`: **{action_counts.get('null_fill', 0)}**",
        f"- `confirm` (PROFILE already matches consensus): **{action_counts.get('confirm', 0)}**",
        "",
        "### Overturns by field",
        "",
    ]
    for k, v in field_overturn.most_common():
        lines.append(f"- `{k}`: {v}")
    lines += [
        "",
        f"## High-confidence PROFILE likely wrong (p >= {args.min_confidence})",
        "",
        f"Count: **{len(high)}**",
        "",
        "| slug | field | PROFILE | recommended | n | sources | p |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in high[:80]:
        lines.append(
            f"| `{r['slug']}` | `{r['field']}` | {r['profile']!r} | {r['recommended']!r} | "
            f"{r['n_agree']} | {', '.join(r['agreeing_sources'])} | **{r['confidence']}** |"
        )
    if len(high) > 80:
        lines.append(f"| … | ({len(high) - 80} more in JSON) | | | | | |")

    # Per-slug max overturn
    lines += ["", "## Slugs with strongest overturn signal", ""]
    ranked = sorted(
        per_slug,
        key=lambda s: -s["summary"]["max_overturn_confidence"],
    )
    lines += [
        "| slug | sources | overturns | max p | high-p fields |",
        "|---|---|---|---|---|",
    ]
    for s in ranked[:40]:
        if s["summary"]["max_overturn_confidence"] < 0.72:
            continue
        fields = [
            f"{r['field']}({r['confidence']})"
            for r in s["summary"]["high_confidence_overturns"]
        ]
        lines.append(
            f"| `{s['slug']}` | {', '.join(s['sources_ok'])} | "
            f"{s['summary']['profile_likely_wrong']} | "
            f"**{s['summary']['max_overturn_confidence']}** | "
            f"{', '.join(fields) or '—'} |"
        )

    lines += [
        "",
        "## Next",
        "",
        "Review high-p rows; merge only after human accept (same as Peta height 170). "
        "IAFD still missing for this cohort — adding IAFD will raise confidence on height.",
        "",
    ]
    text = "\n".join(lines)
    latest_md.write_text(text, encoding="utf-8")
    (out_dir / f"CONFIDENCE_REPORT_{stamp}.md").write_text(text, encoding="utf-8")
    try:
        print(text)
    except UnicodeEncodeError:
        print(text.encode("ascii", "replace").decode("ascii"))
    print(f"\nWrote {latest_md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
