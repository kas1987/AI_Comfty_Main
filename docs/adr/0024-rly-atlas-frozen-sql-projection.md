# ADR 0024: Frozen schema-driven SQLite projection for the RLY Atlas

- **Status:** Accepted
- **Implementation:** Done (`docs/rly/schema/rly_atlas_v1.sql`, `scripts/rly_atlas_db.py`, `scripts/audit_rly_atlas.py`)
- **Verified by:** `python scripts/rly_atlas_db.py verify`, `python scripts/audit_rly_atlas.py --strict --verify-db`, `pytest scripts/hub_tests/test_rly_atlas_db.py`, `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-21
- **Decision owners:** User + Agent
- **Supersedes:** None

## Context

ADRs 0008–0023 established 142 tracked JSON files under `docs/rly/` (51
identity locks, 82 character profiles, and 7 companion files) guarded by
`scripts/audit_rly_atlas.py --strict`. Consumers (`.110`, `.115`, `.122`, and
ComfyUI workflows) need a single, fast, read-only, schema-enforced SQL surface
without turning SQLite into a competing write model or committing binary `*.db`
files to git (`.gitignore` and `.githooks/pre-commit` block `*.db`/`*.sqlite`).

## Decision

1. **JSON stays source of truth (`Q1A`).** Tracked JSON under `docs/rly/` is
   authoritative; SQLite is a deterministic, rebuildable, read-only projection.
2. **Engine and paths (`Q2A`).** Use stdlib SQLite (`3.45+`, `STRICT` tables,
   `FOREIGN KEY`s, `CHECK` constraints). Track DDL at
   `docs/rly/schema/rly_atlas_v1.sql`. Build the git-ignored database at
   `.80_DBs/rly_atlas/rly_atlas.db` (matching `.80_DBs/watermarks/`).
3. **Freeze and provenance (`Q3A`, `Q6A`, `Q7A`).** `atlas_meta` stores
   `schema_version`, `contract_version`, `built_from_sha256` (sorted SHA-256
   over all input JSONs + DDL), row counts, and `frozen = 1`. No wall-clock
   timestamp is stored inside SQLite so rebuilds stay byte-deterministic; build
   timing lives in a sibling git-ignored `build_receipt.json`. `BEFORE
   INSERT/UPDATE/DELETE` triggers abort writes on every table while
   `atlas_meta.frozen = 1`. `scripts/rly_atlas_db.py build` builds in a temp
   file, verifies contracts, atomically swaps into place, and sets the OS
   read-only attribute; consumers open with `?mode=ro`.
4. **Hybrid relational + JSON schema (`Q4A`, `Q8A`).** Normalized `STRICT` core
   tables (`rly_veil_sister`, `rly_character`, `rly_roster_status`,
   `rly_identity_lock`, `rly_lock_frame`, `rly_lock_conflict`,
   `rly_social_edge`, `rly_voice`, `rly_build_set`, plus `atlas_meta`) carry
   `CHECK` constraints mirroring ADRs 0008–0023 (age `< 21` desire withholding,
   virgin `kinks` empty, XTTS codes, MBTI E/I alignment, single-backslash
   `lora_relpath`, unlocked recipe nulls, directed social edges preserving
   asymmetric friend-vs-acquaintance ranking). Full nested JSON documents live
   in `profile_json`, `lived_json`, and `canon_json` columns.
5. **RLY-only boundary and views (`Q5A`).** Never mix `.101` real-performer
   Model Slugs into this database. Expose five read-only views:
   `v_lock_ready`, `v_prompt_defaults`, `v_voice_tts`, `v_social_mutual`, and
   `v_identity_conflicts`. Leave `.122`/`.110`/`.101` consumer wiring for a
   later wave.
6. **Verification and CI (`Q9A`).** `scripts/hub_tests/test_rly_atlas_db.py`
   builds hermetically in `tmp_path` and checks every constraint, FK, freeze
   trigger, view, determinism hash, and parity rule. Workstations verify the
   built DB via `python scripts/audit_rly_atlas.py --strict --verify-db`.
   `backup_db.ps1` stays unchanged because the DB is rebuildable from git.

## Grilling Decisions (Confirmed 2026-12-21)

- **Q1A:** Tracked JSON under `docs/rly/` is SoT; SQLite is a frozen projection.
- **Q2A:** SQLite `STRICT` DDL at `docs/rly/schema/rly_atlas_v1.sql`; DB at `.80_DBs/rly_atlas/rly_atlas.db`.
- **Q3A:** `atlas_meta` provenance + `built_from_sha256` + `frozen = 1`.
- **Q4A:** Hybrid normalized core tables + typed JSON payload columns.
- **Q5A:** RLY-only DB + 5 views + `scripts/rly_atlas_db.py` CLI; defer cross-repo wiring.
- **Q6A:** Omit `built_at` from SQLite for determinism; write `build_receipt.json` beside the DB.
- **Q7A:** SQL freeze triggers + `?mode=ro` + OS read-only attribute cleared/re-applied on swap.
- **Q8A:** Directed `rly_social_edge(src_slug, dst_slug, kind)` rows with mutual audit checks.
- **Q9A:** Hermetic pytest suite + optional `--verify-db` on `audit_rly_atlas.py`; skip `backup_db.ps1`.

## Consequences

- Downstream tools get a fast, single-file, contract-enforced SQLite read model
  with zero external database servers and zero git bloat.
- Any edit to `docs/rly/` makes `--verify-db` report stale until rebuilt with
  `python scripts/rly_atlas_db.py build`.

## Validation

- `python scripts/rly_atlas_db.py build`
- `python scripts/rly_atlas_db.py verify`
- `python scripts/audit_rly_atlas.py --strict --verify-db`
- `pytest scripts/hub_tests/test_rly_atlas_db.py`
- `python scripts/audit_adrs.py --strict`
