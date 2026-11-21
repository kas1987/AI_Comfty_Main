"""One-shot generator for MatrixSeeding UI workflows (easy/standard/advanced + Hang)."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "manual_analysis" / "workflows"
COMFY = ROOT.parent / "ComfyUI-Art" / "user" / "default" / "workflows" / "MatrixSeeding"

CKPT = r".01_Best\Ultra_Realistic_BSY_XL_V2_Patreon_Pro_Fp16_C45.safetensors"
CKPT_HANG = r"Pony\cyberrealisticPony_v170.safetensors"
LORA_YOGI = r"SDXL\LargeBreasts_By_Stable_Yogi_SD_V1.safetensors"
POS = (
    "masterpiece, best quality, photorealistic, 1girl, paste SUBJECT then ACT then CAMERA from RECIPE.json"
)
NEG = "worst quality, low quality, bad anatomy, (anime:1.3), (perky breasts:1.3), (implants:1.3)"
# Hang: quality + thin hang default (palette extras in Note — do not dump-all)
HANG_POS = (
    "score_9, score_8_up, score_7_up, source_real, rating:explicit, nsfw, "
    "candid soft light, bedroom, shallow depth of field, three-quarter from side-front, eye level, "
    "1girl, 24, fair skin, polish woman, long blonde hair, blue eyes, "
    "large natural breasts, heavy breasts, (pendulous:1.3) teardrop breasts, "
    "sagging breasts, soft natural hang, subtle asymmetry, "
    "1girl, solo, nude, kneeling on bed, leaning forward, breasts hanging down with gravity, "
    "looking at viewer, soft smile, hang proof pose"
)
HANG_NEG = (
    "anime, cartoon, watermark, text, logo, phone, smartphone, cellphone, holding phone, "
    "implants, perky breasts, fake breasts, balloon breasts"
)


def note(nid: int, text: str, pos: list[int], order: int) -> dict:
    return {
        "id": nid,
        "type": "Note",
        "pos": pos,
        "size": [420, 160],
        "flags": {},
        "order": order,
        "mode": 0,
        "inputs": [],
        "outputs": [],
        "properties": {},
        "widgets_values": [text],
        "color": "#322",
        "bgcolor": "#000",
    }


def base_nodes(*, dual: bool = False) -> tuple[list, list, int, int]:
    """Return nodes, links, last_node_id, last_link_id for a simple txt2img graph."""
    # links: [link_id, from_node, from_slot, to_node, to_slot, type]
    links = [
        [1, 1, 0, 5, 0, "MODEL"],
        [2, 1, 1, 2, 0, "CLIP"],
        [3, 1, 1, 3, 0, "CLIP"],
        [4, 1, 2, 6, 1, "VAE"],
        [5, 2, 0, 5, 1, "CONDITIONING"],
        [6, 3, 0, 5, 2, "CONDITIONING"],
        [7, 4, 0, 5, 3, "LATENT"],
        [8, 5, 0, 6, 0, "LATENT"],
        [9, 6, 0, 7, 0, "IMAGE"],
    ]
    nodes = [
        {
            "id": 1,
            "type": "CheckpointLoaderSimple",
            "pos": [40, 80],
            "size": [420, 100],
            "flags": {},
            "order": 0,
            "mode": 0,
            "inputs": [],
            "outputs": [
                {"name": "MODEL", "type": "MODEL", "links": [1], "slot_index": 0},
                {"name": "CLIP", "type": "CLIP", "links": [2, 3], "slot_index": 1},
                {"name": "VAE", "type": "VAE", "links": [4], "slot_index": 2},
            ],
            "properties": {"Node name for S&R": "CheckpointLoaderSimple"},
            "widgets_values": [CKPT],
            "title": "Checkpoint",
        },
        {
            "id": 2,
            "type": "CLIPTextEncode",
            "pos": [520, 40],
            "size": [480, 220],
            "flags": {},
            "order": 1,
            "mode": 0,
            "inputs": [{"name": "clip", "type": "CLIP", "link": 2}],
            "outputs": [
                {"name": "CONDITIONING", "type": "CONDITIONING", "links": [5], "slot_index": 0}
            ],
            "properties": {"Node name for S&R": "CLIPTextEncode"},
            "widgets_values": [POS],
            "title": "Positive (joined recipe)",
        },
        {
            "id": 3,
            "type": "CLIPTextEncode",
            "pos": [520, 300],
            "size": [480, 180],
            "flags": {},
            "order": 2,
            "mode": 0,
            "inputs": [{"name": "clip", "type": "CLIP", "link": 3}],
            "outputs": [
                {"name": "CONDITIONING", "type": "CONDITIONING", "links": [6], "slot_index": 0}
            ],
            "properties": {"Node name for S&R": "CLIPTextEncode"},
            "widgets_values": [NEG],
            "title": "Negative",
        },
        {
            "id": 4,
            "type": "EmptyLatentImage",
            "pos": [520, 520],
            "size": [300, 120],
            "flags": {},
            "order": 3,
            "mode": 0,
            "inputs": [],
            "outputs": [{"name": "LATENT", "type": "LATENT", "links": [7], "slot_index": 0}],
            "properties": {"Node name for S&R": "EmptyLatentImage"},
            "widgets_values": [832, 1216, 1],
            "title": "Latent",
        },
        {
            "id": 5,
            "type": "KSampler",
            "pos": [1060, 80],
            "size": [320, 360],
            "flags": {},
            "order": 4,
            "mode": 0,
            "inputs": [
                {"name": "model", "type": "MODEL", "link": 1},
                {"name": "positive", "type": "CONDITIONING", "link": 5},
                {"name": "negative", "type": "CONDITIONING", "link": 6},
                {"name": "latent_image", "type": "LATENT", "link": 7},
            ],
            "outputs": [{"name": "LATENT", "type": "LATENT", "links": [8], "slot_index": 0}],
            "properties": {"Node name for S&R": "KSampler"},
            "widgets_values": [42100, "fixed", 30, 6.0, "dpmpp_2m", "karras", 1.0],
            "title": "KSampler A",
        },
        {
            "id": 6,
            "type": "VAEDecode",
            "pos": [1440, 80],
            "size": [240, 60],
            "flags": {},
            "order": 5,
            "mode": 0,
            "inputs": [
                {"name": "samples", "type": "LATENT", "link": 8},
                {"name": "vae", "type": "VAE", "link": 4},
            ],
            "outputs": [{"name": "IMAGE", "type": "IMAGE", "links": [9], "slot_index": 0}],
            "properties": {"Node name for S&R": "VAEDecode"},
            "widgets_values": [],
            "title": "VAE Decode A",
        },
        {
            "id": 7,
            "type": "SaveImage",
            "pos": [1440, 200],
            "size": [320, 80],
            "flags": {},
            "order": 6,
            "mode": 0,
            "inputs": [{"name": "images", "type": "IMAGE", "link": 9}],
            "outputs": [],
            "properties": {"Node name for S&R": "SaveImage"},
            "widgets_values": ["manual/easy"],
            "title": "Save A",
        },
    ]
    last_node, last_link = 7, 9
    if dual:
        # Second sampler branch — same model/cond, different seed
        links.extend(
            [
                [10, 1, 0, 8, 0, "MODEL"],
                [11, 2, 0, 8, 1, "CONDITIONING"],
                [12, 3, 0, 8, 2, "CONDITIONING"],
                [13, 4, 0, 8, 3, "LATENT"],
                [14, 8, 0, 9, 0, "LATENT"],
                [15, 1, 2, 9, 1, "VAE"],
                [16, 9, 0, 10, 0, "IMAGE"],
            ]
        )
        # update CLIP/MODEL output link lists
        nodes[0]["outputs"][0]["links"] = [1, 10]
        nodes[0]["outputs"][2]["links"] = [4, 15]
        nodes[1]["outputs"][0]["links"] = [5, 11]
        nodes[2]["outputs"][0]["links"] = [6, 12]
        nodes[3]["outputs"][0]["links"] = [7, 13]
        nodes.extend(
            [
                {
                    "id": 8,
                    "type": "KSampler",
                    "pos": [1060, 500],
                    "size": [320, 360],
                    "flags": {},
                    "order": 7,
                    "mode": 0,
                    "inputs": [
                        {"name": "model", "type": "MODEL", "link": 10},
                        {"name": "positive", "type": "CONDITIONING", "link": 11},
                        {"name": "negative", "type": "CONDITIONING", "link": 12},
                        {"name": "latent_image", "type": "LATENT", "link": 13},
                    ],
                    "outputs": [
                        {"name": "LATENT", "type": "LATENT", "links": [14], "slot_index": 0}
                    ],
                    "properties": {"Node name for S&R": "KSampler"},
                    "widgets_values": [42200, "fixed", 30, 6.0, "dpmpp_2m", "karras", 1.0],
                    "title": "KSampler B (held-out seed)",
                },
                {
                    "id": 9,
                    "type": "VAEDecode",
                    "pos": [1440, 500],
                    "size": [240, 60],
                    "flags": {},
                    "order": 8,
                    "mode": 0,
                    "inputs": [
                        {"name": "samples", "type": "LATENT", "link": 14},
                        {"name": "vae", "type": "VAE", "link": 15},
                    ],
                    "outputs": [
                        {"name": "IMAGE", "type": "IMAGE", "links": [16], "slot_index": 0}
                    ],
                    "properties": {"Node name for S&R": "VAEDecode"},
                    "widgets_values": [],
                    "title": "VAE Decode B",
                },
                {
                    "id": 10,
                    "type": "SaveImage",
                    "pos": [1440, 620],
                    "size": [320, 80],
                    "flags": {},
                    "order": 9,
                    "mode": 0,
                    "inputs": [{"name": "images", "type": "IMAGE", "link": 16}],
                    "outputs": [],
                    "properties": {"Node name for S&R": "SaveImage"},
                    "widgets_values": ["manual/advanced_b"],
                    "title": "Save B",
                },
            ]
        )
        last_node, last_link = 10, 16
    return nodes, links, last_node, last_link


def wrap(
    name: str,
    nodes: list,
    links: list,
    last_node: int,
    last_link: int,
    *,
    description: str = "Manual Analysis template — whitelist-safe core nodes only",
    comfy_name: str | None = None,
) -> dict:
    return {
        "id": f"MatrixSeeding-{comfy_name or name}",
        "revision": 1,
        "last_node_id": last_node,
        "last_link_id": last_link,
        "nodes": nodes,
        "links": links,
        "groups": [],
        "config": {},
        "extra": {
            "ds": {"scale": 0.85, "offset": [0, 0]},
            "info": {
                "name": comfy_name or name,
                "author": "matrix-seeding",
                "description": description,
            },
        },
        "version": 0.4,
    }


def hang_nodes() -> tuple[list, list, int, int]:
    """Natural Hang Triad template: CRP v17 default, 2× LoraLoader bypassed, thin NEG."""
    # Bypass LoRAs by default so CRP path never loads SDXL Yogi.
    # Ultra: set Ultra ckpt + sampler note, un-bypass LoRA 1, weight 0.35.
    # links: [id, from_node, from_slot, to_node, to_slot, type]
    links = [
        [1, 1, 0, 8, 0, "MODEL"],
        [2, 1, 1, 8, 1, "CLIP"],
        [3, 8, 0, 9, 0, "MODEL"],
        [4, 8, 1, 9, 1, "CLIP"],
        [5, 9, 0, 5, 0, "MODEL"],
        [6, 9, 1, 2, 0, "CLIP"],
        [7, 9, 1, 3, 0, "CLIP"],
        [8, 1, 2, 6, 1, "VAE"],
        [9, 2, 0, 5, 1, "CONDITIONING"],
        [10, 3, 0, 5, 2, "CONDITIONING"],
        [11, 4, 0, 5, 3, "LATENT"],
        [12, 5, 0, 6, 0, "LATENT"],
        [13, 6, 0, 7, 0, "IMAGE"],
    ]
    nodes = [
        {
            "id": 1,
            "type": "CheckpointLoaderSimple",
            "pos": [40, 80],
            "size": [420, 100],
            "flags": {},
            "order": 0,
            "mode": 0,
            "inputs": [],
            "outputs": [
                {"name": "MODEL", "type": "MODEL", "links": [1], "slot_index": 0},
                {"name": "CLIP", "type": "CLIP", "links": [2], "slot_index": 1},
                {"name": "VAE", "type": "VAE", "links": [8], "slot_index": 2},
            ],
            "properties": {"Node name for S&R": "CheckpointLoaderSimple"},
            "widgets_values": [CKPT_HANG],
            "title": "Checkpoint (default crp_v17)",
        },
        {
            "id": 8,
            "type": "LoraLoader",
            "pos": [40, 220],
            "size": [420, 140],
            "flags": {},
            "order": 1,
            "mode": 4,  # bypass — CRP bare; Ultra: un-bypass + 0.35
            "inputs": [
                {"name": "model", "type": "MODEL", "link": 1},
                {"name": "clip", "type": "CLIP", "link": 2},
            ],
            "outputs": [
                {"name": "MODEL", "type": "MODEL", "links": [3], "slot_index": 0},
                {"name": "CLIP", "type": "CLIP", "links": [4], "slot_index": 1},
            ],
            "properties": {"Node name for S&R": "LoraLoader"},
            "widgets_values": [LORA_YOGI, 0.35, 0.35],
            "title": "LoRA 1 · Ultra Yogi ≤0.35 (bypassed)",
        },
        {
            "id": 9,
            "type": "LoraLoader",
            "pos": [40, 400],
            "size": [420, 140],
            "flags": {},
            "order": 2,
            "mode": 4,  # bypass spare stack slot
            "inputs": [
                {"name": "model", "type": "MODEL", "link": 3},
                {"name": "clip", "type": "CLIP", "link": 4},
            ],
            "outputs": [
                {"name": "MODEL", "type": "MODEL", "links": [5], "slot_index": 0},
                {"name": "CLIP", "type": "CLIP", "links": [6, 7], "slot_index": 1},
            ],
            "properties": {"Node name for S&R": "LoraLoader"},
            "widgets_values": [LORA_YOGI, 0.0, 0.0],
            "title": "LoRA 2 · spare stack (bypassed)",
        },
        {
            "id": 2,
            "type": "CLIPTextEncode",
            "pos": [520, 40],
            "size": [520, 260],
            "flags": {},
            "order": 3,
            "mode": 0,
            "inputs": [{"name": "clip", "type": "CLIP", "link": 6}],
            "outputs": [
                {"name": "CONDITIONING", "type": "CONDITIONING", "links": [9], "slot_index": 0}
            ],
            "properties": {"Node name for S&R": "CLIPTextEncode"},
            "widgets_values": [HANG_POS],
            "title": "Positive (quality · camera · subject+hang · act)",
        },
        {
            "id": 3,
            "type": "CLIPTextEncode",
            "pos": [520, 340],
            "size": [520, 160],
            "flags": {},
            "order": 4,
            "mode": 0,
            "inputs": [{"name": "clip", "type": "CLIP", "link": 7}],
            "outputs": [
                {"name": "CONDITIONING", "type": "CONDITIONING", "links": [10], "slot_index": 0}
            ],
            "properties": {"Node name for S&R": "CLIPTextEncode"},
            "widgets_values": [HANG_NEG],
            "title": "Negative (thin hang default)",
        },
        {
            "id": 4,
            "type": "EmptyLatentImage",
            "pos": [520, 540],
            "size": [300, 120],
            "flags": {},
            "order": 5,
            "mode": 0,
            "inputs": [],
            "outputs": [{"name": "LATENT", "type": "LATENT", "links": [11], "slot_index": 0}],
            "properties": {"Node name for S&R": "EmptyLatentImage"},
            "widgets_values": [832, 1216, 1],
            "title": "Latent",
        },
        {
            "id": 5,
            "type": "KSampler",
            "pos": [1100, 80],
            "size": [320, 360],
            "flags": {},
            "order": 6,
            "mode": 0,
            "inputs": [
                {"name": "model", "type": "MODEL", "link": 5},
                {"name": "positive", "type": "CONDITIONING", "link": 9},
                {"name": "negative", "type": "CONDITIONING", "link": 10},
                {"name": "latent_image", "type": "LATENT", "link": 11},
            ],
            "outputs": [{"name": "LATENT", "type": "LATENT", "links": [12], "slot_index": 0}],
            "properties": {"Node name for S&R": "KSampler"},
            "widgets_values": [162100, "fixed", 30, 5.5, "euler_ancestral", "normal", 1.0],
            "title": "KSampler (crp_v17 hang preset)",
        },
        {
            "id": 6,
            "type": "VAEDecode",
            "pos": [1480, 80],
            "size": [240, 60],
            "flags": {},
            "order": 7,
            "mode": 0,
            "inputs": [
                {"name": "samples", "type": "LATENT", "link": 12},
                {"name": "vae", "type": "VAE", "link": 8},
            ],
            "outputs": [{"name": "IMAGE", "type": "IMAGE", "links": [13], "slot_index": 0}],
            "properties": {"Node name for S&R": "VAEDecode"},
            "widgets_values": [],
            "title": "VAE Decode",
        },
        {
            "id": 7,
            "type": "SaveImage",
            "pos": [1480, 200],
            "size": [320, 80],
            "flags": {},
            "order": 8,
            "mode": 0,
            "inputs": [{"name": "images", "type": "IMAGE", "link": 13}],
            "outputs": [],
            "properties": {"Node name for S&R": "SaveImage"},
            "widgets_values": ["manual/hang_natural"],
            "title": "Save",
        },
    ]
    return nodes, links, 9, 13


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    COMFY.mkdir(parents=True, exist_ok=True)

    easy_nodes, easy_links, ln, ll = base_nodes(dual=False)
    easy_nodes.append(
        note(
            20,
            "EASY — Replay / tweak one phrase.\n"
            "1) Set checkpoint\n"
            "2) Edit Positive / Negative\n"
            "3) Keep seed fixed for comparisons\n"
            "4) Queue → PNG under manual/easy\n"
            "Hub API graphs: load pack api/*.api.json instead.",
            [40, 240],
            20,
        )
    )
    easy_nodes[-1]["id"] = 20
    easy = wrap("easy_txt2img", easy_nodes, easy_links, max(ln, 20), ll)

    std_nodes, std_links, ln, ll = base_nodes(dual=False)
    for n in std_nodes:
        if n["type"] == "SaveImage":
            n["widgets_values"] = ["manual/standard"]
    std_nodes.extend(
        [
            note(
                20,
                "STANDARD — Prompt Recipe analysis.\n"
                "Paste from RECIPE.json into Positive as:\n"
                "quality, subject, act, camera\n"
                "Change ONE part per comparison.\n"
                "Log outputs: python scripts/manual_pack.py log <pack> <path>",
                [40, 240],
                20,
            ),
            note(
                21,
                "RECIPE PARTS (scratch)\n"
                "quality:\n"
                "subject:   ← often the axis\n"
                "act:\n"
                "camera:\n"
                "Join with comma-space into Positive.",
                [40, 440],
                21,
            ),
        ]
    )
    std = wrap("standard_recipe", std_nodes, std_links, 21, ll)

    adv_nodes, adv_links, ln, ll = base_nodes(dual=True)
    for n in adv_nodes:
        if n.get("title") == "Save A":
            n["widgets_values"] = ["manual/advanced_a"]
    adv_nodes.extend(
        [
            note(
                20,
                "ADVANCED — Axis thinking without Hub.\n"
                "Declare which single part varies (subject/act/…).\n"
                "Branch A = screening seed; Branch B = held-out seed.\n"
                "Do not merge browser stars into miga.db — use manual_pack.py link.",
                [40, 240],
                20,
            ),
            note(
                21,
                "AXIS CONTRACT\n"
                "varying: subject\n"
                "locked: quality, act, camera, negatives, ckpt, sampler\n"
                "Link Hub exercise id in CARD.json when comparing.",
                [40, 460],
                21,
            ),
        ]
    )
    adv = wrap("advanced_axis", adv_nodes, adv_links, max(ln, 21), ll)

    hang_n, hang_l, hn, hl = hang_nodes()
    hang_n.extend(
        [
            note(
                20,
                "HANG NATURAL — type `natural_hang` · seed 162100 keeper.\n"
                "Compose POS: quality · camera · subject+hang · act\n"
                "SoT: characters/types/natural_hang/\n"
                "Proof poses: lean kneel, all-fours, cowgirl lean.\n"
                "Log: python scripts/manual_pack.py log <pack> <path>",
                [40, 580],
                20,
            ),
            note(
                21,
                "CHECKPOINT SWITCH (edit Checkpoint + KSampler)\n"
                "crp_v17 DEFAULT: Pony\\cyberrealisticPony_v170\n"
                "  30 / cfg 5.5 / euler_ancestral / normal · LoRAs BYPASSED\n"
                "crp_v18: Pony\\cyberrealisticPony_v180Coreshift_pruned_fp16\n"
                "  same sampler · LoRAs BYPASSED (louder hang)\n"
                "ultra_bsy: .01_Best\\Ultra_Realistic_BSY_XL_V2_…C45\n"
                "  30 / cfg 6.0 / dpmpp_2m / karras\n"
                "  un-bypass LoRA 1 · Yogi SD @ ≤0.35 (never 0.6)",
                [40, 780],
                21,
            ),
            {
                **note(
                    22,
                    "NEG PALETTE — thin is already wired.\n"
                    "Add only what the board needs:\n"
                    "· firm/round: firm breasts, round breasts, lifted breasts\n"
                    "· size floor: flat chest, small breasts\n"
                    "· size ceiling: enormous / gigantic / hyper breasts\n"
                    "Do NOT paste the whole palette every run.",
                    [520, 700],
                    22,
                ),
                "size": [520, 160],
            },
            {
                **note(
                    23,
                    "LoRA STACK\n"
                    "CRP hang: leave both LoRAs bypassed (bare).\n"
                    "Ultra: un-bypass LoRA 1 only; weight ≤0.35.\n"
                    "LoRA 2 = spare (char / realism later).\n"
                    "Stack id (Hub): ms_natural_hang_ultra\n"
                    "Mission D owns stack contract.",
                    [1100, 500],
                    23,
                ),
                "size": [320, 180],
            },
        ]
    )
    hang = wrap(
        "hang_natural_template",
        hang_n,
        hang_l,
        max(hn, 23),
        hl,
        description="Natural Hang Triad template — CRP bare default, Ultra Yogi slot",
        comfy_name="Hang_Natural",
    )

    files = {
        "easy_txt2img.json": easy,
        "standard_recipe.json": std,
        "advanced_axis.json": adv,
        "hang_natural_template.json": hang,
    }
    comfy_names = {
        "hang_natural_template.json": "Hang_Natural.json",
    }
    for name, data in files.items():
        path = OUT / name
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        dest = COMFY / comfy_names.get(name, name)
        shutil.copy2(path, dest)
        print("wrote", path, "->", dest.name)

    readme = """# Manual Analysis workflows

| File | Tier | Use |
|---|---|---|
| `easy_txt2img.json` | Easy | Replay / tweak one phrase |
| `standard_recipe.json` | Standard | Recipe parts in notes; one Positive string |
| `advanced_axis.json` | Advanced | Same + A/B seeds (42100 vs 42200) |
| `hang_natural_template.json` | Hang | Natural Hang Triad — per-ckpt notes + 2× LoRA stack slots |

Also copied to `ComfyUI-Art/user/default/workflows/MatrixSeeding/` for Load in the UI  
(`Hang_Natural.json` ← hang template).

**Hang defaults:** crp_v17 · seed `162100` · thin NEG · LoRAs bypassed.  
Switch Ultra → un-bypass LoRA 1 @ ≤0.35. Type SoT: `characters/types/natural_hang/`.

Regenerate: `python scripts/_gen_manual_workflows.py`

**Hub track** API graphs live in `manual_analysis/packs/*/api/*.api.json` (exact replay).
**Manual track** uses these UI templates; log PNGs with `python scripts/manual_pack.py log`.
"""
    (OUT / "README.md").write_text(readme, encoding="utf-8")
    print("ok", COMFY)


if __name__ == "__main__":
    main()
