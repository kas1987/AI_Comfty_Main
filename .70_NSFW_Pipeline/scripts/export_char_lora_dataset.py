#!/usr/bin/env python3
"""Export Atlas keepers → Kohya LoRA dataset pack.

```text
python scripts/export_char_lora_dataset.py --slug kira_queen
python scripts/export_char_lora_dataset.py --slug kira_queen --zip
```
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sqlite3
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

_PIPELINE = Path(__file__).resolve().parents[1]
_HUB = _PIPELINE.parent
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))

from comfyui_harness.gallery_observations import ATLAS_ROOT, DEFAULT_DB, connect
from comfyui_harness.atlas_profile_paths import images_root, metadata_root, profile_metadata_path, stage_dir

DATASETS_ROOT = _HUB / ".20_Matrix_Seeds" / "char_lora_datasets"
STAGE_TAGGED = "55_User_Reviewed"
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
# Screening Triad default gen/train host (CRP v18). Not PR23/ULTRA.
TARGET_KEEPERS = (25, 40)
CAPTION_RULES = """\
# Character LoRA captions

W1–W6 wave extract is archived. A caption is one line.

Each line starts `{trigger}, 1girl`. Tag only what changes between photos:
shot, view, pose or act, clothing, setting.
Add `1boy, penis` when a partner is actually in the frame.
Leave face, hair color, eyes, cup, ethnicity, aliases, and VLM wave JSON off the line.

```text
{trigger}, 1girl, close-up, looking at viewer, nude, indoors
{trigger}, 1girl, full body, from side, standing, lingerie, simple background
{trigger}, 1girl, 1boy, penis, cowgirl, nude, on bed
```

Train on CRP v18. About 25–40 face-clear stills.
"""

DEFAULT_CKPT = (
    _HUB
    / "Models"
    / "checkpoints"
    / "Pony"
    / "cyberrealisticPony_v180Coreshift_pruned_fp16.safetensors"
)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _trigger_safe(trigger: str) -> str:
    s = re.sub(r"[^\w\-]+", "_", trigger.strip().lower(), flags=re.ASCII)
    s = re.sub(r"_+", "_", s).strip("_")
    return s or "char"


def load_trigger(slug: str, atlas_root: Path) -> str:
    path = profile_metadata_path(slug, "CHARACTER_PROFILE.json", atlas_root)
    if not path.is_file():
        return slug.replace("_", " ")
    data = json.loads(path.read_text(encoding="utf-8"))
    return str(data.get("trigger_word") or slug.replace("_", " ")).strip()


def list_stage_keepers(slug: str, atlas_root: Path) -> list[Path]:
    d = stage_dir(slug, STAGE_TAGGED, atlas_root)
    if not d.is_dir():
        return []
    return sorted(
        p for p in d.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS
    )


def load_locked_examples(slug: str, atlas_root: Path) -> list[dict]:
    """Load the reviewed Atlas lock; never widen a locked set from gallery state."""
    profile_root = (atlas_root / slug).resolve()
    lock_path = metadata_root(slug, atlas_root) / "training" / "legacy" / "char_lora" / "CHAR_LORA_SET.json"
    if not lock_path.is_file():
        raise SystemExit(f"No LoRA lock manifest for {slug}: {lock_path}")
    try:
        lock_bytes = lock_path.read_bytes()
        lock = json.loads(lock_bytes.decode("utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise SystemExit(f"Cannot read LoRA lock manifest: {type(exc).__name__}") from exc
    if lock.get("slug") != slug or lock.get("status") != "locked":
        raise SystemExit(f"LoRA lock must identify {slug} and have status 'locked'")
    rows = lock.get("images")
    if not isinstance(rows, list) or not rows:
        raise SystemExit(f"LoRA lock has no examples: {lock_path}")
    if lock.get("image_count") != len(rows):
        raise SystemExit(f"LoRA lock image_count does not match its examples: {lock_path}")

    result = []
    lock_sha256 = hashlib.sha256(lock_bytes).hexdigest()
    seen_paths = set()
    for index, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            raise SystemExit(f"LoRA lock example {index} must be an object")
        rel = row.get("relative_path")
        caption = row.get("caption")
        expected_sha = row.get("sha256")
        if not isinstance(rel, str) or not rel or not isinstance(caption, str) or not caption.strip():
            raise SystemExit(f"LoRA lock example {index} requires relative_path and caption")
        if not isinstance(expected_sha, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_sha):
            raise SystemExit(f"LoRA lock example {index} requires a lowercase SHA-256")
        path = (images_root(slug, atlas_root) / rel).resolve()
        if not path.is_relative_to(profile_root) or not path.is_file():
            raise SystemExit(f"LoRA lock asset is missing or escapes the profile folder: {rel}")
        if path.suffix.lower() not in IMAGE_EXTS:
            raise SystemExit(f"LoRA lock asset is not a supported image: {rel}")
        if path in seen_paths:
            raise SystemExit(f"LoRA lock repeats an asset path: {rel}")
        seen_paths.add(path)
        actual_sha = _sha256(path)
        if actual_sha != expected_sha:
            raise SystemExit(f"LoRA lock asset hash changed; review required: {rel}")
        result.append({
            "path": path,
            "caption": caption.strip(),
            "lock_ordinal": row.get("ordinal", index),
            "sha256": actual_sha,
            "lock_sha256": lock_sha256,
            "relative_path": rel,
        })
    return result


def list_hub_accepted(
    slug: str, hub_db: Path, atlas_root: Path
) -> list[tuple[Path, int | None]]:
    """Return (path, obs_id) for accepted hub rows whose file still exists."""
    if not hub_db.is_file():
        return []
    con = connect(hub_db)
    rows = con.execute(
        """
        SELECT o.obs_id, f.relative_path, f.sha256
        FROM image_observation o
        JOIN image_file f ON f.image_id = o.image_id
        WHERE f.slug = ? AND o.status = 'accepted'
        ORDER BY o.obs_id
        """,
        (slug,),
    ).fetchall()
    con.close()
    gdir = images_root(slug, atlas_root)
    out: list[tuple[Path, int | None]] = []
    for row in rows:
        rel = str(row["relative_path"] or "")
        path = gdir / "stages" / rel
        if path.is_file():
            out.append((path, int(row["obs_id"])))
            continue
        # basename fallback (path may have moved to 40)
        name = Path(rel).name
        for stage in (STAGE_TAGGED, "30_wave_solo_char"):
            cand = gdir / "stages" / stage / name
            if cand.is_file():
                out.append((cand, int(row["obs_id"])))
                break
    return out


def export_dataset(
    *,
    slug: str,
    atlas_root: Path,
    hub_db: Path,
    repeats: int,
    caption_extra: str,
    make_zip: bool,
    pretrained: Path,
) -> dict:
    trigger = load_trigger(slug, atlas_root)
    safe = _trigger_safe(trigger)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_id = f"{slug}_char_{stamp}"
    root = DATASETS_ROOT / slug / run_id
    img_parent = root / "img"
    repeats_dir = img_parent / f"{repeats}_{safe} woman"
    repeats_dir.mkdir(parents=True, exist_ok=True)

    # The versioned Atlas lock is the only selection/caption authority.
    locked_examples = load_locked_examples(slug, atlas_root)
    rules = root / "CAPTION_RULES.md"
    rules.write_text(
        CAPTION_RULES.replace("{trigger}", trigger),
        encoding="utf-8",
    )

    files_meta: list[dict] = []
    for i, info in enumerate(locked_examples, 1):
        src: Path = info["path"]
        dest_name = f"{i:03d}_{src.stem}{src.suffix.lower()}"
        dest = repeats_dir / dest_name
        shutil.copy2(src, dest)
        caption = info["caption"]
        if caption_extra.strip():
            caption = f"{caption}, {caption_extra.strip()}"
        txt = dest.with_suffix(".txt")
        txt.write_text(caption + "\n", encoding="utf-8")
        files_meta.append(
            {
                "dest": dest.relative_to(root).as_posix(),
                "source": str(src),
                "sha256": info["sha256"],
                "source_kind": "atlas_training_lock",
                "lock_manifest": str((atlas_root / slug / "char_lora" / "CHAR_LORA_SET.json")),
                "lock_ordinal": info["lock_ordinal"],
                "lock_relative_path": info["relative_path"],
                "caption": caption,
            }
        )

    zip_path = None
    if make_zip:
        zip_path = root / f"{slug}_char_lora.zip"
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for p in repeats_dir.iterdir():
                if p.is_file():
                    zf.write(p, arcname=p.name)

    preset_path = _PIPELINE / "char_lora" / "presets" / "pony_char_prodigy.json"
    manifest = {
        "slug": slug,
        "run_id": run_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "trigger": trigger,
        "trigger_safe": safe,
        "repeats": repeats,
        "image_count": len(files_meta),
        "lock_manifest": str(atlas_root / slug / "char_lora" / "CHAR_LORA_SET.json"),
        "lock_hash": locked_examples[0]["lock_sha256"],
        "kohya_image_folder": str(img_parent),
        "kohya_repeats_folder": str(repeats_dir),
        "pretrained_model": str(pretrained),
        "output_dir": str(_HUB / "Models" / "loras" / "Pony" / "characters" / slug),
        "preset": str(
            preset_path
        ),
        "preset_sha256": _sha256(preset_path) if preset_path.is_file() else None,
        "zip": str(zip_path) if zip_path else None,
        "character_profile_mutated": False,
        "training_status": "dataset_exported_not_started",
        "files": files_meta,
        "caption_policy": "caption copied from the locked Atlas training-set manifest",
        "keeper_target": list(TARGET_KEEPERS),
        "note": (
            "Examples and captions are copied from the locked Atlas metadata manifest. "
            f"Target {TARGET_KEEPERS[0]}–{TARGET_KEEPERS[1]} face-clear stills. "
            "Packs under 20 images are path checks."
        ),
    }
    man_path = root / "DATASET_MANIFEST.json"
    man_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    out_dir = Path(manifest["output_dir"])
    out_dir.mkdir(parents=True, exist_ok=True)
    return manifest


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--slug", required=True)
    ap.add_argument("--atlas-root", type=Path, default=ATLAS_ROOT)
    ap.add_argument("--db", type=Path, default=DEFAULT_DB)
    ap.add_argument("--repeats", type=int, default=10)
    ap.add_argument(
        "--caption-extra",
        default="",
        help="Extra tags appended after trigger, 1girl",
    )
    ap.add_argument("--zip", action="store_true")
    ap.add_argument(
        "--pretrained",
        type=Path,
        default=DEFAULT_CKPT,
        help="Train ckpt path recorded in manifest",
    )
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    manifest = export_dataset(
        slug=args.slug,
        atlas_root=args.atlas_root,
        hub_db=args.db,
        repeats=args.repeats,
        caption_extra=args.caption_extra,
        make_zip=bool(args.zip),
        pretrained=args.pretrained,
    )
    low, high = TARGET_KEEPERS
    count = manifest["image_count"]
    print(
        f"export-char-lora slug={manifest['slug']} images={count} "
        f"target={low}-{high} run_id={manifest['run_id']}"
    )
    if count < low:
        print(
            f"WARN {count} keepers is under the {low}–{high} character set. "
            "Add face-clear keepers to 55_User_Reviewed before a production train.",
            file=sys.stderr,
        )
    print(f"img_folder={manifest['kohya_image_folder']}")
    print(f"manifest={Path(manifest['kohya_image_folder']).parent / 'DATASET_MANIFEST.json'}")
    if manifest.get("zip"):
        print(f"zip={manifest['zip']}")
    if not args.pretrained.is_file():
        print(f"WARN pretrained missing: {args.pretrained}", file=sys.stderr)
    if args.json:
        print(json.dumps({k: v for k, v in manifest.items() if k != "files"}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
