# ADR 0052: RLY hub author-vault dual-read hardening and cross-repo meter method IDs

- **Status:** Accepted
- **Implementation:** Done (Waves 1A–1D, 2A–2D + Stage 6 Grok adversarial review PASS + residual Medium/Low fixes verified on CPU; zero GPU renders; landed `675fedc`, `044fb90`)
- **Verified by:** `pytest scripts/hub_tests/test_rly_cast_paths.py scripts/hub_tests/test_rly_author_corpus.py scripts/hub_tests/test_rly_bust_render_kernel.py scripts/hub_tests/test_rly_lab_bench.py scripts/hub_tests/test_rly_studio_catalog.py`, `python scripts/audit_adrs.py --strict`, `python scripts/audit_generation_boundary.py --strict`
- **Date:** 2026-12-24
- **Decision owners:** User (auto-accept recommended) + Agent
- **Supersedes:** None (hub-side adapter deepening for the Veil ADR at D:\.135_Veil_RLY\docs\adr\0052-rly-author-media-in-media-vault.md; repo-qualified sequence — does not collide with `.135` `0052`)

## Context

Two parallel Stage 2A Grok 4.7 reviews (Code + Architecture) on the 10 modified `.000_CUI` files (`rly_cast_paths.py`, `rly_author_corpus.py`, `rly_bust_render_kernel.py`, `rly_lab_bench.py`, `rly_studio_catalog.py` + tests) and the newly landed studio stack (`.135_Veil_RLY`, `.137_Atlas_Ref_Eval`, `.102_Chromatic_Tele`, `.130_CSS` `detailed-reviewer`, `Studio_Brain`) identified these concrete defects:

1. **Vault write fence fails open (`Critical`):** `scripts/rly_author_corpus.py` `_author_dir_is_media_vault()` catches `CastPathError` and returns `False`, letting `--backfill-txt` proceed toward `.136` without `--allow-vault-write` if media-root re-read fails.
2. **Overloaded `None` from `resolve_author_dir()` (`High`):** `scripts/rly_cast_paths.py` returns `None` both when a vault slug folder is absent and when it exists but escapes containment. Callers diverge: `rly_bust_render_kernel.py` falls back to fake `'01.jpg'`, `rly_lab_bench.py` fail-closes, and `rly_studio_catalog.py` reports `author_txt=0`.
3. **Unresolvable vault `rel_path` in corpus (`High`):** `_harvest_rel_path()` emits bare `{slug}/{name}` for vault rows, which `scripts/rly_author_macro_report.py` `_rebase_rep_path()` resolves against `Models/loras/Krea2/characters/RLY_Thot`, producing dead thumbnails for vault-backed cards.
4. **Cross-repo meter method drift (`Critical/High`):** Four producers reuse `spec_clip_pct` / `lap1024` / `noise_proxy` names with different algorithms:
   - `.000_CUI` `scripts/rly_lab_readiness.py` (`rly.lab_eval.v1`, sole producer accepted by `.102` `review_lane.py`): LANCZOS resize to `1024`, `gray >= 250`, `spec_threshold=250`, Gaussian `sigma=1.0` residual std.
   - `.135_Veil_RLY` `pipeline/cv_audit_worker.py` (`rly.image_audit.v1`): `INTER_AREA` downscale-only, `any(BGR >= 253)`, 3x3 Gaussian residual std.
   - `.137_Atlas_Ref_Eval` `pipeline/control_metrics.py` (`atlas_ref_audit.v1`): `INTER_AREA`/`INTER_LINEAR` resize to `1024`, native `max(BGR) >= 253`, MAD noise proxy, plus `face_lap256`.
   - `.130_CSS` `prototypes/detailed-reviewer/cv_mask_helper.py`: `MAX_DIM=512` `lap_var` (labeled `lap1024` in `app.js`), InsightFace candidates omit `Models/insightface` ahead of `~/.insightface`.
5. **Hardening & API seams (`Medium/Low`):** `configured_media_root()` omits nesting/forbidden-dir checks (`.000_CUI`, `.135`, `.116_Ref_Media`) and allows a file-valued TOML `media_root`; callers reach into private `_is_safe_slug`; `rly_bust_render_kernel.py` uses bare `json.loads`; `Studio_Brain` `Cross_Repo_Contracts.md` and `.102` `TELEMETRY_CONTRACT.md` omit the new `.135`/`.136`/`.137`/`.138`/`rly.lab_eval.v1` contracts.

## Grilling Decisions (Auto-Accepted)

- **Decision owners:** User (auto-accept recommended) + Agent
- **Q1 — Structured `resolve_author_dir_result()` + fail-closed `resolve_author_dir()`:** Add `AuthorDirResolution` (`status`: `"vault_hit" | "shelf_fallback" | "missing" | "rejected"`, `author_dir`, `containment_root`, `source`, `reason`) and public `is_safe_slug()` in `scripts/rly_cast_paths.py`. Keep `resolve_author_dir()` as a compatibility wrapper that raises `CastPathError` when a vault slug dir exists but fails containment (shelf fallback only when absent). *Rationale:* Separates missing from unsafe escape so callers cannot silently degrade to `'01.jpg'` or empty harvests. *Rejected:* Keeping overloaded `None`.
- **Q2 — Fail-closed media-root validation:** Copy nesting and forbidden-dir guards (rejecting `.000_CUI`, `.135`, `.116_Ref_Media`, and forbidden dir names) into `configured_media_root()`; reject file-valued TOML `media_root` while keeping absent-on-disk allowed for CI. *Rationale:* Matches `.135` `rly_cast_config.py` / `pipeline/config.py` safety posture. *Rejected:* Weaker hub-only validation.
- **Q3 — Fail-closed vault write fence + `vault:` locator in corpus:** In `scripts/rly_author_corpus.py`, never swallow `CastPathError` in `_author_dir_is_media_vault()`; refuse `--backfill-txt` if vault membership cannot be proved. Emit `vault:{slug}/{name}` for vault-backed `rel_path` rows and update `scripts/rly_author_macro_report.py` `_rebase_rep_path()` to resolve `vault:` against `media_author_root()` (shelf rows remain `{Folder}/author/{name}`). *Rationale:* Closes the Critical write-fence leak and dead macro thumbnails without mutating live DBs. *Rejected:* Storing ambiguous bare `{slug}/{name}`.
- **Q4 — Caller seam cleanup & duplicate-key guard:** Migrate `rly_author_corpus.py`, `rly_bust_render_kernel.py`, `rly_lab_bench.py`, and `rly_studio_catalog.py` onto public `is_safe_slug()` / `resolve_author_dir_result()`, catch `CastPathError` cleanly at CLI boundaries, and reject duplicate JSON keys when reading `character.json` in `rly_bust_render_kernel.py`. *Rationale:* Removes private `_is_safe_slug` leaks and silent degradation. *Rejected:* Leaving callers to reinterpret `None` or swallow errors differently.
- **Q5 — Named meter method IDs without changing lab math:** Keep `scripts/rly_lab_readiness.py` meter math unchanged (`gray >= 250`, `LANCZOS 1024`, `spec_threshold=250`). Tag `.137` audit output with explicit `meter_method` (`atlas_ref_cv_v1_ch253_mad`), label `.130` `app.js` 512px `lap_var` honestly (no `lap1024` alias) and search `D:\.000_CUI\Models\insightface` before `~/.insightface`, and document `rly.lab_eval.v1` as the sole lab meter accepted by `.102` `review_lane.py` inside `TELEMETRY_CONTRACT.md`. *Rationale:* Prevents false cross-repo metric comparisons without breaking existing calibrated lab outputs. *Rejected:* Rewriting `rly_lab_readiness.py` math or unifying Python imports across repos.
- **Q6 — Docs sync & strict non-goals:** Refresh `D:\.000_Studio_Brain\10-Repos\Cross_Repo_Contracts.md` and `docs/rly/README.md` to reflect `.135`/`.136`/`.137`/`.138`/`.130`/`rly-voice`. Defer custom-node `rly_author_paths.py` parity (nested repos), `Chromatic_Router` `qwen-tts` launcher config, `rly_identity_eval.py` `--slug` flag, and shelf `author/` deletion. Zero GPU runs, zero live DB writes, zero commits/pushes. *Rationale:* Scopes this loop tightly to safe, reversible CPU-verified deepening. *Rejected:* Bundling unrelated ops/nested-repo changes or mutating live data.

## Wave Plan (Disjoint File Ownership)

- **Wave 1 (parallel):**
  - **1A (`.000_CUI`):** `scripts/rly_cast_paths.py`, `scripts/hub_tests/test_rly_cast_paths.py`
  - **1B (`.137_Atlas_Ref_Eval`):** `pipeline/control_metrics.py`, `pipeline/eval_pipeline.py`, `pipeline/schemas/atlas_ref_audit.v1.schema.json`, `pipeline/tests/` (meter method ID only; no math changes)
  - **1C (`.130_CSS`):** `prototypes/detailed-reviewer/cv_mask_helper.py`, `prototypes/detailed-reviewer/app.js`, `prototypes/detailed-reviewer/RESUME.md`
  - **1D (docs):** `D:\.000_Studio_Brain\10-Repos\Cross_Repo_Contracts.md`, `D:\.102_Chromatic_Tele\docs\TELEMETRY_CONTRACT.md`
- **Wave 2 (parallel, after 1A completes):**
  - **2A (`.000_CUI`):** `scripts/rly_author_corpus.py`, `scripts/rly_author_macro_report.py`, `scripts/hub_tests/test_rly_author_corpus.py`, `scripts/hub_tests/test_rly_author_macro_report.py` (if present)
  - **2B (`.000_CUI`):** `scripts/rly_bust_render_kernel.py`, `scripts/hub_tests/test_rly_bust_render_kernel.py`
  - **2C (`.000_CUI`):** `scripts/rly_lab_bench.py`, `scripts/hub_tests/test_rly_lab_bench.py`
  - **2D (`.000_CUI`):** `scripts/rly_studio_catalog.py`, `scripts/hub_tests/test_rly_studio_catalog.py`
- **Merge owner (parent):** `docs/adr/0052-rly-hub-author-vault-dual-read-and-meter-method-ids.md`, `docs/adr/README.md`, `docs/rly/README.md`.

## Consequences

- Closes the vault write-fence fail-open leak and dead macro thumbnail locator.
- Eliminates overloaded `None` ambiguity across all staying lab readers in `.000_CUI`.
- Makes cross-repo metric provenance explicit (`rly.lab_eval.v1` vs `rly.image_audit.v1` vs `atlas_ref_cv_v1_ch253_mad` vs Mask Lab `512px`).
- Existing `rly_lab_readiness.py` outputs and `.102` `review_lane.py` pins remain 100% unchanged.
- Follow-up: custom-node `rly_author_paths.py` parity across the 3 nested packs, `rly_identity_eval.py --slug`, `Chromatic_Router` `qwen-tts` launcher, and `.135` optional `face_lap256`.

## Validation

- `.000_CUI` hub tests pass on `ComfyUI-Art\.venv` (`test_rly_cast_paths.py`, `test_rly_author_corpus.py`, `test_rly_bust_render_kernel.py`, `test_rly_lab_bench.py`, `test_rly_studio_catalog.py`, and macro report tests if present).
- `.137_Atlas_Ref_Eval`: `pytest pipeline/tests` and `python scripts/audit_adrs.py --strict`.
- `.130_CSS`: `py_compile`, `node --check`, and InsightFace root precedence + label verification.
- `python scripts/audit_adrs.py --strict`, `python scripts/audit_generation_boundary.py --strict`, and `git diff --check` clean in `.000_CUI`.
- Zero GPU calls, zero live DB writes, zero edits to frozen author cards / `.116_Ref_Media` / `.136` / `.138` binaries.
