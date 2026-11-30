# Ethnicity prompt keywords — community token classes (not “mixed race”)

**Date:** 2026-10-03  
**Trust:** provisional / community — Civitai model cards + wildcards, practitioner guides (dav.one), LoRA trigger docs; Reddit cited where a page exists  
**Sources accessed:** same day (Civitai API downloads of Dragonsage / PsionicRaccoon wildcards; Fooocus `nationality.txt`; Civitai article 6301; HF SDXL / Juggernaut READMEs)  
**Related local:** [`nsfw_ethnicity_prompt_guidance.json`](../../../../archive/retired_2026-11-28_pre-krea2/pipeline-scripts-manifests/nsfw_ethnicity_prompt_guidance.json), [`eth_bare_ultrathin/GRADES.md`](../../../../.000_AI/.75_Manual_Analysis/matrices/eth_bare_ultrathin/GRADES.md), [`2026-10-03-eth-kneel-prompt-strip-ladder.md`](2026-10-03-eth-kneel-prompt-strip-ladder.md), [`2026-10-03-civitai-sdxl-comfyui-field-guide.md`](2026-10-03-civitai-sdxl-comfyui-field-guide.md)

## Question

Which **token classes** actually change perceived ethnicity / nationality on SDXL and photoreal checkpoints, according to community practice — and how should Matrix cards be framed with **clear category labels** (East Euro, Japanese, American Black, East-Pacific / SEA) rather than mix words (`mixed race`, `biracial`)?

## Official gap (say this first)

**Stability does not publish an ethnicity keyword source of truth.** The [SDXL base model card](https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0) documents dual text encoders, resolution buckets, and generic prompt examples (astronaut / lion); it has **no** nationality, ethnicity, or skin-tone vocabulary. Photoreal checkpoint cards (e.g. [Juggernaut XL HF](https://huggingface.co/RunDiffusion/Juggernaut-XL-v9), [CyberRealistic XL](https://civitai.com/models/312530)) discuss samplers, CFG, and “start with little/no negative” — still **no** eth keyword ranking.

Everything below is **community engineering** over caption-learned associations (country demonyms, skin phrases, hair/eyes in training text). Academic side-note: SDXL ethnicity *identity prompts* still show **homogeneous skin-tone variance** within a label ([arXiv:2508.17465](https://arxiv.org/html/2508.17465)) — nationality alone often under-specifies melanin. That matches local ultrathin: `american_black` collapsed without an explicit skin phrase.

## Findings (with citations)

### 1) Nationality / country adjectives are the strongest eth lever

dav.one (practitioner guide, SD1.5 then SDXL) paraphrases community experience after a Reddit nationality list:

> “Prompts specifying a particular nationality have an impact on the overall appearance of the person. They change the shape of their face, alter the skin color, influence the hairstyle and hair color, affect eyes color, affect the clothing, and determine the background of the location where the person is situated.”  
> — [dav.one SD1.5 nationality section](https://dav.one/using-prompts-to-modify-face-and-body-in-stable-diffusion-15/)

SDXL guide same author: nationality examples `Japanese`, `Spanish`, `Somalian`; broad ethnicity words `Asian`, `European`, `African` listed as a coarser class; nationality list “inspired by [this Reddit post](https://www.reddit.com/r/StableDiffusion/)” (file linked from the article).  
— [dav.one SDXL nationality/ethnicity](https://dav.one/using-prompts-to-modify-face-and-body-in-stable-diffusion-xl/)

Fooocus ships a **195-line demonym list** (`Japanese`, `Polish`, `Ukrainian`, `Thai`, `Filipino`, `South Korean`, `Nigerian`, `American`, …) as the stock `__nationality__` wildcard — not mix operators.  
— [Fooocus `wildcards/nationality.txt`](https://raw.githubusercontent.com/lllyasviel/Fooocus/main/wildcards/nationality.txt)

### 2) Community wildcards encode **named groups**, then optional skin/eyes

| Pack | Eth mechanism | Primary URL |
|---|---|---|
| **Dragonsage** | `__ethnic__` ≈ 366 ethnonyms (Fooocus nationality + China/India/Russia/Pacific expansion); separate `__melanin__` for Afro skin **without** eth label | [civitai.com/models/372973](https://civitai.com/models/372973) |
| **PsionicRaccoon** | `__RandomEth__` (106 named groups) + `__RandomSkin__` (porcelain…ebony) as **separate** draws | [civitai.com/models/232027](https://civitai.com/models/232027) |
| **C0rn_Fl4k3s basemodel** | `__cof-basemodel/ethnicity__` = **nationality + skin tone + eye color** in one call; also exposed as separate nationality / skin-tone wildcards | [civitai.com/models/581569](https://civitai.com/models/581569), [article 6301](https://civitai.com/articles/6301) |
| **Nations/Nationalities** | Country / nationality text lists for Dynamic Prompts | [civitai.com/models/292839](https://civitai.com/models/292839) |

Dragonsage card (paraphrase + quote): ethnic wildcard compensates for “predictable Eurocentric” SD defaults; `melanin.txt` added **“to define Afro skin colour without specifying ethnicity. Because of the bias in the Stable Diffusion model, in effect this means that the ethnicity will default to Afro-American.”**  
— [model 372973 description](https://civitai.com/models/372973)

C0rn_Fl4k3s example expansion:  
`young woman, willowy build, medium ginger straight down hair, african, dark skin, black eyes`  
— [model 581569](https://civitai.com/models/581569) / [article 6301](https://civitai.com/articles/6301)

### 3) Skin-tone POS is a separate axis (and often mandatory for dark skin)

- PsionicRaccoon keeps skin as its own wildcard (`Very Light Skin` … `Ebony Skin`, `Porcelain`, `Olive`, `Bronze`, `Mahogany`, …).
- Dragonsage `melanin.txt` uses weighted skin phrases, e.g. `(very dark skinned:1.4)`, `(dark ebony skinned:1.4)`, `(medium skinned:1.4)` — **no** nationality on those lines.
- Ethnicity Helper IL (Shrekman): “Some IL styles are near incapable of generating dark skinned characters that look like actual black person” — ships triggers `dark-skinned female`, `african female`, `black woman` / `latina` helpers.  
  — [civitai.com/models/1076399](https://civitai.com/models/1076399)
- Local **eth_bare_ultrathin**: stripping skin locks → `american_black` overall **9.0 → 4.0**; olive/pale cards softened. Lesson in grades: “Hair+label alone is enough for many EA/blonde slots; dark-skin and olive need an explicit unweighted skin phrase, not a NEG encyclopedia.”  
  — [`eth_bare_ultrathin/GRADES.md`](../../../../.000_AI/.75_Manual_Analysis/matrices/eth_bare_ultrathin/GRADES.md)

### 4) Hair / eyes reinforce; facial feature tags are weaker / stereotype-prone

Nationality LoRA cards (Norwegian / Finnish ethnicity women) document training as **captioned nationality + phenotype distributions** (cheekbones, almond eyes, fair/olive skin ranges, blonde→brown hair, blue→brown eyes) — “soft ethnicity anchor rather than a strict lock.”  
— [Norwegian Ethnicity Women](https://civitai.com/models/2328246), [Finnish Women Ethnicity](https://civitai.com/models/2328237)

Korean helper POS example on-card: `lynkor, asian, korean, (half-closed eyes:0.5)` — national + regional + one feature weight.  
— [Lyn's Korean Ethnicity Helper](https://civitai.com/models/2323304)

### 5) Clothing / scene bleed is real (contaminates eth tests)

dav.one SDXL scenery: unspecified subject inherits scene priors — “A woman in the desert will most likely have tan or dark skin. A woman picking tea will most likely be Asian.”  
— [dav.one SDXL Scenery](https://dav.one/using-prompts-to-modify-face-and-body-in-stable-diffusion-xl/)

SD1.5 nationality: even with clothing specified, country can still pull accessory/color priors (beads, head coverings, flag-associated colors).  
— [dav.one SD1.5](https://dav.one/using-prompts-to-modify-face-and-body-in-stable-diffusion-15/)

Local BSY guidance: studio equipment / glam makeup packages homogenize eth ([`nsfw_ethnicity_prompt_guidance.json`](../../../../archive/retired_2026-11-28_pre-krea2/pipeline-scripts-manifests/nsfw_ethnicity_prompt_guidance.json)).

### 6) Culture LoRAs still use category labels, not mix math

- **better faces cultures**: discrete culture tokens — `japanese`, `african`, `brazilian`, `arab`/`arabian`, `hawaiian`/`havaiian`, `indian`, `nordic`, `russian`, `western`, …  
  — [civitai.com/models/119376](https://civitai.com/models/119376)
- **Ethnic Beauties** series: one nationality per LoRA (`EBxColombian`, `EBxPinay`, Italian, …).  
  — e.g. [Colombian](https://civitai.com/models/1938527), [Pinay](https://civitai.com/models/1755669)

### 7) Negatives for eth: community photoreal SOP ≠ opposite-skin encyclopedia

Juggernaut XL: “**Negative prompts:** start with **none**. Add specific things you don't want as you iterate. Heavy negatives often hurt…”  
— [HF Juggernaut-XL-v9 README](https://huggingface.co/RunDiffusion/Juggernaut-XL-v9)

Local ultrathin: opposite NEG piles hurt nordic (tattoo bleed) and latina_athletic more than they helped; **POS skin phrase > opposite NEG encyclopedia** for dark/olive locks.

**Weakly held (folklore / thin page evidence):** weighting nationality early as `(persian:1.2)` then tiny skin weights for fine-tune — seen in scattered Reddit comments; treat as anecdote unless re-verified on the active checkpoint.

## Ranked token taxonomy (community-reported strength)

| Rank | Token class | Strength | Examples | Notes |
|---|---|---|---|---|
| **1** | **Nationality / country demonym** | Strongest | `japanese woman`, `polish woman`, `thai woman`, `swedish woman`, `nigerian woman`, `colombian woman` | Moves face + default skin/hair/eyes + often clothes/scene |
| **2** | **Regional eth family label** | Strong (coarser) | `eastern european`, `southeast asian`, `latina`, `african american` / `black woman`, `middle eastern`, `scandinavian` | User’s preferred category axis; pair with country when family is broad (SEA, “Asian”) |
| **3** | **Skin-tone phrase (POS)** | Strong for melanin; required for dark/olive | `fair skin`, `pale skin`, `olive skin`, `warm tan skin`, `dark brown skin`, `rich chocolate complexion`, Dragonsage `(dark skinned:1.4)` | Independent axis; do not rely on NEG alone |
| **4** | **Hair + eye locks** | Medium–strong reinforce | `platinum blonde` + `light blue eyes`; `long straight black hair` + `dark brown eyes` | Hair color fights eth priors hard (local blonde→auburn drift) |
| **5** | **Facial feature tags** | Weak–medium | `high cheekbones`, `almond eyes`, `full lips`, `wide nose` | Easy to stereotype; use sparingly after 1–4 |
| **6** | **Clothing / scene / prop bleed** | Contaminant | desert→tan; tea plantation→Asian; glam makeup; studio softbox | Lock scene when grading eth |

## What NOT to rely on

| Avoid as primary lock | Why |
|---|---|
| `mixed race`, `biracial`, `half-X` | Ambiguous CLIP target; local `mixed_bw` stayed unreadable even with caramel skin |
| Bare `Asian` / `European` / `American` alone | Too broad; Fooocus/Dragonsage include them but creators still expand with country lists |
| Bare `southeast asian` without country | Local BSY: drifts East-Asian-adjacent — add `thai` / `filipino` + warm light-brown skin |
| Bare `black woman` without skin phrase | Ultrathin hard-fail (−5 overall) on BSY |
| Opposite-skin NEG encyclopedia | Ultrathin: POS skin > counter-NEG pile; Juggernaut: heavy NEG hurts photoreal |
| Assuming LoRA-free IL/Pony will honor Danbooru-missing tags (`latina`) | Shrekman IL helper exists because the tag “straight up does not exist for danboru” |

## Wildcard token examples (fetched)

### PsionicRaccoon `__RandomEth__` (sample of 106)

`African`, `African American`, `Afro-Caribbean`, `Arab`, `Brazilian`, `Chinese`, `Colombian`, `Filipino`, `Japanese`, `Korean`, `Mexican`, `Nigerian`, `Polish`, `Samoan`, `Thai`, `Ukrainian`, `Vietnamese`, …  
Full pack also separates `__RandomSkin__`.  
Source zip: [model 232027](https://civitai.com/models/232027)

### Dragonsage `__ethnic__` (sample buckets from 366 lines)

- East Euro demonyms: `Polish`, `Ukrainian`, `Russian`, `Czech`, `Slovakian`, `Hungarian`, `Romanian`, `Bulgarian`, `Serbian`, `Croatian`, …
- Japanese: `Japanese`
- SEA / Pacific: `Thai`, `Filipino`, `Vietnamese`, `Indonesian`, `Malaysian`, `Cambodian`, `Laotian`, `Singaporean`, `Samoan`, `Tongan`, `Fijian`, `Polynesian`, `Melanesian`, `Micronesian`, `Native Hawaiian`
- Black / African diaspora: `Afro-American`, `Afro-Caribbean`, `Nigerian`, `Ethiopian`, `Ghanaian`, `Kenyan`, `Jamaican`, `Haitian`, …
- Vague / mix-ish lines present but **not** the design center: `Asian`, `American`, `Biracial`, `Amerasian`, `Eurasian`, `Afro-Asian`

Also: `__melanin__` skin-only lines; author states SD bias → **Afro-American default** when skin is set without eth.  
Source zip: [model 372973](https://civitai.com/models/372973) (inspired by PsionicRaccoon; based on Fooocus nationality)

### Fooocus stock `__nationality__`

Demonyms only (195), including `Japanese`, `South Korean`, `North Korean`, `Polish`, `Ukrainian`, `Thai`, `Filipino`, `Vietnamese`, `Indonesian`, `Samoan`, `Nigerian`, `American`, `Swedish`, …

### C0rn_Fl4k3s pattern

`__cof-basemodel/ethnicity__` → nationality **plus** skin **plus** eyes (bundled). Prefer splitting those when running a controlled eth matrix.

## Practical card template (clear categories)

Align with user framing — **category label + country + one skin + hair/eyes**; no mix words.

| Category key | POS core (thin) |
|---|---|
| East Euro | `eastern european woman, polish woman` (or `ukrainian`) + `fair skin` / `pale skin` + hair/eyes |
| Nordic | `scandinavian woman, swedish woman` + `very fair skin` + platinum/blonde + light eyes |
| Japanese | `japanese woman` (+ optional one `east asian`) + fair/porcelain + straight black hair + dark eyes |
| Korean | `korean woman` (+ optional `east asian`) + fair + straight dark hair |
| American Black | `black woman, african american woman` + **`dark brown skin`** (required) + black hair + dark eyes |
| East-Pacific / SEA | Prefer country: `thai woman` / `filipino woman` / `vietnamese woman` (+ optional `southeast asian`) + warm light-brown / golden tan skin |
| Latina (if needed) | `latina woman, colombian woman` + warm tan/olive + dark wavy hair |
| Middle Eastern | `middle eastern woman` + `arab` or `persian` + olive + dark hair/eyes |

```text
POS subject (thin):
  1girl, {age}, {regional_family} woman, {country} woman,
  {one_unweighted_skin_phrase}, {hair}, {eyes}

NEG (screening):
  short shared quality / clothing ghosts only
  — add at most one opposite-skin or opposite-hair line if drift appears
  — do NOT paste a full ethnicity_sweep neg_char encyclopedia on L0
```

Order for eth grading: **family/country early → skin → hair/eyes**; keep pose/scene/seed fixed ([strip ladder](2026-10-03-eth-kneel-prompt-strip-ladder.md)).

**Drop `mixed_bw` as a biracial prompt.** Replace with a **named compound category** you actually want (e.g. Jamaican, Cape Verdean, Afro-Latina as its own key) or a Character LoRA.

## Local cross-links (already verified)

| Local artifact | Claim that matches community |
|---|---|
| [`nsfw_ethnicity_prompt_guidance.json`](../../../../archive/retired_2026-11-28_pre-krea2/pipeline-scripts-manifests/nsfw_ethnicity_prompt_guidance.json) | Prefer physical locks + national anchors over a single freeform eth word; assemble quality → ethnicity physical → act → camera |
| [`eth_bare_ultrathin`](../../../../.000_AI/.75_Manual_Analysis/matrices/eth_bare_ultrathin/GRADES.md) | **POS skin phrase > opposite NEG**; hair+label enough for many EA/blonde; American Black / olive need skin POS |
| Guidance JSON “always pair opposite NEG” | **Downgrade after ultrathin** — keep as optional escalation, not L0 default |
| BSY SEA note | `southeast asian` alone weak — reinforce country + warm light-brown skin |

## Verify result (2026-10-03)

Matrix: [`D:\.000_AI\.75_Manual_Analysis\matrices/eth_bare_skinlock/GRADES.md`](../../../../.000_AI/.75_Manual_Analysis/matrices/eth_bare_skinlock/GRADES.md) — runs 145–159.

| Claim | Result |
|---|---|
| POS skin phrase load-bearing | **Confirmed** — `american_black` 4.0→9.0; olive Med/ME recover |
| Country demonym > vague regional | **Supported** — thai-first SEA 6.5→8.5; mexican helps latina_curvy |
| Named category > biracial | **Supported** — `jamaican` 8.5 vs prior `mixed_bw` ~6 |
| Opposite NEG not required at L0 | **Supported** for most; nordic stays clean without tan NEG pile |
| Mean overall | baseline 7.9 → ultrathin 7.4 → **skinlock 8.3** |

Still hard: `latina_athletic`, EE brunette under golden hour, japanese fair vs beach tan (scene bleed).
