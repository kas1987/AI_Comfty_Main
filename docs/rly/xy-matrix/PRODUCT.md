# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users
The studio owner / sole reviewer performing visual A/B comparisons across generated RLY stills on iPad (Safari, touch, Tailscale LAN) and desktop/laptop browsers (keyboard + mouse). No multi-user accounts or roles exist. The core job is comparing checkpoints, LoRA zone masks, `txtfusion`, trigger presence, and prompt tiers side-by-side with telemetry and author reference plates to decide which still recipe or host to promote.

## Product Purpose
**RLY XY Matrix** turns structured experiment/audit manifests (JSON) into a single, offline-safe, touch- and keyboard-friendly XY explorer with an integrated 2D Lightbox Studio. Reviewers can slice, zoom, switch axes, toggle privacy blur, enter distraction-free 2-Up side-by-side comparison, and inspect metrics/prompts without juggling folders or spreadsheets. Success means reaching repeatable visual sign-off (e.g., ADR 0043 Q2 host choice and recipe `E` vs `D`) without leaking local `file:///` paths or conflating base priors with LoRA lift.

## Positioning
A schema-driven, pure Python stdlib static HTML emitter (`scripts/rly_xy_matrix.py`) with safe `--link-mode {file,relative,none}` projection, URL/script-embed sanitization, atomic writes, and optional payload-driven 2D Studio & Prompt Analysis features. Unlike `apps/rly-hitl/` (the Vite + React + Rust canon profile viewer), **RLY XY Matrix** is strictly a generated-still experiment/audit artifact — zero server dependency, zero build step, zero writeback to character canon.

## Operating Context
- Generated from JSON manifests via CLI: `python scripts/rly_xy_matrix.py --input matrix.json --output index.html --link-mode relative`.
- Reviewed on iPad (touch swipe, `⇄` pin button, border-hugging drawer expand tabs, `viewport-fit=cover`) and desktop/laptop (2D arrow keys, mouse drag-to-compare, resizable Author Gallery drawer).
- Opened standalone or served behind a read-only local/Tailscale HTTP server (such as the scratch `ipad_hitl_server.py` serving `/phoenix/` and `/checkpoints/` with allowlisted `/full/<token>` links); `--link-mode none` avoids leaking Windows `file:///` paths over HTTP.
- Starts with a clean XY canvas by default (Story/narrative off, Legend closed, Author Gallery collapsed, privacy blur ON via `B`).
- Read-only decision aid: never mutates manifests, profiles, LoRAs, or `MODEL_HOSTS.md`.

## Capabilities and Constraints
- **Confirmed core (promoted in `scripts/rly_xy_matrix.py`):** generic N-axis JSON schema + Phoenix nested-dict adapter, switchable X/Y axes, `Swap X↔Y`, row/col zoom, dynamic filter chips, multi-select compare modal, best-metric highlight, S/M/L density, card info bar toggle (`M`), privacy blur toggle (`B`), 3-theme switcher (`Blue`/`Purple`/`Dark`, `localStorage`), full-res link gating, finite-number & schema validation, `sanitize_media_ref()`, `js_embed()` escaping, single-pass placeholder substitution, atomic writes, and multi-item stacked cells.
- **Confirmed UX in active scratch prototypes (promotion candidates):**
  - 2D XY Lightbox Studio (`xy_lightbox_studio.py`): 40px vertical right icon Nav bar (`.st-rnav`), clean 2-Up split comparison auto-collapsing all drawers, fade-away directional flash pills (`˄ Y`/`˅ Y`/`‹ X`/`› X`), swipe-away Y/X/Info drawers with border-hugging expand tabs.
  - Status-gradient Metadata & Telemetry card (`st-ok`/`st-warn`/`st-bad`), bare right-aligned `⚡` speed readout, clickable icon+value pills with floating explain popout (`#lbPillPop`).
  - Prompt-above-Settings layout with color-coded structural spans (`.pseg`) and expandable `📊` Prompt Structure & Impact panel (optional/payload-driven on promotion).
  - Hideable vertical Y-axis headers, icon-only topbar with right-aligned `[📷] [Eye] [✕]`, collapsible/resizable Author Gallery drawer, `📜` Story + `ℹ️` Legend popover, `Group` quant bands & sort selector.
- **Hard constraints:**
  - Zero external runtime/CDN dependencies; pure Python stdlib emitter.
  - Explicit `--link-mode {file,relative,none}` safety and sanitized media refs.
  - Read-only on canon and source weights; no hardcoded Windows `D:\...` paths in promoted code.
  - Privacy blur starts **ON** by default (`B` toggles) across main grid, Author Gallery, compare modal, and Studio.
  - `apps/rly-hitl/PRODUCT.md` remains untouched and authoritative for `apps/rly-hitl/` (ADR 0043 Q4).
- **Explicitly undecided:**
  - Optional `--back-url` CLI flag vs omitting `<a href="/">←</a>` when standalone.
  - Which scratch features belong in core vs payload-gated flags (`group_by`, sort selector, prompt analyzer, `is_baseline` exclusion from `bestId`, `metric.desc` popover copy).
  - Whether build-time thumbnail generation stays external or becomes optional Pillow.
  - Whether VS Code 1.151.0 Blue/Purple/Dark tokens from `apps/rly-hitl/src/vscode-tokens.css` are a binding brand commitment.

## Evidence on Hand
- Promoted builder: `D:\.000_CUI\scripts\rly_xy_matrix.py`
- Automated tests: `D:\.000_CUI\scripts\hub_tests\test_rly_xy_matrix.py` (15 test functions including XSS, link-mode, schema, and `node --check`)
- ADR authority: `D:\.000_CUI\docs\adr\0043-rly-still-recipe-knobs-identity-eval-and-xy-matrix.md` (Accepted 2026-12-23; Q2 keeps host switch & `E` vs `D` Proposed pending true Lomo `strength=0.0` base + iPad review)
- Sibling canon boundary: `D:\.000_CUI\apps\rly-hitl\PRODUCT.md`
- Active scratch prototypes: `xy_lightbox_studio.py`, `phoenix_zone_ab/build_xy_matrix_html.py`, `checkpoint_baseline_2026-12-23/build_checkpoint_xy_html.py`
- Absent (do not fabricate): multi-user auth, cloud hosting, analytics, persistent ratings/writeback, pricing, or marketing copy.

## Product Principles
1. **Self-contained & link-safe by default:** emit offline-safe HTML with explicit `file`/`relative`/`none` link gating and sanitized URLs — never assume `file:///` works on iPad or HTTP.
2. **Schema-driven, not experiment-hardcoded:** keep narratives, baselines, grouping, and prompt analyzers optional/payload-driven so future audits plug in without code forks.
3. **Touch- and keyboard-equal comparison:** fast 2D axis navigation and clean 2-Up comparison work as smoothly on iPad touch (swipe, `⇄` pin, edge tabs) as on desktop (arrows, drag, keyboard).
4. **Private-by-default & fast:** start blurred (`B`), lazy-load thumbnails in grids/rails, and load full-resolution originals only in the active lightbox with fallback to thumb.
5. **Read-only honest telemetry:** surface caveats (e.g., proxy baselines, missing face detection) visually and never silently mutate canon or host defaults.

## Accessibility & Inclusion
- Target baseline: keyboard navigation (`B`, `M`, `Esc`, `←`/`→`/`↑`/`↓`), `role="dialog"` + `aria-modal="true"` with focus trap/restore, `aria-label` on all icon-only controls, `aria-pressed`/`aria-expanded` state sync, single-key hotkey guards inside form controls, `prefers-reduced-motion: reduce`, WCAG 2.5.8 touch targets (`≥24px` desktop, larger on coarse pointers) with `env(safe-area-inset-*)`, and WCAG AA contrast across Blue/Purple/Dark themes.
- Open: no formal WCAG audit sign-off recorded yet; tracked for upcoming hardening pass.
