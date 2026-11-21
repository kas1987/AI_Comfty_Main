---
id: research-2026-03-28-nsfw-skills-consistency-golden-seeds
type: research
date: 2026-03-28
---

# Research: NSFW Skills Consistency, Golden Seeds & Ethnicity Optimization

**Backend:** inline
**Scope:** All 10 NSFW skills, gold-seeds-database.md, checkpoint-comparison-findings.md, 32 ethnicity overlays, face/hair calibration findings, generation scripts

---

## Summary

The NSFW generation system has a well-structured 10-skill stack covering checkpoints, body, acts, ethnicity, hair, face dynamics, fluid, photography, pipeline MCP, and master taxonomy. A 32-ethnicity archetype system exists with seed validation at various maturity levels. The primary gap is **inconsistency between B-tier archetypes and production readiness**: 14/32 portrait archetypes are B-tier, 8+ seeds are pending lock, and several critical hair/token bugs remain unfixed. Consistency workflow is partially defined but lacks a unified "golden generation" SOP that ties checkpoint routing → token rules → seed selection → FaceDetailer config → act pairing into a single reproducible pipeline per ethnicity.

---

## Key Files

| File | Purpose |
|------|---------|
| `D:/.04_Prism/.agents/nsfw/gold-seeds-database.md` | All validated gold seeds by archetype, grade, script prefix |
| `D:/.04_Prism/.agents/arc_ethnicity_overlays/*.json` | 32 ethnicity overlay JSONs (skin tokens, warmth, gold_seed, scene overrides) |
| `D:/.04_Prism/.agents/character_profiles/*_archetype.json` | Per-ethnicity personality/voice/prompting profiles |
| `D:/.04_Prism/.agents/nsfw/checkpoint-comparison-findings.md` | 3-checkpoint routing matrix (PMP/CRP/Uber) |
| `D:/.04_Prism/.agents/nsfw/face-calibration-tracking.md` | 32-archetype face calibration results (Loop 1 + 2) |
| `D:/.04_Prism/.agents/nsfw/hair-calibration-findings-2026-03-27.md` | Hair token bugs + confirmed safe vocabulary |
| `D:/.04_Prism/.agents/CHARACTER-CATALOG.md` | 23 named arcs, 11 voice profiles, arc → ethnicity mapping |
| `D:/.04_Prism/scripts/generation/arc_ethnicity_face_validation.py` | Portrait validation script (32 archetypes, CRP v7) |
| `D:/.04_Prism/scripts/generation/arc_ethnicity_cowgirl_validation.py` | Cowgirl validation script |
| `D:/.04_Prism/scripts/generation/validate_gold_seeds.py` | Gold seed validation runner |
| `~/.claude/skills/nsfw-checkpoints/SKILL.md` | Checkpoint routing + Uber rules + workflow tiers |
| `~/.claude/skills/nsfw-ethnicity/SKILL.md` | Ethnicity anchoring, FaceDetailer lock rule, world tour |
| `~/.claude/skills/character-profiles/SKILL.md` | Gold seed table + overlay/profile status per ethnicity |

---

## Findings

### 1. Checkpoint Routing — Fully Defined, Partially Enforced

3-checkpoint system is locked:
- **PMP** (`pornmasterProPony_realismV1`) → MENA/Latin portraits (Colombian, Lebanese, Persian, Spanish, French). No amber/fluid artifact. Natural skin realism.
- **CRP V16** (`CyberRealisticPony_V16.0_FP16`) → Deep dark skin (Ethiopian, Nigerian) + poisoned nationality tokens (Italian, Indo-Persian). Only checkpoint where NAT_ANCHOR_OVERRIDE works.
- **Uber** (`uberRealisticPornMergePonyxl_xlV6Final`) → Fair skin (Nordic, Russian, Polish, Ukrainian, Australian) + L8 explicit + fluid/cum specialist.

**Gap:** Uber FAILS 14/32 archetypes due to golden-tan attractor. Any non-fair-skin archetype pushed through Uber will be corrupted. This is not enforced at the script level — depends on operator knowledge.

**Gap:** Dominican S+ gold seed (724265) was validated on **PMP** (not CRP), creating a checkpoint mismatch with the current routing table which sends Dominican to CRP. Need explicit PMP exception row for Dominican.

### 2. Gold Seed Status — 32 Archetypes

**Locked (confirmed S+):**
- Ethiopian: `efv_` v2–v7 ✅
- Afro-Latina: 551130 ✅
- Russian (character arcs): 71021, 71028, 71035, 71063, 71070, 71077 ✅
- Dominican (all acts): 724265 ✅ (PMP, 2026-03-28)

**S-tier, lock pending (validated visually, not yet hardcoded):**
Australian, Colombian, Dominan, Eurasian, Eurasian-Silk, French, Indo-Persian, Italian, Latin, Lebanese, Mexican, Moroccan, Nigerian, Polish, Spanish, Turkish, Ukrainian (17 archetypes)

**B-tier — needs improvement before production lock:**
Blasian, Caribbean-Blend, Hapa, Indian, Israeli, Japanese, Korean, Med-Blend, Nordic, Nordic-Thai, Persian, Russian (portrait), Thai (13 archetypes)

**Key gaps:**
- Nordic portrait is only B—no confirmed S-tier portrait seed (editorial seeds 75001 are placeholder)
- Russian portrait is B+ (B+ due to green eye variant — not full S)
- Japanese/Korean: new monolid tokens untested at full validation
- Indian: B with review pending

### 3. Known Semantic Token Contamination Bugs

From `hair-calibration-findings-2026-03-27.md`:

| Token | Bug | Safe Replacement |
|-------|-----|-----------------|
| `jet black` | Fighter jet/aircraft carrier backgrounds | `pure black hair`, `glossy black hair`, `midnight black hair` |
| `chestnut` | Beach/ocean scene + red clothing bleed | `warm dark brown hair`, `rich brunette` |
| `honey` | Honey substance materializes on body | `warm light brown hair`, `sun-kissed brunette` |
| `golden` (in hair) | Beach/coastal scene contamination | `warm golden-light blonde` (with scene NEG) |
| `champagne` | Coastal scene + champagne glass prop | `platinum blonde`, `icy blonde` |
| `full sensual lips` | 100% pose drift to reclined/bed pose | `full lips`, `plump lips` (no "sensual") |

These bugs affect any generation session using these tokens. Not all are documented in the skill files yet — `nsfw-hair` SKILL.md needs update for `chestnut` and `champagne`.

### 4. Ethnicity Anchoring — v7 Current Standard

From face calibration and ethnicity skill:
- **FaceDetailer = ethnicity lock** (not just face quality) — mandatory for all ethnicity-specific shots
- **NAT_ANCHOR_OVERRIDE** required for Italian, Lebanese, Indo-Persian (CRP poisoned tokens)
- **Fair-skin (Ukrainian/Russian/Nordic/Polish)** requires mandatory warm lighting injection (FAIR_SKIN_LIGHTING block)
- **Medium-tone drift** (Persian/Indian/Mediterranean) requires 3+ stacked skin descriptors at 1.4–1.6 weight
- **Dark skin (Ethiopian/Nigerian)** — CRP only; Uber completely fails these archetypes

### 5. Missing Unified SOP

**The biggest gap:** There is no single "golden generation checklist" document that combines:
1. Ethnicity → checkpoint routing
2. Ethnicity → gold seed(s)
3. Required NAT_ANCHOR_OVERRIDE / skin token stack
4. FaceDetailer config (strength + model)
5. Hair family (safe tokens)
6. Act tier routing (L1–L8)
7. Scene/lighting context
8. Negative prompt blocks (per ethnicity)

Currently this knowledge is spread across: `nsfw-checkpoints`, `nsfw-ethnicity`, `nsfw-hair`, `nsfw-face-dynamics`, `gold-seeds-database.md`, and 32 overlay JSONs. A practitioner must synthesize all of these manually per session.

### 6. Workflow Scripts — Well-Developed, Untied

Generation scripts cover: portrait validation (32 archetypes), cowgirl validation (32 archetypes), hair gradient, face gradient, best-of-32, world tour (multiple act types), arc queue generator, makeup variations. Scripts are well-developed but lack a unified orchestration layer that can execute a full "complete ethnicity" pass (portrait → NSFW → acts → seed lock).

### 7. B-Tier Upgrade Path

From `face-calibration-tracking.md`:
- **Ethiopian face structure**: current tokens are descriptive, not structural. v8 fix: add bone structure tokens (`horn of africa features`, `elongated jaw`, `very high prominent cheekbones`)
- **Colombian skin**: defaults to European-Colombian (fair) not golden-tan. v8 fix: triple-stack warm skin + explicit fair-skin NEG
- **Nordic blue eyes**: strongest blue prior in CRP. Current fix: `(warm hazel eyes:1.2) POS + (blue eyes:1.5) NEG` partially works but blue is still dominant

---

## Recommendations

### Immediate (unlock pending S-tier seeds)
1. Run `validate_gold_seeds.py` on all 17 S-tier pending-lock archetypes → formalize lock in `gold-seeds-database.md`
2. Add Dominican PMP exception to checkpoint routing table (it uses PMP not CRP)
3. Update `nsfw-hair` SKILL.md: add `chestnut` → `warm dark brown` and `champagne` → `platinum/icy blonde` replacements

### Short-term (B-tier upgrades)
4. Run v8 face fix for Ethiopian (bone structure tokens) + Colombian (triple skin stack)
5. Test Nordic blue-eye fix across 5 seeds → if S confirmed, lock Nordic seed
6. Test Indian portrait with new escalated prompts

### Medium-term (unified SOP)
7. **Create `GENERATION-SOP-32.md`** — per-ethnicity generation checklist covering all 7 parameters above
8. **Build ethnicity consistency validator** — script that runs portrait + cowgirl + 1 act per ethnicity and scores against gold seeds → alerts when drift detected
9. **Enforce checkpoint routing in scripts** — add `assert checkpoint == expected_checkpoint(ethnicity)` guard to all generation scripts

### Long-term (complete ecosystem)
10. **Expand to remaining B archetypes**: Blasian, Hapa, Nordic-Thai — accept B-ceiling or escalate with exotic blend strategies
11. **Arc coverage gap**: 511 eligible models, 0 with full arc pipeline — connect gold seeds to arc queue generator for systematic coverage
