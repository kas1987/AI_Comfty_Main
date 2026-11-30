"""
15-ethnicity × 12-act sweep. Applies production locks from act_sweep.py.
R12: doggy act removed. TigOlBitties + deep_penetration_slider removed (Pony-only, SDXL-incompatible).

Usage:
  python ethnicity_sweep.py                          # all 15 chars × all acts, default seeds
  python ethnicity_sweep.py --chars nordic_blonde    # single character
  python ethnicity_sweep.py --acts dap spitroast     # subset of acts
  python ethnicity_sweep.py --seeds 4000 4001        # override default seeds
  python ethnicity_sweep.py --dry-run
"""

import json, time, sys, argparse, urllib.request
from datetime import datetime, timezone
from pathlib import Path

from db_paths import MATRIX_SEEDS_OUT

_PIPELINE = Path(__file__).resolve().parents[1]
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))

from comfyui_harness.generation_run import (
    GenerationRun,
    GenerationRuns,
    HttpComfyClient,
    build_graph,
)
from comfyui_harness.prompt_recipe import PromptRecipe
from comfyui_harness.seed_policy import screening
from comfyui_harness.sweep_batch import SweepBatchRecord, SweepBatchRun, write_sweep_batch

COMFY_URL = "http://127.0.0.1:8188"
OUT_DIR = MATRIX_SEEDS_OUT / "ethnicity_sweep_bsy"
_BATCH_ROOT = _PIPELINE / "manual_analysis" / "sweeps" / "ethnicity_sweep_bsy"
# R8: switched to BSY Ultra (SDXL base) — Pony LoRAs disabled, SDXL-only stack
CKPT = ".01_Best\\Ultra_Realistic_BSY_XL_V2_Patreon_Pro_Fp16_C45.safetensors"
SIZE = (832, 1216)
STEPS = 30
CFG = 6.0
SAMPLER = "dpmpp_2m"
SCHEDULER = "karras"
BASE_SEEDS = [4000, 4001]  # default; acts override via "seeds" key

# ── Always-on LoRA stack ──────────────────────────────────────────────────────
# R12: TigOlBitties, deep_penetration_slider, doggystyle_face_down removed (Pony-only, incompatible with SDXL).
# subtle-analgape-xl3 is XL-native and kept for dap/anal acts only.
LORAS_ALWAYS = []  # BSY Ultra: no always-on LoRAs; checkpoint handles realism natively

# ── 15 Character profiles ─────────────────────────────────────────────────────
CHARACTERS = {
    # ── East European ─────────────────────────────────────────────────────────
    "east_euro_blonde": {
        "label": "East Euro Blonde",
        "char": (
            "1girl, 24, (fair skin:1.2), (pale complexion:1.0), "
            "eastern european woman, polish woman, "
            "long blonde hair, blue eyes, high cheekbones, "
            "slim waist, (large natural breasts:1.3), (heavy breasts:1.1), wide hips"
        ),
        "neg_char": (
            "(tan skin:1.2), (olive skin:1.2), (dark skin:1.3), "
            "(dark hair:1.1), (black hair:1.1), (brown hair:1.0), (red hair:1.5), (auburn hair:1.5), (ginger hair:1.4), (warm hair color:1.3), "
            "(navel piercing:1.3), (belly button ring:1.3), (jewel:1.2), "
            "(red blob:1.3), (red mask:1.3), (red face:1.2)"
        ),
    },
    "east_euro_brunette": {
        "label": "East Euro Brunette",
        "char": (
            "1girl, 26, (light skin:1.1), (medium fair complexion:1.0), "
            "eastern european woman, ukrainian woman, "
            "long dark brown hair, brown eyes, defined cheekbones, full lips, "
            "(large natural breasts:1.3), (heavy breasts:1.1), wide hips, curvy body"
        ),
        "neg_char": (
            "(tan skin:1.1), (olive skin:1.1), (very dark skin:1.3), "
            "(blonde hair:1.1), (black hair:0.9), (red hair:1.1), "
            "(navel piercing:1.3), (belly button ring:1.3), (jewel:1.2), "
            "(red blob:1.3), (red mask:1.3), (red face:1.2)"
        ),
    },
    # ── Nordic ────────────────────────────────────────────────────────────────
    "nordic_blonde": {
        "label": "Nordic Blonde",
        "char": (
            "1girl, 23, (very fair skin:1.3), (porcelain skin:1.1), "
            "scandinavian woman, swedish woman, "
            "long straight platinum blonde hair, light blue eyes, sharp jaw, "
            "slim athletic body, (large natural breasts:1.3), (heavy breasts:1.1), wide hips"
        ),
        "neg_char": (
            "(tan skin:1.3), (olive skin:1.3), (dark skin:1.3), "
            "(dark hair:1.2), (brown hair:1.1), (black hair:1.2), (red hair:1.1), (warm skin:1.2)"
        ),
    },
    # ── Mediterranean ─────────────────────────────────────────────────────────
    "mediterranean_brunette": {
        "label": "Mediterranean Brunette",
        "char": (
            "1girl, 26, (light olive skin:1.2), (warm complexion:1.1), "
            "mediterranean woman, italian woman, "
            "long dark wavy hair, dark brown eyes, full lips, strong brows, "
            "(large natural breasts:1.3), (heavy breasts:1.1), hourglass figure, wide hips"
        ),
        "neg_char": (
            "(pale skin:1.2), (fair skin:1.2), (dark brown skin:1.2), "
            "(blonde hair:1.1), (red hair:1.1)"
        ),
    },
    # ── Latina ────────────────────────────────────────────────────────────────
    "latina_curvy": {
        "label": "Latina Curvy",
        "char": (
            "1girl, 25, (warm tan skin:1.3), (golden olive complexion:1.1), "
            "latina woman, hispanic woman, "
            "long dark wavy hair, dark brown eyes, full lips, "
            "(large natural breasts:1.3), (heavy breasts:1.1), (wide hips:1.2), (curvy body:1.1)"
        ),
        "neg_char": (
            "(pale skin:1.2), (fair skin:1.2), (very dark skin:1.2), "
            "(blonde hair:1.1), (blue eyes:1.1)"
        ),
    },
    "latina_athletic": {
        "label": "Latina Athletic",
        "char": (
            "1girl, 23, (warm medium skin:1.2), (sun-kissed olive skin:1.1), "
            "latina woman, colombian woman, "
            "long straight dark hair, dark eyes, defined waist, toned body, "
            "(large natural breasts:1.3), (heavy breasts:1.1), athletic hips"
        ),
        "neg_char": (
            "(pale skin:1.2), (fair skin:1.2), (very dark skin:1.2), "
            "(blonde hair:1.1), (blue eyes:1.1), (overweight:1.1)"
        ),
    },
    "brazilian_bronze": {
        "label": "Brazilian Bronze",
        "char": (
            "1girl, 24, (deep bronze tan:1.3), (warm brown skin:1.1), "
            "brazilian woman, "
            "long dark curly hair, brown eyes, full lips, wide nose, "
            "(large natural breasts:1.3), (heavy breasts:1.1), (wide hips:1.2), big ass"
        ),
        "neg_char": (
            "(pale skin:1.3), (fair skin:1.3), (very dark skin:1.2), "
            "(blonde hair:1.1), (straight hair:1.0)"
        ),
    },
    # ── American ─────────────────────────────────────────────────────────────
    "american_tan": {
        "label": "American Tan",
        "char": (
            "1girl, 25, (warm medium skin:1.2), (tan complexion:1.1), "
            "american woman, "
            "long brown hair, hazel eyes, natural makeup, "
            "(large natural breasts:1.3), (heavy breasts:1.1), wide hips, curvy body"
        ),
        "neg_char": (
            "(pale skin:1.1), (very dark skin:1.2), (blonde hair:0.9), (black hair:0.9)"
        ),
    },
    "american_black": {
        "label": "American Black",
        "char": (
            "1girl, 25, (dark brown skin:1.3), (rich chocolate complexion:1.1), "
            "black woman, african american woman, "
            "long black hair, dark brown eyes, full lips, strong cheekbones, "
            "(large natural breasts:1.3), (heavy breasts:1.1), (wide hips:1.2), curvy body"
        ),
        "neg_char": (
            "(pale skin:1.3), (fair skin:1.3), (light skin:1.2), "
            "(blonde hair:1.2), (blue eyes:1.2)"
        ),
    },
    "mixed_bw": {
        "label": "Mixed Black-White",
        "char": (
            "1girl, 24, (light brown skin:1.2), (warm caramel complexion:1.1), "
            "mixed race woman, biracial woman, "
            "long curly brown hair, hazel eyes, full lips, defined features, "
            "(large natural breasts:1.3), (heavy breasts:1.1), wide hips, curvy body"
        ),
        "neg_char": (
            "(very pale skin:1.2), (very dark skin:1.2), (straight hair:1.0), "
            "(blonde hair:1.1)"
        ),
    },
    # ── East Asian ────────────────────────────────────────────────────────────
    "japanese": {
        "label": "Japanese",
        "char": (
            "1girl, 22, (fair skin:1.2), (light porcelain skin:1.0), "
            "japanese woman, asian woman, "
            "long straight black hair, dark brown eyes, delicate features, small nose, "
            "(large natural breasts:1.3), (heavy breasts:1.1), slim waist, wide hips"
        ),
        "neg_char": (
            # red suppression FIRST — model associates Japanese char with red; position matters in CLIP
            "(red:1.6), (red hair:1.6), (red clothing:1.6), (red lingerie:1.6), "
            "(red blob:1.5), (red mask:1.5), (red face:1.5), (red accessories:1.5), "
            "(red bra:1.5), (red panties:1.5), (red socks:1.5), (red stockings:1.5), "
            "(red paint:1.4), (red bandana:1.4), (red tape:1.4), (red object:1.4), "
            # skin/hair anchors
            "(tan skin:1.2), (dark skin:1.2), (blonde hair:1.2), (curly hair:1.1), "
            "(brown hair:0.9), (western features:1.1), "
            # color artifact suppression
            "(orange:1.3), (yellow tint:1.2), (warm tones:1.2), (orange blob:1.4), (color artifact:1.3), "
            # body art / jewelry
            "(tattoo:1.4), (body art:1.3), (abdominal tattoo:1.3), "
            "(navel piercing:1.3), (belly button ring:1.3)"
        ),
    },
    "korean": {
        "label": "Korean",
        "char": (
            "1girl, 23, (fair skin:1.2), (smooth light complexion:1.0), "
            "korean woman, asian woman, "
            "long straight dark brown hair, almond eyes, defined jawline, soft features, "
            "(large natural breasts:1.3), (heavy breasts:1.1), slim waist, wide hips"
        ),
        "neg_char": (
            "(tan skin:1.1), (dark skin:1.2), (blonde hair:1.2), (curly hair:1.1), "
            "(very dark black hair:0.8)"
        ),
    },
    # ── South Asian ───────────────────────────────────────────────────────────
    "indian_medium": {
        "label": "Indian Medium",
        "char": (
            "1girl, 25, (warm medium brown skin:1.3), (golden brown complexion:1.1), "
            "indian woman, south asian woman, "
            "long straight black hair, dark brown eyes, full lips, defined brows, "
            "(large natural breasts:1.3), (heavy breasts:1.1), wide hips, curvy body"
        ),
        "neg_char": (
            "(pale skin:1.2), (fair skin:1.2), (very dark skin:1.1), "
            "(blonde hair:1.2), (light eyes:1.2)"
        ),
    },
    # ── Middle Eastern ────────────────────────────────────────────────────────
    "middle_eastern": {
        "label": "Middle Eastern",
        "char": (
            "1girl, 25, (warm olive skin:1.2), (golden tan complexion:1.1), "
            "middle eastern woman, arab woman, persian woman, "
            "long wavy dark hair, dark almond eyes, full lips, strong brows, "
            "(large natural breasts:1.3), (heavy breasts:1.1), hourglass figure, wide hips"
        ),
        "neg_char": (
            "(pale skin:1.2), (fair skin:1.2), (very dark skin:1.2), "
            "(blonde hair:1.2), (blue eyes:1.2), (red hair:1.1)"
        ),
    },
    # ── Southeast Asian ───────────────────────────────────────────────────────
    "southeast_asian": {
        "label": "Southeast Asian",
        "char": (
            "1girl, 23, (warm light brown skin:1.2), (golden tan skin:1.1), "
            "southeast asian woman, thai woman, filipino woman, "
            "long straight black hair, dark brown eyes, soft features, small nose, full lips, "
            "(large natural breasts:1.3), (heavy breasts:1.1), slim waist, wide hips"
        ),
        "neg_char": (
            "(pale skin:1.2), (very dark skin:1.2), (blonde hair:1.2), (curly hair:1.1), "
            "(western features:1.1)"
        ),
    },
}

# ── Quality / camera constants ────────────────────────────────────────────────
# R8: BSY Ultra (SDXL) uses natural-language quality tokens, not Pony score_ tags
QUALITY = "masterpiece, best quality, ultra detailed, photorealistic, 8k uhd, raw photo, cinematic lighting, sharp focus, nsfw, explicit"
CAMERA = "photorealistic, raw photo, 50mm lens, natural lighting, candid, indoor"

# R10: removed studio backdrop/softbox from CAMERA — was causing tripod/softbox prop bleed across acts
# Added studio equipment to NEG_BASE to suppress prop camera artifacts
NEG_BASE = (
    "worst quality, low quality, bad anatomy, extra limbs, "
    "bad hands, extra fingers, deformed, ugly, blurry, (anime:1.3), (cartoon:1.3), (illustration:1.3), "
    "(watermark:1.5), (logo:1.4), (text overlay:1.4), (url:1.3), "
    "(perky breasts:1.2), (implants:1.2), (lifted breasts:1.1), "
    "(blurred background:0.9), belly button piercing, navel piercing, "
    "(clothing:1.4), (dressed:1.4), (clothed:1.4), (bikini:1.4), (bra:1.4), "
    "(lingerie:1.3), (bodysuit:1.4), (leotard:1.4), (costume:1.4), "
    "(socks:1.3), (stockings:1.3), (tattoo:1.3), "
    "(crop top:1.3), (hairband:1.3), (headband:1.3), (hoodie:1.3), (shirt:1.2), "
    "(tripod:1.5), (softbox:1.4), (photography studio:1.5), (lighting equipment:1.4), (studio backdrop:1.3), (light stand:1.4), (photography equipment:1.5), (studio lighting equipment:1.4)"
)

# ── Act prompts ───────────────────────────────────────────────────────────────
# R12: doggy removed. 12 acts remain.
ACTS = {
    "dap": {
        "seeds": [4000, 5002],
        "pos": "(full body shot:1.3), (medium shot:1.2), (face visible:1.2), (face turned toward camera:1.4), (making eye contact:1.2), (side view:1.2), double anal penetration, (two cocks in ass:1.4), (double penetration:1.3), gangbang, (three men:1.3), (ass up:1.2), from behind, pendulous breasts hanging, breast ptosis",
        "neg": "single penetration, (one cock:1.4), (one male:1.3), solo penetration, vaginal, fingering, cowgirl, standing, (two women:1.4), (multiple girls:1.4), (overhead view:1.3), (top-down view:1.3), (camera:1.5), (photographer:1.4), (holding camera:1.4), (dslr:1.4), (photography equipment:1.3)",
        "loras": [("subtle-analgape-xl3.safetensors", 0.30, 0.30)],
    },
    "anal": {
        "seeds": [5000, 5002],
        "pos": "(anal sex:1.3), (cock in ass:1.2), anal penetration, prone bone position, lying face down, (ass up:1.2), from behind, rear view, white bed sheets, indoor, pendulous breasts pressed flat, breast ptosis",
        "neg": "double penetration, vaginal, fingering, (cowgirl:1.4), (riding:1.4), (on top:1.3), (reverse cowgirl:1.3), sitting, (outdoor:1.3), (beach:1.3)",
        "loras": [("subtle-analgape-xl3.safetensors", 0.35, 0.35)],
    },
    "missionary": {
        "seeds": [4000, 4003],
        "pos": "missionary position, (vaginal penetration:1.3), cock in pussy, lying on back, (legs spread wide:1.2), face to face, front view, (natural breasts spread to sides:1.1)",
        "neg": "anal, doggy style, double penetration, fingering, (breast ptosis:1.2)",
        "loras": [],
    },
    "cowgirl": {
        "seeds": [4003, 4005],
        "pos": "cowgirl position, (riding cock:1.3), (vaginal penetration:1.2), on top, facing camera, (full body shot:1.1), (bouncing breasts:1.1), natural breasts, white studio floor",
        "neg": "anal, doggy style, reverse cowgirl, fingering, (camera:1.5), (tripod:1.5), props, (breast ptosis:1.1), (bedroom furniture:1.1), (orange:1.3), (couch:1.3), (sofa:1.3), (blue object:1.3), (dildo:1.3), (sex toy:1.2), (balloon:1.3)",
        "loras": [],
    },
    "reverse_cowgirl": {
        "seeds": [5003, 4006],
        "pos": "reverse cowgirl, (riding cock:1.3), (vaginal penetration:1.2), on top, (facing away from camera:1.4), (back to camera:1.4), ass facing camera, (full body rear view:1.3), (bouncing ass:1.1), pendulous breasts hanging, breast ptosis",
        "neg": "anal, doggy style, (cowgirl:1.3), fingering, (facing camera:1.4), (front view:1.4), (holding camera:1.7), (camera in hand:1.6), (dslr camera in hand:1.6), (dslr:1.5), (photographer posing:1.5), (photography studio:1.5), (tripod:1.5), (lighting rig:1.4), (softbox:1.4), (backdrop stand:1.4), (bedroom furniture:1.1), (bodysuit:1.5), (latex:1.4), (leotard:1.4), (pants:1.4), (orange pants:1.4), (jeans:1.3), (shorts:1.2)",
        "loras": [],
    },
    "blowjob": {
        "seeds": [6000, 6001],
        "pos": "(blowjob:1.3), sucking cock, (oral sex:1.2), looking up at camera, kneeling, lips around cock, saliva, pendulous breasts hanging down, breast ptosis",
        "neg": "vaginal, anal, penetration, fingering, (camera:1.5), (tripod:1.5), (photography equipment:1.4), (studio equipment:1.3), (lighting equipment:1.3), props, (teal background:1.3), (cyan background:1.2), (blue background:1.2), (orange background:1.3), (amber background:1.2), (red blob:1.4), (red mask:1.3)",
        "loras": [],
    },
    "titjob": {
        "seeds": [4000, 4003],
        "pos": "(paizuri:1.4), (titjob:1.3), (cock between breasts:1.3), hands pressing breasts together around cock, cock tip above cleavage, (pov shot from above:1.2), breast squeeze, close up of breasts, large breasts wrap around cock, looking up at viewer",
        "neg": "vaginal, anal, penetration, fingering, full body, (standing:1.2), (sitting alone:1.2), no cock visible",
        "loras": [],
    },
    "creampie": {
        "seeds": [4000, 4003],
        "pos": "creampie, (cum dripping from pussy:1.5), (cum leaking:1.4), (semen visible:1.3), (ejaculation inside:1.4), (internal creampie:1.3), (visible creampie:1.3), (exposed pussy:1.3), (uncovered:1.2), afterglow, lying on back, (legs spread wide:1.2), (face visible:1.2), (full body:1.2), (large natural breasts:1.2) in frame, breast ptosis",
        "cfg": 6.5,
        "neg": "anal creampie, double penetration, fingering, belly button piercing, (extreme close up:1.3), (macro:1.3), (no face:1.3), (clothing:1.3), (bikini top:1.3), (bra:1.3), (covered:1.3), (hidden:1.2), (colored blob:1.3), (orange:1.4), (orange clothing:1.4), (orange underwear:1.4), (yellow blob:1.3)",
        "loras": [],
    },
    "facial": {
        "seeds": [6001, 6002],
        "pos": "(facial:1.3), (cum on face:1.3), (cum on breasts:1.2), kneeling, looking at viewer, (open mouth:1.1), tongue out, ahegao, satisfied expression, large natural breasts, breast ptosis, (naked:1.4), (nude:1.3)",
        "neg": "vaginal, anal, penetration, belly button piercing, (cloth:1.3), (rag:1.3), (blindfold:1.3), (face covering:1.3), (red cloth:1.4), (red tape:1.4), (camera:1.5), (dslr:1.4), (photographer:1.4)",
        "loras": [],
    },
    "spitroast": {
        "seeds": [7000, 7001, 7002],
        "pos": "(two men:1.6), (second man penetrating from behind:1.5), (spit roast position:1.5), (man in front standing:1.4), (man directly behind standing:1.4), (cock in mouth oral:1.3), (cock in pussy from behind:1.4), (rear entry vaginal:1.3), (kneeling on hands and knees:1.3), (side view full body:1.4), (both males visible:1.3), (gangbang two males:1.3), pendulous breasts hanging, breast ptosis",
        "neg": "(one male:1.5), (solo male:1.5), (single partner:1.5), (solo blowjob:1.4), anal, double penetration same hole, (oral only:1.4), (no rear partner:1.3), (cowgirl:1.3), (two women:1.3), (2girls:1.3), (red costume:1.3), (masked:1.2)",
        "loras": [],
    },
    "standing_doggy": {
        "seeds": [4000, 4009],
        "pos": "(man standing directly behind woman:1.5), (visible penetration from behind:1.4), (male hips against female buttocks:1.4), (vaginal penetration:1.3), cock in pussy, (standing from behind:1.3), (bent over:1.2), hands on wall, (rear view:1.3), full body, (cock visible from behind:1.3), (male hands on hips:1.2), (male body visible:1.3), (man behind her:1.4), pendulous breasts hanging, breast ptosis",
        "neg": "anal, double penetration, (on bed:1.2), (kneeling:1.2), (on all fours:1.2), (lying down:1.2), fingering, (cowgirl:1.3), (solo:1.5), (woman alone:1.4), (no male:1.4), (no partner:1.3), (clothed male:1.3), (dressed partner:1.2), (red costume:1.3), (suit:1.2), (bodysuit:1.5), (latex:1.4), (orange stockings:1.4)",
        "loras": [],
    },
    "pile_driver": {
        "seeds": [4003, 4005],
        "pos": "(piledriver position:1.4), (legs over shoulders:1.3), (vaginal penetration:1.3), cock in pussy, (man on top:1.4), (male body visible:1.3), lying on back, (ass raised:1.2), deep penetration, front view, face visible, natural breasts pressed to chest",
        "neg": "anal, double penetration, doggy style, (breast ptosis:1.2), (standing:1.2), (sitting:1.2), fingering, (turtleneck:1.4), (orange top:1.4), (sweater:1.3), (knitted:1.2), (dressed:1.4)",
        "loras": [],
    },
}


# ── Generation Run builder ────────────────────────────────────────────────────
def make_run(
    char_key: str,
    act_key: str,
    seed: int,
    session_name: str = "",
    sweep_batch_id: str = "",
) -> GenerationRun:
    """One Generation Run for a character/act/seed. Prompt text is built once here."""
    char = CHARACTERS[char_key]
    act = ACTS[act_key]
    recipe = PromptRecipe(
        quality=QUALITY,
        subject=char["char"],
        act=act["pos"],
        camera=CAMERA,
        negatives=[NEG_BASE, char["neg_char"], act["neg"]],
        extras={"char": char_key},
    )
    positive, negative = recipe.render()
    seed_obj = screening(seed)
    return GenerationRun(
        run_name=f"{char_key}_{act_key}_s{seed_obj.value}",
        checkpoint_path=CKPT,
        positive_prompt=positive,
        negative_prompt=negative,
        seed=seed_obj.value,
        steps=STEPS,
        cfg=act.get("cfg", CFG),
        sampler=SAMPLER,
        scheduler=SCHEDULER,
        width=SIZE[0],
        height=SIZE[1],
        output_prefix=f"{OUT_DIR.name}/{char_key}_{act_key}_s{seed_obj.value}",
        loras=[
            {"name": lo[0], "weight_model": lo[1], "weight_clip": lo[2]}
            for lo in LORAS_ALWAYS + act["loras"]
        ],
        session_name=session_name,
        metadata={
            "char": char_key,
            "act": act_key,
            "prompt_parts": recipe.parts_dict(),
            "seed_role": seed_obj.role,
            **(
                {"sweep_id": "ethnicity_sweep_bsy", "sweep_batch_id": sweep_batch_id}
                if sweep_batch_id
                else {}
            ),
        },
    )


def build_workflow(char_key: str, act_key: str, seed: int) -> dict:
    """API-format graph. Kept for dry-run parity and callers."""
    return build_graph(make_run(char_key, act_key, seed))


def wait_for_comfy(timeout=120):
    print("Waiting for ComfyUI...", end="", flush=True)
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            urllib.request.urlopen(f"{COMFY_URL}/system_stats", timeout=3)
            print(" ready.")
            return True
        except Exception:
            print(".", end="", flush=True)
            time.sleep(3)
    print(" TIMEOUT")
    return False


def _ethnicity_batch_record(batch_id, chars, acts, combos, rows, session_name):
    planned = sum(len(act_seeds) for _, _, act_seeds in combos)
    completed = sum(row["status"] == "completed" and bool(row.get("output_path")) for row in rows)
    failed = sum(row["status"] == "failed" for row in rows)
    unresolved = len(rows) - completed - failed
    return SweepBatchRecord(
        sweep_id="ethnicity_sweep_bsy",
        batch_id=batch_id,
        question="How do the selected ethnicity profile cards render across the chosen act prompts on BSY Ultra?",
        scope=(
            f"{len(chars)} character cards × {len(acts)} acts; {planned} planned runs; "
            f"{len(rows)} Miga rows; {completed} completed with output, {failed} failed, "
            f"{unresolved} unresolved; checkpoint `{CKPT}`; {SIZE[0]}×{SIZE[1]}, {STEPS} steps, "
            f"CFG varies by act (default {CFG}), {SAMPLER}/{SCHEDULER}; session `{session_name}`"
        ),
        runs=tuple(
            SweepBatchRun(
                run_id=int(row["run_id"]),
                label=f"{row['char']} / {row['act']}",
                run_name=row["run_name"],
                seed=int(row["seed"]),
                status=row["status"],
                prompt_id=row.get("prompt_id"),
                output_path=row.get("output_path"),
                workflow_path=row.get("workflow_path"),
            )
            for row in rows
        ),
        evaluator="none recorded; visual review pending",
        rubric="generation capture only; no review rubric applied",
        readout=(
            f"Generation outcomes only: {completed} completed with output, {failed} failed, "
            f"{unresolved} unresolved. No visual findings recorded."
        ),
        claim_and_limits=(
            "This batch establishes which requested generations completed and where their artifacts are. "
            "It does not establish ethnicity fidelity, act success, relative performance, or a keeper."
        ),
        confidence="insufficient for visual or comparative claims; no evaluator review is recorded",
        disposition="generation_recorded; visual_review_pending",
        consolidated_into="none; compare against the owning eth cookbook only after review",
        next_slice=(
            "Review completed outputs by exact Miga ID; record fidelity, counterexamples, and reviewer/rubric. "
            "Then compare with existing eth cookbook cards and choose a held-constant confirmation slice."
        ),
    )


def run(chars, acts, seeds, dry_run=False, session_name: str = "", *, record_miga: bool = False):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if not dry_run and not wait_for_comfy():
        sys.exit(1)

    combos = [(c, a, ACTS[a].get("seeds", seeds)) for c in chars for a in acts]
    total = sum(len(s) for _, _, s in combos)
    batch_id = "ethnicity_sweep_bsy_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    batch_session = session_name or batch_id
    rows = []
    n = 0

    def _one(runs: GenerationRuns | None, char_key: str, act_key: str, seed: int):
        nonlocal n
        n += 1
        gen = make_run(
            char_key,
            act_key,
            seed,
            session_name=batch_session,
            sweep_batch_id=batch_id,
        )
        print(f"\n[{n}/{total}] {gen.run_name}")
        wf = build_graph(gen)
        wf_path = OUT_DIR / f"{gen.run_name}.workflow.json"
        wf_path.write_text(json.dumps(wf, indent=2))
        if runs is None:
            print(f"  [DRY] -> {wf_path.name}")
            return
        handle = runs.submit(gen)
        if handle.prompt_id is None:
            print("  SKIP — queue failed")
        else:
            print(f"  queued {handle.prompt_id}", end="", flush=True)
            result = runs.wait(handle)
            print(" OK" if result.ok else f" FAIL ({result.error or 'timeout'})")
        record = runs.record(handle.run_id)
        rows.append(
            {
                "run_id": handle.run_id,
                "run_name": gen.run_name,
                "char": char_key,
                "act": act_key,
                "seed": seed,
                "status": record.get("status") or "unknown",
                "prompt_id": handle.prompt_id,
                "output_path": record.get("output_path"),
                "workflow_path": str(wf_path.resolve()),
            }
        )

    if dry_run:
        for char_key, act_key, act_seeds in combos:
            for seed in act_seeds:
                _one(None, char_key, act_key, seed)
    else:
        with GenerationRuns(HttpComfyClient(), record_miga=record_miga) as runs:
            for char_key, act_key, act_seeds in combos:
                for seed in act_seeds:
                    _one(runs, char_key, act_key, seed)
        if rows:
            batch_path = _BATCH_ROOT / f"BATCH_{batch_id}.md"
            write_sweep_batch(
                batch_path,
                _ethnicity_batch_record(
                    batch_id, chars, acts, combos, rows, batch_session
                ),
            )
            print(f"[batch record] {batch_path}")
            return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument(
        "--chars",
        nargs="+",
        default=list(CHARACTERS.keys()),
        choices=list(CHARACTERS.keys()),
    )
    p.add_argument(
        "--acts", nargs="+", default=list(ACTS.keys()), choices=list(ACTS.keys())
    )
    p.add_argument("--seeds", nargs="+", type=int, default=BASE_SEEDS)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--session", default="", help="Session name tag stored in miga.db")
    p.add_argument("--miga", action="store_true", help="Persist generation_runs to miga.db")
    args = p.parse_args()
    run(
        args.chars,
        args.acts,
        args.seeds,
        dry_run=args.dry_run,
        session_name=args.session,
        record_miga=args.miga,
    )
