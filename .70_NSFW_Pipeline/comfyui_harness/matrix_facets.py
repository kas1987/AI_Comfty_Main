"""Project Generation Runs into checkpoint-family × category facets for the Matrix Reviewer."""
from __future__ import annotations

import json
import re
import sqlite3
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from comfyui_harness.db import MIGA_DB
from comfyui_harness.media_resolve import normalize_rel_path, resolve_media_file

PIPELINE_ROOT = Path(__file__).resolve().parents[1]
INDEX_PATH = PIPELINE_ROOT / "db" / "matrix_facet_index.json"

ACT_TOKENS = (
    "doggy",
    "doggystyle",
    "missionary",
    "cowgirl",
    "blowjob",
    "facial",
    "creampie",
    "anal",
    "dap",
    "titjob",
    "footjob",
    "mating_press",
    "facesitting",
)
ETHNICITY_TOKENS = (
    "latina",
    "japanese",
    "korean",
    "chinese",
    "nordic",
    "blonde",
    "african",
    "ebony",
    "asian",
    "european",
    "mena",
    "indian",
    "thai",
    "vietnamese",
    "filipina",
)
TYPE_TOKENS = (
    "bare",
    "lingerie",
    "portrait",
    "closeup",
    "fullbody",
    "side",
    "rear",
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def infer_family(checkpoint: str) -> str:
    n = (checkpoint or "").replace("\\", "/").lower()
    name = Path(n).name
    if re.search(r"(^|[^a-z])(pn)([^a-z]|$)|pony|pdxl|_pd\d|sdpd|pr23|cyberrealisticpony|pmp", name):
        return "Pony"
    if re.search(r"zimage|z-image|_zit", name):
        return "Z-Image"
    if re.search(r"flux", name):
        return "Flux"
    if re.search(r"illustrious|novaunreal|nova3dcg|nova_", name):
        return "Illustrious"
    if re.search(r"sdxl|[-_]xl(?:[\-_.]|$)|bsy|cyberrealisticxl|realvis", name):
        return "SDXL"
    # folder cue
    parts = n.split("/")
    for p in parts:
        if p in ("pony", "sdxl", "z-image", "flux", "illustrious"):
            return {"pony": "Pony", "sdxl": "SDXL", "z-image": "Z-Image", "flux": "Flux", "illustrious": "Illustrious"}[p]
    return "Other"


def _find_token(blob: str, tokens: tuple[str, ...]) -> str | None:
    low = blob.lower()
    for t in tokens:
        if t in low:
            return t
    return None


def project_run(row: dict[str, Any]) -> dict[str, Any]:
    meta = row.get("metadata") or {}
    if isinstance(meta, str):
        try:
            meta = json.loads(meta)
        except json.JSONDecodeError:
            meta = {}
    ckpt = meta.get("checkpoint") or ""
    parts = meta.get("prompt_parts") or {}
    session = row.get("session_name") or ""
    out_raw = row.get("output_path") or ""
    rel = normalize_rel_path(out_raw)
    blob = " ".join(
        [
            session,
            rel,
            row.get("run_name") or "",
            row.get("positive_prompt") or "",
            str(parts.get("act") or ""),
            str(parts.get("subject") or ""),
            str(meta.get("axis_value") or ""),
            str(meta.get("axis_name") or ""),
        ]
    )

    if meta.get("axis_name") == "act" and meta.get("axis_value"):
        act = meta.get("axis_value")
    elif parts.get("act"):
        act = parts.get("act")
    else:
        act = _find_token(blob, ACT_TOKENS)

    ethnicity = _find_token(blob, ETHNICITY_TOKENS)
    rtype = _find_token(blob, TYPE_TOKENS)
    resolved = resolve_media_file(rel)
    media = f"/media/{rel}" if resolved else None

    return {
        "id": row.get("id"),
        "run_name": row.get("run_name"),
        "session": session,
        "status": row.get("status"),
        "seed": row.get("seed"),
        "seed_role": meta.get("seed_role"),
        "checkpoint": ckpt,
        "family": infer_family(ckpt),
        "output_path": rel,
        "media": media,
        "has_file": resolved is not None,
        "exercise_id": meta.get("exercise_id"),
        "stack_id": meta.get("stack_id"),
        "positive_prompt": row.get("positive_prompt") or "",
        "negative_prompt": row.get("negative_prompt") or "",
        "facets": {
            "act": (str(act).strip() if act else None) or "unknown",
            "ethnicity": ethnicity or "unknown",
            "type": rtype or "unknown",
            "session": session or "unknown",
            "exercise": meta.get("exercise_id") or "none",
        },
    }


def build_facet_index(
    *,
    miga_db: Path | None = None,
    write_cache: bool = True,
    cache_path: Path | None = None,
) -> dict[str, Any]:
    db = miga_db or MIGA_DB
    cache = cache_path or INDEX_PATH
    runs_out: list[dict[str, Any]] = []
    if db.is_file():
        conn = sqlite3.connect(str(db))
        conn.row_factory = sqlite3.Row
        try:
            rows = conn.execute(
                """SELECT id, run_name, session_name, status, seed, output_path,
                          positive_prompt, negative_prompt, metadata
                   FROM generation_runs ORDER BY id DESC"""
            ).fetchall()
        except sqlite3.Error:
            rows = []
        conn.close()
        for row in rows:
            runs_out.append(project_run(dict(row)))

    families = sorted({r["family"] for r in runs_out})
    facet_values: dict[str, list[str]] = {}
    for key in ("act", "ethnicity", "type", "session", "exercise"):
        vals = sorted({(r["facets"].get(key) or "unknown") for r in runs_out})
        facet_values[key] = vals

    # Pre-aggregate cells for each facet dimension: family x value
    grids: dict[str, list[dict[str, Any]]] = {}
    for dim, values in facet_values.items():
        cells = []
        for fam in families:
            for val in values:
                matching = [
                    r
                    for r in runs_out
                    if r["family"] == fam and (r["facets"].get(dim) or "unknown") == val
                ]
                if not matching:
                    continue
                cover = next((r for r in matching if r.get("media")), matching[0])
                cells.append(
                    {
                        "family": fam,
                        "value": val,
                        "count": len(matching),
                        "with_file": sum(1 for r in matching if r.get("has_file")),
                        "cover_media": cover.get("media"),
                        "cover_run_id": cover.get("id"),
                        "run_ids": [r["id"] for r in matching],
                    }
                )
        grids[dim] = cells

    index = {
        "version": 1,
        "updated_at": _utc_now(),
        "total_runs": len(runs_out),
        "with_file": sum(1 for r in runs_out if r.get("has_file")),
        "families": families,
        "facet_dimensions": list(facet_values.keys()),
        "facet_values": facet_values,
        "grids": grids,
        "runs": runs_out,
    }
    if write_cache:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(index, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return index


def load_or_build_index(
    *,
    miga_db: Path | None = None,
    cache_path: Path | None = None,
    max_age_seconds: int = 300,
) -> dict[str, Any]:
    cache = cache_path or INDEX_PATH
    if cache.is_file():
        try:
            data = json.loads(cache.read_text(encoding="utf-8"))
            # Always rebuild if empty or stale mtime
            age = datetime.now(timezone.utc).timestamp() - cache.stat().st_mtime
            if data.get("runs") is not None and age <= max_age_seconds:
                return data
        except (OSError, json.JSONDecodeError):
            pass
    return build_facet_index(miga_db=miga_db, write_cache=True, cache_path=cache)
