---
id: post-mortem-2026-03-28-metacromatic-favorites
type: post-mortem
date: 2026-03-28
source: "session — MetaChromatic model browser favorites implementation"
---

# Post-Mortem: MetaChromatic Favorites & VEIL Compliance

**Epic:** recent (favorites + VEIL audit on view_database.html)
**Scope:** Vanilla JS model collection browser — multi-view favorites system + frontend compliance

---

## Council Verdict: PASS (WARN)

| Judge | Verdict | Key Finding |
|-------|---------|-------------|
| Plan-Compliance | PASS | All 6 requested locations covered: table row, profile drawer, gallery grid, lightbox, filter toggle, stat card |
| Tech-Debt | WARN | Gallery image discovery assumes `unknown/` folder name — fragile across models with different gallery structures |
| Learnings | PASS | Ghost/reveal + data-attr state sync pattern is clean and reusable; dual localStorage key design is correct |

### Implementation Assessment

Delivered all requested favorites surfaces:
- **Table row** `♥` button per model, `aria-pressed` toggled
- **Profile drawer** — slide-in panel with large `♥` next to model name + full CHARACTER_PROFILE.json data
- **Gallery grid** — 4-col thumbnail grid with per-image `♥` ghost-revealed on hover
- **Lightbox** — full-screen viewer with `♥`, keyboard `F` shortcut, `←→` arrow nav, `Esc` close
- **Filter toggle** — "♥ Favs" button in controls bar
- **Stat card** — clickable favorites count in header

VEIL compliance fixes applied: font fallback stripped, `div[role=button]` → `<button>`, `focus-visible` on all interactive elements, `createElement` throughout (zero `innerHTML` with user data), `AbortController` on all fetches.

### Concerns

1. **Gallery folder discovery** — hardcoded to `unknown/` subfolder. Models with `gallery_377436/` or other named galleries won't show images in the drawer.
2. **localStorage only** — no backup/export. Browser storage clear or different browser = favorites lost.
3. **Gallery cap at 200** — models with >200 images silently truncated.
4. **Z-index undocumented** — overlay(100) and lightbox(200) are arbitrary; not registered in a z-index scale document.

---

## Learnings (Phase 2)

### What Went Well
- `createElement` + `textContent` DOM building pattern — zero XSS surface, clean readable code
- Ghost/reveal transitions (`opacity:0` base + `0.45s ease`) worked perfectly for both drawer and gallery fav buttons
- `data-*` attribute targeting for cross-view state sync — one `querySelector` keeps table row, profile btn, and lightbox in sync on toggle
- Dual localStorage keys (model-level vs image-level) kept concerns cleanly separated

### What Was Hard
- Gallery folder discovery — had to commit to `unknown/` naming convention rather than auto-probing available gallery folders
- VEIL z-index spec ambiguity — rule says max z-index 2 for UI elements, but that applies to the ANA video app context, not standalone data browsers

### Do Differently Next Time
- Before building gallery view, probe multiple gallery folder names (fetch HEAD on `unknown/`, `gallery_XXXXXX/`, then pick winner)
- Add a "export favorites" JSON download from the start — users will want backup

### Patterns to Reuse
- **Ghost/reveal fav btn**: `opacity:0` on `.fav-btn-img` base state, reveal on parent `:hover` OR `.active` class — clean affordance without visual clutter
- **Dual-key localStorage Set**: separate `modelFavs` and `imageFavs` keys avoids schema conflicts as features expand
- **Profile drawer**: `transform: translateX(100%)` hidden + `opacity:0` → both animate to normal on `.open` class — standard VEIL-compliant panel reveal

### Anti-Patterns to Avoid
- `innerHTML` for dynamic content with external data — always `createElement`/`textContent`
- Single localStorage key for mixed-type favorites — will require migration later

---

## Knowledge Lifecycle

### Backlog Processing (Phase 3)
- Scanned: 4 learnings
- Merged duplicates: 0
- Flagged stale: 0
- Score range: 7–7 (all high-confidence, all from today)

### Activation (Phase 4)
- Already in MEMORY.md: 2 (version-grep, nsfw-consistency)
- Newly promoted to MEMORY.md: 2 (phenotype-first, favorites-multi-view)
- Constraints compiled: 0 (no constraint-tagged learnings)
- Next-work items fed: 4

### Retirement (Phase 5)
- Archived stale: 0 (all artifacts <1 day old)

---

## Proactive Improvement Agenda

| # | Area | Improvement | Priority | Horizon | Effort |
|---|------|-------------|----------|---------|--------|
| 1 | repo | Auto-probe gallery folder names before building image list | P1 | next-cycle | S |
| 2 | repo | Add favorites export/import (JSON download + drag-drop import) | P1 | next-cycle | M |
| 3 | repo | Gallery pagination / virtual scroll for >200 image models | P2 | later | M |
| 4 | execution | Document z-index scale for MetaChromatic data-browser tools | P2 | next-cycle | S |
| 5 | repo | Add `Cinzel` font import for section headers (full VEIL typography compliance) | P2 | next-cycle | S |

---

## Next Work

| # | Title | Type | Severity | Source |
|---|-------|------|----------|--------|
| 1 | Probe gallery folder names dynamically before loading images | improvement | high | council-finding |
| 2 | Add favorites export/import JSON backup | improvement | medium | retro-learning |
| 3 | Gallery virtual scroll for models >200 images | tech-debt | medium | council-finding |
| 4 | Cinzel font import for VEIL full compliance | improvement | low | retro-learning |
| 5 | Add model detail URL slug routing (deep-link to profile) | improvement | medium | retro-pattern |

### Recommended Next /rpi
```
/rpi "Probe gallery folder names dynamically — fix unknown/ hardcoding in profile drawer"
```

---

## Status

[x] CLOSED — favorites implemented across all views, VEIL compliance applied, learnings captured
[ ] FOLLOW-UP — gallery folder discovery should be addressed in next cycle
