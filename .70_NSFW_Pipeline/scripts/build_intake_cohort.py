#!/usr/bin/env python3
"""Build Atlas intake test cohorts (top-N by FreeOnes rank from MASTER sidecars)."""
from __future__ import annotations

import argparse
import csv
import json
import re
from datetime import datetime, timezone
from pathlib import Path

ATLAS = Path(r"D:\.101_Persona_Metadata_Atlas")
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from comfyui_harness.atlas_profile_paths import canonical_profile_files, profile_metadata_path, metadata_root, profiles_root
PERFORMER_RANK = Path(
    r"D:\.000_AI\.70_NSFW_Pipeline\agents\results\performer_rank\performer_rank.csv"
)
OUT_DIR = ATLAS / "_intake_cohorts"


def _slugify(name: str) -> str:
    s = name.strip().lower()
    s = re.sub(r"[^\w\s-]", "", s)
    s = re.sub(r"[\s-]+", "_", s)
    return s.strip("_")


def load_fo_ranks(atlas: Path) -> list[dict]:
    rows: list[dict] = []
    for profile in canonical_profile_files(atlas):
        slug = profile.parent.parent.parent.name
        p = profile.parent.parent.parent
        master = metadata_root(slug, atlas) / "derived" / f"{slug}_MASTER.json"
        if not master.is_file() or not profile.is_file():
            continue
        try:
            d = json.loads(master.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        fo = d.get("freeones") or {}
        rank_raw = fo.get("rank")
        if rank_raw is None:
            continue
        s = str(rank_raw).replace(",", "").strip()
        if not re.fullmatch(r"\d+", s):
            continue
        rank = int(s)
        try:
            phys = (json.loads(profile.read_text(encoding="utf-8")).get("physical") or {})
        except json.JSONDecodeError:
            phys = {}
        # Prefer /bio URL for probe
        url = fo.get("url") or fo.get("profile_url") or ""
        if url and "freeones.com" in url and "/bio" not in url:
            url = url.rstrip("/") + "/bio"
        rows.append(
            {
                "slug": slug,
                "freeones_rank": rank,
                "freeones_followers": fo.get("followers"),
                "freeones_url": url or None,
                "cup_size_class": phys.get("cup_size_class"),
                "height_cm": phys.get("height_cm"),
                "has_external_links": (metadata_root(slug, atlas) / "profile" / "external_links.json").is_file(),
            }
        )
    rows.sort(key=lambda r: (r["freeones_rank"], r["slug"]))
    return rows


def load_composite_top(atlas: Path, path: Path, n: int) -> list[dict]:
    if not path.is_file():
        return []
    out: list[dict] = []
    with path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            name = (row.get("name") or "").strip()
            slug = _slugify(name)
            if not profile_metadata_path(slug, "CHARACTER_PROFILE.json", atlas).is_file():
                # try without punctuation variants already in slugify
                continue
            out.append(
                {
                    "slug": slug,
                    "display_name": name,
                    "composite_rank": int(row["rank"]),
                    "composite": float(row.get("composite") or 0),
                    "total_scenes": int(row.get("total_scenes") or 0),
                }
            )
            if len(out) >= n:
                break
    return out


def write_cohort(
    *,
    cohort_id: str,
    title: str,
    method: str,
    members: list[dict],
    fixtures: list[str],
    out_dir: Path,
) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    # Ensure fixtures present (e.g. peta_jensen teaching case)
    slugs = {m["slug"] for m in members}
    extra = []
    for slug in fixtures:
        if slug not in slugs and profile_metadata_path(slug, "CHARACTER_PROFILE.json", ATLAS).is_file():
            extra.append({"slug": slug, "fixture": True, "note": "teaching / reviewed merge"})
    payload = {
        "cohort_id": cohort_id,
        "title": title,
        "method": method,
        "built_at": datetime.now(timezone.utc).isoformat(),
        "count": len(members),
        "fixture_slugs": [e["slug"] for e in extra],
        "members": members,
        "fixtures": extra,
        "probe_hint": (
            "python scripts/atlas_source_probe.py --slug <slug>  "
            "# or: python scripts/atlas_source_probe.py --cohort "
            f"_intake_cohorts/{cohort_id}.json --limit 10"
        ),
    }
    out = out_dir / f"{cohort_id}.json"
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    lines = [
        f"# {title}",
        "",
        f"Built: `{payload['built_at']}`",
        f"Method: {method}",
        f"Members: **{len(members)}** (+ {len(extra)} fixtures)",
        "",
        "## Probe (intake test)",
        "",
        "```text",
        "cd D:\\.000_AI\\.70_NSFW_Pipeline",
        f"python scripts/atlas_source_probe.py --cohort ../.101_Persona_Metadata_Atlas/_intake_cohorts/{cohort_id}.json --limit 10",
        "```",
        "",
        "Probe writes `{slug}/metadata/intake/probe_*.json` only — no PROFILE merge.",
        "",
        "## Members",
        "",
        "| # | slug | FO rank | cup_size_class | height_cm |",
        "|---|---|---|---|---|",
    ]
    for i, m in enumerate(members, 1):
        lines.append(
            f"| {i} | `{m['slug']}` | {m.get('freeones_rank', m.get('composite_rank', ''))} | "
            f"{m.get('cup_size_class') or '—'} | {m.get('height_cm') or '—'} |"
        )
    if extra:
        lines += ["", "## Fixtures (always include in smoke)", ""]
        for e in extra:
            lines.append(f"- `{e['slug']}` — {e.get('note')}")
    (out_dir / f"{cohort_id}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--top", type=int, default=100)
    ap.add_argument("--atlas", type=Path, default=ATLAS)
    ap.add_argument("--out-dir", type=Path, default=OUT_DIR)
    args = ap.parse_args()

    fo = load_fo_ranks(args.atlas)
    top_fo = fo[: args.top]
    path = write_cohort(
        cohort_id=f"top{args.top}_freeones_rank",
        title=f"Top {args.top} Atlas slugs by FreeOnes rank (MASTER)",
        method=(
            "Sort ascending freeones.rank from {slug}_MASTER.json where rank parses as int; "
            "require CHARACTER_PROFILE.json. Lower FO rank = more popular on FreeOnes. "
            "Ranks are scraped snapshots — refresh MASTER/FO before treating as live chart."
        ),
        members=top_fo,
        fixtures=["peta_jensen", "addison_ivy"],
        out_dir=args.out_dir,
    )
    print(f"Wrote {path} ({len(top_fo)} members; FO ranks available: {len(fo)})")

    comp = load_composite_top(args.atlas, PERFORMER_RANK, args.top)
    if comp:
        path2 = write_cohort(
            cohort_id=f"top{args.top}_library_composite",
            title=f"Top {args.top} by library composite (performer_rank.csv)",
            method=(
                "Map performer_rank.csv display names → slugs present in Atlas; "
                "composite from scenes/galleries/video index (training curation), "
                "not FreeOnes chart position."
            ),
            members=comp,
            fixtures=["peta_jensen"],
            out_dir=args.out_dir,
        )
        print(f"Wrote {path2} ({len(comp)} members)")

    # Index
    index = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "primary_intake_test": f"top{args.top}_freeones_rank",
        "cohorts": [
            f"top{args.top}_freeones_rank",
            f"top{args.top}_library_composite" if comp else None,
        ],
        "notes": [
            "Use freeones_rank cohort for studio_credited Meta intake probe tests",
            "library_composite is denser scene/gallery signal — secondary",
            "addison_ivy fixture is social_first counter-example (FO often missing)",
        ],
    }
    index["cohorts"] = [c for c in index["cohorts"] if c]
    (args.out_dir / "README.md").write_text(
        "# Intake test cohorts\n\n"
        f"Primary for Meta probe soak: **`{index['primary_intake_test']}.json`**\n\n"
        "Rebuild: `python D:/.000_AI/.70_NSFW_Pipeline/scripts/build_intake_cohort.py --top 100`\n",
        encoding="utf-8",
    )
    (args.out_dir / "index.json").write_text(json.dumps(index, indent=2), encoding="utf-8")
    print(f"Wrote {args.out_dir / 'index.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
