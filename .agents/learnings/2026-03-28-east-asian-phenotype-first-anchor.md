---
type: learning
source: retro-quick
date: 2026-03-28
---

# Learning: Phenotype-First Anchor for East Asian Archetypes on CRP

**Category**: architecture
**Confidence**: high

## What We Learned

CRP V16 has an overwhelmingly strong Latina prior for dark-haired women. For East Asian archetypes (Japanese, Korean), the nationality token `(japanese woman:1.4)` is not strong enough to override this prior — all outputs drift to Latina regardless of nationality token weight.

**Solution**: Drop the nationality token as the lead anchor. Replace with anatomical phenotype descriptors:
- `(monolid eyes:1.6), (single eyelid:1.5), (epicanthic fold:1.4)` as FIRST tokens in NAT_ANCHOR_OVERRIDE
- Latin NEG must be escalated to 1.6 (not 1.4)
- Add to NEG: `(olive skin), (full lips), (thick lips), (round eyes), (double eyelid)` at 1.3–1.5 weights
- Add monolid anatomy to SKIN_ANCHORS alongside skin tone tokens

This is the same pattern that fixed Italian (drop nationality, lead with `southern european woman`) and Lebanese (lead with `levantine woman`).

## Why It Matters

The phenotype-first strategy is a generalizable solution for any archetype where the checkpoint's prior overwhelms a nationality token. When B-ceiling is caused by prior dominance (not capability ceiling), this approach can promote to S-tier.

## Source

v13 batch validation (2026-03-28). v12 Japanese/Korean 4/4 outputs read Latina. v13 4/4 outputs S-tier.
