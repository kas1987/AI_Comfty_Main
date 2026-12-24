# ADR 0045: Confined RLY lab lane — prompt density, secondary triggers, and headroom

- **Status:** Accepted
- **Date:** 2026-12-23
- **Decision owners:** User + Agent
- **Implementation:** Planned (lab manifest committed; production `prompt_alignments.json` and `PLAYBOOK.md` defaults unchanged pending graded A/B)
- **Builds on:** the Veil cast ADR at D:\.135_Veil_RLY\docs\adr\0030-rly-prompt-alignments.md, `docs/adr/0044-rly-author-corpus-embedded-metadata-and-workflow-diff.md`

## Context

Our 2026-12-23 cross-cast analysis (`docs/adr/0044-rly-author-corpus-embedded-metadata-and-workflow-diff.md`, `972` canonical prompts) and Krea-2 Phoenix baseline showed:

1. Switching from concise `28w` captions to long-form `235w` author-style prose jumped Phoenix Laplacian sharpness **`1.28×`–`7.36×`** across 11/12 checkpoints with `12/12` clean faces.
2. Author-verified showcase prompts average **`264–278w`** (`89.8%` camera/lens, `87.6%` shadow, `84.1%` background, `77.4%` DOF/bokeh, `17.5%` `#RRGGBB` hex colors), whereas `0 / 685` mention `"headroom"`, `19.3%` carry partial `"eyes"`-strip artifacts (`hadow`, `"  "`), and `33 / 36` multi-`trainedWords` cards omit secondary descriptors verbatim from the Veil registry at D:\.135_Veil_RLY\cast\registries\prompt_alignments.json `first_run_prompt`.

## Decision

1. Keep all prompt experiments confined to `docs/rly/lab_krea2_author_ab/lab_manifest.json` without editing the Veil registry at D:\.135_Veil_RLY\cast\registries\prompt_alignments.json (ADR `0030`) or live `character.json` cards.
2. Define **3 isolated prompt arms** on the same seed (`104100`), true `strength=0.0` base, and matched checkpoint:
   - `P0_control`: current concise `~30w` `first_run_prompt`.
   - `P1_helpers_headroom`: `P0` + exact secondary `trainedWords` (fixing misses/conflicts in lab overlay only, e.g., `Chloe`, `Paige`, `Roxy`, `Fiona`, `Esme`, `Skye`, `Freya`) + explicit headroom clause.
   - `P2_author_prose_sanitized`: `~200–260w` sanitized natural-language lighting/camera/DOF/fabric prose + `P1` secondary triggers + explicit headroom clause (zero `hadow`, `"  "`, `zidiusArt`, or `"Workflow attached."`). Optional `P2h` sub-arm adds `#RRGGBB` wardrobe/accent hex tokens.
3. Evaluate every arm at **`1024px` normalized** resolution (`lap@1024`, highlight clip `>=250`, ArcFace cosine via `scripts/rly_identity_eval.py`, headroom crop pass, and human eye read).

## Validation

- `docs/rly/lab_krea2_author_ab/lab_manifest.json`
- `python scripts/audit_adrs.py --strict`
- Future GPU lab run requires explicit user go-ahead and `chromatic-router status` idle check.
