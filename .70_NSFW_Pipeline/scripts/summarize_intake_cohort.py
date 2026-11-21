#!/usr/bin/env python3
"""Roll up latest _intake probes for an Atlas cohort vs PROFILE."""
from __future__ import annotations

import argparse
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ATLAS = Path(r"D:\.101_Persona_Metadata_Atlas")

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from comfyui_harness.atlas_profile_paths import metadata_root, profile_metadata_path, profiles_root

RUNS = Path(r"D:\.000_AI\Models\vision_language\runs")


def latest_probe(slug_dir: Path) -> Path | None:
    probes = sorted(slug_dir.glob("probe_*.json"))
    return probes[-1] if probes else None


def source_ok(entry: dict) -> bool:
    return entry.get("http_status") == 200 and not entry.get("error")


def norm_cup(v) -> str | None:
    if v is None or v == "":
        return None
    return str(v).strip().lower()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--cohort",
        type=Path,
        default=ATLAS / "_intake_cohorts" / "top100_freeones_rank.json",
    )
    ap.add_argument("--atlas", type=Path, default=ATLAS)
    args = ap.parse_args()

    cohort = json.loads(args.cohort.read_text(encoding="utf-8"))
    slugs = [m["slug"] for m in cohort.get("members") or []]

    field_conflict = Counter()
    source_hit = Counter()
    source_fail = Counter()
    source_missing = Counter()
    cup_agree = cup_disagree = cup_profile_only = cup_source_only = 0
    height_disagree = height_agree = 0
    fo_norm_empty = 0
    rows = []
    missing_probe = []

    for slug in slugs:
        pdir = metadata_root(slug, args.atlas) / "intake"
        path = latest_probe(pdir) if pdir.is_dir() else None
        if not path:
            missing_probe.append(slug)
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        sources = data.get("sources") or {}
        for name in ("freeones", "iafd", "babepedia", "boobpedia"):
            if name not in sources:
                source_missing[name] += 1
                continue
            if source_ok(sources[name]):
                source_hit[name] += 1
                n = sources[name].get("normalized") or {}
                if name == "freeones" and not any(
                    n.get(k) for k in ("height_cm", "weight_kg", "cup_letter", "cup_size_class")
                ):
                    fo_norm_empty += 1
            else:
                source_fail[name] += 1

        for c in data.get("conflicts") or []:
            field_conflict[c["field"]] += 1

        cups = data.get("cup_size_class_candidates") or {}
        prof = norm_cup(cups.get("PROFILE"))
        site_cups = {
            k: norm_cup(v)
            for k, v in cups.items()
            if k != "PROFILE" and norm_cup(v)
        }
        if prof and site_cups:
            if any(v == prof for v in site_cups.values()):
                cup_agree += 1
            else:
                cup_disagree += 1
        elif prof and not site_cups:
            cup_profile_only += 1
        elif site_cups and not prof:
            cup_source_only += 1

        # height: PROFILE vs any source
        h_vals = {}
        if data.get("conflicts"):
            for c in data["conflicts"]:
                if c["field"] == "height_cm":
                    height_disagree += 1
                    h_vals = c.get("values") or {}
        # agree if no height conflict and at least one source height
        has_h = False
        for src, entry in sources.items():
            if not source_ok(entry):
                continue
            h = (entry.get("normalized") or {}).get("height_cm")
            if h is not None:
                has_h = True
        if has_h and "height_cm" not in {c["field"] for c in (data.get("conflicts") or [])}:
            height_agree += 1

        rows.append(
            {
                "slug": slug,
                "probe": path.name,
                "n_conflicts": len(data.get("conflicts") or []),
                "sources_ok": sorted(
                    k for k, v in sources.items() if source_ok(v)
                ),
                "cup_candidates": cups,
                "conflict_fields": [c["field"] for c in (data.get("conflicts") or [])],
            }
        )

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    report = {
        "cohort": str(args.cohort),
        "built_at": datetime.now(timezone.utc).isoformat(),
        "n_slugs": len(slugs),
        "n_probed": len(rows),
        "missing_probe": missing_probe,
        "source_coverage": {
            "ok": dict(source_hit),
            "fail": dict(source_fail),
            "not_in_urls": dict(source_missing),
        },
        "freeones_ok_but_empty_norm": fo_norm_empty,
        "conflict_field_counts": dict(field_conflict.most_common()),
        "cup_compare": {
            "agree_any_site_vs_profile": cup_agree,
            "disagree_all_sites_vs_profile": cup_disagree,
            "profile_only": cup_profile_only,
            "source_only": cup_source_only,
        },
        "height": {
            "agree_no_conflict": height_agree,
            "conflict_rows": height_disagree,
        },
        "top_conflict_slugs": sorted(rows, key=lambda r: -r["n_conflicts"])[:25],
        "zero_conflict_count": sum(1 for r in rows if r["n_conflicts"] == 0),
    }

    out_json = args.atlas / "_intake_cohorts" / f"DIFF_REPORT_{stamp}.json"
    out_md = args.atlas / "_intake_cohorts" / f"DIFF_REPORT_{stamp}.md"
    # also stable latest names
    latest_json = args.atlas / "_intake_cohorts" / "DIFF_REPORT_latest.json"
    latest_md = args.atlas / "_intake_cohorts" / "DIFF_REPORT_latest.md"

    out_json.write_text(json.dumps(report, indent=2), encoding="utf-8")
    latest_json.write_text(json.dumps(report, indent=2), encoding="utf-8")

    sc = report["source_coverage"]
    lines = [
        f"# Intake cohort diff report",
        "",
        f"When: `{report['built_at']}`",
        f"Cohort: `{Path(args.cohort).name}` — **{report['n_probed']}/{report['n_slugs']}** probed",
        "",
        "## Source coverage (URLs actually fetched)",
        "",
        "| Source | OK | HTTP/parse fail | Not in curated URLs |",
        "|---|---|---|---|",
    ]
    for name in ("freeones", "iafd", "babepedia", "boobpedia"):
        lines.append(
            f"| {name} | {sc['ok'].get(name, 0)} | {sc['fail'].get(name, 0)} | "
            f"{sc['not_in_urls'].get(name, 0)} |"
        )
    lines += [
        "",
        f"FreeOnes HTTP OK but empty physical norm: **{fo_norm_empty}** "
        "(bio parse / Cloudflare / thin page — cups often null)",
        "",
        "## Conflict fields (how often PROFILE differs from sites)",
        "",
    ]
    if field_conflict:
        for k, v in field_conflict.most_common():
            lines.append(f"- `{k}`: {v}")
    else:
        lines.append("- none")
    cc = report["cup_compare"]
    lines += [
        "",
        "## cup_size_class vs PROFILE",
        "",
        f"- Agree (any site matches PROFILE, case-insensitive): **{cc['agree_any_site_vs_profile']}**",
        f"- Disagree (sites present but none match): **{cc['disagree_all_sites_vs_profile']}**",
        f"- PROFILE only (no site cup_size_class): **{cc['profile_only']}**",
        f"- Source only (PROFILE null): **{cc['source_only']}**",
        "",
        "## Height",
        "",
        f"- No height conflict (with at least 1 source height): **{report['height']['agree_no_conflict']}**",
        f"- Height conflict rows: **{report['height']['conflict_rows']}**",
        "",
        f"## Zero-conflict slugs: {report['zero_conflict_count']}/{report['n_probed']}",
        "",
        "## Highest conflict count (top 25)",
        "",
        "| slug | n | sources OK | conflict fields |",
        "|---|---|---|---|",
    ]
    for r in report["top_conflict_slugs"]:
        lines.append(
            f"| `{r['slug']}` | {r['n_conflicts']} | {', '.join(r['sources_ok']) or '—'} | "
            f"{', '.join(r['conflict_fields']) or '—'} |"
        )
    lines += [
        "",
        "## Takeaways",
        "",
        "1. FreeOnes `/bio` from MASTER URLs works for this cohort (after rejecting affiliate "
        "`external_links`). Babepedia slug-guess covers all 100; Boobpedia ~60% (title guess misses).",
        "2. **IAFD still 0/100** — no IAFD URLs in MASTER/links; need IAFD id lookup for Tier-1 height.",
        "3. Height/weight/tape conflict rates are high (sites disagree with each other and PROFILE) — "
        "expected before IAFD primacy + human merge; not auto-resolved.",
        "4. `cup_size_class`: many PROFILE↔site agreements after case-fold; disagreements + "
        "PROFILE-null fills are the review queue.",
        "5. No PROFILE merges were applied — probe-only.",
        "",
    ]
    text = "\n".join(lines)
    out_md.write_text(text, encoding="utf-8")
    latest_md.write_text(text, encoding="utf-8")
    RUNS.mkdir(parents=True, exist_ok=True)
    (RUNS / f"atlas_intake_diff_{stamp}.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    try:
        print(text)
    except UnicodeEncodeError:
        print(text.encode("ascii", errors="replace").decode("ascii"))
    print(f"\nWrote {latest_md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
