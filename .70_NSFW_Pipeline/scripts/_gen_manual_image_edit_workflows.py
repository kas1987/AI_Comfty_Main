"""Generate local Canny-guided Image-to-Image and classic upscale templates."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "manual_analysis" / "workflows"
COMFY = ROOT.parent / "ComfyUI-Art" / "user" / "default" / "workflows" / "MatrixSeeding"
CHECKPOINT = r"Pony\cyberrealisticPony_v170.safetensors"
CONTROLNET = r"SDXL\models--xinsir--controlnet-union-sdxl-1.0\snapshots\801a4a3fa3d4c936f4feea95b98607bc6726f80c\diffusion_pytorch_model.safetensors"
NEGATIVE = "low quality, distorted anatomy, duplicate features, text, watermark, logo"


def inp(name: str, kind: str, link: int | None) -> dict:
    return {"name": name, "type": kind, "link": link}


def out(name: str, kind: str, links: list[int] | None, slot: int) -> dict:
    return {"name": name, "type": kind, "links": links, "slot_index": slot}


def node(node_id: int, kind: str, pos: list[int], size: list[int], inputs: list[dict],
         outputs: list[dict], widgets: list, title: str, order: int) -> dict:
    return {
        "id": node_id, "type": kind, "pos": pos, "size": size, "flags": {},
        "order": order, "mode": 0, "inputs": inputs, "outputs": outputs,
        "properties": {"Node name for S&R": kind}, "widgets_values": widgets,
        "title": title,
    }


def wrap(name: str, nodes: list[dict], links: list[list], description: str) -> dict:
    return {
        "id": f"MatrixSeeding-{name}", "revision": 1,
        "last_node_id": max(n["id"] for n in nodes),
        "last_link_id": max(link[0] for link in links),
        "nodes": nodes, "links": links, "groups": [], "config": {},
        "extra": {"ds": {"scale": 0.8, "offset": [0, 0]}, "info": {
            "name": name, "author": "matrix-seeding", "description": description,
        }}, "version": 0.4,
    }


def build_upscale() -> dict:
    links = [
        [1, 1, 0, 3, 1, "IMAGE"], [2, 2, 0, 3, 0, "UPSCALE_MODEL"],
        [3, 3, 0, 4, 0, "IMAGE"],
    ]
    nodes = [
        node(1, "LoadImage", [40, 80], [360, 320], [], [out("IMAGE", "IMAGE", [1], 0),
        out("MASK", "MASK", None, 1)], ["source.png", "image"], "Source image", 0),
        node(2, "UpscaleModelLoader", [500, 80], [360, 80], [], [
            out("UPSCALE_MODEL", "UPSCALE_MODEL", [2], 0),
        ], ["4x-UltraSharp.pth"], "Upscale model · 4x UltraSharp", 1),
        node(3, "ImageUpscaleWithModel", [900, 80], [360, 100], [
            inp("upscale_model", "UPSCALE_MODEL", 2), inp("image", "IMAGE", 1),
        ], [out("IMAGE", "IMAGE", [3], 0)], [], "4× pixel upscale", 2),
        node(4, "SaveImage", [1300, 80], [320, 80], [inp("images", "IMAGE", 3)], [],
        ["manual/image_edit/upscale_4x"], "Save 4× upscale", 3),
        {"id": 5, "type": "Note", "pos": [40, 460], "size": [720, 170],
         "flags": {}, "order": 5, "mode": 0, "inputs": [], "outputs": [],
         "properties": {}, "widgets_values": [
             "CLASSIC 4× UPSCALE · uses the installed 4x-UltraSharp.pth model.\n"
             "This is pixel upscaling only: no prompt, seed, or generated detail pass.\n"
             "Output width and height are 4× the source. Large source images make large files.\n"
             "Use Image-to-Image separately if you want a generative refinement pass."
         ], "color": "#322", "bgcolor": "#000"},
    ]
    return wrap("upscale_4x_classic", nodes, links,
                "Deterministic 4x UltraSharp upscale; no generative refinement.")


def build_canny_controlled_img2img() -> dict:
    """Use the local SDXL union ControlNet to hold source edges during edits."""
    links = [
        [1, 1, 0, 10, 0, "MODEL"], [2, 1, 1, 2, 0, "CLIP"],
        [3, 1, 1, 3, 0, "CLIP"], [4, 2, 0, 9, 0, "CONDITIONING"],
        [5, 3, 0, 9, 1, "CONDITIONING"], [6, 4, 0, 5, 0, "IMAGE"],
        [7, 1, 2, 5, 1, "VAE"], [8, 4, 0, 6, 0, "IMAGE"],
        [9, 6, 0, 9, 3, "IMAGE"], [10, 7, 0, 8, 0, "CONTROL_NET"],
        [11, 8, 0, 9, 2, "CONTROL_NET"], [12, 9, 0, 10, 1, "CONDITIONING"],
        [13, 9, 1, 10, 2, "CONDITIONING"], [14, 5, 0, 10, 3, "LATENT"],
        [15, 6, 0, 11, 0, "IMAGE"], [16, 10, 0, 12, 0, "LATENT"],
        [17, 1, 2, 12, 1, "VAE"], [18, 12, 0, 13, 0, "IMAGE"],
    ]
    nodes = [
        node(1, "CheckpointLoaderSimple", [40, 80], [420, 100], [], [
            out("MODEL", "MODEL", [1], 0), out("CLIP", "CLIP", [2, 3], 1),
            out("VAE", "VAE", [7, 17], 2),
        ], [CHECKPOINT], "Checkpoint · CRP v17", 0),
        node(2, "CLIPTextEncode", [520, 40], [480, 220], [inp("clip", "CLIP", 2)], [
            out("CONDITIONING", "CONDITIONING", [4], 0),
        ], ["photorealistic, natural skin texture, preserve the source pose and composition, [describe the intended taxonomy change]"],
        "Positive prompt", 1),
        node(3, "CLIPTextEncode", [520, 300], [480, 180], [inp("clip", "CLIP", 3)], [
            out("CONDITIONING", "CONDITIONING", [5], 0),
        ], [NEGATIVE], "Negative", 2),
        node(4, "LoadImage", [40, 280], [360, 320], [], [
            out("IMAGE", "IMAGE", [6, 8], 0), out("MASK", "MASK", None, 1),
        ], ["source.png", "image"], "Source image", 3),
        node(5, "VAEEncode", [520, 580], [240, 80], [
            inp("pixels", "IMAGE", 6), inp("vae", "VAE", 7),
        ], [out("LATENT", "LATENT", [14], 0)], [], "Encode source", 4),
        node(6, "Canny", [480, 760], [300, 120], [inp("image", "IMAGE", 8)], [
            out("IMAGE", "IMAGE", [9, 15], 0),
        ], [0.4, 0.8], "Extract edges", 5),
        node(7, "ControlNetLoader", [900, 500], [420, 80], [], [
            out("CONTROL_NET", "CONTROL_NET", [10], 0),
        ], [CONTROLNET], "SDXL ControlNet Union", 6),
        node(8, "SetUnionControlNetType", [900, 620], [420, 100], [
            inp("control_net", "CONTROL_NET", 10),
        ], [out("CONTROL_NET", "CONTROL_NET", [11], 0)],
        ["canny/lineart/anime_lineart/mlsd"], "Control type · Canny", 7),
        node(9, "ControlNetApplyAdvanced", [1400, 40], [360, 240], [
            inp("positive", "CONDITIONING", 4), inp("negative", "CONDITIONING", 5),
            inp("control_net", "CONTROL_NET", 11), inp("image", "IMAGE", 9),
        ], [out("positive", "CONDITIONING", [12], 0),
            out("negative", "CONDITIONING", [13], 1)], [0.75, 0.0, 0.75],
        "Apply Canny structure", 8),
        node(10, "KSampler", [1840, 40], [320, 360], [
            inp("model", "MODEL", 1), inp("positive", "CONDITIONING", 12),
            inp("negative", "CONDITIONING", 13), inp("latent_image", "LATENT", 14),
        ], [out("LATENT", "LATENT", [16], 0)],
        [162100, "fixed", 30, 5.5, "euler_ancestral", "normal", 0.45],
        "KSampler · fixed seed", 9),
        node(11, "PreviewImage", [900, 760], [360, 240], [inp("images", "IMAGE", 15)], [],
        [], "Preview · Canny edges", 10),
        node(12, "VAEDecode", [2220, 40], [240, 60], [
            inp("samples", "LATENT", 16), inp("vae", "VAE", 17),
        ], [out("IMAGE", "IMAGE", [18], 0)], [], "Decode result", 11),
        node(13, "SaveImage", [2220, 160], [320, 80], [inp("images", "IMAGE", 18)], [],
        ["manual/img2img/canny_controlled"], "Save result", 12),
        {"id": 14, "type": "Note", "pos": [40, 900], "size": [760, 200],
         "flags": {}, "order": 14, "mode": 0, "inputs": [], "outputs": [],
         "properties": {}, "widgets_values": [
             "CANNY-GUIDED IMAGE-TO-IMAGE · optional structure lock for controlled taxonomy probes.\n"
             "Review the edge preview; busy backgrounds can over-constrain the result.\n"
             "Hold source, edge thresholds, ControlNet strength/start/end, denoise, and seed fixed\n"
             "while comparing taxonomy prompts. Lower ControlNet strength if edges dominate.\n"
             "The active local model is the SDXL ControlNet Union; this is not a pose detector."
         ], "color": "#322", "bgcolor": "#000"},
    ]
    # Last IDs in the arrays are semantic node IDs 13/14; wrap computes last_node_id.
    return wrap("img2img_canny_structure", nodes, links,
                "SDXL img2img guided by Canny edges using the local ControlNet Union model.")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    COMFY.mkdir(parents=True, exist_ok=True)
    files = {
        "upscale_4x_classic.json": build_upscale(),
        "img2img_canny_structure.json": build_canny_controlled_img2img(),
    }
    for filename, graph in files.items():
        target = OUT / filename
        target.write_text(json.dumps(graph, indent=2) + "\n", encoding="utf-8")
        shutil.copy2(target, COMFY / filename)
        print(f"wrote {target} -> {COMFY / filename}")


if __name__ == "__main__":
    main()
