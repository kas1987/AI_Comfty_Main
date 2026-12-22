# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- Primary user: The studio owner / sole reviewer performing human-in-the-loop (HITL) quality passes across the 78 active adult RLY Veil character profiles (`inferred` — derived from ADR 0029 and repo context; no multi-user roles or auth exist).
- Situation & job: Rapidly scanning author plates alongside structured profile metadata to catch contradictions (e.g., age vs. age bracket, car vs. commute), thin prose, template seams, and archived under-21 cards, then jotting per-character fix notes.

## Product Purpose

A local Vite + React + Rust review workbench that reads the live hub profiles in `docs/rly/profiles/` and pairs them with each character's author plates in `Models\loras\Krea2\characters\RLY_Thot\{Name}\author\`. Success means spotting and logging every P0–P3 issue across all 78 active profiles quickly without switching between raw JSON files and image folders.

## Positioning

Reads the canonical hub profile JSONs and author plates live on disk and computes HITL flags (P0–P3) in Rust on read—never copying canon into a second store and never substituting LoRA preview images for author plates.

## Operating Context

- Local-only workstation tool: Vite dev UI on `http://127.0.0.1:5174`, Rust API on `http://127.0.0.1:8788`, launched via `.00_Starter_BATs\Start_RLY_HITL_Viewer.ps1` or `npm run server` + `npm run dev` from `apps/rly-hitl/`.
- Per-character review notes persist directly to `docs/rly/hitl_notes/{slug}.txt` (`Ctrl+\``).
- Per-character analysis history is read from `docs/rly/analysis/characters/{slug}.json` when that sidecar exists. Missing sidecars are treated as absent.
- Images start blurred by default (`B` toggles) to match the sibling Atlas review apps.
- Cached 440px WebP thumbnails are generated read-only into `apps/rly-hitl/.cache/thumbs/` via `python apps/rly-hitl/scripts/build_thumbs.py`; the hero still serves original full-resolution files.
- Workspace layout preferences (theme, blur, open cards, drawer widths, minimized state) persist locally in browser `localStorage`.

## Capabilities and Constraints

- Confirmed functionality:
  - Live roster loading, search (name, slug, city), and P0–P3 priority filtering.
  - Organized 4-stage metadata review tabs (`Vitals → Background → Personality → Lifestyle → Lived week` | `Social → MBTI → Personality layers → Veil bond` | `Desire → Health → Service` | `Prompt`), with `Core`, `Flags N`, and close-all (`× N`) quick controls.
  - Consolidated summary cards with inline contradiction highlights, flag digests, and a pop-out detail review view supporting `Review`/`JSON` toggle, `←`/`→` card navigation, `Esc` close, and `Lived week` group filtering.
  - Resizable, minimizable side drawers (`[` and `]`), full-canvas gallery mode (double-clicking the character name tab), bottom auto-saving notes panel (`Ctrl+\``), and 3 chrome themes (`blue`, `purple`, `dark`).
  - Read-only on profiles and source media: viewer computes flags as a review aid and does not mutate `review_status` or author profile JSONs.
  - Read-only analysis history on the dossier: pass ids, still-pass final direction, population bust action and cup, and family match. The viewer never writes analysis files.
- Technical constraints:
  - Local loopback binding only (`127.0.0.1`).
  - Author plates only (no LoRA preview substitution); handles `.jpg` files that are actually PNG, WebP, or MP4 by sniffing magic bytes.
  - Source media can exceed 37 MB per file; thumbnails must remain cached/lazy-loaded to stay responsive.
  - Notes `PUT` remains the only viewer write.
- Decided product facts:
  - Reviewers do not edit profile fields in the UI. Canon stays single-source; notes save separately.
  - Flipping `review_status` from `unreviewed` stays outside this app. Sign-off remains a validated CLI pass.
  - Analysis history is read-only in the viewer.
- Explicitly undecided product facts:
  - Whether `buildPath` for future Impeccable visual work should be `comp` or `code` (unset in `.impeccable/config.json`).

## Brand Commitments

- Name: **RLY HITL** (local profile review workbench).
- Binding media/contract rules confirmed in review:
  - Images start blurred (`B` toggles).
  - Portrait aspect lock (`3 / 4`) on roster thumbs, hero, and plates.
  - No printed name, age, P0 badge, or caption bar on roster cards (personal marker signature only); no filename bar on plate thumbnails, even on hover.
  - Title-bar actions remain icon-only (`theme`, `blur`, `notes`, `[`, `]`).
  - Scrollbars remain hidden while preserving mousewheel scrolling.

## Evidence on Hand

- 78 live adult character profiles under `docs/rly/profiles/*_profile.json` with uniform schema (`background`, `personality`, `personality_layers`, `vitals`, `veil_bond`, `social`, `desire`, `lifestyle`, `lived`, `mbti`, `health`, `service`, `prompt_clauses`).
- 1,054 author plate files (`Models/loras/Krea2/characters/RLY_Thot/*/author/`, ~3.8 GB source; 1,017 cached 440px WebP thumbs totaling 31.96 MB).
- 78 analysis history sidecars under `docs/rly/analysis/characters/{slug}.json`.
- Rust unit tests (`apps/rly-hitl/server/src/flags.rs`, `photos.rs`, `main.rs`): flag, media-name, and analysis-sidecar path checks, including path-escape rejection.
- ADR context: `docs/adr/0028-rly-hitl-lived-in-review.md`, `docs/adr/0029-rly-hitl-profile-viewer.md`, `docs/adr/0037-rly-hitl-viewer-contract-and-notes-boundary.md`, and `docs/adr/0040-rly-analysis-findings-as-historical-metadata.md`.
- Absent (must not be fabricated): external user accounts, deployment URLs, telemetry dashboards, pricing, legal pages, or public marketing copy.

## Product Principles

1. **Canon stays single-source:** compute flags live from `docs/rly/profiles/` and read author plates directly—never fork character data into a second store.
2. **Surface contradictions immediately:** default to Core Review cards and highlight disagreements (age vs. bracket, car vs. commute, under-21 gates) before deep prose.
3. **Keep media private-by-default and fast:** start blurred, serve cached thumbnails for grids, and keep full-resolution originals for the active hero.
4. **Separate review from authoring:** log human findings to `hitl_notes/{slug}.txt` rather than silently overwriting canon. Analysis history stays a read-only sidecar beside the live profile.
5. **Respect desktop workbench ergonomics:** keyboard-first toggles (`B`, `Ctrl+\``, `[`, `]`, `Esc`, `←`/`→`), hidden scrollbars, and reversible focus views.

## Accessibility & Inclusion

- Keyboard shortcuts and ARIA labels exist for title-bar controls, tabs, drawers, modal navigation, and `prefers-reduced-motion: reduce` is respected (`inferred` baseline from codebase; no formal WCAG target was specified).
