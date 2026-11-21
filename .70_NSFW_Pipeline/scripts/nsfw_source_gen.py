"""
NSFW-checkpoint source image generator.
Uses uberRealisticPornMerge + pornmasterPro — explicitly NSFW Pony models.
Heavy explicit weighting in prompts for clearer act content.
"""
import time, requests

API = "http://127.0.0.1:8188"

CKPT_UBER  = r".01_Best\uberRealisticPornMergePonyxl_xlV6Final.safetensors"
CKPT_PORN  = r".01_Best\pornmasterProPony_realismV1.safetensors"

LORA_EXPLICIT = r"Pony\realism\Explicit_Photography_Pony.safetensors"
LORA_CUM      = r"Pony\fluid\PornMaster-cum-sdxl-V2-lora.safetensors"
LORA_FACIAL   = r"SDXL\Facial_Cumshot_v1.safetensors"
LORA_BREASTS  = r"Pony\anatomy\LargeBreasts_By_Stable_Yogi_PD_V1.safetensors"

NEG = (
    "score_6, score_5, score_4, worst quality, bad quality, low quality, "
    "sketch, painting, drawing, anime, cartoon, "
    "bad anatomy, extra fingers, missing fingers, blurry, watermark, text, "
    "soft focus, censored, pixelated"
)

# Cowgirl facial — heavily weighted explicit acts
POS_COWGIRL_FACIAL = (
    "score_9, score_8_up, score_7_up, photorealistic, professional photography, "
    "(explicit penetration:1.5), (cock fully inserted into vagina:1.5), "
    "(cock entering vagina clearly visible from side:1.4), "
    "beautiful blonde woman riding cock in cowgirl position, "
    "(two men stroking large erect cocks aimed at her face:1.3), "
    "(one man ejaculating thick white cum on her face:1.4), "
    "(cum on cheek forehead open mouth:1.3), "
    "laughing smiling excited expression, "
    "(large natural breasts with natural sag bouncing:1.2), "
    "studio pornographic lighting, skin texture, sweat, 35mm photography"
)

POS_COWGIRL_MULTI = (
    "score_9, score_8_up, score_7_up, photorealistic, "
    "(gangbang scene:1.3), (multiple men surrounding her:1.2), "
    "(cock deep inside vagina reverse cowgirl:1.5), (penetration visible:1.4), "
    "sexy blonde riding cock hard, "
    "(three cocks aimed at face:1.3), "
    "(facial cumshot thick white semen:1.4), (cum dripping down face chin:1.3), "
    "open mouth catching cum laughing, "
    "(large natural breasts exposed:1.2), "
    "pornographic studio shot, professional lighting"
)

POS_COWGIRL_POV = (
    "score_9, score_8_up, score_7_up, photorealistic, "
    "(cock entering pussy cowgirl position:1.5), (explicit vaginal penetration:1.4), "
    "(vagina stretched around cock clearly visible:1.4), "
    "blonde woman bouncing on cock, full weight on cock, "
    "(cum dripping from pussy:1.2), (creampie:1.2), "
    "(large natural hanging breasts bouncing heavily:1.3), "
    "excited face moaning open mouth, studio pornographic photography"
)


def build_wf(ckpt, pos, neg, seed, prefix, loras):
    wf = {
        "1":  {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": ckpt}},
        "2":  {"class_type": "CLIPTextEncode", "inputs": {"text": pos, "clip": ["1", 1]}},
        "3":  {"class_type": "CLIPTextEncode", "inputs": {"text": neg, "clip": ["1", 1]}},
        "50": {"class_type": "EmptyLatentImage", "inputs": {"width": 832, "height": 1216, "batch_size": 1}},
    }
    prev_model, prev_clip = ["1", 0], ["1", 1]
    for i, (lname, wm, wc) in enumerate(loras, start=10):
        nid = str(i)
        wf[nid] = {"class_type": "LoraLoader", "inputs": {
            "model": prev_model, "clip": prev_clip,
            "lora_name": lname, "strength_model": wm, "strength_clip": wc
        }}
        prev_model, prev_clip = [nid, 0], [nid, 1]
    wf["51"] = {"class_type": "KSampler", "inputs": {
        "model": prev_model, "positive": ["2", 0], "negative": ["3", 0],
        "latent_image": ["50", 0], "seed": seed,
        "steps": 28, "cfg": 7.0, "sampler_name": "dpmpp_2m", "scheduler": "karras", "denoise": 1.0
    }}
    wf["52"] = {"class_type": "VAEDecode",  "inputs": {"samples": ["51", 0], "vae": ["1", 2]}}
    wf["53"] = {"class_type": "SaveImage",  "inputs": {"images": ["52", 0], "filename_prefix": f"NSFW/{prefix}"}}
    return wf


def queue(wf, label):
    r = requests.post(f"{API}/prompt", json={"prompt": wf, "client_id": "nsfw_src"}, timeout=30)
    if r.status_code == 200:
        print(f"  QUEUED {label} → {r.json().get('prompt_id','?')}")
    else:
        print(f"  FAILED {label}: {r.status_code} {r.text[:200]}")


jobs = [
    # uberRealisticPornMerge — most explicit NSFW Pony
    dict(ckpt=CKPT_UBER, pos=POS_COWGIRL_FACIAL, seed=70100, prefix="nsfw_cowgirl_facial_uber_v1",
         label="uber_cowgirl_facial_v1",
         loras=[(LORA_EXPLICIT, 0.7, 0.7), (LORA_CUM, 0.65, 0.0), (LORA_FACIAL, 0.6, 0.0)]),
    dict(ckpt=CKPT_UBER, pos=POS_COWGIRL_MULTI, seed=70101, prefix="nsfw_cowgirl_multi_uber_v1",
         label="uber_cowgirl_multi_v1",
         loras=[(LORA_EXPLICIT, 0.7, 0.7), (LORA_FACIAL, 0.7, 0.0), (LORA_BREASTS, 0.5, 0.0)]),
    dict(ckpt=CKPT_UBER, pos=POS_COWGIRL_POV, seed=70102, prefix="nsfw_cowgirl_pov_uber_v1",
         label="uber_cowgirl_pov_v1",
         loras=[(LORA_EXPLICIT, 0.75, 0.75), (LORA_CUM, 0.5, 0.0), (LORA_BREASTS, 0.5, 0.0)]),

    # pornmasterPro — realism variant
    dict(ckpt=CKPT_PORN, pos=POS_COWGIRL_FACIAL, seed=70110, prefix="nsfw_cowgirl_facial_porn_v1",
         label="pornmaster_cowgirl_facial_v1",
         loras=[(LORA_EXPLICIT, 0.65, 0.65), (LORA_CUM, 0.6, 0.0), (LORA_FACIAL, 0.6, 0.0)]),
    dict(ckpt=CKPT_PORN, pos=POS_COWGIRL_MULTI, seed=70111, prefix="nsfw_cowgirl_multi_porn_v1",
         label="pornmaster_cowgirl_multi_v1",
         loras=[(LORA_EXPLICIT, 0.65, 0.65), (LORA_FACIAL, 0.65, 0.0), (LORA_BREASTS, 0.5, 0.0)]),
]

print(f"Queueing {len(jobs)} NSFW source image jobs...\n")
for j in jobs:
    wf = build_wf(j["ckpt"], j["pos"], NEG, j["seed"], j["prefix"], j["loras"])
    queue(wf, j["label"])
    time.sleep(0.4)

print(f"\nAll {len(jobs)} jobs submitted → output/NSFW/nsfw_*/")
