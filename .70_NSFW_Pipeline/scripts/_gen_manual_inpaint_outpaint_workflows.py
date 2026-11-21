"""Generate minimal ComfyUI SDXL Inpaint and Outpaint manual templates."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "manual_analysis" / "workflows"
COMFY = ROOT.parent / "ComfyUI-Art" / "user" / "default" / "workflows" / "MatrixSeeding"
CHECKPOINT = r"Pony\cyberrealisticPony_v170.safetensors"
NEGATIVE = "low quality, distorted anatomy, duplicate features, text, watermark, logo"
INPAINT_POSITIVE = (
    "photorealistic, natural skin texture, "
    "[describe only what should appear inside the masked region]"
)
OUTPAINT_POSITIVE = (
    "photorealistic, natural continuation of the scene, "
    "matching lighting and perspective, [describe the extended environment]"
)


def _node(
    node_id: int,
    node_type: str,
    pos: list[int],
    size: list[int],
    inputs: list[dict],
    outputs: list[dict],
    widgets: list,
    title: str,
    order: int,
) -> dict:
    return {
        "id": node_id,
        "type": node_type,
        "pos": pos,
        "size": size,
        "flags": {},
        "order": order,
        "mode": 0,
        "inputs": inputs,
        "outputs": outputs,
        "properties": {"Node name for S&R": node_type},
        "widgets_values": widgets,
        "title": title,
    }


def _input(name: str, kind: str, link: int | None) -> dict:
    return {"name": name, "type": kind, "link": link}


def _output(name: str, kind: str, links: list[int] | None, slot: int) -> dict:
    return {"name": name, "type": kind, "links": links, "slot_index": slot}


def _note(node_id: int, text: str, pos: list[int], size: list[int]) -> dict:
    return {
        "id": node_id,
        "type": "Note",
        "pos": pos,
        "size": size,
        "flags": {},
        "order": node_id,
        "mode": 0,
        "inputs": [],
        "outputs": [],
        "properties": {},
        "widgets_values": [text],
        "color": "#322",
        "bgcolor": "#000",
    }


def build_inpaint() -> dict:
    """LoadImage mask → VAEEncodeForInpaint → KSampler(denoise 1.0)."""
    links: list[list] = [
        [1, 1, 0, 6, 0, "MODEL"],
        [2, 1, 1, 2, 0, "CLIP"],
        [3, 1, 1, 3, 0, "CLIP"],
        [4, 1, 2, 7, 1, "VAE"],
        [5, 2, 0, 6, 1, "CONDITIONING"],
        [6, 3, 0, 6, 2, "CONDITIONING"],
        [7, 4, 0, 5, 0, "IMAGE"],
        [8, 1, 2, 5, 1, "VAE"],
        [9, 4, 1, 5, 2, "MASK"],
        [10, 5, 0, 6, 3, "LATENT"],
        [11, 6, 0, 7, 0, "LATENT"],
        [12, 7, 0, 8, 0, "IMAGE"],
    ]
    nodes = [
        _node(1, "CheckpointLoaderSimple", [40, 80], [420, 100], [], [
            _output("MODEL", "MODEL", [1], 0),
            _output("CLIP", "CLIP", [2, 3], 1),
            _output("VAE", "VAE", [4, 8], 2),
        ], [CHECKPOINT], "Checkpoint · CRP v17", 0),
        _node(2, "CLIPTextEncode", [520, 40], [480, 220], [_input("clip", "CLIP", 2)], [
            _output("CONDITIONING", "CONDITIONING", [5], 0),
        ], [INPAINT_POSITIVE], "Positive prompt · masked region", 1),
        _node(3, "CLIPTextEncode", [520, 300], [480, 180], [_input("clip", "CLIP", 3)], [
            _output("CONDITIONING", "CONDITIONING", [6], 0),
        ], [NEGATIVE], "Negative prompt", 2),
        _node(4, "LoadImage", [40, 280], [360, 320], [], [
            _output("IMAGE", "IMAGE", [7], 0),
            _output("MASK", "MASK", [9], 1),
        ], ["input.png", "image"], "Source image · paint mask in editor", 3),
        _node(5, "VAEEncodeForInpaint", [520, 540], [300, 120], [
            _input("pixels", "IMAGE", 7),
            _input("vae", "VAE", 8),
            _input("mask", "MASK", 9),
        ], [_output("LATENT", "LATENT", [10], 0)], [6], "Encode for inpaint · grow_mask 6", 4),
        _node(6, "KSampler", [1080, 80], [320, 360], [
            _input("model", "MODEL", 1),
            _input("positive", "CONDITIONING", 5),
            _input("negative", "CONDITIONING", 6),
            _input("latent_image", "LATENT", 10),
        ], [_output("LATENT", "LATENT", [11], 0)],
        [162100, "fixed", 30, 5.5, "euler_ancestral", "normal", 1.0],
        "KSampler · denoise 1.0", 5),
        _node(7, "VAEDecode", [1460, 80], [240, 60], [
            _input("samples", "LATENT", 11), _input("vae", "VAE", 4),
        ], [_output("IMAGE", "IMAGE", [12], 0)], [], "Decode result", 6),
        _node(8, "SaveImage", [1460, 200], [320, 80], [_input("images", "IMAGE", 12)], [],
        ["manual/inpaint/single"], "Save Inpaint result", 7),
        _note(9, (
            "INPAINT · select a source image in LoadImage, then open the mask editor\n"
            "and paint white where the model should regenerate.\n"
            "Unmasked pixels stay locked via the latent noise_mask.\n"
            "Prompt only what should appear inside the hole.\n"
            "Denoise 1.0 is the usual starting point for masked redraw;\n"
            "grow_mask_by=6 softens latent seams. Not for inpaint-only checkpoints."
        ), [40, 660], [620, 200]),
    ]
    return {
        "id": "MatrixSeeding-easy_inpaint",
        "revision": 1,
        "last_node_id": 9,
        "last_link_id": 12,
        "nodes": nodes,
        "links": links,
        "groups": [],
        "config": {},
        "extra": {
            "ds": {"scale": 0.8, "offset": [0, 0]},
            "info": {
                "name": "easy_inpaint",
                "author": "matrix-seeding",
                "description": (
                    "Standard SDXL Inpaint via VAEEncodeForInpaint; "
                    "LoadImage mask editor; denoise 1.0."
                ),
            },
        },
        "version": 0.4,
    }


def build_outpaint() -> dict:
    """Pad canvas → VAEEncodeForInpaint on pad mask → KSampler(denoise 1.0)."""
    links: list[list] = [
        [1, 1, 0, 7, 0, "MODEL"],
        [2, 1, 1, 2, 0, "CLIP"],
        [3, 1, 1, 3, 0, "CLIP"],
        [4, 1, 2, 8, 1, "VAE"],
        [5, 2, 0, 7, 1, "CONDITIONING"],
        [6, 3, 0, 7, 2, "CONDITIONING"],
        [7, 4, 0, 5, 0, "IMAGE"],
        [8, 5, 0, 6, 0, "IMAGE"],
        [9, 1, 2, 6, 1, "VAE"],
        [10, 5, 1, 6, 2, "MASK"],
        [11, 6, 0, 7, 3, "LATENT"],
        [12, 7, 0, 8, 0, "LATENT"],
        [13, 8, 0, 9, 0, "IMAGE"],
    ]
    nodes = [
        _node(1, "CheckpointLoaderSimple", [40, 80], [420, 100], [], [
            _output("MODEL", "MODEL", [1], 0),
            _output("CLIP", "CLIP", [2, 3], 1),
            _output("VAE", "VAE", [4, 9], 2),
        ], [CHECKPOINT], "Checkpoint · CRP v17", 0),
        _node(2, "CLIPTextEncode", [520, 40], [480, 220], [_input("clip", "CLIP", 2)], [
            _output("CONDITIONING", "CONDITIONING", [5], 0),
        ], [OUTPAINT_POSITIVE], "Positive prompt · extended scene", 1),
        _node(3, "CLIPTextEncode", [520, 300], [480, 180], [_input("clip", "CLIP", 3)], [
            _output("CONDITIONING", "CONDITIONING", [6], 0),
        ], [NEGATIVE], "Negative prompt", 2),
        _node(4, "LoadImage", [40, 280], [360, 320], [], [
            _output("IMAGE", "IMAGE", [7], 0),
            _output("MASK", "MASK", None, 1),
        ], ["input.png", "image"], "Source image · choose in ComfyUI", 3),
        _node(5, "ImagePadForOutpaint", [520, 540], [320, 200], [
            _input("image", "IMAGE", 7),
        ], [
            _output("IMAGE", "IMAGE", [8], 0),
            _output("MASK", "MASK", [10], 1),
        ], [0, 0, 256, 256, 40], "Pad canvas · right+bottom 256 · feather 40", 4),
        _node(6, "VAEEncodeForInpaint", [900, 540], [300, 120], [
            _input("pixels", "IMAGE", 8),
            _input("vae", "VAE", 9),
            _input("mask", "MASK", 10),
        ], [_output("LATENT", "LATENT", [11], 0)], [6], "Encode padded region · grow_mask 6", 5),
        _node(7, "KSampler", [1280, 80], [320, 360], [
            _input("model", "MODEL", 1),
            _input("positive", "CONDITIONING", 5),
            _input("negative", "CONDITIONING", 6),
            _input("latent_image", "LATENT", 11),
        ], [_output("LATENT", "LATENT", [12], 0)],
        [162100, "fixed", 30, 5.5, "euler_ancestral", "normal", 1.0],
        "KSampler · denoise 1.0", 6),
        _node(8, "VAEDecode", [1660, 80], [240, 60], [
            _input("samples", "LATENT", 12), _input("vae", "VAE", 4),
        ], [_output("IMAGE", "IMAGE", [13], 0)], [], "Decode result", 7),
        _node(9, "SaveImage", [1660, 200], [320, 80], [_input("images", "IMAGE", 13)], [],
        ["manual/outpaint/single"], "Save Outpaint result", 8),
        _note(10, (
            "OUTPAINT · select a source image, then set pad amounts on ImagePadForOutpaint\n"
            "(left / top / right / bottom; step 8). Defaults extend right+bottom by 256.\n"
            "The pad node builds the mask for the new border; feathering softens the seam.\n"
            "Prompt the continued scene, not a local object swap.\n"
            "Padded size is the generation size — watch VRAM.\n"
            "Same encode path as easy_inpaint (not an inpaint-only checkpoint)."
        ), [40, 660], [620, 220]),
    ]
    return {
        "id": "MatrixSeeding-easy_outpaint",
        "revision": 1,
        "last_node_id": 10,
        "last_link_id": 13,
        "nodes": nodes,
        "links": links,
        "groups": [],
        "config": {},
        "extra": {
            "ds": {"scale": 0.75, "offset": [0, 0]},
            "info": {
                "name": "easy_outpaint",
                "author": "matrix-seeding",
                "description": (
                    "Standard SDXL Outpaint: ImagePadForOutpaint then "
                    "VAEEncodeForInpaint; denoise 1.0."
                ),
            },
        },
        "version": 0.4,
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    COMFY.mkdir(parents=True, exist_ok=True)
    workflows = {
        "easy_inpaint.json": build_inpaint(),
        "easy_outpaint.json": build_outpaint(),
    }
    for filename, graph in workflows.items():
        target = OUT / filename
        target.write_text(json.dumps(graph, indent=2) + "\n", encoding="utf-8")
        shutil.copy2(target, COMFY / filename)
        print(f"wrote {target} -> {COMFY / filename}")


if __name__ == "__main__":
    main()
