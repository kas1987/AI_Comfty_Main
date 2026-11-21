# Precision and quantization

A model's `fp16`, `bf16`, `fp8`, `int8`, or `q4` label describes how some weights are stored. It suggests storage and memory tradeoffs, not a quality score or total runtime VRAM requirement.

| Type | Bits | Sign / exponent / significand | Intuition |
|---|---:|---|---|
| FP32 | 32 | 1 / 8 / 23 | Wider precision, more memory |
| FP16 | 16 | 1 / 5 / 10 | More significand detail than BF16; narrower range |
| BF16 | 16 | 1 / 8 / 7 | FP32-like exponent range; fewer significand bits |
| FP8 E4M3 | 8 | 1 / 4 / 3 | Compact, coarse, narrower range |
| FP8 E5M2 | 8 | 1 / 5 / 2 | More range, less detail than E4M3 |

FP8 is floating point; quantization is a broader process that maps values to fewer levels, often integer levels plus scales. GGUF is a container ecosystem and does not by itself specify one bit depth. Models can mix formats across components.

File size is not peak VRAM. Generation also needs activations, temporary workspaces, latent/image buffers, encoders, VAE, attention/sampler buffers, and possibly offload copies. Resolution, batch, architecture, adapters, kernels, and device placement all matter.

Start with the model publisher's supported file and workflow. Confirm the architecture, loader, nodes, and GPU backend support the variant. If memory requires a lower-bit version, compare it with a higher-precision reference while holding prompt, seed, dimensions, and sampling settings steady. Record the exact file variant. No format is universally best.

## Sources

- [Civitai: FP16, BF16, FP8 and Quantization](https://civitai.com/articles/36473/what-are-fp16-bf16-fp8-and-quantization)
- [PyTorch tensor data types](https://docs.pytorch.org/docs/stable/tensor_attributes) — dtype names/layouts.
- [Diffusers quantization guide](https://huggingface.co/docs/diffusers/en/quantization/bitsandbytes) — mechanisms and component caveats.
