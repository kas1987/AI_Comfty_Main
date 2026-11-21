# Persona Metadata Atlas — pipeline integration

**Path:** `D:\.101_Persona_Metadata_Atlas`  
**Repo:** `kas1987/Persona_Metadata_Atlas` (`REPO-ATLAS`)  
**Role:** Per-persona metadata store (identity, physical, face geometry, acts, galleries, links).  
**Not:** the Chromatic `12_ATLAS` domain scanner — this is character/model data only.

**What to rely on (PROFILE vs MASTER vs DBs vs Hub/Vite/Comfy):** [`DATA_RELIANCE.md`](DATA_RELIANCE.md).  
**Profile lifecycle:** Canonical profile JSON is Development truth; the append-only intake ledger records audits/findings and reviewer decisions; the local Viewer Production DB is an explicitly approved immutable full-catalog generation. The Viewer production pointer selects the active generation. Compatibility warnings are allowed during gradual schema migration, hard errors block release, and audit coverage is reported separately. Use the Viewer release panel to publish or roll back. Design: `D:\.101_Persona_Metadata_Atlas\docs\PROFILE_RELEASE_PIPELINE_DESIGN.md` and `docs\adr\0009-profile-release-pipeline.md`.
**Atlas repo root docs/caches** (README, NORMALIZATION_REPORT, scan-cache, …): [`D:\.101_Persona_Metadata_Atlas\DATA_RELIANCE.md`](D:/.101_Persona_Metadata_Atlas/DATA_RELIANCE.md).

Use this atlas anytime the NSFW pipeline (or GameArt) needs a real person as a prompt subject, LoRA caption seed, VLM review target, act filter, or reference gallery.

---

## Meta vs Micro (ownership)

| Layer | Location | Owns |
|---|---|---|
| **Meta** | this Atlas | Who — personas, physical, face, career `acts_list`, galleries |
| **Micro** | [`.01_Taxonomy/`](.01_Taxonomy/) | How — prompt tags, T1–T4 tiers, normalizer |
| **Bridge** | [`.01_Taxonomy/contracts/`](.01_Taxonomy/contracts/) | Join — only place Meta vocab maps to Micro tags |

**Rules**

- Atlas keeps career act ids (`facial`, `dap`, …). Do **not** rewrite profiles into Micro English tags.
- Queue / scorer scripts read Meta + Micro but must route joins through Bridge crosswalks.
- T1–T4 ids on profiles must match `taxonomy_canonical.json` keys (shared pin).
- Before challenge queue or library score commits: `python scripts/taxonomy_compat_check.py`
- After intentional Micro/Bridge edits: `python scripts/taxonomy_compat_check.py --write-registry`

Bridge files: `act_crosswalk.json` (profile/career acts), `image_act_crosswalk_v2.json` (frame-visible image acts), `physical_crosswalk.json`, `tier_level_crosswalk.json`, `SCHEMA_REGISTRY.json`.

---

## Scale (snapshot 2026-10-02)

| Asset | Count |
|---|---|
| Active profile folders | 2,971 |
| Canonical `metadata/profile/CHARACTER_PROFILE.json` | 2,916 |
| Curated `metadata/profile/external_links.json` | 2,997 |
| Profiles with `media/images/` | 2,971 |
| Historical `metadata/face/` taxonomies | 1,772 |
| `*_personality_profile.json` | ~528 |

Most profiles are `confidence: high`. NSFW tiers skew `T4_Extreme_Warning` (~2.6k) / `T3_Ultra_Extreme` (~300).

---

## Per-persona layout

```text
.01_Active_Atlas_Profiles/{slug}/
  media/
    images/                         # recursive Viewer and inventory root
      stages/
        10_dup_clean/               # only live stage; parent set, one keeper each
      lane_review/                  # live sort: Face, Ptosis, Act
      sources/                      # imported origin; user_uploads below here
      collections/                  # optional physical collections
      archive/
    videos/
      source/ extract/ parse/
    audio/
  metadata/
    profile/CHARACTER_PROFILE.json # canonical Meta source
    profile/CHARACTER_BIO.md       # optional sourced narrative
    profile/personality.md         # optional voice/tone notes
    face/                          # current and historical face records
    sources/                       # source captures/evidence
    intake/                        # intake records; legacy imports below intake/legacy/
    observations/                  # VLM/image/review records and projections
      gallery-stages/STAGE_MANIFEST.json
      gallery-tags/tags.db
      user_uploads/_reference_manifest.json
    derived/                       # MASTER/normalized outputs and DBs
    archive/                       # historical metadata/manifests
```

`CHARACTER_PROFILE.json` is the canonical prompt/profile record. `MASTER`, normalized, and personality exports are derived. Image discovery is recursive under `media/images/` and does not assume a specific subfolder set. Workflow stage, source origin, and semantic tags are distinct dimensions.

What is still open: `python scripts/video_extract_db.py show`. Steps and per-profile judgment: [`manual_analysis/cookbooks/video/`](manual_analysis/cookbooks/video/).

**Gallery organize:**

```text
# Phase 1 — exact SHA dedupe
python scripts/atlas_gallery_organize.py scan --slug {slug}
python scripts/atlas_gallery_organize.py delete-dupes --slug {slug} --apply

# Phase 2 — stages + solo gate
python scripts/atlas_gallery_organize.py ensure-stages --slug {slug}
python scripts/atlas_gallery_organize.py migrate-stages --slug {slug} --apply
python scripts/atlas_gallery_organize.py queue-solo --slug {slug} --limit 24 --apply
python scripts/atlas_gallery_organize.py classify-solo --slug {slug} --limit 24 --apply

# Character LoRA: LoRA Lab training guide
# W1–W6 extract is archived. Do not run it to build a training set.
# After a human has accepted hub rows: move files, then export from hub
python scripts/atlas_gallery_extract.py promote-from --slug {slug} --obs-ids … --accept
python scripts/atlas_gallery_organize.py tag-accepted --slug {slug}
python scripts/atlas_gallery_organize.py tag-accepted --slug {slug} --apply
python scripts/atlas_gallery_organize.py export-tags --slug {slug}
python scripts/atlas_gallery_organize.py readiness --slug {slug}
python scripts/atlas_gallery_organize.py status --slug {slug}
```

**Profile readiness** (`readiness --slug`): check provenance, open intake conflicts, alias review, reference-image count, acts-list mismatch, stage counts, and hub accepted vs provisional. `confidence: high` means this file is the preferred prompt profile. It does not mean physical fields were verified. Disputed measurements stay in `metadata/intake/` and the profile values remain current prompt defaults until a human merge. Do not write a scrape or VLM result into `CHARACTER_PROFILE.json` from gallery org.

**Repeatable order for a character LoRA:** readiness, then dedupe and the solo/multi/reject split, then the keeper captions in [LoRA Lab training guide](../../.000_AI_LoRA_Lab/docs/training/README.md). W1–W6 extract is archived.

**Character LoRA:** the human lock lives in `55_User_Reviewed`. Write `{trigger}, 1girl` plus shot, view, pose or act, clothing, and setting. Export copies those `.txt` files. Train on CRP v18 when asked. `40_VLM tagged` holds VLM captions from whichever vision model ran.

**Gold references:** `media/images/sources/user_uploads/` is a distinct source collection. Its manifest lives at `metadata/observations/user_uploads/_reference_manifest.json`; a file is a gold reference only when it records `reviewed: true`. Unreviewed uploads are not references. Gallery org does not copy images into this source collection.

**Accepted handoff:** `tag-accepted` moves hub `status=accepted` files into `55_User_Reviewed` and updates `image_file.relative_path`. It refuses the lane-eval database. It does not export tags or edit the profile. `content.acts.acts_list` remains the acts reader path.

| Shelf | Folder | Role |
|---|---|---|
| Solo | `30_wave_solo_char` | Face-clear solos waiting for a keeper pick |
| Multi | `31_wave_multi_act` | Partner frames waiting for a keeper pick |

**Quality / quarantine:** every normalize pass scores warnings (`multi_component`, `ethnicity_obs`, weak face, poison, act confidence). Warnings are always written into `mapped_json.quality`. Moves: solo + multi-component → `31_wave_multi_act`; weak identity / poison / fluid-without-act → `32_second_pass`. Ethnicity/geometry/meta conflicts are tagged (medium confidence) but do **not** auto-move. Hub/`metadata/observations/gallery-tags` stays clean until human accept — use sandbox DB for fitness route-flags.

`list_gallery_images(..., lane=…)` samples that lane only. Without `lane`, prefers `30_wave_solo_char/` → legacy `90_ready_waves/` → `10_dup_clean/` → root. Gallery write SoT: `D:\.101_Persona_Metadata_Atlas\.80_DBs\persona_gallery_observations.db`. Profile projection: `{slug}/metadata/observations/gallery-tags/tags.db`. Lane fitness experiments use sandbox `D:\.101_Persona_Metadata_Atlas\.80_DBs\persona_gallery_observations_lane_eval.db` — **do not** `export-tags` from the eval DB. Not Score Evidence; does not edit PROFILE.

Slug convention: lowercase snake_case (`abella_danger`). Trigger word is usually spaced name (`abella danger`).

### Naming — colloquial person vs machine profile

Same human can show up under several labels. Prefer these terms so chat and code do not collide:

| Say this | Means | Example (Kay) |
|---|---|---|
| **Stage name / colloquial** | How humans talk about the person | “Kay Lovely”, “Kay” |
| **`display_name`** | Friendly label in MASTER / cards | `Kay Lovely` |
| **Atlas slug** | Folder + DB + Hub pin — **canonical machine id** | `kay_lovely_2` |
| **Trigger word** | Prompt / LoRA caption lock (usually spaced stage name) | `kay lovely` |
| **Pipeline character** | Generation practice card under `.70_NSFW_Pipeline/manual_analysis/characters/{slug}/` | `kay_lovely_2` |
| **Scrape folder slug** | PornPics / Babepedia download cache under `E:\scraped_models\` (optional; not Meta SoT) | historically `kay_lovely` |

**Rules**

1. Paths, scripts, Hub `atlas_slug`, miga metadata, and bridges use the **Atlas slug** only.
2. Chat and docs may use the stage name; when ambiguity matters, write both: `Kay Lovely (`kay_lovely_2`)`.
3. A trailing `_2` / `_3` is usually a **FreeOnes (or source) disambiguator**, not a different person — check `external_links` / FO URL before treating it as a sibling.
4. Do not create a second Atlas folder to alter a slug; keep media in the active profile under `media/images/`.

---

## Canonical files (what to read)

### 1. `CHARACTER_PROFILE.json` — primary

| Field group | Keys | Pipeline use |
|---|---|---|
| Identity | `character_name`, `trigger_word`, `aliases`, `identity_tags` | Prompt subject lock, LoRA trigger |
| Physical | `physical.*` (hair, eyes, ethnicity, nationality, cup, body, height, measurements) | Appearance tags, challenge subject pools |
| Face | `face.*`, `face_generation_tags` | Portrait / likeness prompts |
| Content | `nsfw_tier`, `content_level`, `content.acts.*` | Act filtering, challenge selection |
| Story | `arc_key`, `emotional_archetype`, `aurora_*` | MetaChromatic / character cards |
| Provenance | `source`, `confidence`, `source_image_count`, `generated_at` | Trust gate before training |

**LoRA caption rule:** [LoRA Lab training guide](../../.000_AI_LoRA_Lab/docs/training/README.md). One line: `{trigger}, 1girl`, then shot, view, pose or act, clothing, setting. Face, hair color, eyes, cup, and ethnicity stay on this profile.

### 2. `FACE_TAXONOMY.json` — face specialist

Structured face shape / jaw / cheekbones / nose / lips / eyes / brows + `raw_geometry` + `generation_tags` strings ready for SD prompts. Prefer this (or `CHARACTER_PROFILE.face`) when scoring likeness or building portrait challenges.

A person reads it through `scripts/face_card.py` (`show`, `html`, `project`). That card is a review copy in `face_review.db` and `.75_Manual_Analysis/face_review/`. It does not replace this file. Labels are collection ranks. `needs_review` means the sample or a facial third is too thin to trust.

### 3. `{slug}_MASTER.json` — full merge

Union of profile + scrape + `external_links` + gallery stats. Use when you need one blob (assets cover path, freeones rank, consolidated acts). Prefer `CHARACTER_PROFILE.json` for prompt generation — MASTER can carry null scrape fields and duplicate keys.

### 4. Galleries

Reference images for VLM side-by-side review, dataset curation, or LoRA training picks. Paths under `{slug}/media/images/` (local Atlas copy; MASTER `assets.cover_image` may still point at older `E:/scraped_models/...` locations).

### 5. Gallery image observations (provisional)

Per-image VLM drafts → Micro tags live in `D:\.101_Persona_Metadata_Atlas\.80_DBs\persona_gallery_observations.db` (not Meta, not `persona_body_evidence` `source_capture`). **Never** auto-write PROFILE.

**Wave extract (archived 2026-10-12):** W1–W6 is not the LoRA path. Contract: [`.01_Taxonomy/contracts/gallery_observation_waves.md`](.01_Taxonomy/contracts/gallery_observation_waves.md).

| Wave | Focus | Skip |
|---|---|---|
| W1 `face_lock` | FACE_TAXONOMY + hair/eyes/skin | — |
| W2 `body_lock` | physical Meta + ethnicity (Meta lock for captions) | — |
| W3 `framing_scene` | pose / setting / light / clothing | — |
| W4 `act` | `act_crosswalk` ids only | empty acts OK |
| W5 `fluid` | Cumshots Micro | **skipped** unless W4.`fluid_cue` |
| W6 `train_suitability` | LoRA shortlist scores 0–3 | optional |

```text
python scripts/atlas_gallery_extract.py extract --slug addison_ivy --limit 8 --waves w1,w2
python scripts/atlas_gallery_extract.py extract --slug kira_queen --limit 8 --waves w1,w2
python scripts/atlas_gallery_wave_eval.py template --slug kira_queen --limit 8
python scripts/atlas_gallery_wave_eval.py probe --slug addison_ivy --limit 8 --waves w1,w2
```

Hard rules: never emit **Ebony** (hair `black` → `Black Hair`; ethnicity black/* → `African`); act ≠ fluid; Meta lock wins for ethnicity/cup/trigger. Pilots: `kira_queen`, `addison_ivy`. Scorecards: `Models/vision_language/runs/wave_eval_*`. Human `accept` then `emit-matrix` optional. Still not Score Evidence. Legacy monolithic extract: `--legacy`.

### 6. Worked example — `addison_ivy` file map

There is **no** separate Atlas taxonomy fork. Meta vocab stays in PROFILE; Comfy/Micro tags come only through Bridge.

| File | Role | Prompt / taxonomy use |
|---|---|---|
| `CHARACTER_PROFILE.json` | **Canonical Meta** (physical, face, tiers, identity) | Prefer this; `physical.*` → [`contracts/physical_crosswalk.json`](.01_Taxonomy/contracts/physical_crosswalk.json) → Micro |
| `CHARACTER_PROFILE.md` | Human LoRA caption template | Not machine SoT |
| `CHARACTER_BIO.md` | Sourced narrative + curated sheet | In-game / story only — **not** measurements SoT |
| `personality.md` | Voice / tone; link to BIO | Game / TTS |
| `FACE_TAXONOMY.json` | Geometry-derived face labels + generation strings | Portrait likeness; mirrored under `CHARACTER_PROFILE.face` |
| `*_MASTER.json` | Merge blob (profile + scrape + gallery stats + assets) | **Redundant** — convenience only; prefer PROFILE |
| `*_normalized.json` | Raw scrape normalize (often sparse/null) | **Redundant** — never prompt SoT |
| `*_personality_profile.json` | Auto game card | Prefer BIO + personality.md if they disagree |
| `external_links.json` | Curated source URLs; affiliates quarantined | Re-scrape seeds only |
| `Social.md` | Social notes | Human |
| `media/images/` | Reference stills; recursively discovered regardless of subfolders | VLM / likeness — **not** Meta measurements |
| `metadata/intake/` | Probe JSON + `INTAKE.md` | Provenance; not live SoT after merge |

**DB grain (do not mix):**

| DB | Grain |
|---|---|
| `persona_body_evidence.db` | Profile-field measurement / taxonomy evidence generations |
| `persona_gallery_observations.db` | Per-image VLM drafts (never auto-write PROFILE) |
| `persona_gallery_observations_lane_eval.db` | Lane fitness / HITL sandbox (never `export-tags`) |

**Prompt path (locked):** `CHARACTER_PROFILE.physical` → Bridge `physical_crosswalk` → Micro tags / PromptRecipe subject. Not VLM essay captions, not MASTER scrape noise, not affiliate pages in `external_links`.

**Intake note (2026-10-07):** FreeOnes has no Addison Ivy performer page (search + `/addison-ivy/bio` → 404). Babepedia is the reviewed Meta fill source for this slug; cups/BWH remain null until a measurement source appears. Log: `D:/.101_Persona_Metadata_Atlas/.01_Active_Atlas_Profiles/addison_ivy/metadata/intake/INTAKE.md`. Bridge dry-map: `Models/vision_language/runs/atlas_bridge_drymap_addison_ivy_20261007.md` (subject preview: White, Caucasian, Blonde, Slim, hazel eyes — no breast-band tags without `cup_size_class`).

### 7. Worked example — `peta_jensen` (`studio_credited`)

IAFD + FreeOnes + Babepedia + Boobpedia all resolve. Teaching case for height reporting conflict (165 vs 170), cup aliases (`34DDD` ≈ `34F`), and implant-aware `cup_size_class`. Probe CLI: `python scripts/atlas_source_probe.py --slug peta_jensen` → `{slug}/metadata/intake/probe_*.json` + `INTAKE.md`.

The same public biography pages, plus Wikidata and Adult Film Database when a page links them, also land as a scraped intake: `python scripts/scraped_intake.py --slug {slug}` writes `{slug}/metadata/New Process/Scraped Intake/`. That folder is the Kay Lovely capture layout (one raw JSON per source, a field list, and a ledger). It does not write `CHARACTER_PROFILE.json`.

**Reviewed merge (2026-10-07):** height **170**, weight **59**, **`f cup enhanced`** / 34F, hair **brown + black** multi-tag, aliases filled. Narrative for in-game characters: `{slug}/CHARACTER_BIO.md` (Babepedia/Boobpedia prose + curated sheet); `personality.md` points there.

---

## Meta source registry

Trust-tiered intake for physical Meta. No second taxonomy: PROFILE → Bridge [`physical_crosswalk.json`](.01_Taxonomy/contracts/physical_crosswalk.json) → Micro. Cups enter Micro **only** as Bridge keys like `"f cup enhanced"`.

| Tier | Sources | Role |
|---|---|---|
| **1 primary** | **IAFD** | Default winner for height, tape measurements, DOB, eth/nat, hair/eyes when present (`studio_credited`) |
| **1 fill** | FreeOnes `/bio` | Implant/natural-fake, bra/cup, career dates, social — fields IAFD often lacks |
| **2** | Boobpedia, then Babepedia | Corroboration / cup+enhanced (Boobpedia); Babepedia strongest for **narrative** + `social_first` fill |
| **3** | PornPics (and similar galleries) | Stills / gallery IDs only — **not** bio SoT |
| **Reject** | SEO bio farms, affiliate spam, VLM-invented cups | Never write into PROFILE from these |

**Stable-field resolve order:** IAFD → FreeOnes → Tier-2 majority → keep PROFILE + conflict log.  
**`cup_size_class`:** letter from IAFD/FO/Boob (after alias) + implant from FO/Boobpedia (IAFD alone often cannot emit Bridge keys).

### Performer classes

| Class | Expect | Example |
|---|---|---|
| `studio_credited` | IAFD + FreeOnes + Babe/Boobpedia often present | **peta_jensen** |
| `social_first` | Babe light + galleries; cups often null | **addison_ivy** |

### Per-site field catalogs

**IAFD (Tier 1)** — Name/AKA, DOB, birthplace, years active, ethnicity, nationality, hair, eyes, height, weight, measurements (e.g. `34DDD-26-36`), shoe, tattoos, piercings, awards, filmography/scene tags.

**FreeOnes `/bio` (Tier 1)** — Aliases, DOB, birthplace, nationality, ethnicity, profession, career status/start/end, boobs/butt natural|fake, bust/waist/hip cm, cup, bra, height/weight, hair/eyes, piercings/tattoos + locations, shoe EU, rank/stats, social links, about prose. Parser: `scripts/freeones_scraper.py` (`parse_bio_page`).

**Babepedia (Tier 2)** — AKA/real name, born, years active, birthplace, nationality, ethnicity, professions, sexuality, hair/eyes/height/weight/body type, measurements, bra/cup + implants flag, tattoos/piercings, performance capability lists, about/studios, rank, outbound DB links.

**Boobpedia (Tier 2)** — AKA, born, years active, ethnicity, nationality, measurements, bra/cup, enhanced/silicone, height/weight/body/eyes/hair, pubic hair, performance categories, bio/awards/partial filmography, external DB links.

**PornPics (Tier 3)** — Gallery IDs / stills only.

### Stable vs mutable physical attributes

Bodies and presentation change over a career. Intake may keep **eras / observations**; PROFILE holds current/best until a reviewed merge.

| Attribute | Stability | Rule |
|---|---|---|
| **Height** | **Stable** | Multi-source disagreements are measurement/reporting error → conflict log; prefer Tier-1 consensus or keep PROFILE; **do not** invent eras for height |
| Birth date / ethnicity / nationality | Stable | Conflicts are data quality, not life events |
| **Weight** | Mutable | Dated observations OK; PROFILE = current/best |
| **Bust / waist / hips** | Mutable | Same |
| **Bra / cup letter** | Mutable | Same |
| **Breast implant** (natural vs enhanced) | Mutable | Explicit life-event; store `breast_implant` + era note when sources disagree over time |
| **Hair color** (style/length later) | Mutable | Dye / career look changes expected. **Multi-tag OK:** `physical.hair_colors: ["brown","black"]` + both in `identity_tags`; keep `hair_color` as Bridge primary. Do not force a single false winner when sources disagree on look eras |
| Eye color | Stable-ish | Treat conflicts as reporting noise unless proven contacts/surgical |
| Body type labels | Mutable | Soft / subjective |

**Gallery / VLM (later):** a still can show a *past* era. Do not overwrite PROFILE current from one frame; attach era tags on observations only.

### Dual-unit normalization

Every linear/mass observation stores **metric + imperial** in probe JSON (canonical compute in metric). Helpers: `comfyui_harness/meta_normalize.py`.

| Quantity | Metric (canonical) | Imperial (mirror) |
|---|---|---|
| Height | `height_cm` | `height_ft_in` (e.g. `5'7"`) |
| Weight | `weight_kg` | `weight_lb` |
| Bust / waist / hips | `*_cm` | `*_in` |

Factors: 1 in = 2.54 cm; 1 lb = 0.45359237 kg. Round: cm/kg one decimal when from imperial; inches integer when from `34-26-36` tape. PROFILE reshape is not required for probe passes — dual units live on the observation record.

### Breast / cup → Bridge `cup_size_class`

Intake normalize produces:

1. `bra_band` (optional int, e.g. 34)
2. `cup_letter` (A–K family) after **alias normalize**
3. `breast_implant` bool / natural|enhanced from Boobs Fake/Natural/Enhanced text
4. `cup_size_class` = `"{letter} cup {enhanced|natural}"` (lowercase letter) when letter **and** implant known

**US cup aliases** (normalize before Bridge; do not fork Micro):

| Raw | Canonical letter |
|---|---|
| AA…D, DD, E, F…K | as listed |
| **DDD**, EE, EEE | **F** |
| FF | G |
| GG | H |
| (see `CUP_LETTER_ALIASES` in `meta_normalize.py`) |

Bridge map has `dd` / `f` keys but **not** `ddd` / `e` / `ee` — aliases collapse first. Never put raw cup letters into POS; only Bridge → e.g. `Huge Breasts` + `Enhanced Breasts`.

Peta teaching case: FO/IAFD `34DDD` → letter `F` (same family as PROFILE/Boobpedia `34F`); Babepedia `32DD` stays `DD` → conflict after alias pass.

### Fill / conflict / era policy

1. **Null-fill:** Tier-1 preferred, else Tier-2 structured.
2. **Non-null PROFILE + disagree** → `source_conflict`; **keep PROFILE** until human review.
3. **Height conflicts ≠ eras**; weight / cup / hair / implant **may** get `era` / `observed_at` on observations later.
4. Bridge only via normalized lowercase `cup_size_class`.
5. **Consensus confidence (v1):** if **2+** intake sources agree (weighted: IAFD 1.25 › FO 1.0 › Boobpedia 0.75 › Babepedia 0.70) and PROFILE differs → `profile_likely_wrong` with p≈0.72 (2-way) / ≈0.88–0.95 (3-way). Null PROFILE + 2-way agree → `null_fill`. Cap 0.95; **no auto-merge**. Module: `comfyui_harness/intake_confidence.py`; cohort: `scripts/score_intake_cohort.py` → Atlas `_intake_cohorts/CONFIDENCE_REPORT_latest.md`.
6. Reject SEO farms and VLM cup invent → PROFILE.

CLI writes probe JSON + `INTAKE.md` only (`character_profile_mutated: false`). Reviewed merges remain a separate human step (Peta + Addison `_intake` examples).

### Bio narratives (in-game characters)

Long-form About/Biography prose is **not** prompt Meta. Capture under `{slug}/CHARACTER_BIO.md` (sourced quotes + short curated sheet) and link from `personality.md`. Prefer Babepedia/Boobpedia narrative blocks; FO/IAFD are usually field-tables. Never let narrative eye/height lines override structured PROFILE without review (Peta: Babe prose said blue eyes / 5'7\" — eyes stay green from structured Meta; height adopted 170).

---

## Multi-use recipes (this pipeline)

### A. Prompt / subject builder

1. Pick slug (or filter by `physical.ethnicity`, `cup_size_class`, `content.acts`).
2. Load `CHARACTER_PROFILE.json`.
3. Prefix challenge prompt with `trigger_word` + selected `identity_tags` + `face_generation_tags` (subset).
4. Append situational tags from `tests/Challenges/PROMPTS.json` or act name from `content.acts.acts_list`.

### B. Act-aware challenge pools

Resolve Atlas `acts_list` through `.01_Taxonomy/contracts/act_crosswalk.json` → Micro tags + `lora_globs`. Never hardcode act→tag maps in queue scripts. Filter personas who have the act, then queue with mapped LoRA strength.

### C. VLM scoring / likeness

- **Instruct-abliterated-v2:** score generated image vs rubric *and* optional gallery reference (“does this match brown hair, angular face, …”).
- **Caption-it:** caption gens; compare to `identity_tags` / face tags for drift.
- Reference stills: first N supported files recursively under `{slug}/media/images/`.

### D. Checkpoint library lanes

When logging scores in `library/checkpoints.json`, attach optional `subject_slug` + identity tag hash so women_specialist / nsfw_specialist results are comparable across the same persona set.

### E. LoRA / dataset prep

Use `CHARACTER_PROFILE.md` caption template + curated images under `media/images/` (and reviewed `media/images/sources/user_uploads/`). Gate on `confidence == high` and `source_image_count`.

### F. GameArt / MetaChromatic

`*_personality_profile.json` + `aurora_*` / `arc_key` feed storyboard cards and TTS voice selection (Phase 3 in Atlas README). Shared subject IDs keep Art and NSFW batches aligned.

### G. Taxonomy crosswalk

Meta `acts_list` → Bridge `act_crosswalk.json` → Micro `taxonomy_master` / LoRAs. Physical fields → `physical_crosswalk.json`. Tiers/levels → `tier_level_crosswalk.json`. See [`.01_Taxonomy/README.md`](.01_Taxonomy/README.md).

### H. External research

`external_links.json` / MASTER `freeones` for career status, rank, DOB — not for prompts; useful for curation and de-dupe.

---

## Quick lookup (PowerShell / Python)

```powershell
$ATLAS = "D:\.101_Persona_Metadata_Atlas"
$slug  = "abella_danger"
Get-Content "$ATLAS\.01_Active_Atlas_Profiles\$slug\metadata\profile\CHARACTER_PROFILE.json" | ConvertFrom-Json |
  Select-Object trigger_word, identity_tags, nsfw_tier, physical
```

```python
from pathlib import Path
import json

ATLAS = Path(r"D:\.101_Persona_Metadata_Atlas")

def load_profile(slug: str) -> dict:
    return json.loads((ATLAS / ".01_Active_Atlas_Profiles" / slug / "metadata" / "profile" / "CHARACTER_PROFILE.json").read_text(encoding="utf-8"))

def prompt_prefix(slug: str) -> str:
    p = load_profile(slug)
    tags = ", ".join(p.get("identity_tags") or [p["trigger_word"]])
    return f"{tags},"

def personas_with_act(act: str):
    for d in ATLAS.iterdir():
        if not d.is_dir() or d.name.startswith((".", "_")):
            continue
        f = d / "metadata" / "profile" / "CHARACTER_PROFILE.json"
        if not f.exists():
            continue
        data = json.loads(f.read_text(encoding="utf-8"))
        acts = (data.get("content") or {}).get("acts") or {}
        if act in (acts.get("acts_list") or []):
            yield d.name, data
```

---

## Trust / hygiene

| Rule | Why |
|---|---|
| Prefer `CHARACTER_PROFILE.json` over `*_normalized.json` | Normalized scrape often null |
| `confidence: high` means preferred file | Not a substitute for intake review of physical fields or aliases |
| Skip `confidence: low` for training | Sparse / inferred |
| Do not reorganize `{slug}/` folders | Atlas AGENTS.md hard rule |
| `_archive/` in Atlas is read-only | History only |
| Keep secrets out of commits | `.env` at Atlas root |
| Adult content only — no minors | Entire corpus is adult-industry personas |

---

## Related paths

| Location | Link |
|---|---|
| This pipeline README | `README.md` |
| Checkpoint library | `library/LIBRARY.md` |
| NSFW challenges | `tests/Challenges/` |
| VLM scorers | `scripts/vlm_score_nsfw.py`, `D:\.000_AI\Models\vision_language\VISION_SCORER.md` |
| Atlas agent rules | `D:\.101_Persona_Metadata_Atlas\AGENTS.md` |
| Atlas observability | `D:\.101_Persona_Metadata_Atlas\04_OBSERVABILITY\` |
| Pipeline ops DBs | [`db/README.md`](db/README.md) — miga / mastery / gen_intelligence (not Atlas) |
| Legacy storyboard DB | `db/character_memory.db` (mira/MetaChromatic — not personas) |

---

## Suggested next wiring (optional)

### Image asset identity and review

Atlas image files have durable profile-scoped UUIDs in
`metadata/observations/media-assets/ASSET_REGISTRY.json`. The manifest owns
identity; `.80_DBs/persona_gallery_observations.db` is a rebuildable inventory
and review projection. Keep pipeline stage, source/origin, and semantic labels
separate. Head/Body/Act drafts are provisional and must be human-reviewed;
they never write the Character Profile. Use the Atlas registry sync before
reviewing a profile:

```powershell
python scripts/sync_profile_asset_registry.py --slug <slug> --apply
& 'D:\.000_AI\Models\vision_language\Start_VLM.ps1' -Role caption-v45
python scripts/media_image_review.py classify --slug <slug> --asset-id <uuid>
python scripts/media_image_review.py review --slug <slug> --observation-id <uuid> --decision accept --reviewer <name>
```

The draft command requires an explicitly available local VLM endpoint/model; do
not treat a draft as an accepted taxonomy result. It requests constrained JSON
using Atlas `schemas/image-observation-output-v3.schema.json`, then validates
the complete persisted observation with `schemas/image-observation-v3.schema.json`.
V3 act IDs come only from Atlas `metadata/image-act-taxonomy-v2.json` in the
`atlas.visual_act` namespace. The separate Bridge
`image_act_crosswalk_v2.json` derives Micro tags; profile/career acts continue
to use `act_crosswalk.json` and are never inferred from an image. Observed L1-L8
content maps through `tier_level_crosswalk.json` to a primary T tier. Each
observation pins owner-file versions and hashes for reproducibility; Atlas does
not copy or redefine the Micro taxonomy. V1/V2 observations remain historical
records and are not silently rewritten.
The pilot default is Qwen3-VL NSFW Caption V4.5; the policy records that broader
accuracy calibration is still required. See Atlas `metadata/image-review-policy-v1.yaml`.

1. `scripts/atlas_lookup.py` — CLI: search / filter / emit prompt prefix + face tags via Bridge.  
2. `queue_nsfw_challenges.py --subject-slug` — inject Atlas identity + crosswalked Micro tags.  
3. Scoreboard column `subject` linking gen → slug for likeness batches.  
4. Optional: store `subject_slug` on miga `generation_runs` (do not sync into `character_memory.db`).  
5. Reviewed PROFILE merge from `_intake` probes (averages / confidence / Jev deferred).  
6. Full Atlas in 100s: FO-ranked batches first, then **stop** — sparse A–Z not mass-ground (target ~1000–2000 rich). Policy: Atlas `_intake_cohorts/RICH_WORKING_SET.md`.
