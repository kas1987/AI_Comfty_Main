# Phase 3 Summary: v13 Batch Validation

- **Epic:** v13-batch-japanese-korean-2026-03-28
- **Vibe verdict:** PASS (visual review, 4/4 images reviewed)
- **Post-mortem verdict:** PASS
- **Retro:** captured inline
- **Complexity:** standard
- **Status:** DONE
- **Timestamp:** 2026-03-28

## Results

| Archetype | Seeds | Grade | Key Finding |
|---|---|---|---|
| Japanese | 626068, 769635 | **S ↑B** | Phenotype-first anchor succeeded. Monolid/epicanthic fold clearly visible both seeds. Fair porcelain skin. Latin prior defeated. |
| Korean | 851288, 688883 | **S ↑B** | Same phenotype-first strategy. Pronounced epicanthic fold s1, clean monolid s0. Strong cheekbones, correct Korean phenotype. |

## Strategy That Worked

v11 approach (weighted nationality token `(japanese woman:1.4)` + Latin NEG 1.4) was insufficient — all 4 v12 outputs read as Latina.

v13 breakthrough: **drop the nationality token as lead, replace with anatomical phenotype descriptors**:
- `(monolid eyes:1.6), (single eyelid:1.5), (epicanthic fold:1.4)` as first tokens in NAT_ANCHOR
- Latin NEG escalated 1.4 → 1.6 across all markers
- New NEG targets: `(olive skin:1.4), (full lips:1.3), (thick lips:1.3), (round eyes:1.3), (double eyelid:1.5)`
- Monolid anatomy added to SKIN_ANCHORS

Same strategy that fixed Italian (drop `(italian woman)`, lead with `southern european woman`) and Lebanese (lead with `levantine woman`).

## Files Updated

- `gold-seeds-database.md` — Japanese: LOCKED v13 (S ↑B), Korean: LOCKED v13 (S ↑B)
- `GENERATION-SOP-32.md` — Seeds updated, Japanese+Korean removed from B-tier table, v13/v13.1 history entries
- `memory/project_nsfw_system.md` — VERSION updated to 13, lock counts updated to 24 LOCKED / 8 placeholder
