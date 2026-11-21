#!/usr/bin/env python3
"""Write per-wave VLM eval scorecard templates (+ optional live probe) for gallery waves."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

_PIPELINE = Path(__file__).resolve().parents[1]
_HUB = _PIPELINE.parent
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))

from comfyui_harness.gallery_observations import list_gallery_images
from comfyui_harness.gallery_waves import (
    DEFAULT_WAVES,
    WAVE_IDS,
    extract_waves_for_image,
    load_waves_contract,
    normalize_waves,
    parse_wave_list,
    validate_wave_payload,
)

RUNS = _HUB / "Models" / "vision_language" / "runs"

RUBRIC = """
| Metric | Meaning |
|---|---|
| Parse OK | Valid JSON / enum compliance after validate_wave_payload |
| Field accuracy | Human grade vs VLM (per key) — fill after review |
| Overclaim | Filled when should be unknown / empty |
| Poison | Forbidden tags (Ebony; fluid in W4; acts in W5) |
| Meta conflict quality | Real conflicts vs noise |
| Skip correctness | W5 skipped when no fluid; run when fluid present |
| Importance | Which fields help Char LoRA / act LoRA / PROFILE completion |
""".strip()


def write_scorecard(
    *,
    slug: str,
    waves: list[str],
    rows: list[dict],
    stamp: str,
    live: bool,
) -> Path:
    RUNS.mkdir(parents=True, exist_ok=True)
    path = RUNS / f"wave_eval_{slug}_{stamp}.md"
    contract = load_waves_contract()
    lines = [
        f"# Wave eval — `{slug}`",
        "",
        f"When: {datetime.now(timezone.utc).isoformat()}",
        f"Waves: `{','.join(waves)}` · live={live}",
        f"Contract: `{contract.get('schema_version')}`",
        "",
        "## Rubric",
        "",
        RUBRIC,
        "",
        "## Image rows",
        "",
        "| Image | Waves OK | Poison | W5 status | Notes |",
        "|---|---|---|---|---|",
    ]
    for r in rows:
        poison = ", ".join(r.get("poison") or []) or "—"
        lines.append(
            f"| `{r.get('image')}` | {r.get('ok')} | {poison} | "
            f"`{r.get('w5_status', '—')}` | {r.get('note', '')} |"
        )
    lines += ["", "## Per-wave field checklist (human)", ""]
    for w in waves:
        wid = contract["waves"][w]["id"]
        lines += [f"### {w} — `{wid}`", "", "| Field | Acc | Overclaim | Keep? |", "|---|---|---|---|"]
        for key in contract["waves"][w].get("required_keys") or []:
            if key in {"wave", "schema_version", "notes"}:
                continue
            lines.append(f"| `{key}` |  |  |  |")
        lines.append("")
    lines += [
        "## Decisions",
        "",
        "- [ ] Shrink / drop low-value fields",
        "- [ ] Add sub-taxonomy (pose/light/fluid) only if gaps proven",
        "- [ ] Default `--waves` for production extracts",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")
    side = path.with_suffix(".json")
    side.write_text(
        json.dumps(
            {
                "slug": slug,
                "waves": waves,
                "live": live,
                "rows": rows,
                "created_at": datetime.now(timezone.utc).isoformat(),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return path


def cmd_template(args: argparse.Namespace) -> int:
    waves = parse_wave_list(args.waves)
    lane = getattr(args, "lane", None) or None
    images = list_gallery_images(
        args.slug,
        limit=args.limit,
        prefix=args.prefix or None,
        lane=lane,
    )
    rows = [
        {
            "image": p.name,
            "ok": "pending",
            "poison": [],
            "w5_status": "n/a",
            "note": "human grade",
            "lane": lane,
        }
        for p in images
    ]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = write_scorecard(
        slug=args.slug, waves=waves, rows=rows, stamp=stamp, live=False
    )
    print(f"Wrote {path}")
    return 0


def cmd_probe(args: argparse.Namespace) -> int:
    waves = parse_wave_list(args.waves)
    lane = getattr(args, "lane", None) or None
    images = list_gallery_images(
        args.slug,
        limit=args.limit,
        prefix=args.prefix or None,
        lane=lane,
    )
    if not images:
        print("no images", file=sys.stderr)
        return 1
    rows: list[dict] = []
    for i, image in enumerate(images, 1):
        print(f"[{i}/{len(images)}] {image.name}", flush=True)
        try:
            norm = extract_waves_for_image(
                image,
                args.slug,
                waves,
                model=args.model,
                api=args.api,
                dual_pass=args.dual_pass,
                family=args.family,
                force_w5=args.force_w5,
                lane=lane or "",
            )
            rows.append(
                {
                    "image": image.name,
                    "ok": all(
                        norm.wave_status.get(w, "").startswith("ok")
                        or norm.wave_status.get(w, "").startswith("skipped")
                        for w in waves
                        if w != "w5" or "w5" in waves
                    ),
                    "poison": norm.poison,
                    "w5_status": norm.wave_status.get("w5", "n/a"),
                    "wave_status": norm.wave_status,
                    "positive": norm.positive,
                    "face_conflicts": norm.face_conflicts,
                    "meta_conflicts": norm.meta_conflicts,
                    "note": "",
                }
            )
            print(f"  status={norm.wave_status} poison={norm.poison}", flush=True)
        except Exception as e:
            rows.append(
                {
                    "image": image.name,
                    "ok": False,
                    "poison": [],
                    "w5_status": "error",
                    "note": str(e),
                }
            )
            print(f"  ERROR {e}", flush=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = write_scorecard(
        slug=args.slug, waves=waves, rows=rows, stamp=stamp, live=True
    )
    print(f"Wrote {path}")
    return 0


def cmd_validate_fixtures(args: argparse.Namespace) -> int:
    """Offline: validate fixture wave payloads + normalize poison checks."""
    fx_path = (
        _PIPELINE
        / "comfyui_harness"
        / "tests"
        / "fixtures"
        / "gallery_wave_fixtures.json"
    )
    data = json.loads(fx_path.read_text(encoding="utf-8"))
    failed = 0
    for name, case in data.items():
        waves_in = {}
        status = {}
        for w, payload in (case.get("waves") or {}).items():
            cleaned = validate_wave_payload(w, payload)
            waves_in[w] = cleaned
            status[w] = "ok"
        for w, st in (case.get("wave_status") or {}).items():
            status[w] = st
        norm = normalize_waves(
            case["slug"], waves_in, status, family="pony", lane=case.get("lane") or ""
        )
        for tag in case.get("expect_no_tags") or []:
            blob = norm.subject_tags + norm.act_tags + norm.fluid_tags
            if tag in blob or tag in norm.positive:
                print(f"FAIL {name}: found forbidden {tag}")
                failed += 1
        for tag in case.get("expect_subject_contains") or []:
            if tag not in norm.subject_tags and tag not in norm.identity_lock:
                # identity lock may hold ethnicity phrases
                if tag not in ", ".join(norm.identity_lock):
                    print(f"FAIL {name}: missing {tag} in {norm.subject_tags}")
                    failed += 1
        if norm.poison:
            print(f"FAIL {name}: poison {norm.poison}")
            failed += 1
        print(f"OK {name}" if failed == 0 else f"checked {name}")
    return 1 if failed else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    t = sub.add_parser("template", help="Write empty human scorecard for a slug")
    t.add_argument("--slug", required=True)
    t.add_argument("--waves", default=",".join(DEFAULT_WAVES))
    t.add_argument("--limit", type=int, default=8)
    t.add_argument("--prefix", default="")
    t.add_argument(
        "--lane",
        default=None,
        choices=["solo_char", "multi_act"],
        help="Sample only this Wave Ready lane folder",
    )
    t.set_defaults(func=cmd_template)

    p = sub.add_parser("probe", help="Live VLM probe + scorecard")
    p.add_argument("--slug", required=True)
    p.add_argument("--waves", default=",".join(DEFAULT_WAVES))
    p.add_argument("--limit", type=int, default=8)
    p.add_argument("--prefix", default="")
    p.add_argument(
        "--lane",
        default=None,
        choices=["solo_char", "multi_act"],
        help="Sample only this Wave Ready lane folder",
    )
    p.add_argument("--model", default="vlm-nsfw")
    p.add_argument("--api", default="http://127.0.0.1:1234/v1/chat/completions")
    p.add_argument("--family", default="pony")
    p.add_argument("--dual-pass", action="store_true")
    p.add_argument("--force-w5", action="store_true")
    p.set_defaults(func=cmd_probe)

    v = sub.add_parser("validate-fixtures", help="Offline fixture normalize checks")
    v.set_defaults(func=cmd_validate_fixtures)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
