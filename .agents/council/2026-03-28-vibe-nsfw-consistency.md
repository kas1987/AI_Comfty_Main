---
id: council-2026-03-28-vibe-nsfw-consistency
type: council
date: 2026-03-28
---

# Vibe Report: NSFW Consistency System

**Files Reviewed:** 6
**Epic:** nsfw-consistency-2026-03-28

## Complexity Analysis

**Status:** ⚠️ Skipped — changes are documentation (Markdown) and prompt engineering tokens. No radon/gocyclo applicable.
Single Python function modified (`SKIN_ANCHORS` dict entry, `EYE_OVERSAT_NEG` dict entry) — complexity is O(1), not analyzable.

## Council Verdict: WARN

| Judge | Verdict | Key Finding |
|-------|---------|-------------|
| Correctness | PASS | All 6 files accurate, semantically correct, cross-references consistent |
| Consistency | WARN | `nordic_thai` uses FAIR_SKIN_LIGHTING in script (`is_fair_skin()`) but SOP table does not mark it as required |

## Shared Findings

- All banned token replacements verified against hair-calibration-findings-2026-03-27.md source data
- Dominican routing consistent across SKILL.md + findings doc (overlay JSON correctly excluded — no checkpoint field in schema)
- VERSION=12 comment accurately describes the 2 changes made

## CRITICAL Findings

None.

## INFORMATIONAL Findings

1. **SKIN_ANCHORS dict naming**: Ethiopian structural bone tokens placed in `SKIN_ANCHORS` dict, which is semantically named for skin color — misleading variable name but functionally correct (tokens are appended to POS block regardless). Refactor opportunity on next VERSION bump.

2. **GENERATION-SOP-32.md `nordic_thai` gap**: SOP `FAIR_SKIN_LIGHTING?` column shows "No" for `nordic_thai`, but `is_fair_skin()` in script returns True for `nordic_thai`. SOP is incorrect for this archetype. Low impact (B-ceiling archetype), but should be corrected.

## Prediction Correlation

- pm-20260328-001 (VERSION regression) → ADDRESSED ✅ (VERSION=12 correct)
- pm-20260328-002 (overlay JSON checkpoint field) → ADDRESSED ✅ (not modified)
- pm-20260328-003 (validate_gold_seeds CRP-only) → ADDRESSED ✅ (documented in Task 3 + SOP)
- pm-20260328-004 (nsfw-hair bans already documented) → ADDRESSED ✅ (consolidated section added)
- pm-20260328-005 (Colombian duplicate work) → ADDRESSED ✅ (not overwritten)

## Recommendation

WARN — ship with minor fix noted. Address `nordic_thai` FAIR_SKIN_LIGHTING gap in SOP as a follow-up.

## Decision

[x] SHIP — Complexity acceptable, council WARN with no critical blockers
[ ] FIX — Address concerns before shipping
[ ] REFACTOR — High complexity, needs rework
