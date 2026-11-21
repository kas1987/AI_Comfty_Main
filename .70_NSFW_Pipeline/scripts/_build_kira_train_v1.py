#!/usr/bin/env python3
"""Agent-curated Kira CRP char LoRA train set v1 → 40 + Kohya pack."""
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
from export_char_lora_dataset import export_dataset, DEFAULT_CKPT

CAND = (
    Path(r"D:\.000_AI\.20_Matrix_Seeds\char_lora_datasets\kira_queen")
    / "kira_queen_candidates_20261012T193023Z"
    / "images"
)
ATLAS40 = ATLAS_ROOT / ".01_Active_Atlas_Profiles" / "kira_queen" / "media" / "images" / "stages" / "55_User_Reviewed"
TRAIN_ROOT = (
    Path(r"D:\.000_AI\.20_Matrix_Seeds\char_lora_datasets\kira_queen")
)

# Independent agent pick — ~⅓ face / ~⅓ lingerie / ~⅓ nude+clothed variety.
# Captions: controllable tags only (no hair/eye identity).
PICKS: list[tuple[str, str, str]] = [
    # face / upper (~10)
    (
        "006_19567987_009_da0a.jpg",
        "face",
        "kira queen, 1girl, upper body, looking at viewer, glasses, white shirt, open clothes, red nails, indoors",
    ),
    (
        "001_19567987_008_d23e.jpg",
        "face",
        "kira queen, 1girl, cowboy shot, looking at viewer, glasses, white shirt, plaid skirt, pantyhose, leaning forward, indoors, laptop",
    ),
    (
        "011_48584130_005_9ac8.jpg",
        "face",
        "kira queen, 1girl, upper body, looking at viewer, lingerie, bra, red lace, necklace, red nails, indoors",
    ),
    (
        "087_g_8698_002.jpg",
        "face",
        "kira queen, 1girl, upper body, looking at viewer, black dress, cleavage, black gloves, sitting, couch, indoors",
    ),
    (
        "045_g_4484_001.jpg",
        "face",
        "kira queen, 1girl, upper body, looking at viewer, lingerie, sheer bra, see-through, indoors",
    ),
    (
        "010_46819864_006_e84e.jpg",
        "face",
        "kira queen, 1girl, upper body, looking at viewer, topless, nipples, bra pull, hands on breasts, red nails, indoors",
    ),
    (
        "071__ref_pornpics_g_1840_006.jpg",
        "face",
        "kira queen, 1girl, upper body, looking at viewer, nude, wet, shower, holding showerhead, bathroom, smile",
    ),
    (
        "004_48584130_004_6d8c.jpg",
        "face",
        "kira queen, 1girl, cowboy shot, looking at viewer, lingerie, red robe, open clothes, kneeling on bed, bedroom",
    ),
    (
        "025_87679870_005_787e.jpg",
        "face",
        "kira queen, 1girl, cowboy shot, looking at viewer, smile, black tank top, plaid skirt, hand on hip, indoors",
    ),
    (
        "005_66525512_001_eb2d.jpg",
        "clothed",
        "kira queen, 1girl, cowboy shot, looking at viewer, smile, pink shirt, denim miniskirt, arms up, hands in hair, indoors",
    ),
    # clothed variety
    (
        "020_74973775_001_97f2.jpg",
        "clothed",
        "kira queen, 1girl, full body, looking at viewer, smile, black dress, pantyhose, high heels, pearl necklace, kitchen, indoors",
    ),
    (
        "031_g_0153_001.jpg",
        "clothed",
        "kira queen, 1girl, full body, looking at viewer, blouse, polka dot, leather skirt, pantyhose, high heels, bedroom, indoors",
    ),
    (
        "036_g_0677_001.jpg",
        "clothed",
        "kira queen, 1girl, full body, looking at viewer, blue dress, white collar, high heels, standing, indoors",
    ),
    (
        "092_57064571_007_5e83.jpg",
        "clothed",
        "kira queen, 1girl, cowboy shot, looking at viewer, glasses, white shirt, pencil skirt, stockings, sitting, holding phone, biting pen, sofa, indoors",
    ),
    # lingerie / swimsuit
    (
        "002_28425211_001_f76d.jpg",
        "lingerie",
        "kira queen, 1girl, full body, looking at viewer, tube top, pink panties, barefoot, standing, indoors",
    ),
    (
        "007_28425211_002_c5b6.jpg",
        "lingerie",
        "kira queen, 1girl, full body, looking at viewer, underwear, panties, barefoot, standing, indoors",
    ),
    (
        "009_30762688_007_3cf9.jpg",
        "lingerie",
        "kira queen, 1girl, full body, looking at viewer, black lingerie, bra, stockings, lace robe, high heels, bathroom, indoors",
    ),
    (
        "019_71666747_005_8c74.jpg",
        "lingerie",
        "kira queen, 1girl, looking at viewer, lingerie, thighhighs, cleavage, indoors",
    ),
    (
        "021_75353450_093_ebbb.jpg",
        "lingerie",
        "kira queen, 1girl, looking at viewer, lingerie, standing, indoors",
    ),
    (
        "024_86438380_001_ff07.jpg",
        "lingerie",
        "kira queen, 1girl, looking at viewer, lingerie, indoors",
    ),
    (
        "027_91516935_001_3502.jpg",
        "lingerie",
        "kira queen, 1girl, full body, looking at viewer, black lingerie, bra, panties, stockings, high heels, standing, studio, indoors",
    ),
    (
        "013_57064571_003_de92.jpg",
        "lingerie",
        "kira queen, 1girl, looking at viewer, skirt, shirt, thighhighs, underwear, indoors",
    ),
    (
        "110_g_0450_003.jpg",
        "lingerie",
        "kira queen, 1girl, looking at viewer, lingerie, indoors",
    ),
    # nude / near-nude body
    (
        "003_30762688_002_2045.jpg",
        "nude",
        "kira queen, 1girl, full body, looking at viewer, topless, nipples, black panties, sitting, legs spread, bathroom, indoors",
    ),
    (
        "015_58529604_007_ce4b.jpg",
        "nude",
        "kira queen, 1girl, looking at viewer, lingerie, thighhighs, reclining, holding phone, from above, indoors",
    ),
    (
        "039_g_2236_001.jpg",
        "nude",
        "kira queen, 1girl, full body, looking at viewer, nude, wet, shower, holding showerhead, bathroom, indoors",
    ),
    (
        "042_g_3549_001.jpg",
        "nude",
        "kira queen, 1girl, looking at viewer, nude, indoors",
    ),
    (
        "044_g_4207_001.jpg",
        "nude",
        "kira queen, 1girl, looking at viewer, nude, indoors",
    ),
    (
        "047_g_7352_001.jpg",
        "nude",
        "kira queen, 1girl, looking at viewer, nude, indoors",
    ),
    (
        "100_83256308_011_4652.jpg",
        "nude",
        "kira queen, 1girl, looking at viewer, nude, indoors",
    ),
]


def main() -> int:
    missing = [n for n, _, _ in PICKS if not (CAND / n).is_file()]
    if missing:
        raise SystemExit(f"missing candidates: {missing}")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    pack = TRAIN_ROOT / f"kira_queen_train_v1_{stamp}"
    img_dir = pack / "img" / "10_kira_queen woman"
    img_dir.mkdir(parents=True, exist_ok=True)
    ATLAS40.mkdir(parents=True, exist_ok=True)

    # Replace 40 with this curated set (independent agent build).
    for old in ATLAS40.iterdir():
        if old.is_file() and old.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}:
            old.unlink()

    files_meta = []
    bucket_counts: dict[str, int] = {}
    for i, (name, bucket, caption) in enumerate(PICKS, 1):
        src = CAND / name
        # strip candidate index prefix → original basename after first _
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

    # Sync Atlas 40 from the completed train pack (avoids partial writes).
    for old in ATLAS40.iterdir():
        if old.is_file() and old.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".txt"}:
            old.unlink()
    for f in files_meta:
        src_img = pack / f["dest"]
        shutil.copy2(src_img, ATLAS40 / f["atlas_40_name"])

    # Also run official export for manifest parity / zip
    official = export_dataset(
        slug="kira_queen",
        atlas_root=ATLAS_ROOT,
        hub_db=Path(r"D:\.101_Persona_Metadata_Atlas\.80_DBs\persona_gallery_observations.db"),
        repeats=10,
        caption_extra="",
        make_zip=True,
        pretrained=DEFAULT_CKPT,
    )
    # Overlay curated captions onto official export
    off_rep = Path(official["kohya_repeats_folder"])
    by_orig = {m["atlas_40_name"]: m["caption"] for m in files_meta}
    for img in off_rep.iterdir():
        if img.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
            continue
        # official names like 001_orig.jpg
        orig = img.name.split("_", 1)[1]
        cap = by_orig.get(orig)
        if cap:
            img.with_suffix(".txt").write_text(cap + "\n", encoding="utf-8")

    manifest = {
        "kind": "char_lora_train_v1_agent",
        "slug": "kira_queen",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "image_count": len(PICKS),
        "bucket_counts": bucket_counts,
        "pretrained_model": str(DEFAULT_CKPT),
        "pack_dir": str(pack),
        "kohya_image_folder": str(pack / "img"),
        "official_export_run_id": official["run_id"],
        "official_export_img": official["kohya_image_folder"],
        "atlas_40": str(ATLAS40),
        "mix_policy": "~face/upper + clothed + lingerie + nude for CRP identity",
        "files": files_meta,
        "note": (
            "Agent-curated independent set. Synced into 40_tagged_solo. "
            "Train on CRP v18 with pony_char_prodigy preset."
        ),
    }
    (pack / "TRAIN_MANIFEST.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    (pack / "README.md").write_text(
        f"""# kira_queen train v1 (agent curated)

{len(PICKS)} images · buckets {bucket_counts}

- Kohya image folder: `img/` (parent of `10_kira_queen woman`)
- Also exported officially: `{official['run_id']}`
- Atlas keepers synced: `{ATLAS40}`
- Host: CRP v18 · preset: `char_lora/presets/pony_char_prodigy.json`

Open Kohya → load preset → set pretrained CRP v18 → image folder = this `img` → output `Models/loras/Pony/characters/kira_queen`.
""",
        encoding="utf-8",
    )
    print(json.dumps({k: v for k, v in manifest.items() if k != "files"}, indent=2))
    print(f"40_count={len(list(ATLAS40.glob('*.jpg')))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
