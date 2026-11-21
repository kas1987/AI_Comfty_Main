"""SQLite ledger for character voice clips."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from voice_vault.paths import db_file

SCHEMA = (Path(__file__).resolve().parent / "schema.sql").read_text(encoding="utf-8")

SEED_CHARACTERS = (("kira", "Kira"),)
SEED_REGISTERS = (
    ("kira:interview_bright", "kira", "interview bright", 230.0, 290.0, None, None),
    ("kira:whisper_intimate", "kira", "whisper intimate", 180.0, 220.0, None, None),
)

METRIC_FIELDS = (
    "f0_hz",
    "f0_std_hz",
    "active_rms_dbfs",
    "noise_floor_dbfs",
    "snr_db",
    "lufs",
    "spectral_centroid",
    "peak_dbfs",
    "c50",
    "si_sdr",
    "pesq",
    "stoi",
    "speaking_rate",
    "hnr_db",
    "jitter_local",
    "shimmer_local_db",
    "f1_hz",
    "f2_hz",
    "f3_hz",
    "spectral_slope",
    "egemaps_json",
    "f0_contour_json",
    "extractor",
    "extracted_at",
)

LIST_COLUMNS = """
  clip.sha256, clip.slug, clip.register_id, clip.root_key, clip.relative_path,
  clip.transcript, clip.duration_s, clip.sample_rate, clip.status, clip.updated_at,
  register.label AS register_label, register.f0_min_hz, register.f0_max_hz,
  metric.f0_hz, metric.f0_std_hz, metric.active_rms_dbfs, metric.noise_floor_dbfs,
  metric.snr_db, metric.lufs, metric.spectral_centroid, metric.peak_dbfs,
  metric.c50, metric.si_sdr, metric.pesq, metric.stoi, metric.speaking_rate,
  metric.hnr_db, metric.jitter_local, metric.shimmer_local_db,
  metric.f1_hz, metric.f2_hz, metric.f3_hz, metric.spectral_slope, metric.extractor
"""


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def status_for(f0_hz: float | None, f0_min: float | None, f0_max: float | None) -> str:
    if f0_hz is None or f0_min is None or f0_max is None:
        return "candidate"
    if f0_min <= f0_hz <= f0_max:
        return "in_register"
    return "drift"


def connect() -> sqlite3.Connection:
    path = db_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    _seed(conn)
    return conn


def _seed(conn: sqlite3.Connection) -> None:
    conn.executemany(
        "INSERT OR IGNORE INTO character (slug, display_name) VALUES (?, ?)",
        SEED_CHARACTERS,
    )
    conn.executemany(
        """
        INSERT OR IGNORE INTO register
          (register_id, slug, label, f0_min_hz, f0_max_hz, lufs_min, lufs_max)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        SEED_REGISTERS,
    )
    conn.commit()


def ensure_character(conn: sqlite3.Connection, slug: str, display_name: str | None = None) -> None:
    name = display_name or slug.replace("_", " ").title()
    conn.execute(
        "INSERT OR IGNORE INTO character (slug, display_name) VALUES (?, ?)",
        (slug, name),
    )


def list_characters(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute(
        "SELECT slug, display_name FROM character ORDER BY display_name"
    ).fetchall()
    return [dict(row) for row in rows]


def list_registers(conn: sqlite3.Connection, slug: str | None = None) -> list[dict]:
    if slug:
        rows = conn.execute(
            """
            SELECT register_id, slug, label, f0_min_hz, f0_max_hz, lufs_min, lufs_max
            FROM register WHERE slug = ? ORDER BY f0_min_hz
            """,
            (slug,),
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT register_id, slug, label, f0_min_hz, f0_max_hz, lufs_min, lufs_max
            FROM register ORDER BY slug, f0_min_hz
            """
        ).fetchall()
    return [dict(row) for row in rows]


def get_register(conn: sqlite3.Connection, register_id: str) -> dict | None:
    row = conn.execute(
        """
        SELECT register_id, slug, label, f0_min_hz, f0_max_hz, lufs_min, lufs_max
        FROM register WHERE register_id = ?
        """,
        (register_id,),
    ).fetchone()
    return dict(row) if row else None


def update_register(conn: sqlite3.Connection, register_id: str, fields: dict) -> dict:
    current = get_register(conn, register_id)
    if current is None:
        raise KeyError(register_id)
    editable = {key: value for key, value in fields.items() if key in current and key not in {"register_id", "slug"}}
    merged = {**current, **editable}
    if merged["f0_min_hz"] is None or merged["f0_max_hz"] is None:
        raise ValueError("f0 band is required")
    if merged["f0_min_hz"] > merged["f0_max_hz"]:
        raise ValueError("f0_min_hz must be at or below f0_max_hz")
    conn.execute(
        """
        UPDATE register
        SET label = ?, f0_min_hz = ?, f0_max_hz = ?, lufs_min = ?, lufs_max = ?
        WHERE register_id = ?
        """,
        (
            merged["label"],
            merged["f0_min_hz"],
            merged["f0_max_hz"],
            merged["lufs_min"],
            merged["lufs_max"],
            register_id,
        ),
    )
    _refresh_register_status(conn, register_id)
    conn.commit()
    updated = get_register(conn, register_id)
    assert updated is not None
    return updated


def _refresh_register_status(conn: sqlite3.Connection, register_id: str) -> None:
    band = get_register(conn, register_id)
    if band is None:
        return
    rows = conn.execute(
        """
        SELECT clip.sha256, metric.f0_hz
        FROM clip LEFT JOIN metric ON metric.sha256 = clip.sha256
        WHERE clip.register_id = ?
        """,
        (register_id,),
    ).fetchall()
    stamp = now()
    for row in rows:
        status = status_for(row["f0_hz"], band["f0_min_hz"], band["f0_max_hz"])
        conn.execute(
            "UPDATE clip SET status = ?, updated_at = ? WHERE sha256 = ?",
            (status, stamp, row["sha256"]),
        )


def clip_exists(conn: sqlite3.Connection, sha256: str) -> bool:
    row = conn.execute("SELECT 1 FROM clip WHERE sha256 = ?", (sha256,)).fetchone()
    return row is not None


def save_clip(
    conn: sqlite3.Connection,
    *,
    sha256: str,
    slug: str,
    register_id: str | None,
    root_key: str,
    relative_path: str,
    transcript: str,
    duration_s: float,
    sample_rate: int,
    metrics: dict,
) -> None:
    ensure_character(conn, slug)
    band = None
    if register_id:
        band = get_register(conn, register_id)
        if band is None or band["slug"] != slug:
            raise ValueError("register does not belong to this character")
    f0 = metrics.get("f0_hz")
    if band is None:
        status = "candidate"
    else:
        status = status_for(f0, band["f0_min_hz"], band["f0_max_hz"])
    stamp = now()
    conn.execute(
        """
        INSERT INTO clip (
          sha256, slug, register_id, root_key, relative_path, transcript,
          duration_s, sample_rate, status, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(sha256) DO UPDATE SET
          slug = excluded.slug,
          register_id = excluded.register_id,
          root_key = excluded.root_key,
          relative_path = excluded.relative_path,
          transcript = excluded.transcript,
          duration_s = excluded.duration_s,
          sample_rate = excluded.sample_rate,
          status = excluded.status,
          updated_at = excluded.updated_at
        """,
        (
            sha256,
            slug,
            register_id,
            root_key,
            relative_path,
            transcript,
            duration_s,
            sample_rate,
            status,
            stamp,
        ),
    )
    payload = {name: metrics.get(name) for name in METRIC_FIELDS}
    payload["extractor"] = metrics.get("extractor") or "librosa"
    payload["extracted_at"] = metrics.get("extracted_at") or stamp
    columns = ", ".join(["sha256", *METRIC_FIELDS])
    placeholders = ", ".join(["?"] * (1 + len(METRIC_FIELDS)))
    updates = ", ".join(f"{name} = excluded.{name}" for name in METRIC_FIELDS)
    conn.execute(
        f"""
        INSERT INTO metric ({columns}) VALUES ({placeholders})
        ON CONFLICT(sha256) DO UPDATE SET {updates}
        """,
        [sha256, *[payload[name] for name in METRIC_FIELDS]],
    )
    conn.commit()


def assign_register(conn: sqlite3.Connection, sha256: str, register_id: str | None) -> dict:
    row = conn.execute("SELECT slug, sha256 FROM clip WHERE sha256 = ?", (sha256,)).fetchone()
    if row is None:
        raise KeyError(sha256)
    f0_row = conn.execute("SELECT f0_hz FROM metric WHERE sha256 = ?", (sha256,)).fetchone()
    f0 = f0_row["f0_hz"] if f0_row else None
    if register_id is None:
        status = "candidate"
    else:
        band = get_register(conn, register_id)
        if band is None or band["slug"] != row["slug"]:
            raise ValueError("register does not belong to this character")
        status = status_for(f0, band["f0_min_hz"], band["f0_max_hz"])
    conn.execute(
        "UPDATE clip SET register_id = ?, status = ?, updated_at = ? WHERE sha256 = ?",
        (register_id, status, now(), sha256),
    )
    conn.commit()
    found = get_clip(conn, sha256, include_vectors=True)
    assert found is not None
    return found


def _clip_from_row(row: sqlite3.Row, include_vectors: bool) -> dict:
    item = {
        "sha256": row["sha256"],
        "slug": row["slug"],
        "register_id": row["register_id"],
        "register_label": row["register_label"],
        "f0_min_hz": row["f0_min_hz"],
        "f0_max_hz": row["f0_max_hz"],
        "root_key": row["root_key"],
        "relative_path": row["relative_path"],
        "filename": Path(row["relative_path"]).name,
        "transcript": row["transcript"],
        "duration_s": row["duration_s"],
        "sample_rate": row["sample_rate"],
        "status": row["status"],
        "drift": row["status"] == "drift",
        "updated_at": row["updated_at"],
        "f0_hz": row["f0_hz"],
        "f0_std_hz": row["f0_std_hz"],
        "active_rms_dbfs": row["active_rms_dbfs"],
        "noise_floor_dbfs": row["noise_floor_dbfs"],
        "snr_db": row["snr_db"],
        "lufs": row["lufs"],
        "spectral_centroid": row["spectral_centroid"],
        "peak_dbfs": row["peak_dbfs"],
        "c50": row["c50"],
        "si_sdr": row["si_sdr"],
        "pesq": row["pesq"],
        "stoi": row["stoi"],
        "speaking_rate": row["speaking_rate"],
        "hnr_db": row["hnr_db"],
        "jitter_local": row["jitter_local"],
        "shimmer_local_db": row["shimmer_local_db"],
        "f1_hz": row["f1_hz"],
        "f2_hz": row["f2_hz"],
        "f3_hz": row["f3_hz"],
        "spectral_slope": row["spectral_slope"],
        "extractor": row["extractor"],
    }
    if include_vectors:
        item["egemaps"] = json.loads(row["egemaps_json"]) if row["egemaps_json"] else None
        item["f0_contour"] = json.loads(row["f0_contour_json"]) if row["f0_contour_json"] else None
    return item


def list_clips(
    conn: sqlite3.Connection,
    slug: str | None = None,
    register_id: str | None = None,
) -> list[dict]:
    clauses = []
    params: list[str] = []
    if slug:
        clauses.append("clip.slug = ?")
        params.append(slug)
    if register_id:
        clauses.append("clip.register_id = ?")
        params.append(register_id)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = conn.execute(
        f"""
        SELECT {LIST_COLUMNS}
        FROM clip
        LEFT JOIN register ON register.register_id = clip.register_id
        LEFT JOIN metric ON metric.sha256 = clip.sha256
        {where}
        ORDER BY clip.updated_at DESC
        """,
        params,
    ).fetchall()
    return [_clip_from_row(row, include_vectors=False) for row in rows]


def get_clip(conn: sqlite3.Connection, sha256: str, include_vectors: bool = True) -> dict | None:
    extra = ", metric.egemaps_json, metric.f0_contour_json" if include_vectors else ""
    row = conn.execute(
        f"""
        SELECT {LIST_COLUMNS}{extra}
        FROM clip
        LEFT JOIN register ON register.register_id = clip.register_id
        LEFT JOIN metric ON metric.sha256 = clip.sha256
        WHERE clip.sha256 = ?
        """,
        (sha256,),
    ).fetchone()
    if row is None:
        return None
    return _clip_from_row(row, include_vectors=include_vectors)
