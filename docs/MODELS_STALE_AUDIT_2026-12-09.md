# Models shelf — stale / duplicate audit (2026-12-09)

Follow-up to the same-day retirements (`MOSS-Image`, SDXL aux weights). Those removed *known* dead
weight; this pass asks the general question: **does anything left in `Models\` have no consumer, exist
twice, or contradict the routing docs?**

Measured 2026-12-09 on the working tree: **274.62 GB / 12,769 files** under `D:\.000_CUI\Models`
(`.venv` and `__pycache__` excluded), of which **355 weight files / 269.29 GB**
(`.safetensors`, `.gguf`, `.pt`, `.pth`, `.onnx`, `.bin`, `.ckpt`).

## Method, and the three traps that make naive answers wrong

| Check | How | Trap it avoids |
|---|---|---|
| Who loads a weight | Parse every live graph under `ComfyUI-Art\user\default\workflows`, collect model filenames from **loader-node** widget values | Note/Markdown widgets and HF URLs contain filenames; a Pixaroma template "referenced" `flux2-vae.safetensors` in a **download link**, not a `VAELoader` |
| Include subgraphs | Traverse `definitions.subgraphs[].nodes`, not just top-level `nodes` | `Chromatic_Krea2_Studio_Showcase.json` loads `Krea2\action\Candid_Laugh.safetensors` from inside a subgraph; ignoring subgraphs reported 27 loaded files instead of 31 |
| Is a "duplicate" real | Group by **volume serial + file index**, not by path/size/hash | `face_analysis\weights\insightface` is a **junction** to `Models\insightface`, and the four Qwen-TTS speech tokenizers are **hardlinks** (`nNumberOfLinks=4`, one inode). Path-based diffing claims 3.32 GB of duplicates; physical identity says **26.7 MB** |

## Result

| Bucket | Files | GB |
|---|---:|---:|
| Loaded by a live loader node | 31 | 47.85 |
| Not loaded by any graph (tools, docs, or inventory) | 324 | 221.44 |

"Not loaded by a graph" is **not** stale. `vision_language` (30.87) is the documented LM Studio /
llama.cpp pair in [`Models/vision_language/VLM_STACK.md`](../Models/vision_language/VLM_STACK.md);
`moss-tts` (16.39), `qwen-tts` (13.27), `llm` (4.68), `kokoro`, `rvc`, `seed-vc` are the voice lane;
`face_analysis`, `insightface`, `sams`, `hyperswap`, `facerestore_models`, `liveportrait`,
`background_removal`, `nudenet`, `facedetection` are the face stack in
[`FACE_STACK.md`](FACE_STACK.md). Deleting on "no graph reference" alone would destroy ~20 GB of
speech and ~31 GB of VLM capability — the same trap as the MOSS-Image retirement.

## F1 — Duplicates: 26.7 MB, not 3.32 GB

| Size | Paths | Verdict |
|---:|---|---|
| 650.7 MB × 4 | `qwen-tts\Qwen3-TTS-12Hz-1.7B-*\speech_tokenizer\model.safetensors` + `qwen-tts\Qwen3-TTS-Tokenizer-12Hz\model.safetensors` | **one file, 4 hardlinks** — nothing to reclaim |
| 528.6 MB, 248.6 MB, 166.3 MB, 137 MB, 16.1 MB | `face_analysis\weights\insightface\*` ↔ `insightface\*` | **junction** — same file IDs; nothing to reclaim |
| 137 MB, 16.1 MB, 4.8 MB, 1.3 MB | `insightface\models\antelopev2\*` ↔ `buffalo_l\*` | genuinely distinct files with identical bytes (upstream ships the shared SCRFD/ArcFace tensors in both packs) — **keep**, each pack resolves by name |
| 26.7 MB | `seed-vc\campplus_cn_common.bin` vs `seed-vc\checkpoints\models--funasr--campplus\snapshots\…\campplus_cn_common.bin` | the **only** real duplicate: HF snapshot copy is not symlinked |

Nothing else in 355 weight files is byte-identical across shelves.

## F2 — Two loader references with no file on disk (broken graphs)

| Graph | Node | Wants | On disk |
|---|---|---|---|
| `Studio\StudioShoot\Chromatic_Krea2_Studio_Showcase.json` (subgraph) | `Chromatic_LoraPicker` | `Krea2\action\Candid_Laugh.safetensors` | **no `loras\Krea2\action\` shelf exists at all**, and no `*Candid_Laugh*` anywhere under `Models\` |
| `Studio\Chromatic_Studio\06_DualStream_Choreography_Studio.json` | `Chromatic_ActDepthMap` (#9, **mode=0 / active**) | `depth_anything_v2_vitl.pth` | `geometry_estimation\` holds `depth_anything_v2_base.onnx` and `depth_anything_3_mono_large.safetensors` — not the ViT-L `.pth` |

Both nodes are active (not muted/bypassed), so these graphs fail at queue time. Neither appears in
`scripts\artifacts\workflow_audit.json` — see F9.

## F3 — Orphan sidecars and a vestigial lane folder

Six `.metadata.json` files describe weights that are gone (the other 186 sidecars match a weight):

- `diffusion_models\Krea-2\Official\GGUF\krea2_turbo-Q4_0.metadata.json`
- `diffusion_models\Krea-2\Official\GGUF\krea2_turbo_edit-Q4_K_M.metadata.json`
- `diffusion_models\Krea-2\Official\NVFP\krea2_turbo_nvfp4.metadata.json`
- `diffusion_models\Krea-2\NSFW\GGUF\Meta\Lusty_Krea-2_NSFW-Q4_K_M.metadata.json`
- `loras\Krea2\style\realism\Krea2_TextFusion_Refusal_Reduction.metadata.json`
- `_archive\2026-12-09_orphan_vaes\qwen_3_4b.metadata.json`

`diffusion_models\Krea-2\Official\` held **only three JSON files and two empty subfolders** — the
"Official" Krea-2 lane's weights are gone, and [`WORKFLOW_LIBRARY.md`](WORKFLOW_LIBRARY.md) records the
graphs that used them being retargeted to `lustify-v10-krea-turbo-fp8` /
`krea2EditSNOFSMerge_v15-nvfp4`. The folder and the six sidecars were archived on 2026-12-09 (see
§Executed); removal is ~4 KB, but it stops shelf tools listing phantom entries.

## F4 — The routing doc undercounted Krea-2 by three checkpoints

`MODEL_HOSTS.md` claimed "all 7 weights / 71.62 GB"; disk holds **10 / 108.33 GB** (corrected in that
file 2026-12-09). The three it never listed are referenced by **no graph, live or archived**:

| GB | Path |
|---:|---|
| 12.24 | `Krea-2\NSFW\FP8 (native 4070)\Krea2-Ronin-V1-fp8.safetensors` |
| 12.24 | `Krea-2\NSFW\FP8 (native 4070)\krea2_coloss_turbo_nsfw_fp8_scaled.safetensors` |
| 12.24 | `Krea-2\NSFW\FP8 (native 4070)\Krea2-Serendipity-V3-fp8.safetensors` |

Only three UNET targets are actually selected: `gonzaLomoKrea2_v50_fp8` (15 graphs),
`lustify-v10-krea-turbo-fp8` (21), `krea2EditSNOFSMerge_v15-nvfp4` (6).

## F5 — Undocumented text encoders, 19.4 GB unreferenced

No graph loads these, and neither `MODEL_HOSTS.md` nor `TECH_ASSETS.md` mentions them:

| GB | Path |
|---:|---|
| 8.43 | `text_encoders\gemma4_e4b_it_fp8_scaled.safetensors` |
| 6.84 | `text_encoders\qwen3.5_9b_w4a8_gptq.safetensors` |
| 2.62 | `text_encoders\Krea-2\qwen3-vl-4b-heretic_int4.safetensors` |
| 1.11 | `text_encoders\t5gemma_b_b_ul2.safetensors` |

Loaded instead: `qwen3vl_4b_fp8_scaled` (all 63 graphs) and `Krea-2\qwen3-vl-4b-heretic_int8` (one
graph, via subgraph). `gemma4_e4b` + `t5gemma_b_b_ul2` form a matched Gemma-family pair;
`qwen3.5_9b_w4a8_gptq` looks like a 4B→9B text-encoder trial for the Krea-2 lane.

## F6 — `minimax-music3` has weights and docs but no graph

`REPO_STATUS.md` and `MODEL_HOSTS.md` list the music lane as live with 1 workflow. **No JSON anywhere
in the repo contains the string `minimax`** — no workflow, no script. On disk: 11.10 GB
(dit 2.33 + text encoder 8.57 + `dav` VAE 0.20). `REPO_STATUS.md` recorded 2.33 GB because it counted
only the diffusion file.

## F7 — Declared seats that no graph currently selects (keep or retire, user's call)

| GB | Weight | Why it is not yet stale |
|---:|---|---|
| 12.24 | `Krea2-SAT-DirtyUncut-fp8` | listed in `MODEL_HOSTS.md` as a VRAM-headroom seat |
| 12.57 | `INT\CyberRealistic_Krea2_V4.0_int8_convrot` | same |
| 7.75 | `NVFP\FinePorn_V7_NVFP4` | same |
| 7.74 | `GGUF\lustifyNSFWCheckpoint_v10Krea2_3002352.gguf` | listed as a seat, but nothing selects it — and [`WORKFLOW_LIBRARY.md`](WORKFLOW_LIBRARY.md) records it as **Civitai 573152 / version 3112728, the same version as the `lustify-v10-krea-turbo-fp8` that 21 graphs load**, with `Bench\Krea2_Extras\Krea2_Turbo_T2I_GGUF.json` (a graph *named* GGUF) also pointing at the fp8. This is the same weights at a second quantisation |
| 0.31 | `_archive\2026-12-09_orphan_vaes\flux2-vae.safetensors` | VAEs moved out of `vae\`; nothing loads it |

## F8 — Not stale, recorded so nobody re-audits it as dead

`vision_language` (5 GGUF families + mmproj, 30.87 GB), `llm` (4.68), `moss-tts` + `moss` (18.08),
`qwen-tts` (13.27), `kokoro`/`rvc`/`seed-vc` (1.76), face stack (~9.6), and the Krea-2 LoRA shelf
(149 unloaded weights, 32.4 GB — LoRA Manager discovery is dynamic; `loras.json` catalogues 182).
The 89 zero-byte files (excluding `.venv`) are `py.typed` / `.gitkeep` / empty test fixtures inside the
clones under `face_analysis\repos\`, ComfyUI's stock `upscale_models\put_esrgan_and_other_upscale_models_here`
placeholder, and two 0-byte SQLite `-wal` files — normal, not junk.

## F9 — Why `audit_workflows.py` missed F2

`scripts\audit_workflows.py` reported `BROKEN 13` = *missing input plates only*. It does not
(a) recurse into `definitions.subgraphs[].nodes`, and (b) assert that the weight named in a loader
widget exists on a mapped shelf. Both F2 cases pass it. The 13 plate verdicts are unchanged and still
correct.

## F10 — 17.6 GB of regenerable `.venv`s live inside `Models\`

| MB | Path |
|---:|---|
| 5,134 | `4D-Humans\.venv\` |
| 4,976 | `seed-vc\.venv\` |
| 3,758 | `moss-tts\.venv\` |
| 2,917 | `face_analysis\.venv\` |
| 860 | `speaker_diarization\.venv\` |

Pip environments, reproducible from the checkouts beside them. They do not belong under a weights
shelf: they are **another 17.6 GB that the weight-tree figures above exclude**, so the true `Models\`
total is ~292 GB (matching `MODEL_INDEX.json`'s 293.03 GB) against the 274.62 GB measured here — and
they are the class of directory a weight-oriented sweep deletes by accident, or keeps forever thinking
it is load-bearing. Same category: `face_analysis\repos\` (8,126 files, 1.17 GB of clone sources) and
`example_images\` (1,885 files, 0.53 GB of ComfyUI's stock sample set). `_downloads\`, `_incoming\`,
`schemas\`, `model_records\`, and `.cache\` are empty.

## Executed 2026-12-09 — zero-risk slice only

Approved scope: orphan sidecars, the one real duplicate, and the already-orphaned Flux2 VAE. Undo path:
`Models\_archive\2026-12-09_stale_audit\MANIFEST.md` (SHA256 per file; `Models\` is git-ignored, so the
manifest is the only on-disk undo).

| Action | Items | Bytes |
|---|---|---:|
| Moved to `Models\_archive\2026-12-09_stale_audit\` | 6 orphan `.metadata.json` + the flux2-vae sidecar + `seed-vc\campplus_cn_common.bin` | 28,087,195 |
| Deleted after hashing | `_archive\2026-12-09_orphan_vaes\flux2-vae.safetensors` (sha256 `868FE7B3…CE8F3`) | 336,211,292 |
| Emptied and removed | `Models\_archive\2026-12-09_orphan_vaes\`, `Models\diffusion_models\Krea-2\Official\` | — |

**Reclaimed: 320.6 MiB.** Duplicate proof: the moved `campplus_cn_common.bin` and the surviving
`seed-vc\checkpoints\models--funasr--campplus\snapshots\e4b6ede7…\campplus_cn_common.bin` both hash
`3388CF5F…D5ADA8`, and `Models\seed-vc\hf_utils.py` loads the snapshot through `hf_hub_download`.

Post-move checks: 0 orphan sidecars outside `_archive\`; Krea-2 still 10 weights / 108.34 GiB; no graph,
script, or doc referenced any moved or deleted file.

**Not executed** — still open, F4–F7 and F10: the 3 undeclared FP8 checkpoints (36.7 GB), the 4
documented seats (40.3 GB), `minimax-music3` (11.10 GB), the undocumented TEs (19.4 GB), the five
`.venv`s (17.6 GB), and the two broken loader refs in F2.

## Decisions this audit needs

1. Delete the 3 undeclared FP8 checkpoints (F4, 36.7 GB)? Largest item that **no graph, no doc and no
   playbook** mentions.
2. Retire the 4 documented-but-unselected seats (F7, 40.3 GB), or keep as A/B inventory?
3. `minimax-music3` (F6, 11.10 GB): write the missing graph, or retire the lane and fix the docs?
4. Undocumented TEs (F5, 19.4 GB): keep the Gemma pair + `qwen3.5_9b` for a planned trial, or remove?
5. Fix F2 in the graphs (create the `Krea2\action\` shelf or repoint `Chromatic_ActDepthMap`), and
   extend `audit_workflows.py` with the F9 checks?
6. Move the five `.venv`s (F10) — and optionally `face_analysis\repos\` — out of `Models\` to the tool
   checkout that owns them, or keep them with a documented exclusion?


