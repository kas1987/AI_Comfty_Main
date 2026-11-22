# .70_NSFW_Pipeline

NSFW specialist sub-pipeline in the unified ComfyUI program: queues image generations, records what was requested, and evaluates results. Difficult NSFW workflows define the program-level mastery bar.

## Language

**Generation Run**:
One image request: checkpoint, LoRA stack, positive prompt, negative prompt, seed and sampler settings, plus its outcome. Retained by the run store for its runtime.
_Avoid_: job, prompt (ambiguous with prompt text), generation

**Sweep**:
A set of Generation Runs that share a session name and vary along declared axes (acts, seeds, LoRA combos, checkpoints).
_Avoid_: batch, matrix, session (the session name only tags a Sweep)

**Score Evidence**:
A recorded image assessment with evaluator/source, criteria, model or tool version, and revision. Historical human-origin records remain attributed as historical evidence. A Meter is a file measurement, not a visual claim. A Checklist is not Score Evidence. Only a human Grade is new Score Evidence. Run or configuration evidence alone cannot establish image appearance. A score alone does not certify a golden seed.
_Avoid_: unversioned visual judgments; calling preference ranking a quality score; treating a Meter or a Rank as a Grade

**Sheet**:
One comparison of the same shots across one or more render columns, each shot paired to an author still. One column may be the baseline. A Sheet does not mix prompt regimes.
_Avoid_: XY as a name for any grid; ranking across Sheets

**Meter**:
A measurement of a file: face cosine, layout distance, luminance, clipping, saturation, or sharpness. Citable as a fact about that file.
_Avoid_: calling a Meter a score; a VLM supplying a Meter

**Checklist**:
A vision model's pass or fail on visible items for one cell of a Sheet. Never Score Evidence.
_Avoid_: treating Checklist notes as appearance facts

**Rank**:
An ordering of columns by Meters inside one Sheet. Not a Grade.
_Avoid_: ranking across Sheets; calling a Rank quality

**Grade**:
Score Evidence written by a person. It may cite Meters and may disagree with a Rank. A tool must not write a Grade.
_Avoid_: auto-promoting a Rank; a Checklist standing in as a Grade

**Atlas Target-Fit Review**:
A Score Evidence assessment of a completed image against the Atlas/Aurora/Checkpoint snapshot pinned to that same Generation Run. Evidence stores the snapshot hash and output path in `run_scores.artifacts`; it assesses the rendered image and does not revise Atlas facts. No human review, VLM, or local scorer is an accepted new evaluator at present, so new target-fit image claims remain unevaluated.
_Avoid_: scoring face identity without reference images; rewriting the pinned target; treating a visual estimate as a measured body metric

**Matrix Seeds Out**:
The live ComfyUI image output root at `D:\.000_AI_Studio_Lib\media\.01_StudioShoot`. `.20_Matrix_Seeds/_OUT/` and `archive/.01_OUT/` are history only. The old `.20_Matrix_Seeds/keepers/` exemplar tree no longer exists and nothing recreates it; `.20_Matrix_Seeds/char_lora_datasets/` remains the char-LoRA export root and reappears on export. Retention policy: `manual_analysis/RETENTION.md` — delete superseded matrix sessions after grade; do not archive every board.
_Avoid_: ComfyUI-Art/output (retired as the live root); treating every PNG as permanent evidence

**Prompt Recipe**:
Named prompt parts (quality, subject, act, camera, negatives) that render to the positive and negative strings for a Generation Run. Parts are stored on the run record so they need not be re-parsed from text.
_Avoid_: prompt string, prompt template

**Seed**:
An integer noise seed plus a role: `baseline` (established reference), `screening` (fixed comparison), `confirmation` (held-out evaluation), `candidate_golden` (uncertified), `grid` (variety across a sweep), or `golden` (earned by mastery). Only the mastery module may promote a seed to golden.
_Avoid_: bare int without role; treating rgthree or Inspire Pack UI seeds as golden

**Seed Library**:
Catalog of integer seeds with purpose categories (Base, Type, Face, Bust, Soft Size, Hang, Style, Act, Eth, Checkpoint Prior, Other) and usage counts synced from miga. Lives at `D:\.000_AI\.80_DBs\seed_library.db`. Categories are multi-tag and separate from Seed Role. CLI: `scripts/seed_library.py`.
_Avoid_: putting Base/Type/Eth into Seed Role; treating the library as a second run store (miga stays authoritative for Generation Runs)

**Run Index**:
Thin join layer keyed on `miga_run_id`: seed, checkpoint, matrix_id, output path, plus optional grade pointers (`miga_score`, `grades_md`, `manual_pack`, …). Lives at `D:\.000_AI\.80_DBs\run_index.db`. Does not store grade prose — links out. Keeps Seed Library clean. CLI: `scripts/run_index.py`. Mirrors Miga status and output changes at queue acceptance and terminal completion/failure; full sync remains the repair path.
_Avoid_: stuffing GRADES.md bodies into Seed Library or Run Index; inventing a second run store; relying on PNG chunks for matrix_id / seed_categories (PNG is recovery only via `run_record.recover_from_png`)

**Run Record**:
The authoritative stored Generation Run, written at queue time in its runtime-owned store. PNG metadata is recovery only when no row exists.
_Avoid_: treating PNG chunks or `gen_intelligence.run_metadata` as the primary store

**Run Completion Reconciliation**:
Match a nonterminal Miga run to its exact ComfyUI prompt ID after that ID leaves the live queue and appears terminal in recent ComfyUI history; persist the returned output path and status, then refresh the Run Index projection. Queue depth alone does not prove a run completed. `scripts/reconcile_miga_runs.py` reports candidates by default; the Hub monitor applies exact matches while the Hub is running.
_Avoid_: marking every old `running` row completed; guessing a run from its name or image filename; treating the Run Index as authoritative

**Subject Context Snapshot**:
An optional, run-pinned compilation of an explicitly selected Atlas profile, its current derived Aurora metrics, the matching Checkpoint Taxonomy adapter, and shared ComfyUI model-file availability. Stored in the Miga Run Record metadata with source hashes and capture time; no fourth source of truth or sibling database. The Atlas prompt lock fills the subject only when the Seed Matrix subject is blank; Aurora classifications remain grading/context data, never prompt tokens. Generated-image observations remain separate Score Evidence.
_Avoid_: silently selecting a persona; treating a generated image as Atlas ground truth; assuming a missing Checkpoint adapter has been applied

**Prompt Exercise**:
One hypothesis under test: a locked Prompt Recipe, checkpoint, LoRA stack and screening Seed, with exactly one varying axis. Expands into Generation Runs tagged with `exercise_id`.
_Avoid_: open-ended sweep; varying multiple axes in one exercise

**Evidence Edge**:
A directed claim that changing one node (recipe part, LoRA, checkpoint) moves a trait, backed by a Prompt Exercise and Score Evidence. Status is proposed, accepted, rejected, or needs_more_n. Only accepted edges feed curated findings.
_Avoid_: treating auto-correlations alone as findings

**Matrix Seeding Hub**:
Local cockpit for walking the Matrix Seeding loop: glossary, contracts, findings index, progress chips, scratch notes, LoRA guidance, and the Prompt Exercise board. Served by `scripts/matrix_seed_hub.py`; notes live in `db/hub_notes.db` and are not curated findings.
_Avoid_: a second glossary or findings store; treating hub notes as SoT

**LoRA Role**:
How a LoRA enters a Generation Run stack: `base` (screening), `act` (only when Prompt Recipe act matches `pairs_with`), `fluid`, `style`, `utility`, or `avoid`. Catalog fields live in `ComfyUI-Art/library/loras.json`; named stacks in `lora_stacks.json`.
_Avoid_: stacking act LoRAs on every screening run; varying act text and act LoRA in the same Prompt Exercise

**Seed Matrix**:
A Hub-composed batch: locked checkpoint, LoRA stack, and Prompt Recipe, then a seed list (screening or grid) times at most one optional axis. Built as Generation Runs (optional Prompt Exercise); workflows written under Matrix Seeds Out; queue only after local ComfyUI-Art is ensured.
_Avoid_: multi-axis checkpoint×LoRA×seed matrices in one click; remote ComfyUI

**Matrix Reviewer**:
Vite React library UI for browsing completed Generation Runs: hero filmstrip plus a checkpoint-family × facet grid (act, ethnicity, type, session, exercise). Talks only to the local Matrix Seeding Hub (`/api`, `/media`); Hub resolves images from Matrix Seeds Out then `archive/.01_OUT/`. Source under `tools/matrix-reviewer/`; Hub serves built assets at `/reviewer/`.
_Avoid_: scoring or exercise editing inside the Reviewer; forking aurora-viewer; inventing missing ethnicity labels with AI

**Selects**:
One or two keepers per Matrix set (a camera phase, pose, or hang arm — not the whole board). Gold is HITL `PICKS.json` beside the matrix. A VLM may emit the same JSON as a candidate ranker; it is not Score Evidence and does not write Miga.
_Avoid_: 1–5 quality scores; auto-merging VLM picks into findings; picking a disqualified extra-person frame

**Manual Analysis Pack**:
A folder under `manual_analysis/packs/` for interactive ComfyUI prompt work: CARD/RECIPE/RUNLOG, optional API graph copies, and Easy/Standard/Advanced UI templates. Separate from Hub Generation Runs; combine later only by explicit Hub note or Evidence Edge (`source_lane` manual|hub).
_Avoid_: writing browser stars into `miga.db`; treating a Manual Pack as a Prompt Exercise

**Ethnicity Cookbook**:
A machine-readable per-card eth prompt practice file under `manual_analysis/cookbooks/eth/<key>.json` (L0 skinlock + L1 weighted recipes, do/don’t, evidence links). One key per ethnicity card (`jamaican` replaces `mixed_bw`). Index and schema live beside the JSON.
_Avoid_: treating cookbooks as a second SoT for full sweep CHARACTERS body fluff; copying family quality prefixes out of `nsfw_ethnicity_prompt_guidance.json`

**Eth Density Map**:
A working heat map of which ethnicity cards these photoreal/Pony checkpoints render reliably (dense) versus sparsely. Dense today: East Euro/Nordic, East Asian, American Black, Jamaican, Indian, Brazil-via-curly. Sparse: Andean/Colombian Latina, which collapses into a South Asian / Pacific / ME basin. Recorded in `manual_analysis/cookbooks/eth/DENSITY.md`.
_Avoid_: treating sparsity as a defect to burn endless matrix budget on; confusing density with moral ranking of eth cards

**Soft Size Ladder** (preferred — no cup letters):
Prompt with size adjectives only. Working band: **small → medium → large → very large** (edge). Specialty only: enormous / gigantic (+ heavy). Neg XOR the far side of the ladder (e.g. small negates enormous/gigantic/hyper; very large negates flat/small/tiny). Cup letters (B–G) are retired for new matrices — they did not outperform soft words once a breast LoRA is on (`breast_cup_ladder_lora` L1). **Bare ladder words alone are not enough** on slim frames (`body_calib` L0: full/large/very large all ~medium). **Working edge cue (L0b):** `very large natural breasts, huge breasts, heavy breasts` + NEG `medium breasts` (still no cup letters; still not enormous/gigantic as default). `(very large:1.25)` alone stayed weak. Practices: `manual_analysis/cookbooks/body/RECIPE.md`.
_Avoid_: `B cup` / `DD cup` / etc. in new prompts or negs; treating “enormous/gigantic” as default screening; resuming eth heat-maps on bare size words after L0 falsification

**Breast Size Ceiling**:
Proportional band = Soft Size Ladder through **very large** (edge). Enormous/gigantic usually over. Yogi preferred (TigOl≈same): keeps small–large, adds weight/character variety/sharpening — does not fix hyper anatomy; pushes past the edge sooner.
_Avoid_: stacking breast-size LoRAs; using LoRA to “rescue” enormous/gigantic proportion

**Breast Hang Shape**:
Pendulous vs teardrop are **near-duplicates** (weak XOR). Hang comes more from **pose/camera** (kneel, lean, thin tank, true 3/4) than from shape-token swaps; light weights can help but melt past very-large. Stay in large → very large. Yogi@0.6 sharpens eth/character but often firms hang vs no-LoRA. Evidence: `breast_hang_shape/GRADES.md`, `breast_hang_lora_seeds/GRADES.md`, live `body_calib`. Session wrap: `manual_analysis/HANDOFF_TOMORROW.md`.
_Avoid_: burning budget on pend vs tear grids; weighted shape as default; standing front as hang proof; one seed as hang truth; cup letters in new boards

**Aurora Taxonomy** (metrics / grading — we own it):
How we *define and score* body shape: Aurora Viewer BWH baseline 36-25-36 → Q1–Q4, WHR tiers, Soft Size bands, hang grades. Formula: `D:\.104_Chromatic_Apps\.02_Zceleb\aurora-viewer\src\js\core\aurora-core.js` (`calculateAuroraMetrics`). Live profile reading: `aurora_from_physical` in `D:\.101_Persona_Metadata_Atlas\viewer\api\atlas_reader.py`. A profile `aurora_quadrant` or `aurora.aurora_quadrant` is a stored snapshot. The rebuildable SQLite projection is `D:\.101_Persona_Metadata_Atlas\.80_DBs\atlas_aurora_metrics.db`. Schema: `manual_analysis/matrices/body_calib/AURORA_BODY_SCHEMA.json`; practice: `manual_analysis/cookbooks/body/AURORA.md`.
_Avoid_: assuming Aurora labels are valid ComfyUI/checkpoint prompt tokens; requiring POS to spell Q names; treating a stored quadrant string as a fresh reading

**Checkpoint Taxonomy** (prompting — the model owns it):
The short tags and NL phrases that actually move a given checkpoint family (e.g. CRP/Ultra often answer to `slim`, `curvy`, `wide hips`, `thick thighs`). Discovered by bare-prior + word-ablation boards; family- and version-dependent. Not a permanent absolute — new ckpts, merges, and workflows can shift the map.
_Avoid_: one global “ComfyUI body prompt bible”; pasting Aurora compounds (`bust-dominant`, `hip-dominant`, `natural proportions`) as if they were community-attested

**Face Card**:
The plain-language reading of one profile `FACE_TAXONOMY.json`: shape, jaw, cheeks, nose, lips, eyes, brows, facial thirds, and a short narrative. Review status is `recorded` or `needs_review`. Built by `scripts/face_card.py`. The JSON remains the source. `face_review.db` holds a copy for review. Prompt generation tags are not the card.
_Avoid_: treating the card as a population measurement; writing it back over the JSON or into PROFILE; using generation tag strings as the human description

**Video Extract**:
A finished `.mp4` in Atlas `{slug}/Video/source`, the keyframe pile in `extract/`, and the face/act/skip sort in `parse/`. The open-step index is `db/video_extract.db` (`scripts/video_extract_db.py`). Practice: `manual_analysis/cookbooks/video/`. A frame stays there until a person keeps it.
_Avoid_: treating extract or parse as a Kohya set; cutting frames inside `source/`; folding a `*_fluid` pile into a character lock

**LoRA Cookbook** (per-family practice — we own the docs):
One folder per model family under `manual_analysis/cookbooks/lora/{family}/`: `PLAYBOOK.md` (train, prompt, generate, follow-up) + `GRADE.md` (epoch lens and evidence index). Families now: `pony` (CRP train), `illustrious` (Perfection inference only), `sdxl` (no character train). LoRA training ownership and research live in the [Lab guide](../../.000_AI_LoRA_Lab/docs/training/README.md) and [research index](../../.000_AI_LoRA_Lab/docs/training/research/INDEX.md). Checkpoint scores stay on the checkpoint cards.
_Avoid_: a second Screening Triad roster here; pasting board scores into the LoRA card; treating a Pony LoRA as an Illustrious or plain-SDXL LoRA

**Checkpoint Cookbook** (per-checkpoint practice — we own the docs):
One folder per adapter id under `manual_analysis/cookbooks/checkpoints/{id}/`: `PLAYBOOK.md` (prompt/ops) + `GRADE.md` (grading lens and evidence index). Checkpoint membership and roles are indexed in [`FINDINGS_INDEX.md`](FINDINGS_INDEX.md#screening-triad) and [`../Models/CHECKPOINT_MASTER.md`](../Models/CHECKPOINT_MASTER.md). Specialist cards may be tagged for optional use. Matrix `GRADES.md` remains board SoT; Option-1 closeouts promote one evidence line per involved ckpt into that ckpt’s `GRADE.md`. Runtime MATRIX/character adapters are not yet compiled from these docs.
_Avoid_: a second Soft ladder or Aurora SoT here (link body cookbooks); merging GameArt `WORKING_MODEL.md` into this tree; treating cookbooks as a run store

**Aurora ↔ Checkpoint bridge**:
Grade in Aurora Taxonomy; prompt in Checkpoint Taxonomy. The bridge is a **correlation map** (which Checkpoint words tend to produce which Aurora feel on CRP/Ultra) — not a claim that Aurora labels belong in POS. Live table: [`manual_analysis/cookbooks/body/AURORA.md`](manual_analysis/cookbooks/body/AURORA.md) § Bridge table. Example: Q4 hip feel ← `thick thighs` (± `wide hips`) on CRP; Q3 lean ← bare shell / `slender`. Soft Size is its own Checkpoint ladder (small→very large), graded separately from silhouette words. **`athletic` is fitness-type only — never default cast, screening, or persona CARD POS.**
_Avoid_: 1:1 POS = Aurora Q id; pasting `bust-dominant` / `hip-dominant` to “speak Aurora”; treating a thin recipe as forever once one pair pass works; defaulting `athletic` on slim/tall personas

**Current NSFW checkpoint membership, role assignments, and out-of-lane status are maintained in [`FINDINGS_INDEX.md`](FINDINGS_INDEX.md#screening-triad). Use the shared [`Models/CHECKPOINT_MASTER.md`](../Models/CHECKPOINT_MASTER.md) as the unified checkpoint view. Per-checkpoint prompt/grade details belong in the linked cookbook cards.
**Act gap (2026-10-05):** [`act_screen_t2_t3`](manual_analysis/matrices/act_screen_t2_t3/) — CRP + Yogi hist; Cyber killed. Perfection act lock not boarded yet.

**Lived-in / social (Triad, provisional):**
Skip Soft Size pile and pend/tear **weights** on CRP18. Clothed default: **`natural breasts`** (or `full natural breasts`); outfit in subject + NEG nude. **v17** nude soft hang; **v18** size often too much; **Perfection** soft-real adjacent. Phone: hands-free + heavy NEG on v17; v18 elevator can still spawn a phone.

**Screening Character Library** (pipeline generation profiles):
Named screening subjects under `manual_analysis/characters/{slug}/` — `CARD.md` (Reproduction Card) + `character.json` (prompt_lock, seeds, Triad adapters, do/don’t) + thin `SHEET.md`. Default lived-in subject: **Maja Lewandowska** (`maja_lewandowska`). Prompt lock ≠ face identity; seed ≠ Char LoRA. Atlas stays SoT for real personas — promote only when keeper / Char LoRA lane.

**Reproduction Card**:
Compiled Freeones-style 1-pager for a named subject: Atlas identity + Aurora cast stats (grade only) + Checkpoint/ComfyUI reproduce (POS/NEG keepers, Soft Size ladder, Discovery-pair paste recipes, do/don’t). Lives at `manual_analysis/characters/{slug}/CARD.md` (+ `character.json`). Built by `scripts/atlas_character_bridge.py` from Atlas + `atlas_aurora_metrics.db` + `cookbooks/body/AURORA_CHECKPOINT_BRIDGE.json`. Not a fourth SoT — compile only.
_Avoid_: pasting Aurora Q names / compounds or cup letters into POS; hand-editing CARD as if it owned Atlas metrics; inventing a parallel Hub store

**Body Type**:
A shared casting recipe under `manual_analysis/characters/types/{id}/` (TYPE.md + type.json): Aurora Q, Soft Size, hang policy, thin NEG. Not a person — characters set `body_type_ref`. Status: `draft` → `directional` → `keeper`. Process (wide before specialize): `types/TYPE_BOOK.md`. Warehouse coverage map: `types/TYPE_COVERAGE_ROLLUP.md` (`scripts/type_coverage_rollup.py`). Coverage board: `matrices/type_coverage_board/`.
_Avoid_: specializing Hang variants before baseline + four Q corners pass; pasting cups/BWH into POS

**Type Book**:
Director-of-Talent library order: Phase 0 baseline average → Phase 1 one type per Aurora Q → Phase 2 named specialists (e.g. Natural Hang) → Phase 3 deepen inside a Q. Confusion-check opposite Q and baseline before promoting `directional`.
_Avoid_: calling the library “complete” with only Q1 Hang keepers
_Avoid_: pasting eth by hand when a character pack exists; putting display name/handle or cup/BWH inches into POS; Char LoRA inside Triad purity runs

**Fluid Act**:
A facial or bukkake sequence mined for ropes still in the air, thickness, landing, expression, and whole-face coverage. Practice: [Fluid Act playbook](../../.000_AI_LoRA_Lab/docs/training/FLUID_PLAYBOOK.md). Each woman is a row in `db/fluid_acts.db`, including an unknown subject held apart until she is named.
_Avoid_: treating a spray-run count as a count of men; using footwear marks as identity; filing an unnamed compilation woman onto an Atlas slug
