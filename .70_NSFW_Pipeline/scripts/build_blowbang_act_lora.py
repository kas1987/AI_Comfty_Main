"""Build the blowbang act LoRA v3 pack.

Full-size frames only. One fluid word per image.
Does not start Kohya.

  python scripts/build_blowbang_act_lora.py
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path
from training_paths import TRAINING_ROOT

from PIL import Image


FLUID = TRAINING_ROOT / "blowbang_bukkake" / "fluid"
PACK = TRAINING_ROOT / "blowbang_bukkake" / "act_lora" / "blowbang_act_v3"
FULL = TRAINING_ROOT / "blowbang_bukkake" / "refs_1080"
IMG = PACK / "img" / "10_blowbang"
WOOD = FLUID / "t00100_t00275"
TILE = FLUID / "t01550_t01650"
FLIGHT = WOOD / "half_0036_0050" / "flight_0003_0004"

def _full(sec: int) -> Path:
    return FULL / f"t{sec:05d}.jpg"

# name, source, full caption. First two comma pieces are the kept tokens.
FRAMES = [
    ("t00315", _full(315), "cumshot, 1girl, 1boy"),
    ("t00450", _full(450), "cumshot, 1girl, 1boy, penis"),
    ("t00500", _full(500), "cumshot, 1girl, 1boy, penis"),
    ("t00550", _full(550), "cumshot, 1girl, 1boy, penis"),
    ("t00600", _full(600), "cumshot, 1girl, 1boy"),
    ("t01200", _full(1200), "cumshot, 1girl, 1boy, penis"),
    ("t01665", _full(1665), "cumshot, 1girl, 1boy, penis"),
    ("t02075", _full(2075), "cumshot, 1girl, 1boy, penis"),
    ("wood_flight_0216", FLIGHT / "f_0004.jpg", "cumshot, 1girl, 1boy, penis"),
    ("wood_f0081", WOOD / "f_0081.jpg", "cumshot, 1girl, 1boy, penis"),
    ("tile_f0001", TILE / "f_0001.jpg", "cumshot, 1girl, 2boys, penis"),
    ("t00075", _full(75), "thick cum, 1girl, 1boy, penis"),
    ("t00585", _full(585), "thick cum, 1girl, 1boy, penis"),
    ("t00729", _full(729), "thick cum, 1girl, 1boy, penis"),
    ("t00765", _full(765), "thick cum, 1girl, 1boy, penis"),
    ("t00810", _full(810), "thick cum, 1girl, 1boy, penis"),
    ("t01000", _full(1000), "thick cum, 1girl, 1boy, penis"),
    ("t01025", _full(1025), "thick cum, 1girl"),
    ("t01379", _full(1379), "thick cum, 1girl, 1boy, penis"),
    ("t01425", _full(1425), "thick cum, 1girl, 1boy, penis"),
    ("t01875", _full(1875), "thick cum, 1girl, 1boy, penis"),
    ("t01890", _full(1890), "thick cum, 1girl"),
    ("t01950", _full(1950), "thick cum, 1girl, 1boy, penis"),
    ("t02200", _full(2200), "thick cum, 1girl, 1boy, penis"),
    ("wood_f0109", WOOD / "f_0109.jpg", "thick cum, 1girl"),
    ("wood_f0124", WOOD / "f_0124.jpg", "thick cum, 1girl"),
    ("tile_f0043", TILE / "f_0043.jpg", "thick cum, 1girl, 1boy, penis"),
    ("t00350", _full(350), "cum covered, 1girl"),
    ("t00625", _full(625), "cum covered, 1girl, 1boy, penis"),
    ("t00990", _full(990), "cum covered, 1girl"),
    ("t01071", _full(1071), "cum covered, 1girl"),
    ("t01125", _full(1125), "cum covered, 1girl, 1boy, penis"),
    ("t01248", _full(1248), "cum covered, 1girl, 1boy"),
    ("t02225", _full(2225), "cum covered, 1girl"),
    ("tile_f0045", TILE / "f_0045.jpg", "cum covered, 1girl"),
    ("t01980", _full(1980), "thick cum, 1girl"),
    ("tile_f0125", TILE / "f_0125.jpg", "cum covered, 1girl"),
    ("t01800", _full(1800), "bukkake, 1girl, 2boys, penis"),
    ("t01900", _full(1900), "bukkake, 1girl, 2boys, penis"),
    ("t01935", _full(1935), "bukkake, 1girl, 2boys, penis"),
]


def _content(im: Image.Image) -> Image.Image:
    gray = im.convert("L")
    w, h = im.size
    px = gray.load()

    def dark(y: int) -> bool:
        total = 0
        n = 0
        for x in range(0, w, 8):
            total += px[x, y]
            n += 1
        return total / n < 14

    top = 0
    while top < h - 1 and dark(top):
        top += 1
    bot = h - 1
    while bot > top and dark(bot):
        bot -= 1
    return im.crop((0, top, w, bot + 1))


def _cover_logo(im: Image.Image) -> Image.Image:
    """Cover the HardX mark. Same corner on every 1728-wide frame of this compilation."""
    w, h = im.size
    if w < 400 or h < 120:
        return im
    left = w - 300
    right = w - 2
    top = h - 88
    bot = h - 4
    strip = im.crop((left, top - 18, right, top - 8))
    im.paste(strip.resize((right - left, bot - top)), (left, top))
    return im


def main() -> None:
    if IMG.exists():
        shutil.rmtree(IMG)
    IMG.mkdir(parents=True)
    rows = []
    for name, src, caption in FRAMES:
        if not src.exists():
            raise SystemExit(f"missing {src}")
        im = _cover_logo(_content(Image.open(src).convert("RGB")))
        dest = IMG / f"{name}.jpg"
        im.save(dest, quality=92)
        dest.with_suffix(".txt").write_text(caption + "\n", encoding="utf-8")
        rows.append({"file": dest.name, "source": str(src), "caption": caption, "size": list(im.size)})
    words = {}
    for row in rows:
        word = row["caption"].split(",", 1)[0]
        words[word] = words.get(word, 0) + 1
    repeats = 10
    epochs = 8
    manifest = {
        "name": "blowbang_act_v3",
        "status": "not_started",
        "keep_tokens": 2,
        "image_count": len(rows),
        "repeats": repeats,
        "epochs": epochs,
        "steps": len(rows) * repeats * epochs,
        "words": words,
        "note": "Act LoRA v3. Full-size frames only. One fluid word per image. Do not train the 768 refs. Not started.",
        "hosts": {
            "crp_v17": {
                "pretrained": r"D:\.000_AI\Models\checkpoints\Pony\cyberrealisticPony_v170.safetensors",
                "output_dir": r"D:\.000_AI\Models\loras\Pony\acts\blowbang",
                "output_name": "blowbang_act_v3",
                "inference_quality": "score_9, score_8_up, score_7_up, source_real, rating:explicit, nsfw",
                "inference": "30 steps, CFG 5.5, euler_ancestral / normal, LoRA strength 0.4-0.6",
            },
        },
        "images": rows,
    }
    (PACK / "DATASET.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    quality = "score_9, score_8_up, score_7_up, source_real, rating:explicit, nsfw"
    neg = "--n watermark, text, logo --w 1024 --h 1024 --d 42042 --l 5.5 --s 30"
    lines = [
        f"{quality}, cumshot, 1girl, 1boy, penis {neg}",
        f"{quality}, thick cum, 1girl, 1boy, penis {neg}",
        f"{quality}, cum covered, 1girl {neg}",
        f"{quality}, bukkake, 1girl, 2boys, penis {neg}",
        "",
    ]
    (PACK / "sample_prompts_crp_v17.txt").write_text("\n".join(lines), encoding="utf-8")
    print(f"{len(rows)} images {words} -> {IMG}")


if __name__ == "__main__":
    main()
