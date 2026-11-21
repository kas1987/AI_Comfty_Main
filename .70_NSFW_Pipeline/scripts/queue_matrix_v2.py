"""Queue 2x3x3 matrix (18 runs) on the two winning Pony checkpoints.

Dims:
  checkpoints × LoRA stacks × prompts
  [BabesByStableYogi v60, PonyRealism V23] × [L0, L1, L2] × [P2, P5, P6]

Fixed: seed 1433248372, 832x1216, DPM++ 2M Karras, 24 steps, CFG 4.0, CLIP skip 2,
       no hires (keeps matrix fast + comparable).
"""
import json
import urllib.request
import copy

VAE = r"SDXL\sdxl_vae.safetensors"
SEED = 1433248372

POS_P2 = (
    "score_9, score_8_up, score_7_up, score_6_up, "
    "(pretty college girl:1.4), (19yo:1.3, blonde hair:1.5, short:1.3, skinny:1.4, "
    "fit, large beautiful breasts, pointy breasts), festival outfit, bikini, changing clothes, "
    "(long shot:1.6, wide shot:1.5), (foreground blur, shallow depth of field, "
    "background separation:1.4, environmental depth), "
    "candid, unposed, natural moment, igbaddie, amateur photo, grainy film, realism, HD"
)

P5_EXTRA = ", golden hour, 35mm film, natural bokeh, soft natural lighting, detailed skin texture"
P6_EXTRA = ", music festival, outdoor afternoon, crowd in background, laughing, looking away, caught mid-motion"

POS_P5 = POS_P2 + P5_EXTRA
POS_P6 = POS_P2 + P6_EXTRA

NEG = (
    "score_1, score_2, score_3, score_4, text, nail polish, piercing, selfie, "
    "tanlines, big head, big face, ugly, chubby, fat, obese, overweight, "
    "bad anatomy, extra limbs, watermark, logo"
)

LORA_IGBADDIE   = r"Pony\character\igbaddie-PN.safetensors"
LORA_HOURGLASS  = r"Pony\anatomy\Hour_Glass_Body_By_Stable_Yogi_PONY0_V1.safetensors"

CHECKPOINTS = [
    ("C1_babes",    r".01_Best\babesByStableYogiPony_v60BF16.safetensors"),
    ("C2_pRealism", r".01_Best\ponyRealism_V23.safetensors"),
]

LORA_STACKS = [
    ("L0_none",      []),
    ("L1_igbaddie",  [(LORA_IGBADDIE, 0.8)]),
    ("L2_igb_hg",    [(LORA_IGBADDIE, 0.8), (LORA_HOURGLASS, 0.5)]),
]

PROMPTS = [
    ("P2", POS_P2),
    ("P5", POS_P5),
    ("P6", POS_P6),
]


def build_workflow(ckpt_path: str, lora_stack: list, pos_text: str, save_label: str) -> dict:
    wf = {
        "1": {"inputs": {"ckpt_name": ckpt_path}, "class_type": "CheckpointLoaderSimple"},
        "2": {"inputs": {"vae_name": VAE}, "class_type": "VAELoader"},
        "3": {"inputs": {"stop_at_clip_layer": -2, "clip": ["1", 1]},
              "class_type": "CLIPSetLastLayer"},
    }

    # Build LoRA chain. model_src/clip_src move forward as LoRAs attach.
    model_src = ["1", 0]
    clip_src = ["3", 0]
    next_id = 4
    for lora_path, weight in lora_stack:
        wf[str(next_id)] = {
            "inputs": {
                "lora_name": lora_path,
                "strength_model": weight,
                "strength_clip": weight,
                "model": model_src,
                "clip": clip_src,
            },
            "class_type": "LoraLoader",
        }
        model_src = [str(next_id), 0]
        clip_src = [str(next_id), 1]
        next_id += 1

    wf["10"] = {"inputs": {"text": pos_text, "clip": clip_src},
                "class_type": "CLIPTextEncode"}
    wf["11"] = {"inputs": {"text": NEG, "clip": clip_src},
                "class_type": "CLIPTextEncode"}
    wf["12"] = {"inputs": {"width": 832, "height": 1216, "batch_size": 1},
                "class_type": "EmptyLatentImage"}
    wf["13"] = {"inputs": {
        "seed": SEED, "control_after_generate": "fixed",
        "steps": 24, "cfg": 4.0, "sampler_name": "dpmpp_2m", "scheduler": "karras",
        "denoise": 1.0, "model": model_src, "positive": ["10", 0],
        "negative": ["11", 0], "latent_image": ["12", 0]
    }, "class_type": "KSampler"}
    wf["16"] = {"inputs": {"samples": ["13", 0], "vae": ["2", 0]},
                "class_type": "VAEDecode"}
    wf["17"] = {"inputs": {"filename_prefix": f"pony/mtx_{save_label}", "images": ["16", 0]},
                "class_type": "SaveImage"}
    return wf


def submit(wf: dict, label: str) -> None:
    payload = json.dumps({"prompt": wf}).encode("utf-8")
    req = urllib.request.Request(
        "http://127.0.0.1:8188/prompt", data=payload,
        headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req) as r:
            pid = json.loads(r.read()).get("prompt_id", "?")
            print(f"  {label}: {pid}")
    except urllib.error.HTTPError as e:
        print(f"  {label} ERROR: {e.read().decode()[:300]}")


count = 0
for c_label, ckpt in CHECKPOINTS:
    for l_label, stack in LORA_STACKS:
        for p_label, pos in PROMPTS:
            save_label = f"{c_label}_{l_label}_{p_label}"
            wf = build_workflow(ckpt, stack, pos, save_label)
            submit(wf, save_label)
            count += 1

print(f"\nQueued {count} runs.")
