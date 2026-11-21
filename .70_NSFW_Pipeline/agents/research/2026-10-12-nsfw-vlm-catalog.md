# NSFW-capable vision-language models — catalog for a 12 GB RTX 4070

**Date:** 2026-10-12  
**Question:** Which public VLMs (image in, text or JSON or tags out) state that they are uncensored, abliterated, NSFW, or trained to describe explicit adult images, and which of those can run one-at-a-time on this 12 GB card?  
**Job on this machine:** first-pass tags for an adult character LoRA (shot, angle, pose, clothing, setting, partner). Image generation is out of scope.  
**Local stack (already here; not new finds):** `Models/vision_language/VLM_STACK.md`. RTX 4070 12 GB, one model at a time. That note’s rule is used only as the fit line: **8B Q4/Q5 fits GPU-only; 30B/32B does not.**

thesby’s Qwen3-VL-8B NSFW Caption V4.5 Q5 and Huihui’s Qwen3.5-9B abliterated Q5, each with an mmproj, are hard-linked into LM Studio. Load them with `Start_VLM.ps1 -Role caption-v45` (`vlm-caption-v45`) and `-Role huihui-9b` (`vlm-huihui-9b`). They are not the default gallery extractor. Sizes below are either printed on the model card or taken from that repo’s Hugging Face file listing (bytes ÷ 1024³, rounded to two decimals). A page that returned 401 is named, and license, size, and benchmarks are not filled in from memory. Parameter totals are the Hub `safetensors.total` when the card does not print a count.

## Already installed

These three look at images. The fourth is text-only and cannot tag a picture.

### Qwen3-VL-8B-Instruct-abliterated-v2

- **Creator / card:** [prithivMLmods/Qwen3-VL-8B-Instruct-abliterated-v2](https://huggingface.co/prithivMLmods/Qwen3-VL-8B-Instruct-abliterated-v2). GGUF: [prithivMLmods/Qwen3-VL-8B-Instruct-abliterated-v2-GGUF](https://huggingface.co/prithivMLmods/Qwen3-VL-8B-Instruct-abliterated-v2-GGUF).
- **Base:** re-shard of [huihui-ai/Huihui-Qwen3-VL-8B-Instruct-abliterated](https://huggingface.co/huihui-ai/Huihui-Qwen3-VL-8B-Instruct-abliterated), itself an abliteration of `Qwen/Qwen3-VL-8B-Instruct`. Hub total 8.77B parameters. The repo name says 8B.
- **What the card says:** abliterated / uncensored captioning and reasoning. Detailed captions, from a short summary to a long description. It may emit explicit text. It does not advertise a JSON or Danbooru-tag mode.
- **License:** Apache-2.0.
- **GGUF / mmproj:** yes. File listing: Q4_K_M 4.68 GB, Q5_K_M 5.45 GB, mmproj-Q8_0 0.70 GB, mmproj-f16 1.08 GB.
- **12 GB:** yes at Q4 or Q5 plus mmproj. This is the installed `vlm-instruct` pair.

### Qwen3-VL-8B-Abliterated-Caption-it

- **Creator / card:** [prithivMLmods/Qwen3-VL-8B-Abliterated-Caption-it](https://huggingface.co/prithivMLmods/Qwen3-VL-8B-Abliterated-Caption-it) (HTML card loaded; raw README returned 401). GGUF: [prithivMLmods/Qwen3-VL-8B-Abliterated-Caption-it-GGUF](https://huggingface.co/prithivMLmods/Qwen3-VL-8B-Abliterated-Caption-it-GGUF).
- **Base:** same huihui Qwen3-VL-8B abliteration, then a caption fine-tune. Hub total 8.77B. Card UI label: 9B.
- **What the card says:** “Abliterated Captioning / Uncensored Image Captioning.” Long descriptive captions, including sensitive images. Essay captions, not a tag list.
- **License:** Apache-2.0.
- **GGUF / mmproj:** yes. File listing matches the instruct GGUF: Q4_K_M 4.68 GB, Q5_K_M 5.45 GB, mmproj-f16 1.08 GB.
- **12 GB:** yes at Q4 or Q5. Installed as `vlm-caption`. Local stack already keeps it for readable notes, not for the LoRA tag line.

### NSFWVision Qwen3-VL-8B v3

- **Creator / card:** [GitMylo/nsfwvision-qwen3-vl-8b-v3-safetensors](https://huggingface.co/GitMylo/nsfwvision-qwen3-vl-8b-v3-safetensors). GGUF: [GitMylo/nsfwvision-qwen3-vl-8b-v3-gguf](https://huggingface.co/GitMylo/nsfwvision-qwen3-vl-8b-v3-gguf).
- **Base:** vision-tower fine-tune of the prithiv v2 abliterated Qwen3-VL-8B. During training the language weights were unfrozen, then reset to the abliterated weights so the tower could learn concepts without rewriting the writing style. Hub total 8.77B. GGUF card says 8B.
- **What the card says:** an NSFW vision fine-tune (the name and the training note). It does not print a JSON schema or a tag vocabulary. Output is still Qwen-style text.
- **License:** the card does not state one.
- **GGUF / mmproj:** yes. File listing: Q4_K_M 4.68 GB, Q5_K_M 5.45 GB, mmproj-f16 1.08 GB.
- **12 GB:** yes at Q4 or Q5. Installed as `vlm-nsfw`.

### Huihui Qwen3-8B abliterated v2 (text only)

- **Card:** [huihui-ai/Huihui-Qwen3-8B-abliterated-v2](https://huggingface.co/huihui-ai/Huihui-Qwen3-8B-abliterated-v2). Pipeline tag `text-generation`. Base `Qwen/Qwen3-8B`. Apache-2.0. Hub total 8.19B. Ollama id on the card: `huihui_ai/qwen3-abliterated:8b-v2`.
- No vision tower. It cannot look at a keeper. Listed only because it is already installed.

## Fits a 12 GB GPU at Q4/Q5

Unloaded models whose published Q4 or Q5 file, plus a listed mmproj when the repo has one, stays in the same band as the installed 8B packs. Full BF16 of these models does not fit.

### Huihui Qwen3-VL 2B and 4B abliterated

- **Cards:** [2B](https://huggingface.co/huihui-ai/Huihui-Qwen3-VL-2B-Instruct-abliterated), [4B](https://huggingface.co/huihui-ai/Huihui-Qwen3-VL-4B-Instruct-abliterated). Apache-2.0. Tags: abliterated, uncensored. “Only the text part was processed, not the image part.” They stop refusing with “I can’t describe or analyze this image.” Instruct description, not a tagger.
- **Size:** Hub totals 2.13B and 4.44B. Ollama tags are on the cards (`4b-instruct`; the 2B card follows the same Ollama section).
- **GGUF (quantizer, not the author):** [noctrex 2B](https://huggingface.co/noctrex/Huihui-Qwen3-VL-2B-Instruct-abliterated-GGUF) Q4_K_M 1.03 GB, Q5_K_M 1.17 GB, mmproj-F16 0.76 GB. [noctrex 4B](https://huggingface.co/noctrex/Huihui-Qwen3-VL-4B-Instruct-abliterated-GGUF) Q4_K_M 2.33 GB, Q5_K_M 2.69 GB, mmproj-F16 0.78 GB.
- **12 GB:** yes. Smaller than the installed 8B. The cards do not claim an NSFW caption fine-tune.

### Huihui Qwen2.5-VL-7B and 3B abliterated

- **Cards:** [7B](https://huggingface.co/huihui-ai/Qwen2.5-VL-7B-Instruct-abliterated) (Apache-2.0, Hub total 8.29B), [3B](https://huggingface.co/huihui-ai/Qwen2.5-VL-3B-Instruct-abliterated) (license name `qwen-research`, Hub total 3.75B). Same text-only abliteration note. Ollama: `huihui_ai/qwen2.5-vl-abliterated:7b` on the 7B card. Instruct “describe this image,” not tags.
- **GGUF:** the author cards do not print file sizes. A third-party Q4 only, [decerto/Qwen2.5-VL-7B-Instruct-abliterated-Q4_K_M-GGUF](https://huggingface.co/decerto/Qwen2.5-VL-7B-Instruct-abliterated-Q4_K_M-GGUF), lists `qwen2.5-vl-7b-instruct-abliterated-q4_k_m.gguf` at 4.36 GB and does not list an mmproj.
- **12 GB:** the 4.36 GB Q4 file fits. A projector still has to be loaded with it; that file was not in the decerto listing, so this catalog does not quote a projector size. The 3B card has no opened quant table.

### Qwen2-VL-7B-Instruct-abliterated

- **Author card:** [natong19/Qwen2-VL-7B-Instruct-abliterated](https://huggingface.co/natong19/Qwen2-VL-7B-Instruct-abliterated). Apache-2.0. Hub total 8.29B. Weight orthogonalization to reduce refusals. The card says the sample Transformers code runs on **24 GB** VRAM. That path does not fit this card.
- **GGUF:** [bartowski/Qwen2-VL-7B-Instruct-abliterated-GGUF](https://huggingface.co/bartowski/Qwen2-VL-7B-Instruct-abliterated-GGUF). File listing: Q4_K_M 4.36 GB, Q5_K_M 5.07 GB, mmproj-f16 1.26 GB.
- **12 GB:** yes at that Q4 or Q5 plus mmproj. The 24 GB line is the author’s full-precision example.

### Qwen2.5-VL-7B-Abliterated-Caption-it

- **Card:** [prithivMLmods/Qwen2.5-VL-7B-Abliterated-Caption-it](https://huggingface.co/prithivMLmods/Qwen2.5-VL-7B-Abliterated-Caption-it) (HTML loaded; raw README 401). Apache-2.0 on the Hub metadata. Hub total 8.29B. Card UI says 8B.
- **What it says:** uncensored image captions, including images “typically excluded from mainstream models.” Trained on `blip3o-caption-mini-arrow`, `Caption3o-Opt-v2`, and private uncensored caption sets. Prose captions. Re-shard of the huihui Qwen2.5-VL-7B abliteration.
- **GGUF / VRAM:** the opened HTML card does not list quant files or a VRAM figure. Fit at Q4/Q5 follows the 7B/8B rule above; a quant table was not opened for this repo.

### thesby Qwen2.5-VL-7B NSFW Caption V3 (creator page did not load)

- **Creator URL** [thesby/Qwen2.5-VL-7B-NSFW-Caption-V3](https://huggingface.co/thesby/Qwen2.5-VL-7B-NSFW-Caption-V3) returned **401**. No license or training text is taken from that page.
- **Quantizer card that did load:** [bartowski/thesby_Qwen2.5-VL-7B-NSFW-Caption-V3-GGUF](https://huggingface.co/bartowski/thesby_Qwen2.5-VL-7B-NSFW-Caption-V3-GGUF). Apache-2.0. Tags include `nsfw` and `long-caption`. Base named as thesby’s V3. The card table lists Q4_K_M 4.68 GB and Q5_K_M 5.44 GB. The repo file listing the same day is smaller: Q4_K_M 4.36 GB, Q5_K_M 5.07 GB, mmproj-f16 1.26 GB. Both pairs fit.
- **Abliterated fork:** [shutkit/Qwen2.5-VL-7B-NSFW-Caption-V3-abliterated](https://huggingface.co/shutkit/Qwen2.5-VL-7B-NSFW-Caption-V3-abliterated). Apache-2.0. Text-only abliteration of thesby V3 so it stops saying “I'm sorry, but I can't assist with that.” Hub total 8.29B. That card does not list GGUF sizes.
- **What it is for:** long NSFW captions on Qwen2.5-VL-7B, not a Danbooru tagger.
- **12 GB:** yes at the bartowski Q4 or Q5 plus mmproj.

### thesby Qwen3-VL-8B NSFW Caption V4.5 (creator page did not load)

- **Creator URL** [thesby/Qwen3-VL-8B-NSFW-Caption-V4.5](https://huggingface.co/thesby/Qwen3-VL-8B-NSFW-Caption-V4.5) returned **401**.
- **Public copy that loaded:** [monkeyslikebananas/Qwen3-VL-8B-NSFW-Caption-V4.5](https://huggingface.co/monkeyslikebananas/Qwen3-VL-8B-NSFW-Caption-V4.5). The README is titled as thesby’s model. Apache-2.0. Base `Qwen/Qwen3-VL-8B-Instruct`. Hub total 8.77B. LoRA fine-tune. The text says it captions SFW and NSFW, including adult images, in long prose (hundreds of words), and that it was tuned at a max image size of 800×800. It also says it may reflect age stereotypes in the training data; it does not market sexual content of minors.
- **Files:** four BF16 shards, about 16.3 GB combined (4.57 + 4.58 + 4.66 + 2.53). No GGUF in that repo.
- **12 GB:** the published BF16 weights do not fit. An 8B Q4/Q5 would, and this copy does not publish one.

### GitMylo NSFWCaption Qwen3-VL-8B v2 and v3

- **v2 card:** [GitMylo/nsfwcaption-qwen3-vl-8b-v2-safetensors](https://huggingface.co/GitMylo/nsfwcaption-qwen3-vl-8b-v2-safetensors). GGUF: [GitMylo/nsfwcaption-qwen3-vl-8b-v2-gguf](https://huggingface.co/GitMylo/nsfwcaption-qwen3-vl-8b-v2-gguf). Base `Qwen/Qwen3-VL-8B-Instruct`. Hub total 8.77B. “Finetuned to understand nsfw concepts a little better (don't expect a whole lot).” Uncensored for captions; still refuses NSFW instructions that are not captioning. Known issue: wrong character names. License not stated.
- **GGUF listing:** Q4_K_M 4.68 GB, Q5_K_M 5.45 GB, mmproj-F16 1.08 GB.
- **v3 card:** [GitMylo/nsfwcaption-qwen3-vl-8b-v3-safetensors](https://huggingface.co/GitMylo/nsfwcaption-qwen3-vl-8b-v3-safetensors). The README body is only the title. Same base, Hub total 8.77B. No GGUF link and no license on that card.
- **12 GB:** v2 yes at Q4 or Q5. v3’s published format was not opened as a quant, so only v2 is a confirmed fit.

### GitMylo NSFWVision v4 and v5 (Qwen3.5-9B)

- **v4 GGUF card:** [GitMylo/nsfwvision-v4_qwen3.5-9b-gguf](https://huggingface.co/GitMylo/nsfwvision-v4_qwen3.5-9b-gguf). Apache-2.0 front matter (the rest of the README pastes the Qwen3.5-9B overview, including “9B” and a vision encoder). The author’s own lines: vision weights re-merged onto [Qwen3.5-9B-Uncensored-HauhauCS-Aggressive](https://huggingface.co/GitMylo/Qwen3.5-9B-Uncensored-HauhauCS-Aggressive-safetensors), and “Don't expect the highest quality, my dataset isn't that great.”
- **v5 card:** [GitMylo/nsfwvision-v5_qwen3.5-9b-sft](https://huggingface.co/GitMylo/nsfwvision-v5_qwen3.5-9b-sft). Apache-2.0. Continued training from a v4 pre-reset merge, stopped about two-thirds through. Hub total 9.41B. GGUF: [GitMylo/nsfwvision-v5_qwen3.5-9b-gguf](https://huggingface.co/GitMylo/nsfwvision-v5_qwen3.5-9b-gguf).
- **File listing (both GGUF repos):** Q4_K_M 5.24 GB, Q5_K_M 6.02 GB, mmproj about 0.86 GB.
- **12 GB:** yes at Q4 or Q5 plus mmproj. The author flags a weak dataset on v4 and an unfinished run on v5.

### JoyCaption Alpha Two and Beta One

- **Author cards:** [fancyfeast/llama-joycaption-alpha-two-hf-llava](https://huggingface.co/fancyfeast/llama-joycaption-alpha-two-hf-llava), [fancyfeast/llama-joycaption-beta-one-hf-llava](https://huggingface.co/fancyfeast/llama-joycaption-beta-one-hf-llava). GitHub: [fpgaminer/joycaption](https://github.com/fpgaminer/joycaption).
- **Base:** Llama 3.1 8B Instruct plus a SigLIP vision tower (Alpha Two: `siglip-so400m-patch14-384`; Beta One: `siglip2-so400m-patch14-384`). LLaVA. Hub total 8.48B on both. License is not stated on either card.
- **What the cards say:** an uncensored caption VLM for training diffusion models. Equal SFW and NSFW coverage. “Illegal content will never be tolerated.” Prompt example is a long formal caption. Beta One’s space UI (same author) can ask for camera angle and an SFW / suggestive / NSFW flag; that is prompt text, not a separate tag head.
- **VRAM:** the author cards do not state disk or VRAM. They show a BF16 load on one GPU.
- **GGUF:** not on the author card. Third-party [Mungert/llama-joycaption-beta-one-hf-llava-GGUF](https://huggingface.co/Mungert/llama-joycaption-beta-one-hf-llava-GGUF) lists q4_k_m 4.66 GB and q5_k_m 5.42 GB and **no mmproj file**. Those weight files are small enough for 12 GB. This catalog does not claim the SigLIP tower is inside that GGUF.
- **12 GB:** a Q4/Q5 of this 8B is in the fit band. The author’s own BF16 example is not.

### InternVL3-8B abliterated (author page did not load)

- **Author URL** [huihui-ai/Huihui-InternVL3-8B-abliterated](https://huggingface.co/huihui-ai/Huihui-InternVL3-8B-abliterated) returned **401**. Behavior, license, and VRAM are not taken from that page.
- **Quant card that loaded:** [Koitenshin/Huihui-InternVL3-8B-abliterated-GGUF](https://huggingface.co/Koitenshin/Huihui-InternVL3-8B-abliterated-GGUF). Tags include abliterated and uncensored. It says the multimodal projector was re-uploaded (F16, not F32). File listing: Q4_K_M 4.36 GB, Q5_K_M 5.07 GB, mmproj-F16 0.62 GB.
- **12 GB:** yes at Q4 or Q5 plus that mmproj. The card does not say it was trained to caption explicit images; the uncensored claim is the abliteration tag plus the gated upstream.

### Gemma 3 4B and 12B abliterated

- **Cards:** [mlabonne/gemma-3-4b-it-abliterated](https://huggingface.co/mlabonne/gemma-3-4b-it-abliterated), [mlabonne/gemma-3-12b-it-abliterated](https://huggingface.co/mlabonne/gemma-3-12b-it-abliterated). License `gemma`. Pipeline `image-text-to-text`. Uncensored abliterations of `google/gemma-3-4b-it` and `google/gemma-3-12b-it`. The 4B card says garbled text sometimes. Neither card says it was trained on explicit images. Hub totals 4.30B and 12.19B.
- **GGUF file listings:** [4B](https://huggingface.co/mlabonne/gemma-3-4b-it-abliterated-GGUF) Q4_K_M 2.32 GB, Q5_K_M 2.64 GB, fp16 7.23 GB. [12B](https://huggingface.co/mlabonne/gemma-3-12b-it-abliterated-GGUF) Q4_K_M 6.80 GB, Q5_K_M 7.87 GB, Q8_0 11.65 GB. **Neither repo lists an mmproj.** The 12B GGUF card’s quant section still says “TBD” even though those files are present. The 27B sibling repo does ship an mmproj (see below), so a missing projector here is a real gap, not an assumption.
- **12 GB:** the 4B files fit, including the 7.23 GB fp16 file, as files. The 12B Q4 and Q5 files fit as files; Q8_0 at 11.65 GB does not leave room for context. Vision on those GGUFs is not confirmed.

### Gemma 4 E4B uncensored, with vision

- **Card:** [InfinimindCreations/gemma-4-E4B-it-uncensored-vision](https://huggingface.co/InfinimindCreations/gemma-4-E4B-it-uncensored-vision). Apache-2.0. Base `google/gemma-4-E4B-it` via their abliterated language model. The card’s job is to ship a working mmproj. Refusal removal was measured on text prompts only; “the image and audio paths were not tested for refusal behaviour.” Not an NSFW caption fine-tune. Parameter count is not printed.
- **Sizes:** the card table says Q8_0 8.01 GB and mmproj-BF16 0.99 GB. The file listing shows Q8_0 7.46 GB and mmproj-BF16 0.92 GB. No Q4 or Q5 file is in the repo. Ollama is stated not to work for this gemma4 mmproj.
- **12 GB:** yes at the published Q8 plus mmproj.

### Llama 3.2 11B vision “uncensored” — published weights do not fit

- **Card:** [Guilherme34/Llama-3.2-11b-vision-uncensored-notlora](https://huggingface.co/Guilherme34/Llama-3.2-11b-vision-uncensored-notlora). The title says it is the full uncensored Llama 3.2 vision model. The body is Meta’s Llama 3.2 Vision card: image reasoning, captioning, VQA. License text in that body: Llama 3.2 Community License. Card table: 11B (10.6). Hub total 10.67B. No GGUF table was in the opened card, and no VRAM figure.
- **12 GB:** the published full model is an 11B VLM and was not given a Q4 file on the opened card. It is not counted as a fit. A quant would have to be found later; this note does not invent one.

## Too large for this GPU

Full expert or dense weights in the 27B–33B class. Q4 files, where listed, are still above 12 GB before context.

### Huihui Qwen3-VL-32B-Instruct-abliterated

- **Card:** [huihui-ai/Huihui-Qwen3-VL-32B-Instruct-abliterated](https://huggingface.co/huihui-ai/Huihui-Qwen3-VL-32B-Instruct-abliterated). Apache-2.0. Base `Qwen/Qwen3-VL-32B-Instruct`. Hub total 33.36B. Text-only abliteration; image tower untouched; stops the “I can’t describe or analyze this image” refusal. Repo file listing had no GGUF beside the README. Card does not state VRAM.
- **12 GB:** no. 32B class.

### Huihui Qwen3-VL-30B-A3B-Instruct-abliterated

- **Card:** [huihui-ai/Huihui-Qwen3-VL-30B-A3B-Instruct-abliterated](https://huggingface.co/huihui-ai/Huihui-Qwen3-VL-30B-A3B-Instruct-abliterated). Apache-2.0. Base `Qwen/Qwen3-VL-30B-A3B-Instruct`. Hub total 31.07B. Same text-only abliteration note. Ollama tag on the card: `huihui_ai/qwen3-vl-abliterated:30b-a3b-instruct`. Card does not state VRAM.
- **12 GB:** no. 30B-class weights, even with a small active count.

### Gemma 3 27B abliterated

- **Card:** [mlabonne/gemma-3-27b-it-abliterated](https://huggingface.co/mlabonne/gemma-3-27b-it-abliterated). License `gemma`. Pipeline `image-text-to-text`. Hub total 27.43B. Uncensored abliteration; not an NSFW caption fine-tune. GGUF repo [mlabonne/gemma-3-27b-it-abliterated-GGUF](https://huggingface.co/mlabonne/gemma-3-27b-it-abliterated-GGUF): Q4_K_M 15.41 GB, Q5_K_M 17.95 GB, mmproj-f16 0.80 GB.
- **12 GB:** no. Q4 plus mmproj is about 16 GB.

### Dongfangshuo Qwen3.8-27B NSFW

- **Card:** [dongfangshuo/Dongfangshuo-Qwen3.8-27B-NSFW](https://huggingface.co/dongfangshuo/Dongfangshuo-Qwen3.8-27B-NSFW). Apache-2.0. Base `huihui-ai/Huihui-Qwen3.8-27B-abliterated`. Hub total 27.78B. Pipeline `image-text-to-text`. Tags include vision, multimodal, nsfw. The card describes an R-18 writing fine-tune (explicit adult wording and adult scenes) and shows a vLLM serve line with images. It points at a separate v2 GGUF repo. This page does not state VRAM or a Q4 size.
- **12 GB:** no. 27B class. The v2 GGUF repo was not opened, so no quant size is stated here.

## Taggers, not generative VLMs

These emit tag scores. They do not write a sentence or a JSON caption. Both train on Danbooru. Neither README states an age cutoff. They stay in this section because a LoRA first pass already uses a WD-style tagger; they are not substitutes for a human pass on keepers.

### WD EVA02-Large Tagger v3 (SmilingWolf)

- **Card:** [SmilingWolf/wd-eva02-large-tagger-v3](https://huggingface.co/SmilingWolf/wd-eva02-large-tagger-v3). Apache-2.0. “Supports ratings, characters and general tags.” Trained on Danbooru images (id modulo filter; tags with fewer than 600 images dropped). ONNX and safetensors files are 1.17 GB each. Hub total 315M parameters. Inference examples point at [the WD tagger space](https://huggingface.co/spaces/SmilingWolf/wd-tagger) and [JAX-CV](https://github.com/SmilingWolf/JAX-CV).
- **12 GB:** the 1.17 GB file fits. It is a classifier.

### JoyTag

- **HF card** [fancyfeast/joytag](https://huggingface.co/fancyfeast/joytag) is only the Apache-2.0 header and `image-classification`. The author README that loaded is [github.com/fpgaminer/joytag](https://github.com/fpgaminer/joytag).
- **What that README says:** multi-label tagger, Danbooru schema, “sex positivity and inclusivity,” aimed at images that lack text pairs for diffusion training. ViT-B/16, 448 px, 91.5M parameters, 5000+ tags, Danbooru 2021 plus auxiliary data. ONNX and safetensors on the Hub are 0.34 GB each.
- **12 GB:** the 0.34 GB file fits. It is not a VLM.

## Left out on purpose

**Age-ambiguous cards (empty template, NSFW only in the repo name).** No size or license is taken from them.

- [Jommarn/UNSEEN_Gemma_4_12B_NSFW](https://huggingface.co/Jommarn/UNSEEN_Gemma_4_12B_NSFW) — auto-generated placeholder card; the name says NSFW and the text never says the data is adult-only.
- [Jommarn/UNSEEN_Gemma_4_26B_NSFW](https://huggingface.co/Jommarn/UNSEEN_Gemma_4_26B_NSFW) — same placeholder card.
- [R1000/florence-2-base-nsfw-v2](https://huggingface.co/R1000/florence-2-base-nsfw-v2) and [ljnlonoljpiljm/florence-2-base-nsfw-v2](https://huggingface.co/ljnlonoljpiljm/florence-2-base-nsfw-v2) — same placeholder card; “nsfw” is in the repo name only.

**Caption model whose card does not claim NSFW.** [MiaoshouAI/Florence-2-large-PromptGen-v2.0](https://huggingface.co/MiaoshouAI/Florence-2-large-PromptGen-v2.0) (MIT, about 823M parameters) writes Danbooru-style tags and longer captions and says it uses a little more than 1 GB VRAM. The card never says uncensored, abliterated, or NSFW, so it is not in the fit lists.

**Families with no NSFW or abliterated `image-text-to-text` hit** on the Hub search used here: MiniCPM-V, Molmo, Pixtral, and a generic “llava nsfw” query. JoyCaption is the LLaVA-format model that did match. Extra large names showed up in search (Qwen3.8-27B abliterated, DeepSeek vision uncensored) and were not given their own records; the opened 27B and 32B cards already cover that size class.

**Pages that returned 401,** so this note does not invent their missing fields: `thesby/Qwen2.5-VL-7B-NSFW-Caption-V3`, `thesby/Qwen3-VL-8B-NSFW-Caption-V4.5`, `huihui-ai/Huihui-InternVL3-8B-abliterated`, `huihui-ai/Qwen2.5-VL-32B-Instruct-abliterated`. Raw README 401 with the HTML card still read: both prithiv Caption-it pages (Qwen3-VL-8B and Qwen2.5-VL-7B).

## Verdict

Keep **NSFWVision Qwen3-VL-8B v3** (`vlm-nsfw`) as the LoRA first-pass model on this 4070. It is already installed, the Q4/Q5 GGUF plus mmproj fits, and it is the one whose card describes a vision-tower fine-tune on top of the same abliterated Qwen3-VL-8B the stack already runs. Instruct-abliterated v2 stays the general describer. Caption-it stays the long prose captioner. The text huihui 8B cannot see the image.

The unloaded model most worth a later trial, if v3 is weak on clothing, pose, or setting, is **thesby’s Qwen2.5-VL-7B NSFW Caption V3** via the bartowski GGUF (Q4 or Q5 plus the 1.26 GB mmproj). It is a purpose-built NSFW captioner and it fits. JoyCaption Beta One is the other trial, for a long uncensored caption, once a build that actually includes the SigLIP tower is confirmed; the author GGUF story is incomplete. GitMylo’s Qwen3.5-9B NSFWVision v4/v5 also fit, and the author already says the v4 set is weak and the v5 run was cut short, so they do not replace v3. Nothing at 27B or 32B is a trial on this card.
