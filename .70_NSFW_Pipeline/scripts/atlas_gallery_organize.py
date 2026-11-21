#!/usr/bin/env python3
"""Atlas gallery organize — exact SHA dedupe + staged solo/wave pools.

```text
# Phase 1
python scripts/atlas_gallery_organize.py scan --slug kira_queen
python scripts/atlas_gallery_organize.py delete-dupes --slug kira_queen --apply

# Phase 2
python scripts/atlas_gallery_organize.py ensure-stages --slug kira_queen
python scripts/atlas_gallery_organize.py migrate-stages --slug kira_queen --apply
python scripts/atlas_gallery_organize.py queue-solo --slug kira_queen --limit 24 --apply
python scripts/atlas_gallery_organize.py classify-solo --slug kira_queen --limit 24 --apply
python scripts/atlas_gallery_organize.py promote-lane --slug kira_queen --lane solo_char --apply
python scripts/atlas_gallery_organize.py promote-lane --slug kira_queen --lane multi_act --limit 24 --apply

# Phase 3
python scripts/atlas_gallery_organize.py migrate-ready-lanes --slug kira_queen --apply
python scripts/atlas_gallery_organize.py export-tags --slug kira_queen
python scripts/atlas_gallery_organize.py status --slug kira_queen
```
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_PIPELINE = Path(__file__).resolve().parents[1]
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))

from comfyui_harness.gallery_observations import (
    DEFAULT_DB,
    export_profile_tags,
    profile_readiness,
    route_quality_flags,
    tag_accepted,
)
from comfyui_harness.gallery_organize import (
    ATLAS_ROOT,
    LANE_MULTI_ACT,
    LANE_SOLO_CHAR,
    archive_duplicates,
    classify_solo,
    ensure_stages,
    gallery_tags_dir,
    migrate_ready_lanes,
    migrate_stages,
    promote_lane,
    promote_ready,
    queue_solo,
    scan_duplicates,
    stage_status,
    write_scan_report,
)


def cmd_scan(args: argparse.Namespace) -> int:
    result = scan_duplicates(args.slug, atlas_root=args.atlas_root)
    path = write_scan_report(result, atlas_root=args.atlas_root)
    print(
        f"slug={result.slug} files={result.file_count} unique_sha={result.unique_sha} "
        f"dupe_groups={len(result.dupe_groups)} extra_copies={result.extra_copies}"
    )
    print(f"Wrote {path}")
    if args.verbose:
        for g in result.dupe_groups[: args.verbose_limit]:
            print(f"  keep={g.keeper} archive={g.archive} sha={g.sha256[:12]}")
        if len(result.dupe_groups) > args.verbose_limit:
            print(f"  … {len(result.dupe_groups) - args.verbose_limit} more groups")
    return 0


def cmd_archive_dupes(args: argparse.Namespace) -> int:
    result = scan_duplicates(args.slug, atlas_root=args.atlas_root)
    print(
        f"slug={result.slug} files={result.file_count} "
        f"dupe_groups={len(result.dupe_groups)} extra_copies={result.extra_copies} "
        f"apply={args.apply}"
    )
    report = archive_duplicates(
        args.slug,
        apply=args.apply,
        atlas_root=args.atlas_root,
        scan=result,
    )
    mode = "DELETED" if args.apply else "DRY-RUN"
    print(
        f"{mode}: planned={report['planned']} deleted={report['moved']} "
        f"missing={report['missing']}"
    )
    if args.apply:
        print(f"Manifest {report.get('manifest')}")
    else:
        print(f"Report {report.get('dry_run_report')}")
    _maybe_json(args, report)
    return 0


def cmd_ensure_stages(args: argparse.Namespace) -> int:
    created = ensure_stages(args.slug, atlas_root=args.atlas_root)
    print(f"slug={args.slug} stages_ready created={created or 'none (already present)'}")
    return 0


def cmd_migrate_stages(args: argparse.Namespace) -> int:
    report = migrate_stages(
        args.slug, apply=args.apply, atlas_root=args.atlas_root
    )
    mode = "MOVED" if args.apply else "DRY-RUN"
    print(f"{mode} migrate-stages: planned={report['planned']} moved={report['moved']}")
    if report.get("manifest"):
        print(f"Manifest {report['manifest']}")
    _maybe_json(args, report)
    return 0


def cmd_retired(args: argparse.Namespace) -> int:
    print(
        "Retired. The only live stage is media/images/stages/10_dup_clean. "
        "Sort stills in media/images/lane_review (Face, Ptosis, Act). "
        "See manual_analysis/cookbooks/lane_review/PLAYBOOK.md"
    )
    return 2


def cmd_queue_solo(args: argparse.Namespace) -> int:
    report = queue_solo(
        args.slug,
        limit=args.limit,
        apply=args.apply,
        atlas_root=args.atlas_root,
    )
    mode = "MOVED" if args.apply else "DRY-RUN"
    print(
        f"{mode} queue-solo: planned={report['planned']} moved={report['moved']} "
        f"limit={args.limit}"
    )
    _maybe_json(args, report)
    return 0


def cmd_classify_solo(args: argparse.Namespace) -> int:
    report = classify_solo(
        args.slug,
        limit=args.limit,
        apply=args.apply,
        model=args.model,
        api=args.api,
        atlas_root=args.atlas_root,
    )
    mode = "MOVED" if args.apply else "DRY-RUN"
    print(
        f"{mode} classify-solo: planned={report['planned']} moved={report['moved']} "
        f"errors={report['errors']} tally={report.get('dest_tally')}"
    )
    _maybe_json(args, report)
    return 0


def cmd_promote_ready(args: argparse.Namespace) -> int:
    report = promote_ready(
        args.slug,
        limit=args.limit,
        apply=args.apply,
        atlas_root=args.atlas_root,
    )
    mode = "MOVED" if args.apply else "DRY-RUN"
    print(
        f"{mode} promote-ready (solo_char): planned={report['planned']} "
        f"moved={report['moved']}"
    )
    _maybe_json(args, report)
    return 0


def cmd_promote_lane(args: argparse.Namespace) -> int:
    report = promote_lane(
        args.slug,
        lane=args.lane,
        limit=args.limit,
        apply=args.apply,
        atlas_root=args.atlas_root,
    )
    mode = "MOVED" if args.apply else "DRY-RUN"
    print(
        f"{mode} promote-lane lane={args.lane}: planned={report['planned']} "
        f"moved={report['moved']} {report['src_stage']}->{report['dest_stage']}"
    )
    _maybe_json(args, report)
    return 0


def cmd_migrate_ready_lanes(args: argparse.Namespace) -> int:
    report = migrate_ready_lanes(
        args.slug, apply=args.apply, atlas_root=args.atlas_root
    )
    mode = "MOVED" if args.apply else "DRY-RUN"
    print(
        f"{mode} migrate-ready-lanes: planned={report['planned']} "
        f"moved={report['moved']} 90_ready_waves->30_wave_solo_char"
    )
    _maybe_json(args, report)
    return 0


def cmd_export_tags(args: argparse.Namespace) -> int:
    manifest = export_profile_tags(
        args.slug,
        hub_db=args.db,
        atlas_root=args.atlas_root,
    )
    print(
        f"export-tags slug={args.slug} images={manifest['image_count']} "
        f"obs={manifest['observation_count']} fields={manifest['wave_field_count']}"
    )
    print(f"Wrote {manifest['tags_db']}")
    print(f"Manifest {gallery_tags_dir(args.slug, atlas_root=args.atlas_root) / 'EXPORT_MANIFEST.json'}")
    if args.json:
        print(json.dumps(manifest, indent=2))
    return 0


def cmd_route_flags(args: argparse.Namespace) -> int:
    report = route_quality_flags(
        args.slug,
        hub_db=args.db,
        run_id=args.run_id,
        lane=args.lane,
        apply=args.apply,
        atlas_root=args.atlas_root,
        rescore_write=not args.no_write_scores,
    )
    mode = "MOVED" if args.apply else "DRY-RUN"
    print(
        f"{mode} route-flags: planned={report['planned']} moved={report['moved']} "
        f"tally={report.get('tally')}"
    )
    for a in report.get("actions") or []:
        if a.get("status") in {"keep", "already"} and not args.verbose:
            continue
        codes = ",".join(a.get("warning_codes") or [])
        print(
            f"  obs={a.get('obs_id')} {a.get('status')} "
            f"route={a.get('route')} conf={a.get('confidence')} "
            f"{a.get('from')} -> {a.get('to')} [{codes}]"
        )
    if report.get("manifest"):
        print(f"Manifest {report['manifest']}")
    _maybe_json(args, report)
    return 0


def cmd_tag_accepted(args: argparse.Namespace) -> int:
    report = tag_accepted(
        args.slug,
        hub_db=args.db,
        apply=args.apply,
        atlas_root=args.atlas_root,
    )
    mode = "MOVED" if args.apply else "DRY-RUN"
    print(
        f"{mode} tag-accepted: planned={report['planned']} moved={report['moved']} "
        f"synced={report['synced']} tally={report.get('tally')}"
    )
    for action in report.get("actions") or []:
        if action.get("status") == "already" and not args.verbose:
            continue
        print(
            f"  obs={action.get('obs_id')} {action.get('status')} "
            f"lane={action.get('lane')} {action.get('from')} -> {action.get('to')}"
        )
    if report.get("manifest"):
        print(f"Manifest {report['manifest']}")
    _maybe_json(args, report)
    return 0


def cmd_readiness(args: argparse.Namespace) -> int:
    report = profile_readiness(
        args.slug,
        hub_db=args.db,
        atlas_root=args.atlas_root,
    )
    print(
        f"readiness slug={report['slug']} confidence={report.get('confidence')} "
        f"verification={report.get('field_verification')} "
        f"aliases_review={report.get('aliases_review')}"
    )
    print(
        f"  references={report.get('reference_images')} "
        f"gold={report.get('gold_references')} "
        f"acts_mismatch={report.get('acts_list_mismatch')} "
        f"hub={report.get('hub_observations')}"
    )
    for warning in report.get("warnings") or []:
        print(f"  WARN {warning}")
    if args.verbose:
        for name, n in (report.get("stages") or {}).items():
            print(f"  {name}: {n}")
    if args.json:
        print(json.dumps(report, indent=2))
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    st = stage_status(args.slug, atlas_root=args.atlas_root)
    print(f"slug={st['slug']} legacy_root={st['legacy_root_files']} imported={st['imported_files']}")
    for name, n in st["stages"].items():
        print(f"  {name}: {n}")
    if args.json:
        print(json.dumps(st, indent=2))
    return 0


def _maybe_json(args: argparse.Namespace, report: dict) -> None:
    if not getattr(args, "json", False):
        return
    summary = {k: v for k, v in report.items() if k != "actions"}
    if getattr(args, "verbose", False):
        summary["actions"] = (report.get("actions") or [])[:50]
    print(json.dumps(summary, indent=2))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--atlas-root",
        type=Path,
        default=ATLAS_ROOT,
        help=f"Atlas root (default {ATLAS_ROOT})",
    )
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("scan", help="Hash galleries; write SCAN_*.json under _archive")
    s.add_argument("--slug", required=True)
    s.add_argument("-v", "--verbose", action="store_true")
    s.add_argument("--verbose-limit", type=int, default=20)
    s.set_defaults(func=cmd_scan)

    a = sub.add_parser(
        "delete-dupes",
        help="Delete extra exact copies (dry-run unless --apply)",
    )
    a.add_argument("--slug", required=True)
    a.add_argument("--apply", action="store_true")
    a.add_argument("--json", action="store_true")
    a.add_argument("-v", "--verbose", action="store_true")
    a.set_defaults(func=cmd_archive_dupes)

    e = sub.add_parser("ensure-stages", help="Create stage directories under media/images/stages/")
    e.add_argument("--slug", required=True)
    e.set_defaults(func=cmd_ensure_stages)

    m = sub.add_parser(
        "migrate-stages",
        help="Move legacy root + imported into 10_dup_clean",
    )
    m.add_argument("--slug", required=True)
    m.add_argument("--apply", action="store_true")
    m.add_argument("--json", action="store_true")
    m.add_argument("-v", "--verbose", action="store_true")
    m.set_defaults(func=cmd_migrate_stages)

    q = sub.add_parser("queue-solo", help="Retired. Sort in lane_review, not the old stage ladder")
    q.add_argument("--slug", required=True)
    q.add_argument("--limit", type=int, default=24)
    q.add_argument("--apply", action="store_true")
    q.add_argument("--json", action="store_true")
    q.add_argument("-v", "--verbose", action="store_true")
    q.set_defaults(func=cmd_retired)

    c = sub.add_parser("classify-solo", help="Retired. Sort in lane_review, not the old stage ladder")
    c.add_argument("--slug", required=True)
    c.add_argument("--limit", type=int, default=24)
    c.add_argument("--apply", action="store_true")
    c.add_argument("--model", default="vlm-nsfw")
    c.add_argument("--api", default="http://127.0.0.1:1234/v1/chat/completions")
    c.add_argument("--json", action="store_true")
    c.add_argument("-v", "--verbose", action="store_true")
    c.set_defaults(func=cmd_retired)

    p = sub.add_parser(
        "promote-ready",
        help="Retired. Sort in lane_review, not the old stage ladder",
    )
    p.add_argument("--slug", required=True)
    p.add_argument("--limit", type=int, default=None)
    p.add_argument("--apply", action="store_true")
    p.add_argument("--json", action="store_true")
    p.add_argument("-v", "--verbose", action="store_true")
    p.set_defaults(func=cmd_retired)

    pl = sub.add_parser(
        "promote-lane",
        help="Retired. Sort in lane_review, not the old stage ladder",
    )
    pl.add_argument("--slug", required=True)
    pl.add_argument(
        "--lane",
        required=True,
        choices=[LANE_SOLO_CHAR, LANE_MULTI_ACT],
    )
    pl.add_argument("--limit", type=int, default=None)
    pl.add_argument("--apply", action="store_true")
    pl.add_argument("--json", action="store_true")
    pl.add_argument("-v", "--verbose", action="store_true")
    pl.set_defaults(func=cmd_retired)

    mr = sub.add_parser(
        "migrate-ready-lanes",
        help="Retired. The only live stage is 10_dup_clean",
    )
    mr.add_argument("--slug", required=True)
    mr.add_argument("--apply", action="store_true")
    mr.add_argument("--json", action="store_true")
    mr.add_argument("-v", "--verbose", action="store_true")
    mr.set_defaults(func=cmd_retired)

    xt = sub.add_parser(
        "export-tags",
        help="Rebuild {slug}/metadata/observations/gallery-tags/tags.db from hub observations",
    )
    xt.add_argument("--slug", required=True)
    xt.add_argument("--db", type=Path, default=DEFAULT_DB)
    xt.add_argument("--json", action="store_true")
    xt.set_defaults(func=cmd_export_tags)

    rf = sub.add_parser(
        "route-flags",
        help="Retired. The only live stage is 10_dup_clean",
    )
    rf.add_argument("--slug", required=True)
    rf.add_argument("--db", type=Path, default=DEFAULT_DB)
    rf.add_argument("--run-id", default=None)
    rf.add_argument(
        "--lane",
        default=None,
        choices=[LANE_SOLO_CHAR, LANE_MULTI_ACT],
        help="Override lane for rescoring (default: obs/run lane)",
    )
    rf.add_argument("--apply", action="store_true")
    rf.add_argument(
        "--no-write-scores",
        action="store_true",
        help="Do not persist quality into observation mapped_json",
    )
    rf.add_argument("--json", action="store_true")
    rf.add_argument("-v", "--verbose", action="store_true")
    rf.set_defaults(func=cmd_retired)

    ta = sub.add_parser(
        "tag-accepted",
        help="Retired. The only live stage is 10_dup_clean",
    )
    ta.add_argument("--slug", required=True)
    ta.add_argument("--db", type=Path, default=DEFAULT_DB)
    ta.add_argument("--apply", action="store_true")
    ta.add_argument("--json", action="store_true")
    ta.add_argument("-v", "--verbose", action="store_true")
    ta.set_defaults(func=cmd_retired)

    rd = sub.add_parser(
        "readiness",
        help="Read-only profile, intake, reference, and hub observation check",
    )
    rd.add_argument("--slug", required=True)
    rd.add_argument("--db", type=Path, default=DEFAULT_DB)
    rd.add_argument("--json", action="store_true")
    rd.add_argument("-v", "--verbose", action="store_true")
    rd.set_defaults(func=cmd_readiness)

    st = sub.add_parser("status", help="Counts per stage")
    st.add_argument("--slug", required=True)
    st.add_argument("--json", action="store_true")
    st.set_defaults(func=cmd_status)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
