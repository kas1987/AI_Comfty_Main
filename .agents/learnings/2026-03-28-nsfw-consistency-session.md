---
id: learning-2026-03-28-nsfw-consistency-session
type: learning
date: 2026-03-28
category: process
confidence: high
---

# Learning: Always grep VERSION before setting it in any generation script

## What We Learned

When a plan specifies a VERSION constant to set (e.g., "bump VERSION=8"), always read the current value in the actual file first. In this session, the plan assumed VERSION=7 (based on a stale reference in gold-seeds-database.md) but the script was already at VERSION=11 from a prior fix. Setting VERSION=8 would have rotated all 32 seeds backwards, invalidating 4 validated versions.

## Why It Matters

VERSION bumps in hash-based seed generation rotate ALL seeds for ALL archetypes simultaneously. A regression would have invalidated months of visual validation work.

## Source

Epic nsfw-consistency-2026-03-28 — pre-mortem pm-20260328-001 caught this before implementation.

---

# Learning: Overlay JSON schema must be audited before any plan that says "update field X in Y.json"

## What We Learned

The plan said "update checkpoint field in dominican.json" but no overlay JSON has a checkpoint field — the schema never included one. The routing lives exclusively in SKILL.md and findings docs. Writing a non-standard field would have caused schema drift across all 32 files.

## Why It Matters

JSON schema drift is silent and hard to detect. A consumer parsing these JSONs would receive unexpected keys or silently ignore them.

## Source

Epic nsfw-consistency-2026-03-28 — pre-mortem pm-20260328-002 caught this.

---

# Learning: validate_gold_seeds.py is CRP-only — PMP archetypes need separate validation scripts

## What We Learned

`validate_gold_seeds.py` hardcodes `CyberRealisticPony_V16.0_FP16.safetensors` as the checkpoint. Any plan that says "run validate_gold_seeds.py for all archetypes" will silently produce CRP outputs for PMP-routed archetypes (Dominican, Colombian, French, Spanish, Persian, Lebanese, Latin, Mexican). The PMP seeds may validate correctly on CRP but produce different aesthetics.

## Why It Matters

Using the wrong checkpoint for seed validation can lock the wrong seed for production. Dominican 724265 is an S+ PMP seed — running it through CRP would produce a different grade.

## Source

Epic nsfw-consistency-2026-03-28 — pre-mortem pm-20260328-003.

---

# Learning: Pre-mortem prediction accuracy as a flywheel quality signal

## What We Learned

All 5 pre-mortem predictions in this session materialized exactly as predicted (5/5 = 100% accuracy). Tracking prediction accuracy per epic provides a quality signal for the pre-mortem process itself. High accuracy means pre-mortem is finding real failure modes, not hypothetical ones.

## Why It Matters

Pre-mortem ROI depends on accuracy. If predictions rarely materialize, the review is too conservative. If all predictions materialize, the pre-mortem is adding direct value.

## Source

Epic nsfw-consistency-2026-03-28 — cross-referencing pre-mortem predictions vs actual vibe/implementation outcomes.

---

# Learning: Research skill can undercount existing documentation — always read files, not just grep for presence

## What We Learned

The research phase identified nsfw-hair SKILL.md as "missing banned token docs." The pre-mortem found the docs existed inline in color family rows — the research had detected file presence, not doc depth. The real gap was a consolidated top-of-file section, not new documentation.

## Why It Matters

Research that reads `ls` output or superficial greps can mischaracterize the state of documentation, leading to redundant work (adding docs that exist) rather than the needed work (reorganizing docs for usability).

## Source

Epic nsfw-consistency-2026-03-28 — pre-mortem pm-20260328-004 correction.
