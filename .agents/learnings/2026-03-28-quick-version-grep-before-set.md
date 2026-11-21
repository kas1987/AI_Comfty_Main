---
type: learning
source: retro-quick
date: 2026-03-28
---

# Learning: Always grep VERSION before setting it in generation scripts

**Category**: process
**Confidence**: high

## What We Learned

When a plan says "set VERSION = N" in a hash-based seed generation script, always read the current value in the file first. In the nsfw-consistency-2026-03-28 epic, the plan said "bump VERSION=8" but the script was already at VERSION=11 from prior fixes. Setting VERSION=8 would have rotated all 32 seeds backwards, invalidating months of visual validation work. Pre-mortem caught this and the correct value was VERSION=12.

Rule: `grep "^VERSION" <script>` before specifying any version constant in a plan.

## Source

Epic nsfw-consistency-2026-03-28 — pre-mortem prediction pm-20260328-001 (CRITICAL, materialized).
