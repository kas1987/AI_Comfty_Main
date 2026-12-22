#!/usr/bin/env python3
"""Build, verify, and inspect the frozen RLY Atlas SQLite projection (ADR 0024).

Stdlib-only. Tracked JSON under ``docs/rly/`` is the source of truth. The
SQLite database at ``.80_DBs/rly_atlas/rly_atlas.db`` is a deterministic,
frozen, read-only projection guarded by CHECK constraints, FOREIGN KEYs,
and BEFORE INSERT/UPDATE/DELETE freeze triggers.

Usage:
    python scripts/rly_atlas_db.py build
    python scripts/rly_atlas_db.py verify
    python scripts/rly_atlas_db.py dump-ddl
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat
import sys
import tempfile
from typing import Any
from urllib.parse import quote

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from audit_rly_atlas import audit_rly_atlas  # noqa: E402

DEFAULT_RLY_DIR = REPO_ROOT / "docs" / "rly"
DEFAULT_DDL_PATH = DEFAULT_RLY_DIR / "schema" / "rly_atlas_v1.sql"
DEFAULT_DB_PATH = REPO_ROOT / ".80_DBs" / "rly_atlas" / "rly_atlas.db"
DEFAULT_RECEIPT_PATH = REPO_ROOT / ".80_DBs" / "rly_atlas" / "build_receipt.json"

SCHEMA_VERSION = "rly.atlas_db.v1"
CONTRACT_VERSION = "rly.atlas_contract.v1"
REQUIRED_VIEWS = (
    "v_lock_ready",
    "v_prompt_defaults",
    "v_voice_tts",
    "v_social_mutual",
    "v_identity_conflicts",
    "v_psychometrics_macro",
)


def _canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _input_json_files(rly_dir: Path) -> list[Path]:
    top = sorted(p for p in rly_dir.glob("*.json") if p.is_file())
    profiles = sorted(p for p in (rly_dir / "profiles").glob("*.json") if p.is_file())
    return top + profiles


def compute_source_digests(
    rly_dir: Path | None = None,
    ddl_path: Path | None = None,
) -> tuple[str, str]:
    """Return ``(built_from_sha256, ddl_sha256)`` deterministically across OSes."""
    root = rly_dir or DEFAULT_RLY_DIR
    ddl = ddl_path or DEFAULT_DDL_PATH
    ddl_bytes = ddl.read_bytes().replace(b"\r\n", b"\n")
    ddl_sha = _sha256_bytes(ddl_bytes)

    hasher = hashlib.sha256()
    hasher.update(b"ddl\0")
    hasher.update(ddl_sha.encode("ascii"))
    hasher.update(b"\n")
    for path in _input_json_files(root):
        rel = path.relative_to(root).as_posix()
        payload = path.read_bytes().replace(b"\r\n", b"\n")
        hasher.update(rel.encode("utf-8"))
        hasher.update(b"\0")
        hasher.update(_sha256_bytes(payload).encode("ascii"))
        hasher.update(b"\n")
    return hasher.hexdigest(), ddl_sha


def _ro_uri(db_path: Path) -> str:
    resolved = db_path.resolve().as_posix()
    encoded = quote(resolved, safe="/:")
    return f"file:{encoded}?mode=ro"


def _clear_readonly(path: Path) -> None:
    if path.exists():
        os.chmod(path, stat.S_IWRITE | stat.S_IREAD)


def _set_readonly(path: Path) -> None:
    if path.exists():
        os.chmod(path, stat.S_IREAD)


def _populate_database(
    conn: sqlite3.Connection,
    rly_dir: Path,
    ddl_text: str,
    built_from_sha256: str,
    ddl_sha256: str,
) -> dict[str, int]:
    conn.execute("PRAGMA journal_mode = DELETE;")
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.executescript(ddl_text)

    sisters_payload = _load_json(rly_dir / "veil_sisters.json")
    sisters = sorted(sisters_payload["sisters"], key=lambda item: item["id"])
    canon_chars = _load_json(rly_dir / "veil_canon_build_set.json")["characters"]
    roster = _load_json(rly_dir / "roster_index.json")
    build_set = _load_json(rly_dir / "build_set.json")
    voice_roster = _load_json(rly_dir / "voice_roster.json")
    voice_by_slug = {row["slug"]: row for row in voice_roster["characters"]}
    psych_payload = _load_json(rly_dir / "psychometrics.json")
    psych_formula_version = psych_payload["formula_version"]
    psych_rows = sorted(psych_payload["micro"], key=lambda row: row["slug"])

    profile_paths = sorted((rly_dir / "profiles").glob("*_profile.json"))
    profiles = [_load_json(p) for p in profile_paths]
    profiles.sort(key=lambda p: p["slug"])

    lock_paths = sorted(rly_dir.glob("*_identity_lock.json"))
    locks = [_load_json(p) for p in lock_paths]
    locks.sort(key=lambda l: l["slug"])

    ready_set = set(roster["ready"])
    blocked_by_slug = {row["slug"]: row for row in roster["blocked"]}

    with conn:
        conn.execute(
            """
            INSERT INTO atlas_meta (
                id, schema_version, contract_version, built_from_sha256, ddl_sha256,
                profile_count, lock_count, ready_count, blocked_count, sister_count,
                psychometrics_count, frozen
            ) VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
            """,
            (
                SCHEMA_VERSION,
                CONTRACT_VERSION,
                built_from_sha256,
                ddl_sha256,
                len(profiles),
                len(locks),
                len(ready_set),
                len(blocked_by_slug),
                len(sisters),
                len(psych_rows),
            ),
        )

        for sister in sisters:
            conn.execute(
                """
                INSERT INTO rly_veil_sister (sister_id, display_name, role, direction, traits_json, coin_json)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    sister["id"],
                    sister["display_name"],
                    sister["role"],
                    sister["direction"],
                    _canonical_json(sister["traits"]),
                    _canonical_json(sister["coin"]),
                ),
            )

        for profile in profiles:
            slug = profile["slug"]
            layers = profile["personality_layers"]
            bond = profile["veil_bond"]
            vitals = profile["vitals"]
            social = profile["social"]
            desire = profile["desire"]
            measures = desire["measures"]
            lifestyle = profile["lifestyle"]
            mbti = profile["mbti"]
            clauses = profile["prompt_clauses"]
            body = profile["prompt_body"]
            author_card = body["author_card"]
            veil_target = body["veil_target"]
            repeatable = body["repeatable"]
            canon_entry = canon_chars.get(slug)
            conn.execute(
                """
                INSERT INTO rly_character (
                    slug, name, trigger, canon_status, review_status,
                    personality, personality_primary, personality_tertiary, vibe, archetype,
                    sister_id, veil_bond_status,
                    age_years, age_bracket, birthday, sign, birthplace, current_residence,
                    lives_with_family, sexuality,
                    social_style, extraversion, circle_size,
                    desire_status, desire_experience, desire_kinks_count,
                    desire_dominance, desire_novelty, desire_romance, desire_exhibition, desire_intensity,
                    lifestyle_class, education_status, mbti_type,
                    appearance_clause, body_clause,
                    author_body_type, author_bust_size_class, author_bust_shape_hang, author_breast_status,
                    veil_target_status, veil_target_bust_size, veil_target_bust_hang, veil_target_breast_status,
                    repeatable_status, repeatable_bust_size,
                    profile_json, lived_json, canon_json
                ) VALUES (
                    ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?,
                    ?, ?,
                    ?, ?, ?, ?, ?, ?,
                    ?, ?,
                    ?, ?, ?,
                    ?, ?, ?,
                    ?, ?, ?, ?, ?,
                    ?, ?, ?,
                    ?, ?,
                    ?, ?, ?, ?,
                    ?, ?, ?, ?,
                    ?, ?,
                    ?, ?, ?
                )
                """,
                (
                    slug,
                    profile["name"],
                    profile["trigger"],
                    profile["canon_status"],
                    profile["review_status"],
                    profile["personality"],
                    layers["primary"],
                    layers["tertiary"],
                    profile["vibe"],
                    profile["archetype"],
                    bond["sister"],
                    bond["status"],
                    vitals["age_years"],
                    vitals["age_bracket"],
                    vitals["birthday"],
                    vitals["sign"],
                    vitals["birthplace"],
                    vitals["current_residence"],
                    vitals["lives_with_family"],
                    vitals["sexuality"],
                    social["style"],
                    social["extraversion"],
                    social["circle_size"],
                    desire["status"],
                    desire["experience"],
                    len(desire["kinks"]),
                    measures["dominance"],
                    measures["novelty"],
                    measures["romance"],
                    measures["exhibition"],
                    measures["intensity"],
                    lifestyle["class"],
                    lifestyle["education_status"],
                    mbti["type"],
                    clauses["appearance"],
                    clauses["body"],
                    author_card["body_type"],
                    author_card["bust_size_class"],
                    author_card["bust_shape_hang"],
                    author_card["breast_status"],
                    veil_target["status"],
                    veil_target["bust_size_class"],
                    veil_target["bust_shape_hang"],
                    veil_target["breast_status"],
                    repeatable["status"],
                    repeatable["bust_size_class"],
                    _canonical_json(profile),
                    _canonical_json(profile["lived"]),
                    _canonical_json(canon_entry) if canon_entry is not None else None,
                ),
            )

            if slug in ready_set:
                conn.execute(
                    "INSERT INTO rly_roster_status (slug, status, folder, blockers_json) VALUES (?, 'ready', NULL, '[]')",
                    (slug,),
                )
            else:
                blocked = blocked_by_slug[slug]
                conn.execute(
                    "INSERT INTO rly_roster_status (slug, status, folder, blockers_json) VALUES (?, 'blocked', ?, ?)",
                    (slug, blocked.get("folder"), _canonical_json(blocked.get("blockers") or [])),
                )

            voice = voice_by_slug[slug]
            conn.execute(
                """
                INSERT INTO rly_voice (
                    slug, accent, dialect, tts_language, moss_language, sample, sample_language,
                    visual_alignment, visual_note, clone_note, languages_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    slug,
                    voice["accent"],
                    voice["dialect"],
                    voice["tts_language"],
                    voice["moss_language"],
                    voice["sample"],
                    voice["sample_language"],
                    voice["visual_alignment"],
                    voice["visual_note"],
                    voice["clone_note"],
                    _canonical_json(voice["languages"]),
                ),
            )

        for lock in locks:
            slug = lock["slug"]
            app = lock["appearance"]
            body = lock["body"]
            recipe = lock["recipe"]
            conn.execute(
                """
                INSERT INTO rly_identity_lock (
                    slug, name, trigger, series, lora_relpath, lora_sha256,
                    hair_color, hair_length, eye_color, skin_tone, face_shape,
                    body_type, bust_size_class, bust_shape_hang, breast_status,
                    recipe_host, lora_strength, clip_strength,
                    sampler, scheduler, steps, cfg, width, height, seed,
                    review_status, lock_json
                ) VALUES (
                    ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?,
                    ?, ?, ?, ?,
                    ?, ?, ?,
                    ?, ?, ?, ?, ?, ?, ?,
                    ?, ?
                )
                """,
                (
                    slug,
                    lock["name"],
                    lock["trigger"],
                    lock["series"],
                    lock["lora_relpath"],
                    lock["lora_sha256"],
                    app["hair_color"],
                    app["hair_length"],
                    app["eye_color"],
                    app["skin_tone"],
                    app["face_shape"],
                    body["body_type"],
                    body["bust_size_class"],
                    body["bust_shape_hang"],
                    body["breast_status"],
                    recipe["host"],
                    recipe["lora_strength"],
                    recipe["clip_strength"],
                    recipe["sampler"],
                    recipe["scheduler"],
                    recipe["steps"],
                    recipe["cfg"],
                    recipe["width"],
                    recipe["height"],
                    recipe["seed"],
                    lock["review_status"],
                    _canonical_json(lock),
                ),
            )

            trusted_set = set(lock["trusted_frames"])
            for frame_name in sorted(lock["author_frames"]):
                conn.execute(
                    "INSERT INTO rly_lock_frame (slug, frame_name, is_trusted) VALUES (?, ?, ?)",
                    (slug, frame_name, 1 if frame_name in trusted_set else 0),
                )

            for idx, conflict in enumerate(lock["conflicts"]):
                conn.execute(
                    """
                    INSERT INTO rly_lock_conflict (slug, idx, source, field, lock_value, other_value)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        slug,
                        idx,
                        conflict["source"],
                        conflict["field"],
                        conflict["lock_value"],
                        conflict["other_value"],
                    ),
                )

        edges: list[tuple[str, str, str]] = []
        for profile in profiles:
            src = profile["slug"]
            social = profile["social"]
            for dst in social["friends"]:
                edges.append((src, dst, "friend"))
            for dst in social["acquaintances"]:
                edges.append((src, dst, "acquaintance"))
            for dst in social["exes"]:
                edges.append((src, dst, "ex"))
        for src, dst, kind in sorted(edges):
            conn.execute(
                "INSERT INTO rly_social_edge (src_slug, dst_slug, kind) VALUES (?, ?, ?)",
                (src, dst, kind),
            )

        for slug in sorted(build_set["slugs"]):
            conn.execute(
                "INSERT INTO rly_build_set (slug, why) VALUES (?, ?)",
                (slug, build_set["why"][slug]),
            )

        for row in psych_rows:
            big_five = row["big_five"]
            mbti_axes = row["mbti_axes"]
            social = row["social"]
            desire = row["desire"]
            conn.execute(
                """
                INSERT INTO rly_psychometrics (
                    slug, profile_sha256, formula_version,
                    openness, conscientiousness, extraversion, agreeableness, neuroticism,
                    mbti_ei, mbti_sn, mbti_tf, mbti_jp,
                    circle_size, friend_count, acquaintance_count, ex_count,
                    desire_status, row_json
                ) VALUES (
                    ?, ?, ?,
                    ?, ?, ?, ?, ?,
                    ?, ?, ?, ?,
                    ?, ?, ?, ?,
                    ?, ?
                )
                """,
                (
                    row["slug"],
                    row["profile_sha256"],
                    psych_formula_version,
                    big_five["openness"],
                    big_five["conscientiousness"],
                    big_five["extraversion"],
                    big_five["agreeableness"],
                    big_five["neuroticism"],
                    mbti_axes["ei"],
                    mbti_axes["sn"],
                    mbti_axes["tf"],
                    mbti_axes["jp"],
                    social["circle_size"],
                    social["friend_count"],
                    social["acquaintance_count"],
                    social["ex_count"],
                    desire["status"],
                    _canonical_json(row),
                ),
            )

        conn.execute("UPDATE atlas_meta SET frozen = 1 WHERE id = 1")

    return {
        "profiles": len(profiles),
        "locks": len(locks),
        "ready": len(ready_set),
        "blocked": len(blocked_by_slug),
        "sisters": len(sisters),
        "psychometrics": len(psych_rows),
        "edges": len(edges),
    }


def verify_rly_atlas_db(
    db_path: Path | None = None,
    *,
    rly_dir: Path | None = None,
    ddl_path: Path | None = None,
) -> dict[str, Any]:
    """Verify a frozen RLY Atlas SQLite DB read-only against live ``docs/rly/``."""
    target_db = db_path or DEFAULT_DB_PATH
    root = rly_dir or DEFAULT_RLY_DIR
    ddl = ddl_path or DEFAULT_DDL_PATH
    findings: list[str] = []
    meta: dict[str, Any] = {}

    if not target_db.is_file():
        return {"db_path": str(target_db), "ok": False, "meta": meta, "findings": [f"database missing: {target_db}"]}

    expected_src_sha, expected_ddl_sha = compute_source_digests(root, ddl)
    try:
        conn = sqlite3.connect(_ro_uri(target_db), uri=True)
    except sqlite3.Error as exc:
        return {"db_path": str(target_db), "ok": False, "meta": meta, "findings": [f"cannot open read-only: {exc}"]}

    try:
        conn.row_factory = sqlite3.Row
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            findings.append(f"integrity_check failed: {integrity}")
        fk_errors = conn.execute("PRAGMA foreign_key_check").fetchall()
        if fk_errors:
            findings.append(f"foreign_key_check failed: {len(fk_errors)} violation(s)")

        row = conn.execute("SELECT * FROM atlas_meta WHERE id = 1").fetchone()
        if row is None:
            findings.append("atlas_meta row (id=1) missing")
        else:
            meta = dict(row)
            if meta.get("schema_version") != SCHEMA_VERSION:
                findings.append(f"schema_version mismatch: {meta.get('schema_version')!r}")
            if meta.get("contract_version") != CONTRACT_VERSION:
                findings.append(f"contract_version mismatch: {meta.get('contract_version')!r}")
            if meta.get("frozen") != 1:
                findings.append(f"database is not frozen (frozen={meta.get('frozen')!r})")
            if meta.get("built_from_sha256") != expected_src_sha:
                findings.append(
                    f"stale built_from_sha256: db={meta.get('built_from_sha256')} expected={expected_src_sha}"
                )
            if meta.get("ddl_sha256") != expected_ddl_sha:
                findings.append(f"stale ddl_sha256: db={meta.get('ddl_sha256')} expected={expected_ddl_sha}")

            for table, meta_key in (
                ("rly_character", "profile_count"),
                ("rly_identity_lock", "lock_count"),
                ("rly_veil_sister", "sister_count"),
                ("rly_psychometrics", "psychometrics_count"),
            ):
                actual = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                if actual != meta.get(meta_key):
                    findings.append(f"{table} count mismatch: actual={actual} meta={meta.get(meta_key)}")
            profile_actual = conn.execute("SELECT COUNT(*) FROM rly_character").fetchone()[0]
            psych_actual = conn.execute("SELECT COUNT(*) FROM rly_psychometrics").fetchone()[0]
            if psych_actual != profile_actual:
                findings.append(
                    f"rly_psychometrics count mismatch vs rly_character: psych={psych_actual} profiles={profile_actual}"
                )
            ready_actual = conn.execute("SELECT COUNT(*) FROM rly_roster_status WHERE status='ready'").fetchone()[0]
            blocked_actual = conn.execute("SELECT COUNT(*) FROM rly_roster_status WHERE status='blocked'").fetchone()[0]
            if ready_actual != meta.get("ready_count"):
                findings.append(f"ready count mismatch: actual={ready_actual} meta={meta.get('ready_count')}")
            if blocked_actual != meta.get("blocked_count"):
                findings.append(f"blocked count mismatch: actual={blocked_actual} meta={meta.get('blocked_count')}")

        live_psych = _load_json(root / "psychometrics.json") if (root / "psychometrics.json").is_file() else {}
        live_formula = live_psych.get("formula_version") if isinstance(live_psych, dict) else None
        live_micro = {
            row["slug"]: row
            for row in (live_psych.get("micro") or [])
            if isinstance(row, dict) and isinstance(row.get("slug"), str)
        }
        triggers = {
            r[0]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='trigger'").fetchall()
        }
        for trig in (
            "trg_rly_psychometrics_freeze_ins",
            "trg_rly_psychometrics_freeze_upd",
            "trg_rly_psychometrics_freeze_del",
        ):
            if trig not in triggers:
                findings.append(f"missing freeze trigger: {trig}")

        psych_rows = conn.execute(
            """
            SELECT p.*, c.profile_json
            FROM rly_psychometrics p
            LEFT JOIN rly_character c ON c.slug = p.slug
            ORDER BY p.slug
            """
        ).fetchall()
        for prow in psych_rows:
            p_slug = prow["slug"]
            p_sha = prow["profile_sha256"]
            p_json = prow["profile_json"]
            if not p_sha:
                findings.append(f"rly_psychometrics missing profile_sha256: {p_slug}")
            elif p_json is None:
                findings.append(f"rly_psychometrics orphan slug without rly_character: {p_slug}")
            else:
                expected_sha = _sha256_bytes(p_json.encode("utf-8"))
                if p_sha != expected_sha:
                    findings.append(
                        f"rly_psychometrics profile_sha256 mismatch for {p_slug}: db={p_sha} expected={expected_sha}"
                    )
            if live_formula is not None and prow["formula_version"] != live_formula:
                findings.append(
                    f"rly_psychometrics formula_version mismatch for {p_slug}: db={prow['formula_version']!r} expected={live_formula!r}"
                )
            live_row = live_micro.get(p_slug)
            if live_row is not None:
                if prow["row_json"] != _canonical_json(live_row):
                    findings.append(f"rly_psychometrics row_json mismatch for {p_slug}")
                bf = live_row.get("big_five") or {}
                for trait in ("openness", "conscientiousness", "extraversion", "agreeableness", "neuroticism"):
                    if prow[trait] != bf.get(trait):
                        findings.append(
                            f"rly_psychometrics {trait} mismatch for {p_slug}: db={prow[trait]!r} expected={bf.get(trait)!r}"
                        )
                desire = live_row.get("desire") or {}
                if prow["desire_status"] != desire.get("status"):
                    findings.append(f"rly_psychometrics desire_status mismatch for {p_slug}")

        for view in REQUIRED_VIEWS:
            try:
                conn.execute(f"SELECT * FROM {view} LIMIT 1").fetchall()
            except sqlite3.Error as exc:
                findings.append(f"view {view} failed: {exc}")

        asymmetric = conn.execute("SELECT COUNT(*) FROM v_social_mutual WHERE reciprocal_kind IS NULL").fetchone()[0]
        if asymmetric:
            findings.append(f"v_social_mutual found {asymmetric} non-mutual edge(s)")
    except sqlite3.Error as exc:
        findings.append(f"sqlite verification error: {exc}")
    finally:
        conn.close()

    return {"db_path": str(target_db), "ok": not findings, "meta": meta, "findings": findings}


def build_rly_atlas_db(
    *,
    rly_dir: Path | None = None,
    ddl_path: Path | None = None,
    db_path: Path | None = None,
    receipt_path: Path | None = None,
) -> dict[str, Any]:
    """Audit ``docs/rly/``, build a frozen deterministic SQLite DB, verify, and swap atomically."""
    root = rly_dir or DEFAULT_RLY_DIR
    ddl = ddl_path or DEFAULT_DDL_PATH
    target_db = db_path or DEFAULT_DB_PATH
    target_receipt = receipt_path if receipt_path is not None else target_db.with_name("build_receipt.json")

    audit = audit_rly_atlas(root)
    if audit["findings"]:
        raise ValueError(
            f"RLY Atlas audit failed with {len(audit['findings'])} finding(s); refusing to build DB"
        )

    ddl_text = ddl.read_bytes().replace(b"\r\n", b"\n").decode("utf-8")
    built_from_sha256, ddl_sha256 = compute_source_digests(root, ddl)

    target_db.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".rly_atlas_", suffix=".db.tmp", dir=str(target_db.parent))
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        conn = sqlite3.connect(str(tmp_path))
        try:
            counts = _populate_database(conn, root, ddl_text, built_from_sha256, ddl_sha256)
        finally:
            conn.close()

        verify_tmp = verify_rly_atlas_db(tmp_path, rly_dir=root, ddl_path=ddl)
        if not verify_tmp["ok"]:
            raise RuntimeError("staging DB failed verification: " + "; ".join(verify_tmp["findings"]))

        _clear_readonly(target_db)
        os.replace(tmp_path, target_db)
        _set_readonly(target_db)
    except Exception:
        if tmp_path.exists():
            _clear_readonly(tmp_path)
            tmp_path.unlink(missing_ok=True)
        raise

    db_sha256 = _sha256_bytes(target_db.read_bytes())
    receipt = {
        "schema_version": SCHEMA_VERSION,
        "contract_version": CONTRACT_VERSION,
        "db_path": str(target_db),
        "db_sha256": db_sha256,
        "built_from_sha256": built_from_sha256,
        "ddl_sha256": ddl_sha256,
        "counts": counts,
        "built_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    target_receipt.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    return receipt


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    build_p = sub.add_parser("build", help="audit docs/rly and build the frozen SQLite projection")
    build_p.add_argument("--rly-dir", type=Path, default=None)
    build_p.add_argument("--ddl", type=Path, default=None)
    build_p.add_argument("--db", type=Path, default=None)
    build_p.add_argument("--receipt", type=Path, default=None)

    verify_p = sub.add_parser("verify", help="verify an existing frozen SQLite projection read-only")
    verify_p.add_argument("--rly-dir", type=Path, default=None)
    verify_p.add_argument("--ddl", type=Path, default=None)
    verify_p.add_argument("--db", type=Path, default=None)
    verify_p.add_argument("--json", action="store_true", dest="as_json")

    ddl_p = sub.add_parser("dump-ddl", help="print the tracked SQLite DDL")
    ddl_p.add_argument("--ddl", type=Path, default=None)

    args = parser.parse_args(argv)

    if args.command == "dump-ddl":
        ddl = args.ddl or DEFAULT_DDL_PATH
        sys.stdout.write(ddl.read_text(encoding="utf-8"))
        return 0

    if args.command == "build":
        try:
            receipt = build_rly_atlas_db(
                rly_dir=args.rly_dir,
                ddl_path=args.ddl,
                db_path=args.db,
                receipt_path=args.receipt,
            )
        except Exception as exc:
            print(f"REJECT: {exc}", file=sys.stderr)
            return 1
        print(json.dumps(receipt, indent=2))
        return 0

    result = verify_rly_atlas_db(args.db, rly_dir=args.rly_dir, ddl_path=args.ddl)
    if args.as_json:
        print(json.dumps(result, indent=2))
    else:
        print(f"{'OK' if result['ok'] else 'FAIL'}: RLY Atlas DB verify ({result['db_path']})")
        for msg in result["findings"]:
            print(f"  {msg}")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
