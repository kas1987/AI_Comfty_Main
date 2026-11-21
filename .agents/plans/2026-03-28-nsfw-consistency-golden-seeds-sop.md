---
id: plan-2026-03-28-nsfw-consistency-golden-seeds-sop
type: plan
date: 2026-03-28
source: "[[.agents/research/2026-03-28-nsfw-skills-consistency-golden-seeds.md]]"
---

# Plan: NSFW Consistency System — Golden Seeds, SOP & B-Tier Upgrades

## Context

The NSFW generation system covers all 32 ethnicity archetypes with overlays, checkpoint routing, and a gold seed database, but lacks a unified generation SOP that ties all knowledge into a single reproducible workflow per ethnicity. Currently: 3 seed groups are locked (afro_latina, ethiopian, dominican), 11 S-tier seeds are visually validated but not formally locked, and 10+ archetypes remain at B-tier with documented fix paths. Several critical hair token bugs (jet, chestnut, honey, champagne) exist in the skill system but are not fully documented in nsfw-hair SKILL.md. The Dominican S+ seed (724265) uses PMP checkpoint but the routing table still routes Dominican to CRP — a silent consistency error.

Applied findings:
- `checkpoint-comparison-findings.md` — 3-checkpoint routing matrix is locked; routing must be enforced at script level not just documentation
- `face-calibration-tracking.md` — v8 structural bone tokens needed for Ethiopian; Colombian needs skin triple-stack
- `hair-calibration-findings-2026-03-27.md` — chestnut/champagne/jet bugs undocumented in nsfw-hair SKILL.md

## Files to Modify

| File | Change |
|------|--------|
| `~/.claude/skills/nsfw-hair/SKILL.md` | Add chestnut→warm_dark_brown, champagne→icy_blonde, fix chestnut/honey sections |
| `D:/.04_Prism/.agents/nsfw/gold-seeds-database.md` | Formalize S-tier locks for 11 pending archetypes after validate run |
| `D:/.04_Prism/.agents/nsfw/checkpoint-comparison-findings.md` | Add Dominican PMP exception row |
| `D:/.04_Prism/.agents/nsfw/GENERATION-SOP-32.md` | **NEW** — unified per-ethnicity generation checklist |
| `D:/.04_Prism/scripts/generation/arc_ethnicity_face_validation.py` | Add v8 structural bone tokens for Ethiopian + skin triple-stack for Colombian |
| `D:/.04_Prism/.agents/arc_ethnicity_overlays/dominican.json` | Update checkpoint field to PMP |
| `~/.claude/skills/nsfw-checkpoints/SKILL.md` | Add Dominican PMP exception to routing table |
| `~/.claude/skills/nsfw-ethnicity/SKILL.md` | Add v8 face fix vocabulary for Ethiopian, Colombian |

## Boundaries

**Always:** Every prompt rule change must cite the test batch that validated it (script prefix + version). Never update a skill without a backing test result.
**Ask First:** Any change to the ethnicity overlay JSON `gold_seed` field — confirm visually before writing.
**Never:** Use Uber checkpoint for dark/medium-tone archetypes (Ethiopian, Nigerian, Dominican, Colombian, etc.) — attractor corrupts output. Never add "jet", "honey", "chestnut", "champagne", or "full sensual lips" to any prompt.

## Baseline Audit

| Metric | Command | Result |
|--------|---------|--------|
| Ethnicity overlay JSONs | `ls arc_ethnicity_overlays/ \| wc -l` | 32 |
| Fully locked seed groups | `grep "LOCKED" gold-seeds-database.md \| grep "✅"` | 3 (afro_latina, ethiopian, dominican) |
| S-tier pending lock | `grep "lock pending" gold-seeds-database.md \| wc -l` | 11 |
| B-tier archetypes in DB | `grep "\\*\\*B" gold-seeds-database.md \| wc -l` | 10 |
| Validate scripts available | `ls validate_*.py` | 4 (gold_seeds, consistency, expansion, voice_library) |
| nsfw-hair needs chestnut fix | `grep -l "chestnut" nsfw-hair/SKILL.md` | 1 file |
| Generation scripts total | `ls scripts/generation/ \| wc -l` | 132 |

## Implementation

### Issue 1: Fix nsfw-hair SKILL.md — Missing Token Bug Docs

In `~/.claude/skills/nsfw-hair/SKILL.md`:

- **Add "Banned Tokens" section** with table covering: jet→military aviation, chestnut→beach+red clothing, honey→substance on body, champagne→coastal+prop bleed
- **Add safe replacement vocabulary** per banned token (verified from hair calibration v3–v5 findings)
- **Update any existing chestnut/champagne entries** to reflect the ban and replacements

### Issue 2: Fix Checkpoint Routing — Dominican PMP Exception

In `D:/.04_Prism/.agents/nsfw/checkpoint-comparison-findings.md`:
- Add row: `Dominican → PMP — gold seed 724265 validated on PMP (S+, all 6 acts). CRP routing is incorrect for Dominican.`

In `~/.claude/skills/nsfw-checkpoints/SKILL.md`:
- Update Decision Table: change Dominican row from CRP to PMP, note seed 724265

In `D:/.04_Prism/.agents/arc_ethnicity_overlays/dominican.json`:
- Update `checkpoint` field from `cyberrealisticPony_v160` to `pornmasterProPony_realismV1`

### Issue 3: Formalize S-Tier Seed Locks

Run `validate_gold_seeds.py` for each of the 11 pending S-tier archetypes:
australian, colombian, eurasian, eurasian_silk, french, indo_persian, italian, latin, lebanese, mexican, moroccan, nigerian, polish, spanish, turkish, ukrainian

For each that visually confirms S:
- Update `gold-seeds-database.md`: change `Lock pending` → `✅ LOCKED (v7)`
- Update corresponding overlay JSON `gold_seed` field if placeholder value doesn't match validated seed

### Issue 4: Create GENERATION-SOP-32.md

**Design brief:** A single reference document that gives an operator everything needed to generate a consistent, production-quality image for any of the 32 archetypes without consulting 4+ separate skills. The SOP tables are the single source of truth for checkpoint → seed → anchoring → FaceDetailer → negative block per ethnicity. It does not replace the sub-skills (which contain full vocabulary) — it serves as a fast lookup and checklist for generation sessions.

Create `D:/.04_Prism/.agents/nsfw/GENERATION-SOP-32.md` with:

```markdown
# GENERATION-SOP-32 — Per-Ethnicity Generation Checklist

> Single reference for consistent production generation across all 32 archetypes.
> For full vocabulary, see individual sub-skills. This doc = routing + seeds + critical rules only.

## Quick Reference Table

| Archetype | Checkpoint | Gold Seed | NAT Override? | Skin Stack | FaceDetailer | Hair Family |
|-----------|-----------|-----------|--------------|------------|-------------|-------------|
| afro_latina | CRP V16 | 551130 | No | warm caramel 1.6/1.5/1.4 | Required | dark_auburn_long_wavy |
| australian | Uber | 87001* | No | beach tan 1.5 | Required | dark_blonde_roots_long |
| blasian | CRP V16 | 93001* | No | warm dark brown 1.6 | Required | pure_black_long_straight |
| caribbean_blend | CRP V16 | 96001* | No | warm caramel 1.5 | Required | jet→pure_black_long_wavy |
| colombian | PMP | 58001* | No | warm copper 1.6/1.5/1.4 | Required | dark_auburn_long_wavy |
| dominican | PMP | 724265 | No | rich warm brown 1.6 | Required | pure_black_long_wavy |
| ethiopian | CRP V16 | 84001* | No | deep ebony 1.7 | Required | pure_black_long_wavy |
| eurasian | CRP V16 | 57012 | No | warm tan MODEL_FACE | Required | dark_auburn_long_wavy |
| eurasian_silk | CRP V16 | 95001* | No | warm tan 1.5 | Required | dark_auburn_straight |
| french | PMP | 59011 | No | warm ivory 1.5 | Required | dark_auburn_long_wavy |
| hapa | CRP V16 | 92001* | No | mixed warm 1.5 | Required | pure_black_long_straight |
| indian | CRP V16 | 81001* | No | medium warm brown 1.6 | Required | pure_black_long_wavy |
| indo_persian | CRP V16 | 98001* | YES: "middle eastern woman, south asian mixed heritage" | warm olive 1.6 | Required | dark_auburn_long_straight |
| israeli | CRP V16 | 89001* | No | olive skin 1.5 | Required | dark_auburn_long_wavy |
| italian | CRP V16 | 86001* | YES: "southern european woman, mediterranean european woman" | warm olive 1.5 | Required | dark_auburn_long_wavy |
| japanese | CRP V16 | 77001* | No | fair warm 1.4 | Required | pure_black_long_straight |
| korean | CRP V16 | 80001* | No | porcelain fair 1.5 | Required | pure_black_long_straight |
| latin | PMP | 76001* | No | warm tan 1.6 | Required | dark_auburn_long_wavy |
| lebanese | CRP V16 / PMP | 58005 | YES (CRP): "middle eastern woman, levantine woman" | olive warm 1.6 | Required | dark_auburn_long_wavy |
| med_blend | CRP V16 | 94001* | No | warm olive 1.5 | Required | dark_auburn_long_wavy |
| mexican | PMP | 82001* | No | warm tan 1.5 | Required | dark_auburn_long_wavy |
| moroccan | CRP V16 | 83001* | No | warm medium-dark 1.5 | Required | dark_auburn_long_wavy |
| nigerian | CRP V16 | 74001* | No | deep ebony 1.7 | Required | pure_black_long_wavy |
| nordic | Uber | 75001* | No | FAIR_SKIN_LIGHTING mandatory | Required | warm_golden_light_blonde |
| nordic_thai | CRP V16 | 99001* | No | warm golden 1.5 | Required | pure_black_long_straight |
| persian | PMP | 58004 | No | medium warm brown 1.5 | Required | dark_auburn_long_wavy |
| polish | Uber | 91001* | No | FAIR_SKIN_LIGHTING + hazel override | Required | warm_golden_light_blonde |
| russian | Uber | 71021 | No | FAIR_SKIN_LIGHTING mandatory | Required | warm_golden_light_blonde |
| spanish | PMP | 58010 | No | warm fair-ivory 1.5 | Required | dark_auburn_long_wavy |
| thai | CRP V16 | 88001* | No | warm golden 1.5 | Required | pure_black_long_straight |
| turkish | CRP V16 | 85001* | No | warm olive tan 1.5 | Required | dark_auburn_long_wavy |
| ukrainian | Uber | 70077 | No | FAIR_SKIN_LIGHTING + EYE_OVERSAT_NEG | Required | warm_golden_light_blonde |

*placeholder seed — run validate_gold_seeds.py to confirm production seed

## Generation Checklist (per-archetype run)

1. [ ] Select checkpoint from table above
2. [ ] Use gold seed from table (if placeholder, run validation batch first)
3. [ ] Apply NAT_ANCHOR_OVERRIDE if "YES" in table
4. [ ] Apply skin stack at listed weights
5. [ ] FAIR_SKIN_LIGHTING block for all Uber archetypes
6. [ ] FaceDetailer enabled (strength 0.28) — ethnicity lock requirement
7. [ ] Safe hair family from table (no banned tokens)
8. [ ] Apply archetype-specific NEG block from overlay JSON

## Banned Tokens (global — apply to ALL archetypes)
- `jet black` → `pure black hair` (aviation scene contamination)
- `honey` (any form) → `warm light brown hair` (substance materialization)
- `chestnut` → `warm dark brown hair` (beach/red clothing bleed)
- `champagne blonde` → `icy blonde` or `platinum blonde` (coastal scene + prop)
- `full sensual lips` → `full lips` (100% pose drift to reclined/bed)
- `cup` (any form) → size vocab: `full bust`, `heavy breasts` (mug hallucination)
- `golden` (in hair context) → `warm golden-light blonde` + scene NEG (beach contamination)

## Checkpoint Hard Rules
- **NEVER** use Uber for: Ethiopian, Nigerian, Dominican, Colombian, Latin, Mexican, Afro-Latina, Blasian, Caribbean-Blend, Hapa, Eurasian (golden-tan attractor corrupts all dark/medium tones)
- **ONLY** CRP for: LoRA training datasets (all archetypes), NAT_ANCHOR_OVERRIDE required archetypes
- **PMP** preferred for: MENA + Latin portraits where natural realism matters over explicit capability
```

### Issue 5: V8 Face Fix — Ethiopian Bone Structure + Colombian Skin

In `D:/.04_Prism/scripts/generation/arc_ethnicity_face_validation.py`:

For Ethiopian archetype block — upgrade from descriptive to structural tokens:
```python
# v8 ethiopian — STRUCTURAL bone vocabulary
nat_tokens = (
    "(horn of africa features:1.5), (east african bone structure:1.4), "
    "(elongated jaw:1.4), (sharp angular jaw:1.4), (very high prominent cheekbones:1.4), "
    "(narrow refined nose:1.3)"
)
```

For Colombian archetype block — triple-stack skin + fair NEG:
```python
# v8 colombian — triple warm skin stack
skin_tokens = "(warm golden tan skin:1.6), (sun-kissed tan skin:1.5), (warm honey tan:1.4)"
skin_neg = "(pale skin:1.5), (fair skin:1.5), (light skin:1.4)"
```

Bump VERSION constant to 8 to rotate seeds for these two archetypes. Run validation batch after edit.

**Key function to reuse:** `build_ethnicity_prompt()` in `arc_ethnicity_face_validation.py` (existing pattern — just update the token strings per-archetype)

### Issue 6: Nordic B→S Upgrade Validation

Run existing `arc_ethnicity_face_validation.py` v7 Nordic with expanded blue-eye NEG:
```python
# Current v7 fix (partial)
eye_tokens = "(warm hazel eyes:1.2)"
eye_neg = "(blue eyes:1.5)"

# v8 escalation attempt
eye_neg = "(blue eyes:1.6), (ice blue eyes:1.5), (bright blue eyes:1.4)"
```

Review output visually. If 4+/5 seeds hit S → lock Nordic seed + update `gold-seeds-database.md`.
If still B → document B-ceiling acceptance for Nordic (strongest blue prior checkpoint-wide).

## Tests / Verification

**Issue 1 (hair SKILL.md):**
- `grep "chestnut\|champagne\|jet black\|honey" ~/.claude/skills/nsfw-hair/SKILL.md` → must show banned + replacement in both Banned Tokens table and Safe Replacements section

**Issue 2 (checkpoint routing):**
- `grep "dominican\|Dominican" ~/.claude/skills/nsfw-checkpoints/SKILL.md` → must show PMP
- `grep "checkpoint" D:/.04_Prism/.agents/arc_ethnicity_overlays/dominican.json` → must show pornmasterProPony

**Issue 3 (seed locks):**
- `grep "LOCKED" D:/.04_Prism/.agents/nsfw/gold-seeds-database.md | wc -l` → must be ≥ 14 (3 existing + 11 newly locked)

**Issue 4 (SOP doc):**
- `ls D:/.04_Prism/.agents/nsfw/GENERATION-SOP-32.md` → file exists
- `grep "32" D:/.04_Prism/.agents/nsfw/GENERATION-SOP-32.md | wc -l` → at least 32 rows in table

**Issue 5 (v8 face fix):**
- `grep "horn of africa\|east african bone" D:/.04_Prism/scripts/generation/arc_ethnicity_face_validation.py` → present
- `grep "VERSION = 8" D:/.04_Prism/scripts/generation/arc_ethnicity_face_validation.py` → present

**Issue 6 (Nordic):**
- Run batch + visual review → update gold-seeds-database.md with result (S lock OR B-ceiling note)

## Conformance Checks

| Issue | Check Type | Check |
|-------|-----------|-------|
| 1 | content_check | `{file: "~/.claude/skills/nsfw-hair/SKILL.md", pattern: "chestnut.*warm dark brown"}` |
| 1 | content_check | `{file: "~/.claude/skills/nsfw-hair/SKILL.md", pattern: "champagne.*icy blonde"}` |
| 2 | content_check | `{file: "nsfw-checkpoints/SKILL.md", pattern: "Dominican.*PMP"}` |
| 2 | content_check | `{file: "arc_ethnicity_overlays/dominican.json", pattern: "pornmasterProPony"}` |
| 3 | command | `grep "LOCKED" gold-seeds-database.md | wc -l` → ≥ 14 |
| 4 | files_exist | `["D:/.04_Prism/.agents/nsfw/GENERATION-SOP-32.md"]` |
| 5 | content_check | `{file: "arc_ethnicity_face_validation.py", pattern: "horn of africa"}` |
| 5 | content_check | `{file: "arc_ethnicity_face_validation.py", pattern: "VERSION = 8"}` |

## Issues

### Issue 1: Fix nsfw-hair SKILL.md — Add Missing Token Bans
**Dependencies:** None
**Acceptance:** chestnut, champagne, jet-black hair bug sections present with safe replacements
**Description:** Add Banned Tokens section to nsfw-hair SKILL.md covering: jet_black→pure_black (aviation), chestnut→warm_dark_brown (beach/red), honey→warm_light_brown (substance), champagne→icy_blonde (coastal). Add Safe Replacements table. Update any existing entries that use banned vocabulary.

### Issue 2: Fix Dominican Checkpoint Routing (PMP Exception)
**Dependencies:** None
**Acceptance:** Dominican routes to PMP in nsfw-checkpoints SKILL.md, checkpoint-comparison-findings.md, and dominican.json overlay
**Description:** Dominican gold seed 724265 was validated on PMP (S+, all 6 acts). Update 3 locations: checkpoint routing table in nsfw-checkpoints, findings doc, and dominican.json overlay JSON.

### Issue 3: Formalize S-Tier Seed Locks (11 Archetypes)
**Dependencies:** None (runs validate_gold_seeds.py independently)
**Acceptance:** 11 S-tier archetypes updated from "lock pending" to "✅ LOCKED (v7)" in gold-seeds-database.md
**Description:** Run `validate_gold_seeds.py` for 11 pending archetypes. Visually review outputs. For confirmed S: update gold-seeds-database.md lock status. For any that degrade below S: document and mark as B-ceiling.

### Issue 4: Create GENERATION-SOP-32.md
**Dependencies:** Issue 2 (need correct Dominican checkpoint before writing SOP)
**Acceptance:** GENERATION-SOP-32.md exists with 32-row quick reference table + generation checklist + banned token list + checkpoint hard rules
**Description:** Write the unified per-ethnicity generation SOP document as specified in Implementation section. This is the primary deliverable — a practitioner should be able to generate any archetype consistently using only this document + their overlay JSON.

### Issue 5: V8 Face Fix — Ethiopian + Colombian
**Dependencies:** None (new VERSION rotation independent of seed locks)
**Acceptance:** arc_ethnicity_face_validation.py has VERSION=8, Ethiopian has bone structure tokens, Colombian has triple skin stack + fair NEG
**Description:** Update arc_ethnicity_face_validation.py with structural bone vocabulary for Ethiopian and triple-stack skin for Colombian. Bump VERSION=8. Run and review output — document grades in face-calibration-tracking.md.

### Issue 6: Nordic B→S Upgrade Attempt
**Dependencies:** None
**Acceptance:** Nordic either promoted to S with locked seed, or B-ceiling explicitly documented in gold-seeds-database.md
**Description:** Escalate blue-eye NEG to 1.6 across 5 seeds. Review output. If S: lock seed. If B: document B-ceiling acceptance with note about strongest blue prior in checkpoint.

## Execution Order

**Wave 1** (parallel, no deps): Issue 1, Issue 2, Issue 3, Issue 5, Issue 6
**Wave 2** (after Issue 2): Issue 4

## File-Conflict Matrix

| File | Issues |
|------|--------|
| `nsfw-checkpoints/SKILL.md` | Issue 2 only |
| `nsfw-hair/SKILL.md` | Issue 1 only |
| `gold-seeds-database.md` | Issue 3, Issue 6 — serial (but different archetype rows, no conflict) |
| `arc_ethnicity_face_validation.py` | Issue 5 only |
| `dominican.json` | Issue 2 only |
| `GENERATION-SOP-32.md` | Issue 4 only (new file) |

No conflicts — all Wave 1 issues touch different files.

## Cross-Wave Shared Files

No files span Wave 1 → Wave 2. Issue 4 (Wave 2) creates a new file.

## Next Steps
- Run `/pre-mortem` to validate this plan
- Run `/crank` for autonomous execution
- After completion: run `validate_consistency.py` to baseline consistency metrics
