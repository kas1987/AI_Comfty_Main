# LoRA concepts and training

A LoRA (Low-Rank Adaptation) is a relatively small set of learned parameter updates applied to a base model. It adds a specialization—such as a concept, style, or character—without replacing the whole checkpoint. During inference a loader applies the adapter to compatible model layers; strength controls its contribution. The best strength and trigger depend on the adapter.

## Compatibility comes first

Treat the base checkpoint family and architecture as part of the LoRA's identity. Similar names do not make families interchangeable. A Pony LoRA is not automatically valid for SDXL, Illustrious, Flux, or a newer transformer family. Check the model card, architecture, trigger/caption guidance, and tested examples. Use the loader intended for that architecture; a LoRA may affect the denoiser, text encoder, or both.

## Training, conceptually

1. **Choose target and base model.** Define what the adapter should learn and where it must work.
2. **Build a dataset.** Use consistent, authorized images that represent the target. Remove near-duplicates, unrelated subjects, severe artifacts, and contradictory examples.
3. **Caption intentionally.** Captions tell training which features are constant and which should remain prompt-controllable. A trigger phrase can identify the concept while captions describe variable pose, clothing, background, and lighting; the best convention depends on the objective and trainer.
4. **Set parameters.** Resolution/crops, repeats, batch, learning rate, optimizer, rank, epochs/steps, regularization, and precision affect memory and what is learned. There is no universal preset.
5. **Save checkpoints during training.** Test several checkpoints; the final epoch is not automatically best.
6. **Evaluate varied prompts and seeds.** Test the intended base model, poses/backgrounds/clothing, and trigger behavior. Look for overfitting and dataset-context leakage.
7. **Record provenance.** Base model/version, trainer/version, dataset policy, captions, settings, selected epoch, trigger, and known limits.

Rank controls capacity in many implementations; raising it can add capacity and file size but is not automatically better. Inference strength scales the adapter contribution, not a universal percentage of identity. Compare values on fixed seeds and prompts.

## The linked Civitai guide

Its enduring structure—dataset, settings/training, then testing—is a useful map. The article says it is a copy and points to an updated version elsewhere. Treat its exact applications, interface steps, settings, and version assumptions as historical; use current trainer documentation for an actual run.

## Local practice

- LoRA family cards: [`../../manual_analysis/cookbooks/lora/INDEX.md`](../../manual_analysis/cookbooks/lora/INDEX.md)
- Kohya operations: [LoRA Lab training guide](../../../../.000_AI_LoRA_Lab/docs/training/README.md)
- Local cards require grading generated samples; an epoch file alone is not an accepted result.

## Sources

- [Civitai: Make your own Loras, easy and free](https://civitai.com/articles/4/make-your-own-loras-easy-and-free) — older tutorial; follow its updated-version link for current steps.
- [Civitai search: SDXL LoRA articles](https://civitai.com/search/articles?sortBy=articles_v5&query=sdxl%20lora) — dynamic discovery page, not a stable source.
- [Hugging Face Diffusers LoRA loader](https://huggingface.co/docs/diffusers/en/api/loaders/lora)
- [Hugging Face PEFT inference guide](https://huggingface.co/docs/diffusers/tutorials/using_peft_for_inference) — SD/SDXL UNet versus transformer families.
- [Hugging Face Diffusers training overview](https://huggingface.co/docs/diffusers/training/overview)

