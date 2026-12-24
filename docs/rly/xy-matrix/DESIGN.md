# Design System — RLY XY Matrix

<!-- impeccable:design-schema 1 -->

Tokens and layout contract for the **RLY XY Matrix** explorer and its shared **2D XY Lightbox Studio** (`xy_lightbox_studio.py`, target for promotion into `scripts/rly_xy_matrix.py`). See [`PRODUCT.md`](PRODUCT.md) for product purpose and scope.

## Theme Tokens (VS Code 1.151.0 Workbench)

All surfaces respect `body[data-theme="blue" | "purple" | "dark"]` persisted in `localStorage` (`rly_xy_theme`).

| Role | Blue (default) | Purple | Dark |
|------|----------------|--------|------|
| `--bg` | `#002451` | `#1a1230` | `#1f1f1f` |
| `--chrome` | `#001126` | `#100a1c` | `#181818` |
| `--sidebar` | `#001c40` | `#161028` | `#181818` |
| `--card` | `#001c40` | `#22183c` | `#252526` |
| `--panel2` | `#001733` | `#140e24` | `#2b2b2b` |
| `--border` | `#404f7d` | `#5a4578` | `#3c3c3c` |
| `--text` / `--text-hi` | `#d6e4f5` / `#f4f8ff` | `#efe6ff` / `#f6f0ff` | `#cccccc` / `#e5e5e5` |
| `--muted` | `#99b3d6` | `#c3b0e0` | `#9d9d9d` |
| `--accent-text` | `#bbdaff` | `#d2b4ff` | `#4daafc` |
| `--ok` / `--warn` / `--bad` | `#d1f1a9` / `#ffe580` / `#ff9da4` | `#d1f1a9` / `#ffe580` / `#ff9ec8` | `#89d185` / `#cca700` / `#ff857d` |

## Prompt Category Tokens (`.modal.studio`)

| Token | Value | Category |
|-------|-------|----------|
| `--cat-subject` | `#60a5fa` | Subject & Identity |
| `--cat-framing` | `#c084fc` | Framing & Camera |
| `--cat-pose` | `#fbbf24` | Pose & Action |
| `--cat-anatomy` | `#fb7185` | Anatomy & Skin |
| `--cat-wardrobe` | `#34d399` | Wardrobe & Props |
| `--cat-lighting` | `#2dd4bf` | Lighting & Scene |

## Translucent Gradient Family

Prompt Analysis uses one coherent left-to-right gradient formula via `color-mix(in srgb, var(--seg-c) <alpha>, transparent)`:

- **Sparkline card headers (`.pa-card-head`):** `46% -> 24% -> 4%`, clipped to `background-size: calc(var(--pa-pct, 0) * 1%) 100%` (active `.hl`: `60% -> 34% -> 8%`).
- **Prompt Flow timeline slices (`.pa-tslice`):** `--tl-a1` (`30%–58%` by impact score) `-> 52% -> 14%`; non-matching slices dim to `opacity: 0.22` when `.pa-timeline.has-hl` is locked.
- **Prompt text clauses (`.pseg`):** `8%` tint + `1px` `24%` bottom border at rest; `26%` tint + `72%` border when highlighted.

## Typography & Accessibility Floor

- **UI font:** `"Segoe WPC", "Segoe UI", system-ui, -apple-system, sans-serif`
- **Numeric / code / telemetry font:** `Consolas, "Cascadia Code", "SF Mono", monospace` with `font-variant-numeric: tabular-nums`.
- **Functional floor:** `>= 11px` across Studio labels, badges, axis captions, cards, metadata footers, and educational SVG captions.
- **Contrast:** `>= 4.5:1` for body and inactive educational diagram labels (`.edu-layer` dims only geometric shapes to `0.28`; text stays `>= 0.88`).
- **Motion:** `@media (prefers-reduced-motion: reduce)` restricts transitions to non-vestibular `opacity`, `background-color`, `border-color`, and `color` (`120ms`).

## Controls, Touch Targets & Icons

- **Icon system:** Single-weight inline SVG icons (`stroke="currentColor"`, `stroke-width="1.9"`, `fill="none"`, `stroke-linecap="round"`, `stroke-linejoin="round"`) for all Studio chrome (`.st-rnav`, `#lbFull`, `#stMetaExpandBtn`, `#stMetaHideBtn`, `#stSlotBRestore`).
- **Right nav bar (`.st-rnav`):**
  - Top group: Metadata Lab (`#stEduBtn`), Prompt Structure & Impact (`#stAnalyzeBtn`), Prompt (`#stPromptBtn`), Workflow Run (`#stWorkflowBtn`, auto-hidden).
  - Bottom group (top-to-bottom): 2-Up (`#stTwoUpBtn`), X-axis (`#stXBtn`), Y-axis (`#stYBtn`), Right Drawer (`#stInfoBtn`), Privacy Blur eye (`#lbBlurBtn`), Close (`#lbClose`).
- **Slot B image card chrome:** Bare Full PNG (`#lbFull`) top-right on Row 1 of `.st-slot-hdr`. Metadata bar (`#lbMetaCard.st-foot-meta`) bottom with status gradient, deduplicated summary (no duplicate speed), bare `⚡` time, gauge toggle (`#stMetaExpandBtn`), and hide-both-bars chevron (`#stMetaHideBtn`). Hiding both bars leaves only the image and bare bottom-right `#stSlotBRestore`.
- **Targets:** Desktop `.st-bare-ico` `24×24px`, `.st-rnav .btn` `30×30px`. Coarse pointer (`@media (pointer: coarse)`): `.st-bare-ico` `32×32px`, `.st-rnav .btn` `40×40px`, `.st-restore-ico` `36×36px`, edge tabs `32px`.

## Layout Contract

- Deterministic zero-overlap `computeStudioLayout()` via `ResizeObserver` on `#stMain`: fills horizontal slack dynamically (`--side-w`, `280px–680px`), docks below as `.stack-info` when `slackW < 260px`, and switches 2-Up between 2-column and 2-row to maximize rendered image area.
- Privacy blur is ON by default (`body.blur-on`).
- Full-resolution viewer loads allowlisted paths with automatic thumbnail fallback.
