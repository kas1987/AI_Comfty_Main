"""
Eporner Ingest Pipeline
=======================
1. Finds EPORNER*.mp4 in Downloads (optionally filtered by date)
2. Categorizes each video by sexual act using keyword rules
3. Resolves performer/character identity from filename against models.db
4. Moves video → D:/.000_AI_LoRA_Lab/data/training/<category>/videos/
5. Extracts frames → D:/.000_AI_LoRA_Lab/data/training/<category>/refs/
6. Writes _ACT_SUMMARY.txt per category (performer tags + taxonomy + WAN/SDXL/PONY prompts)
7. Indexes frames into scene_taxonomy.db

Usage:
    python eporner_ingest.py               # process all EPORNER vids in Downloads
    python eporner_ingest.py --dry-run     # preview categorization + performer matches, no ops
    python eporner_ingest.py --no-move     # extract only, leave videos in Downloads
    python eporner_ingest.py --days 2      # restrict to files modified in last N days (default 2)
    python eporner_ingest.py --no-db       # skip DB indexing
"""
import argparse, re, shutil, sqlite3, subprocess, sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
from pathlib import Path
from training_paths import SCENE_TAXONOMY_DB, TRAINING_ROOT

# ─── Paths ────────────────────────────────────────────────────────────────────
DOWNLOADS   = Path("C:/Users/kas41/Downloads")

TRAINING    = TRAINING_ROOT
DB_PATH     = SCENE_TAXONOMY_DB
MODELS_DB   = Path("D:/.000_AI/models.db")

# Keywords that indicate a video is a compilation (many act types in one file)
COMPILATION_KEYWORDS = [
    "compilation", "comp ", "comp_", "comp.", "cock hero", "pmv", "goon wall",
    "tribute", "best of", "greatest", "mix", "montage", "mega",
]

# Performer name candidates to try extracting from Eporner title
# Format: "EPORNER.COM - [ID] TITLE (RES).mp4"
_EP_TITLE_PAT = re.compile(r"EPORNER\.COM\s*-\s*\[[A-Za-z0-9]+\]\s*(.+?)\s*\(\d+\)\.mp4$", re.I)
# Looks for "Firstname Lastname" at start of title (before " - " or compilation keyword)
_NAME_LEAD_PAT = re.compile(r"^([A-Z][a-z]+(?:\s+[A-Z][a-z\.]+){1,2})", re.U)

# ─── Act Category Definitions ─────────────────────────────────────────────────
# (category_key, display_name, keywords)
# First match wins. Order matters — more specific before more general.
CATEGORIES = [
    ("cumwalk",            "Cum Walk",                       ["cumwalk", "cum walk", "cum-walk"]),
    ("blowbang_bukkake",   "Blowbang / Bukkake",             ["blowbang", "bukk", "blowb", "ashley adams"]),
    ("cumshot_facial",     "Cumshot / Facial",               ["cumshot", "facial", "facials", "relax cum", "alina lopez", "pornstar letter"]),
    ("doggy",              "Doggy Style",                    ["doggy", "n.v.g."]),
    ("onlyfans",           "OnlyFans / Solo",                ["onlyfans", "c4s", "s6mmer", "cas summer", "hotel"]),
    ("goon",               "Goon / PMV",                    ["goon", "cock hero", "pmv", "tribute"]),
    ("blonde_natural",     "Blonde / Natural Big Tits",      ["blonde", "natural", "big tit"]),
    ("pov",                "POV",                            ["pov", "point of view"]),
    ("cowgirl",            "Cowgirl / Riding",               ["cowgirl", "riding"]),
    ("anal",               "Anal",                           ["anal"]),
    ("misc",               "Miscellaneous",                  []),  # catch-all
]

# ─── Per-Category Taxonomy + Prompts ──────────────────────────────────────────
# Each entry defines:
#   taxonomy  — dict of category → list of terms (aligned to scene_taxonomy_db.py)
#   wan       — Wan 2.2 T2V / I2V prompt (natural language, motion-first)
#   sdxl      — Realistic SDXL prompt (RAW photo style, explicit weights)
#   pony      — PonyRealism / NSFW Pony prompt (score tokens + explicit weights)
#   neg       — Negative prompt (shared or per-act)
#   loras     — Recommended LoRA files
#   notes     — Prompting tips

ACT_DATA: dict[str, dict] = {

    "doggy": {
        "taxonomy": {
            "act_type":           ["doggy_style"],
            "camera_interaction": ["looking_away", "pov_implied"],
            "expression":         ["moaning_pleasure", "orgasm_face"],
            "framing":            ["side_angle", "full_body", "overhead_angle"],
            "scene_context":      ["one_on_one", "studio_pornshoot"],
            "image_quality":      ["sharp_in_focus"],
        },
        "camera_intimacy": "LOW — face typically turned away; overhead angle can improve",
        "act_explicitness": "HIGH — penetration visible from behind",
        "wan": (
            "photorealistic, cinematic video, beautiful woman in doggy style position, "
            "man thrusting vigorously from behind, penetration visible, "
            "woman moaning with open mouth, ass arched up, sheets gripped, "
            "smooth rhythmic motion, bedroom scene, warm professional lighting, 24fps"
        ),
        "sdxl": (
            "RAW photo, masterpiece, 8k uhd, photorealistic, "
            "(doggy style sex:1.4), (explicit vaginal penetration from behind:1.5), "
            "(cock entering pussy from behind clearly visible:1.4), "
            "beautiful woman bent over, ass spread, moaning expression, "
            "(ass arched high:1.2), (penetration depth visible:1.3), "
            "professional pornographic photography, studio lighting, skin texture, sweat"
        ),
        "pony": (
            "score_9, score_8_up, score_7_up, photorealistic, "
            "(doggy position:1.4), (explicit penetration visible from behind:1.5), "
            "(cock fully inside vagina doggy:1.4), "
            "sexy woman bent over ass up, (ass spread:1.2), "
            "moaning pleasure open mouth, (vaginal penetration:1.4), "
            "pornstar quality, studio pornographic lighting"
        ),
        "neg": (
            "score_6, score_5, score_4, worst quality, bad quality, low quality, "
            "sketch, painting, drawing, anime, cartoon, bad anatomy, extra limbs, "
            "blurry, watermark, text, censored, pixelated, soft focus"
        ),
        "loras": [
            "Wan\\acts\\SexBehind.safetensors",
            "Pony\\realism\\Explicit_Photography_Pony.safetensors",
        ],
        "notes": (
            "Doggy frames have low camera intimacy. For prompting: use overhead/side angle "
            "framing cues to get visible penetration. Wan I2V: start from a bent-over pose "
            "reference for best motion. SDXL: explicit penetration weight must be ≥1.4 or "
            "model softens to implied. PONY: add (ass cheeks spread:1.2) for visibility."
        ),
    },

    "blowbang_bukkake": {
        "taxonomy": {
            "act_type":           ["blowbang", "facial_incoming", "blowjob"],
            "camera_interaction": ["direct_eye_contact", "cum_face_camera_look", "looking_at_camera"],
            "expression":         ["laughing_joyful", "moaning_pleasure", "orgasm_face"],
            "framing":            ["close_up_face", "medium_shot_waist_up", "pov_angle"],
            "scene_context":      ["blowbang_multi", "gangbang_3plus"],
            "cum_geometry":       ["cum_in_air", "cum_on_face", "cum_on_tongue", "multi_load_simultaneous",
                                   "facial_incoming", "cock_aimed_face", "cum_stream_thick"],
            "image_quality":      ["sharp_in_focus"],
        },
        "camera_intimacy": "VERY HIGH — direct eye contact, multiple cocks aimed at face, cum landing",
        "act_explicitness": "EXTREME — multiple men, oral, facial cumshots",
        "wan": (
            "photorealistic, cinematic video, blowbang scene, multiple men surrounding woman, "
            "woman kneeling, three to five erect cocks aimed at her face, "
            "woman looking up at camera laughing joyfully, thick cum streams flying, "
            "cum landing on face and open mouth, multi-load simultaneous ejaculation, "
            "studio pornographic lighting, high energy chaotic motion, facial expressions of joy"
        ),
        "sdxl": (
            "RAW photo, masterpiece, 8k uhd, photorealistic, "
            "(blowbang scene:1.4), (multiple erect cocks aimed at face:1.5), "
            "(woman looking at camera with open mouth:1.4), "
            "(thick cum stream mid-flight cum_in_air:1.5), (cum landing on face:1.4), "
            "(cum on tongue:1.3), (laughing joyful expression:1.3), "
            "(four men surrounding kneeling woman:1.3), "
            "professional pornographic studio lighting, skin texture, realistic cum physics"
        ),
        "pony": (
            "score_9, score_8_up, score_7_up, photorealistic, "
            "(blowbang:1.5), (multiple cocks aimed at face:1.5), "
            "(direct eye contact looking at camera:1.4), "
            "(thick white cum in air mid-flight:1.5), (cum on face:1.4), "
            "(cum on tongue open mouth:1.4), (laughing smiling:1.3), "
            "(multi_load_simultaneous:1.4), (4 men surrounding woman:1.3), "
            "studio pornographic lighting, facial cumshot, cum dripping"
        ),
        "neg": (
            "score_6, score_5, score_4, worst quality, bad quality, low quality, "
            "sketch, painting, drawing, anime, cartoon, bad anatomy, extra fingers, "
            "blurry, watermark, text, censored, pixelated, dry cum, painted cum"
        ),
        "loras": [
            "Wan\\acts\\CowboyBukkake.safetensors",
            "Pony\\fluid\\PornMaster-cum-sdxl-V2-lora.safetensors",
            "SDXL\\Facial_Cumshot_v1.safetensors",
        ],
        "notes": (
            "Highest camera intimacy category. Key signal: direct eye contact while cocks aimed. "
            "Wan: start from a kneeling-facing-camera reference image, motion = men stepping in. "
            "SDXL/PONY: cum_in_air term is critical — without it model generates post-load only. "
            "multi_load_simultaneous doubles intimacy score. Ashley Adams HardX is the gold "
            "standard reference — all frames from that video are premium training material."
        ),
    },

    "cumshot_facial": {
        "taxonomy": {
            "act_type":           ["facial_cumshot", "facial_incoming"],
            "camera_interaction": ["direct_eye_contact", "cum_face_camera_look", "laughing_at_camera"],
            "expression":         ["laughing_joyful", "smiling_happy", "orgasm_face"],
            "framing":            ["close_up_face", "medium_shot_waist_up"],
            "scene_context":      ["one_on_one", "studio_pornshoot"],
            "cum_geometry":       ["cum_on_face", "cum_drip", "cum_on_chin", "cum_stream_thick",
                                   "covered_heavy", "cum_in_air", "cum_landing"],
            "image_quality":      ["sharp_in_focus", "high_resolution"],
        },
        "camera_intimacy": "HIGH — face toward camera, cum landing, joyful expression",
        "act_explicitness": "HIGH — explicit facial cumshot",
        "wan": (
            "photorealistic, cinematic video, close-up facial cumshot, "
            "man ejaculating thick white cum onto woman's face, "
            "woman looking at camera laughing and smiling, mouth open catching cum, "
            "cum dripping from chin and cheeks, thick cum stream in motion, "
            "warm studio lighting, beautiful woman reaction shot, intimate camera distance"
        ),
        "sdxl": (
            "RAW photo, masterpiece, 8k uhd, photorealistic, "
            "(facial cumshot:1.5), (thick white cum on face:1.5), "
            "(cum dripping from chin:1.3), (cum stream mid-flight:1.4), "
            "(woman looking at camera smiling laughing:1.4), (open mouth:1.3), "
            "(cum on cheeks forehead nose:1.3), (close up portrait:1.2), "
            "professional pornographic lighting, skin texture, realistic semen physics"
        ),
        "pony": (
            "score_9, score_8_up, score_7_up, photorealistic, "
            "(facial_cumshot:1.5), (cum on face:1.5), (cum dripping:1.3), "
            "(direct_eye_contact looking at camera:1.4), (laughing joyful:1.4), "
            "(cum stream thick white:1.4), (cum_in_air:1.3), "
            "(open mouth cum on tongue:1.3), (close up face:1.2), "
            "pornstar quality, studio lighting, skin pores visible"
        ),
        "neg": (
            "score_6, score_5, score_4, worst quality, bad quality, low quality, "
            "sketch, painting, drawing, anime, cartoon, bad anatomy, "
            "blurry, watermark, text, censored, pixelated, dry cum, painted cum, "
            "abstract, stylized"
        ),
        "loras": [
            "SDXL\\Facial_Cumshot_v1.safetensors",
            "Pony\\fluid\\PornMaster-cum-sdxl-V2-lora.safetensors",
        ],
        "notes": (
            "Compilations (Alina Lopez, Pornstar Letter K, Relax Cumshot) yield diverse facial "
            "references — vary in cum volume, expression, and framing. Use scene_taxonomy_db.py "
            "--top 20 --cat cumshot_facial to find best-scoring frames after manual tagging. "
            "The cum_in_air frames are rarest and most valuable for training fluid physics. "
            "Artemis Carmona CumwalkCumshot has both facial and cumwalk frames — run "
            "--cat cumwalk separately for the walk sequences."
        ),
    },

    "cumwalk": {
        "taxonomy": {
            "act_type":           ["facial_cumshot"],
            "camera_interaction": ["looking_at_camera", "laughing_at_camera", "direct_eye_contact"],
            "expression":         ["laughing_joyful", "smiling_happy"],
            "framing":            ["full_body", "medium_shot_waist_up"],
            "scene_context":      ["cum_walk", "public_bukakke", "natural_lighting"],
            "cum_geometry":       ["covered_heavy", "cum_on_face", "cum_drip", "cum_smeared"],
            "image_quality":      ["sharp_in_focus"],
        },
        "camera_intimacy": "VERY HIGH — walking toward camera, heavily covered, laughing",
        "act_explicitness": "EXTREME — public cum-covered",
        "wan": (
            "photorealistic, cinematic video, woman walking through public space, "
            "face and body heavily covered in white cum, laughing and smiling at camera, "
            "cum dripping from face chin hair, confident walking motion toward camera, "
            "natural outdoor or corridor lighting, full body shot, voyeuristic framing"
        ),
        "sdxl": (
            "RAW photo, masterpiece, 8k uhd, photorealistic, "
            "(cum walk:1.5), (heavily covered in cum:1.5), (cum on face dripping:1.4), "
            "(woman smiling laughing at camera:1.4), (full body walking shot:1.3), "
            "(cum in hair cum on chest:1.3), (public setting:1.2), "
            "natural lighting, candid photography style, skin texture"
        ),
        "pony": (
            "score_9, score_8_up, score_7_up, photorealistic, "
            "(cum_walk:1.5), (covered_heavy:1.5), (cum on face cum dripping:1.4), "
            "(laughing_joyful direct_eye_contact:1.4), (full body:1.3), "
            "(public setting walking:1.2), (cum smeared across face:1.3), "
            "pornstar quality, natural lighting"
        ),
        "neg": (
            "score_6, score_5, score_4, worst quality, bad quality, low quality, "
            "sketch, painting, drawing, anime, cartoon, bad anatomy, "
            "blurry, watermark, text, censored, pixelated, dry, clean face"
        ),
        "loras": [
            "Pony\\fluid\\PornMaster-cum-sdxl-V2-lora.safetensors",
            "SDXL\\Facial_Cumshot_v1.safetensors",
        ],
        "notes": (
            "Rarest and highest-scoring category for camera intimacy. The 'walking toward camera "
            "covered in cum laughing' composition scores 10/10 camera intimacy. Artemis Carmona "
            "video is the primary source. For Wan I2V: reference image = cum-covered close-up, "
            "motion = pull back to reveal walking full body. SDXL/PONY: covered_heavy is the "
            "key differentiator from regular facial — always include it."
        ),
    },

    "onlyfans": {
        "taxonomy": {
            "act_type":           ["cowgirl_riding", "blowjob", "nude_posed"],
            "camera_interaction": ["direct_eye_contact", "looking_at_camera", "pov_implied"],
            "expression":         ["sultry_seductive", "smiling_happy", "moaning_pleasure"],
            "framing":            ["close_up_face", "medium_shot_waist_up", "full_body", "pov_angle"],
            "scene_context":      ["solo_woman", "one_on_one", "natural_lighting", "studio_pornshoot"],
            "image_quality":      ["sharp_in_focus", "high_resolution"],
        },
        "camera_intimacy": "HIGH — direct to camera, intimate solo/POV framing",
        "act_explicitness": "MEDIUM-HIGH — varies by creator; Cas Summer tends explicit",
        "wan": (
            "photorealistic, cinematic video, intimate OnlyFans-style content, "
            "beautiful woman looking directly at camera with seductive expression, "
            "close intimate framing, natural lighting or ring light, "
            "slow sensual movement, bedroom or hotel setting, "
            "high quality creator content feel"
        ),
        "sdxl": (
            "RAW photo, masterpiece, 8k uhd, photorealistic, "
            "(onlyfans style intimate:1.3), (direct eye contact looking at camera:1.4), "
            "(beautiful woman sultry seductive:1.3), (natural lighting:1.2), "
            "(close intimate framing:1.3), (nude or lingerie:1.2), "
            "high quality photography, skin texture, natural imperfections"
        ),
        "pony": (
            "score_9, score_8_up, score_7_up, photorealistic, "
            "(direct_eye_contact:1.4), (sultry_seductive:1.3), "
            "(onlyfans intimate creator content:1.3), (natural lighting:1.2), "
            "(close up face or medium shot:1.2), (nude solo:1.2), "
            "high quality, skin texture, natural beauty"
        ),
        "neg": (
            "score_6, score_5, score_4, worst quality, bad quality, low quality, "
            "sketch, painting, drawing, anime, cartoon, bad anatomy, "
            "blurry, watermark, text, censored, pixelated, studio pornographic"
        ),
        "loras": [
            "Pony\\realism\\Explicit_Photography_Pony.safetensors",
        ],
        "notes": (
            "Cas Summer (UALOtvqcOYk Hotel 4k + Lh25KHL6O71 OnlyFans) provides high-quality "
            "solo and duo content. The 4K sources yield excellent close-up face references. "
            "Primary use: face/expression training data and intimate camera-look references. "
            "Hotel 4k frames are excellent for natural-lighting LORA training."
        ),
    },

    "goon": {
        "taxonomy": {
            "act_type":           ["nude_posed", "cowgirl_riding", "blowjob"],
            "camera_interaction": ["pov_implied", "looking_at_camera"],
            "expression":         ["sultry_seductive", "moaning_pleasure"],
            "framing":            ["close_up_face", "medium_shot_waist_up", "full_body"],
            "scene_context":      ["solo_woman", "studio_pornshoot"],
            "image_quality":      ["sharp_in_focus"],
        },
        "camera_intimacy": "MEDIUM — compilation/PMV style, varied angles",
        "act_explicitness": "HIGH — explicit content edited to music",
        "wan": (
            "photorealistic, cinematic compilation style, "
            "explicit sexual content montage, rhythm-driven motion, "
            "close-up intimate shots, varied positions and angles, "
            "high energy pornographic content"
        ),
        "sdxl": (
            "RAW photo, masterpiece, 8k uhd, photorealistic, "
            "(explicit pornographic:1.4), (nude woman:1.3), "
            "(direct eye contact:1.3), (sultry seductive:1.3), "
            "professional pornographic photography, studio lighting"
        ),
        "pony": (
            "score_9, score_8_up, score_7_up, photorealistic, "
            "(explicit:1.4), (nude:1.3), (sultry_seductive:1.3), "
            "(direct_eye_contact:1.3), pornstar quality"
        ),
        "neg": (
            "score_6, score_5, score_4, worst quality, bad quality, low quality, "
            "sketch, painting, drawing, anime, cartoon, blurry, watermark, text, censored"
        ),
        "loras": [
            "Pony\\realism\\Explicit_Photography_Pony.safetensors",
        ],
        "notes": (
            "Goon Wall and Cock Hero compilations are PMV-style — expect fast cuts, overlay text, "
            "and transition frames. Frame interval is set to 8s minimum to avoid text overlays. "
            "Filter out low-resolution frames (< 80KB) from these sources as they're often "
            "transition/beat-sync frames. Best used for variety in pose/expression references "
            "rather than fluid or act-specific training."
        ),
    },

    "blonde_natural": {
        "taxonomy": {
            "act_type":           ["cowgirl_riding", "doggy_style", "nude_posed"],
            "camera_interaction": ["looking_at_camera", "direct_eye_contact", "pov_implied"],
            "expression":         ["moaning_pleasure", "smiling_happy", "sultry_seductive"],
            "framing":            ["medium_shot_waist_up", "full_body", "close_up_face"],
            "scene_context":      ["one_on_one", "studio_pornshoot", "natural_lighting"],
            "image_quality":      ["sharp_in_focus", "high_resolution"],
        },
        "camera_intimacy": "MEDIUM-HIGH — natural blonde aesthetic, varied",
        "act_explicitness": "HIGH",
        "wan": (
            "photorealistic, cinematic video, beautiful natural blonde woman, "
            "large natural breasts bouncing, explicit sex scene, "
            "warm natural lighting, bedroom or studio setting, "
            "smooth motion, skin texture visible, 24fps"
        ),
        "sdxl": (
            "RAW photo, masterpiece, 8k uhd, photorealistic, "
            "(natural blonde:1.3), (large natural breasts:1.4), (natural sag:1.2), "
            "(explicit sex:1.4), (vaginal penetration:1.3), "
            "(beautiful face:1.2), (looking at camera:1.3), "
            "professional pornographic photography, warm studio lighting, skin texture"
        ),
        "pony": (
            "score_9, score_8_up, score_7_up, photorealistic, "
            "(natural blonde:1.3), (large natural breasts:1.4), (natural_sag:1.2), "
            "(explicit penetration:1.4), (moaning pleasure:1.3), "
            "pornstar quality, studio lighting, skin pores"
        ),
        "neg": (
            "score_6, score_5, score_4, worst quality, bad quality, low quality, "
            "sketch, painting, drawing, anime, cartoon, bad anatomy, fake breasts, "
            "blurry, watermark, text, censored, pixelated, implants"
        ),
        "loras": [
            "Pony\\anatomy\\LargeBreasts_By_Stable_Yogi_PD_V1.safetensors",
            "Pony\\realism\\Explicit_Photography_Pony.safetensors",
        ],
        "notes": (
            "Natural breasts LORA (LargeBreasts_By_Stable_Yogi) at 0.6-0.8 strength works best "
            "here. 'Hot blonde ass xxxxx' and 'All Natural Big Tits Blonde Cas Summer' are the "
            "source videos. Cas Summer also appears in the onlyfans category — cross-reference "
            "for face consistency training. Add (natural_sag:1.2) to avoid fake implant look."
        ),
    },

    "misc": {
        "taxonomy": {
            "act_type":           ["nude_posed"],
            "camera_interaction": ["looking_at_camera"],
            "expression":         ["neutral"],
            "framing":            ["full_body"],
            "scene_context":      ["studio_pornshoot"],
            "image_quality":      ["sharp_in_focus"],
        },
        "camera_intimacy": "VARIABLE",
        "act_explicitness": "VARIABLE",
        "wan": (
            "photorealistic, cinematic, explicit sexual content, "
            "professional pornographic quality, studio lighting"
        ),
        "sdxl": (
            "RAW photo, masterpiece, 8k uhd, photorealistic, "
            "(explicit:1.4), (nude:1.3), professional pornographic photography"
        ),
        "pony": (
            "score_9, score_8_up, score_7_up, photorealistic, "
            "(explicit:1.4), pornstar quality, studio lighting"
        ),
        "neg": (
            "score_6, score_5, score_4, worst quality, bad quality, low quality, "
            "sketch, painting, drawing, anime, cartoon, blurry, watermark, text, censored"
        ),
        "loras": [
            "Pony\\realism\\Explicit_Photography_Pony.safetensors",
        ],
        "notes": "Review and manually recategorize misc frames using scene_taxonomy_db.py --tag",
    },
}

# Default for categories not in ACT_DATA
_DEFAULT_ACT = ACT_DATA["misc"]

# ─── Performer Resolution ─────────────────────────────────────────────────────

def is_compilation(filename: str) -> bool:
    low = filename.lower()
    return any(kw in low for kw in COMPILATION_KEYWORDS)


def extract_title_from_filename(filename: str) -> str | None:
    m = _EP_TITLE_PAT.match(filename)
    return m.group(1).strip() if m else None


def extract_name_candidate(title: str) -> str | None:
    """Try to extract a 'Firstname Lastname' at the start of a title string."""
    # Strip anything after " - " first (e.g. "Artemis Carmona - CumwalkCumshot...")
    name_part = title.split(" - ")[0].strip()
    m = _NAME_LEAD_PAT.match(name_part)
    return m.group(1).strip() if m else None


def _normalize(s: str) -> str:
    return s.lower().replace(" ", "_").replace(".", "").rstrip("_")


def build_model_index(models_db: Path) -> dict:
    """Returns {normalized_key: (model_id, model_name, extra_fields_dict)}."""
    if not models_db.exists():
        return {}
    index = {}
    conn = sqlite3.connect(str(models_db))
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    # Discover available columns dynamically
    cols = [r[1] for r in c.execute("PRAGMA table_info(models)").fetchall()]
    select_cols = "model_id, model_name, model_slug"
    extra_cols  = [col for col in cols if col not in ("model_id", "model_name", "model_slug")]
    if extra_cols:
        select_cols += ", " + ", ".join(extra_cols)

    for row in c.execute(f"SELECT {select_cols} FROM models").fetchall():
        mid   = row["model_id"]
        mname = row["model_name"]
        mslug = row["model_slug"] if "model_slug" in row.keys() else None
        extra = {col: row[col] for col in extra_cols if row[col] is not None}

        for key in [_normalize(mname), mslug.lower().rstrip("_") if mslug else None]:
            if key:
                index[key] = (mid, mname, extra)

    # Aliases
    alias_tbl = c.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='aliases'"
    ).fetchone()
    if alias_tbl:
        for row in c.execute("SELECT model_id, alias_name FROM aliases").fetchall():
            mid, alias = row
            canonical_row = c.execute(
                "SELECT model_name FROM models WHERE model_id=?", (mid,)
            ).fetchone()
            if canonical_row:
                norm = _normalize(alias)
                if norm not in index:
                    index[norm] = (mid, canonical_row[0], {})

    conn.close()
    return index


def resolve_performer(title: str, index: dict) -> tuple[int | None, str | None, dict, float]:
    """Returns (model_id, model_name, extra_fields, confidence). All None on no match."""
    if not index:
        return None, None, {}, 0.0
    candidate = extract_name_candidate(title)
    if not candidate:
        return None, None, {}, 0.0

    norm = _normalize(candidate)

    # Exact
    if norm in index:
        mid, mname, extra = index[norm]
        return mid, mname, extra, 1.0

    # Prefix match (≥8 chars overlap)
    best = (None, None, {}, 0.0)
    for key, (mid, mname, extra) in index.items():
        olen = min(len(norm), len(key))
        if olen < 8:
            continue
        if norm[:olen] == key[:olen]:
            conf = olen / max(len(norm), len(key))
            if conf > best[3]:
                best = (mid, mname, extra, round(conf, 3))

    return best


# ─── DB Schema (mirrors scene_taxonomy_db.py) ─────────────────────────────────
SCHEMA = """
CREATE TABLE IF NOT EXISTS taxonomy_category (
    category_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT UNIQUE NOT NULL,
    description   TEXT
);
CREATE TABLE IF NOT EXISTS taxonomy_term (
    term_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    category_id   INTEGER NOT NULL REFERENCES taxonomy_category(category_id),
    term          TEXT NOT NULL,
    description   TEXT,
    priority      INTEGER DEFAULT 0,
    UNIQUE(category_id, term)
);
CREATE TABLE IF NOT EXISTS ref_frame (
    frame_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    path          TEXT UNIQUE NOT NULL,
    filename      TEXT NOT NULL,
    source_video  TEXT,
    act_category  TEXT,
    timestamp_s   REAL,
    file_size_kb  INTEGER,
    indexed_at    TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS frame_score (
    frame_id          INTEGER PRIMARY KEY REFERENCES ref_frame(frame_id),
    camera_intimacy   REAL DEFAULT 0,
    act_explicitness  REAL DEFAULT 0,
    expression_score  REAL DEFAULT 0,
    image_quality     REAL DEFAULT 0,
    total_score       REAL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_frame_act  ON ref_frame(act_category);
"""


# ─── Helpers ──────────────────────────────────────────────────────────────────

def categorize(filename: str) -> str:
    name_lower = filename.lower()
    for cat_key, _, keywords in CATEGORIES:
        if not keywords:
            return cat_key
        if any(kw in name_lower for kw in keywords):
            return cat_key
    return "misc"


def get_duration(path: Path) -> float:
    r = subprocess.run(
        ["ffprobe", "-v", "quiet", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(path)],
        capture_output=True, text=True
    )
    try:
        return float(r.stdout.strip().split("\n")[0])
    except Exception:
        return 0.0


def frame_interval(duration_s: float) -> float | None:
    if duration_s > 2000:  return 25.0
    if duration_s > 1000:  return 15.0
    if duration_s > 300:   return 8.0
    if duration_s > 30:    return 4.0
    return None  # short: fixed 3-frame spread


def extract_frames(mp4: Path, refs_dir: Path) -> int:
    duration = get_duration(mp4)
    if duration <= 0:
        return 0
    refs_dir.mkdir(parents=True, exist_ok=True)
    stem = re.sub(r"[^\w\-]", "_", mp4.stem)[:50]
    interval = frame_interval(duration)
    timestamps = (
        [duration * p for p in (0.2, 0.5, 0.8)]
        if interval is None
        else [i for i in range(int(interval), int(duration) - 1, int(interval))]
    )
    extracted = 0
    for t in timestamps:
        out = refs_dir / f"{stem}_t{int(t):05d}.jpg"
        if out.exists():
            extracted += 1
            continue
        r = subprocess.run(
            ["ffmpeg", "-ss", str(t), "-i", str(mp4),
             "-frames:v", "1", "-update", "1", "-q:v", "2",
             "-vf", "scale=768:-2", str(out), "-y"],
            capture_output=True
        )
        if r.returncode == 0 and out.exists():
            extracted += 1
    return extracted


def db_index_frames(refs_dir: Path, category: str):
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.executescript(SCHEMA)
    cur = conn.cursor()
    inserted = 0
    for frame in sorted(refs_dir.glob("*.jpg")):
        size_kb = frame.stat().st_size // 1024
        ts_match = re.search(r"_t(\d+)", frame.stem)
        ts = float(ts_match.group(1)) if ts_match else None
        cur.execute(
            "INSERT OR IGNORE INTO ref_frame (path, filename, source_video, act_category, timestamp_s, file_size_kb) VALUES (?,?,?,?,?,?)",
            (str(frame), frame.name, refs_dir.parent.name, category, ts, size_kb)
        )
        if cur.lastrowid:
            cur.execute("INSERT OR IGNORE INTO frame_score (frame_id) VALUES (?)", (cur.lastrowid,))
            inserted += 1
    conn.commit()
    conn.close()
    return inserted


def write_act_summary(
    category: str,
    cat_dir: Path,
    videos: list[Path],
    frame_counts: dict[str, int],
    performers: dict[str, tuple],   # video.name → (model_id, model_name, extra, conf)
):
    data = ACT_DATA.get(category, _DEFAULT_ACT)
    cat_display = next((d for k, d, _ in CATEGORIES if k == category), category)
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")

    # Compilation detection — any video in this batch flagged as compilation?
    comp_videos    = [v for v in videos if is_compilation(v.name)]
    has_compilations = bool(comp_videos)

    # Unique resolved performers across all videos in this category
    seen_models: dict[int, tuple] = {}  # model_id → (model_name, extra, conf)
    for v in videos:
        mid, mname, extra, conf = performers.get(v.name, (None, None, {}, 0.0))
        if mid and mid not in seen_models:
            seen_models[mid] = (mname, extra, conf)

    lines = [
        "=" * 70,
        f"ACT REFERENCE SUMMARY — {cat_display.upper()}",
        f"Generated: {ts}",
        "=" * 70,
    ]

    # ── SECTION 1: PERFORMERS (first — highest priority tag) ──────────────────
    lines += ["", "## PERFORMERS (model_identity — primary tag)"]
    if seen_models:
        for mid, (mname, extra, conf) in seen_models.items():
            conf_label = "exact" if conf == 1.0 else f"partial ({conf:.0%})"
            lines.append(f"  model_id={mid}  name={mname!r}  match={conf_label}")
            # Surface key metadata if available
            for field in ("nationality", "hair_color", "measurements", "cup_size",
                          "height_cm", "weight_kg", "active_since", "ethnicity"):
                if extra.get(field):
                    lines.append(f"    {field}: {extra[field]}")
            lines.append(f"    scraped_profile: E:\\scraped_models\\{mname.replace(' ', '_')}")
            lines.append(f"    tag_string:      model:{mname}")
    else:
        lines.append("  [NO MATCH IN models.db — manual identification required]")
        lines.append("  Run: python model_frame_linker.py --run  after DB index to attempt auto-link")

    # ── SECTION 2: COMPILATION WARNING ────────────────────────────────────────
    if has_compilations:
        lines += [
            "",
            "## ⚠ COMPILATION VIDEOS — MULTI-ACT REVIEW REQUIRED",
            "  These videos contain multiple act types in a single file.",
            "  Extracted frames are initially tagged with this category only.",
            "  Individual frames MUST be reviewed and re-tagged via scene_taxonomy_db.py.",
            "",
            "  Compilation sources in this batch:",
        ]
        for v in comp_videos:
            lines.append(f"    {v.name}")
        lines += [
            "",
            "  Workflow for compilations:",
            "    1. Browse: start D:\\.000_AI\\training\\" + category + "\\refs",
            "    2. Tag:    python scene_taxonomy_db.py --tag <frame_filename> <term> [<term>...]",
            "    3. Re-org: manually copy frames to act-specific subfolders as needed",
            "    4. Score:  python scene_taxonomy_db.py --top 50 --cat " + category,
        ]

    # ── SECTION 3: TAXONOMY TAGS ──────────────────────────────────────────────
    lines += [
        "",
        "## TAXONOMY TAGS (scene_taxonomy_db.py terms)",
        f"  Camera Intimacy:  {data['camera_intimacy']}",
        f"  Act Explicitness: {data['act_explicitness']}",
        "",
    ]
    for tax_cat, terms in data["taxonomy"].items():
        lines.append(f"  {tax_cat:22s}: {', '.join(terms)}")

    # ── SECTION 4: SOURCE VIDEOS ──────────────────────────────────────────────
    lines += ["", "## SOURCE VIDEOS (this batch)"]
    for v in videos:
        count = frame_counts.get(v.name, 0)
        mid, mname, _, conf = performers.get(v.name, (None, None, {}, 0.0))
        perf_label = f"  [{mname}]" if mname else "  [performer unknown]"
        comp_label = "  ★ COMPILATION" if is_compilation(v.name) else ""
        lines.append(f"  [{count:4d} frames]{perf_label}{comp_label}")
        lines.append(f"    {v.name}")

    # ── SECTION 5: PROMPTS ────────────────────────────────────────────────────
    # Build performer-aware prefix for prompts
    perf_prefix = ""
    if seen_models:
        names = [mname for mname, _, _ in seen_models.values()]
        perf_prefix = f"({', '.join(names)}:1.2), "

    lines += [
        "",
        "=" * 70,
        "## WAN PROMPT (Wan 2.2 T2V / I2V)",
        "=" * 70,
        perf_prefix + data["wan"],
        "",
        "=" * 70,
        "## SDXL PROMPT (Realistic SDXL / uberRealisticPornMerge / pornmasterPro)",
        "=" * 70,
        perf_prefix + data["sdxl"],
        "",
        "## SDXL NEGATIVE",
        data["neg"],
        "",
        "=" * 70,
        "## PONY PROMPT (ponyRealism_V2 / uberRealisticPornMerge Pony)",
        "=" * 70,
        perf_prefix + data["pony"],
        "",
        "## PONY NEGATIVE",
        data["neg"],
        "",
        "=" * 70,
        "## RECOMMENDED LoRAs",
        "=" * 70,
    ]
    for lora in data["loras"]:
        lines.append(f"  {lora}")

    lines += [
        "",
        "=" * 70,
        "## PROMPTING NOTES",
        "=" * 70,
        data["notes"],
        "",
        "=" * 70,
        "## DATABASE COMMANDS",
        "=" * 70,
        f"  DB:        {SCENE_TAXONOMY_DB}",
        f"  Index:     python scene_taxonomy_db.py --build",
        f"  Stats:     python scene_taxonomy_db.py --stats",
        f"  Top frames:python scene_taxonomy_db.py --top 20 --cat {category}",
        f"  Tag frame: python scene_taxonomy_db.py --tag <filename_fragment> <term> [<term>...]",
        f"  Link perfs:python model_frame_linker.py --run",
        f"  List perf: python model_frame_linker.py --list \"<model_name>\"",
        f"  Refs dir:  {cat_dir / 'refs'}",
        "",
    ]
    out_path = cat_dir / "_ACT_SUMMARY.txt"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Eporner ingest pipeline")
    parser.add_argument("--dry-run",  action="store_true", help="Preview only, no file operations")
    parser.add_argument("--no-move",  action="store_true", help="Extract only, leave videos in Downloads")
    parser.add_argument("--no-db",    action="store_true", help="Skip DB indexing")
    parser.add_argument("--days",     type=int, default=2,  help="Only process files modified in last N days (default 2)")
    parser.add_argument("--workers",  type=int, default=3,  help="Parallel extraction workers (default 3)")
    args = parser.parse_args()

    cutoff = datetime.now() - timedelta(days=args.days)
    all_vids = list(DOWNLOADS.glob("EPORNER*.mp4"))
    recent   = [v for v in all_vids if datetime.fromtimestamp(v.stat().st_mtime) >= cutoff]

    if not recent:
        print(f"No EPORNER*.mp4 files found in Downloads modified in last {args.days} days.")
        print(f"  Total EPORNER vids found: {len(all_vids)}")
        print("  Use --days N to expand the window.")
        sys.exit(0)

    # Group by category
    by_cat: dict[str, list[Path]] = {}
    for v in recent:
        cat = categorize(v.name)
        by_cat.setdefault(cat, []).append(v)

    # Build performer index once
    model_index = build_model_index(MODELS_DB)
    if model_index:
        print(f"  models.db: {len(model_index)} keys loaded from {MODELS_DB.name}")
    else:
        print(f"  models.db: NOT FOUND at {MODELS_DB} — performer tags will be skipped")

    # Resolve performer for each video
    video_performers: dict[str, tuple] = {}  # video.name → (model_id, model_name, extra, conf)
    for v in recent:
        title = extract_title_from_filename(v.name)
        if title:
            mid, mname, extra, conf = resolve_performer(title, model_index)
            video_performers[v.name] = (mid, mname, extra, conf)
        else:
            video_performers[v.name] = (None, None, {}, 0.0)

    print(f"\n{'='*60}")
    print(f"  EPORNER INGEST — {len(recent)} videos → {len(by_cat)} categories")
    print(f"{'='*60}")
    for cat, vids in sorted(by_cat.items()):
        display = next((d for k, d, _ in CATEGORIES if k == cat), cat)
        print(f"  {display:28s}: {len(vids)} video(s)")
        for v in vids:
            mid, mname, _, conf = video_performers.get(v.name, (None, None, {}, 0.0))
            comp_flag = " ★COMP" if is_compilation(v.name) else ""
            perf_flag = f" [{mname} {conf:.0%}]" if mname else " [performer?]"
            print(f"      {v.name[:60]}{comp_flag}{perf_flag}")

    if args.dry_run:
        print("\n[dry-run] No files moved or extracted.")
        return

    print()
    frame_counts: dict[str, dict[str, int]] = {}  # cat → {video_name: count}

    def process_video(v: Path, cat: str) -> tuple[str, str, int]:
        cat_dir  = TRAINING / cat
        refs_dir = cat_dir / "refs"
        vids_dir = cat_dir / "videos"

        dest = vids_dir / v.name
        if not args.no_move and not dest.exists():
            vids_dir.mkdir(parents=True, exist_ok=True)
            shutil.move(str(v), str(dest))
            src = dest
        else:
            src = v

        count = extract_frames(src, refs_dir)
        return cat, v.name, count

    tasks = [(v, cat) for cat, vids in by_cat.items() for v in vids]
    total = len(tasks)
    done  = 0

    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futures = {ex.submit(process_video, v, cat): (v, cat) for v, cat in tasks}
        for fut in as_completed(futures):
            cat, vname, count = fut.result()
            frame_counts.setdefault(cat, {})[vname] = count
            done += 1
            display = next((d for k, d, _ in CATEGORIES if k == cat), cat)
            print(f"  [{done:2d}/{total}] {display:28s} {count:4d} frames ← {vname[:55]}")

    # Write summaries + index DB
    print()
    for cat, vids in by_cat.items():
        cat_dir = TRAINING / cat
        summary_path = write_act_summary(
            cat, cat_dir, vids,
            frame_counts.get(cat, {}),
            video_performers,
        )
        print(f"  [summary] {summary_path}")

        if not args.no_db:
            refs_dir = cat_dir / "refs"
            if refs_dir.exists():
                n = db_index_frames(refs_dir, cat)
                print(f"  [db]      +{n} frames indexed → scene_taxonomy.db  ({cat})")

    print(f"\n{'='*60}")
    print("  COMPLETE")
    print(f"{'='*60}")
    print(f"  Training root:  {TRAINING}")
    print(f"  Database:       {DB_PATH}")
    print()
    print("  Next steps:")
    print("    python scene_taxonomy_db.py --stats")
    print("    python scene_taxonomy_db.py --top 20 --cat cumshot_facial")
    print("    python scene_taxonomy_db.py --tag <filename_fragment> <term> [<term>...]")
    print()
    print("  To manually review best frames per category:")
    for cat in by_cat:
        print(f"    start D:\\.000_AI\\training\\{cat}\\refs")


if __name__ == "__main__":
    main()
