# Gallery observation waves (W1–W6)

**Archived 2026-10-12.** Do not extract these waves for a character LoRA. The live path is [LoRA Lab training guide](../../../../.000_AI_LoRA_Lab/docs/training/README.md): keepers in `55_User_Reviewed`, one caption line, train on CRP v18.

Machine SoT enums: [`gallery_observation_waves.json`](gallery_observation_waves.json).  
Implement: `comfyui_harness/gallery_waves.py` · CLI `scripts/atlas_gallery_extract.py extract --waves …`.

The enums below are the archived contract. Character LoRA captions are `{trigger}, 1girl` plus shot, view, pose or act, clothing, and setting. See [LoRA Lab training guide](../../../../.000_AI_LoRA_Lab/docs/training/README.md).

## Taxonomy alignment

| Wave | Maps to | Sub-taxonomy gaps (eval first) |
|---|---|---|
| W1 `face_lock` | `{slug}/FACE_TAXONOMY.json` + `physical.hair/eye/skin` | — |
| W2 `body_lock` | `CHARACTER_PROFILE.physical` + [`physical_crosswalk.json`](physical_crosswalk.json) + Aurora soft_size | — |
| W3 `framing_scene` | Pose / Setting / Lighting / Clothing Style in taxonomy_master | `pose_vocab.json`, `light_vocab.json` if enums unstable |
| W4 `act` | [`act_crosswalk.json`](act_crosswalk.json) act ids → Micro | — |
| W5 `fluid` | Cumshots Micro (`Cum On Face/Breasts/Pussy`) | `fluid_crosswalk.json` if regions need expansion |
| W6 `train_suitability` | Atlas LoRA Build Set curator scores (not Micro) | — |

## Lanes (Wave Ready)

| Lane | Folder | Waves | Identity consensus |
|---|---|---|---|
| `solo_char` | `30_wave_solo_char` | W1–W6 | Yes (Meta lock for caption) |
| `multi_act` | `31_wave_multi_act` | W3–W5 | No |

Promote: `21_solo_pass` → `30_wave_solo_char`; `22_multi_hold` → `31_wave_multi_act`.  
Legacy `90_ready_waves` migrates into `30_wave_solo_char`.

```text
python scripts/atlas_gallery_extract.py extract --slug kira_queen --lane solo_char --limit 16
python scripts/atlas_gallery_extract.py extract --slug kira_queen --lane multi_act --limit 16
```

## W4 gates (post-validate)

Applied in `apply_w4_gates` after enum clamp (HITL multi_act 2026-10-12):

- Empty `acts` when `act_visible=false`; force `act_confidence=low` (high forbidden when invisible/empty).
- Drop fluid-family acts (`facial`, `creampie`, `cum_swap`, `swallow`) unless `fluid_cue=true`.
- Drop role acts (`bottom`, `top`) unless an explicit penetration act is also present (`anal`, `dap`, …).
- Caption path never emits Micro from `bottom`/`top` (even when kept as role flags).
- If `act_confidence != high` and multiple acts remain, keep the first only.
- If no acts remain, force `fluid_cue=false` (blocks spurious W5).

## Skip / poison rules

- **W5** skipped when W4.`fluid_cue` is false (`wave_status.w5 = skipped_no_fluid`).
- Bridge never emits **Ebony**; hair `black` → **Black Hair** only; ethnicity black/* → **African**.
- W4 must not emit fluid Micro; W5 must not invent acts.

## Caption order

`[family_quality], 1girl, {trigger}, {identity_tags_lock}, W1…, W2…, W3…, W4 acts, W5 fluid`

Identity / ethnicity / cup in the lock segment come from Atlas Meta when present.

## Pilots

`kira_queen`, `addison_ivy`. Per-wave scorecards: `Models/vision_language/runs/wave_eval_*`.
