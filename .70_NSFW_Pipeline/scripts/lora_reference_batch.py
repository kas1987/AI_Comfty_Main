"""
Retired 2026-10-28. See D:\\.000_AI\\Models\\VIDEO.md.
LoRA reference batch — one test video per new Wan 2.2 I2V LoRA.
Fast mode: 33 frames (1.4s clips) for quick visual assessment.
Iterates: re-queues weak results (< KEEPER_MB) with adjusted strength.
"""
import json, time, requests
from video_retired import refuse_video

refuse_video()
from pathlib import Path
from reference_media_paths import LORA_REFERENCES

API     = "http://127.0.0.1:8188"
OUT_DIR = LORA_REFERENCES
OUT_DIR.mkdir(parents=True, exist_ok=True)

UNET_H = "wan22EnhancedNSFW_nolightningSVICf-Q6K-H.gguf"
UNET_L = "wan22EnhancedNSFW_nolightningSVICf-Q6K-L.gguf"
VAE    = "wan_2.1_vae.safetensors"
CLIP   = "umt5_xxl_fp8_e4m3fn_scaled.safetensors"

LORA_DIR = "Wan2.2\\I2V\\"

# Best source frames (UPIN = sharpest upscaled real content)
SRC_A = "ref_upin_021832.png"
SRC_B = "ref_upin_151955.png"
SRC_C = "ref_fp_noping21.png"

POS = (
    "score_9, score_8_up, realistic, photorealistic, cinematic, "
    "sexy blonde woman riding cock in cowgirl position, vigorous fast rhythmic bouncing, "
    "large natural breasts bouncing, excited moaning open mouth, sweat, "
    "pornshoot studio lighting"
)
NEG = (
    "(plastic skin, waxy skin:1.3), morphing, warping, flickering, "
    "slow motion, static pose, jittery, bad anatomy, low quality, blurry, cartoon"
)

KEEPER_MB = 0.5  # lower bar for short 33-frame clips

# LoRA registry: (short_name, H_file, L_file_or_None, strength, source)
LORAS = [
    ("CowboyBukkake",   "CowboyShot2Bukkake_H_Wan2-2_i2v_A14B.safetensors",
                        "CowboyShot2Bukkake_L_Wan2-2_i2v_A14B.safetensors",   0.70, SRC_A),
    ("ErectPenises",    "ComeOnErectPenises_H_Wan2-2_i2v_A14B.safetensors",
                        "ComeOnErectPenises_H_Wan2-2_i2v_A14B.safetensors",   0.65, SRC_A),  # H-only, use same
    ("Piledriver",      "Piledriver_I2V_14B_HIGH.safetensors",
                        "Piledriver_I2V_14B_LOW.safetensors",                  0.70, SRC_B),
    ("AnalReaming",     "SU_AnalReaming_v3_Wan21.safetensors",
                        "SU_AnalReaming_v3_Wan21.safetensors",                 0.60, SRC_B),  # single, use both
    ("SexBehind",       "sfbehind_v2.1_high_noise.safetensors",
                        "sfbehind_v2.1_high_noise.safetensors",                0.60, SRC_C),  # single
    ("NSFW22",          "NSFW-22-H-e8.safetensors",
                        "NSFW-22-L-e8.safetensors",                            0.50, SRC_A),
    ("WanPussy",        "WanPussy_I2V_anatomical.safetensors",
                        "WanPussy_I2V_anatomical.safetensors",                 0.50, SRC_A),  # single
    ("DR34ML4Y_V2",     "DR34ML4Y_I2V_14B_HIGH_V2.safetensors",
                        "DR34ML4Y_I2V_14B_LOW_V2.safetensors",                 0.60, SRC_B),
]


def build_wf(src: str, prefix: str, seed: int, lora_h: str, lora_l: str,
             strength: float, frames: int = 33) -> dict:
    wf = {
        "1":  {"class_type": "CLIPLoader",       "inputs": {"clip_name": CLIP, "type": "wan", "device": "default"}},
        "2":  {"class_type": "CLIPTextEncode",   "inputs": {"text": POS, "clip": ["1", 0]}},
        "3":  {"class_type": "CLIPTextEncode",   "inputs": {"text": NEG, "clip": ["1", 0]}},
        "4":  {"class_type": "VAELoader",         "inputs": {"vae_name": VAE}},
        "5":  {"class_type": "LoadImage",         "inputs": {"image": src}},

        # H branch
        "6":  {"class_type": "UnetLoaderGGUF",   "inputs": {"unet_name": UNET_H}},
        "30": {"class_type": "LoraLoader",        "inputs": {"model": ["6", 0], "clip": ["1", 0],
                    "lora_name": LORA_DIR + lora_h, "strength_model": strength, "strength_clip": 0.0}},
        "7":  {"class_type": "ModelSamplingSD3",  "inputs": {"model": ["30", 0], "shift": 8.0}},

        # L branch
        "20": {"class_type": "UnetLoaderGGUF",   "inputs": {"unet_name": UNET_L}},
        "40": {"class_type": "LoraLoader",        "inputs": {"model": ["20", 0], "clip": ["1", 0],
                    "lora_name": LORA_DIR + lora_l, "strength_model": strength, "strength_clip": 0.0}},
        "21": {"class_type": "ModelSamplingSD3",  "inputs": {"model": ["40", 0], "shift": 8.0}},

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
            "filename_prefix": f"NSFW/lora_ref/{prefix}",
            "format": "video/h264-mp4", "pingpong": False, "save_output": True
        }},
    }
    return wf


def queue(wf: dict, label: str) -> str:
    r = requests.post(f"{API}/prompt", json={"prompt": wf, "client_id": "lora_ref"}, timeout=30)
    if r.status_code == 200:
        pid = r.json().get("prompt_id", "?")
        print(f"  QUEUED {label} → {pid}")
        return pid
    print(f"  FAILED {label}: {r.status_code} {r.text[:200]}")
    return ""


def wait_for_queue():
    while True:
        try:
            r = requests.get(f"{API}/queue", timeout=5)
            d = r.json()
            running = len(d.get("queue_running", []))
            pending = len(d.get("queue_pending", []))
            print(f"\r  Queue: {running} running / {pending} pending    ", end="", flush=True)
            if running == 0 and pending == 0:
                print()
                return
        except Exception:
            pass
        time.sleep(20)


def get_completed_videos(prefix_filter: str) -> list[tuple[str, int]]:
    """Check ComfyUI history for completed videos matching prefix."""
    try:
        r = requests.get(f"{API}/history?max_items=100", timeout=10)
        history = r.json()
        results = []
        for pid, entry in history.items():
            outputs = entry.get("outputs", {})
            for node_id, node_out in outputs.items():
                for video in node_out.get("videos", []):
                    fname = video.get("filename", "")
                    if prefix_filter in fname:
                        # Get size via /view
                        try:
                            vr = requests.get(
                                f"{API}/view",
                                params={"filename": fname, "subfolder": video.get("subfolder",""), "type": "output"},
                                timeout=10, stream=True
                            )
                            size = int(vr.headers.get("content-length", 0))
                            results.append((fname, size))
                        except Exception:
                            results.append((fname, 0))
        return results
    except Exception as e:
        print(f"  history check failed: {e}")
        return []


def run_iteration(iteration: int, lora_configs: list) -> list:
    """Queue one batch, wait, assess, return weak LoRAs needing retry."""
    print(f"\n{'='*60}")
    print(f"ITERATION {iteration} — queuing {len(lora_configs)} LoRA tests")
    print(f"{'='*60}")

    seed_base = 58000 + iteration * 100
    queued = []
    for i, (name, lora_h, lora_l, strength, src) in enumerate(lora_configs):
        seed = seed_base + i
        prefix = f"ref_{name}_s{strength:.2f}_i{iteration}"
        wf = build_wf(src, prefix, seed, lora_h, lora_l, strength)
        pid = queue(wf, f"{name} @ {strength:.2f}")
        if pid:
            queued.append((name, lora_h, lora_l, strength, src, prefix))
        time.sleep(0.4)

    print(f"\nWaiting for {len(queued)} jobs...")
    wait_for_queue()

    # Assess results
    print("\nAssessing results:")
    weak = []
    for name, lora_h, lora_l, strength, src, prefix in queued:
        videos = get_completed_videos(f"ref_{name}")
        if not videos:
            print(f"  {name}: NO OUTPUT — retrying")
            weak.append((name, lora_h, lora_l, min(strength + 0.1, 0.9), src))
            continue

        best_size = max(sz for _, sz in videos)
        best_mb = best_size / 1_048_576
        status = "KEEPER" if best_mb >= KEEPER_MB else "weak"
        print(f"  {name}: {best_mb:.2f}MB → {status}")

        if status == "weak" and iteration < 3:
            new_strength = min(strength + 0.15, 0.9)
            print(f"    → retry with strength {new_strength:.2f}")
            weak.append((name, lora_h, lora_l, new_strength, src))

    return weak


def main():
    print(f"LoRA Reference Batch — {len(LORAS)} LoRAs, 33-frame fast mode")
    print(f"Keeper threshold: {KEEPER_MB}MB\n")

    pending = list(LORAS)
    for iteration in range(1, 4):  # max 3 iterations
        if not pending:
            print("\nAll LoRAs have good references!")
            break
        pending = run_iteration(iteration, pending)
        if pending:
            print(f"\n{len(pending)} LoRAs still weak, re-running with higher strength...")
        time.sleep(2)

    print("\n=== Final Summary ===")
    print(f"Reference videos → D:/.000_AI/ComfyUI/output/NSFW/lora_ref/")


if __name__ == "__main__":
    main()
