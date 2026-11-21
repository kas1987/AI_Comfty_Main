---
type: learning
source: retro-quick
date: 2026-03-28
---

# Learning: Favorites System in Vanilla JS Across Multiple View Contexts

**Category**: architecture
**Confidence**: high

## What We Learned

Favorites feature in vanilla JS with localStorage persistence works cleanly across profile drawer, gallery grid, and lightbox views when you use data attributes for state tracking and CSS ghost/reveal transitions for UX consistency.

Key implementation patterns:
- **Storage**: Two separate localStorage keys — `mcModelFavs` (model-level) and `mcImageFavs` (image-level) as JSON arrays hydrated into `Set` on load
- **State sync**: Use `data-row-fav`, `data-img-fav` attributes on buttons so toggle functions can `querySelector` by value to update all visible instances simultaneously (table row + profile drawer + lightbox all stay in sync)
- **Ghost/reveal**: Fav buttons on gallery thumbnails use `opacity: 0` base state with `0.45s ease` transition, revealed on hover OR when `.active` — this prevents visual clutter while keeping the affordance discoverable
- **Profile drawer**: `transform: translateX(100%)` → `translateX(0)` with `opacity: 0` → `1` at `0.45s ease` is the VEIL-compliant ghost/reveal pattern for slide-in panels
- **Lightbox keyboard shortcut**: `F` key to toggle image favorite in lightbox context adds power-user ergonomics at near-zero cost
- **Image path derivation**: `{model_slug}/galleries/unknown/{001..N}.jpg` covers most models; `model_name.toLowerCase().replace(/\s+/g,'_')` is the slug pattern; `onerror` on `<img>` hides cells with missing images cleanly

## VEIL Compliance Notes
- Remove `'Courier New', monospace` font fallbacks — VEIL requires `'JetBrains Mono'` only
- Convert `div[role="button"]` → actual `<button>` elements for stat cards
- Z-index 100/200 for modals is acceptable in standalone data-browser apps (not the ANA video app)
- `!important` on `.error` is acceptable — specificity override, not overuse

## Source

Quick capture via `/retro` — MetaChromatic model browser favorites implementation session, 2026-03-28
