# NSFW pipeline challenges

Technical + tier ladders for buried `.70_NSFW_Pipeline` checkpoints.

| Pack | Tier / levels | File |
|---|---|---|
| C01–C08 technical | T1 | `PROMPTS.json` |
| PeriodFocus eras | T1 | `PROMPTS_PeriodFocus.json` |
| Act ladder L4–L5 | T2 | `PROMPTS_T2.json` |
| Multi-partner L6–L7 | T3 | `PROMPTS_T3.json` |
| Extreme L8 (opt-in) | T4 | `PROMPTS_T4.json` |

**Policy:** [`TIER_LADDER.md`](TIER_LADDER.md) — T1–T4 / L1–L8 map, bare→LoRA protocol, top-6 ckpts.  
**Ckpt fit:** [`../../library/checkpoint_tier_fit.json`](../../library/checkpoint_tier_fit.json)

## Run

```powershell
cd D:\.000_AI\.70_NSFW_Pipeline\scripts
python queue_nsfw_challenges.py --prompts ../tests/Challenges/PROMPTS_T2.json --batch T2_Bare `
  --ckpt pony_ultra --ckpt pony_v23 --ckpt biglove --ckpt realism_bsy_il --ckpt ultra_bsy --ckpt mop
```

VLM score: `vlm_score_nsfw.py` (do not trust alone — human-grade).  
Viewer: `serve_nsfw_scoreboard.py`
