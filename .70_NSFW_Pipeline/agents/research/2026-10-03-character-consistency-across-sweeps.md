# Character consistency across SD/SDXL prompt sweeps

**Date:** 2026-10-03 (sources fetched same day)  
**Scope:** What primary / first-party sources establish about holding a *person* or *appearance family* steady when prompts change (ethnicity cards, acts).  
**Local companion:** [`2026-10-03-character-consistency-local.md`](2026-10-03-character-consistency-local.md) (Hub / `eth_strip_focus` operating model).  
**Related:** [`2026-10-03-prompt-token-economy-and-focus.md`](2026-10-03-prompt-token-economy-and-focus.md), [`2026-10-03-eth-kneel-prompt-strip-ladder.md`](2026-10-03-eth-kneel-prompt-strip-ladder.md).

## Question

When Matrix Seeding changes **subject (ethnicity)** or **act** text on SD/SDXL-family checkpoints, what actually preserves identity — prompt tags, fixed seed, trained anchors (LoRA / DreamBooth / textual inversion), or reference-image adapters — and why do eth/act axes so often break the face?

## Findings (with citations)

### 1) Prompt-only locks (physical tags + opposite negatives)

**What the base models admit**

- DreamBooth’s premise is explicit: large text-to-image models **lack** the ability to mimic a *specific* subject from a reference set and re-render it in new contexts using text alone. Personalization is defined as binding a unique identifier via fine-tuning. ([DreamBooth abstract](https://arxiv.org/abs/2208.12242))
- Textual Inversion makes the same gap concrete: unique concepts need new embedding “words” learned from **3–5** images; a single learned word can then be composed into novel sentences. ([Textual Inversion abstract](https://arxiv.org/abs/2208.01618); [project](https://textual-inversion.github.io))
- IP-Adapter’s abstract states it is “very tricky to generate desired images using only text prompt” and that image prompt is the alternative. ([IP-Adapter abstract](https://arxiv.org/abs/2308.06721))

**What text *can* do (family-level, not named ID)**

- Latent Diffusion / Stable Diffusion steer generation with **cross-attention** over text (or other) conditionings; changing the conditioning changes the denoising trajectory. ([LDM paper](https://arxiv.org/abs/2112.10752))
- SDXL still conditions on dual CLIP-style text encoders (CLIP ViT-L + OpenCLIP ViT-bigG) with concatenated context; prompt remains the primary semantic control in stock txt2img. ([SDXL paper](https://arxiv.org/abs/2307.01952); [SDXL base card](https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0))
- ComfyUI documents **positive and negative** conditionings separately on `KSampler`: positive = attributes to include, negative = attributes to exclude; CFG balances adherence vs quality. ([ComfyUI KSampler docs](https://docs.comfy.org/built-in-nodes/KSampler))
- ComfyUI also documents prompt emphasis `(word:1.2)` / `(word:0.8)` on CLIP encode. ([ComfyUI README](https://github.com/comfyanonymous/ComfyUI/blob/master/README.md); [CLIPTextEncode docs](https://docs.comfy.org/built-in-nodes/ClipTextEncode))
- CLIP’s own prompt-engineering result: short, task-shaped templates beat bare labels for zero-shot (e.g. `A photo of a {label}.`). That supports **thin physical cards** over synonym piles when isolating appearance. ([CLIP paper §3.1.4](https://arxiv.org/abs/2103.00020); see also local token-economy note)

**Concrete prompt-lock recipe implied by those sources (not a Stability “character SOP”)**

| Keep in POS (thin) | Put in NEG (opposite traits only) | Do not expect |
|---|---|---|
| Skin + hair + eyes + one national/ethnic anchor | Opposite skin/hair/eye family of the *active* card | Same *named* face across eth cards |
| Fixed pose / camera / quality prefix for the exercise | Short artifact block (quality, wrong sex, clothes if needed) | Tags to override a strong act prior without competition |

There is **no** Stability/HF model-card protocol that guarantees identity from tags alone. Prompt locks buy **appearance-family adherence**, not DreamBooth-level subject ID.

### 2) Fixed seed — what it preserves vs what it does not

**Preserves (when everything else is fixed)**

- Diffusers: diffusion sampling uses RNG for the **initial noisy latent**; a `torch.Generator` / seed makes that noise reproducible for testing and replication. Same prompt + same generator setup → same (or near-same) image within platform tolerances. ([Diffusers — Reproducibility](https://huggingface.co/docs/diffusers/en/using-diffusers/reusing_seeds))
- ComfyUI `KSampler`: `seed` “Used to generate random noise”; docs state the same seed generates identical images **in that sampler’s contract** (noise creation). Source shows `prepare_noise(..., seed, ...)`. ([KSampler docs](https://docs.comfy.org/built-in-nodes/KSampler))
- ComfyUI recovers seeds from PNGs for workflow replay. ([ComfyUI README](https://github.com/comfyanonymous/ComfyUI/blob/master/README.md))

**Does not preserve**

- Diffusers does **not** claim a seed is an identity token. Seed manages randomness of noise; the prompt (and adapters/LoRAs) supply conditioning. Change the prompt → different cross-attention path over the *same* noise → typically a different person/layout. ([Reproducibility guide](https://huggingface.co/docs/diffusers/en/using-diffusers/reusing_seeds); [LDM cross-attention](https://arxiv.org/abs/2112.10752))
- Even with an identical seed, Diffusers/PyTorch warn reproducibility is **not guaranteed** across devices/algos without deterministic settings. ([same Diffusers page](https://huggingface.co/docs/diffusers/en/using-diffusers/reusing_seeds); [PyTorch randomness notes](https://docs.pytorch.org/docs/stable/notes/randomness.html))
- Practical limit for sweeps: a screening seed is a **composition/noise lock for one recipe**, useful for A/B of one axis. It is not a Character LoRA. Across ethnicity cards or acts, treat “same seed, different face” as expected, not a bug.

### 3) Character LoRA / DreamBooth / textual inversion as identity anchors

| Method | What is learned | Inference hook | Strength for “same person, new scene” | Cost / risk |
|---|---|---|---|---|
| **Textual Inversion** | New text-embedding vector(s) for a pseudo-word | Trigger word in prompt; ComfyUI: `embedding:name` in `models/embeddings` | Concept/style/object ID in language space; weaker than full subject FT for hard face ID | Small file; limited capacity ([TI paper](https://arxiv.org/abs/2208.01618); [Diffusers TI training](https://huggingface.co/docs/diffusers/en/training/text_inversion); [ComfyUI README embeddings](https://github.com/comfyanonymous/ComfyUI/blob/master/README.md)) |
| **DreamBooth** | Fine-tunes diffusion weights; binds rare identifier + class prior | Instance prompt with unique token | Explicitly designed for subject recontextualization (new poses/scenes/lighting) | Full or large checkpoint; easy to overfit; prior preservation recommended ([DreamBooth](https://arxiv.org/abs/2208.12242); [Diffusers DreamBooth](https://huggingface.co/docs/diffusers/en/training/dreambooth)) |
| **LoRA** (+ often DreamBooth-LoRA) | Low-rank adapters on UNet (and optionally text encoder) | Load adapter + trigger/caption style | Same personalization goal with small weights; HF documents LoRA combined with DreamBooth | Rank/LR sensitive; still a **subject prior** that will fight an opposing ethnicity axis ([LoRA paper](https://arxiv.org/abs/2106.09685); [Diffusers LoRA](https://huggingface.co/docs/diffusers/en/training/lora)) |

**Diffusers training docs (operational claims)**

- DreamBooth: “associating a special word in the prompt with the example images”; **very sensitive** to hyperparameters / easy to overfit; prior preservation uses class samples so the model keeps class diversity while locking the instance. Training the text encoder helps faces when VRAM allows. ([DreamBooth training guide](https://huggingface.co/docs/diffusers/en/training/dreambooth))
- LoRA: few hundred MB adapters; “can also be combined with other training techniques like DreamBooth”; SDXL LoRA scripts exist. ([LoRA training guide](https://huggingface.co/docs/diffusers/en/training/lora))
- Textual inversion: updates **text embeddings** tied to a special word from few images; UNet frozen. ([TI training guide](https://huggingface.co/docs/diffusers/en/training/text_inversion))

**Implication:** Character LoRA / DreamBooth is the first-party answer to “same person across many prompts.” It is the wrong tool for an **ethnicity-axis** exercise (the LoRA *is* one person; eth cards are different people by design).

### 4) Reference-image methods (IP-Adapter, InstantID) — ComfyUI/core status

**Papers / first-party model docs**

- **IP-Adapter:** lightweight (~22M) adapter with **decoupled cross-attention** for image features vs text; freezes the base UNet; works with text and structural controls; FaceID variants use face embeddings. ([paper](https://arxiv.org/abs/2308.06721); [Tencent README](https://github.com/tencent-ailab/IP-Adapter); [HF `h94/IP-Adapter`](https://huggingface.co/h94/IP-Adapter))
- **Diffusers IP-Adapter guide:** steers with a reference image while keeping a text prompt; `set_ip_adapter_scale` — `1.0` full image strength, `~0.5` balances text vs image; FaceID loads InsightFace embeddings (not CLIP image embeds). ([Diffusers IP-Adapter](https://huggingface.co/docs/diffusers/en/using-diffusers/ip_adapter))
- **InstantID:** zero-shot ID preservation from **one** face image via IdentityNet (strong semantic + weak spatial face/landmark conditions) + text; positioned as avoiding multi-image DreamBooth/LoRA training. ([paper](https://arxiv.org/abs/2401.07519); [HF model card](https://huggingface.co/InstantX/InstantID); [InstantID README](https://github.com/InstantID/InstantID))

**ComfyUI / custom-node status (from those projects’ docs, not folklore)**

| Path | Status per docs |
|---|---|
| ComfyUI **core** built-ins | Documented identity-adjacent feature is **textual inversion embeddings** in `CLIPTextEncode` (`embedding:file`). ([ComfyUI README](https://github.com/comfyanonymous/ComfyUI/blob/master/README.md)). `KSampler` seed/conditioning are built-in. ([KSampler](https://docs.comfy.org/built-in-nodes/KSampler)). No built-in InstantID/IP-Adapter node appears in the ComfyUI docs index. ([docs.comfy.org llms.txt](https://docs.comfy.org/llms.txt)) |
| IP-Adapter in ComfyUI | Upstream README: “IP-Adapter is supported in … ComfyUI ([IPAdapter-ComfyUI](https://github.com/laksjdjf/IPAdapter-ComfyUI) or [ComfyUI_IPAdapter_plus](https://github.com/cubiq/ComfyUI_IPAdapter_plus))” — i.e. **custom nodes**. ([IP-Adapter README](https://github.com/tencent-ailab/IP-Adapter/blob/main/README.md)) |
| InstantID in ComfyUI | Upstream README **ComfyUI** section lists community repos (`cubiq/ComfyUI_InstantID`, etc.) — **custom nodes**. ([InstantID README](https://github.com/InstantID/InstantID)) |
| Diffusers | First-party `load_ip_adapter` API; InstantID also shipped as Diffusers community pipeline (per InstantID release notes). |

**Scale tradeoff (documented):** IP-Adapter README best practice — image-only → `scale=1.0`; multimodal text+image → often `scale≈0.5` for balance; lower scale → more diversity, less image consistency. ([IP-Adapter README](https://github.com/tencent-ailab/IP-Adapter/blob/main/README.md))

### 5) Why ethnicity / act axes often break identity

Grounded mechanisms (not vibes):

1. **Ethnicity axis = subject rewrite**  
   Swapping `swedish woman, very fair skin, platinum blonde…` for `latina woman, warm tan skin…` is a deliberate change of the text conditioning that defines the person. DreamBooth/TI exist precisely because generic text does not pin a unique identity; here the text is *meant* to move the appearance family. ([DreamBooth](https://arxiv.org/abs/2208.12242); [LDM conditioning](https://arxiv.org/abs/2112.10752))

2. **Same noise ≠ same identity under new conditioning**  
   Fixed seed only regenerates the initial noise. New POS/NEG embeddings redirect every cross-attention step. ([Diffusers reproducibility](https://huggingface.co/docs/diffusers/en/using-diffusers/reusing_seeds); [KSampler](https://docs.comfy.org/built-in-nodes/KSampler))

3. **Act / scene tokens compete in the same conditioner**  
   Pose, beach, nude, camera, and quality tags share the CLIP context and UNet cross-attention with skin/hair locks. Long or weighted piles dilute the identity subspace (architecture: CLIP 77-wide context / chunking — see token-economy note; LDM cross-attn). Strong finetune priors (porn-aesthetic lighting, body defaults) can dominate weak face tags.

4. **Negatives are subtractive, not a face codec**  
   Opposite-trait NEGs help suppress competing families (fair vs tan, blonde vs black hair) via negative conditioning ([KSampler](https://docs.comfy.org/built-in-nodes/KSampler)), but they cannot invent a DreamBooth identifier.

5. **Reference / LoRA anchors fight the eth axis**  
   InstantID/IP-Adapter-FaceID and Character LoRAs inject a *specific* face prior. Running them while varying ethnicity cards mixes two contradictory subject controls (text says “change family,” adapter says “keep this face”). InstantID’s own framing contrasts tuning-free ID with multi-image LoRA/DreamBooth — both are **ID locks**, not eth-sweep tools. ([InstantID](https://arxiv.org/abs/2401.07519))

## Matrix Seeding implications

| Lane | Use when | Vary | Lock | Do not |
|---|---|---|---|---|
| **Hub Prompt Exercise / `eth_strip_focus`** | Measure ethnicity *family* readability or one body trait | One axis: subject card **or** hang token **or** act — never eth×act×seed together | Checkpoint, thin quality, pose/camera, screening seed, short NEG | Treat “same woman as run N” as the grade; load Character LoRA; enable IP-Adapter/InstantID |
| **Character LoRA lane** (separate matrix id) | Named persona across acts/cameras | Act / camera / scene only | LoRA (+ trigger), checkpoint, thin subject consistent with training captions | Ethnicity subject pile; opposing eth NEGs; scoring eth drift as LoRA failure |
| **Seed-grid probe** (after thin card wins) | Quantify face variance under prompt lock | Seeds only | Winning thin recipe | Interpret seed churn as “identity method” |
| **Reference-adapter profile** (optional, later) | Likeness from a still without training | Prompt/scene with documented `scale` | Ref image + adapter weights | Assume ComfyUI **core**; upstream docs require **custom nodes** for ComfyUI |

Hub glossary alignment: a **Prompt Exercise** locks recipe/checkpoint/LoRA/screening seed and varies **one** axis ([`CONTEXT.md`](../../../../.000_AI/.70_NSFW_Pipeline/CONTEXT.md)). Character LoRA is a LoRA-stack lock for a different hypothesis, not a subject-axis cell.

## Recommended protocol for `eth_strip` matrix

Concrete sequence for `D:\.000_AI\.75_Manual_Analysis\matrices/eth_strip_focus` (BSY, seed `42100`, thin cards already in `MATRIX.json`):

1. **Grade the right thing**  
   - L0 eth: “skin/hair/eye family matches the card” — not “same face as latina when scoring nordic.”  
   - L1 hang: fixed winning eth card; only breast/hang cue changes.

2. **Prompt-lock only (v1 — current)**  
   - POS: `quality_min + one thin subject + act_min + camera_min`.  
   - NEG: `neg_base + neg_opposite` for the active card only (as in `MATRIX.json`).  
   - No Character LoRA, no IP-Adapter/InstantID, no fat quality/breast synonym piles ([strip ladder](2026-10-03-eth-kneel-prompt-strip-ladder.md)).

3. **Seed probe (v2)**  
   - Freeze one winning L0 card; `seed_mode=grid`.  
   - Record how much face/body moves — documents seed ≠ identity ([Diffusers](https://huggingface.co/docs/diffusers/en/using-diffusers/reusing_seeds)).

4. **Act hold (only after eth card is thin and readable)**  
   - New exercise: lock one subject card + seed; vary **act** alone.  
   - Expect identity stress; if face collapses, that is act-prior competition, not a broken seed.

5. **Character LoRA lane (v3 — separate matrix)**  
   - Train or load one persona LoRA on the **same checkpoint family** (Diffusers DreamBooth-LoRA path is the first-party training reference).  
   - Lock LoRA + checkpoint; vary act/camera; subject text stays consistent with training.  
   - Do **not** fold into eth_strip phases until the thin ladder finishes — otherwise prompt vs LoRA is confounded.

6. **Reference adapters**  
   - Out of band unless a dedicated Comfy profile installs the custom nodes named by IP-Adapter/InstantID READMEs. Prefer Diffusers docs for scale/FaceID behavior if prototyping outside Art whitelist.

## Sources

### Papers
- [DreamBooth (arXiv:2208.12242)](https://arxiv.org/abs/2208.12242)
- [An Image is Worth One Word — Textual Inversion (arXiv:2208.01618)](https://arxiv.org/abs/2208.01618)
- [LoRA (arXiv:2106.09685)](https://arxiv.org/abs/2106.09685)
- [IP-Adapter (arXiv:2308.06721)](https://arxiv.org/abs/2308.06721)
- [InstantID (arXiv:2401.07519)](https://arxiv.org/abs/2401.07519)
- [Latent Diffusion Models (arXiv:2112.10752)](https://arxiv.org/abs/2112.10752)
- [SDXL (arXiv:2307.01952)](https://arxiv.org/abs/2307.01952)
- [CLIP (arXiv:2103.00020)](https://arxiv.org/abs/2103.00020)

### Stability / Hugging Face
- [SDXL base 1.0 model card](https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0)
- [Diffusers — Reproducibility (seeds)](https://huggingface.co/docs/diffusers/en/using-diffusers/reusing_seeds)
- [Diffusers — DreamBooth training](https://huggingface.co/docs/diffusers/en/training/dreambooth)
- [Diffusers — LoRA training](https://huggingface.co/docs/diffusers/en/training/lora)
- [Diffusers — Textual Inversion training](https://huggingface.co/docs/diffusers/en/training/text_inversion)
- [Diffusers — IP-Adapter usage](https://huggingface.co/docs/diffusers/en/using-diffusers/ip_adapter)
- [InstantX/InstantID model card](https://huggingface.co/InstantX/InstantID)
- [h94/IP-Adapter](https://huggingface.co/h94/IP-Adapter)

### ComfyUI / project first-party
- [ComfyUI README (embeddings, seeds in PNG, emphasis)](https://github.com/comfyanonymous/ComfyUI/blob/master/README.md)
- [ComfyUI KSampler docs](https://docs.comfy.org/built-in-nodes/KSampler)
- [ComfyUI CLIPTextEncode docs](https://docs.comfy.org/built-in-nodes/ClipTextEncode)
- [ComfyUI docs index (llms.txt)](https://docs.comfy.org/llms.txt)
- [IP-Adapter README (ComfyUI custom-node note)](https://github.com/tencent-ailab/IP-Adapter/blob/main/README.md)
- [InstantID README (ComfyUI custom-node list)](https://github.com/InstantID/InstantID)
