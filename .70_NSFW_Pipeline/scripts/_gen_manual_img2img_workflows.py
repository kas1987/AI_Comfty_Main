"""Generate minimal ComfyUI SDXL Image-to-Image manual templates."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "manual_analysis" / "workflows"
COMFY = ROOT.parent / "ComfyUI-Art" / "user" / "default" / "workflows" / "MatrixSeeding"
CHECKPOINT = r"Pony\cyberrealisticPony_v170.safetensors"
POSITIVE = "photorealistic, natural skin texture, preserve the source subject and composition, [describe the intended change]"
NEGATIVE = "low quality, distorted anatomy, duplicate features, text, watermark, logo"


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


def build_workflow(*, compare: bool) -> dict:
    """Build either a single-pass template or a shared-input denoise compare."""
    branch_count = 3 if compare else 1
    links: list[list] = [
        [1, 1, 0, 6, 0, "MODEL"],
        [2, 1, 1, 2, 0, "CLIP"],
        [3, 1, 1, 3, 0, "CLIP"],
        [4, 1, 2, 7, 1, "VAE"],
        [5, 2, 0, 6, 1, "CONDITIONING"],
        [6, 3, 0, 6, 2, "CONDITIONING"],
        [7, 4, 0, 5, 0, "IMAGE"],
        [8, 1, 2, 5, 1, "VAE"],
        [9, 5, 0, 6, 3, "LATENT"],
        [10, 6, 0, 7, 0, "LATENT"],
        [11, 7, 0, 8, 0, "IMAGE"],
    ]
    nodes = [
        _node(1, "CheckpointLoaderSimple", [40, 80], [420, 100], [], [
            _output("MODEL", "MODEL", [1] + ([12, 19] if compare else []), 0),
            _output("CLIP", "CLIP", [2, 3] + ([13, 14, 20, 21] if compare else []), 1),
            _output("VAE", "VAE", [4, 8] + ([17, 18, 24, 25] if compare else []), 2),
        ], [CHECKPOINT], "Checkpoint · CRP v17", 0),
        _node(2, "CLIPTextEncode", [520, 40], [480, 220], [_input("clip", "CLIP", 2)], [
            _output("CONDITIONING", "CONDITIONING", [5] + ([13, 20] if compare else []), 0),
        ], [POSITIVE], "Positive prompt", 1),
        _node(3, "CLIPTextEncode", [520, 300], [480, 180], [_input("clip", "CLIP", 3)], [
            _output("CONDITIONING", "CONDITIONING", [6] + ([14, 21] if compare else []), 0),
        ], [NEGATIVE], "Negative prompt", 2),
        _node(4, "LoadImage", [40, 280], [360, 320], [], [
            _output("IMAGE", "IMAGE", [7], 0),
            _output("MASK", "MASK", None, 1),
        ], ["input.png", "image"], "Source image · choose in ComfyUI", 3),
        _node(5, "VAEEncode", [520, 540], [240, 80], [
            _input("pixels", "IMAGE", 7), _input("vae", "VAE", 8),
        ], [_output("LATENT", "LATENT", [9] + ([15, 22] if compare else []), 0)], [], "Encode source image", 4),
        _node(6, "KSampler", [1080, 80], [320, 360], [
            _input("model", "MODEL", 1), _input("positive", "CONDITIONING", 5),
            _input("negative", "CONDITIONING", 6), _input("latent_image", "LATENT", 9),
        ], [_output("LATENT", "LATENT", [10], 0)],
        [162100, "fixed", 30, 5.5, "euler_ancestral", "normal", 0.45],
        "KSampler · denoise 0.45", 5),
        _node(7, "VAEDecode", [1460, 80], [240, 60], [
            _input("samples", "LATENT", 10), _input("vae", "VAE", 4),
        ], [_output("IMAGE", "IMAGE", [11], 0)], [], "Decode result", 6),
        _node(8, "SaveImage", [1460, 200], [320, 80], [_input("images", "IMAGE", 11)], [],
        ["manual/img2img/single"], "Save Image-to-Image result", 7),
    ]
    last_node, last_link = 8, 11

    if compare:
        links.extend([
            [12, 1, 0, 9, 0, "MODEL"], [13, 2, 0, 9, 1, "CONDITIONING"],
            [14, 3, 0, 9, 2, "CONDITIONING"], [15, 5, 0, 9, 3, "LATENT"],
            [16, 9, 0, 10, 0, "LATENT"], [17, 1, 2, 10, 1, "VAE"],
            [18, 10, 0, 11, 0, "IMAGE"],
            [19, 1, 0, 12, 0, "MODEL"], [20, 2, 0, 12, 1, "CONDITIONING"],
            [21, 3, 0, 12, 2, "CONDITIONING"], [22, 5, 0, 12, 3, "LATENT"],
            [23, 12, 0, 13, 0, "LATENT"], [24, 1, 2, 13, 1, "VAE"],
            [25, 13, 0, 14, 0, "IMAGE"],
        ])
        for sampler_id, decode_id, save_id, denoise, label, in_link, sample_link, vae_link, image_link, save_link, y, order in [
            (9, 10, 11, 0.25, "Low change · 0.25", 15, 16, 17, 18, "manual/img2img/denoise_025", 80, 8),
            (12, 13, 14, 0.65, "High change · 0.65", 22, 23, 24, 25, "manual/img2img/denoise_065", 520, 11),
        ]:
            nodes.extend([
                _node(sampler_id, "KSampler", [1080, y], [320, 360], [
                    _input("model", "MODEL", 12 if sampler_id == 9 else 19),
                    _input("positive", "CONDITIONING", 13 if sampler_id == 9 else 20),
                    _input("negative", "CONDITIONING", 14 if sampler_id == 9 else 21),
                    _input("latent_image", "LATENT", in_link),
                ], [_output("LATENT", "LATENT", [sample_link], 0)],
                [162100, "fixed", 30, 5.5, "euler_ancestral", "normal", denoise], label, order),
                _node(decode_id, "VAEDecode", [1460, y], [240, 60], [
                    _input("samples", "LATENT", sample_link), _input("vae", "VAE", vae_link),
                ], [_output("IMAGE", "IMAGE", [image_link], 0)], [], f"Decode {label}", order + 1),
                _node(save_id, "SaveImage", [1460, y + 120], [320, 80], [
                    _input("images", "IMAGE", image_link),
                ], [], [save_link], f"Save {label}", order + 2),
            ])
        # Expand shared outputs to include all three controlled branches.
        nodes[0]["outputs"][0]["links"] = [1, 12, 19]
        nodes[0]["outputs"][1]["links"] = [2, 3, 13, 14, 20, 21]
        nodes[0]["outputs"][2]["links"] = [4, 8, 17, 24]
        nodes[1]["outputs"][0]["links"] = [5, 13, 20]
        nodes[2]["outputs"][0]["links"] = [6, 14, 21]
        nodes[4]["outputs"][0]["links"] = [9, 15, 22]
        last_node, last_link = 14, 25

    note_id = last_node + 1
    note_text = (
        "IMAGE-TO-IMAGE · select a source image in LoadImage.\n"
        "The source stays on disk; ComfyUI reads it from its input folder.\n"
        "This graph does not resize, crop, mask, or extract image metadata.\n"
        "Denoise controls change strength: lower keeps more source structure.\n"
        "Compare template locks model, prompts, source, seed, steps, and CFG;\n"
        "only denoise changes (0.25 / 0.45 / 0.65). Review outputs side by side."
        if compare else
        "IMAGE-TO-IMAGE · select a source image in LoadImage.\n"
        "The source stays on disk; ComfyUI reads it from its input folder.\n"
        "This graph does not resize, crop, mask, or extract image metadata.\n"
        "Denoise 0.45 is a starting point, not a universal best value.\n"
        "Keep a fixed seed while changing one prompt or sampler variable."
    )
    nodes.append({
        "id": note_id, "type": "Note", "pos": [40, 660 if not compare else 960],
        "size": [620, 180], "flags": {}, "order": note_id, "mode": 0,
        "inputs": [], "outputs": [], "properties": {}, "widgets_values": [note_text],
        "color": "#322", "bgcolor": "#000",
    })
    name = "img2img_denoise_compare" if compare else "easy_img2img"
    return {
        "id": f"MatrixSeeding-{name}", "revision": 1,
        "last_node_id": note_id, "last_link_id": last_link,
        "nodes": nodes, "links": links, "groups": [], "config": {},
        "extra": {"ds": {"scale": 0.8, "offset": [0, 0]}, "info": {
            "name": name, "author": "matrix-seeding",
            "description": "Standard SDXL Image-to-Image; shared source image and reusable prompt recipe.",
        }}, "version": 0.4,
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    COMFY.mkdir(parents=True, exist_ok=True)
    workflows = {
        "easy_img2img.json": build_workflow(compare=False),
        "img2img_denoise_compare.json": build_workflow(compare=True),
    }
    for filename, graph in workflows.items():
        target = OUT / filename
        target.write_text(json.dumps(graph, indent=2) + "\n", encoding="utf-8")
        shutil.copy2(target, COMFY / filename)
        print(f"wrote {target} -> {COMFY / filename}")


if __name__ == "__main__":
    main()
