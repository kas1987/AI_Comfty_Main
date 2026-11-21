# Breast shape lock — resume tomorrow

**Date parked:** 2026-10-03  
**User read:** Current Pony latina batch not full/saggy enough yet — OK, wait for remaining families, then fresh start and lock.

## Still rendering (do not clear unless asked)

1. `PonyBreastActLoops/r1` — pony_v23, remaining east_euro_blonde cells (~half done)
2. `BreastActLoopsFamilies` — ultra_bsy (SDXL) + realism_bsy_il (Illustrious), same 4 cues × 5 acts × 2 eth

## What we already know (keep)

| Finding | Detail |
|---|---|
| Upright man's POV kills hang | Need lean-forward (hands on chest) |
| `large` is eth-hostile | Prefer `full` |
| Stacked 1.4 hanging+ptosis | Hang works, size too big — dropped |
| Phone / selfie tokens | Put devices in-frame — avoid |
| Titjob inflates size | Don't use for size lock |
| Doggy man's POV | Currently fails → third-person |
| Missionary man's POV | Often flips to woman-on-top |
| Best test act so far | cowgirl lean man's POV |

## Moderate cues under test (size OK, sag still light)

1. `pendulous teardrop breasts`
2. `soft hanging full breasts`
3. `(full pendulous breasts:1.1)`
4. `(full natural saggy breasts:1.1)`

User: want **fuller + saggier** without going back to dial-r1 hyper size.

## Tomorrow lock plan

1. Grade remaining batches: Pony EE → SDXL ultra_bsy → IL realism_bsy_il (by family)
2. Pick 1–2 cues that win on cowgirl lean + at least one other act
3. Fresh small matrix only:
   - locked breast cue(s)
   - cowgirl lean + blowjob (+ one more if POV fixed)
   - eth: latina, east euro, white
   - optional: light sag boost (`breast ptosis:1.15` or hang:1.15) — single add-on, not stacks
4. Write final lock into `nsfw_pony_eth_breast_sweep.json` + findings
5. Stop sprawling probes until that lock holds

## Key paths

- Grades: `scripts/nsfw_breast_act_loops_grades.json`
- Findings: `scripts/nsfw_pony_breast_prompt_findings.json`
- Pony outs: `ComfyUI-Art/output/NSFW/Tests/PonyBreastActLoops/r1`
- Family outs: `ComfyUI-Art/output/NSFW/Tests/BreastActLoopsFamilies`
