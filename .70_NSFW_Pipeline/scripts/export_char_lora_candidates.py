#!/usr/bin/env python3
"""Build a tagged Character LoRA *candidate* pack for mix picking (≥100 solos).

Not the final train set. Copies face-clear solo stages, diversifies across
gallery sets, WD14-tags via Kohya sd-scripts, prepends Atlas trigger.

```text
cd D:\.000_AI\.70_NSFW_Pipeline
python scripts/export_char_lora_candidates.py --slug kira_queen --min 100
python scripts/export_char_lora_candidates.py --slug kira_queen --min 120 --skip-wd14
```
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import shutil
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent
_PIPELINE = _SCRIPTS.parent
_HUB = _PIPELINE.parent
for _p in (_PIPELINE, _SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from comfyui_harness.gallery_observations import ATLAS_ROOT
from comfyui_harness.atlas_profile_paths import stage_dir

from export_char_lora_dataset import (  # noqa: E402
    DEFAULT_CKPT,
    IMAGE_EXTS,
    _trigger_safe,
    load_trigger,
)

DATASETS_ROOT = _HUB / ".20_Matrix_Seeds" / "char_lora_datasets"
KOHYA_ROOT = _HUB / "tools" / "kohya_ss"
WD14_SCRIPT = KOHYA_ROOT / "sd-scripts" / "finetune" / "tag_images_by_wd14_tagger.py"
WD14_MODEL_DIR = KOHYA_ROOT / "wd14_tagger_model"

# Solo-only stages. Never pull 31_wave_multi_act into char candidates.
SOURCE_STAGES = (
    "55_User_Reviewed",
    "30_wave_solo_char",
    "32_second_pass",
)

# Identity tags to strip so the trigger can own face/hair/eyes (edit REVIEW).
UNDESIRED_IDENTITY = (
    "black hair,blue eyes,brown eyes,green eyes,black eyes,blonde hair,blond hair,"
    "brown hair,red hair,aqua eyes,purple eyes,grey eyes,gray eyes,"
    "long hair,short hair,medium hair,straight hair,wavy hair,curly hair,"
    "bangs,parted bangs,sidelocks,ponytail,braid,"
    "1girl,solo,woman,female focus,"
    "realistic,photorealistic,photo \\(medium\\)"
)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def gallery_key(name: str) -> str:
    stem = Path(name).stem
    if stem.startswith("_ref"):
        return "_ref"
    parts = stem.split("_")
    if parts and parts[0].isdigit():
        return parts[0]
    if len(parts) >= 2 and parts[0] == "g":
        return f"g_{parts[1]}"
    return parts[0] if parts else stem


def list_stage_images(slug: str, atlas_root: Path, stage: str) -> list[Path]:
    d = stage_dir(slug, stage, atlas_root)
    if not d.is_dir():
        return []
    return sorted(
        p for p in d.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS
    )


def select_candidates(
    *,
    slug: str,
    atlas_root: Path,
    min_count: int,
    max_count: int,
) -> list[dict]:
    """Prefer 40 keepers, then diversify round-robin across solo stages."""
    by_key: dict[str, list[dict]] = defaultdict(list)
    seen_names: set[str] = set()

    for stage in SOURCE_STAGES:
        for path in list_stage_images(slug, atlas_root, stage):
            if path.name in seen_names:
                continue
            seen_names.add(path.name)
            by_key[gallery_key(path.name)].append(
                {"path": path, "stage": stage, "gallery_key": gallery_key(path.name)}
            )

    # Prefer keepers first (all of 40), then round-robin the rest.
    selected: list[dict] = []
    selected_names: set[str] = set()
    for infos in by_key.values():
        for info in infos:
            if info["stage"] == "55_User_Reviewed":
                selected.append(info)
                selected_names.add(info["path"].name)

    queues = {
        k: [i for i in v if i["path"].name not in selected_names]
        for k, v in sorted(by_key.items())
    }
    # Round-robin until max_count
    while len(selected) < max_count:
        progressed = False
        for key in list(queues.keys()):
            q = queues[key]
            if not q:
                continue
            selected.append(q.pop(0))
            progressed = True
            if len(selected) >= max_count:
                break
        if not progressed:
            break

    if len(selected) < min_count:
        raise SystemExit(
            f"Only {len(selected)} solo candidates for {slug} "
            f"(need ≥{min_count}). Stages checked: {SOURCE_STAGES}"
        )
    return selected


def write_review_html(root: Path, files_meta: list[dict], trigger: str) -> Path:
    cards = []
    for f in files_meta:
        rel = f["dest"]
        cap = html.escape(f.get("caption") or "")
        src_stage = html.escape(f.get("source_stage") or "")
        cards.append(
            f'<figure><img src="{html.escape(rel)}" loading="lazy"/>'
            f"<figcaption><code>{html.escape(Path(rel).name)}</code><br/>"
            f"<small>{src_stage}</small><br/>{cap}</figcaption></figure>"
        )
    body = "\n".join(cards)
    doc = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"/>
<title>{html.escape(trigger)} char LoRA candidates</title>
<style>
body{{font-family:system-ui,sans-serif;margin:1rem;background:#111;color:#eee}}
h1{{font-size:1.2rem}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:12px}}
figure{{margin:0;background:#1a1a1a;padding:8px;border-radius:6px}}
img{{width:100%;height:280px;object-fit:cover;background:#000}}
figcaption{{font-size:11px;margin-top:6px;line-height:1.35;word-break:break-word}}
code{{color:#9cf}}
</style></head><body>
<h1>{html.escape(trigger)} — candidate pack ({len(files_meta)} images)</h1>
<p>Pick ~25–40 face-clear solos (≈⅓ face-forward). Copy keepers into
<code>media/images/stages/55_User_Reviewed/</code>, then run
<code>export_char_lora_dataset.py</code>. Captions are WD14 + trigger — edit before train.</p>
<div class="grid">
{body}
</div></body></html>
"""
    out = root / "REVIEW.html"
    out.write_text(doc, encoding="utf-8")
    return out


def prepend_trigger_captions(
    images_dir: Path, trigger: str, *, strip_identity: bool
) -> dict[str, str]:
    """Rewrite .txt beside each image: trigger, 1girl, <wd14 tags>."""
    drop: set[str] = set()
    if strip_identity:
        for part in UNDESIRED_IDENTITY.split(","):
            t = part.strip().lower()
            if t:
                drop.add(t)
                drop.add(t.replace(" ", "_"))

    out: dict[str, str] = {}
    for img in sorted(images_dir.iterdir()):
        if img.suffix.lower() not in IMAGE_EXTS:
            continue
        txt = img.with_suffix(".txt")
        raw = txt.read_text(encoding="utf-8").strip() if txt.is_file() else ""
        tags = [t.strip() for t in re.split(r"[,\n]", raw) if t.strip()]
        cleaned: list[str] = []
        seen: set[str] = set()
        for t in tags:
            key = t.lower().replace("_", " ")
            key_us = t.lower()
            if strip_identity and (key in drop or key_us in drop):
                continue
            if key in {"1girl", "solo", "woman"}:
                continue
            if key == trigger.lower():
                continue
            if key in seen:
                continue
            seen.add(key)
            cleaned.append(t.replace("_", " ") if "_" in t else t)
        caption = f"{trigger}, 1girl"
        if cleaned:
            caption = f"{caption}, " + ", ".join(cleaned)
        txt.write_text(caption + "\n", encoding="utf-8")
        out[img.name] = caption
    return out


def run_wd14(images_dir: Path, *, thresh: float, batch_size: int) -> None:
    if not WD14_SCRIPT.is_file():
        raise SystemExit(f"WD14 script missing: {WD14_SCRIPT}")
    if not shutil.which("uv"):
        raise SystemExit("uv not found — required to run Kohya WD14 tagger")
    WD14_MODEL_DIR.mkdir(parents=True, exist_ok=True)
    cmd = [
        "uv",
        "run",
        "--link-mode=copy",
        "--index-strategy",
        "unsafe-best-match",
        "python",
        str(WD14_SCRIPT),
        str(images_dir),
        "--onnx",
        "--repo_id",
        "SmilingWolf/wd-v1-4-convnextv2-tagger-v2",
        "--model_dir",
        str(WD14_MODEL_DIR),
        "--caption_extension",
        ".txt",
        "--thresh",
        str(thresh),
        "--general_threshold",
        str(thresh),
        "--character_threshold",
        "1.1",
        "--batch_size",
        str(batch_size),
        "--max_data_loader_n_workers",
        "2",
        "--remove_underscore",
        "--undesired_tags",
        UNDESIRED_IDENTITY,
    ]
    print("WD14:", " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=str(KOHYA_ROOT), check=True)


def export_candidates(
    *,
    slug: str,
    atlas_root: Path,
    min_count: int,
    max_count: int,
    skip_wd14: bool,
    thresh: float,
    batch_size: int,
    pretrained: Path,
) -> dict:
    trigger = load_trigger(slug, atlas_root)
    safe = _trigger_safe(trigger)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_id = f"{slug}_candidates_{stamp}"
    root = DATASETS_ROOT / slug / run_id
    images_dir = root / "images"
    images_dir.mkdir(parents=True, exist_ok=True)

    picks = select_candidates(
        slug=slug,
        atlas_root=atlas_root,
        min_count=min_count,
        max_count=max_count,
    )

    files_meta: list[dict] = []
    for i, info in enumerate(picks, 1):
        src: Path = info["path"]
        dest_name = f"{i:03d}_{src.name}"
        dest = images_dir / dest_name
        shutil.copy2(src, dest)
        # stub until WD14
        stub = f"{trigger}, 1girl\n"
        dest.with_suffix(".txt").write_text(stub, encoding="utf-8")
        files_meta.append(
            {
                "dest": f"images/{dest_name}",
                "source": str(src),
                "source_stage": info["stage"],
                "gallery_key": info["gallery_key"],
                "sha256": _sha256(src),
                "caption": stub.strip(),
            }
        )

    if not skip_wd14:
        run_wd14(images_dir, thresh=thresh, batch_size=batch_size)
        captions = prepend_trigger_captions(
            images_dir, trigger, strip_identity=True
        )
        for f in files_meta:
            name = Path(f["dest"]).name
            if name in captions:
                f["caption"] = captions[name]
    else:
        print("WARN skipped WD14 — stubs only", file=sys.stderr)

    review = write_review_html(root, files_meta, trigger)
    (root / "REVIEW.md").write_text(
        f"""# {slug} — char LoRA candidate pack

**Purpose:** pick the train mix (target **25–40** keepers), not train as-is.

| | |
|---|---|
| Images | {len(files_meta)} |
| Trigger | `{trigger}` |
| Train host | CRP v18 (`{pretrained.name}`) |
| Review UI | open `REVIEW.html` in a browser |
| Next | copy chosen faces into `media/images/stages/55_User_Reviewed/` → `export_char_lora_dataset.py` |

Captions = WD14 general tags + `{trigger}, 1girl` prefix. Identity hair/eye tags stripped.
Hand-edit before any production train. Exclude multi/act/fluid frames from the final 40.
""",
        encoding="utf-8",
    )

    by_stage: dict[str, int] = defaultdict(int)
    by_key: dict[str, int] = defaultdict(int)
    for f in files_meta:
        by_stage[f["source_stage"]] += 1
        by_key[f["gallery_key"]] += 1

    manifest = {
        "kind": "char_lora_candidates",
        "slug": slug,
        "run_id": run_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "trigger": trigger,
        "trigger_safe": safe,
        "image_count": len(files_meta),
        "min_requested": min_count,
        "max_requested": max_count,
        "wd14": not skip_wd14,
        "pretrained_model": str(pretrained),
        "images_dir": str(images_dir),
        "review_html": str(review),
        "stage_counts": dict(by_stage),
        "gallery_key_counts": dict(sorted(by_key.items(), key=lambda kv: (-kv[1], kv[0]))),
        "character_profile_mutated": False,
        "note": (
            "Candidate pool for mix selection. Promote ~25–40 into 55_User_Reviewed "
            "before export_char_lora_dataset / Kohya train."
        ),
        "files": files_meta,
    }
    man_path = root / "CANDIDATE_MANIFEST.json"
    man_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--slug", required=True)
    ap.add_argument("--atlas-root", type=Path, default=ATLAS_ROOT)
    ap.add_argument("--min", type=int, default=100, help="Minimum candidates")
    ap.add_argument(
        "--max",
        type=int,
        default=0,
        help="Cap (default: max(min, 120) for headroom over --min)",
    )
    ap.add_argument("--skip-wd14", action="store_true")
    ap.add_argument("--thresh", type=float, default=0.35)
    ap.add_argument("--batch-size", type=int, default=4)
    ap.add_argument("--pretrained", type=Path, default=DEFAULT_CKPT)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    max_count = args.max if args.max > 0 else max(args.min, 120)
    if max_count < args.min:
        raise SystemExit("--max must be >= --min")

    manifest = export_candidates(
        slug=args.slug,
        atlas_root=args.atlas_root,
        min_count=args.min,
        max_count=max_count,
        skip_wd14=bool(args.skip_wd14),
        thresh=args.thresh,
        batch_size=args.batch_size,
        pretrained=args.pretrained,
    )
    print(
        f"export-char-lora-candidates slug={manifest['slug']} "
        f"images={manifest['image_count']} run_id={manifest['run_id']}"
    )
    print(f"images_dir={manifest['images_dir']}")
    print(f"review={manifest['review_html']}")
    print(f"stages={manifest['stage_counts']}")
    if args.json:
        print(
            json.dumps(
                {k: v for k, v in manifest.items() if k != "files"},
                indent=2,
            )
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
