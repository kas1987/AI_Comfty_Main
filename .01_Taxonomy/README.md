# Taxonomy Control & Reference (Micro)

**Role:** Micro generation taxonomy for `D:\.000_AI\.70_NSFW_Pipeline`  
**SoT for generation tags / tiers / normalizer:** this folder  
**Persona / career metadata (Meta):** `D:\.101_Persona_Metadata_Atlas`  
**Bridge (only shared maps):** [`contracts/`](contracts/)

Do not fork Micro JSONs into Atlas. Do not invent act→tag maps in queue scripts. Use `contracts/act_crosswalk.json` for profile/career acts and `contracts/image_act_crosswalk_v2.json` for frame-visible image acts; these domains are not interchangeable.

---

## Meta vs Micro vs Bridge

| Layer | Location | Owns |
|---|---|---|
| **Meta** | `D:\.101_Persona_Metadata_Atlas` | Who — personas, physical, face, career `acts_list`, galleries |
| **Micro** | this directory | How — prompt tags, T1–T4 training tiers, aliases, normalizer |
| **Bridge** | `contracts/` | Join — career-act, visual-act, physical, and tier crosswalks + `SCHEMA_REGISTRY.json` |

Pinned hashes and owners: [`contracts/SCHEMA_REGISTRY.json`](contracts/SCHEMA_REGISTRY.json).

Compat gate (run before challenge queues / library score commits):

```powershell
cd D:\.000_AI\.70_NSFW_Pipeline\scripts
python taxonomy_compat_check.py
# after intentional taxonomy edits:
python taxonomy_compat_check.py --write-registry
```

---

## Core Micro files

| File | Type | Version | Purpose |
|---|---|---|---|
| `taxonomy_canonical.json` | Canonical tiers | 4.0 | T1–T4 training standards / weights |
| `taxonomy_master.json` | Master orchestration | 2.0 | Tag resolution, synonyms, prompt expansion |
| `taxonomy_dictionary.json` | Definitions | 2.0 | Tag definitions |
| `nsfw_normalization_schema_v2.json` | Normalizer schema | 2.0 | Production `NSFWTagNormalizer` dims |
| `tag_relationship_guide.json` | Relationships | — | Mutual exclusivity / hierarchies |

- **Canonical** defines *what* content is (T1–T4) and training weight.
- **Master** defines *how* we prompt (aliases → primary tags).
- Atlas may *store* a `nsfw_tier` id on a persona; it must not redefine tiers.

---

## Bridge contracts

| File | Purpose |
|---|---|
| `contracts/SCHEMA_REGISTRY.json` | Artifact pins (path, owner, version, sha256) |
| `contracts/act_crosswalk.json` | Atlas career act_id → Micro tags / LoRA globs / challenges |
| `contracts/image_act_crosswalk_v2.json` | Atlas frame-visible visual_act_id → Micro tags; image evidence only |
| `contracts/physical_crosswalk.json` | Atlas physical.* → Micro Ethnicity / Hair / Breast / Body tags |
| `contracts/tier_level_crosswalk.json` | T* ↔ L* ↔ challenge severity (current paths) |

Image observations use Atlas `metadata/image-act-taxonomy-v2.json` and schema
v3. The VLM emits only `atlas.visual_act` IDs; pipeline code derives Micro tags
through the visual-act Bridge map and derives the primary T tier from the
observed L level. Career act IDs describe a profile's reported career and must
not be used as evidence that an act is visible in a particular frame. V1/V2
image observations are retained as historical records.

---

## Non-authoritative

| Path | Status |
|---|---|
| `_internal/` | Research / legacy only (includes old `nsfw-level-crosswalk.json`) |
| `D:\.04_Prism\.agents\nsfw\taxonomy` | **Retired** — path missing; was a false live-SoT claim |
| Old `scraped_models` / Fusion-CUI taxonomy paths | Stale; ignore |

---

## Related

- Pipeline Atlas integration: [`../.70_NSFW_Pipeline/ATLAS.md`](../.70_NSFW_Pipeline/ATLAS.md)
- Pipeline README: [`../.70_NSFW_Pipeline/README.md`](../.70_NSFW_Pipeline/README.md)
- Compat script: [`../.70_NSFW_Pipeline/scripts/taxonomy_compat_check.py`](../.70_NSFW_Pipeline/scripts/taxonomy_compat_check.py)
- VLM → Micro tags → PromptRecipe dry-run (provisional; not Score Evidence): [`../../Models/vision_language/VLM_STACK.md`](../../Models/vision_language/VLM_STACK.md) § VLM → Taxonomy → PromptRecipe · `../comfyui_harness/tag_map.py` · `../scripts/vlm_recipe_dryrun.py`

**Last aligned:** 2026-10-02  
**Architecture:** Meta (Atlas) + Micro (this folder) + Bridge (`contracts/`)
