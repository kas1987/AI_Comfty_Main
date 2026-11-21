"""Generate the MatrixSeeding 3-arm LoRA compare UI template.

One checkpoint, one positive, one negative, one seed, one latent.
Three independent LoraLoader arms (not stacked). Same file + different
weights is allowed. Bypass an arm's KSampler to run only two arms.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "manual_analysis" / "workflows"
COMFY = ROOT.parent / "ComfyUI-Art" / "user" / "default" / "workflows" / "MatrixSeeding"

CKPT = r"Pony\cyberrealisticPony_v180Coreshift_pruned_fp16.safetensors"
POS = (
    "score_9, score_8_up, score_7_up, source_real, rating:explicit, nsfw, "
    "1girl, 26, fair skin, american woman, tall, long blonde hair, hazel eyes, "
    "large natural breasts, (pendulous:1.3) teardrop breasts, heavy breasts, "
    "soft natural hang, subtle asymmetry, "
    "2boys, mmf threesome, dap, double anal, two penises in anus, "
    "both shafts stacked in anus, anal sex, "
    "reclining, legs spread, two male bodies visible, indoor bedroom, three-quarter"
)
NEG = (
    "score_1-6, worst quality, low quality, bad anatomy, extra limbs, bad hands, "
    "(anime:1.3), (cartoon:1.3), (watermark:1.5), (implants:1.2), (fake breasts:1.2), "
    "(outdoor:1.3), phone, camera, tripod, "
    "vaginal penetration, double penetration, 3boys, missionary, cowgirl, blowjob, perky breasts"
)
ARMS = [
    ("A", r"Pony\acts\anal\dap\Double_anal-000018.safetensors", 0.55, "manual/lora_compare/a"),
    ("B", r"Pony\acts\anal\dap\Double_anal-000018.safetensors", 0.70, "manual/lora_compare/b"),
    ("C", r"Pony\acts\multi\multi_penetration\All_Holes_Filled_r1-000006.safetensors", 0.70, "manual/lora_compare/c"),
]


def _node(node_id, node_type, pos, size, inputs, outputs, widgets, title, order):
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


def _in(name, kind, link, widget=None):
    row = {"name": name, "type": kind, "link": link}
    if widget:
        row["widget"] = {"name": widget}
    return row


def _out(name, kind, links, slot):
    return {"name": name, "type": kind, "links": links, "slot_index": slot}


def build_workflow() -> dict:
    links: list[list] = []
    lid = 1

    def add_link(src, src_slot, dst, dst_slot, kind):
        nonlocal lid
        row = [lid, src, src_slot, dst, dst_slot, kind]
        links.append(row)
        lid += 1
        return row[0]

    a_lora, b_lora, c_lora = 10, 20, 30
    model_a = add_link(1, 0, a_lora, 0, "MODEL")
    model_b = add_link(1, 0, b_lora, 0, "MODEL")
    model_c = add_link(1, 0, c_lora, 0, "MODEL")
    clip_a = add_link(1, 1, a_lora, 1, "CLIP")
    clip_b = add_link(1, 1, b_lora, 1, "CLIP")
    clip_c = add_link(1, 1, c_lora, 1, "CLIP")

    nodes = [
        _node(
            1,
            "CheckpointLoaderSimple",
            [40, 80],
            [420, 100],
            [],
            [
                _out("MODEL", "MODEL", [model_a, model_b, model_c], 0),
                _out("CLIP", "CLIP", [clip_a, clip_b, clip_c], 1),
                _out("VAE", "VAE", [], 2),
            ],
            [CKPT],
            "Checkpoint · CRP v18 train host",
            0,
        ),
        _node(
            2,
            "PrimitiveStringMultiline",
            [40, 220],
            [420, 220],
            [_in("value", "STRING", None, "value")],
            [_out("STRING", "STRING", [], 0)],
            [POS],
            "Positive (shared)",
            1,
        ),
        _node(
            3,
            "PrimitiveStringMultiline",
            [40, 470],
            [420, 180],
            [_in("value", "STRING", None, "value")],
            [_out("STRING", "STRING", [], 0)],
            [NEG],
            "Negative (shared)",
            2,
        ),
        _node(
            4,
            "PrimitiveInt",
            [40, 680],
            [420, 110],
            [_in("value", "INT", None, "value")],
            [_out("INT", "INT", [], 0)],
            [918273, "fixed"],
            "Seed (shared)",
            3,
        ),
        _node(
            5,
            "EmptyLatentImage",
            [40, 820],
            [300, 120],
            [],
            [_out("LATENT", "LATENT", [], 0)],
            [832, 1216, 1],
            "Latent (shared)",
            4,
        ),
    ]

    pos_links, neg_links, seed_links, latent_links, vae_links = [], [], [], [], []
    groups = []
    order = 5
    for i, (letter, lora_name, weight, prefix) in enumerate(ARMS):
        x = 520 + i * 560
        lora_id = 10 + i * 10
        pos_id = lora_id + 1
        neg_id = lora_id + 2
        samp_id = lora_id + 3
        dec_id = lora_id + 4
        save_id = lora_id + 5

        lora_model_out = add_link(lora_id, 0, samp_id, 0, "MODEL")
        lora_clip_pos = add_link(lora_id, 1, pos_id, 0, "CLIP")
        lora_clip_neg = add_link(lora_id, 1, neg_id, 0, "CLIP")
        pos_text = add_link(2, 0, pos_id, 1, "STRING")
        neg_text = add_link(3, 0, neg_id, 1, "STRING")
        pos_cond = add_link(pos_id, 0, samp_id, 1, "CONDITIONING")
        neg_cond = add_link(neg_id, 0, samp_id, 2, "CONDITIONING")
        lat = add_link(5, 0, samp_id, 3, "LATENT")
        seed = add_link(4, 0, samp_id, 4, "INT")
        samples = add_link(samp_id, 0, dec_id, 0, "LATENT")
        vae = add_link(1, 2, dec_id, 1, "VAE")
        img = add_link(dec_id, 0, save_id, 0, "IMAGE")

        pos_links.append(pos_text)
        neg_links.append(neg_text)
        seed_links.append(seed)
        latent_links.append(lat)
        vae_links.append(vae)

        nodes.extend(
            [
                _node(
                    lora_id,
                    "LoraLoader",
                    [x, 80],
                    [420, 140],
                    [_in("model", "MODEL", None), _in("clip", "CLIP", None)],
                    [
                        _out("MODEL", "MODEL", [lora_model_out], 0),
                        _out("CLIP", "CLIP", [lora_clip_pos, lora_clip_neg], 1),
                    ],
                    [lora_name, weight, weight],
                    f"LoRA {letter}",
                    order,
                ),
                _node(
                    pos_id,
                    "CLIPTextEncode",
                    [x, 250],
                    [420, 120],
                    [
                        _in("clip", "CLIP", lora_clip_pos),
                        _in("text", "STRING", pos_text, "text"),
                    ],
                    [_out("CONDITIONING", "CONDITIONING", [pos_cond], 0)],
                    [""],
                    f"Positive encode {letter}",
                    order + 1,
                ),
                _node(
                    neg_id,
                    "CLIPTextEncode",
                    [x, 400],
                    [420, 100],
                    [
                        _in("clip", "CLIP", lora_clip_neg),
                        _in("text", "STRING", neg_text, "text"),
                    ],
                    [_out("CONDITIONING", "CONDITIONING", [neg_cond], 0)],
                    [""],
                    f"Negative encode {letter}",
                    order + 2,
                ),
                _node(
                    samp_id,
                    "KSampler",
                    [x, 530],
                    [420, 280],
                    [
                        _in("model", "MODEL", lora_model_out),
                        _in("positive", "CONDITIONING", pos_cond),
                        _in("negative", "CONDITIONING", neg_cond),
                        _in("latent_image", "LATENT", lat),
                        _in("seed", "INT", seed, "seed"),
                    ],
                    [_out("LATENT", "LATENT", [samples], 0)],
                    [918273, "fixed", 30, 5.5, "euler_ancestral", "normal", 1.0],
                    f"KSampler {letter}",
                    order + 3,
                ),
                _node(
                    dec_id,
                    "VAEDecode",
                    [x, 840],
                    [280, 60],
                    [_in("samples", "LATENT", samples), _in("vae", "VAE", vae)],
                    [_out("IMAGE", "IMAGE", [img], 0)],
                    [],
                    f"VAE Decode {letter}",
                    order + 4,
                ),
                _node(
                    save_id,
                    "SaveImage",
                    [x, 930],
                    [320, 80],
                    [_in("images", "IMAGE", img)],
                    [],
                    [prefix],
                    f"Save {letter}",
                    order + 5,
                ),
            ]
        )
        # Fill LoraLoader input links from the checkpoint fan-out recorded above.
        lora_node = nodes[-6]
        lora_node["inputs"][0]["link"] = [model_a, model_b, model_c][i]
        lora_node["inputs"][1]["link"] = [clip_a, clip_b, clip_c][i]
        groups.append(
            {
                "title": f"Arm {letter} · independent LoRA",
                "bounding": [x - 20, 40, 500, 1000],
                "color": "#3f789e",
                "font_size": 18,
                "flags": {},
            }
        )
        order += 6

    nodes[0]["outputs"][2]["links"] = vae_links
    nodes[1]["outputs"][0]["links"] = pos_links
    nodes[2]["outputs"][0]["links"] = neg_links
    nodes[3]["outputs"][0]["links"] = seed_links
    nodes[4]["outputs"][0]["links"] = latent_links

    nodes.append(
        {
            "id": 50,
            "type": "Note",
            "pos": [40, 980],
            "size": [420, 240],
            "flags": {},
            "order": 50,
            "mode": 0,
            "inputs": [],
            "outputs": [],
            "properties": {},
            "widgets_values": [
                "LoRA COMPARE — 3 independent arms, one prompt stack.\n"
                "1) Set checkpoint (v18 train host, or v17 compare host).\n"
                "2) Edit shared Positive / Negative / Seed once.\n"
                "3) Default A/B = Double_anal 0.55/0.70 (DAP keep).\n"
                "   C = All_Holes (DP control). Swap files per shelf.\n"
                "4) Bypass an unused arm's KSampler to run two arms.\n"
                "Arms are NOT stacked. Do not chain LoraLoader → LoraLoader.\n"
                "PNGs: manual/lora_compare/{a,b,c}\n"
                "Playbook: cookbooks/lora/pony/DAP_VS_DP.md"
            ],
            "color": "#322",
            "bgcolor": "#000",
        }
    )

    return {
        "id": "MatrixSeeding-lora_compare_3arm",
        "revision": 1,
        "last_node_id": 50,
        "last_link_id": lid - 1,
        "nodes": nodes,
        "links": links,
        "groups": groups,
        "config": {},
        "extra": {
            "ds": {"scale": 0.55, "offset": [0, 0]},
            "info": {
                "name": "lora_compare_3arm",
                "author": "matrix-seeding",
                "description": "One ckpt/prompt/seed, three independent LoRA arms",
            },
        },
        "version": 0.4,
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    COMFY.mkdir(parents=True, exist_ok=True)
    graph = build_workflow()
    target = OUT / "lora_compare_3arm.json"
    target.write_text(json.dumps(graph, indent=2) + "\n", encoding="utf-8")
    shutil.copy2(target, COMFY / "lora_compare_3arm.json")
    print(f"wrote {target} -> {COMFY / 'lora_compare_3arm.json'}")


if __name__ == "__main__":
    main()
