# NSFW pipeline challenges (historical)

Pre-Krea prompt corpora only. Queue + scoreboards archived 2026-11-28 — [`docs/retired/2026-11-30_pipeline-nsfw-challenges.md`](../../../docs/retired/2026-11-30_pipeline-nsfw-challenges.md).

Technical + tier ladders for retired Pony/SDXL/IL checkpoints.

| Pack | Tier / levels | File |
|---|---|---|
| C01–C08 technical | T1 | `PROMPTS.json` |
| PeriodFocus eras | T1 | `PROMPTS_PeriodFocus.json` |
| Act ladder L4–L5 | T2 | `PROMPTS_T2.json` |
| Multi-partner L6–L7 | T3 | `PROMPTS_T3.json` |
| Extreme L8 (opt-in) | T4 | `PROMPTS_T4.json` |

**Policy:** [`TIER_LADDER.md`](TIER_LADDER.md) — T1–T4 / L1–L8 map, bare→LoRA protocol, top-6 ckpts.  
**Ckpt fit:** [`../../library/checkpoint_tier_fit.json`](../../library/checkpoint_tier_fit.json)

## Run (historical — scripts archived 2026-11-28)

```powershell
# See archive/retired_2026-11-28_pre-krea2/pipeline-nsfw-challenges/queue_nsfw_challenges.py
```

VLM score: archived `pipeline-scripts-manifests/vlm_score_nsfw.py` (hist — do not trust alone).  
Queue + viewer (pre-Krea): archived under `archive/retired_2026-11-28_pre-krea2/pipeline-nsfw-challenges/`.
