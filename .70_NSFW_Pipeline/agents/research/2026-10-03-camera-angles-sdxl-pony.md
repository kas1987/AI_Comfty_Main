# Camera angles & unique perspectives (SDXL / Pony) — 2026-10-03

**Question:** Can we get almost every kind of camera angle — very close, low/angled-from-below, etc. — for Matrix Seeding body/eth boards?

**Short answer:** **Yes for a useful coverage set; no for perfect “every cinema angle on demand.”** Prompt-only control is strong enough for a calibration board if we treat **angle × framing × lens** as separate axes and prune conflicts. For millimeter-accurate pitch/roll, need ControlNet (e.g. PreciseCam) — out of scope for the first board.

## Sources

| Source | Takeaway |
|---|---|
| [DIFF ALICE — ComfyUI SDXL camera angles](https://diffusedalice.com/articles/comfyui-sdxl-camera-angles) | Booru-style: `from above/below/behind/side`, `straight-on`, `dutch angle`, `pov`. Clean conflicts (e.g. `from behind` ≠ `looking at viewer` unless looking-back). |
| [WhatLab — Pony prompting guide](https://whatlab.ai/guides/pony-prompting-guide) | Pony: angle tags + framing (`close-up`, `upper body`, `cowboy shot`, `full body`). |
| [Moescape — Danbooru pose & camera tags](https://moescape.ai/posts/danbooru-pose-and-camera-tags) | Vertical: `from_below`, `low_angle`, `worm's-eye_view`; distance: `close-up`, `extreme_close-up`, `medium_shot`; depth: `foreshortening`, `wide_angle_lens`. |
| [Edmond Yip — SDXL lens perspective](https://edmondyip.substack.com/p/mastering-sdxl-prompts-1-advanced) | Shot size + angle with weights; `worm_eye_view` can glitch faces; prefer milder `from below` / `low view`. |
| [Runway — camera angles in AI](https://runway.com/resources/ai-camera-angle-shot-type-tips) | Angle ≠ shot type — combine (“low-angle medium close-up”); put camera early; don’t contradict. |
| [PreciseCam (CVPR 2025)](https://github.com/edurnebernal/PreciseCam) | Prompt-only SDXL is limited vs ControlNet roll/pitch/vFOV; use later if prompt board saturates. |
| JP note (18-pattern prune test) | **Prune conflicting tags** — e.g. `from above` + `blue sky` kills overhead; close-up + full outfit tags pulls camera back. |

## What’s possible (prompt-only)

| Goal | Reliable tags / phrases | Notes |
|---|---|---|
| Eye-level full body | `full body`, `straight-on`, 50mm | Our current default (overused) |
| Three-quarter | `three-quarter view`, `from side` light | Already in body_calib / hang boards |
| Low angle / from below | `from below`, `low angle` (+ optional mild weight) | Best “hero / hang read” for breasts; avoid `worm's eye` first pass |
| High angle / from above | `from above`, `high angle` | Prune sky/clouds unless rooftop/reflective |
| Close / very close | `close-up`, `upper body`, `face focus`, `extreme close-up` | **Must drop** `full body` and most lower-body act tokens |
| Cowboy / waist-up | `cowboy shot`, `medium shot`, `waist up` | Good body read without full legs |
| Profile / behind | `from side`, `profile`, `from behind`, `looking back` | Behind: drop straight `looking at viewer` |
| Dutch / dynamic | `dutch angle`, `dynamic angle` | Stylized; grade separately |
| POV | `pov`, `point of view` | Often adds viewer hands/body; NSFW-sensitive |
| Lens flavor | `35mm`, `24mm wide angle`, `85mm portrait`, `fisheye` | Soft effect; secondary to angle+framing |

## Hard limits

1. Models bias **eye-level, subject-centered** — rare angles need clear tags + conflict pruning, not one magic word.
2. **One angle + one framing** per prompt; stacking `from below` + `from above` + `wide` + `close-up` collapses.
3. Pose/act tokens that imply a different camera win the fight (full-body kneel kills extreme close-up).
4. “Almost every Hollywood angle” → need ControlNet/IPAdapter/ref or PreciseCam; not first matrix.
5. CRP/Pony: prefer **Danbooru tags**; Ultra/SDXL: cinematic phrases + mild weights both OK — don’t mix contradictory dialects in one line.

## Fit to our stack

Today’s matrices (`body_calib`, `ee_pose_bg_seeds`) almost always: **`50mm` + full body + eye-level**. That under-samples the angle space after body lock.

Recommended next matrix (after body size/pose lock): **`camera_angle_board`**

- Lock: L0b size (`very large` + `huge` + `heavy`), one dense eth, one hang-friendly pose (lean or kneel), ultra_bsy + crp_v17, 2–3 seeds.
- Axis A — framing: `full body` · `cowboy shot` · `upper body` · `close-up`
- Axis B — angle: `straight-on` · `from below` · `from above` · `three-quarter` · `dutch angle` (small)
- Compose: put **angle + framing in `camera` (and echo key tags in act)**; strip act body-coverage that fights framing.
- Grade: `angle_ok`, `framing_ok`, `body_size_hold`, `anatomy`, `overall`.

Practice SoT: [`D:\.000_AI\.75_Manual_Analysis\cookbooks/body/CAMERA.md`](../../../../.000_AI/.75_Manual_Analysis/cookbooks/body/CAMERA.md).

## Do not (first board)

- PreciseCam / pin-hole ControlNet until prompt board grades.
- `worm's eye` / fisheye as defaults.
- POV man’s-eye as hang proof (prior breast findings: upright POV kills hang).
- Resume eth heat-map solely for camera variety before body recipe locks.
