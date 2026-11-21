# NSFW Liquid / Cum Rendering — Best Practices
Last updated: 2026-04-23 | Pipeline: Wan 2.2 Enhanced NSFW Q6K H+L

---

## Why Liquids Are Hard

Cum is a **high-frequency detail on a moving object**. Two failure modes:
1. **White blob** — model averages the liquid into a solid white patch (no physics)
2. **Smear/drag** — liquid motion-blurs into a smeared trail across the frame

Both get worse with more frames (81 > 49 > 33). Fewer frames = less drift.

---

## Positive Prompt — Trajectory First

Always specify **trajectory before landing zone**. The model needs to understand physics before placement.

### Trajectory terms (use one, weighted 1.4–1.5):
```
(thick white cum rope arcing through air:1.5)
(thick continuous stream of cum mid-flight:1.5)
(visible cum arc trajectory:1.4)
(ejaculate stream catching studio light:1.4)
```

### Landing zone (1.3–1.4):
```
(cum landing on face:1.4)
(cum on cheek forehead chin:1.3)
(cum dripping from chin:1.3)
(cum pooled on tongue:1.4)
(multiple cum ropes covering face:1.4)
```

### Physics / state descriptors (1.2–1.3):
```
(realistic cum physics:1.3)
(viscous thick semen:1.3)
(cum with weight and gravity:1.2)
(not a blob, a stream:1.2)
```

### Multi-load (highest impact for blowbang):
```
(multiple simultaneous ejaculations:1.5)
(two cum ropes crossing mid-air:1.4)
(three loads landing simultaneously:1.4)
```

---

## Negative Prompt — Liquid-Specific (add to every job)

```
(white blob:1.4), (cum smear:1.3), (unrealistic cum:1.3),
(cartoon cum:1.3), (glowing white:1.2), (paint splash:1.2),
liquid distortion, amorphous white shape, solid white patch
```

---

## LoRA Settings for Liquid Rendering

| LoRA | Purpose | Recommended Strength |
|---|---|---|
| CowboyShot2Bukkake | facial arc trajectory | 0.65 H / 0.65 L |
| ComeOnErectPenises | multi-cock aim geometry | 0.65 H / 0.65 L |
| NSFW-22-H/L | explicit content base | 0.40–0.45 |
| SingularUnity_Bounce | motion assist | 0.40 |

**Do not exceed 0.70 on any act LoRA** — above that threshold, the model averages
between LoRA geometry and base model = liquid turns to blobs.

---

## Frame Count vs Liquid Quality

| Frames | Duration | Liquid Behavior | Use When |
|---|---|---|---|
| 81 | 3.4s | High drift, blur accumulation | Showcase / keeper review only |
| 49 | 2.0s | **Sweet spot** — motion + detail | Default for all matrix jobs |
| 33 | 1.4s | Sharpest liquid frames | Reference clips, quick tests |

---

## Source Frame Selection for Liquid Shots

Best source frames for cum-shot jobs have:
- **cum_in_air** or **facial_incoming** taxonomy tag (the model starts with liquid geometry already present)
- **file_size > 60KB** (more detail = less model-fill blur)
- **direct_eye_contact** or **looking_at_camera** (anchor composition so model doesn't need to invent the face)

Query:
```bash
python scene_taxonomy_db.py --top 10 --cat cumshot_facial
```

---

## ESRGAN Pre-Processing (when installed)

Add before `WanImageToVideo` in ComfyUI:
```
LoadImage → UpscaleModelLoader (RealESRGAN_x4plus) 
         → ImageUpscaleWithModel 
         → ImageScale (512×768, lanczos) 
         → WanImageToVideo
```

Download: `RealESRGAN_x4plus.pth` → `ComfyUI/models/upscale_models/`
Source: https://github.com/xinntao/Real-ESRGAN/releases

The 4x upscale + downscale reconstructs detail lost in JPEG compression before
the video model ever sees the frame. Biggest single quality gain available.

---

## Taxonomy Terms → Prompt Injection

Use `dirty_talk.py` to inject narrator phrases at generation time:

```python
from dirty_talk import connect, prompt_phrases
conn = connect()
# Returns 2 narrator lines describing the cum moment
extra = prompt_phrases(conn, "facial_cumshot", "climax", n=2, intensity_min=4)
full_prompt = base_prompt + ", " + extra
```

The narrator lines use correct trajectory language from the LIBRARY and will
reinforce liquid physics in the positive prompt automatically.
