# Clothed character prompt benchmark

Date: 2026-10-03. Status: proposed protocol; no images generated or scored.
Scope: non-explicit adult portraits and clothed body proportions, visible appearance, and prompt construction. This note does not optimize sexualized anatomy or explicit generation. Existing queues, scores, profiles, and model routes remain untouched.

## Historical evidence recovered

- `../../../../.000_AI_Studio_Lib/media/archive/pipeline_migration_2026-10-13/.01_OUT/ethnicity_sweep/REVIEW_NOTES.md`: April-era profile/scene review. Its process note says representative sampling, approximately one image per scene per character, rather than full review of 294 images. Historical conclusions need replication.
- `../../../../.000_AI/.70_NSFW_Pipeline/scripts/ethnicity_sweep.py`: 15 bundled character profiles; appearance, ancestry labels, body descriptors, and negative exclusions vary together. Current script comments describe checkpoint and LoRA changes. Its present settings cannot establish settings used for every archived image; use saved workflow JSON and PNG metadata.
- `../../../../.000_AI/.70_NSFW_Pipeline/scripts/queue_matrix_v2.py`: 18-run checkpoint x LoRA-stack x prompt matrix with one fixed seed.
- `../../../../.000_AI/.70_NSFW_Pipeline/scripts/queue_matrix_v3.py`: nine-run tag-isolation diagnostic with one fixed seed and one LoRA. Its original explicit scene is outside this benchmark; only the experimental idea is relevant.
- `../../../../.000_AI_Studio_Lib/media/archive/pipeline_migration_2026-10-13/.01_OUT/realism_probe/comparison_grid_r1.png`: an existing comparison-grid artifact. File located, pixels not inspected; not established as the exact grid the user recalls.
- `../../../../.000_AI/.70_NSFW_Pipeline/FINDINGS_INDEX.md`: historical reviews and low-sample correlations are stale until retested.
- `../../../../.000_AI/.70_NSFW_Pipeline/scripts/nsfw_periodfocus_pony_human_scores.json`: labeled human scores, but `scored_by` is `agent_visual_review`; some entries infer grades from adjacent patterns. Separate actual human judgments, agent judgments, and unscored images.
- `../../../../.000_AI/.70_NSFW_Pipeline/scripts/queue_nsfw_challenges.py`, `enrich_challenge`: adds family-specific prefixes. Record the complete effective prompt, not only the body text.

Conclusion: there is substantial prior matrix work. It supports a starting design, but does not demonstrate a causal relation between word count and declining quality.

## Primary-source research

1. [Stability AI SDXL base model card](https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0): SDXL uses two fixed text encoders, OpenCLIP-ViT/G and CLIP-ViT/L. The base can run standalone. This documents the architecture, not the optimum prompt for every derivative.
2. [OnomaAI Illustrious v1.0 model card](https://huggingface.co/OnomaAIResearch/Illustrious-XL-v1.0): built on SDXL and explicitly supports natural language, Danbooru-style tags, and combinations. Thus "Illustrious only understands tags" is not supported by this source. Version and derivative must be recorded.
3. [OnomaAI Illustrious early-release model card](https://huggingface.co/OnomaAIResearch/Illustrious-xl-early-release-v0): documents Danbooru2023 training, quality tags, and warns about conflicting composition tags. Its settings are version-specific evidence, not settings for the local BSY derivative.
4. [ComfyUI CLIPTextEncode documentation](https://docs.comfy.org/built-in-nodes/ClipTextEncode): explicit `(text:weight)` syntax changes emphasis; plain parentheses apply a default 1.1 weight. Treat weighting as a separate experiment.
5. [Diffusers SDXL API](https://huggingface.co/docs/diffusers/api/pipelines/stable_diffusion/stable_diffusion_xl): positive and negative conditioning are separate inputs; increasing guidance can trade quality for adherence. Freeze CFG during phrase experiments. These API details do not substitute for checking the actual ComfyUI graph.
6. [Original Pony v6 publisher repository](https://huggingface.co/AstraliteHeart/pony-diffusion-v6): README was empty when accessed. Civitai model 257749 and author article 4248 could not be read through the web research tool. The local queue's score-tag prefix is observed implementation, not independently verified universal guidance.

All sources accessed 2026-10-03. No universal winning keywords or checkpoint-specific optimum settings established.

## Proposed experiment order

1. Appearance portraits: isolate skin tone, hair color/texture, and facial shape in separate small experiments.
2. Ancestry-label experiment: compare a chosen label alone, explicit visible descriptors alone, and both. Measure visual adherence and unwanted coupled changes; do not claim ethnicity can be identified objectively from an image.
3. Clothed body proportions: standard full-body view, plain shirt and trousers, neutral standing pose, consistent light/background. Test one proportion at a time; do not use headshots to assess body proportions.
4. Combine only confirmed appearance and body phrases. Check whether either effect weakens when combined.
5. Repeat across exact checkpoints; add LoRAs only in a later isolated stage.

## Positive/negative factorial

Example question: does a positive hair-color cue help, does excluding the competing color help, or does their combination help most?

| Cell | Positive target cue | Negative competing cue |
|---|---|---|
| A | Absent | Absent |
| B | Present | Absent |
| C | Absent | Present |
| D | Present | Present |

Keep all other text identical. An invariant non-explicit scene and any fixed safety exclusions remain present in every cell. "Absent" means absent experimental cue, not necessarily an empty negative prompt.

Use four prespecified seeds per cell: 16 independent renders per checkpoint, 48 across three checkpoints. Seeds 42042, 17001, 27001, 37001 are proposed screening seeds, not gold seeds. Rows = A-D; columns = seeds. Create the contact sheet from separate renders; do not ask the generator to draw a comparison chart. Keep full-resolution originals.

Compare B-A and D-C for the positive contribution; C-A and D-B for the negative contribution. If these differ substantially, report an interaction instead of claiming one side is universally more important. Four seeds are screening evidence, not statistical proof.

Use identical seeds/settings within each checkpoint. Across checkpoints, matching seed numbers help organization but do not guarantee the same subject or composition. Report each checkpoint's change from its own baseline.

After a cue passes screening, validate on eight fresh prespecified seeds (e.g. 51001-51008) and another neutral composition. Only then test a modest weight series (unweighted, 1.1, 1.2) as a distinct experiment. Do not change negative cues or CFG during that series.

## Prompt-style and family comparisons

Treat architecture, checkpoint fine-tune, prefix, and wording as separate variables. The experiment records three local lineages as SDXL-derived checkpoint groups; names alone do not certify compatibility or behavior.

Stage 1: freeze a documented per-checkpoint operating configuration and prefix; screen semantic cues.
Stage 2: compare semantically equivalent concise English, tags, and a hybrid. Freeze the selected semantic content and negatives.
Stage 3: separately ablate the quality prefix. In the local queue, Pony receives score tags, SDXL receives a RAW-photo prefix, and Illustrious receives quality tags. None is a measured necessity yet.

A one-checkpoint result is a checkpoint result. Replicate on a second checkpoint per lineage before calling it a family tendency. Avoid making all checkpoints use an identical CFG if their documented operating ranges differ; record the per-checkpoint configuration and keep it fixed within comparisons.

## Scoring and evidence

Define target/reference before rendering. Blind variant names for preference review.

- Target adherence: absent / partial / clear. Record whether the visible requested feature appears, not whether the model correctly inferred ancestry.
- Unwanted drift: hair, skin tone, apparent age, face shape, clothing, pose, framing, body proportions.
- Technical quality: artifacts and visibility of the region being measured.
- Preference: baseline win / tie / variant win, separately from adherence.
- Missing, unreadable, or occluded evidence: unscored/not assessable; never infer from adjacent images.

Record scores for every image, including failures. Report success counts and side-effect counts with denominators. A candidate becomes provisional only if it helps across seeds without unacceptable drift; becomes confirmed only after held-out replication and user review. Thresholds depend on the user's tolerance and must be declared before scoring.

Each run record needs experiment ID, exact checkpoint filename/version/hash, complete positive/negative text, prefix, seed, size, sampler/scheduler/steps/CFG, CLIP configuration, VAE, LoRA list/weights, workflow/runtime version, image path/hash, variant ID, reviewer identity, and scores. Extract conditioning from KSampler connections; selecting the longest text node can accidentally choose a negative prompt (`../../../../.000_AI/.70_NSFW_Pipeline/scripts/analyze_prompts.py` currently does that).

Keep confirmed non-explicit results in a separate benchmark findings store; do not overwrite legacy explicit findings or mark existing libraries fresh without executing their verification protocol.

## Civitai research intake

For each exact checkpoint/version, capture the creator's model card URL, version ID, base lineage, recommended configuration, triggers, and a reproducible non-explicit example. Mark creator claims separately from our measured findings. Community gallery examples without full generation metadata supply hypotheses, not controlled evidence. Retry direct Civitai access in a later research pass; current access failure prevents confirmation of its recommendations.

## Current result

Research/protocol note saved. No winner selected, no generator modified, no queue submitted, and no images reviewed in this pass. Historical artifacts are located but the exact recalled body-shape grid is not identified. Repository has pre-existing unrelated changes and no configured Git remote; this note is local.

## Tool shortlist: GitHub, Reddit, and official ComfyUI research

Checked 2026-10-03. Features below are documented by their repositories; compatibility and behavior have not been tested in this installation. Scope remains the non-explicit benchmark above.

| Need | Candidate | Documented fit | Recommendation |
|---|---|---|---|
| Controlled sweeps and labeled grids | [OutputLists Combiner](https://github.com/geroldmeisinger/ComfyUI-outputlists-combiner) | Lists from JSON/CSV/text/number ranges; combinations; checkpoint iteration; XYZ grids; examples for baking iteration values into individual workflows | First candidate for prompt-variant x seed grids while keeping the current sampler graph |
| Human ratings and searchable output evidence | [Image Browser by laurigates](https://github.com/laurigates/comfyui-image-browser) | Star ratings persisted as XMP or sidecars, metadata inspection, and image keyword tags | Candidate for curation; multidimensional adherence still belongs in experiment records, not a single star |
| Model-family metadata, triggers, recipes | [LoRA Manager](https://github.com/willmiao/ComfyUI-Lora-Manager) | Base-model metadata, trigger words, notes, model organization, recipes | Already present locally as version 1.2.4; reuse before adding another catalog. Presence does not establish that it loads successfully |
| Convenient fixed/reused seeds | [rgthree-comfy Seed](https://github.com/rgthree/rgthree-comfy#seed) | Fixed/random/reuse-last seed controls and seed stored in metadata | Optional convenience; does not certify a seed as golden |
| Exploring variations around a seed | [Inspire Pack](https://github.com/ltdrdata/ComfyUI-Inspire-Pack) | Seed Explorer and regional seed variation | Later exploration option; varying noise blends is distinct from a controlled integer-seed screening experiment |
| Automated preference ranking | [ImageReward](https://github.com/zai-org/ImageReward), [PickScore](https://github.com/yuvalkirstain/PickScore) | Learned human-preference scoring/ranking; [ImageReward ComfyUI wrapper](https://github.com/shadowcz007/comfyui-Image-reward) exists | Optional shortlist aid after checking agreement with our own labels; not a validator of a specific visible trait |

Alternative sweep pack: [Efficiency Nodes](https://github.com/jags111/efficiency-nodes-comfyui) documents XY plotting. Evaluate only if the preferred list/grid workflow is unsuitable; adding multiple sweep frameworks is unnecessary for the first benchmark.

Reddit discovery sources: [XY-node discussion](https://www.reddit.com/r/comfyui/comments/1n0q049/whats_the_best_xy_plot_nodes_for_comfyui/), [OutputLists author's XYZ-grid announcement](https://www.reddit.com/r/comfyui/comments/1pnb9g1/its_over_i_solved_xyzgridplots_in_comfyui/), and [tracking checkpoint/LoRA trigger words](https://www.reddit.com/r/comfyui/comments/1ppod9s/for_checkpoints_and_loras_how_do_you_keep_track/). These helped discover candidates; feature claims above come from the owning repositories rather than comments.

Official resources: [ComfyUI installation guidance](https://support.comfy.org/articles/9321608144-installing-custom-nodes) recommends Custom Nodes Manager for local installations; [Comfy Registry](https://registry.comfy.org/) is the package discovery surface. [Core discussion of batch seeds](https://github.com/Comfy-Org/ComfyUI/discussions/1124) warns that batch images can share initial-seed metadata. Validate each chosen tool's per-image effective values with a two-cell round-trip before relying on records.

Proposed minimal combination: existing LoRA Manager + one grid tool + one rating browser + the experiment manifest. A manifest must bind the rendered image to complete effective positive/negative prompts and settings; using a grid does not automatically guarantee accurate per-image metadata.

Define a golden record as a reproducible accepted image plus its checkpoint hash, seed, full workflow, prompt variant, model/LoRA versions, configuration, rubric, and human verdict. Keep both accepted examples and held-out validation seeds. Seed selection is scoped to the tested setup; no reviewed source establishes universal golden seeds across families.

Keyword taxonomy for the manifest: subject, visible appearance, clothed body proportions, composition, lighting, style, checkpoint quality-prefix, LoRA trigger, and negative exclusion. Store creator recommendations separately from measured findings. Rank within an exact checkpoint first; a family-level claim requires replication on multiple checkpoints in that family. Tags/autocomplete are vocabulary aids, not evidence that a term works.

Initial acceptance test for a future tool trial: run two harmless portrait variants x two seeds; check all four images match their effective text/settings, re-import and reproduce one accepted image, rate it, restart the viewer, and confirm the rating survives. No installs, restarts, downloads, or rendering were performed during this research pass.
