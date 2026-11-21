# SD/SDXL/CLIP prompt token economy and focus

Date: 2026-10-03. Sources accessed same day. Scope: why long prompts and many `(word:1.x)` weights dilute trait focus; what primary docs say about length/structure; how to isolate one axis (ethnicity **or** body shape) with pose/scene fixed. Companion strip plan: `2026-10-03-eth-kneel-prompt-strip-ladder.md`. Community field guide (res buckets / lineage syntax / LoRA bands): `2026-10-03-civitai-sdxl-comfyui-field-guide.md`.

## Question

For Matrix Seeding on SDXL-family checkpoints (Pony score-tag lineage vs BSY-style natural-language SDXL), what do primary sources establish about CLIP’s token budget, prompt weighting, and evidence-based isolation of one visual trait?

## Findings (bullets with citations)

### Hard token budget (architecture)

- OpenAI CLIP’s text transformer caps sequence length at **76** content tokens for efficiency; the sequence is bracketed with `[SOS]` / `[EOS]`, so the usual runtime width is **77**. Feature for zero-shot CLIP is the `[EOS]` activation, then projected. ([CLIP paper HTML](https://arxiv.org/html/2103.00020), §2.4 Choosing and Scaling a Model; PDF [arXiv:2103.00020](https://arxiv.org/abs/2103.00020).)
- CompVis Stable Diffusion v1 conditions on a **frozen CLIP ViT-L/14** text encoder (860M UNet + 123M text encoder). ([CompVis stable-diffusion README](https://github.com/CompVis/stable-diffusion/blob/main/README.md).) Same CLIP length constraint applies to that encoder.
- SDXL uses **two** fixed pretrained text encoders: CLIP ViT-L and OpenCLIP ViT-bigG; penultimate outputs are **concatenated on the channel axis** (context dim 2048), plus the **pooled** OpenCLIP embedding as extra conditioning. ([SDXL paper](https://arxiv.org/abs/2307.01952) / [HTML §2.1](https://arxiv.org/html/2307.01952); [SDXL base model card](https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0).) Each encoder still runs its own **77-wide** CLIP-style context; dual encoders increase *channel* width, not free *token* count per encoder.
- Local ComfyUI implements `max_length=77` on SD1/SDXL CLIP paths and packs overflow into additional batches of that length. (`ComfyUI-Art/comfy/sd1_clip.py` `SDClipModel` / `SDTokenizer.tokenize_with_weights`; SDXL dual tokenize in `comfy/sdxl_clip.py`.)

### What “long prompt” actually does at runtime

- AUTOMATIC1111 documents “infinite” length as **chunking**: content is split into chunks of **75** tokens, each padded with start/end to **77**, each chunk encoded by CLIP independently, then embeddings **concatenated on the sequence axis** before the UNet (e.g. 120 tokens → two `(1,77,C)` tensors → `(1,154,C)`). Uppercase `BREAK` forces a new chunk. ([A1111 wiki — Features → Infinite prompt length](https://github.com/AUTOMATIC1111/stable-diffusion-webui/wiki/Features).)
- Consequence (from that mechanism, not folklore): CLIP’s self-attention **never** sees the whole long prompt as one sequence. Tokens past the first chunk are a **separate** encode. Dumping quality synonyms, duplicate pose phrases, and many weighted tags into chunk 1 fills the only window where those tokens can interact inside CLIP; later chunks cannot “focus” earlier tokens.
- ComfyUI’s tokenizer does the same class of packing: when the next word would exceed `max_length - end`, it closes the batch with EOS/pad and starts a new batch (`tokenize_with_weights` in `sd1_clip.py`). Long prompts become multi-section conditioning, not a longer single CLIP context.

### Weighted `(word:1.x)` tags — what they are, why stacking dilutes

- ComfyUI docs: `(beautiful:1.2)` / `(beautiful:0.8)` change importance; bare `(beautiful)` defaults to **1.1**; escape `\(` `\)` for literals. ([ComfyUI CLIPTextEncode](https://docs.comfy.org/built-in-nodes/ClipTextEncode).)
- ComfyUI implementation (not a paper, but first-party runtime): for weights ≠ 1.0, each token embedding is scaled relative to an empty-prompt encode:  
  `z = (z - z_empty) * weight + z_empty`  
  (`ClipTokenWeightEncoder.encode_token_weights` in `sd1_clip.py`). Many large weights amplify many deltas at once; they compete inside the same cross-attention conditioning, they do not create independent “priority lanes.”
- A1111 documents the user-facing syntax: `(word)` → ×1.1, `((word))` → ×1.21, `(word:1.5)` → ×1.5, `[word]` → ÷1.1. ([A1111 wiki — Attention/emphasis](https://github.com/AUTOMATIC1111/stable-diffusion-webui/wiki/Features).) Parser source: [`modules/prompt_parser.py` `parse_prompt_attention`](https://raw.githubusercontent.com/AUTOMATIC1111/stable-diffusion-webui/master/modules/prompt_parser.py).
- A1111 “Original” emphasis multiplies CLIP outputs by per-token multipliers then **renormalizes mean** “to prevent artifacts”; “No norm” skips renormalization and is noted as often better for SDXL. ([`modules/sd_emphasis.py`](https://raw.githubusercontent.com/AUTOMATIC1111/stable-diffusion-webui/master/modules/sd_emphasis.py).) That renormalization is itself evidence that aggressive multi-token weighting distorts the overall embedding magnitude.
- There is **no** Stability/OpenAI peer-reviewed claim of an optimal `(…:1.x)` schedule for generation. Weighting is a **UI post-process on CLIP embeddings**, not part of CLIP training. Treat weight series as a **later** experiment after an unweighted cue works.

### Prompt structure that *is* evidenced

- CLIP zero-shot: distribution gap between bare labels and caption-like text; default template **`A photo of a {label}.`** improved ImageNet zero-shot by **1.3%**; further task-specific prompt customization helps. ([CLIP paper](https://arxiv.org/html/2103.00020), §3.1.4 Prompt Engineering and Ensembling.) Implication for generation: short, task-shaped wording beats a laundry list of unrelated boosters when the goal is one concept.
- CompVis/Stability SDXL card lists known limits (compositionality, faces, photorealism) but does **not** prescribe tag soup or weight stacks. Example prompts in the card are short sentences. ([SDXL model card](https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0/raw/main/README.md).)
- LDM paper establishes **cross-attention conditioning** on text embeddings as the control mechanism; it does not recommend long multi-tag prompts. ([arXiv:2112.10752](https://arxiv.org/abs/2112.10752).)
- Diffusers SDXL docs: positive and negative are separate conditionings; guidance scale trades adherence vs quality — freeze CFG when testing phrase changes. ([Diffusers SDXL](https://huggingface.co/docs/diffusers/en/api/pipelines/stable_diffusion/stable_diffusion_xl).)

### Ideal length — what can and cannot be claimed

- **Claimable:** stay inside **one 75-token content chunk** (plus SOS/EOS) when testing a single trait, so CLIP self-attention and the primary cross-attention block see subject + pose + scene together. Count **tokens**, not comma-separated English words (BPE splits rare words).
- **Not claimable from primary sources:** a universal “ideal word count” (e.g. “40 tokens”) for SDXL photoreal checkpoints. No Stability model card or CLIP/SDXL paper states one. Length is a **hypothesis to ablate**, consistent with local `PROMPT_BENCHMARK.md`.
- Practical structure that matches the sources: **minimal quality prefix (family-correct) → one trait phrase → fixed pose/scene/camera → short negatives**. Add synonyms/weights only after the thin prompt fails the predeclared observable.

### Isolating one trait (ethnicity XOR body shape)

- Experimental logic required by the token budget: if ethnicity, breast anatomy, quality pile, and clothing encyclopedia all compete in the same 75-token window (and via many `(…:1.x)` deltas), you cannot attribute outcome to one axis.
- Evidence-based protocol (architecture + CLIP prompt-engineering + local benchmark rules):
  1. Lock checkpoint, seed(s), sampler, steps, CFG, resolution, pose, camera, scene.
  2. Write the **observable target** before generate (e.g. “warm tan skin + dark wavy hair readable” **or** “breasts hang / not perky-implant,” not both as primary).
  3. Baseline = thin skeleton **without** the trait token.
  4. Variant = baseline + **one** unweighted trait phrase.
  5. Only then: alternate synonym XOR modest weight (e.g. 1.0 → 1.1 → 1.25), one change per cell.
  6. Negatives: short fixed block; test competing-cue negatives as their own factorial (present/absent), not as a growing encyclopedia mid-axis.
- Images alone do not establish a person’s ethnicity; score **adherence to requested appearance cues**, not stereotype or preference-model “correctness.” (`PROMPT_BENCHMARK.md`; CLIP paper also discusses bias/limitations separately.)

### Pony `score_` tags vs natural-language SDXL (BSY-style) — high level, documented

| | **Pony Diffusion V6 XL** | **Plain / photo SDXL finetunes (e.g. BSY Ultra)** |
|---|---|---|
| Quality control | Author-trained **aesthetic rank tags** in captions: preferred prefix `score_9, score_8_up, score_7_up, score_6_up, score_5_up, score_4_up` then description/tags. Solo `score_9` is **weaker** on V6 (training artifact: model latched onto the long string). ([Civitai model 257749](https://civitai.com/models/257749); author article [“What is score_9…”](https://civitai.com/articles/4248).) | No such tags in base SDXL training. Local adapters use short NL quality (e.g. `(RAW photo:1.2), photorealistic, …`) — see `queue_pony_breast_act_loops_families.py` family prefixes. Putting Pony `score_` strings on BSY wastes tokens and is **not** documented as meaningful for that checkpoint. |
| Language | Trained on **captions + tags**; NL works; tags after the main prompt can boost. Does **not** need `hd` / `masterpiece`. Clip skip **2**. ([model 257749](https://civitai.com/models/257749).) | Photo finetunes expect caption-like / RAW-photo language closer to CLIP’s “photo of …” distribution ([CLIP §3.1.4](https://arxiv.org/html/2103.00020)). |
| Negatives | Author: often **no** negative needed; `score_4`/`5` in negative are weak (ranks only go down to 4). ([article 4248](https://civitai.com/articles/4248).) | Negatives still useful for anatomy/clothes/style bleed; keep them short when isolating a trait. |
| Illustrious (related SDXL) | Explicitly supports **NLP + Danbooru tags** (and mixes). ([Illustrious-XL-v1.0 card](https://huggingface.co/OnomaAIResearch/Illustrious-XL-v1.0).) Not a substitute for Pony `score_` semantics. |

Hugging Face `AstraliteHeart/pony-diffusion-v6` README was empty when fetched; treat **Civitai author page + article 4248** as the first-party Pony prompting SoT.

## Implications for Matrix Seeding (ethnicity axis + breast anatomy isolation)

- Hub runs that stack quality piles + dual national anchors + dual skin phrases + hips/curvy + four breast weights + long clothing NEG are **over-subscribed** relative to a 75-token CLIP chunk. Failures there do not diagnose “ethnicity doesn’t work” or “pendulous needs 1.4.”
- Run **two separate ladders** (or two exercise axes), never one prompt that optimizes both:
  - **Ethnicity axis:** thin quality + thin pose/scene + **one** skin + **one** hair + **one** national/ethnic anchor; **no** breast focus tokens; body-shape phrases off unless that is the axis.
  - **Breast / hang axis:** same locked pose/scene/seed; **fixed** thin ethnicity card; add **one** hang cue (`pendulous breasts` unweighted first).
- Family prefix is part of the lock: Pony gets the documented `score_…` string (or a planned ablation of it); BSY gets short RAW/photoreal — **do not cross-apply**.
- Count tokens on the **joined** positive (quality+subject+act+camera). If the joined string spills a second chunk, strip before claiming trait isolation.
- Weights and large negative lists are **stage-2** variables after semantic cues pass screening seeds.

## Minimal ladder recommendation (baseline → +1 token → compare)

Hold constant: checkpoint family + exact ckpt, seed set, steps/CFG/sampler, resolution, pose, scene, camera, family quality prefix, short NEG.

| Step | Positive change | Compare |
|---|---|---|
| **L0** | `quality_min + subject_min + pose_scene_min + camera_min` — **no** axis token | Does lock hold? (identity readable XOR body readable — whichever is *not* under test stays secondary) |
| **L1** | L0 + **one** unweighted axis phrase (e.g. `latina woman` **or** `pendulous breasts`) | Target adherence vs L0; log pose/scene drift |
| **L2** | Only if L1 weak: same phrase `(…:1.2)` **or** one synonym, not both | Weight/synonym help vs side effects |
| **L3** | Optional: one competing cue in NEG (factorial cell), still one change | Positive vs negative contribution |

Stop when the predeclared observable is met. Do not reintroduce masterpiece/8k/cinematic piles, multi-breast synonym stacks, or ethnicity+hang co-optimization in the same step.

Concrete BSY kneel/beach skeleton and ethnicity thin cards: `2026-10-03-eth-kneel-prompt-strip-ladder.md`.

## Sources

1. Radford et al., *Learning Transferable Visual Models From Natural Language Supervision* (CLIP) — https://arxiv.org/abs/2103.00020 / https://arxiv.org/html/2103.00020  
2. Rombach et al., *High-Resolution Image Synthesis with Latent Diffusion Models* — https://arxiv.org/abs/2112.10752  
3. Podell et al., *SDXL: Improving Latent Diffusion Models for High-Resolution Image Synthesis* — https://arxiv.org/abs/2307.01952 / https://arxiv.org/html/2307.01952  
4. Stability AI, SDXL base 1.0 model card — https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0  
5. CompVis, Stable Diffusion README — https://github.com/CompVis/stable-diffusion/blob/main/README.md  
6. ComfyUI, CLIPTextEncode docs — https://docs.comfy.org/built-in-nodes/ClipTextEncode  
7. ComfyUI-Art local CLIP tokenize/weight code — `ComfyUI-Art/comfy/sd1_clip.py`, `comfy/sdxl_clip.py`  
8. AUTOMATIC1111 wiki Features (chunking, BREAK, attention) — https://github.com/AUTOMATIC1111/stable-diffusion-webui/wiki/Features  
9. AUTOMATIC1111 `prompt_parser.py`, `sd_emphasis.py`, `sd_hijack_clip.py` — https://github.com/AUTOMATIC1111/stable-diffusion-webui  
10. Hugging Face Diffusers, Stable Diffusion XL — https://huggingface.co/docs/diffusers/en/api/pipelines/stable_diffusion/stable_diffusion_xl  
11. PurpleSmartAI, Pony Diffusion V6 XL — https://civitai.com/models/257749  
12. PurpleSmartAI, *What is score_9 and how to use it in Pony Diffusion* — https://civitai.com/articles/4248  
13. OnomaAI, Illustrious-XL-v1.0 model card — https://huggingface.co/OnomaAIResearch/Illustrious-XL-v1.0  

**Limits:** No primary source states a universal optimal prompt length or weight schedule for SDXL generation. Dilution claims above follow from CLIP’s fixed context, chunked encoding, and embedding-scale weighting — not from a controlled Stability “long vs short prompt” paper. Checkpoint-specific trait phrases still need local screening seeds.
