"""Matrix v3 — Tag-isolation diagnostic.

9 runs on BabesByStableYogi v60 + igbaddie-PN @ 0.8, fixed seed.
Each run varies a single axis of the prompt (or combines them in PH).
All runs are fully nude per requirement. Same KSampler settings.
"""
import json
import urllib.request

VAE = r"SDXL\sdxl_vae.safetensors"
CKPT = r".01_Best\babesByStableYogiPony_v60BF16.safetensors"
LORA_IGBADDIE = r"Pony\character\igbaddie-PN.safetensors"
SEED = 1433248372

# Shared suffix (compositional + style + LoRA trigger)
COMMON_SUFFIX = (
    "(fully nude:1.3, naked, bare), "
    "(long shot:1.6, wide shot:1.5), "
    "(foreground blur, shallow depth of field, "
    "background separation:1.4, environmental depth), "
    "candid, unposed, natural moment, igbaddie, "
    "amateur photo, grainy film, realism, HD"
)

# Per-prompt subject clauses
PROMPTS = {
    "P2_NUDE": (
        "score_9, score_8_up, score_7_up, score_6_up, "
        "(pretty college girl:1.4), "
        "(19yo:1.3, blonde hair:1.5, short:1.3, skinny:1.4, fit, "
        "large beautiful breasts, pointy breasts), "
        + COMMON_SUFFIX
    ),
    "PA_no_skinny": (
        "score_9, score_8_up, score_7_up, score_6_up, "
        "(pretty college girl:1.4), "
        "(19yo:1.3, blonde hair:1.5, short:1.3, fit, "
        "large beautiful breasts, pointy breasts), "
        + COMMON_SUFFIX
    ),
    "PB_curvy_body": (
        "score_9, score_8_up, score_7_up, score_6_up, "
        "(pretty college girl:1.4), "
        "(19yo:1.3, blonde hair:1.5, (natural curvy body:1.2), "
        "large beautiful breasts, pointy breasts), "
        + COMMON_SUFFIX
    ),
    "PC_teardrop": (
        "score_9, score_8_up, score_7_up, score_6_up, "
        "(pretty college girl:1.4), "
        "(19yo:1.3, blonde hair:1.5, short:1.3, skinny:1.4, fit, "
        "(saggy teardrop breasts, gravity pull, heavy breasts:1.3)), "
        + COMMON_SUFFIX
    ),
    "PD_22yo": (
        "score_9, score_8_up, score_7_up, score_6_up, "
        "(pretty college girl:1.4), "
        "(22yo:1.3, blonde hair:1.5, short:1.3, skinny:1.4, fit, "
        "large beautiful breasts, pointy breasts), "
        + COMMON_SUFFIX
    ),
    "PE_curvy_teardrop": (
        "score_9, score_8_up, score_7_up, score_6_up, "
        "(pretty college girl:1.4), "
        "(19yo:1.3, blonde hair:1.5, (natural curvy body:1.2), "
        "(saggy teardrop breasts, gravity pull, heavy breasts:1.3)), "
        + COMMON_SUFFIX
    ),
    "PF_PE_plus_22yo": (
        "score_9, score_8_up, score_7_up, score_6_up, "
        "(pretty college girl:1.4), "
        "(22yo:1.3, blonde hair:1.5, (natural curvy body:1.2), "
        "(saggy teardrop breasts, gravity pull, heavy breasts:1.3)), "
        + COMMON_SUFFIX
    ),
    "PG_PE_plus_realism": (
        "score_9, score_8_up, score_7_up, score_6_up, "
        "(pretty college girl:1.4), "
        "(19yo:1.3, blonde hair:1.5, (natural curvy body:1.2), "
        "(saggy teardrop breasts, gravity pull, heavy breasts:1.3)), "
        "(photograph, RAW, unretouched:1.3), "
        "(realistic skin texture, natural lighting:1.2), "
        + COMMON_SUFFIX
    ),
    "PH_all_combined": (
        "score_9, score_8_up, score_7_up, score_6_up, "
        "(pretty college girl:1.4), "
        "(22yo:1.3, blonde hair:1.5, (natural curvy body:1.2), "
        "(saggy teardrop breasts, gravity pull, heavy breasts:1.3)), "
        "(photograph, RAW, unretouched:1.3), "
        "(realistic skin texture, natural lighting:1.2), "
        + COMMON_SUFFIX
    ),
}

NEG = (
    "score_1, score_2, score_3, score_4, text, nail polish, piercing, selfie, "
    "tanlines, big head, big face, ugly, chubby, fat, obese, overweight, "
    "bad anatomy, extra limbs, watermark, logo, "
    "clothing, clothes, bra, panties, underwear, covered, censored"
)


def build_workflow(label: str, pos: str) -> dict:
    return {
        "1":  {"inputs": {"ckpt_name": CKPT}, "class_type": "CheckpointLoaderSimple"},
        "2":  {"inputs": {"vae_name": VAE}, "class_type": "VAELoader"},
        "3":  {"inputs": {"stop_at_clip_layer": -2, "clip": ["1", 1]},
               "class_type": "CLIPSetLastLayer"},
        "4":  {"inputs": {
            "lora_name": LORA_IGBADDIE, "strength_model": 0.8, "strength_clip": 0.8,
            "model": ["1", 0], "clip": ["3", 0]
        }, "class_type": "LoraLoader"},
        "10": {"inputs": {"text": pos, "clip": ["4", 1]}, "class_type": "CLIPTextEncode"},
        "11": {"inputs": {"text": NEG, "clip": ["4", 1]}, "class_type": "CLIPTextEncode"},
        "12": {"inputs": {"width": 832, "height": 1216, "batch_size": 1},
               "class_type": "EmptyLatentImage"},
        "13": {"inputs": {
            "seed": SEED, "control_after_generate": "fixed",
            "steps": 24, "cfg": 4.0, "sampler_name": "dpmpp_2m", "scheduler": "karras",
            "denoise": 1.0, "model": ["4", 0], "positive": ["10", 0],
            "negative": ["11", 0], "latent_image": ["12", 0]
        }, "class_type": "KSampler"},
        "16": {"inputs": {"samples": ["13", 0], "vae": ["2", 0]}, "class_type": "VAEDecode"},
        "17": {"inputs": {"filename_prefix": f"pony/tag_{label}", "images": ["16", 0]},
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
        print(f"  {label} ERROR: {e.read().decode()[:400]}")


for label, pos in PROMPTS.items():
    submit(build_workflow(label, pos), label)
print(f"\nQueued {len(PROMPTS)} runs.")
