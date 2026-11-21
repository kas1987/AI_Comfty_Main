---
id: pre-mortem-2026-03-28-nsfw-consistency
type: pre-mortem
date: 2026-03-28
source: "[[.agents/plans/2026-03-28-nsfw-consistency-golden-seeds-sop.md]]"
prediction_ids:
  - pm-20260328-001
  - pm-20260328-002
  - pm-20260328-003
  - pm-20260328-004
  - pm-20260328-005
---

# Pre-Mortem: NSFW Consistency System — Golden Seeds & SOP

## Council Verdict: WARN

Scope Mode: HOLD SCOPE

| ID | Judge | Finding | Severity | Prediction |
|----|-------|---------|----------|------------|
| pm-20260328-001 | Feasibility | VERSION in arc_ethnicity_face_validation.py is already v11, not v7. Plan says "bump VERSION=8" — this would go BACKWARDS, invalidating v9/v10/v11 seeds | **critical** | Script runs with VERSION=8, derives old seeds, corrupts 32-archetype validated state |
| pm-20260328-002 | Spec-Completeness | dominican.json has NO `checkpoint` field — no overlay JSON has one. Plan says "update checkpoint field" but the field doesn't exist in the schema | **significant** | Issue 2 writes a non-standard field or silently finds nothing to update |
| pm-20260328-003 | Feasibility | validate_gold_seeds.py requires ComfyUI running at 127.0.0.1:8188 and uses hardcoded CRP checkpoint for ALL archetypes. Issue 3 as written will only confirm CRP seeds, not PMP seeds (for Dominican, Colombian, French, Spanish, Persian, Lebanese, Latin, Mexican) | **significant** | Dominican/Colombian/Latin PMP seeds cannot be confirmed by this script — creates false CRP lock |
| pm-20260328-004 | Missing-Requirements | nsfw-hair SKILL.md already documents all 4 bans inline (jet, chestnut, honey, champagne) — scattered through color family rows. Issue 1 misdiagnoses the problem as "missing docs" — it's actually "missing a consolidated Banned Tokens section at the top" | **low** | Issue 1 adds redundant documentation rather than the needed consolidation section |
| pm-20260328-005 | Scope | Colombian SKIN_ANCHORS in arc_ethnicity_face_validation.py already has `warm copper tan skin:1.5` (amber→copper fix was applied). Issue 5 partially duplicates existing work for Colombian | **low** | Unnecessary overwrite of already-correct Colombian token |

---

## Pseudocode Fixes

**Finding pm-20260328-001 — VERSION must increment forward, not reset**

```python
# WRONG (plan says):
VERSION = 8

# CORRECT: check current value first
# Current: VERSION = 11
# Must increment to:
VERSION = 12  # v12: Ethiopian structural bone tokens + Colombian skin triple-stack

# Scope the seed rotation to affected archetypes only if possible
# OR accept full 32-archetype seed rotation with v12 validation run
```

Affected files: `D:/.04_Prism/scripts/generation/arc_ethnicity_face_validation.py`

**Finding pm-20260328-002 — dominican.json has no checkpoint field**

The overlay JSON schema does not include a `checkpoint` field in any of the 32 files. The routing information lives only in `nsfw-checkpoints/SKILL.md` and `checkpoint-comparison-findings.md`.

Fix options:
```python
# Option A: Add checkpoint field to overlay JSON schema (extend schema for all 32)
# dominican.json addition:
{
  "checkpoint": "pornmasterProPony_realismV1",
  "checkpoint_reason": "gold seed 724265 validated on PMP, S+, all 6 acts"
}

# Option B: Don't touch overlay JSONs — only update SKILL.md and findings doc
# This is simpler and avoids schema drift across 32 files
```

**Recommendation:** Use Option B for Issue 2 (only update skill + findings doc). Adding `checkpoint` field to overlay JSON schema requires updating all 32 files + any consumers that parse the schema.

Affected files: `~/.claude/skills/nsfw-checkpoints/SKILL.md`, `checkpoint-comparison-findings.md`

**Finding pm-20260328-003 — validate_gold_seeds.py uses CRP only**

```python
# validate_gold_seeds.py hardcodes:
CKPT = ".01_Best\\CyberRealisticPony_V16.0_FP16.safetensors"

# PMP-routed archetypes (Dominican, Colombian, French, Spanish, Persian, Lebanese, Latin, Mexican)
# need a SEPARATE validation run with PMP checkpoint
# Add to Issue 3 description:
PMP_ARCHETYPES = ["dominican", "colombian", "french", "spanish", "persian", "lebanese", "latin", "mexican"]
CRP_ARCHETYPES = [all others]

# Run: python validate_gold_seeds.py --only "korean,indian,..." (CRP subset)
# Run: python validate_gold_seeds.py --ckpt PMP --only "dominican,colombian,..." (PMP subset)
```

Affected files: `D:/.04_Prism/scripts/generation/validate_gold_seeds.py` (may need --ckpt flag), Issue 3 description

---

## Shared Findings

- Plan's baseline audit correctly identifies 3 locked seeds but the VERSION assumption (v7) is stale — current is v11
- nsfw-hair SKILL.md is more complete than research estimated; the real gap is a top-of-file consolidated banned tokens section

## Known Risks Applied

- `checkpoint-routing-mismatch` — Dominican PMP routing is a real gap, but the fix scope (overlay JSON) was over-specified. SKILL.md + findings doc is sufficient.
- `version-regression` — Classic pre-mortem pattern: plan says "set version to X" without reading current version. Always `grep VERSION` before setting.

## Concerns Raised

1. SOP table has 27 placeholder seeds marked `*` — the document will be useful only after Issue 3 completes. Consider blocking Issue 4 on Issue 3 completion, not just Issue 2.
2. Issue 3's archetype list has 16 names in description but 11 claimed in subject — pick one count and verify the exact list against `gold-seeds-database.md`

## Recommendation

**WARN — ADDRESS 2 issues before implementing, accept 3 low-severity findings:**

1. **Fix Issue 5**: Change `VERSION = 8` → `VERSION = 12` (increment from current 11)
2. **Fix Issue 2**: Remove "update dominican.json checkpoint field" — overlay JSONs have no checkpoint field. Limit to SKILL.md + findings doc only.
3. **Fix Issue 4 dependency**: Add Issue 3 as a blocker for Issue 4 (SOP must have confirmed seeds, not placeholders)
4. **Fix Issue 3**: Split archetype list into CRP-validated vs PMP-validated — validate_gold_seeds.py only confirms CRP seeds

## Decision Gate

[x] PROCEED - After addressing 4 items above
[ ] ADDRESS - Fix concerns before implementing
[ ] RETHINK - Fundamental issues, needs redesign
