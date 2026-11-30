# Semen detector training lane (Wave D)

**Date:** 2026-11-30  
**Retired from:** `.70_NSFW_Pipeline/data/`, `.70_NSFW_Pipeline/detectors/`  
**Archive home:** `archive/retired_2026-11-28_pre-krea2/semen-detector-lab/` (local bytes; git-ignored)

## What moved

- `data/semen_probe/` — frame crops, labels, clip/color probes
- `detectors/semen_visible/` — training images, `head.joblib`, `manifest.jsonl`

## Still live

- VLM tagging: `scripts/still_act.py`, `scripts/group_finish.py`, `scripts/ejaculation_span.py`
- Taxonomy: `.01_Taxonomy/contracts/semen_tags.json`
- Cookbooks: `.75_Manual_Analysis/.../cookbooks/detectors/semen_visible/`

The classical detector head was an experiment; production tagging uses the VLM path above.

## Do not resurrect

Do not point agents at `.70_NSFW_Pipeline/detectors/` or `data/semen_probe/` — paths moved under `semen-detector-lab/`.