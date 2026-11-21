#!/usr/bin/env python3
"""Extract VLM observations for an Atlas gallery (provisional DB; no PROFILE writes).

Default path uses W1–W6 taxonomy waves (`--waves w1,w2`). Legacy monolithic
extract remains available via `--legacy`.
"""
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

from comfyui_harness.gallery_observations import (
    DEFAULT_DB,
    add_observation,
    build_consensus,
    connect,
    gallery_dir,
    get_observation,
    list_gallery_images,
    load_character_physical,
    matrix_spec_from_accepted,
    meta_conflicts,
    promote_observations,
    save_consensus_draft,
    set_observation_status,
    start_run,
    upsert_image,
)
from comfyui_harness.gallery_waves import (
    DEFAULT_WAVES,
    extract_waves_for_image,
    lane_allows_identity_consensus,
    lane_ids,
    parse_wave_list,
    waves_for_lane,
)
from comfyui_harness.hub_runs import (
    compose_matrix_runs,
    materialize_and_queue,
    spec_from_body,
)
from comfyui_harness.tag_map import FAMILY_QUALITY, dry_run_observation
from comfyui_harness.vision_extract import extract_observation

RUNS = _HUB / "Models" / "vision_language" / "runs"
DEFAULT_CKPT = r"Pony\ponyRealism_V23.safetensors"


def write_gallery_report(
    *,
    slug: str,
    run_id: str,
    rows: list[dict],
    consensus: dict,
    conflicts: list,
    stamp: str,
    mode: str = "waves",
    waves: list[str] | None = None,
) -> tuple[Path, Path]:
    RUNS.mkdir(parents=True, exist_ok=True)
    out_json = RUNS / f"gallery_{slug}_{stamp}.json"
    out_md = RUNS / f"gallery_{slug}_{stamp}.md"
    payload = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "slug": slug,
        "run_id": run_id,
        "mode": mode,
        "waves": waves or [],
        "provisional": True,
        "character_profile_mutated": False,
        "consensus": consensus,
        "meta_conflicts": conflicts,
        "rows": rows,
    }
    out_json.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    lines = [
        f"# Gallery extract — `{slug}`",
        "",
        f"Run: `{run_id}` · {payload['created_at']}",
        f"Mode: **{mode}** · waves=`{','.join(waves or []) or '—'}`",
        f"Images: **{len(rows)}** · CHARACTER_PROFILE writes: **none**",
        "",
        "## Consensus draft (modes)",
        "",
        "```json",
        json.dumps(consensus.get("modes"), indent=2),
        "```",
        "",
        "## Meta conflicts vs CHARACTER_PROFILE.physical",
        "",
    ]
    if conflicts:
        for c in conflicts:
            lines.append(
                f"- `{c['field']}`: consensus=`{c.get('consensus', c.get('observation'))}` "
                f"profile=`{c.get('character_profile')}`"
            )
    else:
        lines.append("- none (or insufficient overlap)")
    lines += [
        "",
        "| Image | OK | W5 | Poison | Obs ID |",
        "|---|---|---|---|---|",
    ]
    for r in rows:
        poison = ", ".join(r.get("poison") or []) or "—"
        lines.append(
            f"| `{r.get('image')}` | {r.get('ok')} | "
            f"`{r.get('w5_status', '—')}` | {poison} | {r.get('obs_id')} |"
        )
    lines += ["", "## Details", ""]
    for r in rows:
        lines += [f"### `{r.get('image')}`", ""]
        if r.get("error"):
            lines += [f"ERROR: `{r['error']}`", ""]
            continue
        lines.append(f"- obs_id: `{r.get('obs_id')}` status=`{r.get('status')}`")
        lines.append(f"- wave_status: `{r.get('wave_status')}`")
        lines.append(f"- subject: `{', '.join(r.get('subject_tags') or [])}`")
        lines.append(f"- act: `{', '.join(r.get('act_tags') or [])}`")
        lines.append(f"- fluid: `{', '.join(r.get('fluid_tags') or [])}`")
        lines.append(f"- positive: `{r.get('positive')}`")
        if r.get("face_conflicts"):
            lines.append(f"- face_conflicts: `{r.get('face_conflicts')}`")
        if r.get("meta_conflicts"):
            lines.append(f"- meta_conflicts: `{r.get('meta_conflicts')}`")
        lines.append("")
    out_md.write_text("\n".join(lines), encoding="utf-8")
    return out_json, out_md


def cmd_extract(args: argparse.Namespace) -> int:
    lane = (getattr(args, "lane", None) or "").strip() or None
    if lane and lane not in lane_ids():
        print(f"Unknown lane {lane!r}; valid: {lane_ids()}", file=sys.stderr)
        return 2

    skip_db = args.db if getattr(args, "skip_observed", False) else None
    images = list_gallery_images(
        args.slug,
        limit=args.limit,
        prefix=args.prefix or None,
        lane=lane,
        diversify=bool(getattr(args, "diversify", False)),
        skip_observed_db=skip_db,
    )
    if not images:
        where = f"lane={lane}" if lane else "default preference"
        extra = " skip_observed" if skip_db else ""
        print(f"No gallery images for {args.slug} ({where}{extra})", file=sys.stderr)
        return 1

    waves_arg = getattr(args, "waves", None)
    # argparse default is None when --lane supplies waves; empty string = debug override off
    if args.legacy:
        waves: list[str] = []
    elif waves_arg:
        waves = parse_wave_list(waves_arg)
    elif lane:
        waves = waves_for_lane(lane)
    else:
        waves = list(DEFAULT_WAVES)

    mode = "legacy" if args.legacy else "waves"
    print(
        f"Slug={args.slug} lane={lane or '—'} images={len(images)} mode={mode} "
        f"waves={waves} dual_pass={args.dual_pass} db={args.db}",
        flush=True,
    )
    con = connect(args.db)
    run_id = start_run(
        con,
        slug=args.slug,
        extractor=args.model,
        dual_pass=args.dual_pass,
        schema_version="gallery_waves_v1" if not args.legacy else "vision_obs_v1.1",
        lane=lane or "",
    )
    rows: list[dict] = []
    obs_list: list[dict] = []
    all_conflicts: list[dict] = []

    for i, image in enumerate(images, 1):
        print(f"[{i}/{len(images)}] {image.name}", flush=True)
        t0 = time.time()
        try:
            asset_relative = image.resolve().relative_to(gallery_dir(args.slug).resolve()).as_posix()
        except ValueError:
            asset_relative = image.name
        row: dict = {"image": image.name, "relative_path": asset_relative, "asset_id": "", "ok": False, "error": None, "lane": lane}
        try:
            image_id = upsert_image(con, args.slug, image)
            asset_row = con.execute("SELECT asset_id FROM image_file WHERE image_id=?", (image_id,)).fetchone()
            row["asset_id"] = str(asset_row["asset_id"] or "") if asset_row else ""
            if args.legacy:
                obs = extract_observation(
                    image,
                    model=args.model,
                    api=args.api,
                    dual_pass=args.dual_pass,
                    instruct_model=args.instruct_model,
                )
                dry = dry_run_observation(obs, family=args.family)
                observation = dry["observation"]
                mapped = dry["map"]
                positive = dry["positive"]
                poison = [t for t in mapped.get("subject_tags") or [] if t.lower() == "ebony"]
                wave_status = {}
                w5_status = "n/a"
                face_conflicts: list = []
                meta_c = []
                fluid_tags: list = []
            else:
                norm = extract_waves_for_image(
                    image,
                    args.slug,
                    waves,
                    model=args.model,
                    api=args.api,
                    dual_pass=args.dual_pass,
                    instruct_model=args.instruct_model,
                    family=args.family,
                    force_w5=args.force_w5,
                    lane=lane or "",
                )
                observation = norm.to_legacy_observation()
                mapped = norm.to_mapped()
                positive = norm.positive
                poison = norm.poison
                wave_status = norm.wave_status
                w5_status = norm.wave_status.get("w5", "n/a")
                face_conflicts = norm.face_conflicts
                meta_c = norm.meta_conflicts + norm.body_conflicts
                fluid_tags = norm.fluid_tags
                all_conflicts.extend(meta_c)
                q = mapped.get("quality") or {}
                if q.get("warning_codes"):
                    print(
                        f"  WARN route={q.get('route')} conf={q.get('confidence')} "
                        f"codes={q.get('warning_codes')}",
                        flush=True,
                    )

            obs_id = add_observation(
                con,
                run_id=run_id,
                image_id=image_id,
                observation=observation,
                mapped=mapped,
                status="provisional",
                lane=lane or "",
            )
            con.commit()
            obs_list.append(observation)
            row.update(
                {
                    "ok": True,
                    "obs_id": obs_id,
                    "status": "provisional",
                    "wave_status": wave_status,
                    "w5_status": w5_status,
                    "poison": poison,
                    "subject_tags": mapped.get("subject_tags") or [],
                    "act_tags": mapped.get("act_tags") or [],
                    "fluid_tags": fluid_tags,
                    "positive": positive,
                    "face_conflicts": face_conflicts,
                    "meta_conflicts": meta_c,
                    "seconds": round(time.time() - t0, 2),
                }
            )
            print(
                f"  {row['seconds']}s obs_id={obs_id} w5={w5_status} "
                f"poison={poison}",
                flush=True,
            )
        except Exception as e:
            row["error"] = str(e)
            row["seconds"] = round(time.time() - t0, 2)
            print(f"  ERROR {e}", flush=True)
        rows.append(row)

    allow_identity = (not lane) or lane_allows_identity_consensus(lane)
    if allow_identity:
        consensus = build_consensus(obs_list)
        physical = load_character_physical(args.slug)
        conflicts = meta_conflicts(consensus, physical)
        for c in all_conflicts:
            if c not in conflicts:
                conflicts.append(c)
        save_consensus_draft(
            con,
            run_id=run_id,
            slug=args.slug,
            consensus=consensus,
            conflicts=conflicts,
        )
    else:
        consensus = {"modes": {}, "counts": {}, "n": len(obs_list), "lane": lane}
        conflicts = []
    con.commit()
    con.close()

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_json, out_md = write_gallery_report(
        slug=args.slug,
        run_id=run_id,
        rows=rows,
        consensus=consensus,
        conflicts=conflicts,
        stamp=stamp,
        mode=mode,
        waves=waves,
    )
    ok_n = sum(1 for r in rows if r.get("ok"))
    print(f"\nOK {ok_n}/{len(rows)} run_id={run_id} lane={lane or '—'}")
    print(f"Consensus modes: {consensus.get('modes')}")
    print(f"Meta conflicts: {conflicts}")
    print(f"Wrote {out_json}")
    print(f"Wrote {out_md}")
    print(f"DB {args.db}")
    return 0 if ok_n else 2


def cmd_accept(args: argparse.Namespace) -> int:
    return cmd_record_review(args, "accept")


def cmd_record_review(args: argparse.Namespace, decision: str | None = None) -> int:
    decision = decision or args.decision
    statuses = {"accept": "accepted", "reject": "rejected", "defer": "deferred"}
    con = connect(args.db)
    try:
        review_id = set_observation_status(
            con, args.obs_id, statuses[decision], reviewer=args.reviewer,
            rationale=getattr(args, "reason", ""),
        )
        con.commit()
        row = get_observation(con, args.obs_id)
    except ValueError as exc:
        con.rollback()
        print(str(exc), file=sys.stderr)
        return 1
    finally:
        con.close()
    if not row:
        print("obs not found", file=sys.stderr)
        return 1
    print(json.dumps({"review_id": review_id, "obs_id": args.obs_id, "decision": decision, "status": row["status"], "slug": row["slug"]}))
    return 0


def cmd_promote_from(args: argparse.Namespace) -> int:
    """Copy sandbox obs → hub by obs_id (no VLM); optional --accept."""
    ids = [int(x.strip()) for x in str(args.obs_ids).split(",") if x.strip()]
    if not ids:
        print("no obs ids", file=sys.stderr)
        return 2
    report = promote_observations(
        src_db=args.src_db,
        dst_db=args.dst_db,
        slug=args.slug,
        obs_ids=ids,
        accept=bool(args.accept),
        family=args.family,
        notes=args.notes,
    )
    print(
        f"promote-from slug={report['slug']} promoted={report['promoted']} "
        f"status={report['status']} run_id={report['run_id']}"
    )
    for o in report.get("observations") or []:
        print(
            f"  src={o['src_obs_id']} -> dst={o['dst_obs_id']} "
            f"{o['relative_path']} route={o.get('route')} codes={o.get('warning_codes')}"
        )
    if args.json:
        print(json.dumps(report, indent=2))
    return 0 if report["promoted"] else 1


def cmd_emit_matrix(args: argparse.Namespace) -> int:
    con = connect(args.db)
    row = get_observation(con, args.obs_id)
    con.close()
    if not row:
        print("obs not found", file=sys.stderr)
        return 1
    if row["status"] != "accepted":
        print(
            f"obs_id={args.obs_id} status={row['status']} — accept first "
            f"(atlas_gallery_extract.py accept --obs-id {args.obs_id})",
            file=sys.stderr,
        )
        return 1
    quality = FAMILY_QUALITY.get(args.family, FAMILY_QUALITY["bsy"])
    body = matrix_spec_from_accepted(
        row,
        checkpoint=args.checkpoint,
        family_quality=quality,
        seed=args.seed,
        atlas_slug=args.atlas_slug or row["slug"],
        subject_override=args.subject,
    )
    body["grid_count"] = min(int(args.n), 3)
    if args.n > 1:
        body["seed_mode"] = "grid"
        body["grid_count"] = min(int(args.n), 3)

    out_spec = Path(args.out) if args.out else RUNS / f"matrix_spec_obs{args.obs_id}.json"
    out_spec.parent.mkdir(parents=True, exist_ok=True)
    out_spec.write_text(json.dumps(body, indent=2), encoding="utf-8")
    print(f"Wrote matrix spec {out_spec}")

    spec = spec_from_body(body)
    runs, exercise_id = compose_matrix_runs(spec)
    out_dir = (
        _HUB
        / ".20_Matrix_Seeds"
        / "_OUT"
        / "matrix"
        / body["session_name"]
    )
    result = materialize_and_queue(
        runs,
        out_dir=out_dir,
        queue=bool(args.queue),
        wait=bool(args.wait),
        exercise_id=exercise_id,
    )
    print(json.dumps(result, indent=2))
    if args.queue and not result.get("queued"):
        return 2
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db", type=Path, default=DEFAULT_DB)
    sub = ap.add_subparsers(dest="cmd", required=True)

    ex = sub.add_parser("extract", help="Run VLM extract on gallery sample")
    ex.add_argument("--slug", default="addison_ivy")
    ex.add_argument("--limit", type=int, default=24)
    ex.add_argument(
        "--lane",
        default=None,
        choices=["solo_char", "multi_act"],
        help="Wave Ready lane (sets folder + default waves from contract)",
    )
    ex.add_argument(
        "--diversify",
        action="store_true",
        help="When limiting, round-robin sample across filename prefixes",
    )
    ex.add_argument(
        "--skip-observed",
        action="store_true",
        help="Skip basenames already in --db for this slug/lane (drain mode)",
    )
    ex.add_argument(
        "--prefix",
        default="",
        help="Only images whose filename starts with this (e.g. 89577944_)",
    )
    ex.add_argument(
        "--waves",
        default=None,
        help="Comma list: w1,w2,… (default: lane contract, else w1,w2)",
    )
    ex.add_argument(
        "--legacy",
        action="store_true",
        help="Use monolithic VisionObservation extract (pre-wave)",
    )
    ex.add_argument("--force-w5", action="store_true", help="Run W5 even without fluid_cue")
    ex.add_argument("--model", default="vlm-nsfw")
    ex.add_argument("--instruct-model", default="vlm-instruct")
    ex.add_argument("--api", default="http://127.0.0.1:1234/v1/chat/completions")
    ex.add_argument("--family", default="pony", choices=list(FAMILY_QUALITY))
    ex.add_argument("--dual-pass", action="store_true")
    ex.set_defaults(func=cmd_extract)

    ac = sub.add_parser("accept", help="Mark observation accepted (human gate)")
    ac.add_argument("--obs-id", type=int, required=True)
    ac.add_argument("--reviewer", required=True)
    ac.add_argument("--reason", default="")
    ac.add_argument("--db", type=Path, default=DEFAULT_DB)
    ac.set_defaults(func=cmd_accept)

    rv = sub.add_parser("review", help="Record an append-only human image-observation decision")
    rv.add_argument("--obs-id", type=int, required=True)
    rv.add_argument("--decision", choices=["accept", "reject", "defer"], required=True)
    rv.add_argument("--reviewer", required=True)
    rv.add_argument("--reason", default="")
    rv.add_argument("--db", type=Path, default=DEFAULT_DB)
    rv.set_defaults(func=cmd_record_review)

    pf = sub.add_parser(
        "promote-from",
        help="Copy obs from sandbox DB → hub by obs_id (no VLM re-run)",
    )
    pf.add_argument("--slug", required=True)
    pf.add_argument(
        "--src-db",
        type=Path,
        default=Path(r"D:\.101_Persona_Metadata_Atlas") / ".80_DBs" / "persona_gallery_observations_lane_eval.db",
    )
    pf.add_argument("--dst-db", type=Path, default=DEFAULT_DB)
    pf.add_argument(
        "--obs-ids",
        required=True,
        help="Comma-separated source obs_ids (e.g. 14,2,5,7,3)",
    )
    pf.add_argument(
        "--accept",
        action="store_true",
        help="Mark promoted rows status=accepted",
    )
    pf.add_argument("--family", default="pony", choices=list(FAMILY_QUALITY))
    pf.add_argument("--notes", default="promoted_from_sandbox")
    pf.add_argument("--json", action="store_true")
    pf.set_defaults(func=cmd_promote_from)

    em = sub.add_parser(
        "emit-matrix",
        help="Emit Seed Matrix spec from accepted obs; optional --queue",
    )
    em.add_argument("--obs-id", type=int, required=True)
    em.add_argument("--checkpoint", default=DEFAULT_CKPT)
    em.add_argument("--family", default="bsy", choices=list(FAMILY_QUALITY))
    em.add_argument("--seed", type=int, default=42042)
    em.add_argument("--n", type=int, default=1, help="screening runs (max 3)")
    em.add_argument("--atlas-slug", default="")
    em.add_argument(
        "--subject",
        default=None,
        help="If set, overrides observation subject (Hub subject precedence)",
    )
    em.add_argument("--out", type=Path, default=None)
    em.add_argument("--queue", action="store_true")
    em.add_argument("--wait", action="store_true")
    em.set_defaults(func=cmd_emit_matrix)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
