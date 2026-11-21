"""
Enhanced motion batch — Wan 2.2 Q6K Enhanced NSFW
Fix: ModelSamplingSD3 applied AFTER LoRAs (not before)
Targets: cowgirl facial w/ enhanced movement + excitement
"""
import json, random, time, requests

API = "http://127.0.0.1:8188"

LORA_COWGIRL_H = "Wan2.2\\I2V\\side-riding-cowgirl-wan22-HIGH.safetensors"
LORA_COWGIRL_L = "Wan2.2\\I2V\\side-riding-cowgirl-wan22-LOW.safetensors"
LORA_BOUNCE    = "Wan2.2\\I2V\\SingularUnity_Bounce_v2-Wan14B.safetensors"
LORA_MOTION    = "Wan2.2\\I2V\\SingularUnity_MotionCraft_v2.safetensors"

UNET_H = "wan22EnhancedNSFW_nolightningSVICf-Q6K-H.gguf"
UNET_L = "wan22EnhancedNSFW_nolightningSVICf-Q6K-L.gguf"
VAE    = "wan_2.1_vae.safetensors"
CLIP   = "umt5_xxl_fp8_e4m3fn_scaled.safetensors"

# Enhanced motion positive — temporal markers + camera verbs
POS_COWGIRL_FACIAL = (
    "score_9, score_8_up, realistic, photorealistic, cinematic, "
    "sexy blonde woman riding cock in cowgirl position, vigorous fast rhythmic bouncing motion, "
    "thighs pumping rapidly up and down with each deep thrust, large natural breasts bouncing heavily, "
    "excited moaning open mouth expression, sweat on skin, body rocking energetically, "
    "two men standing beside her stroking cocks aimed at her face, "
    "chest-centered framing secondary tissue motion realistic soft-body physics, "
    "at 0 seconds energetic hard fast riding cock deep penetration, "
    "at 1 second camera tracks upward from bouncing hips to excited face, "
    "at 3 seconds close-up on face as cum shoots onto cheeks forehead mouth laughing smiling, "
    "zoom in slowly to face showing thick white cum dripping down chin, "
    "pornshoot studio lighting professional cinematography"
)

POS_COWGIRL_FACIAL_V2 = (
    "score_9, score_8_up, realistic, photorealistic, "
    "beautiful blonde riding cock reverse cowgirl hard and fast, "
    "vigorous pumping motion ass slapping against thighs, natural breast bounce with momentum, "
    "laughing enjoying herself making eye contact with camera, "
    "two men aiming cum at her face, facial cumshot imminent, "
    "tracking shot from waist upward at 0 seconds, "
    "at 2 seconds face filling frame showing excitement anticipation, "
    "at 4 seconds thick cum splashing on face smiling laughing, "
    "high energy sexual motion throughout, no static poses, "
    "studio pornographic lighting"
)

NEG = (
    "(plastic skin, waxy skin, silicon skin:1.3), (poreless skin, airbrushed skin:1.3), "
    "(flawless skin:1.2), (unnatural skin tone:1.2), "
    "morphing, warping, face deformation, flickering, slow motion, static pose, "
    "jittery movement, temporal inconsistency, bad anatomy, low quality, "
    "blurry, cartoon, anime, painting, drawing"
)


def build_workflow_act_loras(source_img: str, prefix: str, seed: int, pos: str) -> dict:
    """
    Fixed ordering: UnetLoader → LoraLoaders → ModelSamplingSD3
    H chain: nodes 6,30,31,32,7  → KSamplerAdvanced 51
    L chain: nodes 20,40,41,42,21 → KSamplerAdvanced 52
    """
    wf = {
        "1":  {"class_type": "CLIPLoader",       "inputs": {"clip_name": CLIP, "type": "wan", "device": "default"}},
        "2":  {"class_type": "CLIPTextEncode",   "inputs": {"text": pos, "clip": ["1", 0]}},
        "3":  {"class_type": "CLIPTextEncode",   "inputs": {"text": NEG, "clip": ["1", 0]}},
        "4":  {"class_type": "VAELoader",         "inputs": {"vae_name": VAE}},
        "5":  {"class_type": "LoadImage",         "inputs": {"image": source_img}},

        # H branch — LoRAs first, then ModelSamplingSD3
        "6":  {"class_type": "UnetLoaderGGUF",   "inputs": {"unet_name": UNET_H}},
        "30": {"class_type": "LoraLoader",        "inputs": {"model": ["6",0],  "clip": ["1",0], "lora_name": LORA_COWGIRL_H, "strength_model": 0.65, "strength_clip": 0.0}},
        "31": {"class_type": "LoraLoader",        "inputs": {"model": ["30",0], "clip": ["1",0], "lora_name": LORA_BOUNCE,    "strength_model": 0.50, "strength_clip": 0.0}},
        "32": {"class_type": "LoraLoader",        "inputs": {"model": ["31",0], "clip": ["1",0], "lora_name": LORA_MOTION,    "strength_model": 0.45, "strength_clip": 0.0}},
        "7":  {"class_type": "ModelSamplingSD3",  "inputs": {"model": ["32",0], "shift": 8.0}},

        # L branch — LoRAs first, then ModelSamplingSD3
        "20": {"class_type": "UnetLoaderGGUF",   "inputs": {"unet_name": UNET_L}},
        "40": {"class_type": "LoraLoader",        "inputs": {"model": ["20",0],  "clip": ["1",0], "lora_name": LORA_COWGIRL_L, "strength_model": 0.65, "strength_clip": 0.0}},
        "41": {"class_type": "LoraLoader",        "inputs": {"model": ["40",0],  "clip": ["1",0], "lora_name": LORA_BOUNCE,    "strength_model": 0.50, "strength_clip": 0.0}},
        "42": {"class_type": "LoraLoader",        "inputs": {"model": ["41",0],  "clip": ["1",0], "lora_name": LORA_MOTION,    "strength_model": 0.45, "strength_clip": 0.0}},
        "21": {"class_type": "ModelSamplingSD3",  "inputs": {"model": ["42",0], "shift": 8.0}},

        "50": {"class_type": "WanImageToVideo",   "inputs": {
            "positive": ["2",0], "negative": ["3",0], "vae": ["4",0],
            "width": 512, "height": 768, "length": 81, "batch_size": 1,
            "start_image": ["5",0]
        }},
        "51": {"class_type": "KSamplerAdvanced",  "inputs": {
            "model": ["7",0], "add_noise": "enable",  "noise_seed": seed,
            "steps": 4, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple",
            "positive": ["50",0], "negative": ["50",1], "latent_image": ["50",2],
            "start_at_step": 0, "end_at_step": 2, "return_with_leftover_noise": "enable"
        }},
        "52": {"class_type": "KSamplerAdvanced",  "inputs": {
            "model": ["21",0], "add_noise": "disable", "noise_seed": seed,
            "steps": 4, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple",
            "positive": ["50",0], "negative": ["50",1], "latent_image": ["51",0],
            "start_at_step": 2, "end_at_step": 4, "return_with_leftover_noise": "disable"
        }},
        "53": {"class_type": "VAEDecode",          "inputs": {"samples": ["52",0], "vae": ["4",0]}},
        "54": {"class_type": "VHS_VideoCombine",   "inputs": {
            "images": ["53",0], "frame_rate": 24, "loop_count": 0,
            "filename_prefix": f"NSFW/{prefix}",
            "format": "video/h264-mp4", "pingpong": False, "save_output": True
        }},
    }
    return wf


def build_workflow_clean(source_img: str, prefix: str, seed: int, pos: str) -> dict:
    """No LoRAs — clean Q6K with acts merged, strong motion prompt."""
    wf = {
        "1":  {"class_type": "CLIPLoader",       "inputs": {"clip_name": CLIP, "type": "wan", "device": "default"}},
        "2":  {"class_type": "CLIPTextEncode",   "inputs": {"text": pos, "clip": ["1", 0]}},
        "3":  {"class_type": "CLIPTextEncode",   "inputs": {"text": NEG, "clip": ["1", 0]}},
        "4":  {"class_type": "VAELoader",         "inputs": {"vae_name": VAE}},
        "5":  {"class_type": "LoadImage",         "inputs": {"image": source_img}},

        "6":  {"class_type": "UnetLoaderGGUF",   "inputs": {"unet_name": UNET_H}},
        "7":  {"class_type": "ModelSamplingSD3",  "inputs": {"model": ["6",0], "shift": 8.0}},

        "20": {"class_type": "UnetLoaderGGUF",   "inputs": {"unet_name": UNET_L}},
        "21": {"class_type": "ModelSamplingSD3",  "inputs": {"model": ["20",0], "shift": 8.0}},

        "50": {"class_type": "WanImageToVideo",   "inputs": {
            "positive": ["2",0], "negative": ["3",0], "vae": ["4",0],
            "width": 512, "height": 768, "length": 81, "batch_size": 1,
            "start_image": ["5",0]
        }},
        "51": {"class_type": "KSamplerAdvanced",  "inputs": {
            "model": ["7",0], "add_noise": "enable",  "noise_seed": seed,
            "steps": 4, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple",
            "positive": ["50",0], "negative": ["50",1], "latent_image": ["50",2],
            "start_at_step": 0, "end_at_step": 2, "return_with_leftover_noise": "enable"
        }},
        "52": {"class_type": "KSamplerAdvanced",  "inputs": {
            "model": ["21",0], "add_noise": "disable", "noise_seed": seed,
            "steps": 4, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple",
            "positive": ["50",0], "negative": ["50",1], "latent_image": ["51",0],
            "start_at_step": 2, "end_at_step": 4, "return_with_leftover_noise": "disable"
        }},
        "53": {"class_type": "VAEDecode",          "inputs": {"samples": ["52",0], "vae": ["4",0]}},
        "54": {"class_type": "VHS_VideoCombine",   "inputs": {
            "images": ["53",0], "frame_rate": 24, "loop_count": 0,
            "filename_prefix": f"NSFW/{prefix}",
            "format": "video/h264-mp4", "pingpong": False, "save_output": True
        }},
    }
    return wf


def queue(wf: dict, label: str) -> str:
    payload = {"prompt": wf, "client_id": "enhanced_motion_batch"}
    r = requests.post(f"{API}/prompt", json=payload, timeout=30)
    if r.status_code == 200:
        pid = r.json().get("prompt_id", "?")
        print(f"  QUEUED {label} → {pid}")
        return pid
    else:
        print(f"  FAILED {label}: {r.status_code} {r.text[:200]}")
        return ""


jobs = [
    # Act LoRAs (fixed ordering) × 2 sources × 2 seeds
    dict(fn=build_workflow_act_loras, src="pony_cowgirl_bsy_v1.png",
         prefix="em_act_bsyv1_s1", seed=55001, pos=POS_COWGIRL_FACIAL,  label="act_bsyv1_prompt1_s55001"),
    dict(fn=build_workflow_act_loras, src="pony_cowgirl_bsy_v1.png",
         prefix="em_act_bsyv1_s2", seed=55002, pos=POS_COWGIRL_FACIAL_V2, label="act_bsyv1_prompt2_s55002"),
    dict(fn=build_workflow_act_loras, src="pony_cowgirl_bsy_v2.png",
         prefix="em_act_bsyv2_s1", seed=55003, pos=POS_COWGIRL_FACIAL,  label="act_bsyv2_prompt1_s55003"),
    dict(fn=build_workflow_act_loras, src="pony_cowgirl_bsy_v2.png",
         prefix="em_act_bsyv2_s2", seed=55004, pos=POS_COWGIRL_FACIAL_V2, label="act_bsyv2_prompt2_s55004"),

    # Clean Q6K (no LoRAs, acts merged) — best motion baseline × 2 sources
    dict(fn=build_workflow_clean,     src="pony_cowgirl_bsy_v1.png",
         prefix="em_clean_bsyv1",    seed=55005, pos=POS_COWGIRL_FACIAL,  label="clean_bsyv1_s55005"),
    dict(fn=build_workflow_clean,     src="pony_cowgirl_real_v1.png",
         prefix="em_clean_realv1",   seed=55006, pos=POS_COWGIRL_FACIAL_V2, label="clean_realv1_s55006"),
]

print(f"Queuing {len(jobs)} enhanced motion jobs...\n")
for j in jobs:
    wf = j["fn"](j["src"], j["prefix"], j["seed"], j["pos"])
    queue(wf, j["label"])
    time.sleep(0.5)

print("\nAll jobs submitted. Monitor: http://127.0.0.1:8188")
