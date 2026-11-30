# Purged: `Models/_archive/` (superseded weights)

**Date:** 2026-11-30  
**Freed:** ~50 GB (encoder quarantine + retired LoRAs)

## Policy at delete time

Live lanes documented in `Models/_archive/2026-11-26_encoders/README.md` (on disk until purge):

- Krea text: `qwen3vl_4b_fp8_scaled`, `Krea-2\qwen3-vl-4b-heretic_*`
- VLM: Q5 GGUF under `Models/vision_language/`
- Retired LoRAs were already off the loader path per `Models/loras/Krea2/PLAYBOOK.md`

## Provenance

Byte-level move record: [`2026-11-30_models-archive-encoders-MANIFEST.json`](2026-11-30_models-archive-encoders-MANIFEST.json)

**Not recoverable from disk** after this purge; re-download only if a weight is needed again.