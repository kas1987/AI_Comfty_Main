"""Queue baseline (no LoRA) runs across every checkpoint in .01_Best + RealVisXL.

SDXL checkpoints: CLIP skip 1, CFG 6.5, clean prompt (no Pony score tags).
Pony checkpoints: CLIP skip 2, CFG 4.0, Pony score tags, no 'igbaddie' trigger (no LoRA present).
All runs: seed 1433248372 fixed, 832x1216, 24 steps, DPM++ 2M Karras, no hires.
"""
import json
import urllib.request
import copy

VAE = r"SDXL\sdxl_vae.safetensors"
SEED = 1433248372

# Negative is universal enough to share across arches
NEG = (
    "text, nail polish, piercing, selfie, tanlines, big head, big face, "
    "ugly, chubby, fat, obese, overweight, bad anatomy, extra limbs, watermark, logo"
)
NEG_PONY = "score_1, score_2, score_3, score_4, " + NEG

POS_PONY_CLEAN = (
    "score_9, score_8_up, score_7_up, score_6_up, "
    "(pretty college girl:1.4), (19yo:1.3, blonde hair:1.5, short:1.3, skinny:1.4, "
    "fit, large beautiful breasts, pointy breasts), festival outfit, bikini, changing clothes, "
    "(long shot:1.6, wide shot:1.5), (foreground blur, shallow depth of field, "
    "background separation:1.4, environmental depth), "
    "candid, unposed, natural moment, amateur photo, grainy film, realism, HD"
)

POS_SDXL = (
    "(RAW photo:1.2), (pretty college girl:1.3), "
    "(19yo, blonde hair, skinny, fit, large beautiful breasts), "
    "festival outfit, bikini, changing clothes, "
    "(long shot, wide shot:1.3), "
    "(foreground blur, shallow depth of field:1.3), "
    "candid, unposed, amateur photo, film grain, photorealistic, HD"
)

CHECKPOINTS = [
    # Pony variants (CLIP skip 2, CFG 4.0)
    ("pony", "cyberrealisticpony_v160", r".01_Best\CyberRealisticPony_V16.0_FP16.safetensors"),
    ("pony", "babesbystableyogi_v60",   r".01_Best\babesByStableYogiPony_v60BF16.safetensors"),
    ("pony", "ponyrealism_v23",         r".01_Best\ponyRealism_V23.safetensors"),
    ("pony", "pornmasterpro_v1",        r".01_Best\pornmasterProPony_realismV1.safetensors"),
    ("pony", "uberrealpm_v6final",      r".01_Best\uberRealisticPornMergePonyxl_xlV6Final.safetensors"),
    # SDXL variants (CLIP skip 1, CFG 6.5)
    ("sdxl", "cyberrealisticxl_v90",    r".01_Best\cyberrealisticXL_v90.safetensors"),
    ("sdxl", "ultrarealistic_bsy_v2",   r".01_Best\Ultra_Realistic_BSY_XL_V2_Patreon_Pro_Fp16_C45.safetensors"),
    ("sdxl", "realvisxl_v50",           r"SDXL\realvisxlV50_v50Bakedvae.safetensors"),
]


def build_workflow(arch: str, ckpt_path: str, label: str) -> dict:
    is_pony = arch == "pony"
    pos = POS_PONY_CLEAN if is_pony else POS_SDXL
    neg = NEG_PONY if is_pony else NEG
    clip_skip = -2 if is_pony else -1
    cfg = 4.0 if is_pony else 6.5

    return {
        "1": {"inputs": {"ckpt_name": ckpt_path}, "class_type": "CheckpointLoaderSimple"},
        "2": {"inputs": {"vae_name": VAE}, "class_type": "VAELoader"},
        "3": {"inputs": {"stop_at_clip_layer": clip_skip, "clip": ["1", 1]},
              "class_type": "CLIPSetLastLayer"},
        "10": {"inputs": {"text": pos, "clip": ["3", 0]}, "class_type": "CLIPTextEncode"},
        "11": {"inputs": {"text": neg, "clip": ["3", 0]}, "class_type": "CLIPTextEncode"},
        "12": {"inputs": {"width": 832, "height": 1216, "batch_size": 1},
               "class_type": "EmptyLatentImage"},
        "13": {"inputs": {
            "seed": SEED, "control_after_generate": "fixed",
            "steps": 24, "cfg": cfg, "sampler_name": "dpmpp_2m", "scheduler": "karras",
            "denoise": 1.0, "model": ["1", 0], "positive": ["10", 0],
            "negative": ["11", 0], "latent_image": ["12", 0]
        }, "class_type": "KSampler"},
        "16": {"inputs": {"samples": ["13", 0], "vae": ["2", 0]}, "class_type": "VAEDecode"},
        "17": {"inputs": {"filename_prefix": f"pony/ckpt_{arch}_{label}", "images": ["16", 0]},
               "class_type": "SaveImage"},
    }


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


for arch, label, path in CHECKPOINTS:
    submit(build_workflow(arch, path, label), f"{arch}/{label}")
