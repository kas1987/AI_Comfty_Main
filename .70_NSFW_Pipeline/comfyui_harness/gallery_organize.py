"""Atlas gallery organize: exact SHA dedupe + staged solo/wave pools."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from comfyui_harness.vision_extract import DEFAULT_API, _chat_image, _strip_fences
from comfyui_harness.atlas_profile_paths import images_root, metadata_root, profile_dir as atlas_profile_dir

ATLAS_ROOT = Path(r"D:\.101_Persona_Metadata_Atlas")
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
G_IMPORT_RE = re.compile(r"^g_\d+", re.IGNORECASE)


def _record_registry_move(slug: str, source: Path, destination: Path, galleries: Path, atlas_root: Path | None) -> None:
    profile = atlas_profile_dir(slug, atlas_root)
    manifest = metadata_root(slug, atlas_root) / "observations" / "media-assets" / "ASSET_REGISTRY.json"
    if not manifest.is_file():
        return
    import sys
    root = atlas_root or ATLAS_ROOT
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    if str(root / "scripts") not in sys.path:
        sys.path.insert(0, str(root / "scripts"))
    from scripts.media_asset_registry import record_asset_location_change
    record_asset_location_change(profile, source.relative_to(galleries).as_posix(), destination.relative_to(galleries).as_posix(), event="move_detected")


def _sync_registry_projection(slug: str, atlas_root: Path | None) -> None:
    root = atlas_root or ATLAS_ROOT
    manifest = metadata_root(slug, root) / "observations" / "media-assets" / "ASSET_REGISTRY.json"
    if not manifest.is_file():
        return
    import sys
    root_text = str(root)
    if root_text not in sys.path:
        sys.path.insert(0, root_text)
    pipeline_root = str(Path(__file__).resolve().parents[1])
    if pipeline_root not in sys.path:
        sys.path.insert(0, pipeline_root)
    from comfyui_harness.gallery_observations import sync_asset_registry
    sync_asset_registry(slug, atlas_root=root, apply=True)

STAGE_NAMES = (
    "00_inbox",
    "10_dup_clean",
    "20_solo_queue",
    "21_solo_pass",
    "22_multi_hold",
    "23_reject",
    "30_wave_solo_char",
    "31_wave_multi_act",
    "32_second_pass",
    "40_VLM tagged",
    "50_LLM Focused Review",
    "51_Second Pass",
    "52_Third Pass",
    "55_User_Reviewed",
    "90_ready_waves",  # legacy; migrate → 30_wave_solo_char
)
STAGE_SET = frozenset(STAGE_NAMES)
STAGE_DUP_CLEAN = "10_dup_clean"
STAGE_SOLO_QUEUE = "20_solo_queue"
STAGE_SOLO_PASS = "21_solo_pass"
STAGE_MULTI = "22_multi_hold"
STAGE_REJECT = "23_reject"
STAGE_WAVE_SOLO = "30_wave_solo_char"
STAGE_WAVE_MULTI = "31_wave_multi_act"
STAGE_SECOND_PASS = "32_second_pass"
STAGE_VLM_TAGGED = "40_VLM tagged"
STAGE_LLM_REVIEW = "50_LLM Focused Review"
STAGE_REVIEW_SECOND = "51_Second Pass"
STAGE_REVIEW_THIRD = "52_Third Pass"
STAGE_USER_REVIEWED = "55_User_Reviewed"
STAGE_TAGGED_SOLO = STAGE_USER_REVIEWED
STAGE_TAGGED_MULTI = STAGE_USER_REVIEWED
STAGE_READY_LEGACY = "90_ready_waves"
# Back-compat alias used by promote_ready / drain scripts
STAGE_READY = STAGE_WAVE_SOLO

LANE_SOLO_CHAR = "solo_char"
LANE_MULTI_ACT = "multi_act"
LANE_FOLDER = {
    LANE_SOLO_CHAR: STAGE_WAVE_SOLO,
    LANE_MULTI_ACT: STAGE_WAVE_MULTI,
}
ROUTE_STAGE = {
    "multi_act": STAGE_WAVE_MULTI,
    "second_pass": STAGE_SECOND_PASS,
}
LANE_SOURCE = {
    LANE_SOLO_CHAR: STAGE_SOLO_PASS,
    LANE_MULTI_ACT: STAGE_MULTI,
}
LANE_WAVES = {
    LANE_SOLO_CHAR: ("w1", "w2", "w3", "w4", "w5", "w6"),
    LANE_MULTI_ACT: ("w3", "w4", "w5"),
}

SOLO_CLASSIFY_PROMPT = """\
You are sorting reference stills for one adult performer identity.
Return ONLY a JSON object (no markdown) with exactly these keys:
  "person_count": "1" | "2plus" | "unknown"
  "face_visible": "full" | "partial" | "none"
  "usable_identity": true | false

Rules:
- person_count "2plus" if two or more distinct people are clearly present (including duo/trio).
- face_visible "none" if no usable adult female face is in frame (e.g. extreme crop, male-only face).
- usable_identity true only when a single primary adult female is clear enough for likeness/identity work.
- Prefer unknown over guessing when unsure.
"""


@dataclass
class DupeGroup:
    sha256: str
    keeper: str  # relative to media/images/
    archive: list[str] = field(default_factory=list)  # relative to media/images/
    size_bytes: int = 0


@dataclass
class ScanResult:
    slug: str
    galleries: str
    file_count: int
    unique_sha: int
    dupe_groups: list[DupeGroup]
    extra_copies: int
    scanned_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "slug": self.slug,
            "galleries": self.galleries,
            "file_count": self.file_count,
            "unique_sha": self.unique_sha,
            "extra_copies": self.extra_copies,
            "dupe_group_count": len(self.dupe_groups),
            "scanned_at": self.scanned_at,
            "dupe_groups": [asdict(g) for g in self.dupe_groups],
        }


def profile_dir(slug: str, atlas_root: Path | None = None) -> Path:
    """Resolve a profile beneath either the repo root or active-profile root."""
    return atlas_profile_dir(slug, atlas_root)


def gallery_dir(slug: str, atlas_root: Path | None = None) -> Path:
    """Return the complete recursive image root; stage folders live below stages/."""
    return images_root(slug, atlas_root)


def stage_root(slug: str, atlas_root: Path | None = None) -> Path:
    return gallery_dir(slug, atlas_root) / "stages"


def archive_dir(slug: str, atlas_root: Path | None = None) -> Path:
    return metadata_root(slug, atlas_root) / "archive" / "gallery_duplicates"


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def iter_gallery_images(galleries: Path) -> list[Path]:
    if not galleries.is_dir():
        return []
    return sorted(
        p
        for p in galleries.rglob("*")
        if p.is_file() and p.suffix.lower() in IMAGE_EXTS
    )


def _rel_to_galleries(path: Path, galleries: Path) -> str:
    return path.relative_to(galleries).as_posix()


def pick_keeper(paths: Iterable[Path], galleries: Path) -> Path:
    """Deterministic keeper: non-g_* name, then shallow path, then lex smallest rel."""
    items = list(paths)
    if not items:
        raise ValueError("empty path group")
    if len(items) == 1:
        return items[0]

    def sort_key(p: Path) -> tuple[int, int, str]:
        rel = _rel_to_galleries(p, galleries)
        g_penalty = 1 if G_IMPORT_RE.match(p.name) else 0
        depth = rel.count("/")
        return (g_penalty, depth, rel.lower())

    return sorted(items, key=sort_key)[0]


def scan_duplicates(slug: str, *, atlas_root: Path | None = None) -> ScanResult:
    galleries = gallery_dir(slug, atlas_root)
    images = iter_gallery_images(galleries)
    by_size: dict[int, list[Path]] = defaultdict(list)
    for p in images:
        by_size[p.stat().st_size].append(p)

    by_sha: dict[str, list[Path]] = defaultdict(list)
    sizes: dict[str, int] = {}
    # Hash all files (size prefilter only skips unique sizes with one file —
    # those cannot be exact dupes of another present file).
    for size, paths in by_size.items():
        if len(paths) == 1:
            # still count unique; no group
            p = paths[0]
            h = file_sha256(p)
            by_sha[h].append(p)
            sizes[h] = size
            continue
        for p in paths:
            h = file_sha256(p)
            by_sha[h].append(p)
            sizes[h] = size

    groups: list[DupeGroup] = []
    for sha, paths in sorted(by_sha.items(), key=lambda kv: kv[0]):
        if len(paths) < 2:
            continue
        keeper = pick_keeper(paths, galleries)
        archive = sorted(
            (_rel_to_galleries(p, galleries) for p in paths if p != keeper),
            key=str.lower,
        )
        groups.append(
            DupeGroup(
                sha256=sha,
                keeper=_rel_to_galleries(keeper, galleries),
                archive=archive,
                size_bytes=sizes.get(sha, 0),
            )
        )

    extra = sum(len(g.archive) for g in groups)
    return ScanResult(
        slug=slug,
        galleries=str(galleries),
        file_count=len(images),
        unique_sha=len(by_sha),
        dupe_groups=groups,
        extra_copies=extra,
        scanned_at=datetime.now(timezone.utc).isoformat(),
    )


def write_scan_report(result: ScanResult, *, atlas_root: Path | None = None) -> Path:
    out_dir = archive_dir(result.slug, atlas_root)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = out_dir / f"SCAN_{stamp}.json"
    path.write_text(json.dumps(result.to_dict(), indent=2), encoding="utf-8")
    return path


def _unique_dest(dest_dir: Path, basename: str) -> Path:
    dest = dest_dir / basename
    if not dest.exists():
        return dest
    stem = Path(basename).stem
    suffix = Path(basename).suffix
    n = 2
    while True:
        cand = dest_dir / f"{stem}_{n}{suffix}"
        if not cand.exists():
            return cand
        n += 1


def archive_duplicates(
    slug: str,
    *,
    apply: bool = False,
    atlas_root: Path | None = None,
    scan: ScanResult | None = None,
) -> dict[str, Any]:
    """Dry-run or delete exact extras. The keeper stays in the profile image tree."""
    result = scan or scan_duplicates(slug, atlas_root=atlas_root)
    galleries = gallery_dir(slug, atlas_root)
    arch_root = archive_dir(slug, atlas_root)
    moved: list[dict[str, str]] = []
    planned: list[dict[str, str]] = []

    for group in result.dupe_groups:
        for rel in group.archive:
            src = galleries / Path(rel)
            if not src.is_file():
                planned.append(
                    {
                        "sha256": group.sha256,
                        "from": rel,
                        "to": "",
                        "status": "missing",
                    }
                )
                continue
            entry = {
                "sha256": group.sha256,
                "from": rel,
                "to": "",
                "keeper": group.keeper,
                "status": "planned" if not apply else "deleted",
            }
            planned.append(entry)
            if apply:
                src.unlink()
                moved.append(entry)

    report: dict[str, Any] = {
        "slug": slug,
        "apply": apply,
        "scanned_at": result.scanned_at,
        "file_count_before": result.file_count,
        "dupe_group_count": len(result.dupe_groups),
        "extra_copies": result.extra_copies,
        "planned": len([p for p in planned if p["status"] in {"planned", "moved"}]),
        "moved": len(moved),
        "missing": len([p for p in planned if p["status"] == "missing"]),
        "actions": planned,
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }

    arch_root.mkdir(parents=True, exist_ok=True)
    if apply:
        manifest_path = arch_root / "MANIFEST.json"
        prior: dict[str, Any] = {}
        if manifest_path.is_file():
            try:
                prior = json.loads(manifest_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                prior = {}
        runs = list(prior.get("runs") or [])
        runs.append(report)
        manifest = {
            "slug": slug,
            "updated_at": report["completed_at"],
            "runs": runs,
            "latest": report,
        }
        # also store compact group summary from this scan
        manifest["latest_groups"] = [asdict(g) for g in result.dupe_groups]
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        report["manifest"] = str(manifest_path)
    else:
        dry_path = arch_root / f"DRY_RUN_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json"
        dry_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        report["dry_run_report"] = str(dry_path)

    return report


# --- Phase 2: staged pools -------------------------------------------------


def stage_dir(slug: str, stage: str, *, atlas_root: Path | None = None) -> Path:
    if stage not in STAGE_SET:
        raise ValueError(f"unknown stage {stage!r}")
    return stage_root(slug, atlas_root) / stage


def stage_manifest_path(slug: str, *, atlas_root: Path | None = None) -> Path:
    return metadata_root(slug, atlas_root) / "observations" / "gallery-stages" / "STAGE_MANIFEST.json"


def ensure_stages(slug: str, *, atlas_root: Path | None = None) -> list[str]:
    """Create the live stage only. The numbered ladder after dup-clean is retired."""
    created: list[str] = []
    for name in (STAGE_DUP_CLEAN,):
        d = stage_dir(slug, name, atlas_root=atlas_root)
        if not d.is_dir():
            d.mkdir(parents=True, exist_ok=True)
            created.append(name)
        else:
            d.mkdir(parents=True, exist_ok=True)
    return created


def list_stage_images(slug: str, stage: str, *, atlas_root: Path | None = None) -> list[Path]:
    d = stage_dir(slug, stage, atlas_root=atlas_root)
    if not d.is_dir():
        return []
    return sorted(
        p for p in d.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS
    )


def stage_status(slug: str, *, atlas_root: Path | None = None) -> dict[str, Any]:
    galleries = gallery_dir(slug, atlas_root)
    counts = {name: len(list_stage_images(slug, name, atlas_root=atlas_root)) for name in STAGE_NAMES}
    legacy = sorted(
        p
        for p in galleries.iterdir()
        if p.is_file() and p.suffix.lower() in IMAGE_EXTS
    ) if galleries.is_dir() else []
    imported = galleries / "sources"
    imported_n = sum(
        1
        for p in imported.rglob("*")
        if p.is_file() and p.suffix.lower() in IMAGE_EXTS
    ) if imported.is_dir() else 0
    return {
        "slug": slug,
        "stages": counts,
        "legacy_root_files": len(legacy),
        "imported_files": imported_n,
        "total_staged": sum(counts.values()),
    }


def _legacy_migrate_sources(galleries: Path) -> list[Path]:
    """Find loose and source images not already assigned to a processing stage."""
    out: list[Path] = []
    if not galleries.is_dir():
        return out
    for p in sorted(galleries.iterdir()):
        if p.is_file() and p.suffix.lower() in IMAGE_EXTS:
            out.append(p)
            continue
        if not p.is_dir() or p.name in {"stages", "archive", "collections", "profile"}:
            continue
        if p.name.startswith("_"):
            continue
        for child in sorted(p.rglob("*")):
            if child.is_file() and child.suffix.lower() in IMAGE_EXTS:
                out.append(child)
    return out


def _append_stage_manifest(
    slug: str,
    event: dict[str, Any],
    *,
    atlas_root: Path | None = None,
) -> Path:
    path = stage_manifest_path(slug, atlas_root=atlas_root)
    path.parent.mkdir(parents=True, exist_ok=True)
    prior: dict[str, Any] = {}
    if path.is_file():
        try:
            prior = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            prior = {}
    runs = list(prior.get("runs") or [])
    runs.append(event)
    doc = {
        "slug": slug,
        "updated_at": event.get("completed_at")
        or datetime.now(timezone.utc).isoformat(),
        "runs": runs,
        "latest": event,
    }
    path.write_text(json.dumps(doc, indent=2), encoding="utf-8")
    return path


def migrate_stages(
    slug: str,
    *,
    apply: bool = False,
    atlas_root: Path | None = None,
) -> dict[str, Any]:
    """Move legacy root and non-stage folders into 10_dup_clean."""
    ensure_stages(slug, atlas_root=atlas_root)
    galleries = gallery_dir(slug, atlas_root)
    dest_dir = stage_dir(slug, STAGE_DUP_CLEAN, atlas_root=atlas_root)
    sources = _legacy_migrate_sources(galleries)
    actions: list[dict[str, str]] = []
    moved = 0
    for src in sources:
        dest = _unique_dest(dest_dir, src.name)
        rel_from = _rel_to_galleries(src, galleries)
        rel_to = _rel_to_galleries(dest, galleries)
        entry = {
            "from": rel_from,
            "to": rel_to,
            "status": "moved" if apply else "planned",
        }
        actions.append(entry)
        if apply:
            shutil.move(str(src), str(dest))
            _record_registry_move(slug, src, dest, galleries, atlas_root)
            moved += 1
    report: dict[str, Any] = {
        "op": "migrate-stages",
        "slug": slug,
        "apply": apply,
        "planned": len(actions),
        "moved": moved,
        "actions": actions,
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }
    if apply:
        if moved:
            _sync_registry_projection(slug, atlas_root)
        report["manifest"] = str(
            _append_stage_manifest(slug, report, atlas_root=atlas_root)
        )
    return report


def _move_between_stages(
    slug: str,
    *,
    src_stage: str,
    dest_stage: str,
    limit: int | None,
    apply: bool,
    atlas_root: Path | None = None,
    op: str,
    pick: list[Path] | None = None,
) -> dict[str, Any]:
    ensure_stages(slug, atlas_root=atlas_root)
    galleries = gallery_dir(slug, atlas_root)
    src_dir = stage_dir(slug, src_stage, atlas_root=atlas_root)
    dest_dir = stage_dir(slug, dest_stage, atlas_root=atlas_root)
    images = pick if pick is not None else list_stage_images(
        slug, src_stage, atlas_root=atlas_root
    )
    if limit is not None and limit > 0:
        images = images[:limit]
    actions: list[dict[str, str]] = []
    moved = 0
    for src in images:
        if not src.is_file():
            continue
        dest = _unique_dest(dest_dir, src.name)
        entry = {
            "from": _rel_to_galleries(src, galleries),
            "to": _rel_to_galleries(dest, galleries),
            "status": "moved" if apply else "planned",
        }
        actions.append(entry)
        if apply:
            dest_dir.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dest))
            _record_registry_move(slug, src, dest, galleries, atlas_root)
            moved += 1
    report: dict[str, Any] = {
        "op": op,
        "slug": slug,
        "src_stage": src_stage,
        "dest_stage": dest_stage,
        "apply": apply,
        "planned": len(actions),
        "moved": moved,
        "actions": actions,
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }
    if apply and actions:
        if moved:
            _sync_registry_projection(slug, atlas_root)
        report["manifest"] = str(
            _append_stage_manifest(slug, report, atlas_root=atlas_root)
        )
    return report


def queue_solo(
    slug: str,
    *,
    limit: int = 24,
    apply: bool = False,
    atlas_root: Path | None = None,
) -> dict[str, Any]:
    return _move_between_stages(
        slug,
        src_stage=STAGE_DUP_CLEAN,
        dest_stage=STAGE_SOLO_QUEUE,
        limit=limit,
        apply=apply,
        atlas_root=atlas_root,
        op="queue-solo",
    )


def promote_ready(
    slug: str,
    *,
    limit: int | None = None,
    apply: bool = False,
    atlas_root: Path | None = None,
) -> dict[str, Any]:
    """Back-compat: 21_solo_pass → 30_wave_solo_char (solo_char lane)."""
    return promote_lane(
        slug,
        lane=LANE_SOLO_CHAR,
        limit=limit,
        apply=apply,
        atlas_root=atlas_root,
        op="promote-ready",
    )


def promote_lane(
    slug: str,
    *,
    lane: str,
    limit: int | None = None,
    apply: bool = False,
    atlas_root: Path | None = None,
    op: str | None = None,
) -> dict[str, Any]:
    """Promote classify gate into a wave lane folder."""
    if lane not in LANE_FOLDER:
        raise ValueError(f"unknown lane {lane!r}; valid: {sorted(LANE_FOLDER)}")
    report = _move_between_stages(
        slug,
        src_stage=LANE_SOURCE[lane],
        dest_stage=LANE_FOLDER[lane],
        limit=limit,
        apply=apply,
        atlas_root=atlas_root,
        op=op or "promote-lane",
    )
    report["lane"] = lane
    return report


def migrate_ready_lanes(
    slug: str,
    *,
    apply: bool = False,
    atlas_root: Path | None = None,
) -> dict[str, Any]:
    """Move legacy 90_ready_waves → 30_wave_solo_char."""
    report = _move_between_stages(
        slug,
        src_stage=STAGE_READY_LEGACY,
        dest_stage=STAGE_WAVE_SOLO,
        limit=None,
        apply=apply,
        atlas_root=atlas_root,
        op="migrate-ready-lanes",
    )
    report["lane"] = LANE_SOLO_CHAR
    return report


def gallery_tags_dir(slug: str, *, atlas_root: Path | None = None) -> Path:
    return metadata_root(slug, atlas_root) / "observations" / "gallery-tags"


def route_solo_classify(payload: dict[str, Any]) -> str:
    """Map classify JSON → destination stage name."""
    person = str(payload.get("person_count") or "unknown").strip().lower()
    face = str(payload.get("face_visible") or "none").strip().lower()
    usable = payload.get("usable_identity")
    if not isinstance(usable, bool):
        usable = str(usable).strip().lower() in {"1", "true", "yes"}
    if person in {"2plus", "2+", "2", "multi", "multiple"}:
        return STAGE_MULTI
    if face == "none" or not usable:
        return STAGE_REJECT
    return STAGE_SOLO_PASS


def parse_solo_classify_json(text: str) -> dict[str, Any]:
    payload = json.loads(_strip_fences(text))
    if not isinstance(payload, dict):
        raise ValueError("solo classify root must be an object")
    person = str(payload.get("person_count") or "unknown").strip().lower()
    if person not in {"1", "2plus", "unknown"}:
        if person in {"2", "2+", "multi", "multiple"}:
            person = "2plus"
        else:
            person = "unknown"
    face = str(payload.get("face_visible") or "none").strip().lower()
    if face not in {"full", "partial", "none"}:
        face = "none"
    usable = payload.get("usable_identity")
    if not isinstance(usable, bool):
        usable = str(usable).strip().lower() in {"1", "true", "yes"}
    return {
        "person_count": person,
        "face_visible": face,
        "usable_identity": usable,
    }


def classify_solo(
    slug: str,
    *,
    limit: int = 24,
    apply: bool = False,
    model: str = "vlm-nsfw",
    api: str = DEFAULT_API,
    timeout: float = 240.0,
    atlas_root: Path | None = None,
) -> dict[str, Any]:
    """VLM-classify 20_solo_queue images; with --apply move into 21/22/23."""
    ensure_stages(slug, atlas_root=atlas_root)
    galleries = gallery_dir(slug, atlas_root)
    queued = list_stage_images(slug, STAGE_SOLO_QUEUE, atlas_root=atlas_root)
    if limit > 0:
        queued = queued[:limit]
    actions: list[dict[str, Any]] = []
    moved = 0
    errors = 0
    for src in queued:
        try:
            text = _chat_image(
                src,
                SOLO_CLASSIFY_PROMPT,
                model=model,
                api=api,
                timeout=timeout,
                max_tokens=200,
            )
            parsed = parse_solo_classify_json(text)
            dest_stage = route_solo_classify(parsed)
        except Exception as e:
            errors += 1
            actions.append(
                {
                    "from": _rel_to_galleries(src, galleries),
                    "to": "",
                    "dest_stage": "",
                    "status": "error",
                    "error": str(e),
                }
            )
            continue
        dest_dir = stage_dir(slug, dest_stage, atlas_root=atlas_root)
        dest = _unique_dest(dest_dir, src.name)
        entry: dict[str, Any] = {
            "from": _rel_to_galleries(src, galleries),
            "to": _rel_to_galleries(dest, galleries),
            "dest_stage": dest_stage,
            "classify": parsed,
            "status": "moved" if apply else "planned",
        }
        actions.append(entry)
        if apply:
            dest_dir.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dest))
            _record_registry_move(slug, src, dest, galleries, atlas_root)
            moved += 1
    report: dict[str, Any] = {
        "op": "classify-solo",
        "slug": slug,
        "apply": apply,
        "model": model,
        "planned": len([a for a in actions if a["status"] in {"planned", "moved"}]),
        "moved": moved,
        "errors": errors,
        "actions": actions,
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }
    # tally destinations
    tally: dict[str, int] = defaultdict(int)
    for a in actions:
        if a.get("dest_stage"):
            tally[a["dest_stage"]] += 1
    report["dest_tally"] = dict(tally)
    if apply:
        if moved:
            _sync_registry_projection(slug, atlas_root)
        report["manifest"] = str(
            _append_stage_manifest(slug, report, atlas_root=atlas_root)
        )
    return report
