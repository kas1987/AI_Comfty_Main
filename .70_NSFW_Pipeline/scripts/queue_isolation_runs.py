import json
import urllib.request
import copy

CHECKPOINT = r".01_Best\CyberRealisticPony_V16.0_FP16.safetensors"
VAE = r"SDXL\sdxl_vae.safetensors"
POSITIVE = (
    "score_9, score_8_up, score_7_up, score_6_up, "
    "(pretty college girl:1.4), (19yo:1.3, blonde hair:1.5, short:1.3, skinny:1.4, "
    "fit, large beautiful breasts, pointy breasts), festival outfit, bikini, changing clothes, "
    "(long shot:1.6, wide shot:1.5), (foreground blur, shallow depth of field, "
    "background separation:1.4, environmental depth), "
    "candid, unposed, natural moment, igbaddie, amateur photo, grainy film, realism, HD"
)
NEGATIVE = (
    "score_1, score_2, score_3, score_4, text, nail polish, piercing, selfie, "
    "tanlines, big head, big face, ugly, chubby, fat, obese, overweight, "
    "bad anatomy, extra limbs, watermark, logo"
)

BASE = {
    "1":  {"inputs": {"ckpt_name": CHECKPOINT}, "class_type": "CheckpointLoaderSimple"},
    "2":  {"inputs": {"vae_name": VAE}, "class_type": "VAELoader"},
    "3":  {"inputs": {"stop_at_clip_layer": -2, "clip": ["1", 1]}, "class_type": "CLIPSetLastLayer"},
    "10": {"inputs": {"text": POSITIVE, "clip": ["3", 0]}, "class_type": "CLIPTextEncode"},
    "11": {"inputs": {"text": NEGATIVE,  "clip": ["3", 0]}, "class_type": "CLIPTextEncode"},
    "12": {"inputs": {"width": 832, "height": 1216, "batch_size": 1}, "class_type": "EmptyLatentImage"},
    "13": {"inputs": {
        "seed": 1433248372, "control_after_generate": "fixed",
        "steps": 24, "cfg": 4.0, "sampler_name": "dpmpp_2m", "scheduler": "karras",
        "denoise": 1.0, "model": ["1", 0], "positive": ["10", 0],
        "negative": ["11", 0], "latent_image": ["12", 0]
    }, "class_type": "KSampler"},
    "16": {"inputs": {"samples": ["13", 0], "vae": ["2", 0]}, "class_type": "VAEDecode"},
    "17": {"inputs": {"filename_prefix": "pony/iso_baseline", "images": ["16", 0]}, "class_type": "SaveImage"},
}

LORAS = [
    ("slot1_hourglass",   r"Pony\anatomy\Hour_Glass_Body_By_Stable_Yogi_PONY0_V1.safetensors", 0.6),
    ("slot2_largebreasts",r"Pony\anatomy\LargeBreasts_By_Stable_Yogi_PD_V1.safetensors",       0.8),
    ("slot3_igbaddie",    r"Pony\character\igbaddie-PN.safetensors",                           0.85),
    ("slot4_skin",        r"Pony\skin\Super_Skin_Detailer_By_Stable_Yogi_PD0_V1.safetensors",  0.6),
    ("slot5_realphotog",  r"Pony\realism\Realistic_Photography_for_Pony_DIffusion.safetensors", 0.7),
    ("slot6_realism",     r"Pony\realism\Realism_Lora_By_Stable_Yogi_Pony_V2.safetensors",    0.55),
]


def submit(wf, label):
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


# Baseline - no LoRA, model connects straight from checkpoint
submit(copy.deepcopy(BASE), "baseline (no LoRA)")

# One LoRA per run
for name, lora_path, weight in LORAS:
    wf = copy.deepcopy(BASE)
    wf["4"] = {
        "inputs": {
            "lora_name": lora_path,
            "strength_model": weight,
            "strength_clip": weight,
            "model": ["1", 0],
            "clip": ["3", 0],
        },
        "class_type": "LoraLoader",
    }
    wf["10"]["inputs"]["clip"] = ["4", 1]
    wf["11"]["inputs"]["clip"] = ["4", 1]
    wf["13"]["inputs"]["model"] = ["4", 0]
    wf["17"]["inputs"]["filename_prefix"] = f"pony/iso_{name}"
    submit(wf, name)
