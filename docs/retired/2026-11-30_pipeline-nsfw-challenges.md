# NSFW challenge queue + scoreboards (Wave B)

**Date:** 2026-11-30 (index; tooling archived 2026-11-28)  
**Archive home:** `archive/retired_2026-11-28_pre-krea2/pipeline-nsfw-challenges/`

## Contents

- `queue_nsfw_challenges.py` — PeriodFocus / T1–T4 bare challenge batches (Pony/SDXL ckpts)
- `serve_nsfw_scoreboard.py` + `nsfw_*_scoreboard.html`
- `Start_NSFW_Challenge_Viewer.bat` (retired)

## Prompt packs (still in git)

Tracked ladder JSON under [`.70_NSFW_Pipeline/tests/Challenges/`](../.70_NSFW_Pipeline/tests/Challenges/) — policy in `TIER_LADDER.md`; **not** wired to live hosts.

## Replacements

Human review: Atlas Viewer (`:8000`). Batch queue: `run_focus_matrix.py` + matrix cookbooks in `.75_Manual_Analysis/matrices/`.