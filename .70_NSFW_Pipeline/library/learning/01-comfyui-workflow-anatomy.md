# ComfyUI workflow anatomy: prompt to image

A ComfyUI workflow is a graph of nodes connected by typed values. The graph makes model inputs, transformations, and outputs visible. The graph describes operations; checkpoint weights and node implementations provide learned behavior and computation.

## Common text-to-image path

```text
Checkpoint (MODEL, CLIP, VAE)
  ├─ CLIP + positive prompt → positive CONDITIONING ─┐
  ├─ CLIP + negative prompt → negative CONDITIONING ─┤
  └─ MODEL ──────────────────────────────────────────┤
Empty Latent Image (LATENT) ─────────────────────────┤
                                                     ↓
                                                  KSampler
                                                     ↓ LATENT
VAE + VAE Decode → IMAGE → Preview/Save Image
```

## What the pieces mean

- **Checkpoint loader:** the classic single-file loader returns a denoising `MODEL`, a `CLIP` text-encoder interface, and a `VAE`. Newer architectures may use separate model, text-encoder, and VAE files with architecture-specific loaders.
- **Text encoding:** a text encoder tokenizes and encodes prompt text. Its output is a typed `CONDITIONING` value consumed by the sampler. It is not an image, and a phrase is not a guaranteed command.
- **Latent:** the sampler works on a compressed representation rather than final RGB pixels. An empty-latent node establishes dimensions and batch for text-to-image; image-to-image typically starts from an encoded input image latent.
- **KSampler:** combines model, conditioning, latent, seed, steps, CFG, sampler, scheduler, and denoise amount. It iteratively updates the latent according to the model and sampling procedure.
- **VAE decode:** transforms the final latent into pixels (`IMAGE`), which can be viewed or saved.

## A useful mental model

The checkpoint is the learned denoising system; the text encoder translates words into conditioning signals; the sampler iteratively updates noise while using those signals; and the VAE bridges image pixels and latent space. LoRAs alter selected model parameters during generation; they do not replace the entire checkpoint.

This is a simplified map. Some families use transformer denoisers, multiple text encoders, special pooled or spatial conditioning, separate files, or extra inputs. Inspect the actual node types and links instead of assuming every workflow has the classic SD 1.x layout.

## Seeds and settings

A fixed seed gives a repeatable starting noise pattern in a compatible setup. Reproduction also depends on model and LoRA files, prompt and conditioning behavior, sampler and scheduler, dimensions, denoise, software/nodes, and sometimes hardware/kernel details. A seed alone is not a complete recipe.

Steps, CFG, sampler, and scheduler are different controls. Increasing one does not universally improve quality. Compare one controlled change at a time and save the workflow plus model identifiers with the output.

## Reading a workflow

1. Find the node that supplies the denoising model and text encoder.
2. Trace positive and negative conditioning into the sampler.
3. Trace the latent into and out of the sampler.
4. Find the VAE decode and image output.
5. Check for other nodes that alter conditioning, model weights, latent, or pixels.

## Sources

- [ComfyUI core concepts: node properties and typed connections](https://docs.comfy.org/development/core-concepts/properties)
- [ComfyUI CheckpointLoaderSimple implementation](https://github.com/Comfy-Org/ComfyUI/blob/master/nodes.py)
- [ComfyUI CLIPTextEncode](https://docs.comfy.org/built-in-nodes/ClipTextEncode) · [KSampler](https://docs.comfy.org/built-in-nodes/sampling/ksampler) · [DualCLIPLoader](https://docs.comfy.org/built-in-nodes/DualCLIPLoader)
- Local terminology: [`../../CONTEXT.md`](../../CONTEXT.md)
