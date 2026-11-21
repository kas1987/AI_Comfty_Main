"""
Retired 2026-10-28. See D:\\.000_AI\\Models\\VIDEO.md.
K3nk source → Wan 2.2 I2V queue helper.
Usage: python k3nk_queue_helper.py <filename1> [filename2 ...]
Extracts frame at 1s, queues clean + act-LoRA Wan jobs for each.
"""
import sys, subprocess, requests, time
from video_retired import refuse_video

refuse_video()
from pathlib import Path

API        = "http://127.0.0.1:8188"
K3NK_DIR   = Path("E:/.01_MultiMedia/K3nk")
COMFY_IN   = Path("D:/.000_AI/ComfyUI/input")

LORA_H = "Wan2.2\\I2V\\side-riding-cowgirl-wan22-HIGH.safetensors"
LORA_L = "Wan2.2\\I2V\\side-riding-cowgirl-wan22-LOW.safetensors"
LORA_B = "Wan2.2\\I2V\\SingularUnity_Bounce_v2-Wan14B.safetensors"
LORA_M = "Wan2.2\\I2V\\SingularUnity_MotionCraft_v2.safetensors"
UNET_H = "wan22EnhancedNSFW_nolightningSVICf-Q6K-H.gguf"
UNET_L = "wan22EnhancedNSFW_nolightningSVICf-Q6K-L.gguf"
VAE    = "wan_2.1_vae.safetensors"
CLIP   = "umt5_xxl_fp8_e4m3fn_scaled.safetensors"

POS = (
    "score_9, score_8_up, realistic, photorealistic, cinematic, "
    "sexy blonde woman riding cock in cowgirl position, vigorous fast rhythmic bouncing motion, "
    "large natural breasts bouncing heavily, excited moaning open mouth, sweat on skin, "
    "two men stroking cocks aimed at face, cum shooting on cheeks forehead mouth, "
    "laughing smiling, zoom in slowly to face, pornshoot studio lighting"
)
NEG = (
    "(plastic skin, waxy skin:1.3), morphing, warping, flickering, slow motion, static pose, "
    "jittery movement, bad anatomy, low quality, blurry, cartoon, anime"
)

_seed_counter = 57000


def next_seed():
    global _seed_counter
    s = _seed_counter
    _seed_counter += 1
    return s


def extract_frame(video_path: Path, out_png: Path, t: float = 1.0):
    subprocess.run(
        ["ffmpeg", "-ss", str(t), "-i", str(video_path),
         "-frames:v", "1", "-update", "1", "-q:v", "2", str(out_png), "-y"],
        capture_output=True, check=True
    )
    return out_png


def _base_wf(src_name: str, prefix: str, seed: int) -> dict:
    return {
        "1":  {"class_type": "CLIPLoader",        "inputs": {"clip_name": CLIP, "type": "wan", "device": "default"}},
        "2":  {"class_type": "CLIPTextEncode",    "inputs": {"text": POS, "clip": ["1", 0]}},
        "3":  {"class_type": "CLIPTextEncode",    "inputs": {"text": NEG, "clip": ["1", 0]}},
        "4":  {"class_type": "VAELoader",          "inputs": {"vae_name": VAE}},
        "5":  {"class_type": "LoadImage",          "inputs": {"image": src_name}},
        "6":  {"class_type": "UnetLoaderGGUF",    "inputs": {"unet_name": UNET_H}},
        "7":  {"class_type": "ModelSamplingSD3",   "inputs": {"model": ["6", 0], "shift": 8.0}},
        "20": {"class_type": "UnetLoaderGGUF",    "inputs": {"unet_name": UNET_L}},
        "21": {"class_type": "ModelSamplingSD3",   "inputs": {"model": ["20", 0], "shift": 8.0}},
        "50": {"class_type": "WanImageToVideo",    "inputs": {"positive": ["2", 0], "negative": ["3", 0], "vae": ["4", 0], "width": 512, "height": 768, "length": 81, "batch_size": 1, "start_image": ["5", 0]}},
        "51": {"class_type": "KSamplerAdvanced",   "inputs": {"model": ["7", 0], "add_noise": "enable", "noise_seed": seed, "steps": 4, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple", "positive": ["50", 0], "negative": ["50", 1], "latent_image": ["50", 2], "start_at_step": 0, "end_at_step": 2, "return_with_leftover_noise": "enable"}},
        "52": {"class_type": "KSamplerAdvanced",   "inputs": {"model": ["21", 0], "add_noise": "disable", "noise_seed": seed, "steps": 4, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple", "positive": ["50", 0], "negative": ["50", 1], "latent_image": ["51", 0], "start_at_step": 2, "end_at_step": 4, "return_with_leftover_noise": "disable"}},
        "53": {"class_type": "VAEDecode",           "inputs": {"samples": ["52", 0], "vae": ["4", 0]}},
        "54": {"class_type": "VHS_VideoCombine",   "inputs": {"images": ["53", 0], "frame_rate": 24, "loop_count": 0, "filename_prefix": f"NSFW/{prefix}", "format": "video/h264-mp4", "pingpong": False, "save_output": True}},
    }


def _act_wf(src_name: str, prefix: str, seed: int) -> dict:
    wf = _base_wf(src_name, prefix, seed)
    wf["30"] = {"class_type": "LoraLoader", "inputs": {"model": ["6", 0], "clip": ["1", 0], "lora_name": LORA_H, "strength_model": 0.65, "strength_clip": 0.0}}
    wf["31"] = {"class_type": "LoraLoader", "inputs": {"model": ["30", 0], "clip": ["1", 0], "lora_name": LORA_B, "strength_model": 0.50, "strength_clip": 0.0}}
    wf["32"] = {"class_type": "LoraLoader", "inputs": {"model": ["31", 0], "clip": ["1", 0], "lora_name": LORA_M, "strength_model": 0.45, "strength_clip": 0.0}}
    wf["7"]  = {"class_type": "ModelSamplingSD3", "inputs": {"model": ["32", 0], "shift": 8.0}}
    wf["40"] = {"class_type": "LoraLoader", "inputs": {"model": ["20", 0], "clip": ["1", 0], "lora_name": LORA_L, "strength_model": 0.65, "strength_clip": 0.0}}
    wf["41"] = {"class_type": "LoraLoader", "inputs": {"model": ["40", 0], "clip": ["1", 0], "lora_name": LORA_B, "strength_model": 0.50, "strength_clip": 0.0}}
    wf["42"] = {"class_type": "LoraLoader", "inputs": {"model": ["41", 0], "clip": ["1", 0], "lora_name": LORA_M, "strength_model": 0.45, "strength_clip": 0.0}}
    wf["21"] = {"class_type": "ModelSamplingSD3", "inputs": {"model": ["42", 0], "shift": 8.0}}
    return wf


def queue_one(video_file: str):
    video_path = K3NK_DIR / video_file
    stem = Path(video_file).stem[:20].replace(" ", "_")
    png_name = f"k3nk_{stem}_t1s0.png"
    out_png = COMFY_IN / png_name

    print(f"\n[{video_file}]")
    try:
        extract_frame(video_path, out_png)
        sz = out_png.stat().st_size // 1024
        print(f"  frame extracted → {png_name} ({sz}KB)")
    except Exception as e:
        print(f"  EXTRACT FAILED: {e}")
        return

    for variant, wf_fn, seed_offset in [("clean", _base_wf, 0), ("act", _act_wf, 1)]:
        seed = next_seed()
        wf = wf_fn(png_name, f"k3nk_{stem}_{variant}", seed)
        r = requests.post(f"{API}/prompt", json={"prompt": wf, "client_id": "k3nk"}, timeout=30)
        if r.status_code == 200:
            print(f"  QUEUED {variant} → {r.json().get('prompt_id','?')}")
        else:
            print(f"  FAILED {variant}: {r.status_code} {r.text[:150]}")
        time.sleep(0.4)


if __name__ == "__main__":
    files = sys.argv[1:]
    if not files:
        print("Usage: python k3nk_queue_helper.py <file1.mp4> [file2.mp4 ...]")
        sys.exit(1)
    for f in files:
        queue_one(f)
    print(f"\nAll done. Queue: http://127.0.0.1:8188")
