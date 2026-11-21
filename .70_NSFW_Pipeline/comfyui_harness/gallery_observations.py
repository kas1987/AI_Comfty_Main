"""Provisional per-image gallery observations (never writes CHARACTER_PROFILE)."""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import tempfile
import sys
import uuid
from collections import Counter
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

from comfyui_harness.paths import PIPELINE_ROOT
from comfyui_harness.atlas_profile_paths import (
    face_metadata_path, images_root, metadata_root, profile_metadata_path, profile_dir as atlas_profile_dir,
)

HUB_ROOT = PIPELINE_ROOT.parent
ATLAS_ROOT = Path(r"D:\.101_Persona_Metadata_Atlas")
DEFAULT_DB = ATLAS_ROOT / ".80_DBs" / "persona_gallery_observations.db"
EVAL_DB_NAME = "persona_gallery_observations_lane_eval.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS image_file (
  image_id INTEGER PRIMARY KEY AUTOINCREMENT,
  slug TEXT NOT NULL,
  relative_path TEXT NOT NULL,
  sha256 TEXT NOT NULL,
  asset_id TEXT NOT NULL DEFAULT '',
  asset_status TEXT NOT NULL DEFAULT 'unregistered',
  UNIQUE(slug, relative_path)
);

CREATE TABLE IF NOT EXISTS observation_run (
  run_id TEXT PRIMARY KEY,
  created_at TEXT NOT NULL,
  slug TEXT NOT NULL,
  extractor TEXT NOT NULL,
  dual_pass INTEGER NOT NULL DEFAULT 0,
  schema_version TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'provisional',
  lane TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS image_observation (
  obs_id INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id TEXT NOT NULL,
  image_id INTEGER NOT NULL,
  raw_json TEXT NOT NULL,
  mapped_json TEXT NOT NULL,
  high_risk_tags_json TEXT NOT NULL,
  asset_id TEXT NOT NULL DEFAULT '',
  source_sha256 TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'provisional',
  notes TEXT NOT NULL DEFAULT '',
  lane TEXT NOT NULL DEFAULT '',
  FOREIGN KEY(run_id) REFERENCES observation_run(run_id),
  FOREIGN KEY(image_id) REFERENCES image_file(image_id)
);

CREATE TABLE IF NOT EXISTS image_review_decision (
  review_id TEXT PRIMARY KEY,
  obs_id INTEGER NOT NULL REFERENCES image_observation(obs_id),
  asset_id TEXT NOT NULL DEFAULT '',
  decision TEXT NOT NULL CHECK (decision IN ('accept', 'reject', 'defer')),
  reviewer TEXT NOT NULL CHECK (length(trim(reviewer)) > 0),
  rationale TEXT NOT NULL DEFAULT '',
  observed_payload_sha256 TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TRIGGER IF NOT EXISTS image_review_decision_no_update
BEFORE UPDATE ON image_review_decision
BEGIN SELECT RAISE(ABORT, 'image review decisions are append-only'); END;

CREATE TRIGGER IF NOT EXISTS image_review_decision_no_delete
BEFORE DELETE ON image_review_decision
BEGIN SELECT RAISE(ABORT, 'image review decisions are append-only'); END;

CREATE TABLE IF NOT EXISTS image_classification_observation (
  observation_id TEXT PRIMARY KEY,
  slug TEXT NOT NULL,
  asset_id TEXT NOT NULL,
  observed_at TEXT NOT NULL,
  source_sha256 TEXT NOT NULL,
  extractor_id TEXT NOT NULL,
  extractor_version TEXT NOT NULL,
  model TEXT NOT NULL,
  observation_sha256 TEXT NOT NULL,
  observation_json TEXT NOT NULL CHECK (json_valid(observation_json)),
  status TEXT NOT NULL DEFAULT 'provisional'
    CHECK (status IN ('provisional', 'accepted', 'rejected'))
);

CREATE INDEX IF NOT EXISTS idx_image_classification_asset
  ON image_classification_observation(slug, asset_id, observed_at);

CREATE TRIGGER IF NOT EXISTS image_classification_payload_immutable
BEFORE UPDATE ON image_classification_observation
WHEN NEW.observation_id != OLD.observation_id
  OR NEW.slug != OLD.slug OR NEW.asset_id != OLD.asset_id
  OR NEW.observed_at != OLD.observed_at OR NEW.source_sha256 != OLD.source_sha256
  OR NEW.extractor_id != OLD.extractor_id OR NEW.extractor_version != OLD.extractor_version
  OR NEW.model != OLD.model OR NEW.observation_sha256 != OLD.observation_sha256
  OR NEW.observation_json != OLD.observation_json
BEGIN SELECT RAISE(ABORT, 'image classification payload is immutable'); END;

CREATE TRIGGER IF NOT EXISTS image_classification_no_delete
BEFORE DELETE ON image_classification_observation
BEGIN SELECT RAISE(ABORT, 'image classification observations are retained'); END;

CREATE TABLE IF NOT EXISTS image_classification_review (
  review_id TEXT PRIMARY KEY,
  observation_id TEXT NOT NULL REFERENCES image_classification_observation(observation_id),
  slug TEXT NOT NULL,
  asset_id TEXT NOT NULL,
  decision TEXT NOT NULL CHECK (decision IN ('accept', 'reject', 'defer')),
  reviewer TEXT NOT NULL CHECK (length(trim(reviewer)) > 0),
  rationale TEXT NOT NULL DEFAULT '',
  observed_payload_sha256 TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TRIGGER IF NOT EXISTS image_classification_review_no_update
BEFORE UPDATE ON image_classification_review
BEGIN SELECT RAISE(ABORT, 'image classification review decisions are append-only'); END;

CREATE TRIGGER IF NOT EXISTS image_classification_review_no_delete
BEFORE DELETE ON image_classification_review
BEGIN SELECT RAISE(ABORT, 'image classification review decisions are append-only'); END;

CREATE TABLE IF NOT EXISTS profile_consensus_draft (
  draft_id INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id TEXT NOT NULL,
  slug TEXT NOT NULL,
  consensus_json TEXT NOT NULL,
  meta_conflicts_json TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'draft',
  UNIQUE(run_id, slug)
);
"""

PROFILE_TAGS_SCHEMA = """
CREATE TABLE IF NOT EXISTS image (
  image_id INTEGER PRIMARY KEY AUTOINCREMENT,
  asset_id TEXT NOT NULL DEFAULT '',
  sha256 TEXT NOT NULL,
  relative_path TEXT NOT NULL,
  lane TEXT NOT NULL DEFAULT '',
  stage TEXT NOT NULL DEFAULT '',
  UNIQUE(sha256, relative_path)
);

CREATE TABLE IF NOT EXISTS observation (
  obs_id INTEGER PRIMARY KEY,
  lane TEXT NOT NULL DEFAULT '',
  waves_json TEXT NOT NULL DEFAULT '[]',
  subject_tags TEXT NOT NULL DEFAULT '[]',
  act_tags TEXT NOT NULL DEFAULT '[]',
  fluid_tags TEXT NOT NULL DEFAULT '[]',
  positive TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT '',
  hub_run_id TEXT NOT NULL DEFAULT '',
  asset_id TEXT NOT NULL DEFAULT '',
  sha256 TEXT NOT NULL DEFAULT '',
  relative_path TEXT NOT NULL DEFAULT '',
  warnings_json TEXT NOT NULL DEFAULT '[]',
  confidence TEXT NOT NULL DEFAULT '',
  needs_second_pass INTEGER NOT NULL DEFAULT 0,
  route TEXT NOT NULL DEFAULT '',
  multi_component INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS wave_field (
  obs_id INTEGER NOT NULL,
  wave TEXT NOT NULL,
  field TEXT NOT NULL,
  value TEXT NOT NULL,
  PRIMARY KEY (obs_id, wave, field)
);
"""


def connect(db_path: Path | None = None) -> sqlite3.Connection:
    path = db_path or DEFAULT_DB
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(path))
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    _migrate_lane_columns(con)
    return con


def _table_columns(con: sqlite3.Connection, table: str) -> set[str]:
    return {str(r[1]) for r in con.execute(f"PRAGMA table_info({table})")}


def _migrate_lane_columns(con: sqlite3.Connection) -> None:
    image_cols = _table_columns(con, "image_file")
    if "asset_id" not in image_cols:
        con.execute("ALTER TABLE image_file ADD COLUMN asset_id TEXT NOT NULL DEFAULT ''")
    if "asset_status" not in image_cols:
        con.execute("ALTER TABLE image_file ADD COLUMN asset_status TEXT NOT NULL DEFAULT 'unregistered'")
    run_cols = _table_columns(con, "observation_run")
    if "lane" not in run_cols:
        con.execute(
            "ALTER TABLE observation_run ADD COLUMN lane TEXT NOT NULL DEFAULT ''"
        )
    obs_cols = _table_columns(con, "image_observation")
    if "lane" not in obs_cols:
        con.execute(
            "ALTER TABLE image_observation ADD COLUMN lane TEXT NOT NULL DEFAULT ''"
        )
    if "asset_id" not in obs_cols:
        con.execute("ALTER TABLE image_observation ADD COLUMN asset_id TEXT NOT NULL DEFAULT ''")
    if "source_sha256" not in obs_cols:
        con.execute("ALTER TABLE image_observation ADD COLUMN source_sha256 TEXT NOT NULL DEFAULT ''")
    con.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_image_file_asset ON image_file(slug, asset_id) WHERE asset_id != ''")
    con.commit()


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


@lru_cache(maxsize=64)
def _read_asset_registry(path_text: str, modified_ns: int) -> dict[str, tuple[str, str]]:
    """Cache the durable manifest for one inventory/extraction pass."""
    del modified_ns  # included in the cache key to invalidate after a rewrite
    path = Path(path_text)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return {}
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        return {}
    return {
        str(item.get("relative_path")): (str(item.get("asset_id") or ""), str(item.get("sha256") or ""))
        for item in data.get("assets", [])
        if isinstance(item, dict) and item.get("status") == "present"
    }


def asset_id_for_file(slug: str, relative_path: str, digest: str, *, atlas_root: Path | None = None) -> str:
    manifest = metadata_root(slug, atlas_root) / "observations" / "media-assets" / "ASSET_REGISTRY.json"
    try:
        cache_key = str(manifest.resolve()), manifest.stat().st_mtime_ns
    except OSError:
        return ""
    asset_id, registered_digest = _read_asset_registry(*cache_key).get(relative_path, ("", ""))
    return asset_id if registered_digest == digest else ""


def sync_asset_registry(
    slug: str,
    *,
    db_path: Path | None = None,
    atlas_root: Path | None = None,
    apply: bool = False,
) -> dict[str, Any]:
    """Plan or project one durable profile manifest into the gallery index.

    The profile manifest owns generated IDs; this SQLite table is a rebuildable
    projection. No media bytes are changed. Dry-run uses SQLite read-only mode.
    """
    root = atlas_root or ATLAS_ROOT
    manifest_path = metadata_root(slug, root) / "observations" / "media-assets" / "ASSET_REGISTRY.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"asset registry missing: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("schema_version") != 1 or manifest.get("profile_slug") != slug:
        raise ValueError(f"asset registry contract/profile mismatch: {manifest_path}")
    assets = manifest.get("assets")
    if not isinstance(assets, list):
        raise ValueError("asset registry assets must be an array")

    gallery = gallery_dir(slug, root)
    active: dict[str, dict[str, Any]] = {}
    for asset in assets:
        if not isinstance(asset, dict) or not asset.get("asset_id") or not asset.get("relative_path"):
            raise ValueError("asset registry contains an incomplete asset")
        asset_id = str(asset["asset_id"])
        rel = str(asset["relative_path"])
        if asset_id in active:
            raise ValueError(f"duplicate asset_id in manifest: {asset_id}")
        active[asset_id] = asset
        if asset.get("status") != "present":
            continue
        candidate = (gallery / Path(rel)).resolve()
        if gallery.resolve() not in candidate.parents or not candidate.is_file():
            raise ValueError(f"manifest path is missing or escapes the image root: {rel}")
        if file_sha256(candidate) != asset.get("sha256"):
            raise ValueError(f"manifest hash no longer matches media: {rel}")

    target = db_path or DEFAULT_DB
    existing: list[dict[str, Any]] = []
    if target.is_file():
        uri = target.resolve().as_uri() + "?mode=ro"
        con = sqlite3.connect(uri, uri=True)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA query_only=ON")
        try:
            cols = _table_columns(con, "image_file")
            selected = ["image_id", "slug", "relative_path", "sha256"]
            selected.extend(name for name in ("asset_id", "asset_status") if name in cols)
            existing = [dict(row) for row in con.execute(
                f"SELECT {', '.join(selected)} FROM image_file WHERE slug=?", (slug,)
            )]
        except sqlite3.Error:
            existing = []
        finally:
            con.close()

    by_id = {str(row.get("asset_id") or ""): row for row in existing if row.get("asset_id")}
    by_path = {str(row["relative_path"]): row for row in existing}
    operations: list[dict[str, Any]] = []
    matched_ids: set[int] = set()
    for asset_id, asset in active.items():
        if asset.get("status") != "present":
            continue
        rel = str(asset["relative_path"])
        row = by_id.get(asset_id) or by_path.get(rel)
        if row:
            matched_ids.add(int(row["image_id"]))
            if str(row.get("asset_id") or "") == asset_id:
                action = "unchanged" if row["relative_path"] == rel and row["sha256"] == asset["sha256"] else "update_asset_location_or_hash"
            elif row["sha256"] == asset["sha256"]:
                action = "bind_existing_path_and_hash"
            else:
                action = "replace_current_path_binding"
        else:
            action = "insert_inventory_asset"
        operations.append({"action": action, "asset_id": asset_id, "relative_path": rel, "status": asset.get("status")})

    if apply:
        con = connect(target)
        try:
            con.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_image_file_asset ON image_file(slug, asset_id) WHERE asset_id != ''")
            for operation in operations:
                asset = active[operation["asset_id"]]
                rel = str(asset["relative_path"])
                by_asset = con.execute("SELECT image_id FROM image_file WHERE slug=? AND asset_id=?", (slug, operation["asset_id"])).fetchone()
                by_current_path = con.execute("SELECT image_id FROM image_file WHERE slug=? AND relative_path=?", (slug, rel)).fetchone()
                row = by_asset or by_current_path
                digest = str(asset.get("sha256") or "")
                status = str(asset.get("status") or "missing")
                if row:
                    con.execute(
                        "UPDATE image_file SET relative_path=?, sha256=?, asset_id=?, asset_status=? WHERE image_id=?",
                        (rel, digest, operation["asset_id"], status, int(row["image_id"])),
                    )
                else:
                    con.execute(
                        "INSERT INTO image_file(slug, relative_path, sha256, asset_id, asset_status) VALUES (?, ?, ?, ?, ?)",
                        (slug, rel, digest, operation["asset_id"], status),
                    )
            registered_ids = [asset_id for asset_id, asset in active.items() if asset.get("status") == "present"]
            if registered_ids:
                placeholders = ",".join("?" for _ in registered_ids)
                con.execute(
                    f"UPDATE image_file SET asset_status='missing' WHERE slug=? AND asset_status='present' AND asset_id NOT IN ({placeholders})",
                    (slug, *registered_ids),
                )
            else:
                con.execute("UPDATE image_file SET asset_status='missing' WHERE slug=? AND asset_status='present'", (slug,))
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()

    counts: dict[str, int] = {}
    for operation in operations:
        counts[operation["action"]] = counts.get(operation["action"], 0) + 1
    return {
        "slug": slug,
        "database": str(target),
        "manifest": str(manifest_path),
        "apply": apply,
        "manifest_assets": len(active),
        "database_rows_before": len(existing),
        "operations": len(operations),
        "counts": counts,
        "actions": operations,
    }


def move_registered_image(
    slug: str,
    source: Path,
    destination: Path,
    *,
    atlas_root: Path | None = None,
    db_path: Path | None = None,
) -> str:
    """Move one indexed file and keep its durable manifest and DB projection aligned."""
    import shutil

    root = atlas_root or ATLAS_ROOT
    gallery = gallery_dir(slug, root).resolve()
    source = source.resolve()
    destination = destination.resolve()
    if gallery not in source.parents or gallery not in destination.parents:
        raise ValueError("registered image moves must stay under the profile media/images root")
    if not source.is_file() or destination.exists():
        raise ValueError("move source must exist and destination must be new")
    old_rel = source.relative_to(gallery).as_posix()
    new_rel = destination.relative_to(gallery).as_posix()
    digest = file_sha256(source)
    asset_id = asset_id_for_file(slug, old_rel, digest, atlas_root=root)
    manifest_path = metadata_root(slug, root) / "observations" / "media-assets" / "ASSET_REGISTRY.json"
    if manifest_path.is_file() and not asset_id:
        raise ValueError(f"manifest does not register current file bytes at {old_rel}")
    connection = connect(db_path)
    moved = False
    manifest_updated = False
    try:
        connection.execute("BEGIN IMMEDIATE")
        if asset_id:
            cursor = connection.execute(
                "UPDATE image_file SET relative_path=?, sha256=?, asset_status='present' WHERE slug=? AND asset_id=?",
                (new_rel, digest, slug, asset_id),
            )
            if cursor.rowcount == 0:
                connection.execute(
                    "INSERT INTO image_file(slug, relative_path, sha256, asset_id, asset_status) VALUES (?, ?, ?, ?, 'present')",
                    (slug, new_rel, digest, asset_id),
                )
        else:
            connection.execute(
                "UPDATE image_file SET relative_path=? WHERE slug=? AND relative_path=?",
                (new_rel, slug, old_rel),
            )
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(source), str(destination))
        moved = True
        if asset_id:
            atlas_scripts = str(root / "scripts")
            atlas_root_text = str(root)
            if atlas_root_text not in sys.path:
                sys.path.insert(0, atlas_root_text)
            if atlas_scripts not in sys.path:
                sys.path.insert(0, atlas_scripts)
            from scripts.media_asset_registry import record_asset_location_change
            record_asset_location_change(
                root / ".01_Active_Atlas_Profiles" / slug,
                old_rel, new_rel, event="move_detected",
            )
            manifest_updated = True
        connection.commit()
        return asset_id
    except Exception:
        connection.rollback()
        if moved and destination.exists() and not source.exists():
            source.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(destination), str(source))
        if manifest_updated and source.is_file():
            try:
                from scripts.media_asset_registry import record_asset_location_change
                record_asset_location_change(
                    root / ".01_Active_Atlas_Profiles" / slug,
                    new_rel, old_rel, event="manual_correction",
                    detail="gallery move rolled back after a failed database update",
                )
            except Exception:
                pass
        raise
    finally:
        connection.close()


def gallery_dir(slug: str, atlas_root: Path | None = None) -> Path:
    """Return the profile's complete recursive media/images collection."""
    return images_root(slug, atlas_root)


def _record_registry_move(slug: str, old_relative: str, new_relative: str, atlas_root: Path | None = None) -> None:
    root = atlas_root or ATLAS_ROOT
    profile = root / ".01_Active_Atlas_Profiles" / slug
    manifest = profile / "metadata" / "observations" / "media-assets" / "ASSET_REGISTRY.json"
    if not manifest.is_file():
        return
    atlas_scripts = str(root / "scripts")
    root_text = str(root)
    if root_text not in sys.path:
        sys.path.insert(0, root_text)
    if atlas_scripts not in sys.path:
        sys.path.insert(0, atlas_scripts)
    from scripts.media_asset_registry import record_asset_location_change
    record_asset_location_change(profile, old_relative, new_relative, event="move_detected")


def observed_basenames(
    slug: str,
    *,
    db_path: Path | None = None,
    lane: str | None = None,
) -> set[str]:
    """Basenames already present as observations for slug (optional lane filter)."""
    con = connect(db_path)
    if lane:
        rows = con.execute(
            """
            SELECT f.relative_path
            FROM image_file f
            JOIN image_observation o ON o.image_id = f.image_id
            JOIN observation_run r ON r.run_id = o.run_id
            WHERE f.slug = ?
              AND (o.lane = ? OR r.lane = ?)
            """,
            (slug, lane, lane),
        ).fetchall()
    else:
        rows = con.execute(
            """
            SELECT f.relative_path
            FROM image_file f
            JOIN image_observation o ON o.image_id = f.image_id
            WHERE f.slug = ?
            """,
            (slug,),
        ).fetchall()
    con.close()
    return {Path(str(r["relative_path"])).name for r in rows}


def list_gallery_images(
    slug: str,
    *,
    limit: int | None = None,
    prefix: str | None = None,
    lane: str | None = None,
    atlas_root: Path | None = None,
    diversify: bool = False,
    skip_observed_db: Path | None = None,
) -> list[Path]:
    """List stills for VLM waves.

    With ``lane`` set (Phase 3): sample that lane folder only — no fallback.

    Without ``lane`` (legacy workflow preference):
      1. media/images/stages/30_wave_solo_char/
      2. media/images/stages/90_ready_waves/
      3. media/images/stages/10_dup_clean/
      4. recursively discovered images under media/images/

    Folder names are optional organizational signals; the full image tree remains
    discoverable regardless of stage taxonomy.

    When ``diversify`` and limiting: round-robin by filename stem prefix
    (token before first ``_``) so one gallery set cannot dominate.

    When ``skip_observed_db`` is set, drop basenames already observed in that DB
    (lane-scoped when ``lane`` is set) before limit/diversify.
    """
    from collections import defaultdict

    from comfyui_harness.gallery_organize import LANE_FOLDER
    from comfyui_harness.gallery_waves import lane_folder

    gdir = gallery_dir(slug, atlas_root)
    stages = gdir / "stages"
    if not gdir.is_dir():
        return []
    exts = {".png", ".jpg", ".jpeg", ".webp"}

    def _files_in(folder: Path) -> list[Path]:
        if not folder.is_dir():
            return []
        return sorted(
            p
            for p in folder.iterdir()
            if p.is_file()
            and p.suffix.lower() in exts
            and (not prefix or p.name.startswith(prefix))
        )

    if lane:
        folder_name = LANE_FOLDER.get(lane) or lane_folder(lane)
        images = _files_in(stages / folder_name)
    else:
        images = _files_in(stages / "30_wave_solo_char")
        if not images:
            images = _files_in(stages / "90_ready_waves")
        if not images:
            images = _files_in(stages / "10_dup_clean")
        if not images:
            images = sorted(
                p for p in gdir.rglob("*")
                if p.is_file() and p.suffix.lower() in exts
                and not any(part.casefold() in {"archive", "duplicates"} for part in p.relative_to(gdir).parts)
                and (not prefix or p.name.startswith(prefix))
            )

    if skip_observed_db is not None:
        seen = observed_basenames(slug, db_path=skip_observed_db, lane=lane)
        if seen:
            images = [p for p in images if p.name not in seen]

    if limit is not None and limit > 0 and len(images) > limit:
        if diversify:
            buckets: dict[str, list[Path]] = defaultdict(list)
            for p in images:
                buckets[p.name.split("_", 1)[0]].append(p)
            keys = sorted(buckets)
            idxs = {k: 0 for k in keys}
            picked: list[Path] = []
            while len(picked) < limit:
                progressed = False
                for k in keys:
                    i = idxs[k]
                    if i < len(buckets[k]):
                        picked.append(buckets[k][i])
                        idxs[k] = i + 1
                        progressed = True
                        if len(picked) >= limit:
                            break
                if not progressed:
                    break
            images = picked
        else:
            step = len(images) / limit
            images = [images[int(i * step)] for i in range(limit)]
    return images


def load_character_physical(slug: str) -> dict[str, Any]:
    path = profile_metadata_path(slug, "CHARACTER_PROFILE.json")
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return dict(data.get("physical") or {})


def upsert_image(
    con: sqlite3.Connection,
    slug: str,
    image: Path,
    *,
    atlas_root: Path | None = None,
    asset_id: str = "",
) -> int:
    gdir = gallery_dir(slug, atlas_root)
    try:
        rel = image.resolve().relative_to(gdir.resolve()).as_posix()
    except ValueError:
        rel = image.name
    sha = file_sha256(image)
    asset_id = asset_id or asset_id_for_file(slug, rel, sha, atlas_root=atlas_root)
    con.execute(
        """
        INSERT INTO image_file(slug, relative_path, sha256, asset_id, asset_status)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(slug, relative_path) DO UPDATE SET
          sha256=excluded.sha256,
          asset_id=CASE WHEN excluded.asset_id != '' THEN excluded.asset_id ELSE image_file.asset_id END,
          asset_status=CASE WHEN excluded.asset_id != '' THEN 'present' ELSE image_file.asset_status END
        """,
        (slug, rel, sha, asset_id, "present" if asset_id else "unregistered"),
    )
    row = con.execute(
        "SELECT image_id FROM image_file WHERE slug=? AND relative_path=?",
        (slug, rel),
    ).fetchone()
    return int(row["image_id"])


def start_run(
    con: sqlite3.Connection,
    *,
    slug: str,
    extractor: str,
    dual_pass: bool,
    schema_version: str = "vision_obs_v1.1",
    lane: str = "",
) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_id = f"{slug}-{stamp}"
    con.execute(
        """
        INSERT INTO observation_run(
          run_id, created_at, slug, extractor, dual_pass, schema_version, status, lane
        ) VALUES (?, ?, ?, ?, ?, ?, 'provisional', ?)
        """,
        (
            run_id,
            datetime.now(timezone.utc).isoformat(),
            slug,
            extractor,
            1 if dual_pass else 0,
            schema_version,
            lane or "",
        ),
    )
    return run_id


def add_observation(
    con: sqlite3.Connection,
    *,
    run_id: str,
    image_id: int,
    observation: dict[str, Any],
    mapped: dict[str, Any],
    status: str = "provisional",
    notes: str = "",
    lane: str = "",
) -> int:
    high_risk = list(mapped.get("high_risk_act_tags") or [])
    asset = con.execute("SELECT asset_id, sha256 FROM image_file WHERE image_id=?", (image_id,)).fetchone()
    cur = con.execute(
        """
        INSERT INTO image_observation(
          run_id, image_id, raw_json, mapped_json, high_risk_tags_json,
          asset_id, source_sha256, status, notes, lane
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            run_id,
            image_id,
            json.dumps(observation),
            json.dumps(mapped),
            json.dumps(high_risk),
            str(asset["asset_id"] or "") if asset else "",
            str(asset["sha256"] or "") if asset else "",
            status,
            notes,
            lane or "",
        ),
    )
    return int(cur.lastrowid)


def build_consensus(observations: list[dict[str, Any]]) -> dict[str, Any]:
    """Mode counts for hair/eyes/skin/clothing only — no cup invent."""
    fields = ("hair_color", "eye_color", "skin_tone", "clothing", "hair_length")
    modes: dict[str, Any] = {}
    counts: dict[str, dict[str, int]] = {}
    for field in fields:
        c: Counter[str] = Counter()
        for obs in observations:
            val = str(obs.get(field) or "unknown").lower()
            if val in {"", "unknown"}:
                continue
            c[val] += 1
        counts[field] = dict(c)
        modes[field] = c.most_common(1)[0][0] if c else None
    return {"modes": modes, "counts": counts, "n": len(observations)}


def meta_conflicts(consensus: dict[str, Any], physical: dict[str, Any]) -> list[dict]:
    out: list[dict] = []
    mapping = {
        "hair_color": "hair_color",
        "eye_color": "eye_color",
    }
    modes = consensus.get("modes") or {}
    for obs_key, meta_key in mapping.items():
        mode = modes.get(obs_key)
        meta = physical.get(meta_key)
        if not mode or not meta:
            continue
        if str(mode).lower() != str(meta).lower():
            out.append(
                {
                    "field": obs_key,
                    "consensus": mode,
                    "character_profile": meta,
                    "status": "meta_conflict",
                }
            )
    return out


def save_consensus_draft(
    con: sqlite3.Connection,
    *,
    run_id: str,
    slug: str,
    consensus: dict[str, Any],
    conflicts: list[dict],
) -> None:
    con.execute(
        """
        INSERT INTO profile_consensus_draft(
          run_id, slug, consensus_json, meta_conflicts_json, status
        ) VALUES (?, ?, ?, ?, 'draft')
        ON CONFLICT(run_id, slug) DO UPDATE SET
          consensus_json=excluded.consensus_json,
          meta_conflicts_json=excluded.meta_conflicts_json,
          status='draft'
        """,
        (run_id, slug, json.dumps(consensus), json.dumps(conflicts)),
    )


def set_observation_status(
    con: sqlite3.Connection,
    obs_id: int,
    status: str,
    *,
    reviewer: str = "legacy_unspecified",
    rationale: str = "",
) -> str:
    """Append a human decision and update the mutable status projection."""
    if status not in {"provisional", "accepted", "rejected", "deferred"}:
        raise ValueError(f"bad status: {status}")
    if not isinstance(reviewer, str) or not reviewer.strip():
        raise ValueError("reviewer is required")
    if len(reviewer) > 120 or len(rationale) > 2000:
        raise ValueError("reviewer or rationale exceeds the allowed length")
    row = con.execute(
        "SELECT asset_id, source_sha256, raw_json, mapped_json FROM image_observation WHERE obs_id=?",
        (obs_id,),
    ).fetchone()
    if row is None:
        raise ValueError(f"observation not found: {obs_id}")
    decision = {"accepted": "accept", "rejected": "reject"}.get(status, "defer")
    payload = json.dumps(
        {"raw": row["raw_json"], "mapped": row["mapped_json"], "source_sha256": row["source_sha256"]},
        sort_keys=True, separators=(",", ":"),
    ).encode("utf-8")
    review_id = str(uuid.uuid4())
    con.execute(
        """INSERT INTO image_review_decision(
             review_id, obs_id, asset_id, decision, reviewer, rationale,
             observed_payload_sha256, created_at
           ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            review_id, obs_id, str(row["asset_id"] or ""), decision,
            reviewer.strip(), rationale.strip(), hashlib.sha256(payload).hexdigest(),
            datetime.now(timezone.utc).isoformat(),
        ),
    )
    projection_status = "provisional" if status == "deferred" else status
    con.execute("UPDATE image_observation SET status=? WHERE obs_id=?", (projection_status, obs_id))
    return review_id


def save_image_classification(
    con: sqlite3.Connection,
    document: dict[str, Any],
    *,
    observation_sha256: str,
) -> None:
    """Store one immutable provisional asset-linked classification."""
    if document.get("provisional") is not True:
        raise ValueError("image classifications must start provisional")
    con.execute(
        """INSERT INTO image_classification_observation(
             observation_id, slug, asset_id, observed_at, source_sha256,
             extractor_id, extractor_version, model, observation_sha256,
             observation_json, status
           ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'provisional')""",
        (
            document["observation_id"], document["profile_slug"], document["asset_id"],
            document["observed_at"], document["source_sha256"],
            document["extractor"]["id"], document["extractor"]["version"],
            document["extractor"]["model"], observation_sha256,
            json.dumps(document, sort_keys=True, separators=(",", ":")),
        ),
    )


def review_image_classification(
    con: sqlite3.Connection,
    observation_id: str,
    *,
    decision: str,
    reviewer: str,
    rationale: str = "",
) -> str:
    if decision not in {"accept", "reject", "defer"}:
        raise ValueError(f"bad image classification decision: {decision}")
    if not reviewer or not reviewer.strip():
        raise ValueError("reviewer is required")
    row = con.execute(
        "SELECT slug, asset_id, observation_sha256 FROM image_classification_observation WHERE observation_id=?",
        (observation_id,),
    ).fetchone()
    if row is None:
        raise ValueError(f"image observation not found: {observation_id}")
    review_id = str(uuid.uuid4())
    con.execute(
        """INSERT INTO image_classification_review(
             review_id, observation_id, slug, asset_id, decision, reviewer,
             rationale, observed_payload_sha256, created_at
           ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            review_id, observation_id, row["slug"], row["asset_id"], decision,
            reviewer.strip(), rationale.strip(), row["observation_sha256"],
            datetime.now(timezone.utc).isoformat(),
        ),
    )
    projection_status = {"accept": "accepted", "reject": "rejected"}.get(decision, "provisional")
    con.execute(
        "UPDATE image_classification_observation SET status=? WHERE observation_id=?",
        (projection_status, observation_id),
    )
    return review_id


def promote_observations(
    *,
    src_db: Path,
    dst_db: Path,
    slug: str,
    obs_ids: list[int],
    accept: bool = True,
    family: str = "pony",
    notes: str = "promoted_from_sandbox",
) -> dict[str, Any]:
    """Copy selected observations by obs_id from src → dst (no VLM re-run).

    Rescores with current gates/quality, inserts under a new hub run_id,
    optionally marks status=accepted. Never writes CHARACTER_PROFILE / tags.db.
    """
    src = connect(src_db)
    dst = connect(dst_db)
    rows = []
    for oid in obs_ids:
        row = src.execute(
            """
            SELECT o.*, f.slug, f.relative_path, f.sha256, f.asset_id
            FROM image_observation o
            JOIN image_file f ON f.image_id = o.image_id
            WHERE o.obs_id=? AND f.slug=?
            """,
            (oid, slug),
        ).fetchone()
        if not row:
            raise ValueError(f"obs_id={oid} not found for slug={slug} in {src_db}")
        rows.append(dict(row))
    if not rows:
        src.close()
        dst.close()
        return {"promoted": 0, "obs_ids": []}

    lane = str(rows[0].get("lane") or "")
    extractor = "promote_from_sandbox"
    run_row = src.execute(
        "SELECT extractor FROM observation_run WHERE run_id=?",
        (rows[0]["run_id"],),
    ).fetchone()
    if run_row:
        extractor = f"promote:{run_row['extractor']}"
    new_run = start_run(
        dst,
        slug=slug,
        extractor=extractor,
        dual_pass=False,
        schema_version="gallery_waves_v1_promote",
        lane=lane,
    )
    promoted: list[dict[str, Any]] = []
    status = "accepted" if accept else "provisional"
    for row in rows:
        scored = rescore_observation_row(row, family=family, lane=lane or None)
        # Ensure image_file exists on dest using stored relative path + sha
        dst.execute(
            """
            INSERT INTO image_file(slug, relative_path, sha256, asset_id, asset_status)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(slug, relative_path) DO UPDATE SET
              sha256=excluded.sha256,
              asset_id=CASE WHEN excluded.asset_id != '' THEN excluded.asset_id ELSE image_file.asset_id END,
              asset_status=CASE WHEN excluded.asset_id != '' THEN 'present' ELSE image_file.asset_status END
            """,
            (slug, row["relative_path"], row["sha256"], row["asset_id"] or "", "present" if row["asset_id"] else "unregistered"),
        )
        image_id = int(
            dst.execute(
                "SELECT image_id FROM image_file WHERE slug=? AND relative_path=?",
                (slug, row["relative_path"]),
            ).fetchone()["image_id"]
        )
        note = notes
        warn_codes = (scored["quality"] or {}).get("warning_codes") or []
        if warn_codes:
            note = f"{notes}; quality:{','.join(warn_codes)}"
        new_obs = add_observation(
            dst,
            run_id=new_run,
            image_id=image_id,
            observation=scored["observation"],
            mapped=scored["mapped"],
            status=status,
            notes=note,
            lane=lane,
        )
        promoted.append(
            {
                "src_obs_id": int(row["obs_id"]),
                "dst_obs_id": new_obs,
                "relative_path": row["relative_path"],
                "sha256": row["sha256"],
                "status": status,
                "route": (scored["quality"] or {}).get("route"),
                "warning_codes": warn_codes,
            }
        )
    dst.commit()
    src.close()
    dst.close()
    return {
        "slug": slug,
        "src_db": str(src_db),
        "dst_db": str(dst_db),
        "run_id": new_run,
        "promoted": len(promoted),
        "status": status,
        "observations": promoted,
    }


def rescore_observation_row(
    row: dict[str, Any] | sqlite3.Row,
    *,
    family: str = "pony",
    lane: str | None = None,
) -> dict[str, Any]:
    """Rebuild quality + mapped from stored wave payloads (no VLM call)."""
    from comfyui_harness.gallery_waves import normalize_waves

    data = dict(row)
    raw = json.loads(data.get("raw_json") or "{}")
    mapped = json.loads(data.get("mapped_json") or "{}")
    waves = raw.get("waves")
    if not isinstance(waves, dict):
        waves = (mapped.get("mapped") or {}) if isinstance(mapped, dict) else {}
    if not isinstance(waves, dict):
        waves = {}
    status = raw.get("wave_status") or mapped.get("wave_status") or {}
    if not isinstance(status, dict):
        status = {}
    use_lane = lane if lane is not None else str(data.get("lane") or "")
    if not use_lane:
        use_lane = str(mapped.get("lane") or "")
    slug = str(data.get("slug") or "")
    if not slug:
        raise ValueError("rescore needs slug on row")
    norm = normalize_waves(slug, waves, status, family=family, lane=use_lane or "")
    return {
        "observation": norm.to_legacy_observation(),
        "mapped": norm.to_mapped(),
        "quality": norm.quality.to_dict() if norm.quality else {},
        "lane": use_lane or "",
    }


def rescore_run(
    con: sqlite3.Connection,
    *,
    slug: str,
    run_id: str | None = None,
    family: str = "pony",
    lane: str | None = None,
    write: bool = False,
) -> list[dict[str, Any]]:
    """Rescore observations for a slug/run; optionally persist mapped_json."""
    sql = """
        SELECT o.*, f.slug, f.relative_path, f.sha256, f.image_id
        FROM image_observation o
        JOIN image_file f ON f.image_id = o.image_id
        WHERE f.slug = ?
    """
    params: list[Any] = [slug]
    if run_id:
        sql += " AND o.run_id = ?"
        params.append(run_id)
    sql += " ORDER BY o.obs_id"
    rows = con.execute(sql, params).fetchall()
    out: list[dict[str, Any]] = []
    for row in rows:
        scored = rescore_observation_row(row, family=family, lane=lane)
        q = scored["quality"]
        entry = {
            "obs_id": int(row["obs_id"]),
            "relative_path": str(row["relative_path"]),
            "sha256": str(row["sha256"]),
            "lane": scored["lane"],
            "route": q.get("route") or "keep",
            "route_stage": q.get("route_stage") or "",
            "confidence": q.get("confidence") or "high",
            "needs_second_pass": bool(q.get("needs_second_pass")),
            "multi_component": bool(q.get("multi_component")),
            "warning_codes": q.get("warning_codes") or [],
            "warnings": q.get("warnings") or [],
        }
        out.append(entry)
        if write:
            notes = str(row["notes"] or "")
            warn_note = f"quality:{','.join(entry['warning_codes'])}" if entry["warning_codes"] else ""
            if warn_note and warn_note not in notes:
                notes = f"{notes}; {warn_note}".strip("; ")
            con.execute(
                """
                UPDATE image_observation
                SET raw_json=?, mapped_json=?, notes=?, lane=?
                WHERE obs_id=?
                """,
                (
                    json.dumps(scored["observation"]),
                    json.dumps(scored["mapped"]),
                    notes,
                    scored["lane"] or str(row["lane"] or ""),
                    int(row["obs_id"]),
                ),
            )
    if write:
        con.commit()
    return out


def route_quality_flags(
    slug: str,
    *,
    hub_db: Path | None = None,
    run_id: str | None = None,
    lane: str | None = None,
    family: str = "pony",
    apply: bool = False,
    atlas_root: Path | None = None,
    rescore_write: bool = True,
) -> dict[str, Any]:
    """Rescore observations and move frames by quality route (31 / 32).

    Dry-run by default. Updates image_file.relative_path when applying moves.
    Does not export-tags or touch CHARACTER_PROFILE.
    """
    import shutil

    from comfyui_harness.gallery_organize import (
        STAGE_SECOND_PASS,
        STAGE_WAVE_MULTI,
        _append_stage_manifest,
        _unique_dest,
        ensure_stages,
        gallery_dir,
        stage_dir,
    )

    root = atlas_root or ATLAS_ROOT
    ensure_stages(slug, atlas_root=root)
    con = connect(hub_db)
    scored = rescore_run(
        con,
        slug=slug,
        run_id=run_id,
        family=family,
        lane=lane,
        write=rescore_write,
    )

    galleries = gallery_dir(slug, atlas_root=root)
    actions: list[dict[str, Any]] = []
    moved = 0
    for entry in scored:
        route = entry["route"]
        if route == "keep" or not entry["route_stage"]:
            actions.append(
                {
                    **entry,
                    "from": entry["relative_path"],
                    "to": entry["relative_path"],
                    "status": "keep",
                }
            )
            continue
        dest_stage = entry["route_stage"]
        if dest_stage not in {STAGE_WAVE_MULTI, STAGE_SECOND_PASS}:
            actions.append({**entry, "status": "skip_unknown_stage"})
            continue
        src = galleries / entry["relative_path"]
        if not src.is_file():
            # try basename search under current stages
            name = Path(entry["relative_path"]).name
            found = None
            for stage in (STAGE_WAVE_MULTI, STAGE_SECOND_PASS, "30_wave_solo_char"):
                cand = galleries / "stages" / stage / name
                if cand.is_file():
                    found = cand
                    break
            if found is None:
                actions.append(
                    {
                        **entry,
                        "from": entry["relative_path"],
                        "to": "",
                        "status": "missing",
                    }
                )
                continue
            src = found
        # already in dest?
        if src.parent.name == dest_stage and src.parent.parent.name == "stages":
            actions.append(
                {
                    **entry,
                    "from": src.relative_to(galleries).as_posix(),
                    "to": src.relative_to(galleries).as_posix(),
                    "status": "already",
                }
            )
            continue
        dest_dir = stage_dir(slug, dest_stage, atlas_root=root)
        dest = _unique_dest(dest_dir, src.name)
        rel_from = src.relative_to(galleries).as_posix()
        rel_to = dest.relative_to(galleries).as_posix()
        status = "moved" if apply else "planned"
        actions.append(
            {
                **entry,
                "from": rel_from,
                "to": rel_to,
                "status": status,
            }
        )
        if apply:
            dest_dir.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dest))
            _record_registry_move(slug, rel_from, rel_to, root)
            con.execute(
                """
                UPDATE image_file SET relative_path=?
                WHERE slug=? AND relative_path=?
                """,
                (rel_to, slug, entry["relative_path"]),
            )
            # also update if path was remapped via basename search
            if entry["relative_path"] != rel_from:
                con.execute(
                    """
                    UPDATE image_file SET relative_path=?
                    WHERE slug=? AND relative_path=?
                    """,
                    (rel_to, slug, rel_from),
                )
            moved += 1
    if apply:
        con.commit()
    con.close()

    tally: dict[str, int] = {}
    for a in actions:
        key = a.get("route") or a.get("status") or "?"
        tally[key] = tally.get(key, 0) + 1
    report: dict[str, Any] = {
        "op": "route-flags",
        "slug": slug,
        "apply": apply,
        "run_id": run_id,
        "lane": lane,
        "planned": len([a for a in actions if a["status"] == "planned"]),
        "moved": moved,
        "tally": tally,
        "actions": actions,
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }
    if apply and moved:
        report["manifest"] = str(
            _append_stage_manifest(slug, report, atlas_root=root)
        )
    return report


def _refuse_lane_eval_db(hub_db: Path | None) -> Path:
    path = Path(hub_db) if hub_db else DEFAULT_DB
    if path.name == EVAL_DB_NAME:
        raise ValueError(
            "tag-accepted refuses the lane-eval database; use the hub DB"
        )
    return path


def _resolve_gallery_file(galleries: Path, relative_path: str) -> Path | None:
    from comfyui_harness.gallery_organize import (
        STAGE_MULTI,
        STAGE_SECOND_PASS,
        STAGE_SOLO_PASS,
        STAGE_TAGGED_MULTI,
        STAGE_TAGGED_SOLO,
        STAGE_WAVE_MULTI,
        STAGE_WAVE_SOLO,
    )

    src = galleries / relative_path
    if src.is_file():
        return src
    name = Path(relative_path).name
    for stage in (
        STAGE_WAVE_SOLO,
        STAGE_WAVE_MULTI,
        STAGE_SECOND_PASS,
        STAGE_TAGGED_SOLO,
        STAGE_TAGGED_MULTI,
        STAGE_SOLO_PASS,
        STAGE_MULTI,
    ):
        cand = galleries / "stages" / stage / name
        if cand.is_file():
            return cand
    return None


def tag_accepted(
    slug: str,
    *,
    hub_db: Path | None = None,
    apply: bool = False,
    atlas_root: Path | None = None,
) -> dict[str, Any]:
    """Move accepted hub observations into 55_User_Reviewed and sync paths.

    Dry-run by default. Refuses the lane-eval database. Does not export-tags
    or write CHARACTER_PROFILE.
    """
    import shutil

    from comfyui_harness.gallery_organize import (
        STAGE_TAGGED_MULTI,
        STAGE_TAGGED_SOLO,
        _append_stage_manifest,
        _unique_dest,
        ensure_stages,
        gallery_dir,
        stage_dir,
    )

    db_path = _refuse_lane_eval_db(hub_db)
    root = atlas_root or ATLAS_ROOT
    ensure_stages(slug, atlas_root=root)
    con = connect(db_path)
    rows = con.execute(
        """
        SELECT o.obs_id, o.lane AS obs_lane, r.lane AS run_lane,
               f.relative_path
        FROM image_observation o
        JOIN image_file f ON f.image_id = o.image_id
        JOIN observation_run r ON r.run_id = o.run_id
        WHERE f.slug = ? AND o.status = 'accepted'
        ORDER BY o.obs_id
        """,
        (slug,),
    ).fetchall()
    galleries = gallery_dir(slug, atlas_root=root)
    lane_stage = {
        "solo_char": STAGE_TAGGED_SOLO,
        "multi_act": STAGE_TAGGED_MULTI,
    }
    actions: list[dict[str, Any]] = []
    moved = 0
    synced = 0
    claimed: dict[str, str] = {}
    for row in rows:
        lane = str(row["obs_lane"] or row["run_lane"] or "")
        stored = str(row["relative_path"])
        dest_stage = lane_stage.get(lane)
        if not dest_stage:
            actions.append(
                {
                    "obs_id": int(row["obs_id"]),
                    "lane": lane,
                    "from": stored,
                    "to": "",
                    "status": "skip_unknown_lane",
                }
            )
            continue
        src = _resolve_gallery_file(galleries, stored)
        if src is None:
            actions.append(
                {
                    "obs_id": int(row["obs_id"]),
                    "lane": lane,
                    "from": stored,
                    "to": "",
                    "status": "missing",
                }
            )
            continue
        src_key = str(src.resolve())
        if src_key in claimed:
            actions.append(
                {
                    "obs_id": int(row["obs_id"]),
                    "lane": lane,
                    "from": stored,
                    "to": claimed[src_key],
                    "status": "already",
                }
            )
            continue
        rel_from = src.relative_to(galleries).as_posix()
        if src.parent.name == dest_stage and src.parent.parent.name == "stages":
            claimed[src_key] = rel_from
            if rel_from == stored:
                actions.append(
                    {
                        "obs_id": int(row["obs_id"]),
                        "lane": lane,
                        "from": rel_from,
                        "to": rel_from,
                        "status": "already",
                    }
                )
                continue
            status = "sync_path"
            if apply:
                cur = con.execute(
                    """
                    UPDATE image_file SET relative_path=?
                    WHERE slug=? AND relative_path=?
                    """,
                    (rel_from, slug, stored),
                )
                if cur.rowcount:
                    synced += 1
                    status = "synced"
                else:
                    status = "already"
            actions.append(
                {
                    "obs_id": int(row["obs_id"]),
                    "lane": lane,
                    "from": stored,
                    "to": rel_from,
                    "status": status,
                }
            )
            continue
        dest_dir = stage_dir(slug, dest_stage, atlas_root=root)
        dest = _unique_dest(dest_dir, src.name)
        rel_to = dest.relative_to(galleries).as_posix()
        claimed[src_key] = rel_to
        status = "moved" if apply else "planned"
        actions.append(
            {
                "obs_id": int(row["obs_id"]),
                "lane": lane,
                "from": rel_from,
                "to": rel_to,
                "status": status,
            }
        )
        if apply:
            dest_dir.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dest))
            _record_registry_move(slug, rel_from, rel_to, root)
            con.execute(
                """
                UPDATE image_file SET relative_path=?
                WHERE slug=? AND relative_path=?
                """,
                (rel_to, slug, stored),
            )
            if stored != rel_from:
                con.execute(
                    """
                    UPDATE image_file SET relative_path=?
                    WHERE slug=? AND relative_path=?
                    """,
                    (rel_to, slug, rel_from),
                )
            moved += 1
    if apply:
        con.commit()
    con.close()
    tally: dict[str, int] = {}
    for action in actions:
        key = str(action.get("status") or "?")
        tally[key] = tally.get(key, 0) + 1
    report: dict[str, Any] = {
        "op": "tag-accepted",
        "slug": slug,
        "apply": apply,
        "planned": len([a for a in actions if a["status"] == "planned"]),
        "moved": moved,
        "synced": synced,
        "tally": tally,
        "actions": actions,
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }
    if apply and (moved or synced):
        report["manifest"] = str(
            _append_stage_manifest(slug, report, atlas_root=root)
        )
    return report


def _acts_summary_is_json_list(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    text = value.strip()
    if not text.startswith("["):
        return False
    try:
        return isinstance(json.loads(text), list)
    except json.JSONDecodeError:
        return False


def profile_readiness(
    slug: str,
    *,
    hub_db: Path | None = None,
    atlas_root: Path | None = None,
) -> dict[str, Any]:
    """Read-only profile and gallery readiness. Does not write the profile."""
    from comfyui_harness.gallery_organize import stage_status

    root = atlas_root or ATLAS_ROOT
    profile_path = profile_metadata_path(slug, "CHARACTER_PROFILE.json", root)
    report: dict[str, Any] = {"slug": slug, "warnings": []}
    if not profile_path.is_file():
        report["profile_missing"] = True
        report["warnings"].append("CHARACTER_PROFILE.json missing")
        return report
    profile = json.loads(profile_path.read_text(encoding="utf-8"))
    provenance = profile.get("provenance") or {}
    if not isinstance(provenance, dict):
        provenance = {}
    confidence = str(profile.get("confidence") or "")
    report["confidence"] = confidence
    report["source"] = profile.get("source")
    report["field_verification"] = provenance.get("field_verification")
    report["confidence_means"] = provenance.get("confidence_means")
    report["open_conflicts"] = provenance.get("open_conflicts") or []
    aliases = profile.get("aliases") or []
    report["aliases"] = aliases
    report["aliases_review"] = provenance.get("aliases_review")
    report["alias_evidence"] = provenance.get("alias_evidence")
    report["unmatched_aliases"] = provenance.get("unmatched") or []
    if confidence == "high" and provenance.get("field_verification") != "verified":
        report["warnings"].append(
            "confidence high means the pipeline prefers this file, "
            "not that physical fields were verified"
        )
    if aliases and provenance.get("aliases_review") != "accepted":
        report["warnings"].append(
            "aliases are not cleared for record merge or training-image selection"
        )
    top = profile.get("acts") or {}
    nested = ((profile.get("content") or {}).get("acts") or {})
    if not isinstance(top, dict):
        top = {}
    if not isinstance(nested, dict):
        nested = {}
    top_list = list(top.get("acts_list") or [])
    nested_list = list(nested.get("acts_list") or [])
    report["acts_list_mismatch"] = top_list != nested_list
    report["acts_summary_json_string"] = _acts_summary_is_json_list(
        top.get("acts_summary")
    ) or _acts_summary_is_json_list(nested.get("acts_summary"))
    if report["acts_list_mismatch"] or report["acts_summary_json_string"]:
        report["warnings"].append(
            "acts copies disagree or acts_summary is a JSON list string; "
            "readers should use content.acts.acts_list"
        )
    manifest_path = metadata_root(slug, root) / "observations" / "user_uploads" / "_reference_manifest.json"
    reviewed = 0
    total = 0
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        total = int(manifest.get("total_reference_images") or 0)
        for item in manifest.get("added") or []:
            if isinstance(item, dict) and item.get("reviewed") is True:
                reviewed += 1
    report["reference_images"] = total
    report["gold_references"] = reviewed
    if total and reviewed == 0:
        report["warnings"].append(
            "user_uploads are not gold references until each file is reviewed"
        )
    intake = metadata_root(slug, root) / "intake" / "legacy" / "INTAKE.md"
    teaching = False
    if intake.is_file():
        text = intake.read_text(encoding="utf-8")
        teaching = (
            "expected teaching case" in text.lower() or "| Height | 165 |" in text
        )
    report["intake_teaching_case_table"] = teaching
    if teaching:
        report["warnings"].append(
            "INTAKE.md still contains the sample teaching-case table"
        )
    report["stages"] = stage_status(slug, atlas_root=root).get("stages") or {}
    db_path = Path(hub_db) if hub_db else DEFAULT_DB
    counts = {"accepted": 0, "provisional": 0, "rejected": 0}
    if db_path.is_file():
        con = connect(db_path)
        try:
            for status_row in con.execute(
                """
                SELECT o.status AS status, COUNT(*) AS n
                FROM image_observation o
                JOIN image_file f ON f.image_id = o.image_id
                WHERE f.slug = ?
                GROUP BY o.status
                """,
                (slug,),
            ):
                counts[str(status_row["status"])] = int(status_row["n"])
        finally:
            con.close()
    else:
        report["warnings"].append(f"hub db missing: {db_path}")
    report["hub_observations"] = counts
    return report


def get_observation(con: sqlite3.Connection, obs_id: int) -> dict[str, Any] | None:
    row = con.execute(
        """
        SELECT o.*, f.slug, f.relative_path, f.sha256
        FROM image_observation o
        JOIN image_file f ON f.image_id = o.image_id
        WHERE o.obs_id=?
        """,
        (obs_id,),
    ).fetchone()
    if not row:
        return None
    return dict(row)


def matrix_spec_from_accepted(
    row: dict[str, Any],
    *,
    checkpoint: str,
    family_quality: str,
    seed: int = 42042,
    atlas_slug: str | None = None,
    subject_override: str | None = None,
) -> dict[str, Any]:
    """Build a Hub-compatible matrix body from an accepted observation row."""
    if row.get("status") != "accepted":
        raise ValueError("observation must be status=accepted")
    mapped = json.loads(row["mapped_json"])
    slug = atlas_slug or row["slug"]
    subject = subject_override
    if subject is None:
        subject = ", ".join(mapped.get("subject_tags") or [])
    parts = {
        "quality": family_quality,
        "subject": subject or "",
        "act": ", ".join(mapped.get("act_tags") or []),
        "camera": ", ".join(mapped.get("camera_tags") or []),
        "negatives": [],
        "extras": {
            "source": "gallery_observation",
            "obs_id": row["obs_id"],
            "family": "bsy",
        },
        "part_order": ["quality", "subject", "act", "camera"],
        "dedupe_chunks": True,
    }
    return {
        "checkpoint": checkpoint,
        "recipe": parts,
        "seed_mode": "screening",
        "seed": seed,
        "grid_count": 1,
        "atlas_slug": slug,
        "session_name": f"vlm-gallery-{slug}-obs{row['obs_id']}",
        "hypothesis": f"Accepted gallery observation {row['obs_id']} dry/queue pilot",
        "as_exercise": False,
    }


def export_profile_tags(
    slug: str,
    *,
    hub_db: Path | None = None,
    atlas_root: Path | None = None,
) -> dict[str, Any]:
    """Atomically rebuild the tags projection from accepted hub observations."""
    from comfyui_harness.gallery_organize import gallery_tags_dir

    root = atlas_root or ATLAS_ROOT
    tags_dir = gallery_tags_dir(slug, atlas_root=root)
    tags_dir.mkdir(parents=True, exist_ok=True)
    db_path = tags_dir / "tags.db"

    hub = connect(hub_db)
    rows = hub.execute(
        """
        SELECT o.obs_id, o.run_id, o.mapped_json, o.raw_json, o.status, o.lane AS obs_lane,
               o.asset_id AS observation_asset_id,
               r.lane AS run_lane, r.created_at,
               f.sha256, f.relative_path, f.asset_id
        FROM image_observation o
        JOIN image_file f ON f.image_id = o.image_id
        JOIN observation_run r ON r.run_id = o.run_id
        WHERE f.slug = ? AND o.status = 'accepted'
        ORDER BY o.obs_id
        """,
        (slug,),
    ).fetchall()
    hub.close()

    fd, temp_name = tempfile.mkstemp(prefix=".tags-", suffix=".db", dir=tags_dir)
    os.close(fd)
    temp_path = Path(temp_name)
    out: sqlite3.Connection | None = None
    image_count = 0
    obs_count = 0
    field_count = 0
    seen_images: set[tuple[str, str]] = set()

    try:
        out = sqlite3.connect(str(temp_path))
        out.executescript(PROFILE_TAGS_SCHEMA)
        for row in rows:
            sha = str(row["sha256"] or "")
            rel = str(row["relative_path"] or "")
            lane = str(row["obs_lane"] or row["run_lane"] or "")
            stage = rel.split("/", 1)[0] if "/" in rel else ""
            key = (sha, rel)
            if key not in seen_images:
                out.execute(
                    """
                    INSERT INTO image(asset_id, sha256, relative_path, lane, stage)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (str(row["asset_id"] or row["observation_asset_id"] or ""), sha, rel, lane, stage),
                )
                seen_images.add(key)
                image_count += 1

            mapped = json.loads(row["mapped_json"] or "{}")
            raw = json.loads(row["raw_json"] or "{}")
            wave_payloads = raw.get("waves")
            if not isinstance(wave_payloads, dict):
                wave_payloads = (mapped.get("mapped") or {}) if isinstance(mapped, dict) else {}
            if not isinstance(wave_payloads, dict):
                wave_payloads = {}
            waves = sorted(wave_payloads.keys())
            if not waves and isinstance(raw.get("wave_status"), dict):
                waves = sorted(raw["wave_status"].keys())
            fluid = mapped.get("fluid_tags") or raw.get("fluid_tags") or []
            positive = str(mapped.get("positive") or raw.get("positive") or "")
            q = mapped.get("quality") if isinstance(mapped.get("quality"), dict) else {}
            warn_codes = mapped.get("warnings") or q.get("warning_codes") or []
            out.execute(
                """
                INSERT INTO observation(
                  obs_id, lane, waves_json, subject_tags, act_tags, fluid_tags,
                  positive, status, created_at, hub_run_id, asset_id, sha256, relative_path,
                  warnings_json, confidence, needs_second_pass, route, multi_component
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    int(row["obs_id"]),
                    lane,
                    json.dumps(waves),
                    json.dumps(mapped.get("subject_tags") or []),
                    json.dumps(mapped.get("act_tags") or []),
                    json.dumps(fluid),
                    positive,
                    str(row["status"] or ""),
                    str(row["created_at"] or ""),
                    str(row["run_id"] or ""),
                    str(row["observation_asset_id"] or row["asset_id"] or ""),
                    sha,
                    rel,
                    json.dumps(warn_codes),
                    str(mapped.get("confidence") or q.get("confidence") or ""),
                    1 if (mapped.get("needs_second_pass") or q.get("needs_second_pass")) else 0,
                    str(mapped.get("route") or q.get("route") or ""),
                    1 if (mapped.get("multi_component") or q.get("multi_component")) else 0,
                ),
            )
            obs_count += 1

            for wave, payload in wave_payloads.items():
                if not isinstance(payload, dict):
                    continue
                for field, value in payload.items():
                    out.execute(
                        """
                        INSERT OR REPLACE INTO wave_field(obs_id, wave, field, value)
                        VALUES (?, ?, ?, ?)
                        """,
                        (int(row["obs_id"]), str(wave), str(field), json.dumps(value)),
                    )
                    field_count += 1

        out.commit()
        out.close()
        out = None
        os.replace(temp_path, db_path)
    except Exception:
        if out is not None:
            out.rollback()
            out.close()
        temp_path.unlink(missing_ok=True)
        raise

    manifest = {
        "slug": slug,
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "hub_db": str(hub_db or DEFAULT_DB),
        "tags_db": str(db_path),
        "image_count": image_count,
        "observation_count": obs_count,
        "wave_field_count": field_count,
        "character_profile_mutated": False,
    }
    manifest_path = tags_dir / "EXPORT_MANIFEST.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest
