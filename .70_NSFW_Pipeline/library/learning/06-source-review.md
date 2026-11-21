# Source review and limits

This register covers the nine URLs supplied for the learning library. These notes summarize rather than reproduce third-party articles. Their recommendations may be dated, model-specific, or based on a different UI/trainer. First-party documentation takes precedence for current implementation and compatibility details.

| Supplied source | Review | Use here |
|---|---|---|
| [Civitai: FP16, BF16, FP8 and quantization](https://civitai.com/articles/36473/what-are-fp16-bf16-fp8-and-quantization) | Retrieved; sections cover precision, quantization, VRAM, FP8 vs INT8, GGUF, ComfyUI choices | Introductory explanation; bit facts checked against PyTorch/HF |
| [Stable Diffusion 1.5 Cheat Sheet](https://supagruen.github.io/StableDiffusion-CheatSheet/) | Retrieved; identifies itself as SD 1.5-oriented; includes style, metadata, historical dimensions | Vocabulary only; do not generalize old dimensions to modern checkpoints |
| [Aituts: Stable Diffusion prompts](https://aituts.com/stable-diffusion-prompts/) | Retrieved; 2023 A1111-era examples on prompt parts, weights, negatives | Concepts and examples; syntax/parser/model dependent |
| [Weird Wonderful AI: SDXL camera framing and angle](https://weirdwonderfulai.art/resources/sdxl-guide-to-camera-framing-and-angle/) | Retrieved; compares framing and angle terms | Candidate vocabulary and comparison method |
| [AnimeGenius: camera-angle guide](https://animegenius.live3d.io/tutorial/the-ultimate-stable-diffusion-camera-angle-prompts-guide) | Retrieved; vocabulary and example compositions | Vocabulary discovery; platform/checkpoint-specific examples |
| [Medium: camera distance and angles](https://medium.com/stablediffusion/stable-diffusion-enables-the-control-of-camera-distance-and-angles-using-prompts-53ca4d1c9981) | Direct and automated retrieval blocked during this review | Kept for follow-up; no claim here depends on its contents |
| [Hackr: Stable Diffusion prompts](https://hackr.io/blog/stable-diffusion-prompts) | Retrieved; prompt anatomy, weights, negatives, examples | Beginner framing; verify claims through local tests |
| [Civitai: Make your own LoRAs](https://civitai.com/articles/4/make-your-own-loras-easy-and-free) | Retrieved; says it is a copy pointing to an updated version; covers dataset, training, testing | Lifecycle map only; exact setup is historical |
| [Civitai search: SDXL LoRA articles](https://civitai.com/search/articles?sortBy=articles_v5&query=sdxl%20lora) | Dynamic search page, not a fixed article | Discovery only; select/date/model-check any future specific article |

## First-party references used for cross-checks

- [ComfyUI core concepts: node properties and data types](https://docs.comfy.org/development/core-concepts/properties)
- [ComfyUI CheckpointLoaderSimple implementation](https://github.com/Comfy-Org/ComfyUI/blob/master/nodes.py)
- [ComfyUI CLIPTextEncode](https://docs.comfy.org/built-in-nodes/ClipTextEncode) · [SDXL encoder](https://docs.comfy.org/built-in-nodes/ClipTextEncodeSdxl) · [KSampler](https://docs.comfy.org/built-in-nodes/sampling/ksampler)
- [PyTorch tensor dtypes](https://docs.pytorch.org/docs/stable/tensor_attributes)
- [Diffusers quantization](https://huggingface.co/docs/diffusers/en/quantization/bitsandbytes) · [LoRA loader](https://huggingface.co/docs/diffusers/en/api/loaders/lora) · [training overview](https://huggingface.co/docs/diffusers/training/overview)

## Maintenance

When a source or implementation detail changes, update the topic guide and this table. For advice that affects our generation recipes, verify it on the installed ComfyUI build and target model family, then promote tested findings into the appropriate local cookbook/grade card. Keep source notes separate from locally validated findings.
