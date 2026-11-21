# NSFW Natural Realism: Best Practices Report
**Compiled**: 2026-04-23 | Stack: RTX 4070 12GB, ComfyUI

## Stack Gap Summary (Priority Order)

### IMMEDIATE
1. Standardize negative prompts — skin quality negatives weighted 1.2-1.3
2. Video camera verbs — "pan left 45°", temporal markers "at X seconds"
3. Verify SVI CF variant active in Wan workflows

### SHORT-TERM
4. Motion LoRA stack for Wan 2.2: Bouncing Boobs (0.5) + Realistic Skin Texture (0.5) > monolithic NSFW-22
5. A/B: NSFW-22 vs specialized LoRA stack on 10 clips

### MEDIUM-TERM
6. C4PACITOR Flux evaluation (downloading now)
7. ComfyUI workflow templates per major pipeline

## Key Settings Matrix

### Image: Illustrious (our stack: v5.0/v5.5 DMD2 + BSY)
- CFG: 5-7, Steps: 15-30, Sampler: Euler a, Clip Skip: 2
- LoRA weight: 0.5-0.8

### Image: Flux / C4PACITOR (downloading: nf4 GGUF)
- CFG: 3-7, Steps: 22-60, Sampler: RES_2M, Scheduler: Beta/Beta57
- LoRA weight: 0.3-0.8 (LOWER than SDXL)

### Video: Wan 2.2 Enhanced NSFW Q6K (downloading)
- Steps: 2+2 (high+low split), CFG: 1.0 LOCKED
- Resolution: 720p, FPS: 24, Frames: 64-96
- Lightning LoRA: ALREADY MERGED — do NOT stack additional
- LoRA stack: Pose+Motion @ 0.5 + Skin @ 0.5

## Prompting Templates

### Image Positive
```
best quality, masterpiece, NSFW, 1woman, realistic skin texture, visible skin detail, skin pores, 
light skin texture, fine hair detail, [lighting: soft studio lighting / golden hour / candlelit],
[material: silk sheets / cotton / marble], warm color tones, shallow depth of field, 85mm lens effect,
sharp focus, anatomically correct, high resolution
```

### Image Negative (use weights)
```
(plastic skin, waxy skin, silicon skin:1.3), (poreless skin, airbrushed skin, smooth skin:1.3),
(flawless skin, perfect skin:1.2), (unnatural skin tone:1.2), (shiny skin, oily skin:1.1),
bad anatomy, malformed hands, extra fingers, low quality, blurry, cartoon, anime
```

### Video Positive (Wan 2.2)
```
[camera verb: "zoom in slowly" / "pan left 45 degrees" / "tracking shot"], [at X seconds: action],
1woman, detailed body, realistic skin texture, visible skin detail, soft golden light catching skin,
natural movement, consistent face, warm color grade, 24fps, cinematic
```
Camera verbs = ~40% of prompt efficacy. Use active verbs. 80-120 words optimal.

### Video Negative (Wan 2.2)
```
morphing, warping, face deformation, flickering, slow motion, static pose, jittery movement,
temporal inconsistency, skin sliding, color flicker, plastic skin, waxy skin, low quality
```

## Models We Now Have / Need

| Model | Status | Location |
|-------|--------|----------|
| Wan 2.2 Enhanced NSFW Q6K H | Downloading (~58%) | Models/unet/ |
| Wan 2.2 Enhanced NSFW Q6K L | Downloading (~75%) | Models/unet/ |
| C4PACITOR KR34M nf4 GGUF | Downloading (~35%) | Models/unet/Flux/ |
| realismIllustriousBy v5.0 FP16 | Present | checkpoints/Illustrious/ |
| Babes BSY Illustrious v5.5 DMD2 | Present | checkpoints/Illustrious/ |
| Bouncing Boobs Wan v2.5 LoRA | MISSING — high priority | — |
| Realistic Skin Texture (EauDeNoire) | MISSING — high priority | — |

## Sources
Civitai models: 694493, 2053259, 974693, 1025051, 1277670
Guides: civitai.com/articles/24518, nextdiffusion.ai/tutorials/fast-image-to-video-comfyui-wan2-2

---

## A/B Test Run — 2026-04-23 (Post-Compaction)

### Jobs Queued via ComfyUI API

| Job | ID | Model | Prefix |
|-----|-----|-------|--------|
| A | 47e06203 | Enhanced NSFW Q6K H+L (UnetLoaderGGUF) | WAN_AB/enhanced_nsfw_q6k |
| B | 78d4c14f | Baseline FP8 safetensors H+L (UNETLoader) | WAN_AB/baseline_fp8 |
| C | ba10aa4a | C4PACITOR KR34M NF4 Flux portrait (UnetLoaderGGUF) | C4PACITOR/c4p_kr34m_slavic |

### Workflow Parameters (A+B identical except model loader)
- Source: `ab_test_source.png` (cowgirl seed_42001_00005)
- Resolution: 512×768 portrait
- Frames: 49
- Steps: 4 total (H: 0→2 enable noise, L: 2→4 disable noise)
- CFG: 1.0 (lightning locked)
- Sampler: euler / simple
- Seed: 42001
- Node chain: CLIPLoader(umt5_xxl_fp8) → CLIPTextEncode → WanImageToVideo → KSamplerAdvanced×2 → VAEDecode → VHS_VideoCombine

### C4PACITOR Parameters
- Resolution: 832×1216
- Steps: 30, CFG: 5.0
- Sampler: res_multistep / beta
- CLIP: clip_l + t5xxl_fp8_e4m3fn_scaled
- VAE: flux2-vae

### Key Architectural Finding
The WAN_i2v_Basic.json uses `WanVideoModelLoader` / `LoadWanVideoT5TextEncoder` / `WanVideoSampler` — these nodes are NOT installed.
The active installed chain uses: `UNETLoader`/`UnetLoaderGGUF` + `CLIPLoader(wan)` + `WanImageToVideo` + `KSamplerAdvanced` — this is the correct path for programmatic queueing.
