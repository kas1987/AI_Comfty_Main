#!/usr/bin/env python3
"""Build a labeled contact sheet from recent ComfyUI history images."""
from __future__ import annotations

import argparse
import io
import json
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


COMFY = "http://127.0.0.1:8188"


def http_json(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=120) as resp:
        return json.loads(resp.read().decode("utf-8"))


def download_image(image: dict) -> Image.Image:
    query = urllib.parse.urlencode(
        {
            "filename": image["filename"],
            "subfolder": image.get("subfolder", ""),
            "type": image.get("type", "output"),
        }
    )
    with urllib.request.urlopen(f"{COMFY}/view?{query}", timeout=120) as resp:
        return Image.open(io.BytesIO(resp.read())).convert("RGB")


def collect_images(board: str) -> list[dict]:
    history = http_json(f"{COMFY}/history")
    images: list[dict] = []
    for item in history.values():
        status = item.get("status", {})
        if not status.get("completed"):
            continue
        for output in item.get("outputs", {}).values():
            for image in output.get("images", []):
                subfolder = image.get("subfolder", "").replace("\\", "/")
                if board in subfolder:
                    images.append(image)
    return sorted(images, key=lambda i: (i.get("subfolder", ""), i.get("filename", "")))


def label_for(image: dict) -> str:
    subfolder = image.get("subfolder", "").replace("\\", "/")
    parts = subfolder.split("/")
    if len(parts) >= 4:
        return " / ".join(parts[-3:])
    return image.get("filename", "")


def build_sheet(images: list[dict], output: Path, thumb_width: int = 260) -> None:
    font = ImageFont.load_default()
    tiles: list[tuple[Image.Image, str]] = []
    for image in images:
        im = download_image(image)
        h = int(im.height * (thumb_width / im.width))
        im = im.resize((thumb_width, h), Image.Resampling.LANCZOS)
        tiles.append((im, label_for(image)))

    cols = 4
    label_h = 34
    gap = 12
    rows = (len(tiles) + cols - 1) // cols
    tile_h = max(im.height for im, _ in tiles) + label_h
    sheet = Image.new("RGB", (cols * thumb_width + (cols + 1) * gap, rows * tile_h + (rows + 1) * gap), "white")
    draw = ImageDraw.Draw(sheet)

    for idx, (im, label) in enumerate(tiles):
        row, col = divmod(idx, cols)
        x = gap + col * (thumb_width + gap)
        y = gap + row * (tile_h + gap)
        sheet.paste(im, (x, y))
        draw.multiline_text((x, y + im.height + 3), label, fill="black", font=font, spacing=2)

    output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", required=True, help="Substring to match in Comfy output subfolder")
    ap.add_argument("--output", required=True, type=Path)
    args = ap.parse_args()

    images = collect_images(args.board)
    if not images:
        raise SystemExit(f"No images found for board: {args.board}")
    build_sheet(images, args.output)
    print(f"Wrote {args.output} from {len(images)} images")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
