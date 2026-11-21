---
id: learning-2026-03-28-ctx-001-archetype-context-files
type: learning
date: 2026-03-28
category: architecture
confidence: high
---

# Learning: SOP is Authoritative Over Script Data Structures

## What We Learned

When a generation SOP (GENERATION-SOP-32.md) and a validation script's helper function (`is_fair_skin()` in `arc_ethnicity_face_validation.py`) disagree on which archetypes need a setting, the SOP wins. The script function may have lagged a version or been written for a narrower purpose. In this case, `australian` was missing from `is_fair_skin()` but present in SOP-32's FAIR_SKIN_LIGHTING requirement list.

## Why It Matters

Using the script function as the source of truth would silently generate australian contexts without FAIR_SKIN_LIGHTING, producing flat/overexposed renders. The fix is to maintain a separate override set in the build script (`FAIR_SKIN_ARCHETYPES`) that reflects the SOP and carries a comment explaining the discrepancy.

## How to Apply

When building context generators that pull from multiple sources, always cross-reference script data structures against the SOP. Where they conflict, SOP wins and the override should be documented with a comment citing the source.

## Source

ctx-001 epic — build_archetype_contexts.py, FAIR_SKIN_ARCHETYPES set vs `_efv.is_fair_skin()` discrepancy.

---

# Learning: Per-Archetype Context Files Pattern — Selective Knowledge Loading

## What We Learned

The optimal pattern for minimizing agent token overhead in a multi-archetype generation system is:
1. One ~50-line `.md` file per archetype under `contexts/{nat_key}.md`
2. Each file contains ONLY: checkpoint, seed, skin tokens, hair tokens, lighting, NEGs, warnings
3. A `build_archetype_contexts.py` script that imports data from the canonical source files (no duplication)
4. Agent loads ONLY the relevant archetype file — not full skills, not KNOWLEDGE-CONSTITUTION.md

This replaces loading: nsfw-ethnicity + nsfw-checkpoints + nsfw-hair + GENERATION-SOP-32.md (~600 lines combined) with 50 lines of directly actionable tokens.

## Why It Matters

An agent generating a Korean portrait doesn't need the D-cup sag formula. An agent running PR23 taxonomy doesn't need CRP ethnicity anchors. Selective context = fewer tokens = faster agent cycles = lower cost.

## Source

ctx-001 epic. First delivery of this pattern. 32 archetypes generated successfully on first run.
