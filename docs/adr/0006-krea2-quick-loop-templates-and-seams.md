# ADR 0006: Krea-2 quick-loop templates and interjection seams

- **Status:** Accepted
- **Implementation:** Done (`ComfyUI-Art/user/default/workflows/Studio/Templates/`, `scripts/audit_workflows.py`, `docs/WORKFLOW_LIBRARY.md`)
- **Verified by:** `python scripts/audit_workflows.py --templates`, `pytest scripts/hub_tests/test_audit_workflows.py`, `pytest scripts/comfyui/tests/test_art_live_smoke.py`, `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-21
- **Decision owners:** User (auto-accept recommended) + Agent
- **Supersedes:** None

## Context

Full StudioShoot graphs (`Studio/StudioShoot/`) bundle base generation, refinement, and XY
sweeps together. When iterating rapidly on a live Krea-2 graph, operators need small,
copy-pasteable **loop templates** that can be dropped onto an existing **interjection seam**
(`MODEL`, `LATENT`, or `IMAGE`) without cloning or rewiring an entire multi-pass workflow.

Without a dedicated lane and audit scope:
- Putting plug-in snippets inside `Studio/StudioShoot/` blurs the golden-path shoot list.
- Putting placeholder `LoadImage` nodes inside snippets causes `audit_workflows.py` to report
  spurious `BROKEN` verdicts.
- Missing conventions force each snippet to guess where to attach `IN:` and `OUT:` wires.

Vocabulary for **interjection seam** and **loop template** lives in
[`docs/comfyui/GLOSSARY.md`](../comfyui/GLOSSARY.md).

## Decision

1. **Template library path** — Store Krea-2 quick-loop templates under
   `ComfyUI-Art/user/default/workflows/Studio/Templates/` using the naming pattern
   `Template_Krea2_L{n}_{Capability}.json`.

2. **Standard 7-loop starter set (Krea-2 only)**
   - `L1_Pause_Compare_Gate`: `IMAGE` → `IMAGE` (`PixaromaPauseImage` + `PixaromaCompare`).
   - `L2_Img2Img_Refine_Loop`: `IMAGE` → `IMAGE` (`PixaromaPauseImage` → `VAEEncode` → `KSampler` denoise `0.45` → `VAEDecode` → `PixaromaCompare`).
   - `L3_Prompt_Sweep_XY`: `STRING` / `IMAGE` (`PixaromaPromptEach` + `PixaromaSeed` + `PixaromaXYPlot`).
   - `L4_NStep_Loop_Wrapper`: generic `PixaromaLoopStart` → pass slot → `PixaromaLoopEnd`.
   - `L5_Inpaint_Crop_Stitch`: `IMAGE` + `MASK` → `IMAGE` (`PixaromaInpaintCrop` → `VAEEncode` → `KSampler` → `VAEDecode` → `PixaromaInpaintStitch`).
   - `L6_LoRA_BlockLab_Tuner`: `MODEL` → `MODEL` (`Krea2LoRABlockLab` with zone sliders `z1`–`z5`).
   - `L7_RefEdit_Handoff`: `IMAGE` → `MODEL` (`PixaromaPauseImage` → `Krea2EditModelPatch` on `krea2EditSNOFSMerge_v16-int8_convrot`).

3. **No placeholder `LoadImage` gates** — Templates never embed missing demo filenames.
   Outer seam inputs stay unlinked and are labeled in node titles (`IN: IMAGE`, `OUT: IMAGE`,
   `IN: MODEL`, `OUT: MODEL`) plus a `MarkdownNote` guide explaining how to splice the group.
   All instruction `MarkdownNote` nodes use the saved Pixaroma NodeColors favorite #2
   (`color: "#0a2d33"`, `bgcolor: "#146876"`). Global Golden Node CSS tokens and fast floating
   hover popouts (`120ms` delay) load automatically via `Chromatic_Nodes/web/js/golden_node_theme.js`
   so upstream custom-node updates never wipe the styling. Full StudioShoot graphs follow the
   canonical 5-zone cockpit layout recorded in [`docs/WORKFLOW_LIBRARY.md`](../WORKFLOW_LIBRARY.md)
   (`01 · Input & LoRA Stack`, `02 · Prompts`, `03 · Review & Previews`, `04 · Finalizer & Gates`,
   `05 · Backend Plumbing`).

4. **Audit separation** — `Studio/Templates/` stays **outside** `PRODUCTION_LANE_PREFIXES`
   in `scripts/audit_workflows.py` and is audited via `--templates`. Because `audit_graph`
   checks node classes, combos, and on-disk weights rather than dangling sockets, clean
   templates audit `OK` with zero warnings.

5. **Out of scope** — MOSS-Image templates, CI enforcement on `ComfyUI-Art/` (git-ignored),
   and bust-gravity measurement math (`docs/adr/0002`–`0004`).

## Grilling decisions (auto-accepted)

- **Decision owners:** User (auto-accept recommended) + Agent
- **Q1 — Build all 7 templates or just 3?** All 7. *Rationale:* generator script + live `:8188` `/object_info` audit takes seconds and gives one complete seam map (`L1`–`L7`). *Rejected:* only L1/L5/L6 leaving L2/L3/L4/L7 undocumented.
- **Q2 — Where should templates live?** `Studio/Templates/` (under Studio in sidebar, excluded from `--production`). *Rationale:* easy copy-paste access without polluting the StudioShoot golden path. *Rejected:* mixing into `Studio/StudioShoot/` or hiding in `Reference/`.
- **Q3 — How to avoid `BROKEN` verdicts on open seam inputs?** Omit placeholder `LoadImage` nodes; rely on titled sockets + `MarkdownNote`. *Rationale:* templates are copy-in fragments, not standalone shoots. *Rejected:* bundling dummy images in `ComfyUI-Art/input/`.
- **Q4 — Live smoke test queue assertion?** Check queue fields are valid non-negative ints instead of asserting idle `== 0`. *Rationale:* Art is healthy while rendering; idle-only asserts cause false reds. *Rejected:* hardcoding `== 0`.

## Consequences

- Operators can copy any single `L{n}` group directly onto an active Krea-2 graph seam.
- `python scripts/audit_workflows.py --templates` confirms all template classes and weights
  still exist on live `:8188`.
- `ComfyUI-Art/` is git-ignored; this ADR, `GLOSSARY.md`, `WORKFLOW_LIBRARY.md`, and
  `audit_workflows.py` are the tracked governance layer.

## Validation

```text
python scripts/audit_workflows.py --templates
pytest scripts/hub_tests/test_audit_workflows.py -q
pytest scripts/comfyui/tests/test_art_live_smoke.py -q
python scripts/audit_adrs.py --strict
```
