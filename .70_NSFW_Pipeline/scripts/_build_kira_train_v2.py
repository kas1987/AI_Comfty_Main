#!/usr/bin/env python3
"""Kira CRP char LoRA train v2 — primarily NSFW nude close+far."""
from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

_PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_PIPELINE))
sys.path.insert(0, str(_PIPELINE / "scripts"))

from comfyui_harness.gallery_observations import ATLAS_ROOT
from export_char_lora_dataset import DEFAULT_CKPT, export_dataset

CAND = (
    Path(r"D:\.000_AI\.20_Matrix_Seeds\char_lora_datasets\kira_queen")
    / "kira_queen_candidates_20261012T193023Z"
    / "images"
)
ATLAS40 = ATLAS_ROOT / ".01_Active_Atlas_Profiles" / "kira_queen" / "media" / "images" / "stages" / "55_User_Reviewed"
TRAIN_ROOT = Path(r"D:\.000_AI\.20_Matrix_Seeds\char_lora_datasets\kira_queen")

# Primarily NSFW: nude close + nude far, thin lingerie spice. No office/clothed lane.
PICKS: list[tuple[str, str, str]] = [
    # --- nude CLOSE / upper ---
    (
        "071__ref_pornpics_g_1840_006.jpg",
        "nude_close",
        "kira queen, 1girl, upper body, looking at viewer, nude, wet, shower, holding showerhead, bathroom, smile",
    ),
    (
        "107__ref_pornpics_g_1840_010.jpg",
        "nude_close",
        "kira queen, 1girl, upper body, looking at viewer, nude, wet, shower, holding showerhead, from above, bathroom",
    ),
    (
        "100_83256308_011_4652.jpg",
        "nude_close",
        "kira queen, 1girl, upper body, looking at viewer, nude, wet, soap, crossed arms, under breasts, shower, bathroom",
    ),
    (
        "010_46819864_006_e84e.jpg",
        "nude_close",
        "kira queen, 1girl, upper body, looking at viewer, topless, nipples, bra pull, hands on breasts, red nails, indoors",
    ),
    (
        "044_g_4207_001.jpg",
        "nude_close",
        "kira queen, 1girl, upper body, looking at viewer, smile, nude, topless, nipples, lying, from above, bed, indoors",
    ),
    (
        "042_g_3549_001.jpg",
        "nude_close",
        "kira queen, 1girl, upper body, looking at viewer, smile, topless, nipples, lying on bed, arms across chest, indoors",
    ),
    (
        "090_46819864_016_b00b.jpg",
        "nude_close",
        "kira queen, 1girl, upper body, looking at viewer, smile, topless, nipples, sitting, holding cup, stockings, couch, indoors",
    ),
    (
        "022_83256308_004_635f.jpg",
        "nude_close",
        "kira queen, 1girl, cowboy shot, looking at viewer, topless, nipples, bra pull, white lingerie, panties, bedroom, indoors",
    ),
    (
        "064_83256308_007_7441.jpg",
        "nude_close",
        "kira queen, 1girl, cowboy shot, looking at viewer, topless, nipples, bra pull, white lingerie, hand on panties, bedroom, indoors",
    ),
    (
        "047_g_7352_001.jpg",
        "nude_close",
        "kira queen, 1girl, cowboy shot, looking at viewer, see-through, lace robe, nipples, shower, bathroom, indoors",
    ),
    (
        "045_g_4484_001.jpg",
        "nude_close",
        "kira queen, 1girl, upper body, looking at viewer, lingerie, sheer bra, see-through, nipples, indoors",
    ),
    (
        "114_g_2236_003.jpg",
        "nude_close",
        "kira queen, 1girl, cowboy shot, looking at viewer, nude, wet, shower, holding showerhead, bathroom, indoors",
    ),
    # --- nude FAR / full body ---
    (
        "039_g_2236_001.jpg",
        "nude_far",
        "kira queen, 1girl, full body, looking at viewer, nude, wet, shower, holding showerhead, bathroom, indoors",
    ),
    (
        "003_30762688_002_2045.jpg",
        "nude_far",
        "kira queen, 1girl, full body, looking at viewer, topless, nipples, black panties, sitting, legs spread, bathroom, indoors",
    ),
    (
        "035_g_0502_001.jpg",
        "nude_far",
        "kira queen, 1girl, full body, looking at viewer, open clothes, sheer robe, breasts, nipples, stockings, high heels, standing, stairs, indoors",
    ),
    (
        "085_g_4484_002.jpg",
        "nude_far",
        "kira queen, 1girl, cowboy shot, looking at viewer, topless, nipples, garter belt, stockings, panties, standing, indoors",
    ),
    (
        "096_66525512_004_cb33.jpg",
        "nude_far",
        "kira queen, 1girl, cowboy shot, looking at viewer, smile, topless, nipples, hand on breast, pink panties, standing, indoors",
    ),
    (
        "075_g_0502_002.jpg",
        "nude_far",
        "kira queen, 1girl, full body, looking at viewer, open clothes, sheer robe, breasts, nipples, stockings, high heels, standing, stairs, indoors",
    ),
    (
        "082_g_3549_002.jpg",
        "nude_far",
        "kira queen, 1girl, full body, looking at viewer, nude, lying, indoors",
    ),
    (
        "086_g_7352_002.jpg",
        "nude_far",
        "kira queen, 1girl, full body, looking at viewer, nude, standing, indoors",
    ),
    (
        "118_g_3611_006.jpg",
        "nude_far",
        "kira queen, 1girl, full body, looking at viewer, tube top, panties pull, pussy, standing, shower, bathroom, indoors",
    ),
    (
        "074_g_0450_002.jpg",
        "nude_far",
        "kira queen, 1girl, full body, looking at viewer, nude, standing, shower, bathroom, indoors",
    ),
    (
        "079_g_2236_002.jpg",
        "nude_far",
        "kira queen, 1girl, cowboy shot, nude, wet, soap, one leg up, from below, shower, bathroom, indoors",
    ),
    # --- thin lingerie spice (NSFW, not clothed) ---
    (
        "002_28425211_001_f76d.jpg",
        "lingerie",
        "kira queen, 1girl, full body, looking at viewer, tube top, pink panties, barefoot, standing, indoors",
    ),
    (
        "027_91516935_001_3502.jpg",
        "lingerie",
        "kira queen, 1girl, full body, looking at viewer, black lingerie, bra, panties, stockings, high heels, standing, studio, indoors",
    ),
    (
        "009_30762688_007_3cf9.jpg",
        "lingerie",
        "kira queen, 1girl, full body, looking at viewer, black lingerie, bra, stockings, lace robe, high heels, bathroom, indoors",
    ),
    (
        "011_48584130_005_9ac8.jpg",
        "lingerie",
        "kira queen, 1girl, upper body, looking at viewer, lingerie, bra, red lace, necklace, red nails, indoors",
    ),
    (
        "004_48584130_004_6d8c.jpg",
        "lingerie",
        "kira queen, 1girl, cowboy shot, looking at viewer, lingerie, red robe, open clothes, kneeling on bed, bedroom, indoors",
    ),
    (
        "015_58529604_007_ce4b.jpg",
        "lingerie",
        "kira queen, 1girl, looking at viewer, lingerie, thighhighs, reclining, holding phone, from above, spread legs, indoors",
    ),
]


def main() -> int:
    missing = [n for n, _, _ in PICKS if not (CAND / n).is_file()]
    if missing:
        raise SystemExit(f"missing candidates: {missing}")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    pack = TRAIN_ROOT / f"kira_queen_train_v2_{stamp}"
    img_dir = pack / "img" / "10_kira_queen woman"
    img_dir.mkdir(parents=True, exist_ok=True)
    ATLAS40.mkdir(parents=True, exist_ok=True)

    files_meta = []
    bucket_counts: dict[str, int] = {}
    for i, (name, bucket, caption) in enumerate(PICKS, 1):
        src = CAND / name
        orig = name.split("_", 1)[1] if name[:3].isdigit() and "_" in name else name
        dest_name = f"{i:03d}_{orig}"
        dest = img_dir / dest_name
        shutil.copy2(src, dest)
        dest.with_suffix(".txt").write_text(caption + "\n", encoding="utf-8")
        bucket_counts[bucket] = bucket_counts.get(bucket, 0) + 1
        files_meta.append(
            {
                "dest": dest.relative_to(pack).as_posix(),
                "atlas_40_name": orig,
                "source_candidate": name,
                "bucket": bucket,
                "caption": caption,
            }
        )

    for old in ATLAS40.iterdir():
        if old.is_file():
            old.unlink()
    for f in files_meta:
        shutil.copy2(pack / f["dest"], ATLAS40 / f["atlas_40_name"])

    official = export_dataset(
        slug="kira_queen",
        atlas_root=ATLAS_ROOT,
        hub_db=Path(r"D:\.101_Persona_Metadata_Atlas\.80_DBs\persona_gallery_observations.db"),
        repeats=10,
        caption_extra="",
        make_zip=True,
        pretrained=DEFAULT_CKPT,
    )
    off_rep = Path(official["kohya_repeats_folder"])
    by_orig = {m["atlas_40_name"]: m["caption"] for m in files_meta}
    for img in off_rep.iterdir():
        if img.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
            continue
        orig = img.name.split("_", 1)[1]
        cap = by_orig.get(orig)
        if cap:
            img.with_suffix(".txt").write_text(cap + "\n", encoding="utf-8")

    # review html — URL-encode path segments (space in "10_kira_queen woman")
    from urllib.parse import quote
    import html as H

    cards = []
    for f in files_meta:
        rel = Path(f["dest"]).as_posix()
        href = "/".join(quote(part, safe="._-") for part in rel.split("/"))
        cards.append(
            f"<figure><img src='{href}' loading='lazy'/>"
            f"<figcaption><b>{H.escape(f['bucket'])}</b><br/>"
            f"{H.escape(f['caption'])}</figcaption></figure>"
        )
    (pack / "REVIEW.html").write_text(
        "<!DOCTYPE html><html><head><meta charset='utf-8'/>"
        "<style>body{font-family:system-ui;background:#111;color:#eee;margin:1rem}"
        ".grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:12px}"
        "img{width:100%;height:280px;object-fit:cover;background:#000}"
        "figure{margin:0;background:#1a1a1a;padding:8px}"
        "figcaption{font-size:11px;word-break:break-word}b{color:#9cf}</style></head><body>"
        f"<h1>kira_queen train v2 NSFW ({len(PICKS)})</h1>"
        "<div class='grid'>"
        + "\n".join(cards)
        + "</div></body></html>",
        encoding="utf-8",
    )

    manifest = {
        "kind": "char_lora_train_v2_nsfw",
        "slug": "kira_queen",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "image_count": len(PICKS),
        "bucket_counts": bucket_counts,
        "pretrained_model": str(DEFAULT_CKPT),
        "pack_dir": str(pack),
        "kohya_image_folder": str(pack / "img"),
        "official_export_run_id": official["run_id"],
        "atlas_40": str(ATLAS40),
        "policy": "Primarily NSFW character: nude close + nude far, thin lingerie; no clothed office set",
        "files": files_meta,
    }
    (pack / "TRAIN_MANIFEST.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (pack / "README.md").write_text(
        f"""# kira_queen train v2 (NSFW primary)

{len(PICKS)} images · {bucket_counts}

Kohya image folder: `img/`  
Host: CRP v18 · preset `pony_char_prodigy.json`  
Output: `Models/loras/Pony/characters/kira_queen/kira_queen_char_v2`
""",
        encoding="utf-8",
    )
    print(json.dumps({k: v for k, v in manifest.items() if k != "files"}, indent=2))
    print(f"40_count={len(list(ATLAS40.glob('*.jpg')))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
