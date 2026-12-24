# RLY lab bench methodology

Canonical cookbook for confined Krea-2 still benches on `D:\.000_CUI`.
Measured 2026-12-23 on this workstation (RTX 4070 Ada). Production defaults
in [`MODEL_HOSTS.md`](../../MODEL_HOSTS.md) stay locked until a later
matched-base pass and a human eye read sign off.

Read this when you need to rebuild a lab matrix, score stills, or explain
why a default did not flip. Decision records stay in
[`docs/adr/`](../adr/README.md). The roster cookbook stays in
the Veil playbook in `D:\.135_Veil_RLY`. The live lab contract is
[`lab_krea2_author_ab/lab_manifest.json`](lab_krea2_author_ab/lab_manifest.json)
plus [`lab_krea2_author_ab/prompts_v1.json`](lab_krea2_author_ab/prompts_v1.json).

Related ADRs: [`0045`](../adr/0045-rly-lab-prompt-density-secondary-triggers-and-headroom.md)
prompt arms, [`0046`](../adr/0046-rly-lab-resolution-tiled-vae-and-highlight-rolloff.md)
resolution, [`0047`](../adr/0047-rly-lab-two-stage-krea2-sampler-and-shift-sweep.md)
samplers, [`0048`](../adr/0048-rly-lab-quarantined-challenger-weights-and-conditioning-rebalance.md)
challenger weights, [`0049`](../adr/0049-rly-lab-readiness-evaluator-and-xy-hardening.md)
CPU readiness, [`0050`](../adr/0050-rly-lab-beta57-multi-lora-and-xy-glue.md)
core `beta57`, multi-LoRA, and XY glue, [`0051`](../adr/0051-empirical-bench-results-and-continuous-evidence-loop.md)
empirical results and the continuous evidence loop. CPU challenge protocol:
`D:\.000_Studio_Brain\00-Inbox\2026-12-23-grok-review-and-cpu-challenge-protocol.md`
(`rly.grok_cpu_audit.v1`). Hardening wave P1–P7 is in progress; this page
records the protocol and the live hang-probe receipts, and does not claim
those patches have landed.

## 1. Why benches are structured this way

A still recipe has too many knobs to grade as a pile. Each bench therefore
pins one control surface and moves one isolated arm.

**True `strength=0.0` base.** `fences.require_true_strength_zero_base` is
true. `scripts/rly_lab_workflow.py` omits `LoraLoader` entirely when
`lora_strength == 0.0`. A LoRA node at strength `0.0` is still a loaded
adapter path and is not a base. The optional second LoRA follows the same
rule. Phase 0 proved the split: Phoenix P0 base `cos_auth` was `0.4565`;
the same seed at LoRA `1.0` was `0.6698`.

**Isolated single-variable arms.** Prompt arms run `P0 → P1 → P2` on a
fixed host, resolution, sampler, and seed pair. Resolution arms run
`R0–R2` on the winning prompt. Sampler arms run `S0–S3` on that prompt
and `R0`. Host screens keep `P2 × R0 × S0` and change only the
checkpoint (plus a matched true-base cell). Mixing two knobs in one cell
makes the winner unreadable.

**Collision-free `_h<sha256[:10]>` filenames.** `SaveImage`
`filename_prefix` encodes resolution, sampler, host stem, anchor, prompt
arm, LoRA tag, and seed, then appends `_h` plus the first 10 hex chars of
SHA-256 over that identity tuple. Example from Phase 0:
`rly/lab/R0_1mp_S0_control_gonzaLomoKrea2_v50_fp8_phoenix_P0_control_base_s104100_h292ba614dc`.
The old `{res}_{sampler}` prefix overwrote cells.

**Noise floor `ε = max(0.03, |seedA − seedB|)`.** Phase 0 Phoenix P0
LoRA `1.0` seeds `104100` / `104101` scored `0.6698` and `0.6637`, so
`|seedA − seedB| = 0.0061` and `ε = 0.03`. A later arm has to beat the
control by more than `ε` before it is even a candidate. Seed jitter
inside `0.03` is noise.

**Mandatory eye read before default flips.** Manifest
`evaluation_gates.require_human_eye_read` is true. ArcFace, `lap1024`,
and highlight clip rank cells. They do not promote a host, prompt,
sampler, or LoRA stack into `MODEL_HOSTS.md` or the production still
graph. `.102` review-lane summaries on 2026-12-23 routed every scored
still to `human_queue` (`60 / 60` across Phases 0–5).

**Prompt hygiene split.** Author captions (`A04_*`, `A02_*`, `A06_*`) are
style-fidelity probes. Studio production / bust-shelf probes use sleek
hair-lock prose; the review brief names that lane `P2_sleek`. Phase 5
measured the shelf lane as `S_shelf_front` / `S_shelf_side`. On disk,
`docs/rly/lab_krea2_author_ab/prompts_v1.json` still carries `soft
windblown strands` on Phoenix `P2` and `loose flyaway strands` on
Christine `P2`; no `P2_sleek` arm id is in that file yet. Dry / editorial
arms forbid `wet`, `wet-slick`, `windblown`, `flyaway`, and `teardrop`.
Phase 5 prompt texts contain none of those tokens.

## 2. Repeatable 5-step pipeline

Canonical entry point is the 1-command runner
[`scripts/rly_lab_bench.py`](../../scripts/rly_lab_bench.py). CPU dry-run
from `D:\.000_CUI`:

```powershell
D:\.000_CUI\ComfyUI-Art\.venv\Scripts\python.exe scripts\rly_lab_bench.py --plan PLAN.json --out-dir OUT --dry-run
```

`--dry-run` validates the `rly.lab_bench_plan.v1` plan and writes
`plan_validated.json` with zero network calls. Live mode (omit
`--dry-run`) checks `/queue` idle, the Chromatic Router mutex holder
(`idle` or `comfy`), and `/object_info` for every required node class
before the first render. Scoring still writes `cos_base` / `mae_base` as
null; filling those from the matched `strength=0.0` still is a noted
future follow-up. The 5-step path below remains the expanded cookbook.

Run from `D:\.000_CUI` in Windows PowerShell 5.1. Use one statement per
line. Bare `python` is for the stdlib gates. Image metrics, ArcFace, and
the `.102` review lane need the Art venv.

GPU queueing is a separate explicit step after the CPU dry-run. It needs
user go-ahead and `chromatic-router status` idle. This page does not
auto-queue `:8188`.

Set a scratch folder once:

```powershell
$LabOut = "D:\.000_CUI\.cache\rly_lab_run"
New-Item -ItemType Directory -Force -Path $LabOut | Out-Null
$PyArt = "D:\.000_CUI\ComfyUI-Art\.venv\Scripts\python.exe"
$Manifest = "docs\rly\lab_krea2_author_ab\lab_manifest.json"
```

### Step 1 — Validate the lab manifest

```powershell
python scripts\rly_lab_readiness.py validate-manifest --manifest docs\rly\lab_krea2_author_ab\lab_manifest.json
```

Done when the JSON report has `"ok": true`. The validator fences GPU
auto-run, `MODEL_HOSTS.md` edits, prompt-alignment edits, weight deletes,
`1.5×` bilinear upscale, and requires a true `strength=0.0` base.

### Step 2 — CPU graph dry-run, then build one cell

```powershell
python scripts\rly_lab_workflow.py matrix-dry-run --manifest docs\rly\lab_krea2_author_ab\lab_manifest.json
```

Build a true-base cell (no `--lora`; strength stays `0.0`, so no
`LoraLoader` is emitted):

```powershell
python scripts\rly_lab_workflow.py build --manifest docs\rly\lab_krea2_author_ab\lab_manifest.json --res-arm R0_1mp --sampler-arm S0_control --prompt "a young woman (rlyphoenix)" --unet "Krea-2\NSFW\FP8 (native 4070)\gonzaLomoKrea2_v50_fp8.safetensors" --anchor phoenix --prompt-arm P0_control --seed 104100 --out $LabOut\graph_base.json
```

Build a LoRA `1.0` cell:

```powershell
python scripts\rly_lab_workflow.py build --manifest docs\rly\lab_krea2_author_ab\lab_manifest.json --res-arm R0_1mp --sampler-arm S0_control --prompt "a young woman (rlyphoenix)" --unet "Krea-2\NSFW\FP8 (native 4070)\gonzaLomoKrea2_v50_fp8.safetensors" --lora "Krea2\characters\RLY_Thot\Phoenix\RLY-thot_shot-KREA2-phoenix-v1-trigger-rlyphoenix.safetensors" --lora-strength 1.0 --anchor phoenix --prompt-arm P0_control --seed 104100 --out $LabOut\graph_lA1p0.json
```

Use the matching prompt text from `prompts_v1.json` for the arm under
test. After an explicit GPU go-ahead, queue the built graphs, write
`stills_manifest.json` (`schema: rly.lab_stills.v1`) with `still_path`,
arm ids, host, strengths, seed, and elapsed seconds.

### Step 3 — ArcFace identity eval

`--items-json` accepts the stills manifest (`stills` list with
`still_path`). Current CLI flag is `--output-json`.

```powershell
& $PyArt scripts\rly_identity_eval.py --character-key phoenix --author-dir "Models\loras\Krea2\characters\RLY_Thot\Phoenix\author" --items-json $LabOut\stills_manifest.json --cache-dir $LabOut\arcface_cache --output-json $LabOut\arcface_phoenix.json --device cpu
```

Repeat with `--character-key aspen` and the Aspen author folder when the
manifest mixes slugs. Pass every identity report into Step 4.

### Step 4 — Export `rly.lab_eval.v1` and run `.102` gates

```powershell
& $PyArt scripts\rly_lab_readiness.py export-eval --stills-manifest $LabOut\stills_manifest.json --identity-report $LabOut\arcface_phoenix.json --output $LabOut\lab_eval.jsonl
```

Keep the 13-key contract: `schema`, `slug`, `still_path`, `sha256`,
`lap1024`, `spec_clip_pct`, `noise_proxy`, `max_edge`, `spec_threshold`,
`cos_auth`, `cos_auth_max`, `cos_base`, `mae_base`. Arm metadata stays
in `stills_manifest.json`.

```powershell
& $PyArt D:\.102_Chromatic_Tele\.70_NSFW_Pipeline\scripts\review_lane_cpu.py --source rly_manifest --manifest-json $LabOut\stills_manifest.json --rly-roster D:\.135_Veil_RLY\cast\registries\prompt_alignments.json --lab-eval-jsonl $LabOut\lab_eval.jsonl --output-dir $LabOut\review_out
```

Done when `review_out\review_summary.json` exists. On 2026-12-23 the
Phase 2 summary counted `total: 4`, Phase 3a counted `total: 15`, Phase 4
counted `total: 7`, and Phase 5 counted `total: 12`, all `human_queue`,
with `lab_gates.spec_clip_pct_max: 0.2`.

### Step 5 — XY matrix, then eye read

```powershell
& $PyArt scripts\rly_xy_matrix.py --lab-eval-jsonl $LabOut\lab_eval.jsonl --stills-manifest $LabOut\stills_manifest.json --output $LabOut\lab_matrix.html --link-mode file --title "RLY lab matrix"
```

Open the HTML, read every candidate against the author plates, and only
then consider an ADR or default change. Metrics without an eye read stay
lab notes.

## 3. 2026-12-23 empirical results (Phases 0–5)

Measured total: **`60`** `rly.lab_eval.v1` rows (`6 + 10 + 4 + 15 + 6 + 7 + 12`).
Phases 0–3a stay below. Phase 3b is the stacked confirmation on the
three Phase 3a incumbent hosts. Phase 4 is the Phoenix Author 04
magenta / chrome probe. Phase 5 is the dry Lustify vs CyberReal rematch.

Host for Phases 0–2: `Lomo_v5` (`gonzaLomoKrea2_v50_fp8`). Seeds
`104100` and `104101` unless noted. Identity is ArcFace `cos_auth`
against the author centroid. Sharpness is `lap1024`. Times are wall
clock `elapsed_s` from the stills manifests.

### Phase 0 — control smoke (6 stills)

| Cell | Prompt | Sampler | LoRA | Seed | s | cos_auth | lap1024 | spec_clip_pct |
|---|---|---|---|---|---|---|---|---|
| Phoenix base | P0 | S0 | 0.0 | 104100 | 27.25 | 0.4565 | 208.3 | 1.0725 |
| Phoenix LoRA | P0 | S0 | 1.0 | 104100 | 28.55 | 0.6698 | 243.7 | 0.9030 |
| Phoenix LoRA | P0 | S0 | 1.0 | 104101 | 24.06 | 0.6637 | 287.5 | 0.0001 |
| Aspen base | P1 | S0 | 0.0 | 104100 | 24.11 | 0.3219 | 190.9 | 0.0000 |
| Aspen LoRA | P1 | S0 | 1.0 | 104100 | 25.69 | 0.8137 | 147.7 | 0.0000 |
| Phoenix LoRA | P0 | S2 | 1.0 | 104100 | 33.06 | 0.6689 | 262.5 | 0.0000 |

The true base is a different picture from the LoRA still. Phoenix P0
seed jitter is `0.0061`, below `ε = 0.03`. S2 on P0 seed `104100`
scored `0.6689` versus S0 `0.6698` and dropped highlight clip from
`0.9030%` to `0.0000%`. P0 S0 seed `104100` missed the `0.2%` clip
gate; seed `104101` passed it.

### Phase 1 — prompt and resolution (10 stills)

Phoenix LoRA `1.0`, S0, unless noted.

| Cell | Prompt | Res | Seed | s | cos_auth | lap1024 | spec_clip_pct |
|---|---|---|---|---|---|---|---|
| P1 R0 a | P1 | R0 | 104100 | 27.14 | 0.7227 | 238.2 | 0.0000 |
| P1 R0 b | P1 | R0 | 104101 | 24.06 | 0.7307 | 231.8 | 0.0001 |
| P2 R0 a | P2 | R0 | 104100 | 25.69 | 0.7245 | 328.8 | 0.0001 |
| P2 R0 b | P2 | R0 | 104101 | 24.33 | 0.7581 | 401.7 | 0.0006 |
| P2 R1 a | P2 | R1 | 104100 | 43.58 | 0.7225 | 368.6 | 0.0000 |
| P2 R1 b | P2 | R1 | 104101 | 43.62 | 0.7437 | 317.1 | 0.0019 |
| P2 R2 a | P2 | R2 | 104100 | 61.66 | 0.7210 | 442.2 | 0.0004 |
| P2 R2 b | P2 | R2 | 104101 | 61.70 | 0.7260 | 300.8 | 0.0000 |
| P0 R2 a | P0 | R2 | 104100 | 61.69 | 0.7241 | 251.0 | 0.0012 |
| Aspen winner | P2 | R2 | 104100 | 63.24 | 0.7813 | 483.9 | 0.8254 |

**P0 → P1 identity `+0.060`.** Phoenix P0 LoRA mean `cos_auth` is
`(0.6698 + 0.6637) / 2 = 0.6667`. P1 R0 mean is
`(0.7227 + 0.7307) / 2 = 0.7267`. Delta `+0.0600`, above `ε`.

**P2 beats R2 and saves 60% GPU time.** P2 R0 mean identity `0.7413`
and mean time `25.01 s`. P2 R2 mean identity `0.7235` and mean time
`61.68 s`. Time save `(61.68 − 25.01) / 61.68 = 59.5%`, reported as
60%. R1 sat in between (`0.7331` mean, `~43.6 s`). The Phase 1 runner
wrote `winner_phoenix`: `P2_author_prose_sanitized` + `R2_25mp` on
sharpness; identity and wall clock both prefer P2 at R0. Aspen P2 R2
hit `lap1024 = 483.9` and missed the clip gate at `0.8254%`.

P2 R0 `lap1024` (`328.8` / `401.7`) sits well above P1 R0
(`238.2` / `231.8`). Phoenix P2 prose ends with `authentic film grain`.

### Phase 2 — sampler sweep (4 stills)

Phoenix, P2, R0, LoRA `1.0`. S1 was skipped (see caveats). S0 P2 R0
from Phase 1 is the control.

| Cell | Sampler | Seed | s | cos_auth | lap1024 | spec_clip_pct |
|---|---|---|---|---|---|---|
| S0 a (Phase 1) | S0 | 104100 | 25.69 | 0.7245 | 328.8 | 0.0001 |
| S0 b (Phase 1) | S0 | 104101 | 24.33 | 0.7581 | 401.7 | 0.0006 |
| S2 a | S2 | 104100 | 34.58 | 0.7401 | 275.0 | 0.0001 |
| S2 b | S2 | 104101 | 39.08 | 0.8030 | 257.7 | 0.0000 |
| S3 a | S3 | 104100 | 28.61 | 0.7135 | 289.7 | 0.0001 |
| S3 b | S3 | 104101 | 30.08 | 0.7610 | 296.6 | 0.0000 |

**S2 core `BetaSamplingScheduler(0.5, 0.7)` + `SplitSigmas(3)`, zero
custom nodes, hitting `0.8030` vs S0.** Pass 1 uses core
`BetaSamplingScheduler(alpha=0.5, beta=0.7, steps=5)`. Pass 2
(`steps=3`, `denoise=0.45`) builds a 6-step beta schedule and keeps the
tail with `SplitSigmas(step=3)`. No `RES4LYF` install. Seed `104101`
scored `0.8030` against S0 `0.7581`. Two-seed S2 mean `0.7716` versus
S0 mean `0.7413` (`+0.0303`, at the `ε` floor). S3 mean `0.7373` did
not beat S0. S2 `lap1024` (`275.0` / `257.7`) is lower than S0 P2 R0,
matching a smoother skin read against S0 grain.

### Phase 3a — host screen (15 stills)

Phoenix, P2, R0, S0, seed `104100`. Each host has a true base
(`strength=0.0`, zero `LoraLoader`) and a LoRA `1.0` cell. Lomo v5 +
Phoenix `1.0` without Realism Engine is the Phase 1 P2 R0 seed
`104100` still (`0.7245` / `328.8`).

| Host | Base cos | LoRA 1.0 cos | LoRA 1.0 lap1024 | LoRA 1.0 s |
|---|---|---|---|---|
| Lustify_v1 | 0.4262 | **0.8183** | 195.2 | 31.58 |
| Lomo_ReDef | 0.5874 | **0.7966** | 380.6 | 24.17 |
| CyberReal_V4 | 0.5243 | **0.7903** | 173.8 | 19.61 |
| Lomo_v5 + Phoenix + RE v3.1 @ 0.6 | 0.5053 | 0.7565 | 380.7 | 28.59 |
| Turbo_fp8 | **0.3168** | 0.7451 | 164.0 | 27.06 |
| Turbo_int8 | 0.3278 | 0.7385 | 162.0 | 19.55 |
| SICK_OLLIE | 0.4244 | 0.7334 | 173.6 | 19.56 |
| Lomo_v5 + Phoenix 1.0 (Phase 1) | 0.5053 | 0.7245 | 328.8 | 25.69 |

**`Lustify_v1 0.8183` / `Lomo_ReDef 0.7966` / `CyberReal_V4 0.7903`
beat the 3 ADR-`0048` challenger checkpoints** (`Turbo_fp8 0.7451`,
`Turbo_int8 0.7385`, `SICK_OLLIE 0.7334`) on this one-seed Phoenix
screen. ADR `0048` still requires a graded matrix that beats
`CyberRealistic V4 INT8` / `Lomo v50 FP8` / `Lustify v10 FP8` before
any `MODEL_HOSTS.md` change. This screen is that first matched-base
cut, not a default flip.

**`Turbo_fp8` lowest base leakage `0.3168`.** Its true-base still is
the farthest from the Phoenix author centroid.

**`Realism Engine v3.1 @ 0.6` `+0.032 cos / +15.8% lap`.** Versus
Phase 1 Lomo v5 P2 R0 S0 Phoenix `1.0` seed `104100` (`0.7245`,
`lap1024 328.8`), the stacked cell scored `0.7565` and `380.7`:
`+0.0320` cosine and `+15.8%` `lap1024`. Realism Engine alone on the
true base moved identity `0.5053 → 0.5487`.

Phase 3a Lomo v5 P2 true base scored `0.5053`, above the Phase 0 P0
true base `0.4565`. Prompt arm still moves the unloaded host.

### Phase 3b — stacked confirmation (6 stills)

`CyberReal_V4`, `Lustify_v1`, and `Lomo_ReDef` × `{Phoenix s104101,
Aspen s104100}` at `P2 + R0 + S2 core beta57 + Realism v3.1 @ 0.6`.
Character LoRA `1.0`. Joined from Phase 3b `lab_eval.jsonl` +
`stills_manifest.json`.

| Host | Anchor | Seed | s | cos_auth | cos_auth_max | lap1024 | spec_clip_pct | noise_proxy |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| CyberReal_V4 | Phoenix | 104101 | 27.17 | 0.7536 | 0.7100 | 430.0 | 0.0227 | 5.15 |
| CyberReal_V4 | Aspen | 104100 | 27.12 | 0.8158 | 0.7050 | 252.7 | 0.0166 | 4.30 |
| Lustify_v1 | Phoenix | 104101 | 40.62 | 0.8179 | 0.7421 | 207.3 | 0.0000 | 3.66 |
| Lustify_v1 | Aspen | 104100 | 39.33 | 0.7629 | 0.6888 | 306.1 | 0.0000 | 4.53 |
| Lomo_ReDef | Phoenix | 104101 | 49.64 | 0.8192 | 0.7360 | 291.3 | 0.0000 | 4.27 |
| Lomo_ReDef | Aspen | 104100 | 40.59 | 0.8042 | 0.7083 | 361.6 | 0.0003 | 4.99 |

2-anchor average `cos_auth`: `Lomo_ReDef 0.8117`, `Lustify_v1 0.7904`,
`CyberReal_V4 0.7847`. Highlight clip on these six rows is
`0.0000–0.0227%`, all under the `0.2` gate. Phase 3b elapsed sum
`224.47s`. `.102` review: `total: 6`, all `human_queue`. Matrix:
`phase3b_matrix.html` in the Phase 3b scratch folder.

These rows rank the stacked recipe. They do not flip `MODEL_HOSTS.md`.
The eye read is still required.

### Phase 4 — Phoenix Author 04 magenta + chrome (`7` stills)

Phoenix, `S2` core `beta57`, `R0`, seed `104101`, character LoRA `1.0`.
Six cells also stack Realism Engine v3.1 `@ 0.6`. One Lomo_ReDef
`A04_clean` cell drops Realism (`lora2_strength=0.0`). Joined from Phase 4
`lab_eval.jsonl` + `stills_manifest.json`. `.102` review: `total: 7`, all
`human_queue`. Elapsed sum `232.97s`.

| Cell | Host | Prompt | RE | s | cos_auth | lap1024 | spec_clip_pct |
|---|---|---|---:|---:|---:|---:|---:|
| `p4_Lomo_ReDef_raw` | Lomo_ReDef | A04_raw | 0.6 | 35.36 | 0.7650 | 1012.2 | 0.3810 |
| `p4_Lomo_ReDef_clean` | Lomo_ReDef | A04_clean | 0.6 | 31.66 | 0.8122 | 1662.4 | 0.6988 |
| `p4_Lomo_ReDef_clean_nore` | Lomo_ReDef | A04_clean | 0.0 | 30.12 | 0.7490 | 1475.0 | 0.5545 |
| `p4_Lustify_v1_raw` | Lustify_v1 | A04_raw | 0.6 | 42.11 | 0.6845 | 388.5 | 0.1075 |
| `p4_Lustify_v1_clean` | Lustify_v1 | A04_clean | 0.6 | 39.27 | 0.8083 | 594.3 | 0.1839 |
| `p4_CyberReal_V4_raw` | CyberReal_V4 | A04_raw | 0.6 | 28.61 | 0.7394 | 339.1 | 0.0678 |
| `p4_CyberReal_V4_clean` | CyberReal_V4 | A04_clean | 0.6 | 25.84 | **0.8358** | 491.1 | 0.2170 |

**`A04_clean` lifted `cos_auth` on all 3 hosts** versus `A04_raw`
(unobscured sleek hair + helper): Lomo_ReDef `0.7650 → 0.8122`
(`+0.0472`), Lustify_v1 `0.6845 → 0.8083` (`+0.1238`), CyberReal_V4
`0.7394 → 0.8358` (`+0.0964`).

**`Realism Engine v3.1 @ 0.6` lifted `Lomo_ReDef` by `+0.0632`**
(`0.7490 → 0.8122`) on the matched `A04_clean` seed `104101` cell.
That delta is above `2ε = 0.06`.

**Eye-read contamination.** Both Phase 4 prompt texts contain `wet-slick`.
The user eye-read found `"wet"` / `"wet-slick"` contaminated Lustify and
CyberReal outputs, and `"windblown"` / `"flyaway"` blew hair out in
Phases 1–3. Whole-frame `spec_clip_pct` on Lomo_ReDef chrome / neon cells
(`0.3810–0.6988%`) and CyberReal `A04_clean` (`0.2170%`) sits above the
lab `0.2` gate; treat those as glam-scene advisory until scene class
lands (Grok H6). These rows do not flip `MODEL_HOSTS.md`.

### Phase 5 — Lustify_v1 vs CyberReal_V4 dry rematch (`12` stills)

Phoenix, `S2` core `beta57` + Realism v3.1 `@ 0.6`, `R0`. Twelve
non-explicit stills. Prompt texts contain zero `wet` / `windblown` /
`flyaway` / `teardrop`. Hosts: `Lustify_v1` and `CyberReal_V4`. Arms:
`A04_dry` seeds `104101` / `104102`, plus `A06_crimson_side`,
`A02_pastel_clean`, `S_shelf_front`, `S_shelf_side` at seed `104101`.
Joined from Phase 5 `lab_eval.jsonl` + `stills_manifest.json`. `.102`
review: `total: 12`, all `human_queue`. Elapsed sum `393.37s`.

| Cell | Host | Prompt | Seed | s | cos_auth | lap1024 | spec_clip_pct |
|---|---|---|---:|---:|---:|---:|---:|
| `p5_crv4_a04_s101` | CyberReal_V4 | A04_dry | 104101 | 29.39 | 0.8317 | 477.9 | 0.3708 |
| `p5_crv4_a04_s102` | CyberReal_V4 | A04_dry | 104102 | 25.58 | 0.8251 | 522.4 | 0.2409 |
| `p5_crv4_a06_side` | CyberReal_V4 | A06_crimson_side | 104101 | 25.55 | 0.7050 | 463.7 | 0.0000 |
| `p5_crv4_a02_white` | CyberReal_V4 | A02_pastel_clean | 104101 | 25.56 | 0.6747 | 169.2 | 0.0489 |
| `p5_crv4_shelf_front` | CyberReal_V4 | S_shelf_front | 104101 | 24.06 | 0.7209 | 214.2 | 0.0046 |
| `p5_crv4_shelf_side` | CyberReal_V4 | S_shelf_side | 104101 | 24.06 | 0.6607 | 137.1 | 0.0000 |
| `p5_lust_a04_s101` | Lustify_v1 | A04_dry | 104101 | 43.67 | 0.8152 | 616.6 | 0.2052 |
| `p5_lust_a04_s102` | Lustify_v1 | A04_dry | 104102 | 39.11 | 0.7736 | 525.8 | 0.1089 |
| `p5_lust_a06_side` | Lustify_v1 | A06_crimson_side | 104101 | 39.11 | 0.7220 | 571.4 | 0.0000 |
| `p5_lust_a02_white` | Lustify_v1 | A02_pastel_clean | 104101 | 39.08 | 0.6987 | 213.6 | 0.0024 |
| `p5_lust_shelf_front` | Lustify_v1 | S_shelf_front | 104101 | 39.08 | 0.6634 | 175.9 | 0.0653 |
| `p5_lust_shelf_side` | Lustify_v1 | S_shelf_side | 104101 | 39.12 | 0.7250 | 140.8 | 0.0000 |

6-shot averages: `CyberReal_V4 0.7364` (`25.7s`) vs `Lustify_v1 0.7330`
(`39.9s`). Scene split: Cyber wins `A04_dry` 2-seed stability
(Cyber `0.8317` / `0.8251`, jitter `0.0066`; Lustify `0.8152` / `0.7736`,
jitter `0.0416`) and `S_shelf_front` (`0.7209` vs `0.6634`). Lustify wins
`S_shelf_side` (`0.7250` vs `0.6607`), `A02_pastel_clean` white-wall
(`0.6987` vs `0.6747`), and `A06_crimson_side` (`0.7220` vs `0.7050`).

**Zero identity penalty for removing `"wet"`.** Matched seed `104101`
`A04_dry` versus Phase 4 `A04_clean`: CyberReal_V4 `0.8358 → 0.8317`
(`−0.0042`), Lustify_v1 `0.8083 → 0.8152` (`+0.0068`). Both deltas sit
inside `ε = 0.03`.

These rows rank the dry rematch. They do not flip `MODEL_HOSTS.md`.
The eye read is still required.

### Phase 5 hang stress-probe (clothed stills, CPU)

Live `hang_ptosis_score.py` ran on a scratch copy of the 12 Phase 5
stills (`ptosis_probe\SCORES.md` + `ptosis_scores.json`). `--vlm` stayed
off. This confirmed Grok's clothed-hang audit on real files:

- `p5_crv4_shelf_front` (opaque charcoal tank): `camera: front`,
  `drop 0.649`, `asym 0.239`, `status: committed`.
- `p5_crv4_a02_white` and `p5_crv4_a04_s101`: `camera: None`,
  `status: committed`. Lustify twins `p5_lust_a02_white` /
  `p5_lust_a04_s101` also parsed `camera: None` and `committed`.
- Sharp `A06_crimson_side` stills: `rejected_blur` at hang `texture
  131.9` / `126.4` while lab `lap1024` is `463.7` / `571.4`; pose
  `yaw 14.6°` / `15.5°`. Hang `texture` and lab `lap1024` are different
  meters (Grok M2).

Treat hang output on these clothed editorial stills as a challenge log.
Drop / asymmetry numbers are not a hang-sheet score. Hardening wave
P1–P7 is in progress.

## 4. Honest caveats and known traps

- **`LANCZOS` + Gaussian vs `INTER_AREA` + median-blur are not
  interchangeable.** Lab `lap1024` / `noise_proxy` in
  `scripts/rly_lab_readiness.py` resize the long edge to 1024 with PIL
  `LANCZOS`, then take Laplacian variance and a Gaussian residual
  (`sigma=1.0`). The 2026-12-23 author/community/studio benchmark
  resized with `INTER_AREA` / `INTER_CUBIC` and a 3×3 median-blur
  residual. Do not paste those two `lap@1024` or noise numbers into
  one table.
- **P2 `"film grain"` inflates `lap1024`.** Phoenix P2 prose includes
  `authentic film grain`. Treat a P2 sharpness jump as prompt-driven
  texture until the eye read says otherwise.
- **`LDSKrea2PresetSampler` is missing from the headless daemon
  `--whitelist-custom-nodes`.** Phase 2 skipped `S1_lds_ab2` for that
  reason. S1 stays unmeasured on the live `:8188` whitelist.
- **Single-seed / 2-seed scope.** Phases 0–2 used at most two seeds.
  Phase 3a used seed `104100` only. Phase 3b used one seed per
  character (`Phoenix 104101`, `Aspen 104100`). Phase 4 used seed
  `104101` only. Phase 5 used two seeds on `A04_dry` only; the other
  four arms are one seed. Do not promote a host from one still.
- **Phase 4 `wet-slick` and Phases 1–3 hair-motion tokens.** User
  eye-read: `"wet"` / `"wet-slick"` contaminated Lustify and CyberReal;
  `"windblown"` / `"flyaway"` blew hair out. Phase 5 dropped those
  tokens and kept identity inside `ε`.
- **Hang `texture` is not lab `lap1024`.** Phase 5 `A06_crimson_side`
  stills were hang-`rejected_blur` at `131.9` / `126.4` while lab
  `lap1024` read `463.7` / `571.4`. Clothed Phase 5 cells also emitted
  `committed` hang rows. Until P5/P7 land, hang on editorial stills is
  a challenge log.
- **S2 smooth skin vs S0 grain.** S2 raised identity on P2 and lowered
  `lap1024`. The eye read has to say whether that smoothness is the
  look you want.
- **`Turbo_fp8` lowest base leakage `0.3168`.** Low base cosine is a
  host prior fact, not a LoRA quality score.
- **Phases 3b–5 measured; eye read still open.** Dataset is now `60`
  stills, all `human_queue`. Phase 3b 2-anchor `cos_auth` ranks
  `Lomo_ReDef 0.8117`, `Lustify_v1 0.7904`, `CyberReal_V4 0.7847`.
  Phase 5 6-shot averages: `CyberReal_V4 0.7364` (`25.7s`) vs
  `Lustify_v1 0.7330` (`39.9s`), with a scene split. Do not promote a
  host from these tables until a person reads the stills.
  `MODEL_HOSTS.md` stays locked pending the user's final eye-read
  selection.
- **Highlight clip still fails on some control cells.** Phase 0 P0
  S0 seed `104100` and Aspen P2 R2 exceeded `0.2%`. Phase 4 chrome /
  neon and Phase 5 `A04_dry` glam cells also exceeded `0.2%` on
  whole-frame clip; Grok H6 treats white-wall / chrome / neon as
  advisory until scene class lands.
- **Do not flip `MODEL_HOSTS.md` from these tables.** ADR `0043` /
  `0048` keep host selection Proposed until a matched-base rerun and
  iPad eye sign-off.

## 5. Continuous self-refactoring loop

Every future experiment runs this checklist in order:

1. Write or update the lab manifest and prompt arms. Keep production
   `prompt_alignments.json` and `MODEL_HOSTS.md` read-only. Lint dry /
   editorial arms for `wet`, `wet-slick`, `windblown`, `flyaway`, and
   `teardrop`. Author captions stay style-fidelity probes; studio
   shelf probes stay on sleek hair-lock prose.
2. CPU dry-run: `validate-manifest`, then `matrix-dry-run` / `build`.
   Confirm true-base graphs contain zero `LoraLoader` nodes. After
   P1–P2 land, dry-run also fails when `check_prompt_arm_text()` is
   not ok. Hardening wave P1–P7 is in progress.
3. Phase 0 control: true base + LoRA `1.0` + second seed on the
   current production host. Recompute `ε`.
4. Isolated arms only: `P0→P1→P2`, then `R0–R2`, then `S0–S3`, then
   host / second-LoRA screens. One variable per wave.
5. Score to `rly.lab_eval.v1` (`export-eval`). Join arms from
   `stills_manifest.json`.
6. Run `.102` `review_lane_cpu.py` gates. Keep stills in
   `human_queue` until a person reads them.
7. Eye read on the XY matrix against author plates. Follow the Grok
   CPU challenge protocol (`rly.grok_cpu_audit.v1`) in
   `D:\.000_Studio_Brain\00-Inbox\2026-12-23-grok-review-and-cpu-challenge-protocol.md`.
   Hang on clothed / unparsed cells is advisory until P5/P7 land.
8. Update the ADR, this file, and the Veil playbook in `D:\.135_Veil_RLY` with
   measured numbers only. Then run `python scripts\check_knowledge.py`.

## 6. Multi-agent routing lessons

These are workstation facts from the 2026-12-23 lab waves, recorded so
the next bench does not trust a sandboxed green.

- **Muse sandbox writes `D:\.000_CUI` only** and blocks sibling
  `.102` writes. Cross-repo review-lane work needs a provider that can
  edit `D:\.102_Chromatic_Tele`.
- **Muse redirects `tmp_path` into `pytest-of-*`** under the repo or
  temp and has blocked loopback with `WinError 10013`. Always
  re-verify pytest outside Muse. ADR `0049` records the same trap.
  Remove stray `pytest-of-*` directories after verification.
- **Grok Build writes across sibling repos.** Use it when a wave owns
  both `.000_CUI` and `.102` files.
- **ClinePass ACP slug config is pending.** In-repo Cline notes say
  there is no ClinePass / model routing doc; provider settings stay
  local until that slug is pinned.

## Command card

```powershell
D:\.000_CUI\ComfyUI-Art\.venv\Scripts\python.exe scripts\rly_lab_bench.py --plan PLAN.json --out-dir OUT --dry-run
python scripts\rly_lab_readiness.py validate-manifest --manifest docs\rly\lab_krea2_author_ab\lab_manifest.json
python scripts\rly_lab_workflow.py matrix-dry-run --manifest docs\rly\lab_krea2_author_ab\lab_manifest.json
python scripts\check_knowledge.py
```
