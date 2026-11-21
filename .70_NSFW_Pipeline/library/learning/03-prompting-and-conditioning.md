# Prompting and conditioning

A text encoder turns prompt text into conditioning. The denoising model uses that conditioning during sampling. Words influence the result through learned associations; they are not guaranteed object-level commands. Effects vary with model family, training captions/tags, text encoder, tokenizer, parser, weighting, and competing cues.

## A prompt planning aid

- **Subject:** who or what is present, count, defining traits.
- **Action and pose:** what the subject does and body orientation.
- **Camera and framing:** distance, crop, view direction, perspective.
- **Setting:** environment and relevant objects.
- **Light, color, medium/style:** visual treatment that matters.
- **Constraints:** a few exclusions tied to known failures.

This is a planning aid, not a required ordering recipe. Express important relationships plainly instead of stacking unrelated adjectives.

## Model dialect matters

Some illustration checkpoints learned heavily from tag-like captions; others respond better to natural language. SDXL has two text encoders and an SDXL-specific text-encoding path with global/local text fields and size/crop metadata. A prompt copied between Pony, SDXL, Z-Image, or another family may not preserve meaning.

Start with the model card and a simple baseline. Add or remove one phrase at a time with a fixed seed and settings. Keep a phrase only when a comparison shows it helps the feature you care about.

## Weights and negatives

Weighting syntax is implemented by the UI/parser and can differ. Parentheses and explicit forms such as `(phrase:1.2)` are common in A1111-style syntax, but do not assume every node interprets them identically. Large weights can overpower other concepts or distort composition.

Negative conditioning describes concepts to move away from. It does not inspect an image and repair it. A negative can reduce a known unwanted feature, but can also suppress desired content or introduce a competing direction. Use a short targeted list and check for contradictions.

## Prompt banks are dictionaries, not guarantees

The supplied Stable Diffusion 1.5 Cheat Sheet collects broad visual vocabulary: photo types, drawing and painting media, digital/3D looks, and aspect-ratio examples. Its historical dimension guidance is specific to older model families. Do not generalize its SD 1.5 / SD 2.x base sizes or artist-style availability to modern checkpoints.

An example's model, resolution, sampler, negative text, and seed all affect the result. Treat examples as experiments to adapt, not proof that an isolated keyword works.

## A practical experiment loop

1. Write a plain baseline prompt for the core subject/action.
2. Lock checkpoint, LoRAs/weights, seed, dimensions, sampler, scheduler, steps, CFG, and denoise.
3. Change one phrase or prompt component at a time.
4. Compare outputs and record the exact workflow.
5. Keep model-specific findings in that model's recipe; label uncertain ideas provisional.

## Sources

- [Aituts: Stable Diffusion Prompt Guide](https://aituts.com/stable-diffusion-prompts/) — parts, weights, negatives, older A1111 examples; claims can be model-specific.
- [Hackr: Stable Diffusion Prompts](https://hackr.io/blog/stable-diffusion-prompts) — beginner guide, including weights and negative prompts.
- [Stable Diffusion 1.5 Cheat Sheet](https://supagruen.github.io/StableDiffusion-CheatSheet/) — vocabulary and historical dimensions; explicitly SD 1.5-oriented.
- [ComfyUI CLIPTextEncode](https://docs.comfy.org/built-in-nodes/ClipTextEncode) and [SDXL text encoding](https://docs.comfy.org/built-in-nodes/ClipTextEncodeSdxl) — text-to-conditioning and SDXL inputs.
- Local guidance: [`../../CONTEXT.md`](../../CONTEXT.md) and [`../../comfyui_harness/prompt_recipe.py`](../../comfyui_harness/prompt_recipe.py).
