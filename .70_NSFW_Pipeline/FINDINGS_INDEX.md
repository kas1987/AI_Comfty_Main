# Where findings & learnings live

**This file is the knowledge map** for Matrix Seeding / Pipeline practice.  
Workstation folder scaffold (Chromatic Trees) is separate: [`../CHROMATIC_TREES.md`](../CHROMATIC_TREES.md) — directories only, not grades or recipes.

Knowledge is split on purpose. Use this index — do not dig randomly.

| Trust | Meaning |
|---|---|
| **active** | Current SoT — use for picks |
| **provisional** | Directional; finish the verify pass |
| **stale** | Re-test before trusting |
| **legacy** | History only |
| **noise** | Ignore |

These labels apply to different things; do not compare them as one status scale:

| Status set | What it describes | Values |
|---|---|---|
| Findings registry | Trust / freshness of a registered knowledge surface | `active`, `provisional`, `stale`, `legacy`, `noise` |
| Ethnicity cookbook cards | Recipe evidence maturity; `accepted` means an Evidence Edge keeper | `draft`, `provisional`, `accepted` |
| Discovery Gap Ledger | Work progress or finding disposition | `open`, `in_flight`, `keeper`, `park`, `falsified` |
| This index's row labels | Navigation summaries that may borrow a status from another surface or describe process state | Read the linked source for the owning status |

Use the status set owned by that surface. This index is a map, not a second status authority. For example, a ledger `keeper` is a finding disposition; it does not by itself make a registry surface `active`.

| Layer | What it answers | Open |
|---|---|---|
| **Glossary** | What words mean | [`CONTEXT.md`](CONTEXT.md) |
| **Data reliance** | SoT vs redundant (Atlas files, DBs, Hub, Vite, Comfy) | [`DATA_RELIANCE.md`](DATA_RELIANCE.md) |
| **Cockpit** | Walkthrough + panes | Hub `:8791` (`Start_Matrix_Stack.bat`) |
| **Batch closeout** | Reconcile outcomes, preserve evidence, promote conclusions, and pick the next slice | [`manual_analysis/EVIDENCE_CLOSEOUT.md`](manual_analysis/EVIDENCE_CLOSEOUT.md) |
| **Cookbooks** | How we prompt (keepers) | `manual_analysis/cookbooks/{body,detail,eth}/` |
| **Matrices + GRADES** | What we tested | `manual_analysis/matrices/*/GRADES.md` |
| **Research** | Community / docs digests | `agents/research/*.md` |
| **Ops DBs** | What we ran | `db/miga.db` · `.80_DBs/seed_library.db` · `.80_DBs/run_index.db` |
| **Registry** | Trust + last_verified | [`library/findings_registry.json`](library/findings_registry.json) → `python scripts/findings_status.py` |

**Confidence path:** research (provisional) → matrix + GRADES → promote keepers into cookbooks + `CONTEXT.md` same day → mark active here. Chat is not a store.

Machine registry: [`library/findings_registry.json`](library/findings_registry.json)  
Status report: `python scripts/findings_status.py`

---

## Discovery loop (bare → category → seeds)

Directional alignment, not perfection. One axis at a time. Stop when the map updates — avoid rabbit holes.

**Whole Matrix · workhorse `crp_v17` · grade-before-next · ledger SoT:** [`manual_analysis/DISCOVERY_GAP_LEDGER.md`](manual_analysis/DISCOVERY_GAP_LEDGER.md). Default boards are v17-only; when a ledger row is `needs_triad`, use the [current Screening Triad](#screening-triad). Session pointer: [`manual_analysis/HANDOFF_TOMORROW.md`](manual_analysis/HANDOFF_TOMORROW.md).

| Step | Question | Board / tool | Done when |
|---|---|---|---|
| **0. Shell** | Identity-only POS + family quality + short NEG | Shared L0 shell (`1girl, 25, fair skin, woman` · nude standing · bedroom) | Shell frozen for the ladder |
| **1. Bare profile** | What does each ckpt emit with almost no body text? | [`checkpoint_bare_prior`](manual_analysis/matrices/checkpoint_bare_prior/) (3/4) → [`checkpoint_bare_views`](manual_analysis/matrices/checkpoint_bare_views/) (front/side/back/cowboy/portrait) | Soft size / silhouette / hang lean stable across seeds **and** views; face = cast note only |
| **2. Category delta** | Does +1–2 words move the prior? | First category: [`silhouette_word_ablation`](manual_analysis/matrices/silhouette_word_ablation/) (A0 bare vs slim/curvy/hips/…) | Keepers + dead words in GRADES; promote into `cookbooks/body/` |
| **3. Seed explore** | Is the lean seed-stable, or one lucky seed? | Expand lock.seeds (or Seed Library `checkpoint_prior` / `base`) on **keepers only** | Same directional claim holds on 3–5 seeds |
| **4. Next category** | Soft → hang → hip → acts → eth → camera → detail → lived-in | Thin v17 board from gap ledger | One category per board; no soup; ledger row closed |

**Rules**

- Grade before the next step; chat is not the store.
- Do not mix Soft Size into silhouette, or eth into bare views.
- Seed grids are **variance probes** after the prior locks — not identity.
- After keepers: update this index row + cookbook + **gap ledger** same day.

**Now (2026-10-05):** Soft Size edge · hang/hip keepers · fantasy peek · dense eth Triad · **Detail Triad ladder G20–G24 + CARD C1–C3 queuing**. Machine-verification priorities and evidence gaps → [`manual_analysis/DISCOVERY_GAP_LEDGER.md`](manual_analysis/DISCOVERY_GAP_LEDGER.md). No finding is gated on human review.

### Screening Triad

This is the current checkpoint comparison set for Discovery rows marked `needs_triad` (NSFW live hosts):

- **CRP v17** — cast/acts · **loop workhorse**
- **CRP v18** — Soft-punch · default char LoRA / Kira likeness gen host
- **Perfection ILXL** — soft-real

**Out:** Yogi (optional Soft only) · **PR23** · **ponyRealism ULTRA** · Ultra BSY · Lucent · Cyber · RealVis · epiC · bigLove.

This is the NSFW specialist lane within the unified ComfyUI program. Do not substitute GameArt `women_specialist` (PR23/ULTRA in `PIPELINE_CHECKPOINTS.json`) for NSFW checkpoint roles; the same checkpoint can behave differently by task. Char LoRA train pin: CRP v18 ([LoRA Lab training guide](../../.000_AI_LoRA_Lab/docs/training/README.md)).

---

## Start here (live)

| Need | Open | Status |
|---|---|---|
| Whole-Matrix gap ledger (loop SoT) | [`manual_analysis/DISCOVERY_GAP_LEDGER.md`](manual_analysis/DISCOVERY_GAP_LEDGER.md) | active (process) |
| Checkpoint cookbooks (per-ckpt PLAYBOOK + GRADE) | [`manual_analysis/cookbooks/checkpoints/`](manual_analysis/cookbooks/checkpoints/) · Triad `crp_v17` · `crp_v18` · `perfection_ilxl` | active reference; new visual claims provisional |
| LoRA cookbooks (per-family train / prompt / grade) | [`manual_analysis/cookbooks/lora/`](manual_analysis/cookbooks/lora/) · `pony` · `illustrious` · `sdxl` | active reference; Kira epoch pick open |
| Session handoff | [`manual_analysis/HANDOFF_TOMORROW.md`](manual_analysis/HANDOFF_TOMORROW.md) | active |
| Matrix Seeding walkthrough / cockpit | `python scripts/matrix_seed_hub.py serve` (`:8791`) | active (ops) |
| GameArt checkpoint lanes / scores | `ComfyUI-Art/library/` + `Models/WORKING_MODEL.md` | active |
| LoRA catalog (Art + NSFW) | `ComfyUI-Art/library/loras.json` + `LORA_LIBRARY.md` + `lora_stacks.json` (Hub LoRAs pane) | active |
| NSFW checkpoint lanes / historical PeriodFocus scores | `.70_NSFW_Pipeline/library/` | active |
| Meta personas / acts | `D:\.101_Persona_Metadata_Atlas` + `ATLAS.md` | active |
| Meta↔Micro tag maps | `.01_Taxonomy/contracts/` | active |
| Live run evidence | `db/miga.db` | active (ops) |
| Prompt strip / CLIP token budget (eth kneel) | `agents/research/2026-10-03-prompt-token-economy-and-focus.md` + `…-eth-kneel-prompt-strip-ladder.md` | provisional (run ladder to verify) |
| Repro eth strip matrix (thin L0/L1) | `manual_analysis/matrices/eth_strip_focus/` + `scripts/run_focus_matrix.py` | provisional |
| Bare eth baseline (15 cards, BSY) | `manual_analysis/matrices/eth_bare_baseline/` → `_OUT/matrix/eth_bare_baseline_L0_bare_eth/` | provisional (grade) |
| Character consistency (prompt / seed / Char LoRA) | `agents/research/2026-10-03-character-consistency-across-sweeps.md` + `…-character-consistency-local.md` | provisional |
| Fluid Act replay (ropes, coverage, mid-flight) | [Fluid Act playbook](../../.000_AI_LoRA_Lab/docs/training/FLUID_PLAYBOOK.md) · `db/fluid_acts.db` | provisional |
| SDXL/Comfy field guide (res buckets, samplers, LoRA bands) | `agents/research/2026-10-03-civitai-sdxl-comfyui-field-guide.md` (raw: `_per_Gemini/10-3-26`) | provisional |
| Eth keyword classes (nationality > skin > hair; no “mixed”) | `agents/research/2026-10-03-ethnicity-prompt-keywords-community.md` | provisional |
| Bare eth skinlock verify (cat + 1 skin, no opp NEG) | `manual_analysis/matrices/eth_bare_skinlock/` (mean **8.3**; Black recovered) | provisional (graded) |
| Bare eth skinlock top ckpts (ultra / v23 / IL; BSY reuse) | `manual_analysis/matrices/eth_bare_skinlock_top5/` (means **8.3 / 8.1 / 8.1**; BSY still best all-card eth) | provisional (graded) |
| Latina SA prompt variants (15× country/geo/tattoo/dance) | `manual_analysis/matrices/eth_latina_sa_prompt/` × ultra_bsy + pony_ultra | provisional (review) |
| Latina SA weighted arms (POS-w / +NEG / +NEG-w) | `manual_analysis/matrices/eth_latina_sa_weighted/` (means **~7.9**; Colombia flat; Brazil A keeper) | provisional (graded) |
| Latina new ckpts screen (CRP v17/v18, BSY Pony 6.5, epiC) | `manual_analysis/matrices/eth_latina_new_ckpts/` (v17 best; Colombia→SA/Pacific drift) | provisional (graded) |
| Full skinlock eth × new ckpts (15×3 Pony; epiC paused) | `manual_analysis/matrices/eth_bare_skinlock_new_ckpts/` (means **8.2 / 8.0 / 7.8**; v17 best) | provisional (graded) |
| Eth scene probe (soft cards off-beach) | `manual_analysis/matrices/eth_scene_probe/` (JP/EE recover; Colombia/SEA sparse stays) | provisional (graded) |
| Triad ETH L0 basis (dense + full-natural floor) | [`manual_analysis/matrices/eth_triad_basis/`](manual_analysis/matrices/eth_triad_basis/) — historical read: EE/JP/US hold; BR curly; Soft ckpt-owned | provisional (no accepted visual evaluator currently available) |
| Type corners Triad (Soft L0b) | [`manual_analysis/matrices/type_corners_triad/`](manual_analysis/matrices/type_corners_triad/) — bust → directional; slim/hip draft | provisional (graded) |
| Slim Soft-floor / no-slender | [`type_slim_softfloor_triad`](manual_analysis/matrices/type_slim_softfloor_triad/) · [`type_slim_noslender_triad`](manual_analysis/matrices/type_slim_noslender_triad/) — slender fights medium | keeper finding |
| Hip Soft-quiet / side / profile act | [`type_hip_softquiet_triad`](manual_analysis/matrices/type_hip_softquiet_triad/) · [`type_hip_side_triad`](manual_analysis/matrices/type_hip_side_triad/) · [`type_hip_profile_act_triad`](manual_analysis/matrices/type_hip_profile_act_triad/) — camera-only side lock falsified; act profile pose works but pear remains parked; see G11–G12 grades and ledger | park |
| Evidence follow-up (automated verification) | [`manual_analysis/DISCOVERY_GAP_LEDGER.md`](manual_analysis/DISCOVERY_GAP_LEDGER.md) | active |
| Detail Triad ladder | hair · style · piercings · tattoos · clothes — G20–G24 | in_flight |
| CARD refine Triad | [`kira_cast_triad_v2`](manual_analysis/matrices/kira_cast_triad_v2/) · [`kay_cast_triad_v2`](manual_analysis/matrices/kay_cast_triad_v2/) · [`maja_livedin_triad`](manual_analysis/matrices/maja_livedin_triad/) | in_flight |
| Breast cup ladder (B→G anatomy) | `manual_analysis/matrices/breast_cup_ladder/` (ultra+CRP; **DD = edge**; F/G usually too large) | accepted (working ceiling) |
| Breast cup ladder + LargeBreasts LoRA | `manual_analysis/matrices/breast_cup_ladder_lora/` (Yogi@0.6: B holds; soft≈cup; DD+ heavier, F/G not fixed) | provisional (graded) |
| Breast size LoRA screen (TigOl vs Yogi) | `manual_analysis/matrices/breast_lora_screen/` (TigOl≈Yogi: B holds, DD+ over edge, F/G not fixed) | provisional (graded) |
| Breast hang shape (D/DD/F × pendulous/teardrop) | `manual_analysis/matrices/breast_hang_shape/` (kneel/tank hang OK; stand weak; weight melts; XOR subtle) | provisional (graded) |
| Breast hang + Yogi + new seeds/eth | `manual_analysis/matrices/breast_hang_lora_seeds/` (LoRA wins eth/sharpen; hang weaker; DD edge; last cup board) | provisional (graded) |
| Soft Size Ladder (no cup letters) | `CONTEXT.md` — small/medium/large/very large (+ enormous/gigantic specialty); cup letters retired for new boards | settled |
| Checkpoint bare prior (L0 shell × 6 ckpts × multi-seed) | `manual_analysis/matrices/checkpoint_bare_prior/` + [`GRADES.md`](manual_analysis/matrices/checkpoint_bare_prior/GRADES.md) — lean/small→medium/firm priors locked (3/4 only) | provisional (graded) |
| Checkpoint bare views (L0 atlas: front/side/back/cowboy/portrait) | [`manual_analysis/matrices/checkpoint_bare_views/`](manual_analysis/matrices/checkpoint_bare_views/) — body prior holds; bigLove retired from ladder | provisional (graded) |
| Discovery loop (bare → category → seeds) | this file § Discovery loop · use the [current Screening Triad](#screening-triad) only when a ledger row is `needs_triad` | active (process) |
| Body silhouette token economy (Civitai) | `agents/research/2026-10-05-body-silhouette-token-economy-civitai.md` — community Checkpoint tags vs Aurora | provisional |
| Civitai prompt-parts lexicon (Cam/Subject/Act/Quality/NEG) | [`agents/research/2026-10-05-civitai-prompt-parts-lexicon.md`](agents/research/2026-10-05-civitai-prompt-parts-lexicon.md) — Pony score/`1girl` vs SDXL `photograph`/`woman`; SFW = clothing + NEG nude | provisional |
| Silhouette word ablation (+1 word vs bare) | [`manual_analysis/matrices/silhouette_word_ablation/GRADES.md`](manual_analysis/matrices/silhouette_word_ablation/GRADES.md) — keepers: thick thighs · athletic · slender · wide hips; hourglass prop-fail | provisional (graded) |
| Silhouette keeper seed expand | [`manual_analysis/matrices/silhouette_keeper_seeds/`](manual_analysis/matrices/silhouette_keeper_seeds/) — A0+keepers × 5 seeds × pair | provisional (queueing) |
| Soft Size thin (Ladder words on lean prior) | [`manual_analysis/matrices/soft_size_thin/`](manual_analysis/matrices/soft_size_thin/) — graded; Cyber hist. | provisional |
| Soft Size edge (L0b stack) | [`manual_analysis/matrices/soft_size_edge/`](manual_analysis/matrices/soft_size_edge/) — keeper POS; pair CRP17+Yogi; Cyber > Lucent hist | provisional keeper |
| Lucent fault survey | [`manual_analysis/matrices/lucent_fault_survey/GRADES.md`](manual_analysis/matrices/lucent_fault_survey/GRADES.md) — **out of Triad** (tan-line prior) | accepted (out) |
| Yogi / BSY Pony v6.5 fault survey | [`manual_analysis/matrices/yogi_fault_survey/GRADES.md`](manual_analysis/matrices/yogi_fault_survey/GRADES.md) — **preferred BSY**; fitness prior + Soft punch; kneel wander | provisional keeper |
| Type Book coverage map | [`manual_analysis/characters/types/TYPE_COVERAGE_ROLLUP.md`](manual_analysis/characters/types/TYPE_COVERAGE_ROLLUP.md) · loud pass falsified | provisional |
| Type coverage loud (Checkpoint keepers) | [`manual_analysis/matrices/type_coverage_loud_board/GRADES.md`](manual_analysis/matrices/type_coverage_loud_board/GRADES.md) — drafts not promoted | falsified (promote) |
| Body calib (size boost + pose + Aurora Q) | `manual_analysis/matrices/body_calib/` + cookbooks [`body/`](manual_analysis/cookbooks/body/) — L0 Ultra: bare size words ≈ medium (falsified edge); L0b/L1/L2/L3 in flight | provisional (live) |
| Body prompting recipe / Aurora Q tags | `manual_analysis/cookbooks/body/RECIPE.md` + `AURORA.md` + `AURORA_BODY_SCHEMA.json` | provisional |
| Camera angles / framing coverage | `manual_analysis/matrices/camera_angle_board/` + `cookbooks/body/CAMERA.md` | provisional (graded keepers) |
| Seed Library (purpose tags + usage) | `D:\.000_AI\.80_DBs\seed_library.db` · `scripts/seed_library.py` · `CONTEXT.md` Seed Library | active (ops) |
| Run Index (`miga_run_id` + grade links) | `D:\.000_AI\.80_DBs\run_index.db` · `scripts/run_index.py` · auto via `hub_indexes` | active (ops) |
| Detail axes (makeup/pierce/hair/expr/action/…) | `manual_analysis/matrices/detail_axes_board/` + `cookbooks/detail/` | provisional (queued) |
| Style axes (body type/tattoo/wet/scene/clothes/nails) | `manual_analysis/matrices/style_axes_board/` + `cookbooks/detail/TAXONOMY_COVERAGE.md` | provisional (graded) |
| Extras axes (deep makeup/hair/expr/focus/outdoor/bottom) | `manual_analysis/matrices/extras_axes_board/` | provisional (graded Ultra+CRP; outdoor + wide-hips keepers) |
| Remain axes (skin/hair length/pose/pierce/soft expr/nails) | `manual_analysis/matrices/remain_axes_board/` | provisional (graded; no act lane) |
| Tail axes (bbw/covering/colored hair/eyes) | `manual_analysis/matrices/tail_axes_board/` | provisional (Ultra graded; CRP draining) |
| Retry axes (weighted fails) | `manual_analysis/matrices/retry_axes_board/` | provisional (graded: OS/balayage/dark@1.45; septum/shy dead) |
| Taxonomy coverage ledger | `manual_analysis/cookbooks/detail/TAXONOMY_COVERAGE.md` | live — B re-run + C fill gaps; acts deferred |
| Fill axes (re-run + gaps) | `manual_analysis/matrices/fill_axes_board/` | provisional (Ultra graded; CRP draining) |
| Expand axes (loud gaps only) | `manual_analysis/matrices/expand_axes_board/` | provisional (Ultra draining) |
| LoRA basis (skin/body/realism/archetype) | `manual_analysis/matrices/lora_basis_board/` | provisional (graded → `LORA_BASIS.md`) |
| LoRA basis cookbook | `manual_analysis/cookbooks/detail/LORA_BASIS.md` | live |
| Lived-in Triad v1 (30×3 size weights) | `manual_analysis/matrices/lived_in_30_triad_board/` | provisional (graded — CRP18 size too much) |
| Lived-in Triad v2 (soft size + clothes lock) | `manual_analysis/matrices/lived_in_30_triad_v2_board/` | provisional (graded — clothes win; phone open) |
| Lived-in size mix (v18 cue probe) | `manual_analysis/matrices/lived_in_size_mix_board/` | provisional (graded spot — park weights) |
| Session handoff | `manual_analysis/HANDOFF_TOMORROW.md` | active (ops) |
| Screening Character Library (Maja first pack) | `manual_analysis/characters/` · [`maja_lewandowska`](manual_analysis/characters/maja_lewandowska/) · CARD = Reproduction Card | provisional (active) |
| Atlas → Reproduction Card bridge | `scripts/atlas_character_bridge.py` + [`AURORA_CHECKPOINT_BRIDGE.json`](manual_analysis/cookbooks/body/AURORA_CHECKPOINT_BRIDGE.json) · pilots [`kay_lovely_2`](manual_analysis/characters/kay_lovely_2/) · [`kira_queen`](manual_analysis/characters/kira_queen/) | provisional |
| Ethnicity Cookbooks (per-card L0/L1 JSON) | `manual_analysis/cookbooks/eth/` ([INDEX](manual_analysis/cookbooks/eth/INDEX.md); 8 provisional / 7 draft) | provisional |
| Eth density map (dense Euro/EA/US-Black; sparse Andean LatAm → SA/Pacific basin) | `manual_analysis/cookbooks/eth/DENSITY.md` | accepted (working model) |
| Golden pose/eth heat-map | `manual_analysis/matrices/ee_pose_bg_seeds/` — **paused** until body recipe locks | paused |

---

## Map by layer

```text
POLICY / LANES
  Models/WORKING_MODEL.md          Art policy
  ComfyUI-Art/library/*            Art findings SoT (scores + notes)
  .70_NSFW_Pipeline/library/*           NSFW findings SoT (provisional)

CONTRACTS
  .01_Taxonomy/contracts/*         Bridge + registry hashes
  ATLAS.md                         Persona integration

OPS EVIDENCE (not curated conclusions)
  db/miga.db                       runs + scores (authoritative)
  manual_analysis/sweeps/*/        batch closeouts keyed to Miga IDs; reconcile runs and preserve raw evidence
  manual_analysis/sweeps/ARCHIVE_EVIDENCE_MAP.md  archive lane audit + recovery priorities
  ../.80_DBs/seed_library.db       seed purpose tags + counts
  ../.80_DBs/run_index.db          miga_run_id join + grade pointers
  db/gen_intelligence.db           auto correlations (STALE — low-n)
  db/mastery.db                    gold loop (no gold yet)

COOKBOOKS / PROMPT PRACTICE (promote keepers here)
  manual_analysis/cookbooks/eth/   eth L0/L1 cards + DENSITY.md
  manual_analysis/cookbooks/body/  Soft Size + hang + Aurora Q + CAMERA.md
  manual_analysis/cookbooks/detail/ taxonomy coverage + LORA_BASIS
  manual_analysis/HANDOFF_TOMORROW.md  session pick-up

HUMAN / NARRATIVE (re-verify before reuse)
  archive/.01_OUT/ethnicity_sweep/REVIEW_NOTES.md
  archive/.01_OUT/act_sweep/scores.json
  agents/research/*.md             digests — promote only after local verify
  agents/NSFW_LIQUID_RENDERING_BEST_PRACTICES.md

HUB SESSION ARCHIVE
  .000_AI/.agents/learnings/       process learnings (promote keepers)
  .000_AI/.agents/council|plans    pre/post-mortems
  .000_AI/.agents/FINDINGS_LOG.md  NOISE — empty iteration spam

LEGACY / IGNORE FOR PICKS
  db/generations_tracker.db
  db/character_memory.db
  AI_REVIEW_HUB/                   prefer new NSFW scoreboard
  agents/results/performer_*       curation lists, not scores
```

---

## How to verify & update

### After an Art scoring pass
1. Score challenges → ingest `checkpoint_library.py all`
2. Append notes: `checkpoint_library.py note --id …`
3. Confirm `ComfyUI-Art/library/checkpoints.json` and its generated `PIPELINE_CHECKPOINTS.json` mirror still match
4. `findings_status.py` → `art_checkpoint_library` stays **active**

### After an NSFW scoring pass
1. `queue_nsfw_challenges.py` → persist manifests, run IDs, and artifacts; VLM scores remain unsupported for current visual findings. Matrix **Selects** (1–2 per set) are HITL `PICKS.json`; `matrix_selects.v1` is a candidate ranker only (`manual_analysis/cookbooks/selects/SELECTS.md`)
2. Update `library/checkpoints.json` averages / status (`active` vs `archived`)
3. Append one-line conclusions to `library/findings.jsonl` (create if missing)
4. Refresh `library/LIBRARY.md`
5. Set registry `nsfw_checkpoint_library.last_verified` + status **active** when full suite done

### When an old note looks useful (ethnicity REVIEW_NOTES, research MD, gen_intelligence)
1. Re-run a **small** batch only to reproduce and preserve exact manifests, run IDs, and outputs
2. Do not use VLM/local scorer output to confirm visual claims; no human fallback
3. Keep any resulting appearance claim provisional until a trustworthy non-human evaluation method is available
4. Never silently edit April notes into “truth” without evidence

### After a body / Soft Size / Aurora calib phase
1. Queue the **next** phase before grading (GPU stays fed)
2. Write grades into `manual_analysis/matrices/body_calib/GRADES.md`
3. Promote keepers the same day → `cookbooks/body/RECIPE.md` (+ `AURORA.md` if silhouette)
4. Update `CONTEXT.md` glossary if a term’s meaning changed
5. Refresh `HANDOFF_TOMORROW.md` + this index row; registry `body_cookbooks.last_verified`

### Taxonomy / Atlas vocab
```powershell
python scripts/taxonomy_compat_check.py
```

---

## Stale hotspots (as of 2026-10-02)

| Surface | Why stale | Next verify |
|---|---|---|
| `gen_intelligence.db` | Auto findings, often n=1, May VLM stack | Historical lead only; do not treat as current visual evidence |
| `mastery.db` | gold_library empty | Run mastery loop or retire candidates |
| ethnicity `REVIEW_NOTES.md` | Apr PMP6 + tattoogirls stack; run/artifact IDs not mapped; retrospective lead only ([closeout](manual_analysis/sweeps/ethnicity_sweep_legacy_pmp6/BATCH_retrospective_20260428.md)) | Re-test selected failures on current BSY path with exact Miga/artifact linkage |
| act sweep `PRODUCTION_LOCKS.json` | Apr PMP6 grades/seeds/prompt notes exist, but `scores.json` is null; 24 May workflow/output/Miga links recovered, not linked to Apr review | Reconcile April reviewed artifacts or re-run a held-out confirmation; see [archive map](manual_analysis/sweeps/ARCHIVE_EVIDENCE_MAP.md) |
| ethnicity BSY / LoRA combo archives | PNG/workflow collections without review records or Miga batch tags | Locate surviving review or leave artifact-only; see [archive map](manual_analysis/sweeps/ARCHIVE_EVIDENCE_MAP.md) |
| `agents/research/*` | Pre-Oct challenge/VLM workflow | Promote only claims that pass today |
| NSFW library | Smoke scores only | Full 8×8 challenge ingest |

---

## Rule

**Chat is not a findings store.**  
If it matters tomorrow, it goes in an **active** write_target above, then `findings_status.py` shows it as fresh.
