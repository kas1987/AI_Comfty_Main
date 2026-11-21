"""
Retired 2026-10-28. See D:\\.000_AI\\Models\\VIDEO.md.
Wan 2.2 I2V NSFW batch — NSFW-22 LoRAs + heavily weighted explicit prompts.
Uses NSFW-22-H/L-e8 as primary LoRA stack on Enhanced NSFW Q6K.
Run AFTER nsfw_source_gen.py outputs land.
"""
import time, requests
from video_retired import refuse_video

refuse_video()

API = "http://127.0.0.1:8188"

UNET_H = "wan22EnhancedNSFW_nolightningSVICf-Q6K-H.gguf"
UNET_L = "wan22EnhancedNSFW_nolightningSVICf-Q6K-L.gguf"
VAE    = "wan_2.1_vae.safetensors"
CLIP   = "umt5_xxl_fp8_e4m3fn_scaled.safetensors"

# NSFW-22 dedicated enhancement LoRAs
LORA_NSFW_H = "Wan2.2\\I2V\\NSFW-22-H-e8.safetensors"
LORA_NSFW_L = "Wan2.2\\I2V\\NSFW-22-L-e8.safetensors"
LORA_BOUNCE = "Wan2.2\\I2V\\SingularUnity_Bounce_v2-Wan14B.safetensors"

# Heavily weighted explicit prompts
POS_COWGIRL_EXPLICIT = (
    "score_9, score_8_up, realistic, photorealistic, cinematic, "
    "(explicit sexual intercourse:1.5), (cock deep inside vagina:1.5), "
    "(penetration clearly visible:1.4), (cock entering pussy:1.4), "
    "sexy blonde woman riding cock in cowgirl position, "
    "(vigorous hard fast bouncing:1.3), (thighs pumping rapidly:1.2), "
    "(large natural breasts bouncing with momentum:1.3), "
    "(two men stroking erect cocks aimed at her face:1.3), "
    "(thick white cum shooting onto face:1.4), (facial cumshot:1.4), "
    "(cum on cheeks forehead open laughing mouth:1.3), "
    "excited moaning expression, sweat on skin, "
    "pornshoot studio lighting, professional cinematography"
)

POS_GANGBANG_EXPLICIT = (
    "score_9, score_8_up, realistic, photorealistic, "
    "(gangbang scene multiple men:1.4), (cock in vagina cowgirl:1.5), "
    "(explicit penetration visible:1.4), "
    "blonde woman riding cock hard, "
    "(three cocks surrounding her:1.3), (cocks aimed at face:1.3), "
    "(ejaculation thick white semen on face:1.5), (facial cumshot:1.4), "
    "(cum dripping chin neck:1.2), laughing enjoying herself, "
    "(natural large breasts bouncing:1.2), "
    "at 0 seconds hard riding deep penetration visible, "
    "at 2 seconds cum shooting on face smiling laughing, "
    "pornshoot studio lighting"
)

NEG = (
    "(plastic skin, waxy skin, silicon skin:1.3), (poreless skin, airbrushed skin:1.3), "
    "(flawless skin:1.2), morphing, warping, face deformation, flickering, "
    "slow motion, static pose, jittery movement, bad anatomy, low quality, "
    "blurry, cartoon, anime, soft focus"
)


def build_wf(src, prefix, seed, pos, strength_nsfw=0.55, frames=81):
    return {
        "1":  {"class_type": "CLIPLoader",       "inputs": {"clip_name": CLIP, "type": "wan", "device": "default"}},
        "2":  {"class_type": "CLIPTextEncode",   "inputs": {"text": pos, "clip": ["1", 0]}},
        "3":  {"class_type": "CLIPTextEncode",   "inputs": {"text": NEG, "clip": ["1", 0]}},
        "4":  {"class_type": "VAELoader",         "inputs": {"vae_name": VAE}},
        "5":  {"class_type": "LoadImage",         "inputs": {"image": src}},

        # H branch: NSFW-22-H + Bounce
        "6":  {"class_type": "UnetLoaderGGUF",   "inputs": {"unet_name": UNET_H}},
        "30": {"class_type": "LoraLoader",        "inputs": {"model": ["6", 0], "clip": ["1", 0],
                    "lora_name": LORA_NSFW_H, "strength_model": strength_nsfw, "strength_clip": 0.0}},
        "31": {"class_type": "LoraLoader",        "inputs": {"model": ["30", 0], "clip": ["1", 0],
                    "lora_name": LORA_BOUNCE, "strength_model": 0.45, "strength_clip": 0.0}},
        "7":  {"class_type": "ModelSamplingSD3",  "inputs": {"model": ["31", 0], "shift": 8.0}},

        # L branch: NSFW-22-L + Bounce
        "20": {"class_type": "UnetLoaderGGUF",   "inputs": {"unet_name": UNET_L}},
        "40": {"class_type": "LoraLoader",        "inputs": {"model": ["20", 0], "clip": ["1", 0],
                    "lora_name": LORA_NSFW_L, "strength_model": strength_nsfw, "strength_clip": 0.0}},
        "41": {"class_type": "LoraLoader",        "inputs": {"model": ["40", 0], "clip": ["1", 0],
                    "lora_name": LORA_BOUNCE, "strength_model": 0.45, "strength_clip": 0.0}},
        "21": {"class_type": "ModelSamplingSD3",  "inputs": {"model": ["41", 0], "shift": 8.0}},

        "50": {"class_type": "WanImageToVideo",   "inputs": {
            "positive": ["2", 0], "negative": ["3", 0], "vae": ["4", 0],
            "width": 512, "height": 768, "length": frames, "batch_size": 1,
            "start_image": ["5", 0]
        }},
        "51": {"class_type": "KSamplerAdvanced",  "inputs": {
            "model": ["7", 0], "add_noise": "enable", "noise_seed": seed,
            "steps": 4, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple",
            "positive": ["50", 0], "negative": ["50", 1], "latent_image": ["50", 2],
            "start_at_step": 0, "end_at_step": 2, "return_with_leftover_noise": "enable"
        }},
        "52": {"class_type": "KSamplerAdvanced",  "inputs": {
            "model": ["21", 0], "add_noise": "disable", "noise_seed": seed,
            "steps": 4, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple",
            "positive": ["50", 0], "negative": ["50", 1], "latent_image": ["51", 0],
            "start_at_step": 2, "end_at_step": 4, "return_with_leftover_noise": "disable"
        }},
        "53": {"class_type": "VAEDecode",          "inputs": {"samples": ["52", 0], "vae": ["4", 0]}},
        "54": {"class_type": "VHS_VideoCombine",   "inputs": {
            "images": ["53", 0], "frame_rate": 24, "loop_count": 0,
            "filename_prefix": f"NSFW/{prefix}",
            "format": "video/h264-mp4", "pingpong": False, "save_output": True
        }},
    }


def queue(wf, label):
    r = requests.post(f"{API}/prompt", json={"prompt": wf, "client_id": "nsfw_wan"}, timeout=30)
    if r.status_code == 200:
        print(f"  QUEUED {label} → {r.json().get('prompt_id','?')}")
    else:
        print(f"  FAILED {label}: {r.status_code} {r.text[:200]}")


# Uses proven ponyRealism source (1.46MB winner) + new NSFW sources once they land
jobs = [
    # Proven source — immediate baseline with NSFW-22 LoRAs
    dict(src="pony_cowgirl_real_v1.png",     prefix="nsfw22_realv1_explicit_s1", seed=59001,
         pos=POS_COWGIRL_EXPLICIT, label="nsfw22_realv1_explicit_s1"),
    dict(src="pony_cowgirl_real_v1.png",     prefix="nsfw22_realv1_gangbang_s2", seed=59002,
         pos=POS_GANGBANG_EXPLICIT, label="nsfw22_realv1_gangbang_s2"),

    # BSY source — compare
    dict(src="pony_cowgirl_bsy_v1.png",      prefix="nsfw22_bsyv1_explicit_s3",  seed=59003,
         pos=POS_COWGIRL_EXPLICIT, label="nsfw22_bsyv1_explicit_s3"),
]

print(f"Queueing {len(jobs)} NSFW-22 Wan I2V jobs...\n")
for j in jobs:
    wf = build_wf(j["src"], j["prefix"], j["seed"], j["pos"])
    queue(wf, j["label"])
    time.sleep(0.5)

print(f"\nAll {len(jobs)} jobs submitted.")
print("Monitor: http://127.0.0.1:8188")
