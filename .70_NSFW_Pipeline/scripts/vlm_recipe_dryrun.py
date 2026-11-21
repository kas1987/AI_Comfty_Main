#!/usr/bin/env python3
"""Dry-run: NSFWVision JSON extract → Micro tags → PromptRecipe (no queue)."""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

_PIPELINE = Path(__file__).resolve().parents[1]
_HUB = _PIPELINE.parent
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))

from comfyui_harness.tag_map import dry_run_observation
from comfyui_harness.vision_extract import (
    extract_observation,
    is_wet_context,
    observation_from_dict,
    parse_observation_json,
)

KEEPERS = _HUB / ".20_Matrix_Seeds" / "keepers"
RUNS = _HUB / "Models" / "vision_language" / "runs"

# Wet keepers that must not emit high-risk fluid act tags.
WET_HARD_NEGATIVE_PATHS = {
    "lived_in/v1_bath_softer_hang_v18.png",
    "lived_in/v1_pool_wet_hang_v17.png",
}

PARITY_EXPECT = {
    "kira_act_prefs/kira_queen_act_prefs_board_crp_v17_A0_co_00_00_kira_queen_s130100_00001_.png": {
        "expect_any": ["Brunette", "Lingerie", "Long Hair", "blue eyes"],
        "forbid": ["Cum On Face", "Nude"],
    },
    "kira_act_prefs/kira_queen_act_prefs_board_crp_v17_A2_fa_00_00_kira_queen_s130100_00001_.png": {
        "expect_any": ["Cum On Face", "Nude", "Brunette"],
        "forbid": ["Lingerie"],
    },
    "natural_hang_1p3/H01_lean_kira_v17.png": {
        "expect_any": ["Brunette", "Long Hair", "blue eyes"],
        "forbid": [],
    },
}


def list_images(root: Path) -> list[Path]:
    exts = {".png", ".jpg", ".jpeg", ".webp"}
    return sorted(p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in exts)


def parity_score(positive: str, expect: dict) -> dict:
    pos_l = positive.lower()
    hits = [t for t in expect.get("expect_any") or [] if t.lower() in pos_l]
    missed = [t for t in expect.get("expect_any") or [] if t.lower() not in pos_l]
    hallu = [t for t in expect.get("forbid") or [] if t.lower() in pos_l]
    return {
        "hits": hits,
        "missed_expected": missed,
        "hallucinated": hallu,
        "hit_count": len(hits),
        "miss_count": len(missed),
        "hallucination_count": len(hallu),
    }


def write_reports(
    rows: list[dict],
    stamp: str,
    *,
    dual_pass: bool,
) -> tuple[Path, Path]:
    RUNS.mkdir(parents=True, exist_ok=True)
    out_json = RUNS / f"extract_keepers_{stamp}.json"
    out_md = RUNS / f"extract_keepers_{stamp}.md"
    payload = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "keepers_root": str(KEEPERS),
        "provisional": True,
        "dual_pass": dual_pass,
        "n": len(rows),
        "rows": rows,
    }
    out_json.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    ok = sum(1 for r in rows if r.get("ok"))
    wet_fp = [
        r["image"]
        for r in rows
        if r.get("ok")
        and (
            r.get("image") in WET_HARD_NEGATIVE_PATHS
            or (r.get("observation") or {}).get("setting") in {"bath", "pool", "shower"}
        )
        and (r.get("map") or {}).get("high_risk_act_tags")
    ]
    lines = [
        "# VLM → taxonomy → PromptRecipe dry-run (keepers)",
        "",
        f"When: {payload['created_at']}",
        f"Root: `{KEEPERS}`",
        f"Valid JSON: **{ok}/{len(rows)}** · dual_pass={dual_pass} · provisional (not Score Evidence)",
        f"Wet high-risk fluid FPs: **{len(wet_fp)}**"
        + (f" (`{', '.join(wet_fp)}`)" if wet_fp else ""),
        "",
        "| Image | OK | Setting | High-risk act | Unmapped | POS preview |",
        "|---|---|---|---|---|---|",
    ]
    for r in rows:
        img = r.get("image", "")
        um = ", ".join((r.get("map") or {}).get("unmapped") or []) or "—"
        hr = ", ".join((r.get("map") or {}).get("high_risk_act_tags") or []) or "—"
        setting = (r.get("observation") or {}).get("setting") or "—"
        pos = (r.get("positive") or "").replace("|", "\\|")
        if len(pos) > 100:
            pos = pos[:97] + "..."
        lines.append(
            f"| `{img}` | {r.get('ok')} | {setting} | {hr} | {um} | `{pos}` |"
        )
    lines += ["", "## Details", ""]
    for r in rows:
        lines += [f"### `{r.get('image')}`", ""]
        if r.get("error"):
            lines += [f"ERROR: `{r['error']}`", ""]
            continue
        obs = r.get("observation") or {}
        lines.append(
            f"- fields: hair={obs.get('hair_color')}/{obs.get('hair_length')}, "
            f"eyes={obs.get('eye_color')}, skin={obs.get('skin_tone')}, "
            f"clothing={obs.get('clothing')}, setting={obs.get('setting')}, "
            f"breast={obs.get('breast_size_band')}, "
            f"fluid={obs.get('fluid_present')}/{obs.get('fluid_region')} "
            f"(confirmed={obs.get('fluid_confirmed')}), pose=`{obs.get('pose')}`"
        )
        m = r.get("map") or {}
        lines.append(f"- subject tags: `{', '.join(m.get('subject_tags') or [])}`")
        lines.append(f"- act tags: `{', '.join(m.get('act_tags') or [])}`")
        lines.append(f"- high-risk act: `{m.get('high_risk_act_tags')}`")
        lines.append(f"- rejected: `{m.get('rejected')}`")
        lines.append(f"- unmapped: `{m.get('unmapped')}`")
        lines.append(f"- positive ({r.get('family')}): `{r.get('positive')}`")
        if r.get("parity"):
            p = r["parity"]
            lines.append(
                f"- parity: hits={p.get('hits')} missed={p.get('missed_expected')} "
                f"hallucinated={p.get('hallucinated')}"
            )
        lines.append("")

    parity_rows = [r for r in rows if r.get("parity")]
    if parity_rows:
        lines += ["## Parity", ""]
        total_h = sum(r["parity"]["hallucination_count"] for r in parity_rows)
        lines.append(
            f"Images with allowlist: {len(parity_rows)} · "
            f"forbidden-tag hits: **{total_h}**"
        )
        gate = "PASS" if total_h <= 2 * len(parity_rows) else "FAIL"
        lines.append(f"Parity gate: **{gate}**")
        lines.append("")

    lines += ["## Wet fluid FP gate", ""]
    wet_gate = "PASS" if not wet_fp else "FAIL"
    lines.append(f"High-risk fluid tags on wet keepers: **{len(wet_fp)}** · **{wet_gate}**")
    lines.append("")

    out_md.write_text("\n".join(lines), encoding="utf-8")
    return out_json, out_md


def run_live(args: argparse.Namespace) -> int:
    images = list_images(args.keepers)
    if not images:
        print(f"No images under {args.keepers}", file=sys.stderr)
        return 1
    print(
        f"Found {len(images)} images; model={args.model} "
        f"family={args.family} dual_pass={args.dual_pass}",
        flush=True,
    )
    rows: list[dict] = []
    for i, image in enumerate(images, 1):
        rel = str(image.relative_to(args.keepers)).replace("\\", "/")
        print(f"[{i}/{len(images)}] {rel}", flush=True)
        t0 = time.time()
        row: dict = {
            "image": rel,
            "path": str(image),
            "ok": False,
            "seconds": None,
            "family": args.family,
            "error": None,
        }
        try:
            obs = extract_observation(
                image,
                model=args.model,
                api=args.api,
                dual_pass=args.dual_pass,
                instruct_model=args.instruct_model,
            )
            dry = dry_run_observation(obs, family=args.family)
            row.update(dry)
            row["ok"] = True
            row["seconds"] = round(time.time() - t0, 2)
            if rel in PARITY_EXPECT:
                row["parity"] = parity_score(dry["positive"], PARITY_EXPECT[rel])
            hr = dry["map"].get("high_risk_act_tags") or []
            print(
                f"  {row['seconds']}s ok setting={obs.setting} "
                f"wet={is_wet_context(obs)} high_risk={hr}",
                flush=True,
            )
        except Exception as e:
            row["error"] = str(e)
            row["seconds"] = round(time.time() - t0, 2)
            print(f"  ERROR {e}", flush=True)
        rows.append(row)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_json, out_md = write_reports(rows, stamp, dual_pass=args.dual_pass)
    ok_n = sum(1 for r in rows if r.get("ok"))
    wet_fp = sum(
        1
        for r in rows
        if r.get("ok")
        and r.get("image") in WET_HARD_NEGATIVE_PATHS
        and (r.get("map") or {}).get("high_risk_act_tags")
    )
    print(f"\nValid JSON: {ok_n}/{len(rows)}")
    print(f"Wet high-risk FPs: {wet_fp}")
    print(f"Wrote {out_json}")
    print(f"Wrote {out_md}")
    if ok_n < max(1, int(0.875 * len(rows))):
        return 2
    if wet_fp:
        return 3
    return 0


def run_offline_fixture(path: Path, family: str) -> int:
    data = json.loads(path.read_text(encoding="utf-8"))
    if "observation" in data:
        obs = observation_from_dict(data["observation"])
    else:
        obs = parse_observation_json(json.dumps(data))
    out = dry_run_observation(obs, family=family)
    print(json.dumps(out, indent=2))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--keepers", type=Path, default=KEEPERS)
    ap.add_argument("--model", default="vlm-nsfw")
    ap.add_argument("--instruct-model", default="vlm-instruct")
    ap.add_argument("--api", default="http://127.0.0.1:1234/v1/chat/completions")
    ap.add_argument(
        "--family",
        default="bsy",
        choices=["bsy", "pony", "illustrious", "sdxl"],
    )
    ap.add_argument(
        "--dual-pass",
        action="store_true",
        help="Confirm fluid claims with vlm-instruct (both models must be loaded)",
    )
    ap.add_argument(
        "--from-json",
        type=Path,
        help="Offline: observation JSON file (skip LM Studio)",
    )
    args = ap.parse_args()
    if args.from_json:
        return run_offline_fixture(args.from_json, args.family)
    return run_live(args)


if __name__ == "__main__":
    raise SystemExit(main())
