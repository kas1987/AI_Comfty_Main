---
type: learning
source: retro-quick
date: 2026-03-28
---

# Learning: Async Gallery Folder Discovery via HEAD Probe

**Category**: architecture
**Confidence**: high

## What We Learned

When serving static file galleries with unpredictable folder names (e.g. `unknown/` vs `gallery_377436/`), use an async HEAD probe strategy rather than hardcoding the folder name:

1. Build a candidate list: `['unknown']` + any IDs found in the model's normalized JSON
2. HEAD-probe `{slug}/galleries/{candidate}/001.jpg` for each — first `200 OK` wins
3. Show a "Locating images…" placeholder in the UI during the probe (replaced when ready)
4. If no folder found, show "No images found" message gracefully

This approach costs one extra HEAD request per gallery open but eliminates the fragility of hardcoded folder assumptions. The `AbortController` signal is threaded through so navigation away from the profile cancels the probe cleanly.

**Pagination pattern**: Build the full `allImages[]` array upfront (for lightbox navigation), but render only `GALLERY_PAGE_SIZE` (48) cells at a time. A "Load more (N remaining)" button appends the next page. This avoids creating hundreds of DOM nodes and lazy-loading requests on open.

## Source

Post-mortem next-work item: "Probe gallery folder names dynamically" — MetaChromatic model browser, 2026-03-28
