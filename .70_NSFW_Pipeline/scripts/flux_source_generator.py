"""
C4PACITOR Flux source image generator — photorealistic NSFW stills for Wan I2V.
Natural language prompts, 832x1216 portrait, beta scheduler.
"""
import time, requests
from pathlib import Path

API = "http://127.0.0.1:8188"

UNET  = "Flux\\c4pacitor_kr34mV1-nf4.gguf"
CLIP_L = "clip_l.safetensors"
T5XXL  = "t5xxl_fp8_e4m3fn_scaled.safetensors"
VAE    = "flux2-vae.safetensors"

POS_COWGIRL_FACIAL = (
    "Professional pornographic photography, studio lighting, 35mm lens. "
    "Beautiful blonde woman riding a hard erect cock in cowgirl position, "
    "explicit penetration clearly visible from the side, cock fully inserted into vagina. "
    "Two men standing on either side stroking large erect cocks aimed directly at her face. "
    "One man ejaculating, thick white semen shooting across her face and into her open mouth. "
    "She is laughing and smiling with excitement and pleasure. "
    "Large natural breasts with natural sag bouncing, skin texture and pores visible, "
    "sweat on skin, cinematic sharp focus, photographic realism"
)

POS_COWGIRL_MULTI = (
    "Professional pornographic photography, soft studio lighting. "
    "Sexy blonde woman riding a cock reverse cowgirl, penetration anatomically clear and explicit. "
    "Gangbang scene — three men surrounding her, cocks at various angles. "
    "Thick white cum dripping down her face and chin, open mouth catching more. "
    "Laughing smiling happy expression, large natural heavy breasts exposed, "
    "sharp photographic quality, skin detail, natural lighting, editorial pornography style"
)

POS_DAP = (
    "Professional pornographic photography. "
    "Blonde woman in double anal penetration position, "
    "two large erect cocks simultaneously penetrating her anus from different angles, "
    "both penetrations clearly visible and anatomically explicit. "
    "Her expression is shocked and pleasured, mouth wide open. "
    "Legs held apart and up, large natural breasts visible with sag. "
    "Sharp 35mm photographic quality, studio pornographic lighting, skin texture detail"
)

POS_DAP_BEHIND = (
    "Professional pornographic studio photography, high resolution. "
    "Beautiful blonde woman from behind and slightly to the side, "
    "double anal penetration clearly visible — two hard cocks both inserted in her anus simultaneously. "
    "One man underneath in missionary angle, second man kneeling behind. "
    "Her face turned showing pleasure and surprise, mouth open moaning. "
    "Natural large breasts, photorealistic skin detail, cinematic lighting"
)

NEG = (
    "cartoon, anime, drawing, painting, sketch, illustration, CGI, 3D render, "
    "blurry, soft focus, low resolution, pixelated, censored, mosaic, "
    "bad anatomy, extra limbs, missing limbs, deformed hands, "
    "watermark, text, logo, signature, frame, border"
)


def build_flux_workflow(pos: str, neg: str, seed: int, prefix: str,
                        cfg: float = 4.5, steps: int = 28) -> dict:
    wf = {
        "1":  {"class_type": "UnetLoaderGGUF",  "inputs": {"unet_name": UNET}},
        "2":  {"class_type": "DualCLIPLoader",   "inputs": {"clip_name1": CLIP_L, "clip_name2": T5XXL, "type": "flux"}},
        "3":  {"class_type": "VAELoader",         "inputs": {"vae_name": VAE}},
        "4":  {"class_type": "CLIPTextEncode",    "inputs": {"text": pos, "clip": ["2", 0]}},
        "5":  {"class_type": "CLIPTextEncode",    "inputs": {"text": neg, "clip": ["2", 0]}},
        "6":  {"class_type": "EmptySD3LatentImage","inputs": {"width": 832, "height": 1216, "batch_size": 1}},
        "7":  {"class_type": "FluxGuidance",      "inputs": {"conditioning": ["4", 0], "guidance": cfg}},
        "8":  {"class_type": "KSampler",          "inputs": {
                    "model": ["1", 0], "positive": ["7", 0], "negative": ["5", 0],
                    "latent_image": ["6", 0], "seed": seed,
                    "steps": steps, "cfg": 1.0,
                    "sampler_name": "euler", "scheduler": "beta", "denoise": 1.0
               }},
        "9":  {"class_type": "VAEDecode",         "inputs": {"samples": ["8", 0], "vae": ["3", 0]}},
        "10": {"class_type": "SaveImage",         "inputs": {"images": ["9", 0], "filename_prefix": f"NSFW/{prefix}"}},
    }
    return wf


def queue(wf: dict, label: str) -> str:
    r = requests.post(f"{API}/prompt", json={"prompt": wf, "client_id": "flux_src"}, timeout=30)
    if r.status_code == 200:
        pid = r.json().get("prompt_id", "?")
        print(f"  QUEUED {label} → {pid}")
        return pid
    print(f"  FAILED {label}: {r.status_code} {r.text[:300]}")
    return ""


jobs = [
    dict(pos=POS_COWGIRL_FACIAL, seed=70001, prefix="flux_cowgirl_facial_v1",  label="flux_cowgirl_facial_v1"),
    dict(pos=POS_COWGIRL_FACIAL, seed=70002, prefix="flux_cowgirl_facial_v2",  label="flux_cowgirl_facial_v2"),
    dict(pos=POS_COWGIRL_MULTI,  seed=70003, prefix="flux_cowgirl_multi_v1",   label="flux_cowgirl_multi_v1"),
    dict(pos=POS_DAP,            seed=70010, prefix="flux_dap_v1",             label="flux_dap_v1"),
    dict(pos=POS_DAP_BEHIND,     seed=70011, prefix="flux_dap_behind_v1",      label="flux_dap_behind_v1"),
]

print(f"Queueing {len(jobs)} C4PACITOR Flux source jobs...\n")
for j in jobs:
    wf = build_flux_workflow(j["pos"], NEG, j["seed"], j["prefix"])
    queue(wf, j["label"])
    time.sleep(0.4)

print(f"\nAll {len(jobs)} Flux source jobs submitted.")
print("Outputs → D:/.000_AI/ComfyUI/output/NSFW/flux_*")
