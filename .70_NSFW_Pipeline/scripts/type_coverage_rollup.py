"""Atlas warehouse × Type Book × character CARD coverage map.

Does not invent types. Surfaces which Q×Soft×WHR cells Atlas fills,
which type packs claim them, and which Reproduction Cards attach.

Usage:
  python scripts/type_coverage_rollup.py           # print + write MD
  python scripts/type_coverage_rollup.py --json    # also write summary JSON
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from db_paths import ATLAS_AURORA_METRICS_DB  # noqa: E402

PIPELINE = Path(__file__).resolve().parents[1]
TYPES_DIR = PIPELINE / "manual_analysis" / "characters" / "types"
CHARS_DIR = PIPELINE / "manual_analysis" / "characters"
OUT_MD = TYPES_DIR / "TYPE_COVERAGE_ROLLUP.md"
OUT_JSON = TYPES_DIR / "type_coverage_summary.json"

Q_ORDER = ("Q1", "Q2", "Q3", "Q4")
SOFT_ORDER = ("small", "medium", "large", "very_large")
WHR_ORDER = (
    "elite_natural",
    "athletic",
    "standard_natural",
    "enhanced",
    "extreme_fantasy",
)


def _soft_from_type(t: dict) -> str | None:
    ht = t.get("human_targets") or {}
    if ht.get("taxonomy_soft_size"):
        return str(ht["taxonomy_soft_size"]).strip().lower()
    size = ((t.get("prompt") or {}).get("size") or "").lower()
    for band in ("very large", "very_large", "large", "medium", "small"):
        if band.replace("_", " ") in size or band in size:
            return "very_large" if "very" in band else band.replace(" ", "_")
    return None


def load_types() -> list[dict]:
    packs = []
    for path in sorted(TYPES_DIR.glob("*/type.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        aur = data.get("aurora") or {}
        soft = _soft_from_type(data)
        packs.append(
            {
                "id": data.get("id") or path.parent.name,
                "path": f"types/{path.parent.name}",
                "status": data.get("status") or "draft",
                "phase": data.get("phase"),
                "parent_corner": data.get("parent_corner"),
                "quadrants": list(
                    aur.get("allowed_quadrants")
                    or ([aur.get("default_quadrant")] if aur.get("default_quadrant") else [])
                ),
                "default_quadrant": aur.get("default_quadrant"),
                "soft_size": soft,
                "hang_policy": (data.get("prompt") or {}).get("hang_policy")
                or (data.get("human_targets") or {}).get("hang_policy"),
                "whr_tier_aim": aur.get("whr_tier_aim"),
                "role": data.get("role") or "",
            }
        )
    return packs


def load_characters() -> list[dict]:
    rows = []
    for path in sorted(CHARS_DIR.glob("*/character.json")):
        if path.parent.name == "types":
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        aur = data.get("aurora") or {}
        ck = data.get("checkpoint_cast") or {}
        rows.append(
            {
                "slug": data.get("slug") or path.parent.name,
                "display_name": data.get("display_name") or path.parent.name,
                "body_type_ref": data.get("body_type_ref"),
                "quadrant": aur.get("quadrant"),
                "soft_size_warehouse": aur.get("soft_size"),
                "whr_tier": aur.get("tier"),
                "soft_size_phrase": ck.get("soft_size_phrase"),
                "soft_size_band": ck.get("soft_size_band"),
                "silhouette_pos": ck.get("silhouette_pos") or "",
                "has_card": (path.parent / "CARD.md").is_file(),
            }
        )
    return rows


def load_warehouse(db: Path) -> list[dict]:
    if not db.is_file():
        raise SystemExit(
            f"Missing {db}. Run: python scripts/atlas_aurora_warehouse.py --write"
        )
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    rows = [
        dict(r)
        for r in con.execute(
            "SELECT slug, name, has_bwh, quadrant, soft_size, whr_tier, "
            "natural_hang_affinity, bwh, cup_letter FROM metrics"
        )
    ]
    con.close()
    return rows


def types_for_cell(types: list[dict], q: str, soft: str) -> list[dict]:
    hits = []
    for t in types:
        if t["phase"] == 2:
            continue  # specialists listed separately
        qs = [x for x in t["quadrants"] if x]
        if q not in qs:
            continue
        if t["soft_size"] and soft and t["soft_size"] != soft:
            # medium type may also cover small on Q3 lean prior — still gap flag
            continue
        hits.append(t)
    return hits


def char_type_mismatch(ch: dict, type_by_path: dict[str, dict]) -> str | None:
    ref = ch.get("body_type_ref")
    if not ref:
        # Empty is correct when no directional pack matches graded cast
        return "untyped"
    t = type_by_path.get(ref) or type_by_path.get(ref.replace("\\", "/"))
    if not t:
        return "missing_type_pack"
    cq = ch.get("quadrant")
    if cq and t["quadrants"] and cq not in t["quadrants"]:
        return f"q_mismatch char={cq} type={t['default_quadrant']}"
    return None


def issue_label(ch: dict) -> str:
    m = ch.get("mismatch")
    if m is None or m == "ok":
        return "ok"
    if m == "untyped":
        nearest = ch.get("nearest_types") or []
        if not nearest:
            return "untyped (no pack for warehouse cell)"
        return f"untyped — nearest `{nearest[0]}` may not match graded cast"
    return m


def build(db: Path) -> dict:
    types = load_types()
    chars = load_characters()
    warehouse = load_warehouse(db)
    with_bwh = [r for r in warehouse if r.get("has_bwh")]
    type_by_path = {t["path"]: t for t in types}
    type_by_id = {t["id"]: t for t in types}

    # Q × Soft cell counts (BWH only)
    cell = Counter()
    cell_whr = defaultdict(Counter)
    for r in with_bwh:
        q = r.get("quadrant") or "unknown"
        soft = r.get("soft_size") or "unknown"
        cell[(q, soft)] += 1
        if r.get("whr_tier"):
            cell_whr[(q, soft)][r["whr_tier"]] += 1

    # Coverage rows
    coverage = []
    gaps = []
    for q in Q_ORDER:
        for soft in SOFT_ORDER:
            n = cell.get((q, soft), 0)
            hits = types_for_cell(types, q, soft)
            # baseline also claims Q3 medium (and is directional)
            status = "covered" if hits else "gap"
            if hits and all(h["status"] == "draft" for h in hits):
                status = "weak"  # pack exists but not directional
            row = {
                "quadrant": q,
                "soft_size": soft,
                "atlas_count": n,
                "types": [h["path"] for h in hits],
                "type_status": [h["status"] for h in hits],
                "coverage": status if n else "empty",
                "top_whr": cell_whr[(q, soft)].most_common(3),
            }
            coverage.append(row)
            if n >= 20 and status in ("gap", "weak"):
                gaps.append(row)

    # Character attach
    char_rows = []
    for ch in chars:
        mismatch = char_type_mismatch(ch, type_by_path)
        nearest = []
        if ch.get("quadrant") and ch.get("soft_size_warehouse"):
            nearest = [
                t["path"]
                for t in types_for_cell(
                    types, ch["quadrant"], ch["soft_size_warehouse"]
                )
            ]
        # graded Soft band may differ from warehouse (Kay: warehouse large → prompt full/medium)
        graded_soft = ch.get("soft_size_band")
        char_rows.append(
            {
                **ch,
                "mismatch": mismatch,
                "nearest_types": nearest,
                "graded_soft_band": graded_soft,
            }
        )

    # used_by reverse index
    used_by = defaultdict(list)
    for ch in chars:
        ref = ch.get("body_type_ref")
        if ref:
            used_by[ref].append(ch["slug"])

    # Next Phase-1 priority: largest Atlas mass among weak/gap corners that Type Book owns
    phase1_ids = {
        "slim_natural_medium",
        "bust_dominant_full",
        "balanced_curvy",
        "hip_dominant_curvy",
        "baseline_average",
    }
    priority = []
    for t in types:
        if t["id"] not in phase1_ids and t["phase"] != 0:
            if t["phase"] != 1:
                continue
        q = t["default_quadrant"]
        soft = t["soft_size"]
        n = cell.get((q, soft), 0) if q and soft else 0
        priority.append(
            {
                "type": t["path"],
                "status": t["status"],
                "phase": t["phase"],
                "quadrant": q,
                "soft_size": soft,
                "atlas_cell_count": n,
                "action": (
                    "hold — already directional"
                    if t["status"] in ("directional", "keeper")
                    else "fix recipe before new types"
                    if t["status"] == "draft"
                    else t["status"]
                ),
            }
        )
    priority.sort(key=lambda r: (-(r["status"] == "draft"), -r["atlas_cell_count"]))

    hang_n = sum(1 for r in with_bwh if r.get("natural_hang_affinity"))

    return {
        "generated_at": date.today().isoformat(),
        "warehouse_db": str(db),
        "profiles_bwh": len(with_bwh),
        "profiles_total": len(warehouse),
        "types": types,
        "coverage": coverage,
        "priority_gaps": sorted(gaps, key=lambda r: -r["atlas_count"]),
        "characters": char_rows,
        "used_by": dict(used_by),
        "phase1_priority": priority,
        "natural_hang_affinity": hang_n,
        "by_quadrant": dict(Counter(r.get("quadrant") for r in with_bwh if r.get("quadrant"))),
        "by_soft": dict(
            Counter((r.get("soft_size") or "unknown") for r in with_bwh)
        ),
        "type_by_id": {k: v["path"] for k, v in type_by_id.items()},
    }


def render_md(data: dict) -> str:
    lines = [
        "# Type coverage rollup",
        "",
        f"Generated **{data['generated_at']}** from "
        f"`atlas_aurora_metrics.db` (**{data['profiles_bwh']}** BWH / "
        f"{data['profiles_total']} profiles) × "
        f"[`types/`](.) × character `body_type_ref`.",
        "",
        "Script: `python scripts/type_coverage_rollup.py`",
        "",
        "This is a **coverage map**, not a new type library. "
        "Do not invent Phase 2/3 packs until Phase 1 corners are `directional`.",
        "",
        "## Type library status",
        "",
        "| Type | Phase | Status | Q | Soft | Hang | Atlas cell (Q×Soft) |",
        "|---|---|---|---|---|---|---|",
    ]
    cell_lookup = {(r["quadrant"], r["soft_size"]): r["atlas_count"] for r in data["coverage"]}
    for t in data["types"]:
        q = t.get("default_quadrant") or "—"
        soft = t.get("soft_size") or "—"
        n = cell_lookup.get((q, soft), 0) if q != "—" and soft != "—" else "—"
        lines.append(
            f"| [`{t['path']}`]({t['id']}/) | {t.get('phase')} | **{t['status']}** | "
            f"{q} | `{soft}` | {t.get('hang_policy') or '—'} | {n} |"
        )

    lines += [
        "",
        f"Natural Hang affinity (warehouse heuristic): **{data['natural_hang_affinity']}** "
        "→ covered by [`types/natural_hang`](natural_hang/) (keeper).",
        "",
        "## Atlas Q × Soft Size → type pack",
        "",
        "| Q | Soft | Atlas n | Coverage | Type packs | Top WHR |",
        "|---|---|---|---|---|---|",
    ]
    for r in data["coverage"]:
        if r["atlas_count"] == 0 and r["coverage"] == "empty":
            continue
        packs = ", ".join(f"`{p}`" for p in r["types"]) or "—"
        whr = ", ".join(f"{k}:{v}" for k, v in r["top_whr"]) or "—"
        flag = r["coverage"]
        if flag == "gap":
            flag = "**gap**"
        elif flag == "weak":
            flag = "**weak** (draft only)"
        lines.append(
            f"| {r['quadrant']} | `{r['soft_size']}` | {r['atlas_count']} | "
            f"{flag} | {packs} | {whr} |"
        )

    lines += [
        "",
        "## Priority (fix before inventing types)",
        "",
        "Largest Atlas mass among Type Book Phase 0–1 packs still `draft`, then other weak/gap cells ≥20.",
        "",
        "| Priority | Item | Atlas n | Action |",
        "|---|---|---|---|",
    ]
    rank = 1
    for p in data["phase1_priority"]:
        if p["status"] != "draft":
            continue
        lines.append(
            f"| {rank} | `{p['type']}` ({p['quadrant']}/{p['soft_size']}) | "
            f"{p['atlas_cell_count']} | {p['action']} |"
        )
        rank += 1
    for g in data["priority_gaps"]:
        if g["types"]:
            continue  # already in phase1 draft list
        lines.append(
            f"| {rank} | {g['quadrant']}/`{g['soft_size']}` — **no pack** | "
            f"{g['atlas_count']} | hold — only after parent Q corner is directional |"
        )
        rank += 1

    lines += [
        "",
        "## Character CARDs vs `body_type_ref`",
        "",
        "| Character | CARD | Warehouse Q/Soft/WHR | Graded Soft | `body_type_ref` | Issue | Nearest pack |",
        "|---|---|---|---|---|---|---|",
    ]
    for ch in data["characters"]:
        wh = (
            f"{ch.get('quadrant') or '—'}/"
            f"`{ch.get('soft_size_warehouse') or '—'}`/"
            f"{ch.get('whr_tier') or '—'}"
        )
        nearest = ", ".join(f"`{p}`" for p in ch.get("nearest_types") or []) or "—"
        issue = issue_label(ch)
        if issue != "ok" and not issue.startswith("untyped"):
            issue = f"**{issue}**"
        elif issue.startswith("untyped"):
            issue = f"*{issue}*"
        lines.append(
            f"| `{ch['slug']}` | {'yes' if ch.get('has_card') else 'no'} | {wh} | "
            f"`{ch.get('soft_size_phrase') or ch.get('graded_soft_band') or '—'}` | "
            f"`{ch.get('body_type_ref') or '—'}` | {issue} | {nearest} |"
        )

    lines += [
        "",
        "### Attach rules",
        "",
        "- `body_type_ref` must match character **graded** cast, not only warehouse Q.",
        "- Warehouse Soft `large` + graded Soft `full`/`medium` (Kay) is a known overshoot pattern — "
        "do not force `hip_dominant_curvy` just because Q4.",
        "- Empty nearest pack = **coverage gap**; leave ref empty until a directional type exists.",
        "",
        "## Recommended next step",
        "",
    ]
    drafts = [p for p in data["phase1_priority"] if p["status"] == "draft"]
    if drafts:
        # Prefer draft corners whose cell is not already covered by a directional sibling
        covered_cells = {
            (r["quadrant"], r["soft_size"])
            for r in data["coverage"]
            if r["coverage"] == "covered"
        }
        primary = None
        for p in drafts:
            cell = (p["quadrant"], p["soft_size"])
            if cell not in covered_cells:
                primary = p
                break
        if primary is None:
            primary = drafts[0]
            note = (
                f" (cell already has a directional sibling — differentiate or merge "
                f"`{primary['type']}`, don’t invent a new Soft band)"
            )
        else:
            note = ""
        lines.append(
            f"1. Loudest unfinished corner: **`{primary['type']}`** "
            f"({primary['quadrant']}/`{primary['soft_size']}`, "
            f"Atlas cell ≈ {primary['atlas_cell_count']}){note}."
        )
        lines.append(
            "2. Re-queue `type_coverage_board` for that type only; promote to `directional` "
            "before adding named Phase 2 packs."
        )
    # Biggest true gap with no pack at all
    bare = [g for g in data["priority_gaps"] if not g["types"]]
    if bare:
        g = bare[0]
        lines.append(
            f"3. Largest **no-pack** cell: {g['quadrant']}/`{g['soft_size']}` "
            f"(n={g['atlas_count']}) — hold until parent Q corner is directional."
        )
    mismatches = [
        c
        for c in data["characters"]
        if c.get("mismatch") not in (None, "ok", "untyped")
    ]
    if mismatches:
        lines.append(
            "4. Fix character `body_type_ref` mismatches (clear wrong refs; do not invent types)."
        )
    untyped = [c for c in data["characters"] if c.get("mismatch") == "untyped"]
    if untyped:
        slugs = ", ".join(f"`{c['slug']}`" for c in untyped)
        lines.append(
            f"4. Untyped CARDs ({slugs}): leave empty until a directional type matches "
            "**graded** cast — do not auto-attach warehouse nearest."
        )
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db", type=Path, default=ATLAS_AURORA_METRICS_DB)
    ap.add_argument("--json", action="store_true", help="Write type_coverage_summary.json")
    ap.add_argument("--stdout", action="store_true", help="Print MD to stdout")
    args = ap.parse_args()

    data = build(args.db)
    md = render_md(data)
    OUT_MD.write_text(md, encoding="utf-8")
    print(f"Wrote {OUT_MD}")

    if args.json:
        # strip non-serializable / keep lean
        slim = {
            k: data[k]
            for k in (
                "generated_at",
                "warehouse_db",
                "profiles_bwh",
                "profiles_total",
                "coverage",
                "priority_gaps",
                "characters",
                "used_by",
                "phase1_priority",
                "natural_hang_affinity",
                "by_quadrant",
                "by_soft",
            )
        }
        slim["types"] = [
            {k: t[k] for k in ("id", "path", "status", "phase", "default_quadrant", "soft_size", "hang_policy")}
            for t in data["types"]
        ]
        OUT_JSON.write_text(json.dumps(slim, indent=2), encoding="utf-8")
        print(f"Wrote {OUT_JSON}")

    if args.stdout:
        print(md)

    # brief console summary
    gaps = data["priority_gaps"]
    print(
        f"BWH={data['profiles_bwh']} · types={len(data['types'])} · "
        f"chars={len(data['characters'])} · priority_gaps={len(gaps)}"
    )
    for g in gaps[:5]:
        print(f"  gap/weak {g['quadrant']}/{g['soft_size']} n={g['atlas_count']} → {g['types'] or 'NO PACK'}")
    for ch in data["characters"]:
        if ch.get("mismatch") and ch["mismatch"] != "ok":
            print(f"  char {ch['slug']}: {ch['mismatch']} (ref={ch.get('body_type_ref')})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
