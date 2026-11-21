# ComfyUI and Stable Diffusion learning library

A practical study shelf for understanding image generation from prompt to pixels. These are original, concise learning notes based on linked sources, not copies or full transcripts of third-party articles.

**Reviewed:** 2026-10-13. Model support, node behavior, and training tools change; use official documentation for current implementation details. Prompt and camera terms are hypotheses to test on the chosen checkpoint.

## Guides

| Guide | What it explains | Status |
|---|---|---|
| [01 · ComfyUI workflow anatomy](01-comfyui-workflow-anatomy.md) | Main graph pieces and data flow | Learning reference; based on current ComfyUI docs/source |
| [02 · Model precision and quantization](02-model-precision-and-quantization.md) | FP16, BF16, FP8, integer quantization, GGUF, storage vs runtime memory | Verify each model's format/support |
| [03 · Prompting and conditioning](03-prompting-and-conditioning.md) | Prompt parts, weights, negatives, model dialects, and experiments | Model-dependent |
| [04 · Camera framing and angle](04-camera-framing-and-angle.md) | Separate framing, view angle, perspective, and lens language | Prompt-only control is approximate |
| [05 · LoRA concepts and training](05-lora-concepts-and-training.md) | Adapter concepts, dataset/captions, training, compatibility, evaluation | Linked Civitai guide is older |
| [06 · Source review and limits](06-source-review.md) | Supplied links, contributions, and retrieval/currency caveats | Source register |

## Suggested learning path

1. Trace a graph in [workflow anatomy](01-comfyui-workflow-anatomy.md).
2. Learn what a model precision label does and does not tell you in [precision and quantization](02-model-precision-and-quantization.md).
3. Follow prompt text into conditioning, then study composition and LoRAs.

## Scope

This library teaches concepts and helps interpret workflows. It does not supersede checkpoint recipes, local grade cards, or model recommendations. The local cookbook catalog is [`../../manual_analysis/cookbooks/INDEX.md`](../../manual_analysis/cookbooks/INDEX.md); local camera findings are [`../../agents/research/2026-10-03-camera-angles-sdxl-pony.md`](../../agents/research/2026-10-03-camera-angles-sdxl-pony.md).

