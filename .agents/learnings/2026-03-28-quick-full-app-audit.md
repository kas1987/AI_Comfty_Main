---
type: learning
source: retro-quick
date: 2026-03-28
---

# Learning: Full-App Best-Practices Audit — MetaChromatic Model Browser

**Category**: process
**Confidence**: high

## What We Learned

Running a systematic full-app audit across HTML, Python scripts, and JSON DBs surfaces distinct issue classes per layer:

**HTML (VEIL):**
- Ghost/reveal pattern is incomplete when opacity base state exists but no hover state to animate TO — both halves needed
- `progress_dashboard.html` had wrong `--transition: 0.3s` (should be `0.45s ease`)

**Python scripts (hardcoded paths):**
- Use `Path(__file__).resolve().parent` not `Path("D:/.000_AI/...")` — portability and robustness
- Cross-project paths (e.g. `D:/.04_Prism/...`) derive the drive root from `Path(__file__).resolve().anchor` then reconstruct
- CWD-relative `open('file.json')` must be replaced with `Path(__file__).parent.parent / 'file.json'`
- `mkdir(exist_ok=True)` before writing to output dirs eliminates silent failures

**JSON DB cleanup pattern:**
- Separate `_archive/cleanup_logs/` and `_archive/stale_reports/` subdirs keep root lean
- Stale criteria: operational log files >30 days old with no active consumer scripts

**DB enrichment strategy:**
- Adding `gallery_folders` to `_model_database.json` eliminated normalized-JSON fetches for 277/1877 models
- Enrichment script (`_enrich_gallery_paths.py`) scans `{model_dir}/galleries/` at build time, writes into the DB
- Frontend reads `model.gallery_folders` to seed `discoverGalleryFolder` candidates, falls back to normalized JSON probe only when field absent

## Source

Full-app audit session — MetaChromatic model browser, 2026-03-28. Covers view_database.html, progress_dashboard.html, 15 root Python scripts, 26 scripts/ scripts, and 42 root JSON files.
