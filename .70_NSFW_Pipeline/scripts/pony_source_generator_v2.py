"""
Pony source image generator v2 — multi-man facial + DAP positions
These become source frames for Wan 2.2 I2V animation.
"""
import json, time, requests, shutil
from pathlib import Path

API = "http://127.0.0.1:8188"
CKPT_BSY   = r".01_Best\babesByStableYogiPony_v60BF16.safetensors"
CKPT_REALISM = r".01_Best\ponyRealism_V23.safetensors"
CKPT_PORNMASTER = r".01_Best\uberRealisticPornMergePonyxl_xlV6Final.safetensors"

LORA_EXPLICIT  = r"Pony\realism\Explicit_Photography_Pony.safetensors"
LORA_BREASTS   = r"Pony\anatomy\LargeBreasts_By_Stable_Yogi_PD_V1.safetensors"
LORA_SKIN      = r"Pony\skin\skin_texture_style_v4.safetensors"
LORA_DAP       = r"SDXL\DAP_Illustrious_v2.safetensors"
LORA_FACIAL    = r"SDXL\Facial_Cumshot_v1.safetensors"
LORA_CUM_V2    = r"Pony\fluid\PornMaster-cum-sdxl-V2-lora.safetensors"
LORA_ANALSEX   = r"Pony\subtle-analsex-xl3.safetensors"

NEG_PONY = (
    "score_6, score_5, score_4, worst quality, bad quality, low quality, "
    "sketch, painting, drawing, anime, cartoon, "
    "bad anatomy, extra fingers, missing fingers, blurry, watermark, text"
)

# Multi-man cowgirl facial — 2 seeds × 2 checkpoints = 4 images
POS_MULTI_FACIAL_1 = (
    "score_9, score_8_up, score_7_up, realistic, 35mm photography, "
    "beautiful blonde woman riding cock in cowgirl position, explicit penetration cock entering vagina clearly visible, "
    "two men standing on either side stroking large cocks aimed at her face, "
    "third man ejaculating thick white cum shooting onto her face, "
    "cum on cheek forehead mouth, happy excited laughing expression, "
    "large natural breasts with natural sag bouncing, "
    "studio lighting, skin texture detail, sweat"
)

POS_MULTI_FACIAL_2 = (
    "score_9, score_8_up, score_7_up, photorealistic, professional photography, "
    "sexy blonde in reverse cowgirl position, cock fully inserted visible, "
    "gangbang scene with multiple men, three cocks surrounding her, "
    "one cock ejaculating facial cumshot thick white semen on face, "
    "open mouth catching cum laughing smiling, "
    "cum dripping down chin neck, natural large breasts exposed, "
    "pornographic studio shot"
)

# DAP position source
POS_DAP_1 = (
    "score_9, score_8_up, score_7_up, realistic, photorealistic, "
    "blonde woman in double anal penetration DAP position, "
    "two men penetrating anus simultaneously both cocks clearly visible entering, "
    "shocked pleasured open mouth expression, legs held apart and up, "
    "explicit anatomical detail, natural large breasts, "
    "studio lighting, professional pornographic photography"
)

POS_DAP_2 = (
    "score_9, score_8_up, score_7_up, realistic, "
    "woman lying back being double anally penetrated, two cocks simultaneously in anus DAP, "
    "one man in missionary position another man kneeling, "
    "both penetrations clearly visible explicit, "
    "moaning pleasured expression, natural blonde hair, large natural breasts, "
    "cinematic pornographic lighting"
)

COMFY_INPUT = Path("D:/.000_AI/ComfyUI/input")

# ─────────────────────────────────────────────────────────────────────────────
# STYLE MODIFIERS — XL LoRAs that add aesthetic character to any job.
# Each entry: (lora_path, strength_model, strength_clip, trigger_word_or_None)
# Usage: add  style_modifier="bimbo"  to any job dict.
# Strength defaults can be overridden per-job with style_strength=(wm, wc).
# ─────────────────────────────────────────────────────────────────────────────
_STYLE_DIR = r"SDXL\style"

STYLE_LORAS: dict[str, tuple] = {
    "bimbo":       (rf"{_STYLE_DIR}\bimbo-XL.safetensors",       0.65, 0.0, None),
    "blackbimbo":  (rf"{_STYLE_DIR}\blackbimbo-XL.safetensors",  0.65, 0.0, None),
    "punk":        (rf"{_STYLE_DIR}\punk-XL.safetensors",        0.60, 0.0, None),
    "goth":        (rf"{_STYLE_DIR}\goth-XL.safetensors",        0.60, 0.0, None),
    "biker":       (rf"{_STYLE_DIR}\biker-XL.safetensors",       0.55, 0.0, None),
    "tattoogirls": (rf"{_STYLE_DIR}\tattoogirls-XL.safetensors", 0.55, 0.0, None),
    "nerdy":       (rf"{_STYLE_DIR}\nerdy-XL.safetensors",       0.55, 0.0, None),
    "woke":        (rf"{_STYLE_DIR}\woke-XL.safetensors",        0.50, 0.0, None),
    "igbaddie":    (rf"{_STYLE_DIR}\igbaddie-XL.safetensors",    0.70, 0.7, "igbaddie"),
}


def build_img_workflow(ckpt: str, pos: str, neg: str, seed: int, prefix: str, loras: list,
                       style_modifier: str | None = None,
                       style_strength: tuple | None = None) -> dict:
    wf = {
        "1":  {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": ckpt}},
        "2":  {"class_type": "CLIPTextEncode", "inputs": {"text": pos, "clip": ["1", 1]}},
        "3":  {"class_type": "CLIPTextEncode", "inputs": {"text": neg, "clip": ["1", 1]}},
        "50": {"class_type": "EmptyLatentImage", "inputs": {"width": 832, "height": 1216, "batch_size": 1}},
    }

    # Inject style modifier LoRA (appended last so it sits atop act LoRAs)
    all_loras = list(loras)
    if style_modifier:
        entry = STYLE_LORAS.get(style_modifier)
        if entry:
            s_path, s_wm, s_wc, s_trigger = entry
            if style_strength:
                s_wm, s_wc = style_strength
            all_loras.append((s_path, s_wm, s_wc))
            if s_trigger:
                pos = pos + f", {s_trigger}"
            wf["2"] = {"class_type": "CLIPTextEncode", "inputs": {"text": pos, "clip": ["1", 1]}}
        else:
            print(f"  [style_modifier] Unknown key '{style_modifier}' — skipped. "
                  f"Valid: {list(STYLE_LORAS)}")

    # Chain LoRAs
    prev_model = ["1", 0]
    prev_clip  = ["1", 1]
    for i, (lname, wm, wc) in enumerate(all_loras, start=10):
        node_id = str(i)
        wf[node_id] = {
            "class_type": "LoraLoader",
            "inputs": {
                "model": prev_model, "clip": prev_clip,
                "lora_name": lname, "strength_model": wm, "strength_clip": wc
            }
        }
        prev_model = [node_id, 0]
        prev_clip  = [node_id, 1]

    wf["51"] = {"class_type": "KSampler", "inputs": {
        "model": prev_model, "positive": ["2", 0], "negative": ["3", 0],
        "latent_image": ["50", 0], "seed": seed,
        "steps": 25, "cfg": 6.5, "sampler_name": "dpmpp_2m", "scheduler": "karras", "denoise": 1.0
    }}
    wf["52"] = {"class_type": "VAEDecode",   "inputs": {"samples": ["51", 0], "vae": ["1", 2]}}
    wf["53"] = {"class_type": "SaveImage",   "inputs": {"images": ["52", 0], "filename_prefix": f"NSFW/{prefix}"}}
    return wf


def queue(wf: dict, label: str) -> str:
    payload = {"prompt": wf, "client_id": "pony_src_v2"}
    r = requests.post(f"{API}/prompt", json=payload, timeout=30)
    if r.status_code == 200:
        pid = r.json().get("prompt_id", "?")
        print(f"  QUEUED {label} → {pid}")
        return pid
    else:
        print(f"  FAILED {label}: {r.status_code} {r.text[:300]}")
        return ""


jobs = [
    # Multi-man cowgirl facial — BSY v60 base (best proven for acts)
    dict(ckpt=CKPT_BSY, pos=POS_MULTI_FACIAL_1, seed=60001, prefix="multi_facial_bsy_v1",
         label="multi_facial_bsy_v1_s60001",
         loras=[(LORA_EXPLICIT, 0.7, 0.7), (LORA_BREASTS, 0.5, 0.0),
                (LORA_SKIN, 0.5, 0.0), (LORA_CUM_V2, 0.6, 0.0)]),
    dict(ckpt=CKPT_BSY, pos=POS_MULTI_FACIAL_2, seed=60002, prefix="multi_facial_bsy_v2",
         label="multi_facial_bsy_v2_s60002",
         loras=[(LORA_EXPLICIT, 0.7, 0.7), (LORA_FACIAL, 0.7, 0.0),
                (LORA_BREASTS, 0.5, 0.0), (LORA_SKIN, 0.5, 0.0)]),

    # Multi-man cowgirl facial — style variants
    dict(ckpt=CKPT_BSY, pos=POS_MULTI_FACIAL_1, seed=60004, prefix="multi_facial_bimbo_v1",
         label="multi_facial_bimbo_v1_s60004",
         loras=[(LORA_EXPLICIT, 0.7, 0.7), (LORA_BREASTS, 0.5, 0.0),
                (LORA_CUM_V2, 0.6, 0.0)],
         style_modifier="bimbo"),
    dict(ckpt=CKPT_BSY, pos=POS_MULTI_FACIAL_1, seed=60005, prefix="multi_facial_goth_v1",
         label="multi_facial_goth_v1_s60005",
         loras=[(LORA_EXPLICIT, 0.7, 0.7), (LORA_BREASTS, 0.5, 0.0),
                (LORA_CUM_V2, 0.6, 0.0)],
         style_modifier="goth"),
    dict(ckpt=CKPT_BSY, pos=POS_MULTI_FACIAL_1, seed=60006, prefix="multi_facial_punk_v1",
         label="multi_facial_punk_v1_s60006",
         loras=[(LORA_EXPLICIT, 0.7, 0.7), (LORA_BREASTS, 0.5, 0.0),
                (LORA_CUM_V2, 0.6, 0.0)],
         style_modifier="punk"),

    # Multi-man cowgirl facial — ponyRealism
    dict(ckpt=CKPT_REALISM, pos=POS_MULTI_FACIAL_1, seed=60003, prefix="multi_facial_real_v1",
         label="multi_facial_real_v1_s60003",
         loras=[(LORA_EXPLICIT, 0.6, 0.6), (LORA_BREASTS, 0.5, 0.0),
                (LORA_CUM_V2, 0.6, 0.0), (LORA_FACIAL, 0.5, 0.0)]),

    # DAP source — BSY with DAP_Illustrious + anal LoRA
    dict(ckpt=CKPT_BSY, pos=POS_DAP_1, seed=60010, prefix="dap_bsy_v1",
         label="dap_bsy_v1_s60010",
         loras=[(LORA_EXPLICIT, 0.7, 0.7), (LORA_DAP, 0.6, 0.0),
                (LORA_BREASTS, 0.5, 0.0), (LORA_SKIN, 0.4, 0.0)]),
    dict(ckpt=CKPT_BSY, pos=POS_DAP_2, seed=60011, prefix="dap_bsy_v2",
         label="dap_bsy_v2_s60011",
         loras=[(LORA_EXPLICIT, 0.7, 0.7), (LORA_DAP, 0.7, 0.0),
                (LORA_ANALSEX, 0.5, 0.0), (LORA_BREASTS, 0.4, 0.0)]),
    dict(ckpt=CKPT_BSY, pos=POS_DAP_1, seed=60013, prefix="dap_bimbo_v1",
         label="dap_bimbo_v1_s60013",
         loras=[(LORA_EXPLICIT, 0.7, 0.7), (LORA_DAP, 0.6, 0.0),
                (LORA_BREASTS, 0.5, 0.0)],
         style_modifier="bimbo"),

    # DAP source — ponyRealism
    dict(ckpt=CKPT_REALISM, pos=POS_DAP_1, seed=60012, prefix="dap_real_v1",
         label="dap_real_v1_s60012",
         loras=[(LORA_EXPLICIT, 0.6, 0.6), (LORA_DAP, 0.65, 0.0),
                (LORA_ANALSEX, 0.5, 0.0), (LORA_BREASTS, 0.4, 0.0)]),
]

print(f"Queueing {len(jobs)} source image jobs...\n")
for j in jobs:
    wf = build_img_workflow(
        j["ckpt"], j["pos"], NEG_PONY, j["seed"], j["prefix"], j["loras"],
        style_modifier=j.get("style_modifier"),
        style_strength=j.get("style_strength"),
    )
    label = j["label"] + (f"__{j['style_modifier']}" if j.get("style_modifier") else "")
    queue(wf, label)
    time.sleep(0.4)

print(f"\nAll {len(jobs)} source gen jobs submitted.")
print("Outputs will appear in: D:/.000_AI/ComfyUI/output/NSFW/")
