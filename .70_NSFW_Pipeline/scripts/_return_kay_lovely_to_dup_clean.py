"""One-shot: return kay_lovely_2 stills from retired stages into 10_dup_clean."""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path

from comfyui_harness.gallery_organize import (
    IMAGE_EXTS,
    STAGE_DUP_CLEAN,
    _append_stage_manifest,
    _record_registry_move,
    _rel_to_galleries,
    _sync_registry_projection,
    _unique_dest,
    gallery_dir,
    stage_dir,
    stage_root,
)

SLUG = "kay_lovely_2"
RETIRED = (
    "00_inbox",
    "20_solo_queue",
    "21_solo_pass",
    "22_multi_hold",
    "23_reject",
    "30_wave_solo_char",
    "31_wave_multi_act",
    "32_second_pass",
    "34_MFF",
    "35_MFM",
    "36_Group",
    "40_VLM tagged",
    "50_LLM Focused Review",
    "51_Second Pass",
    "52_Third Pass",
    "55_User_Reviewed",
    "90_ready_waves",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    galleries = gallery_dir(SLUG)
    root = stage_root(SLUG)
    dest_dir = stage_dir(SLUG, STAGE_DUP_CLEAN)
    dest_dir.mkdir(parents=True, exist_ok=True)
    known = {sha256(p): p for p in dest_dir.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS}
    moved: list[dict[str, str]] = []
    dropped: list[str] = []
    source_dirs = [root / name for name in RETIRED]
    if root.is_dir():
        source_dirs.extend(
            child for child in root.iterdir()
            if child.is_dir() and child.name != STAGE_DUP_CLEAN and child not in source_dirs
        )
    for source_dir in source_dirs:
        if not source_dir.is_dir():
            continue
        for src in sorted(p for p in source_dir.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS):
            digest = sha256(src)
            if digest in known:
                src.unlink()
                sidecar = src.with_suffix(".txt")
                if sidecar.is_file():
                    sidecar.unlink()
                dropped.append(_rel_to_galleries(src, galleries))
                continue
            dest = _unique_dest(dest_dir, src.name)
            src.replace(dest)
            sidecar = src.with_suffix(".txt")
            if sidecar.is_file():
                sidecar.replace(dest.with_suffix(".txt"))
            _record_registry_move(SLUG, src, dest, galleries, None)
            known[digest] = dest
            moved.append(
                {
                    "from": _rel_to_galleries(src, galleries),
                    "to": _rel_to_galleries(dest, galleries),
                }
            )
        for child in list(source_dir.iterdir()):
            if child.is_dir() and not any(child.iterdir()):
                child.rmdir()
        if source_dir.is_dir() and not any(source_dir.iterdir()):
            source_dir.rmdir()
    manifest = _append_stage_manifest(
        SLUG,
        {
            "op": "return-retired-stages-to-dup-clean",
            "completed_at": datetime.now(timezone.utc).isoformat(),
            "moved": len(moved),
            "exact_dupes_removed": len(dropped),
            "files": moved,
            "dropped": dropped,
        },
    )
    _sync_registry_projection(SLUG, None)
    print(f"moved={len(moved)} dropped={len(dropped)} manifest={manifest}")
    print(f"dup_clean={sum(1 for p in dest_dir.iterdir() if p.suffix.lower() in IMAGE_EXTS)}")


if __name__ == "__main__":
    main()
