# RLY Veil character playbook

Cookbook for taking the active adult RLY Thot LoRA cards (78 active, 4 under-21 archived per ADR 0033) and turning them into working
Veil characters. Measured 2026-12-21 on `D:\.000_CUI`.

Read this when you need to rebuild, extend, or explain the roster. The
decision records stay in [`docs/adr/`](../adr/README.md). This file is the
sequence, the findings, and the lessons.

## What this work is

The live shelf is `Models\loras\Krea2\characters\RLY_Thot`. Each folder has a
`character.json` author card. Those cards stay frozen sidecars: LoRA trigger,
plates, Civitai bio, and extracted appearance.

The hub profiles in `docs/rly/profiles/` are the Veil working canon. The
studio took the cards over and wrote a fuller person on top: vitals, sister
bond, personality coin, social circle, desire, lifestyle, lived week, MBTI,
and voice.

The Veil itself lives at `E:\.30_Veil`. Sister lore comes from
`E:\.30_Veil\13_agents\roster_index.json` and
`E:\.30_Veil\10_canon\LORE_BIBLE.md`.

## Two layers

| Layer | Path | Rule |
|---|---|---|
| Author card | `Models\loras\Krea2\characters\RLY_Thot\{Name}\character.json` | Frozen. Do not rewrite. |
| Identity lock | `docs/rly/{slug}_identity_lock.json` | Face and body-class pin from author plates. 47 lock-ready, 31 blocked (4 under-21 archived). |
| Prompt alignment | `docs/rly/prompt_alignments.json` | First-run identity prompt per active LoRA (78). Author-card trigger, appearance, and body. |
| Hub profile | `docs/rly/profiles/{slug}_profile.json` | Veil working canon. |
| Canon store | `docs/rly/veil_canon_build_set.json` | Source applied by `author --all`. |
| Schema | `docs/rly/character_profile.schema.json` | `rly.character_profile.v2`. |

A re-emit from the shelf must preserve authored canon. `emit --all` plus
`preserve_lifestyle_fields` keeps hobbies, likes, sister bond, social,
desire, lifestyle, lived, and MBTI.

## File map

| File | Job |
|---|---|
| `docs/rly/build_set.json` | First ten authored slugs. |
| `docs/rly/veil_sisters.json` | Nine Sisters, roles, traits, personality coins. |
| `docs/rly/veil_sister_map.json` | One sister per slug. |
| `docs/rly/social_graph.json` | Mutual friends, acquaintances, exes. |
| `docs/rly/voice_roster.json` | Accent, XTTS language, sample line, visual alignment. |
| `docs/rly/psychometrics.json` | Derived micro and macro psychometric scores. |
| `docs/rly/reviews/` | Dated HITL snapshots: five-profile lived-in reviews and bust-eval tables. |
| `docs/rly/analysis/` | Append-only analysis passes and per-character history sidecars. ADR 0040. |
| `scripts/rly_analysis_history.py` | Rebuild, validate, and show analysis history. |
| `apps/rly-hitl/` | Vite + Rust HITL profile viewer. |
| `docs/rly/roster_index.json` | Lock-ready vs blocked cards. |
| `docs/rly/prompt_alignments.json` | First-run identity prompts for all 78 active adult LoRAs. |
| `docs/rly/bust_shelf_lab.md` | Sandbox process for C / D cup, hang, pole, and IMF prompting. |
| `docs/rly/bust_baseline.md` | Shared-prompt adult bust baseline ledger and eye reads. |
| `docs/rly/bust_round2/` | Round 2 identity-recovery and side-pole sweep manifests and summary. |
| `docs/rly/bust_side_series/` | Matched pure-side 3-posture series manifests and summary. |
| `docs/rly/population_alignment.md` | Holistic 78-card body-hypothesis, look-drift, and psychometric alignment report. |
| `docs/rly/atlas_bust_references.md` | Atlas band/cup visual baselines for adult RLY bust comparison. |
| `docs/rly/BENCH_METHODOLOGY.md` | Canonical Krea-2 lab bench methodology, 5-step pipeline, and 2026-12-23 Phase 0–3a results. |
| `docs/rly/STUDIO_CATALOG.md` | Read-only join of Art workflows, adult character LoRAs, and Ref_Media prompt challenges. |
| `scripts/rly_studio_catalog.py` | Census, challenge list, and lab-plan emit for that join. |
| `scripts/rly_character_profile.py` | Validate, emit, author. |
| `scripts/rly_identity_lock.py` | Identity-lock census and emit. |
| `scripts/rly_prompt_alignment.py` | Prompt-alignment census, emit, and validate. |
| `scripts/hub_tests/test_rly_character_profile.py` | Hermetic profile tests. |
| `scripts/rly_bust_render_kernel.py` | Shared still convert / patch / render / manifest kernel. ADR 0041–0043. |
| `scripts/rly_identity_eval.py` | Cached ArcFace identity evaluator. ADR 0043. |
| `scripts/rly_xy_matrix.py` | Schema-driven XY matrix HTML builder. ADR 0043. |

## Cookbook

Run these from `D:\.000_CUI`. Each step ends when the named check passes.

### 1. Census the shelf

```text
python scripts/rly_identity_lock.py census
python scripts/rly_roster_census.py
```

Done when you know the live folder count, which cards are lock-ready, and
which cards are blocked. On 2026-12-21 the shelf had 82 folders, 51
lock-ready cards, and 31 blocked cards.

### 2. Keep identity locks separate from profiles

```text
python scripts/rly_identity_lock.py validate --all
```

Done when every lock-ready slug has a lock and every blocked card stays
unlocked. Host and strength stay unlocked until a graded pass. Profiles do
not replace locks.

### 2b. Pin first-run prompt alignments

```text
python scripts/rly_prompt_alignment.py census
python scripts/rly_prompt_alignment.py emit
python scripts/rly_prompt_alignment.py validate
```

Done when all 82 cards have a first-run identity prompt. Use the author-card
trigger, appearance, and body. Keep the Veil body as a separate intended
prompt. Do not invent look for trigger-only cards. Do not lock repeatable
body, host, or strength in this step.

### 3. Emit extracted profiles

```text
python scripts/rly_character_profile.py emit --all
python scripts/rly_character_profile.py validate --all
```

Done when 82 profiles exist and validate. Extracted profiles copy bio,
personality, and appearance from the author card. They do not invent
hobbies.

### 4. Author Veil canon on the hub profiles

Write the new facts into `docs/rly/veil_canon_build_set.json`, then:

```text
python scripts/rly_character_profile.py author --all
python scripts/rly_character_profile.py validate --all
```

Done when `canon_status` is `authored` on all 82 and validate is 82/82.
Author cards stay untouched.

Start with a small build set if the schema is new. This roster started with
ten, then took the remaining 72.

### 5. Add one canon layer at a time

Use this order. Each layer has an ADR.

1. Background, personality, prompt body. ADR 0010.
2. Vitals: age, birthday, sign, birthplace, family, sexuality. ADR 0011,
   superseded by 0012 once Veil canon left the author cards.
3. Freeze author cards; hub profiles become Veil canon. ADR 0012.
4. Tie each character to one Veil sister. ADR 0013.
5. Primary and tertiary personality from that sister's coin. ADR 0014.
6. Extraversion and a mutual social graph. ADR 0015.
7. A few mutual ex pairs. ADR 0016.
8. Age-gated desire. ADR 0017.
9. Lifestyle: class, school, work, clothes, car. ADR 0018.
10. Lived week: home, money, rhythm, voice, habits, and the rest. ADR 0019.
11. MBTI plus famous-person inspiration. ADR 0020.
12. Specific accents and TTS sample lines. ADR 0021.
13. Visual accent alignment, with allowed exceptions. ADR 0022.
14. Deterministic micro and macro psychometrics. ADR 0025.
15. Sparse health layers: mental, medical, unevaluated funk. ADR 0026.
16. Sparse national service. ADR 0027.

Done when the new field is on all 82 profiles, the schema requires it, the
validator checks it, and a test covers the hard cases. For ADR 0025, done
when `docs/rly/psychometrics.json` rebuilds cleanly from the 82 profiles.

### 6. HITL lived-in review

Do this after every canon or lived-in layer. Validate 82/82 is not a
finished person. ADR 0028.

1. Pull five profiles: one strong card, one exception, one later layer,
   one thin card, and one under-21 card when those types still exist.
2. Score completeness, creativity, realism, and agentic versus HITL
   perception.
3. Write a timestamped file:
   `docs/rly/reviews/YYYY-MM-DDTHHMM-five-profile-hitl-review.md`.
4. Turn the findings into an adjustment queue. Add human lived-in layers
   to the thin cards before the next layer, or in the next pass.
5. Leave `review_status: unreviewed` until a human signs the card.
6. Open the live viewer when you want the cards themselves:
   `.00_Starter_BATs\Start_RLY_HITL_Viewer.ps1`. The Vite UI is
   http://127.0.0.1:5174. The Rust API is http://127.0.0.1:8788.
   The viewer chrome follows VS Code Dark Modern.

Done when the review file exists, the five scores are recorded, and the
adjustment queue names the next lived-in fixes.

First baseline: [`reviews/2026-12-21T1226-five-profile-hitl-review.md`](reviews/2026-12-21T1226-five-profile-hitl-review.md).
Roster consolidation: [`reviews/2026-12-21T1230-roster-hitl-consolidated.md`](reviews/2026-12-21T1230-roster-hitl-consolidated.md).
Bust-baseline still pass: [`reviews/2026-12-21T2311-rly-bust-baseline-hitl-analysis.md`](reviews/2026-12-21T2311-rly-bust-baseline-hitl-analysis.md).
Per-character history: [`analysis/`](analysis/README.md).

### 7. Gate the change

```text
python scripts/rly_character_profile.py validate --all
pytest scripts/hub_tests/test_rly_character_profile.py
python scripts/audit_adrs.py --strict
python scripts/check_knowledge.py
```

Done when validate is 82/82, the profile tests pass, and the ADR audit is
clean.

## Findings

These are the facts that changed the work.

1. **The author cards are thin.** All 82 have a biography. 69 have a
   signature personality. None have hobbies, likes, or dislikes. Birthdays
   are absent, so a sign cannot be computed from the card.
2. **Generated stills already drifted.** Aspen's 53-still VLM rollup read
   large bust 39/53 against an author-card small bust. Prompt body and
   identity lock have to stay separate.
3. **Identity lock and Veil canon are different jobs.** A lock pins face
   and body class. A profile holds the person. 31 cards cannot lock yet,
   mostly for a missing body field or zero trusted frames. Those 31 still
   have profiles.
4. **Christine's card lore leaked.** The Civitai bio said she was almost 50
   in earth years and still looked 22. The user overrode age to 22, then
   asked to wipe the hybrid-aging lore from the Veil background. Birthday
   became `2004-05-30`, sign Gemini.
5. **`local` is not an accent.** After the first lived pass, 64 of 82
   voices said accent `local`. That is useless for TTS.
6. **XTTS does not take an accent name.** It takes a language code. Accent
   comes from a 6–10 second speaker WAV in `TTS\voices\`. No reference clip
   ships with the hub.
7. **Look and accent do not always match.** People grow up anywhere. A
   forced face-to-accent rule would flatten the roster.
8. **Template fill looks finished and is not.** After the lived pass, many
   fields were present and generic: 75 still texted at a normal phone pace,
   72 still had default height and weekday hair, 64 still had accent
   `local` before the voice pass.
9. **Under-21 cards are archived.** Georgia, Ione, Taliya, and Winnie
   left the active roster on 2026-12-22. See ADR 0033.
10. **Numeric score systems, a full religion engine, and rigid city
    reconciliations were left out on purpose.**

## Results

Measured 2026-12-21 after ADR 0022.

| Item | Result |
|---|---|
| Profiles | 78 active adult cards; 4 under-21 cards archived |
| Sister counts | Mira 10, Vael 10, Solenne 9, Lyra 9, Shadow 9, Nyth 9, Thessa 9, Witness 9, Ashara 8 |
| Social styles | 43 ambivert, 21 extrovert, 18 introvert |
| Circle size | 2 to 15, mutual edges |
| Ex pairs | Skye/Zoe, Layla/Chelsea, Farrah/Bea |
| Desire | 78 authored on the active adult roster |
| Virgins, 21+ | Esha, Jessi, Nairne |
| Lifestyle class | 39 middle, 21 working, 11 upper middle, 5 wealthy, 5 elite, 1 lower middle |
| Religious upbringing | 12 characters, a minority on purpose |
| Education | 20 completed, 15 current, 22 some, 20 none, 5 dropout |
| MBTI | all 16 types present |
| Accents | 66 distinct; none say `local` |
| XTTS languages | en 62, es 3, de 2, fr 2, zh-cn 2, ar 2, hi 1, cs 1, pt 1, it 1, ru 1 |
| Visual alignment | 59 aligned, 15 lived elsewhere, 4 look differs |
| Review | 78 active still `unreviewed` |
| Identity locks | 47 ready, 31 blocked (4 under-21 archived) |
| Bust baseline (Round 1) | 78/78 rendered & eye-read: 78 large (56 larger, 18 held, 4 null); identity 37 yes / 19 partial / 22 no |
| Bust Round 2 | 41/41 identity recovery, 30/30 side-pole sweep; all `review_status: unreviewed` |
| Pure-side series | 57/57 interim portrait `832x1216` stills; runner now targets `1216x832` for `lean_side` / `all_fours_side` |
| Atlas 32C primary | `rahyndee_james` (`d3789ca`); `eliza_ibarra` excluded from primary and new training sets |
| Veil body target | intended natural, large, heavy teardrop; holistic per-character review queued before locking |

## Bust lanes after Round 1

Measured 2026-12-23 on this workstation. Round 1 stays the 78/78 shared-prompt baseline in [`bust_baseline.md`](bust_baseline.md).

- **Round 2** ([`bust_round2/SUMMARY.md`](bust_round2/SUMMARY.md), ADR [`0034`](../adr/0034-rly-bust-baseline-round2-identity-clause-pin.md) / [`0035`](../adr/0035-rly-lean-side-pole-imf-gate-before-body-lock.md), both **Proposed**): `python scripts/rly_bust_round2.py status` reports `identity_recovery 41/41` and `side_pole_sweep 30/30`. Human HITL is still open.
- **Pure-side series** ([`bust_side_series/SUMMARY.md`](bust_side_series/SUMMARY.md)): `python scripts/rly_bust_side_series.py status` reports `19/19` on `stand_side`, `lean_side`, and `all_fours_side` (`57/57`). Every on-disk PNG is interim portrait `832x1216`. The ADR [`0042`](../adr/0042-rly-bust-kernel-manifest-hardening-and-side-framing.md) runner targets landscape `1216x832` for `lean_side` and `all_fours_side`; `stand_side` stays `832x1216`. Those landscape stills have not been rendered.
- **Atlas roster** ([`atlas_bust_references.md`](atlas_bust_references.md), commit `d3789ca`): `rahyndee_james` is the 32C primary. `eliza_ibarra` is excluded from primary and new training sets.
- **Shared kernel:** ADR [`0041`](../adr/0041-rly-shared-bust-render-kernel.md) and ADR [`0042`](../adr/0042-rly-bust-kernel-manifest-hardening-and-side-framing.md) are **Accepted**. ADR 0042 hardens manifest reuse, still-graph patching, and side framing. It does not close 0034 or 0035.
- **Trigger-only cards:** the 78-card adult roster has **4** trigger-only cards (`Chelsea`, `Cora`, `Raegan`, `Steph`). Round 2 identity recovery covers the 41 drifted cards and therefore only **3 of 4** roster trigger-only cards (`chelsea`, `cora`, `raegan`). `steph` is not in that 41.

### Allowed visual exceptions

The user accepted these as ordinary population patterns.

| Slug | Alignment | Why it stays |
|---|---|---|
| Sable | lived elsewhere | Half-Japanese look, Seattle upbringing, Pacific Northwest English. |
| Farrah | lived elsewhere | Adopted from Slovakia as a baby. American accent. |
| Asha | aligned | Blasian look, Atlanta accent. |
| Jessi | look differs | Rural Mexican village bio. Spanish accent stays. Author look is blonde and blue-eyed. |
| Christine | look differs | Author look is Northern European. Working voice is Seoul English with learned Korean. |
| Trinity, Taliya, Marisol | look differs | Bio and accent follow the lived origin. Coarse card labels such as `latin american` stay on the frozen card and are noted. |

## 2026-12-23 still-recipe diagnosis

Measured 2026-12-23. ADR [`0043`](../adr/0043-rly-still-recipe-knobs-identity-eval-and-xy-matrix.md) records the kernel knobs. [`MODEL_HOSTS.md`](../../MODEL_HOSTS.md) locked the 2026-12-23 RLY host roles: `CyberRealistic_Krea2_V4.0_int8_convrot` as fast daily INT8, `GonzalomoRedefinedFp8` as glam/flagship FP8, and `lustify-v10-krea-turbo-fp8` as stylized/white-wall reserve. Recommended RLY lab core recipe: `832×1216` (`R0`) + `S2` `BetaSamplingScheduler(0.5, 0.7)` + `SplitSigmas(step=3)` (`shift 5.0`) + Realism Engine v3.1 @ `0.6`.

Same-woman leakage on the production stills had four compounding causes:

1. Four active cards (`Chelsea`, `Cora`, `Raegan`, `Steph`) had no `author/01.jpg`. The old plate resolver skipped them (`plate_abstained=True`, `loras=[]`), so those stills rendered un-LoRA'd base weights.
2. Live RLY LoRAs carry **64** `txtfusion` tensors. Production graphs left `include_text_layers=False`, so those 64 tensors were dropped (416/512 loaded).
3. Zone defaults stayed at arm A: `Z1=0` and `Z5=0.2` (`(0.0, 0.8, 1.0, 1.0, 0.2)`).
4. Every bust lane reused the fixed seed `104100`.

Thirty-six `RLY_Thot/*/author/*.jpg` files were misnamed `ftyp` MP4 clips. They were renamed to `.mp4` on 2026-12-23. The reverse map is the session-scratch undo manifest `rly_mp4_rename_2026-12-23/rename_manifest_undo.json`.

`.110` ADR `0027` now exposes the still-graph inputs the kernel must pin: `include_text_layers`, `z1_framing`..`z5_finish`, and telemetry `requested_plate` vs resolved `plate`. Plate fallback is `author/` readable stills → `*.preview.jpg` → root `*.jpeg`/`*.jpg`/`*.png`/`*.webp`. `Chromatic_RLYCharacter` defaults stay at the old arm-A values until a matched-base audit signs off.

**Caveat:** the 3-checkpoint Phoenix A/B (`Lomo v50 FP8` / `Lustify v10 FP8` / `CyberRealistic V4 INT8`) is preliminary evidence only. Lomo's `0_no_lora_base` cell used a `Chelsea R1` still rather than a true `strength=0.0` Phoenix render. Host switch and `E` vs `D` lock stay **Proposed** pending a matched-base rerun and iPad eye sign-off. Do not change `MODEL_HOSTS.md` defaults from that A/B.

Promoted hub tools from ADR 0043: `scripts/rly_identity_eval.py` (cached ArcFace eval) and `scripts/rly_xy_matrix.py` (reusable XY matrix HTML). `scripts/rly_bust_render_kernel.py` `patch_rly_still()` now accepts optional `include_text_layers`, `zones`, and `unet_name`.

## Lab bench methodology

Canonical lab procedure, copy-pasteable pipeline, and the 2026-12-23 Phase 0–3a measurements live in [`BENCH_METHODOLOGY.md`](BENCH_METHODOLOGY.md). Keep `MODEL_HOSTS.md` defaults unchanged until that page's eye-read gate and a matched-base rerun sign off.

## How to use a profile

Read `docs/rly/profiles/{slug}_profile.json`.

- Scene and personality: `personality`, `personality_layers`, `veil_bond`, `mbti`.
- Week and place: `lifestyle`, `lived`.
- Cast a voice: `lived.voice.accent`, `tts_language`, `sample`, `clone_note`, `visual_alignment`.
- TTS lookup: `docs/rly/voice_roster.json`.
- Compare characters: `python scripts/rly_psychometrics.py show {slug}` and `macro`.
- Face lock: `docs/rly/{slug}_identity_lock.json` if the card is lock-ready.
- First-run identity prompt: `docs/rly/prompt_alignments.json`. Use `first_run_prompt`. Keep `veil_prompt` separate until a controlled pass locks the Veil body.

XTTS one-shot, from `D:\.000_CUI`:

```text
TTS\Start_XTTS.bat --text "Todavía estoy aprendiendo la ciudad. No me apures." --language es --speaker-wav voices\ref.wav
```

Use the profile sample and `tts_language`. Put the reference WAV in
`TTS\voices\` when the accent matters. Stop XTTS before a Comfy or
LatentSync queue. Details: [`TTS/README.md`](../../TTS/README.md).

Swedish, Danish, Finnish, Greek, Irish, Jamaican, and similar accents stay
on English synthesis. The clone note names the reference you need.

## Reflective knowledge

Keep these when the next person extends the roster.

1. **Take the cards over on the hub, not on the shelf.** The user kept
   author cards separate because the profiles are the Veil characters.
2. **Existing bios win.** Named colleges, sisters, yachts, dorms, and
   couches stay. Gaps are authored. Creative is allowed. Contradiction is
   not.
3. **One sister, one coin.** Primary is the dominant personality. Tertiary
   is the other side of that sister's coin, not an opposite.
4. **Social edges are mutual.** Circle size follows extraversion. An ex is
   not a current friend.
5. **Age gates desire.** Under 21 stays withheld. A few adults can be
   virgins.
6. **Religion is a minority field.** Most characters have
   `religion_upbringing: null`. A realistic few keep an upbringing.
7. **MBTI and famous names are shorthand.** Inspiration is a public-persona
   flavor. It is not a claim that the character is that person, and it is
   not a clinical type for the real person. Introvert social style keeps an
   I type. Extrovert style keeps an E type.
8. **Accent follows upbringing.** Birthplace is a clue. Residence is a
   clue. The years she actually lived somewhere decide the voice.
9. **Visual alignment is a note, not a law.** Record `aligned`,
   `lived_elsewhere`, or `look_differs`. Do not rewrite the author look to
   force a match.
10. **Present fields are not finished fields.** Validate checks that a
    value exists. It does not check that the value is specific. After a
    bulk author pass, count the template strings.
11. **Christine is the leak test.** If a later emit brings back age 49 or
    the hybrid-aging lore, preserve and canon apply are broken.
12. **Do not invent lock fields.** A blocked card stays unlocked.
13. **Measurement ranges on a profile are prompt filler.** Atlas owns
    measurement math. The identity lock still pins author-card body class.
14. **The intended Veil body is natural, large, heavy teardrop.** It stays
    intended until a controlled prompt pass shows it holds. Host wording
    for that hang is in [`host_bust_prompting.md`](host_bust_prompting.md).
    When a shape LoRA or size slider is loaded, trigger it and keep the
    size words plain.
15. **Scratch author scripts are not the gate.** The gate is
    `author --all`, validate, pytest, and the ADR audit.
16. **Psychometrics are derived.** Rebuild `docs/rly/psychometrics.json`
    after any profile edit. Do not hand-edit the scores.
17. **A filled schema is not a finished person.** After each layer, run
    the five-profile HITL review and add lived-in adjustments before
    calling the roster done.

## Still open

- All 78 active profiles (and all 78 Round 1 `bust_baseline` rows) are `review_status: unreviewed`.
- Overnight Wave C1+C2+C2b de-templated all 78 active profiles (measured 2026-12-21): all 13 template seams are **`0/78`**, P0 contradictions fixed on 16/16 active cards (Winnie archived), Christine leak test green, and `C_pre` mean rose **`0.65 → 0.86`** (`high` 48, `medium` 26, `low` 1 [`steph` 0.53], `below_floor` 3 [`chelsea`, `cora`, `raegan` 0.35 — missing author VLM/bust data]). See [`population_alignment.md`](population_alignment.md) and [`reviews/2026-12-21T2235-five-profile-hitl-review.md`](reviews/2026-12-21T2235-five-profile-hitl-review.md).
- The 2026-12-21 12:26 EST five-profile review queued Mabel, Phoenix, and Jessi (Winnie archived under ADR 0033); all three were upgraded in Wave C1+C2.
- The 2026-12-21 12:30 EST consolidated report ranks P0 contradictions,
  P1 thin cards, and P2 roster-wide template seams (historical 82-card snapshot; skip archived under-21 cards).
- No TTS WAVs have been generated from the voice roster.
- No controlled prompt pass has locked the Veil body target. Host wording is in [`host_bust_prompting.md`](host_bust_prompting.md). The adult sandbox for that pass is [`bust_shelf_lab.md`](bust_shelf_lab.md). The shared-prompt adult slice is complete in [`bust_baseline.md`](bust_baseline.md): all 78 active cards rendered large on the same Aspen lab prompt (identity 37 yes / 19 partial / 22 no; `.80_DBs/rly_bust_baseline/rly_bust_baseline.db` synced). Eye reads stay unreviewed. Visual baselines from Atlas band/cup references are in [`atlas_bust_references.md`](atlas_bust_references.md). Four candidate Moss hang files are still in Downloads and unscored.
- First-run identity prompts are pinned in `prompt_alignments.json` for all 78 active adult cards. The baseline stills are a bust slice, not a locked identity pass.
- Four cards stay trigger-only on the 78-card adult roster: Chelsea, Cora, Raegan, Steph. Round 2 identity recovery includes 3 of those 4 (`chelsea`, `cora`, `raegan`); `steph` is outside the 41 drifted cards.
- ADR 0034 and ADR 0035 stay **Proposed** until human HITL. Round 2 is 41/41 identity recovery and 30/30 side-pole sweep. The 57/57 pure-side series is interim portrait `832x1216`. ADR 0041 and ADR 0042 are **Accepted**. ADR 0043 kernel knobs are in; checkpoint host selection and recipe default (`E` vs `D`) stay **Proposed** pending a matched-base Phoenix rerun and iPad eye sign-off. Lab bench procedure and Phase 0–3a numbers: [`BENCH_METHODOLOGY.md`](BENCH_METHODOLOGY.md). Phase 3b is still pending.
- Annika's trained trigger is `rllyannika`. The filename says `rlyannika`.
- 31 cards remain identity-lock blocked.

## Command card

```text
python scripts/rly_identity_lock.py census
python scripts/rly_identity_lock.py validate --all
python scripts/rly_prompt_alignment.py census
python scripts/rly_prompt_alignment.py validate
python scripts/rly_character_profile.py emit --all
python scripts/rly_character_profile.py author --all
python scripts/rly_character_profile.py validate --all
python scripts/rly_psychometrics.py build
python scripts/rly_psychometrics.py validate
pytest scripts/hub_tests/test_rly_character_profile.py
python scripts/audit_rly_atlas.py --strict
python scripts/audit_adrs.py --strict
python scripts/check_knowledge.py
```

HITL review files live in [`reviews/`](reviews/2026-12-21T2311-rly-bust-baseline-hitl-analysis.md).
Analysis history lives in [`analysis/`](analysis/README.md).
