"""
Retired 2026-10-28. See D:\\.000_AI\\Models\\VIDEO.md.
Pipeline Matrix — maps source act category → I2V LoRA → prompt template.
Run this to queue a full structured batch. Edit MATRIX to tune.
"""
import sys, time, sqlite3, requests
from video_retired import refuse_video

refuse_video()
from pathlib import Path
from training_paths import SCENE_TAXONOMY_DB

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dirty_talk import connect as dt_connect, prompt_phrases

_dt_conn = dt_connect()

API          = "http://127.0.0.1:8188"
COMFY_IN     = Path("D:/.000_AI/ComfyUI/input")
OUT_ROOT     = "NSFW/matrix"
TAXONOMY_DB  = SCENE_TAXONOMY_DB

UNET_H = "wan22EnhancedNSFW_nolightningSVICf-Q6K-H.gguf"
UNET_L = "wan22EnhancedNSFW_nolightningSVICf-Q6K-L.gguf"
VAE    = "wan_2.1_vae.safetensors"
CLIP   = "umt5_xxl_fp8_e4m3fn_scaled.safetensors"
WAN    = "Wan2.2\\I2V\\"

NEG = (
    # skin / anatomy
    "(plastic skin, waxy skin:1.3), (poreless airbrushed skin:1.2), "
    "morphing, warping, face deformation, bad anatomy, extra limbs, "
    # motion / render quality
    "flickering, slow motion, static pose, jittery, low quality, blurry, "
    "soft focus, watercolor, cartoon, anime, CGI, 3D render, "
    # liquid / cum rendering — prevent blobs and smears
    "(white blob:1.4), (cum smear:1.3), (unrealistic cum:1.3), "
    "(cartoon cum:1.3), (glowing white:1.2), (paint splash:1.2), "
    "liquid distortion, amorphous white shape, solid white patch"
)

# ─────────────────────────────────────────────────────────────────────────────
# MATRIX: each row = one I2V job config
# Fields: act_category, source_pick, loras[(file,strength)], prompt, seed, label
# ─────────────────────────────────────────────────────────────────────────────
# ─────────────────────────────────────────────────────────────────────────────
# Motion presets — shift controls SD3 motion direction strength
#   low (5-6):  slow, deliberate, walking/sensual
#   mid (7-8):  rhythmic bouncing, moderate riding cadence
#   high (9-10): percussive, hard/fast, peak-energy impacts
# fps: 18=slow deliberate | 22=rhythmic standard | 24=peak/hard
# ─────────────────────────────────────────────────────────────────────────────

MATRIX = [
    # ── COWGIRL → FACIAL ──────────────────────────────────────────────────────
    # Cadence: rhythmic rising/falling hips, moderate pace, breast bounce driven
    {
        "label":    "cowgirl_facial_v1",
        "act":      "cowgirl",           # dedicated cowgirl frames (falls back to cumshot_facial if empty)
        "shift":    7.5,   # rhythmic bounce — not too fast, not grinding
        "fps":      22,    # matches hip cadence
        "loras":    [("CowboyShot2Bukkake_H_Wan2-2_i2v_A14B.safetensors", 0.65),
                     ("CowboyShot2Bukkake_L_Wan2-2_i2v_A14B.safetensors", 0.65, "L"),
                     ("SingularUnity_Bounce_v2-Wan14B.safetensors", 0.40)],
        "prompt":   ("score_9, score_8_up, realistic, photorealistic, cinematic, "
                     "(explicit penetration cock in vagina:1.5), (cowgirl position:1.4), "
                     "(rhythmic hip bounce, hips rising and falling in steady rhythm:1.4), "
                     "(large natural breasts bouncing with each downward thrust:1.3), "
                     "(cum shooting on face:1.4), (facial cumshot thick white semen:1.4), "
                     "laughing excited open mouth, two men stroking cocks aimed at face, "
                     "pornshoot studio lighting"),
        "alt_prompts": [
            # slow grind variant
            ("score_9, score_8_up, realistic, photorealistic, cinematic, "
             "(cowgirl slow deep grinding:1.5), (cock fully inside vagina, grinding hips in circle:1.4), "
             "(sensual rhythmic rocking:1.3), large natural breasts swaying, "
             "(cum on face:1.3), moaning expression, eyes half closed, studio lighting"),
            # fast riding climax variant
            ("score_9, score_8_up, realistic, photorealistic, cinematic, "
             "(cowgirl riding fast and hard:1.5), (rapid hip impact, ass slapping down:1.4), "
             "(breasts bouncing violently with each downstroke:1.4), "
             "(cum arc hitting face mid-ride:1.4), laughing open mouth, studio lighting"),
        ],
        "seed":     60100,
    },
    # ── BLOWBANG / MULTI-PENIS ────────────────────────────────────────────────
    # Cadence: head movement between cocks, stroking, circular tongue — multi-directional
    {
        "label":    "blowbang_erect_v1",
        "act":      "blowbang_bukkake",
        "shift":    8.0,   # active head movement, multi-directional
        "fps":      22,
        "loras":    [("ComeOnErectPenises_H_Wan2-2_i2v_A14B.safetensors", 0.65),
                     ("ComeOnErectPenises_H_Wan2-2_i2v_A14B.safetensors", 0.65, "L"),
                     ("NSFW-22-H-e8.safetensors", 0.40),
                     ("NSFW-22-L-e8.safetensors", 0.40, "L")],
        "prompt":   ("score_9, score_8_up, realistic, photorealistic, "
                     "(multiple erect cocks surrounding woman:1.5), (blowbang scene:1.4), "
                     "(head moving between cocks, lips wrapping then pulling off:1.4), "
                     "(three cocks aimed at face and mouth:1.4), hand stroking two cocks simultaneously, "
                     "(cum shooting from multiple cocks onto face:1.4), "
                     "woman on knees laughing smiling, large natural breasts, "
                     "pornshoot studio lighting"),
        "alt_prompts": [
            # slow deliberate servicing variant
            ("score_9, score_8_up, realistic, photorealistic, "
             "(woman kneeling surrounded by cocks:1.5), (slow deliberate deepthroat one at a time:1.4), "
             "(tongue extended licking shaft from base to tip:1.3), spit dripping, "
             "making eye contact with camera, large natural breasts, studio lighting"),
            # chaotic peak variant
            ("score_9, score_8_up, realistic, photorealistic, "
             "(blowbang chaos peak moment:1.5), (three cocks cumming simultaneously:1.5), "
             "(cum arcing from multiple angles onto laughing face:1.4), "
             "covered in spit and cum, completely overwhelmed, laughing, studio lighting"),
        ],
        "seed":     60200,
    },
    # ── DOGGY STYLE ──────────────────────────────────────────────────────────
    # Cadence: hard percussive impacts, skin slapping, ass clapping — highest energy
    {
        "label":    "doggy_behind_v1",
        "act":      "doggy",
        "shift":    9.5,   # percussive hard impact energy
        "fps":      24,    # fastest fps for hard thrusting
        "loras":    [("sfbehind_v2.1_high_noise.safetensors", 0.60),
                     ("sfbehind_v2.1_high_noise.safetensors", 0.60, "L"),
                     ("SingularUnity_Bounce_v2-Wan14B.safetensors", 0.40)],
        "prompt":   ("score_9, score_8_up, realistic, photorealistic, cinematic, "
                     "(doggy style sex from behind:1.5), (cock deep in pussy from behind:1.5), "
                     "(hard percussive thrusting, body lurching forward with each impact:1.5), "
                     "(ass clapping against hips with each thrust, skin-on-skin impact:1.4), "
                     "(explicit penetration clearly visible:1.4), "
                     "large natural breasts hanging and swaying forward with momentum, "
                     "moaning face looking back over shoulder, pornshoot lighting"),
        "alt_prompts": [
            # slow deep grinding doggy variant
            ("score_9, score_8_up, realistic, photorealistic, cinematic, "
             "(doggy style slow deep grinding:1.5), (long slow strokes, cock pulling almost all the way out:1.4), "
             "(arching back deeper into each thrust:1.3), looking back at camera with seductive expression, "
             "large natural breasts hanging, studio pornshoot lighting"),
            # jackhammer peak variant
            ("score_9, score_8_up, realistic, photorealistic, cinematic, "
             "(doggy style jackhammer pace:1.5), (rapid short hard impacts, no pause between:1.5), "
             "(entire body shaking with each thrust:1.4), ass rippling, breasts swinging wildly, "
             "screaming moaning face, pornshoot lighting"),
        ],
        "seed":     60300,
    },
    # ── STEP SCENARIO / FACIAL ────────────────────────────────────────────────
    # Cadence: cowgirl riding + face reaction to incoming cumshot — dual motion
    {
        "label":    "step_facial_v1",
        "act":      "step_scenario",
        "shift":    7.5,
        "fps":      22,
        "loras":    [("CowboyShot2Bukkake_H_Wan2-2_i2v_A14B.safetensors", 0.65),
                     ("CowboyShot2Bukkake_L_Wan2-2_i2v_A14B.safetensors", 0.65, "L"),
                     ("NSFW-22-H-e8.safetensors", 0.40),
                     ("NSFW-22-L-e8.safetensors", 0.40, "L")],
        "prompt":   ("score_9, score_8_up, realistic, photorealistic, "
                     "(cowgirl riding, hips bouncing in rhythmic strokes:1.5), "
                     "(cock fully inside vagina, riding motion:1.4), "
                     "(face tilted upward receiving facial cumshot:1.4), "
                     "(cum on face:1.4), laughing smiling excited, "
                     "large natural breasts bouncing with ride rhythm, "
                     "pornshoot cinematic lighting"),
        "alt_prompts": [
            # intimate eye contact variant
            ("score_9, score_8_up, realistic, photorealistic, "
             "(intimate cowgirl position, slow sensual riding:1.4), "
             "(looking directly into camera, maintaining eye contact while riding:1.4), "
             "(cum landing on face from second man:1.3), shocked then laughing expression, "
             "large natural breasts, studio lighting"),
        ],
        "seed":     60400,
    },
    # ── BLONDE NATURAL / COWGIRL CLEAN ───────────────────────────────────────
    # Cadence: natural bouncing weight, momentum-driven — authentic amateur feel
    {
        "label":    "blonde_cowgirl_clean_v1",
        "act":      "blonde_natural",
        "shift":    7.0,   # natural organic momentum
        "fps":      22,
        "loras":    [("NSFW-22-H-e8.safetensors", 0.45),
                     ("NSFW-22-L-e8.safetensors", 0.45, "L"),
                     ("SingularUnity_Bounce_v2-Wan14B.safetensors", 0.40)],
        "prompt":   ("score_9, score_8_up, realistic, photorealistic, cinematic, "
                     "(cowgirl position cock in vagina:1.5), (penetration visible:1.4), "
                     "(natural riding rhythm, weight settling into each downstroke:1.4), "
                     "(large natural breasts with sag bouncing with natural momentum:1.4), "
                     "blonde woman riding with authentic amateur energy, "
                     "excited moaning expression, light sweat, studio pornshoot lighting"),
        "alt_prompts": [
            # leaning forward variant — different breast motion
            ("score_9, score_8_up, realistic, photorealistic, cinematic, "
             "(cowgirl leaning forward while riding:1.4), (cock grinding from underneath:1.4), "
             "(large natural breasts hanging and swaying forward:1.4), "
             "blonde face pressed toward camera moaning, penetration visible, studio lighting"),
        ],
        "seed":     60500,
    },
    # ── ONLYFANS NATURAL / CLOSE REALISM ─────────────────────────────────────
    # Cadence: authentic natural pace, imperfect rhythm — real amateur energy
    {
        "label":    "onlyfans_realism_v1",
        "act":      "onlyfans",
        "shift":    6.5,   # organic/natural — less directed motion
        "fps":      20,    # slightly slower fps = more natural feel
        "loras":    [("NSFW-22-H-e8.safetensors", 0.45),
                     ("NSFW-22-L-e8.safetensors", 0.45, "L"),
                     ("WanPussy_I2V_anatomical.safetensors", 0.45)],
        "prompt":   ("realistic, photorealistic, cinematic, natural lighting, "
                     "(explicit penetration clearly visible:1.5), (cock inside vagina:1.4), "
                     "(authentic natural riding motion, imperfect amateur pace:1.4), "
                     "(natural weight and momentum, real movement:1.3), "
                     "(large natural breasts bouncing naturally:1.2), moaning face, "
                     "natural bedroom lighting, handheld-style framing"),
        "alt_prompts": [
            # close-up intimate variant
            ("realistic, photorealistic, natural lighting, "
             "(close-up intimate cowgirl:1.4), (face close to camera, riding slowly:1.4), "
             "whispering expression, natural breast motion, authentic home video feel, "
             "penetration visible, moaning quietly, intimate bedroom light"),
        ],
        "seed":     60600,
    },
    # ── ARTEMIS — CUM WALK / POST-COMPETITION EXHIBITION ─────────────────────
    # Cadence: deliberate walking stride, confident — slow and purposeful
    {
        "label":    "artemis_cum_walk_v1",
        "act":      "cumshot_facial",
        "shift":    5.5,   # slow deliberate walking motion
        "fps":      18,    # slow deliberate stride
        "loras":    [("NSFW-22-H-e8.safetensors", 0.45),
                     ("NSFW-22-L-e8.safetensors", 0.45, "L"),
                     ("SingularUnity_Bounce_v2-Wan14B.safetensors", 0.40)],
        "prompt":   ("score_9, score_8_up, realistic, photorealistic, cinematic, "
                     "(woman walking confidently outdoors covered in cum:1.5), "
                     "(deliberate slow stride, shoulders back, not hiding anything:1.4), "
                     "(face and chest glazed with multiple cum loads:1.4), "
                     "(looking directly at camera with wide composed smile:1.4), "
                     "(natural outdoor lighting, daylight:1.3), "
                     "hair moving naturally with walk, large natural breasts, Latina woman, "
                     "cum dripping from chin onto chest, "
                     "cinematic outdoor pornshoot"),
        "alt_prompts": [
            # stopping-to-show variant
            ("score_9, score_8_up, realistic, photorealistic, cinematic, "
             "(woman pausing, turning to face camera fully, covered in cum:1.5), "
             "(tilting face upward to show coverage:1.4), wide smile, unbothered expression, "
             "outdoor daylight, cum on face and chest, Latina woman, natural breasts, "
             "cinematic pornshoot"),
        ],
        "seed":     60700,
    },
    # ── ANAL ─────────────────────────────────────────────────────────────────
    # Cadence: deep percussive thrusts from behind — tight anal focus
    {
        "label":    "anal_deep_v1",
        "act":      "anal",
        "shift":    9.0,
        "fps":      24,
        "loras":    [("sfbehind_v2.1_high_noise.safetensors", 0.60),
                     ("sfbehind_v2.1_high_noise.safetensors", 0.60, "L"),
                     ("NSFW-22-H-e8.safetensors", 0.40),
                     ("NSFW-22-L-e8.safetensors", 0.40, "L"),
                     ("SingularUnity_Bounce_v2-Wan14B.safetensors", 0.35)],
        "prompt":   ("score_9, score_8_up, realistic, photorealistic, cinematic, "
                     "(anal sex from behind:1.5), (cock deep in ass, anal penetration clearly visible:1.5), "
                     "(hard percussive anal thrusting, body jolting with each impact:1.4), "
                     "(ass cheeks spreading with each thrust:1.4), "
                     "(large natural breasts hanging and swaying forward:1.3), "
                     "moaning face looking back over shoulder, arching back, pornshoot lighting"),
        "alt_prompts": [
            ("score_9, score_8_up, realistic, photorealistic, cinematic, "
             "(slow deep anal penetration:1.5), (long deliberate strokes, cock withdrawing then plunging back:1.4), "
             "(ass stretched around shaft, visible insertion:1.4), "
             "pleasured moaning expression, large natural breasts, studio pornshoot lighting"),
        ],
        "seed":     60800,
    },
    # ── BLOWJOB ───────────────────────────────────────────────────────────────
    # Cadence: rhythmic head motion, sloppy deepthroat — single cock focus
    {
        "label":    "blowjob_sloppy_v1",
        "act":      "blowjob",
        "shift":    7.5,
        "fps":      22,
        "loras":    [("ComeOnErectPenises_H_Wan2-2_i2v_A14B.safetensors", 0.65),
                     ("ComeOnErectPenises_H_Wan2-2_i2v_A14B.safetensors", 0.65, "L"),
                     ("NSFW-22-H-e8.safetensors", 0.40),
                     ("NSFW-22-L-e8.safetensors", 0.40, "L")],
        "prompt":   ("score_9, score_8_up, realistic, photorealistic, "
                     "(blowjob deepthroat:1.5), (head bobbing rhythmically on cock:1.5), "
                     "(lips tight around shaft, cheeks hollowing on each suck:1.4), "
                     "(spit dripping from mouth and cock:1.3), gagging slightly, "
                     "(large natural breasts visible below, swaying with head motion:1.2), "
                     "making eye contact with camera, pornshoot studio lighting"),
        "alt_prompts": [
            ("score_9, score_8_up, realistic, photorealistic, "
             "(slow sensual blowjob:1.5), (tongue swirling around cock head, licking shaft:1.4), "
             "(hand stroking base while mouth works tip:1.3), spit glossy wet, "
             "seductive eye contact, large natural breasts, studio lighting"),
        ],
        "seed":     60900,
    },
    # ── MISSIONARY ────────────────────────────────────────────────────────────
    # Cadence: rolling hip impacts face-to-face — intimate weight transfer
    {
        "label":    "missionary_v1",
        "act":      "missionary",
        "shift":    7.0,
        "fps":      22,
        "loras":    [("NSFW-22-H-e8.safetensors", 0.45),
                     ("NSFW-22-L-e8.safetensors", 0.45, "L"),
                     ("WanPussy_I2V_anatomical.safetensors", 0.45),
                     ("SingularUnity_Bounce_v2-Wan14B.safetensors", 0.35)],
        "prompt":   ("score_9, score_8_up, realistic, photorealistic, cinematic, "
                     "(missionary position sex:1.5), (cock inside vagina, penetration visible:1.5), "
                     "(man thrusting rhythmically, hips rolling into woman:1.4), "
                     "(large natural breasts bouncing with each thrust:1.4), "
                     "(legs wrapped around man or spread wide:1.3), "
                     "moaning face with pleasured expression, pornshoot studio lighting"),
        "alt_prompts": [
            ("score_9, score_8_up, realistic, photorealistic, cinematic, "
             "(deep missionary grinding:1.5), (slow deliberate hip rocking, full depth each stroke:1.4), "
             "(breasts pressed against man, visible from side:1.3), "
             "passionate kissing or moaning open mouth, intimate studio lighting"),
        ],
        "seed":     61000,
    },
    # ── GANGBANG ──────────────────────────────────────────────────────────────
    # Cadence: multi-directional chaos — simultaneous inputs from multiple angles
    {
        "label":    "gangbang_multi_v1",
        "act":      "gangbang",
        "shift":    8.5,
        "fps":      24,
        "loras":    [("ComeOnErectPenises_H_Wan2-2_i2v_A14B.safetensors", 0.65),
                     ("ComeOnErectPenises_H_Wan2-2_i2v_A14B.safetensors", 0.65, "L"),
                     ("NSFW-22-H-e8.safetensors", 0.45),
                     ("NSFW-22-L-e8.safetensors", 0.45, "L")],
        "prompt":   ("score_9, score_8_up, realistic, photorealistic, "
                     "(gangbang scene multiple men:1.5), (woman surrounded by four or more men:1.4), "
                     "(cock in mouth while being penetrated from behind:1.5), "
                     "(multiple cocks stroking aimed at face and body:1.4), "
                     "(cum on face and breasts from multiple sources:1.3), "
                     "overwhelmed laughing moaning expression, large natural breasts, pornshoot lighting"),
        "alt_prompts": [
            ("score_9, score_8_up, realistic, photorealistic, "
             "(gangbang climax scene:1.5), (multiple men ejaculating simultaneously:1.5), "
             "(cum from all directions covering face, chest, breasts:1.4), "
             "laughing open mouth wide, completely glazed, studio pornshoot lighting"),
        ],
        "seed":     61100,
    },
    # ── DOUBLE PENETRATION ────────────────────────────────────────────────────
    # Cadence: dual simultaneous thrusts — complex synchronized impact
    {
        "label":    "dp_v1",
        "act":      "double_penetration",
        "shift":    9.0,
        "fps":      24,
        "loras":    [("sfbehind_v2.1_high_noise.safetensors", 0.55),
                     ("sfbehind_v2.1_high_noise.safetensors", 0.55, "L"),
                     ("NSFW-22-H-e8.safetensors", 0.45),
                     ("NSFW-22-L-e8.safetensors", 0.45, "L"),
                     ("WanPussy_I2V_anatomical.safetensors", 0.40)],
        "prompt":   ("score_9, score_8_up, realistic, photorealistic, cinematic, "
                     "(double penetration DP:1.5), (two cocks simultaneously inside vagina and ass:1.5), "
                     "(both penetrations clearly visible explicit:1.5), "
                     "(synchronized thrusting, both men moving in rhythm:1.4), "
                     "(large natural breasts bouncing from the combined impact:1.3), "
                     "shocked pleasured open mouth expression, pornshoot studio lighting"),
        "alt_prompts": [
            ("score_9, score_8_up, realistic, photorealistic, cinematic, "
             "(reverse cowgirl DP:1.5), (woman sitting back onto two cocks simultaneously:1.5), "
             "(both penetrations visible from side angle:1.4), "
             "(riding motion using both cocks, grinding down:1.3), "
             "large natural breasts, moaning pleasured expression, studio lighting"),
        ],
        "seed":     61200,
    },
]


# ─────────────────────────────────────────────────────────────────────────────
# Build ComfyUI workflow from matrix row
# ─────────────────────────────────────────────────────────────────────────────

# Fallback map: if primary act has no frames, try these alternatives
_ACT_FALLBACK: dict[str, str] = {
    "cowgirl":             "cumshot_facial",
    "reverse_cowgirl":     "doggy",
    "blowjob":             "blowbang_bukkake",
    "anal":                "doggy",
    "double_penetration":  "doggy",
    "double_anal":         "double_penetration",
    "missionary":          "blonde_natural",
    "piledriver":          "doggy",
    "gangbang":            "blowbang_bukkake",
    "deepthroat":          "blowbang_bukkake",
}


def pick_best_frame(act: str, n: int = 1) -> list[Path]:
    """Select top frames for an act from scene_taxonomy.db.
    Ranks by: total_score DESC (tagged frames first), then file_size_kb DESC.
    Falls back to _ACT_FALLBACK category if primary has no frames.
    Returns up to n Path objects that exist on disk.
    """
    conn = sqlite3.connect(str(TAXONOMY_DB))

    def _query(category: str) -> list[Path]:
        rows = conn.execute("""
            SELECT f.path, COALESCE(fs.total_score, 0) AS score, f.file_size_kb
            FROM ref_frame f
            LEFT JOIN frame_score fs ON f.frame_id = fs.frame_id
            WHERE f.act_category = ?
            ORDER BY score DESC, f.file_size_kb DESC
            LIMIT ?
        """, (category, n * 3)).fetchall()
        out = []
        for path_str, _, _ in rows:
            p = Path(path_str)
            if p.exists():
                out.append(p)
                if len(out) >= n:
                    break
        return out

    results = _query(act)
    if not results and act in _ACT_FALLBACK:
        fallback = _ACT_FALLBACK[act]
        results = _query(fallback)
        if results:
            print(f"  [fallback] '{act}' empty → using '{fallback}'")

    conn.close()
    return results


def copy_to_comfy(src: Path) -> str:
    dst = COMFY_IN / f"matrix_{src.parent.name}_{src.name}"
    if not dst.exists():
        import shutil
        shutil.copy2(src, dst)
    return dst.name


def build_wf(src_name: str, loras: list, prompt: str, seed: int, prefix: str,
             shift: float = 8.0, fps: int = 24) -> dict:
    h_loras = [(f, s) for f, s, *rest in loras if not rest or rest[0] != "L"]
    l_loras = [(f, s) for f, s, *rest in loras if rest and rest[0] == "L"]

    wf = {
        "1":  {"class_type": "CLIPLoader",           "inputs": {"clip_name": CLIP, "type": "wan", "device": "default"}},
        "2":  {"class_type": "CLIPTextEncode",       "inputs": {"text": prompt, "clip": ["1", 0]}},
        "3":  {"class_type": "CLIPTextEncode",       "inputs": {"text": NEG,    "clip": ["1", 0]}},
        "4":  {"class_type": "VAELoader",             "inputs": {"vae_name": VAE}},
        "5":  {"class_type": "LoadImage",             "inputs": {"image": src_name}},
        "8":  {"class_type": "UpscaleModelLoader",   "inputs": {"model_name": "RealESRGAN_x4plus.pth"}},
        "9":  {"class_type": "ImageUpscaleWithModel", "inputs": {"upscale_model": ["8", 0], "image": ["5", 0]}},
        "10": {"class_type": "ImageScale",           "inputs": {
            "image": ["9", 0], "upscale_method": "lanczos",
            "width": 512, "height": 768, "crop": "disabled"
        }},
        "6":  {"class_type": "UnetLoaderGGUF",       "inputs": {"unet_name": UNET_H}},
        "20": {"class_type": "UnetLoaderGGUF",       "inputs": {"unet_name": UNET_L}},
    }

    prev_h = ["6", 0]
    for i, (fname, strength) in enumerate(h_loras, start=30):
        nid = str(i)
        wf[nid] = {"class_type": "LoraLoader", "inputs": {
            "model": prev_h, "clip": ["1", 0],
            "lora_name": WAN + fname, "strength_model": strength, "strength_clip": 0.0
        }}
        prev_h = [nid, 0]
    wf["7"] = {"class_type": "ModelSamplingSD3", "inputs": {"model": prev_h, "shift": shift}}

    prev_l = ["20", 0]
    for i, (fname, strength) in enumerate(l_loras, start=40):
        nid = str(i)
        wf[nid] = {"class_type": "LoraLoader", "inputs": {
            "model": prev_l, "clip": ["1", 0],
            "lora_name": WAN + fname, "strength_model": strength, "strength_clip": 0.0
        }}
        prev_l = [nid, 0]
    wf["21"] = {"class_type": "ModelSamplingSD3", "inputs": {"model": prev_l, "shift": shift}}

    # NOTE: Wan 2.2 ControlNet requires WanVideoWrapper custom nodes + diffusers-based
    # T2V A14B models (TheDenk). Not compatible with GGUF I2V pipeline.
    # WanVideoWrapper is currently disabled. SD ControlNetApply nodes don't work here.

    wf["50"] = {"class_type": "WanImageToVideo", "inputs": {
        "positive": ["2", 0], "negative": ["3", 0], "vae": ["4", 0],
        "width": 512, "height": 768, "length": 49, "batch_size": 1,
        "start_image": ["10", 0]
    }}
    wf["51"] = {"class_type": "KSamplerAdvanced", "inputs": {
        "model": ["7", 0], "add_noise": "enable", "noise_seed": seed,
        "steps": 4, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple",
        "positive": ["50", 0], "negative": ["50", 1], "latent_image": ["50", 2],
        "start_at_step": 0, "end_at_step": 2, "return_with_leftover_noise": "enable"
    }}
    wf["52"] = {"class_type": "KSamplerAdvanced", "inputs": {
        "model": ["21", 0], "add_noise": "disable", "noise_seed": seed,
        "steps": 4, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple",
        "positive": ["50", 0], "negative": ["50", 1], "latent_image": ["51", 0],
        "start_at_step": 2, "end_at_step": 4, "return_with_leftover_noise": "disable"
    }}
    wf["53"] = {"class_type": "VAEDecode",        "inputs": {"samples": ["52", 0], "vae": ["4", 0]}}
    wf["54"] = {"class_type": "VHS_VideoCombine", "inputs": {
        "images": ["53", 0], "frame_rate": fps, "loop_count": 0,
        "filename_prefix": f"{OUT_ROOT}/{prefix}",
        "format": "video/h264-mp4", "pingpong": False, "save_output": True
    }}
    return wf


def queue(wf, label):
    r = requests.post(f"{API}/prompt", json={"prompt": wf, "client_id": "matrix"}, timeout=30)
    if r.status_code == 200:
        print(f"  QUEUED {label} → {r.json().get('prompt_id','?')}")
    else:
        print(f"  FAILED {label}: {r.status_code} {r.text[:200]}")


def print_matrix():
    print("\n" + "="*90)
    print(f"{'Label':30s} {'Act':20s} {'Primary LoRA':35s} {'Source (score/KB)':20s}")
    print("-"*90)
    for row in MATRIX:
        frames = pick_best_frame(row["act"], n=1)
        if frames:
            src = frames[0]
            conn = sqlite3.connect(str(TAXONOMY_DB))
            score_row = conn.execute("""
                SELECT COALESCE(fs.total_score,0), f.file_size_kb
                FROM ref_frame f LEFT JOIN frame_score fs ON f.frame_id=fs.frame_id
                WHERE f.path=?
            """, (str(src),)).fetchone()
            conn.close()
            score, kb = score_row if score_row else (0, 0)
            src_label = f"{src.name[:22]} ({score:.1f}/{kb}KB)"
        else:
            src_label = "MISSING"
        primary_lora = row["loras"][0][0][:35]
        print(f"  {row['label']:28s} {row['act']:20s} {primary_lora:35s} {src_label}")
    print("="*90 + "\n")


def _pick_prompt(row: dict, vary: bool) -> str:
    """Return base prompt or a random alt_prompt when --vary is set."""
    import random
    alts = row.get("alt_prompts", [])
    if vary and alts:
        return random.choice(alts)
    return row["prompt"]


if __name__ == "__main__":
    import argparse as _ap
    _p = _ap.ArgumentParser()
    _p.add_argument("--vary",         action="store_true",
                    help="Pick a random alt_prompt variant instead of base prompt")
    _p.add_argument("--random-seed",  action="store_true",
                    help="Randomize seeds (offset base seed by random 0-999)")
    _p.add_argument("--only",         metavar="LABEL",
                    help="Queue only this label (partial match)")
    _args = _p.parse_args()

    print_matrix()

    import random as _rand
    print(f"Queueing matrix batch...  [vary={_args.vary}  random-seed={_args.random_seed}]\n")
    for row in MATRIX:
        if _args.only and _args.only.lower() not in row["label"].lower():
            continue
        frames = pick_best_frame(row["act"], n=1)
        if not frames:
            print(f"  SKIP {row['label']} — no frames for act '{row['act']}'")
            continue
        src = frames[0]
        src_name = copy_to_comfy(src)

        prompt = _pick_prompt(row, _args.vary)
        extra  = prompt_phrases(_dt_conn, row["act"], "climax", n=2)
        prompt = prompt + (f", {extra}" if extra else "")

        seed   = row["seed"] + (_rand.randint(0, 999) if _args.random_seed else 0)
        shift  = row.get("shift", 8.0)
        fps    = row.get("fps",   24)

        suffix = ("_vary" if _args.vary else "") + ("_rs" if _args.random_seed else "")
        label  = row["label"] + suffix

        wf = build_wf(src_name, row["loras"], prompt, seed, label, shift=shift, fps=fps)
        queue(wf, f"{label}  [shift={shift} fps={fps} seed={seed}]")
        time.sleep(0.5)

    print(f"\nMatrix batch submitted → {OUT_ROOT}/")
