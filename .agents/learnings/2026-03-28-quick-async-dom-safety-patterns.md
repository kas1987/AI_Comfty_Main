---
type: learning
source: retro-quick
date: 2026-03-28
---

# Learning: Async DOM Safety Patterns in Vanilla JS

**Category**: debugging
**Confidence**: high

## What We Learned

Three critical guards for async callbacks that mutate DOM:

1. **`section.isConnected` before DOM mutation** — profile drawer can be closed mid-gallery-probe; check `isConnected` before `removeChild`/`appendChild` or you'll throw on detached nodes.
2. **`AbortController` on profile close** — `activeProfileController.abort()` in `closeProfile()` prevents orphaned fetch/HEAD-probe chains from writing to closed/replaced panels.
3. **`placeholder.parentNode === section`** — even with `isConnected` guard, a second profile open can swap the section; verify `parentNode` identity before `removeChild`.
4. **CSS transition base-state omission** — transitions defined only on `:hover` cause jarring instant state changes. Always define `transition: property var(--transition)` on the base selector, not just `:hover`.
5. **Export anchor `.click()` without DOM attachment** — Firefox drops `<a>` download clicks unless element is in DOM; append, click, then remove + `setTimeout(revokeObjectURL, 1000)`.

## Source

E2E audit of MetaChromatic model browser favorites system, 2026-03-28. Bugs found during async gallery folder probe + profile drawer lifecycle testing.
