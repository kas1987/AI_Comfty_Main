#!/usr/bin/env python3
"""Read-only macro pipeline report and workflow diff for the RLY author corpus (ADR 0044).

Pure stdlib. Opens the author corpus SQLite database strictly read-only via
URL-encoded ``file:...?mode=ro`` (reusing ``rly_cast_paths.ro_sqlite_uri``) plus
``PRAGMA query_only = ON``. Joins ``prompt_alignments.json`` strictly
read-only, diffs embedded ComfyUI graphs against ``RLY_Character_Still.json``
on normalized node types and semantic widget defaults (ignoring ``pos``,
``size``, and node IDs), emits strict finite JSON (``allow_nan=False``),
Markdown macro reports, and self-contained HTML dashboards via
``rly_xy_matrix.write_matrix_html``.

Usage:
    python scripts/rly_author_macro_report.py \\
        --db .80_DBs/rly_author_corpus/rly_author_corpus.db \\
        --report-out report.md \\
        --html-out dashboard.html \\
        --json-out summary.json
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import sys
from typing import Any, Iterable

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import rly_cast_paths as cast_paths  # noqa: E402
from rly_cast_paths import prompt_alignments_path as resolve_alignments_path, ro_sqlite_uri  # noqa: E402
from rly_xy_matrix import LINK_MODES, atomic_write_text, write_matrix_html  # noqa: E402

DEFAULT_DB_PATH = REPO_ROOT / ".80_DBs" / "rly_author_corpus" / "rly_author_corpus.db"
DEFAULT_WORKFLOW_PATH = (
    REPO_ROOT
    / "ComfyUI-Art"
    / "user"
    / "default"
    / "workflows"
    / "Bench"
    / "RLY"
    / "RLY_Character_Still.json"
)
_DEFAULT_ALIGNMENTS_AT_IMPORT = resolve_alignments_path()
DEFAULT_ALIGNMENTS_PATH = _DEFAULT_ALIGNMENTS_AT_IMPORT


def default_alignments_path() -> Path:
    """Resolve default prompt alignments at call time.

    Honors a monkeypatched ``DEFAULT_ALIGNMENTS_PATH`` when a test replaces
    the import-time snapshot.
    """
    if DEFAULT_ALIGNMENTS_PATH is not _DEFAULT_ALIGNMENTS_AT_IMPORT:
        return Path(DEFAULT_ALIGNMENTS_PATH)
    return resolve_alignments_path()


REPORT_SCHEMA_VERSION = "rly.author_macro_report.v1"
MAX_JSON_FILE_BYTES = 16 * 1024 * 1024  # bounded workflow/alignments reads
DEFAULT_CORPUS_ROOT = (
    REPO_ROOT / "Models" / "loras" / "Krea2" / "characters" / "RLY_Thot"
)

LAYOUT_ONLY_NODE_TYPES = frozenset({"MarkdownNote", "Note", "Reroute"})

SIZE_TEXT_RE = re.compile(r"^\s*(\d+)\s*[xX×]\s*(\d+)\s*$")

STANDARD_ASPECT_BUCKETS: tuple[tuple[str, float], ...] = (
    ("9:16 portrait", 9.0 / 16.0),
    ("2:3 portrait", 2.0 / 3.0),
    ("3:4 portrait", 3.0 / 4.0),
    ("4:5 portrait", 4.0 / 5.0),
    ("1:1 square", 1.0),
    ("5:4 landscape", 5.0 / 4.0),
    ("4:3 landscape", 4.0 / 3.0),
    ("3:2 landscape", 3.0 / 2.0),
    ("16:9 landscape", 16.0 / 9.0),
)

POSITIONAL_WIDGET_SCHEMAS: dict[str, tuple[str, ...]] = {
    "UNETLoader": ("unet_name", "weight_dtype"),
    "DiffusionModelLoader": ("unet_name", "weight_dtype"),
    "CheckpointLoaderSimple": ("ckpt_name",),
    "CheckpointLoader": ("config_name", "ckpt_name"),
    "CLIPLoader": ("clip_name", "type", "device"),
    "DualCLIPLoader": ("clip_name1", "clip_name2", "type", "device"),
    "TripleCLIPLoader": ("clip_name1", "clip_name2", "clip_name3"),
    "VAELoader": ("vae_name",),
    "KSampler": (
        "seed",
        "control_after_generate",
        "steps",
        "cfg",
        "sampler_name",
        "scheduler",
        "denoise",
    ),
    "KSamplerAdvanced": (
        "add_noise",
        "noise_seed",
        "control_after_generate",
        "steps",
        "cfg",
        "sampler_name",
        "scheduler",
        "start_at_step",
        "end_at_step",
        "return_with_leftover_noise",
    ),
    "BasicScheduler": ("scheduler", "steps", "denoise"),
    "BetaSamplingScheduler": ("steps", "alpha", "beta"),
    "CFGGuider": ("cfg",),
    "KSamplerSelect": ("sampler_name",),
    "EmptySD3LatentImage": ("width", "height", "batch_size"),
    "EmptyLatentImage": ("width", "height", "batch_size"),
    "EmptyFlux2LatentImage": ("width", "height", "batch_size"),
    "ModelSamplingAuraFlow": ("shift",),
    "ModelSamplingSD3": ("shift",),
    "ModelSamplingDiscreteFlow": ("shift", "multiplier"),
    "LoraLoader": ("lora_name", "strength_model", "strength_clip"),
    "LoraLoaderModelOnly": ("lora_name", "strength_model"),
    "Chromatic_RLYCharacter": (
        "character",
        "plate",
        "strength",
        "include_text_layers",
        "z1_framing",
        "z2_pose",
        "z3_identity",
        "z4_volume",
        "z5_finish",
    ),
    "Chromatic_Compiler": ("krea2_enhancer_strength",),
}

SEMANTIC_PARAM_ORDER: tuple[str, ...] = (
    "unet",
    "clip",
    "vae",
    "steps",
    "cfg",
    "sampler",
    "scheduler",
    "denoise",
    "shift",
    "lora_strength",
)


def _finite_float(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        num = float(value)
        return num if math.isfinite(num) else None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            num = float(text)
        except ValueError:
            return None
        return num if math.isfinite(num) else None
    return None


def _is_api_link(value: Any) -> bool:
    return (
        isinstance(value, list)
        and len(value) == 2
        and isinstance(value[0], (str, int))
        and not isinstance(value[0], bool)
        and isinstance(value[1], int)
        and not isinstance(value[1], bool)
    )


def _percentile(sorted_values: list[float], q: float) -> float | None:
    if not sorted_values:
        return None
    if len(sorted_values) == 1:
        return sorted_values[0]
    pos = (len(sorted_values) - 1) * q
    lo = math.floor(pos)
    hi = math.ceil(pos)
    if lo == hi:
        return sorted_values[lo]
    weight = pos - lo
    return sorted_values[lo] * (1.0 - weight) + sorted_values[hi] * weight


def _numeric_summary(
    values: Iterable[Any], *, round_digits: int = 4
) -> dict[str, Any] | None:
    clean = sorted(v for v in (_finite_float(x) for x in values) if v is not None)
    if not clean:
        return None
    mean_val = sum(clean) / len(clean)
    return {
        "count": len(clean),
        "min": round(clean[0], round_digits),
        "p10": round(_percentile(clean, 0.10) or 0.0, round_digits),
        "p25": round(_percentile(clean, 0.25) or 0.0, round_digits),
        "median": round(_percentile(clean, 0.50) or 0.0, round_digits),
        "mean": round(mean_val, round_digits),
        "p75": round(_percentile(clean, 0.75) or 0.0, round_digits),
        "p90": round(_percentile(clean, 0.90) or 0.0, round_digits),
        "max": round(clean[-1], round_digits),
    }


def _rate(count: int, total: int) -> float:
    if total <= 0:
        return 0.0
    return round(count / total, 4)


def _reject_json_constant(value: str) -> Any:
    raise ValueError(f"non-finite JSON constant not allowed: {value}")


def _safe_json_loads(raw: Any, fallback: Any) -> Any:
    if raw is None:
        return fallback
    if isinstance(raw, (list, dict)):
        return raw
    if not isinstance(raw, str):
        return fallback
    text = raw.strip()
    if not text:
        return fallback
    try:
        return json.loads(text, parse_constant=_reject_json_constant)
    except (json.JSONDecodeError, ValueError, RecursionError):
        return fallback


def _read_bounded_json_file(path: Path, *, max_bytes: int = MAX_JSON_FILE_BYTES) -> Any:
    """Read a JSON file with a size gate, strict constants, and clean errors."""
    p = Path(path)
    try:
        if p.stat().st_size > max_bytes:
            raise ValueError(f"JSON file exceeds {max_bytes} bytes: {p}")
        raw = p.read_text(encoding="utf-8")
    except OSError:
        raise
    try:
        return json.loads(raw, parse_constant=_reject_json_constant)
    except RecursionError as exc:
        raise ValueError(f"JSON nesting too deep: {p}") from exc


def _normalize_weight_name(raw: Any) -> str | None:
    if raw is None:
        return None
    text = str(raw).strip()
    if not text:
        return None
    parts = re.split(r"[\\/]+", text)
    base = parts[-1].strip() if parts else text
    return base or None


def _normalize_text_token(raw: Any) -> str | None:
    if raw is None:
        return None
    text = str(raw).strip()
    return text or None


def _normalize_value_key(value: Any, *, is_weight: bool = False) -> str | None:
    if is_weight:
        base = _normalize_weight_name(value)
        return base.lower() if base else None
    text = _normalize_text_token(value)
    return text.lower() if text else None


def _format_num_label(value: float) -> str:
    if abs(value - round(value)) < 1e-9:
        return str(int(round(value)))
    return f"{value:g}"


def _distribution_rows(
    values: Iterable[Any],
    *,
    is_weight: bool = False,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    counts: Counter[str] = Counter()
    display_votes: dict[str, Counter[str]] = defaultdict(Counter)
    for raw in values:
        if raw is None or isinstance(raw, bool):
            continue
        if isinstance(raw, (int, float)):
            num = _finite_float(raw)
            if num is None:
                continue
            label = _format_num_label(num)
            key = label
        else:
            label = _normalize_weight_name(raw) if is_weight else _normalize_text_token(raw)
            if not label:
                continue
            key = label.lower()
        counts[key] += 1
        display_votes[key][label] += 1
    rows: list[dict[str, Any]] = []
    for key, count in counts.most_common(limit):
        canonical_label = display_votes[key].most_common(1)[0][0]
        rows.append({"value": canonical_label, "normalized_key": key, "count": count})
    return rows


def _primary_value(dist_rows: list[dict[str, Any]]) -> str | None:
    if not dist_rows:
        return None
    return str(dist_rows[0]["value"])


def _aspect_bucket(width: int | None, height: int | None) -> str | None:
    if not width or not height or width <= 0 or height <= 0:
        return None
    ratio = width / height
    best_label = min(
        STANDARD_ASPECT_BUCKETS,
        key=lambda item: abs(math.log(ratio / item[1])),
    )[0]
    return best_label


def _parse_size(
    width: Any,
    height: Any,
    size_text: Any,
    civitai_width: Any = None,
    civitai_height: Any = None,
) -> tuple[int | None, int | None]:
    w = int(width) if isinstance(width, int) and not isinstance(width, bool) and width > 0 else None
    h = int(height) if isinstance(height, int) and not isinstance(height, bool) and height > 0 else None
    if w and h:
        return w, h
    if isinstance(size_text, str):
        match = SIZE_TEXT_RE.match(size_text)
        if match:
            mw, mh = int(match.group(1)), int(match.group(2))
            if mw > 0 and mh > 0:
                return mw, mh
    cw = (
        int(civitai_width)
        if isinstance(civitai_width, int) and not isinstance(civitai_width, bool) and civitai_width > 0
        else None
    )
    ch = (
        int(civitai_height)
        if isinstance(civitai_height, int) and not isinstance(civitai_height, bool) and civitai_height > 0
        else None
    )
    if cw and ch:
        return cw, ch
    return None, None


def _model_family(model_name: str | None) -> str:
    if not model_name:
        return "no-recipe"
    low = model_name.lower()
    if "lomo" in low:
        return "lomo"
    if "sickollie" in low or "sick_ollie" in low:
        return "sickollie"
    if "krea2" in low or "krea-2" in low or "krea_2" in low:
        return "krea2-turbo" if "turbo" in low else "krea2-other"
    return "other"


def _card_group(slug_or_name: str) -> str:
    first = (slug_or_name or "").strip()[:1].upper()
    if "A" <= first <= "F":
        return "A-F"
    if "G" <= first <= "L":
        return "G-L"
    if "M" <= first <= "R":
        return "M-R"
    return "S-Z"


def _phrase_present(phrase: str, haystack: str) -> bool:
    needle = re.sub(r"\s+", " ", phrase.strip().lower())
    if not needle:
        return True
    target = re.sub(r"\s+", " ", haystack.strip().lower())
    pattern = r"(?<![a-z0-9])" + re.escape(needle) + r"(?![a-z0-9])"
    return re.search(pattern, target) is not None


def _ensure_strict_finite_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, allow_nan=False, indent=2)


def open_corpus_readonly(db_path: Path) -> sqlite3.Connection:
    """Open an author corpus SQLite database strictly read-only."""
    resolved = Path(db_path)
    if not resolved.is_file():
        raise FileNotFoundError(f"author corpus database not found: {resolved}")
    conn = sqlite3.connect(ro_sqlite_uri(resolved), uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only = ON;")
    return conn


def _parse_widgets_dict(node_type: str, widgets_raw: Any) -> dict[str, Any]:
    parsed = _safe_json_loads(widgets_raw, None)
    if isinstance(parsed, dict):
        return {k: v for k, v in parsed.items() if not _is_api_link(v)}
    if isinstance(parsed, list):
        schema = POSITIONAL_WIDGET_SCHEMAS.get(node_type)
        if not schema:
            return {}
        mapped: dict[str, Any] = {}
        for idx, field in enumerate(schema):
            if idx < len(parsed):
                mapped[field] = parsed[idx]
        return mapped
    return {}


def _extract_semantic_values(
    node_type: str, widgets: dict[str, Any], out: dict[str, list[Any]]
) -> None:
    nt_low = node_type.lower()

    if node_type in {"UNETLoader", "DiffusionModelLoader"}:
        name = _normalize_weight_name(widgets.get("unet_name"))
        if name:
            out["unet"].append(name)
    elif node_type in {"CheckpointLoaderSimple", "CheckpointLoader"}:
        name = _normalize_weight_name(widgets.get("ckpt_name"))
        if name:
            out["unet"].append(name)
    elif "unetloader" in nt_low or "diffusionmodel" in nt_low:
        for key in ("unet_name", "model_name", "ckpt_name"):
            name = _normalize_weight_name(widgets.get(key))
            if name:
                out["unet"].append(name)
                break

    if node_type in {"CLIPLoader", "DualCLIPLoader", "TripleCLIPLoader"} or "cliploader" in nt_low:
        for key in ("clip_name", "clip_name1", "clip_name2", "clip_name3"):
            name = _normalize_weight_name(widgets.get(key))
            if name:
                out["clip"].append(name)

    if node_type == "VAELoader" or "vaeloader" in nt_low:
        name = _normalize_weight_name(widgets.get("vae_name"))
        if name:
            out["vae"].append(name)

    for key in ("steps",):
        if key in widgets:
            val = _finite_float(widgets[key])
            if val is not None and val > 0:
                out["steps"].append(val)
    for key in ("cfg", "cfg_scale"):
        if key in widgets:
            val = _finite_float(widgets[key])
            if val is not None and val >= 0:
                out["cfg"].append(val)
    for key in ("sampler_name", "sampler"):
        if key in widgets:
            tok = _normalize_text_token(widgets[key])
            if tok:
                out["sampler"].append(tok)
    if "scheduler" in widgets:
        tok = _normalize_text_token(widgets["scheduler"])
        if tok:
            out["scheduler"].append(tok)
    if "denoise" in widgets:
        val = _finite_float(widgets["denoise"])
        if val is not None and 0.0 <= val <= 1.0:
            out["denoise"].append(val)

    for key, raw_val in widgets.items():
        if "shift" in key.lower():
            val = _finite_float(raw_val)
            if val is not None:
                out["shift"].append(val)

    if "lora" in nt_low or node_type == "Chromatic_RLYCharacter":
        extracted_lora = False
        for key in ("strength_model", "strength", "lora_strength"):
            if key in widgets:
                val = _finite_float(widgets[key])
                if val is not None:
                    out["lora_strength"].append(val)
                    extracted_lora = True
                    break
        if not extracted_lora:
            for key, raw_val in widgets.items():
                if (
                    key.lower().startswith("lora_")
                    and isinstance(raw_val, dict)
                    and raw_val.get("on", True) is not False
                ):
                    val = _finite_float(raw_val.get("strength"))
                    if val is not None:
                        out["lora_strength"].append(val)

    if "width" in widgets and "height" in widgets:
        w = _finite_float(widgets.get("width"))
        h = _finite_float(widgets.get("height"))
        if w and h and w > 0 and h > 0:
            out["width"].append(w)
            out["height"].append(h)


def _summarize_semantic_pool(pool: dict[str, list[Any]]) -> dict[str, Any]:
    return {
        "unet": _distribution_rows(pool["unet"], is_weight=True, limit=20),
        "clip": _distribution_rows(pool["clip"], is_weight=True, limit=20),
        "vae": _distribution_rows(pool["vae"], is_weight=True, limit=20),
        "steps": {
            "summary": _numeric_summary(pool["steps"]),
            "distribution": _distribution_rows(pool["steps"], limit=20),
        },
        "cfg": {
            "summary": _numeric_summary(pool["cfg"]),
            "distribution": _distribution_rows(pool["cfg"], limit=20),
        },
        "sampler": _distribution_rows(pool["sampler"], limit=20),
        "scheduler": _distribution_rows(pool["scheduler"], limit=20),
        "denoise": {
            "summary": _numeric_summary(pool["denoise"]),
            "distribution": _distribution_rows(pool["denoise"], limit=20),
        },
        "shift": {
            "summary": _numeric_summary(pool["shift"]),
            "distribution": _distribution_rows(pool["shift"], limit=20),
        },
        "lora_strength": {
            "summary": _numeric_summary(pool["lora_strength"]),
            "distribution": _distribution_rows(pool["lora_strength"], limit=20),
        },
    }


def _empty_semantic_pool() -> dict[str, list[Any]]:
    return {
        "unet": [],
        "clip": [],
        "vae": [],
        "steps": [],
        "cfg": [],
        "sampler": [],
        "scheduler": [],
        "denoise": [],
        "shift": [],
        "lora_strength": [],
        "width": [],
        "height": [],
    }


def parse_workflow_json(payload: Any) -> dict[str, Any]:
    """Parse either a GUI ``workflow`` graph or an API ``prompt`` graph.

    Explicitly ignores ``pos``, ``size``, and node IDs.
    """
    if not isinstance(payload, dict):
        raise ValueError("workflow JSON must be an object")

    nodes: list[dict[str, Any]] = []
    if isinstance(payload.get("nodes"), list):
        graph_source = "workflow"
        for raw_node in payload["nodes"]:
            if not isinstance(raw_node, dict):
                continue
            node_type = _normalize_text_token(raw_node.get("type"))
            if not node_type:
                continue
            widgets: dict[str, Any] = {}
            if "widgets_values" in raw_node:
                widgets.update(_parse_widgets_dict(node_type, raw_node.get("widgets_values")))
            named = raw_node.get("widgets_values_named")
            if isinstance(named, dict):
                widgets.update(_parse_widgets_dict(node_type, named))
            nodes.append({"node_type": node_type, "widgets": widgets})
    elif payload and all(
        isinstance(v, dict) and isinstance(v.get("class_type"), str)
        for v in payload.values()
    ):
        graph_source = "prompt"
        for raw_node in payload.values():
            node_type = _normalize_text_token(raw_node.get("class_type"))
            if not node_type:
                continue
            widgets = _parse_widgets_dict(node_type, raw_node.get("inputs"))
            nodes.append({"node_type": node_type, "widgets": widgets})
    else:
        raise ValueError(
            "workflow JSON must be a ComfyUI GUI graph ('nodes' list) or API prompt graph ('class_type' map)"
        )

    type_counts: Counter[str] = Counter()
    semantic_pool = _empty_semantic_pool()
    for node in nodes:
        type_counts[node["node_type"]] += 1
        _extract_semantic_values(node["node_type"], node["widgets"], semantic_pool)

    return {
        "graph_source": graph_source,
        "node_count": len(nodes),
        "node_type_counts": dict(sorted(type_counts.items())),
        "semantic_defaults": _summarize_semantic_pool(semantic_pool),
    }


def _primary_semantic(defaults: dict[str, Any], param: str) -> tuple[Any, float | None]:
    slot = defaults.get(param)
    if isinstance(slot, list):
        val = _primary_value(slot)
        return val, _finite_float(val)
    if isinstance(slot, dict):
        dist = slot.get("distribution") or []
        summary = slot.get("summary")
        primary = _primary_value(dist)
        med = summary.get("median") if isinstance(summary, dict) else None
        return primary, _finite_float(med)
    return None, None


def compute_coverage(conn: sqlite3.Connection) -> dict[str, Any]:
    meta_row = conn.execute("SELECT * FROM corpus_meta WHERE id = 1").fetchone()
    meta = dict(meta_row) if meta_row is not None else None

    card_totals = conn.execute(
        """
        SELECT
            COUNT(*) AS cards,
            COALESCE(SUM(author_still_count), 0) AS author_still_count_sum,
            COALESCE(SUM(author_mp4_count), 0) AS author_mp4_count_sum,
            COALESCE(SUM(civitai_image_count), 0) AS civitai_image_count_sum,
            COALESCE(SUM(CASE WHEN trained_word_count > 1 THEN 1 ELSE 0 END), 0) AS multi_trained_words_cards,
            COALESCE(SUM(prefix_anomaly), 0) AS prefix_anomaly_cards
        FROM card
        """
    ).fetchone()

    img_totals = conn.execute(
        """
        SELECT
            COUNT(*) AS images,
            COALESCE(SUM(is_disguised_png), 0) AS disguised_png,
            COALESCE(SUM(is_ftyp_video), 0) AS ftyp_video,
            COALESCE(SUM(has_embedded_meta), 0) AS has_embedded_meta,
            COALESCE(SUM(has_parameters), 0) AS has_parameters,
            COALESCE(SUM(has_workflow), 0) AS has_workflow,
            COALESCE(SUM(has_prompt_graph), 0) AS has_prompt_graph,
            COALESCE(SUM(has_so_loader), 0) AS has_so_loader,
            COALESCE(SUM(has_exif), 0) AS has_exif,
            COALESCE(SUM(has_xmp), 0) AS has_xmp
        FROM image
        """
    ).fetchone()

    by_source_kind = [
        {"source_kind": r["source_kind"], "count": r["cnt"]}
        for r in conn.execute(
            "SELECT source_kind, COUNT(*) AS cnt FROM image GROUP BY source_kind ORDER BY cnt DESC, source_kind"
        ).fetchall()
    ]
    by_match_status = [
        {"match_status": r["match_status"], "count": r["cnt"]}
        for r in conn.execute(
            "SELECT match_status, COUNT(*) AS cnt FROM image GROUP BY match_status ORDER BY cnt DESC, match_status"
        ).fetchall()
    ]

    prompt_totals = conn.execute(
        """
        SELECT
            COUNT(*) AS total,
            COALESCE(SUM(is_canonical), 0) AS canonical
        FROM prompt
        """
    ).fetchone()
    prompts_by_source = [
        {
            "prompt_source": r["prompt_source"],
            "count": r["cnt"],
            "canonical_count": r["canon_cnt"],
        }
        for r in conn.execute(
            """
            SELECT
                prompt_source,
                COUNT(*) AS cnt,
                COALESCE(SUM(is_canonical), 0) AS canon_cnt
            FROM prompt
            GROUP BY prompt_source
            ORDER BY cnt DESC, prompt_source
            """
        ).fetchall()
    ]

    recipe_totals = conn.execute(
        """
        SELECT
            COUNT(*) AS total,
            COALESCE(SUM(is_canonical), 0) AS canonical
        FROM recipe
        """
    ).fetchone()
    recipes_by_source = [
        {
            "recipe_source": r["recipe_source"],
            "count": r["cnt"],
            "canonical_count": r["canon_cnt"],
        }
        for r in conn.execute(
            """
            SELECT
                recipe_source,
                COUNT(*) AS cnt,
                COALESCE(SUM(is_canonical), 0) AS canon_cnt
            FROM recipe
            GROUP BY recipe_source
            ORDER BY cnt DESC, recipe_source
            """
        ).fetchall()
    ]

    sharpness_vals = [
        r["laplacian_var"]
        for r in conn.execute(
            "SELECT laplacian_var FROM image WHERE laplacian_var IS NOT NULL"
        ).fetchall()
    ]

    local_stills = sum(
        row["count"] for row in by_source_kind if row["source_kind"] == "local_still"
    )

    return {
        "corpus_meta": meta,
        "cards": int(card_totals["cards"]),
        "author_still_count_sum": int(card_totals["author_still_count_sum"]),
        "author_mp4_count_sum": int(card_totals["author_mp4_count_sum"]),
        "civitai_image_count_sum": int(card_totals["civitai_image_count_sum"]),
        "multi_trained_words_cards": int(card_totals["multi_trained_words_cards"]),
        "prefix_anomaly_cards": int(card_totals["prefix_anomaly_cards"]),
        "images": int(img_totals["images"]),
        "by_source_kind": by_source_kind,
        "by_match_status": by_match_status,
        "is_disguised_png": int(img_totals["disguised_png"]),
        "disguised_png_rate_of_local_stills": _rate(int(img_totals["disguised_png"]), local_stills),
        "is_ftyp_video": int(img_totals["ftyp_video"]),
        "embedded_meta_flags": {
            "has_embedded_meta": int(img_totals["has_embedded_meta"]),
            "has_parameters": int(img_totals["has_parameters"]),
            "has_workflow": int(img_totals["has_workflow"]),
            "has_prompt_graph": int(img_totals["has_prompt_graph"]),
            "has_so_loader": int(img_totals["has_so_loader"]),
            "has_exif": int(img_totals["has_exif"]),
            "has_xmp": int(img_totals["has_xmp"]),
        },
        "prompts": {
            "total": int(prompt_totals["total"]),
            "canonical": int(prompt_totals["canonical"]),
            "by_source": prompts_by_source,
        },
        "recipes": {
            "total": int(recipe_totals["total"]),
            "canonical": int(recipe_totals["canonical"]),
            "by_source": recipes_by_source,
        },
        "laplacian_sharpness": _numeric_summary(sharpness_vals),
    }


def compute_checkpoints(conn: sqlite3.Connection) -> dict[str, Any]:
    rows = conn.execute(
        """
        SELECT model_name, weight_dtype, vae_name, clip_name
        FROM recipe
        WHERE is_canonical = 1
        """
    ).fetchall()
    return {
        "canonical_recipe_rows": len(rows),
        "model_name": _distribution_rows((r["model_name"] for r in rows), is_weight=True, limit=30),
        "weight_dtype": _distribution_rows((r["weight_dtype"] for r in rows), limit=20),
        "vae_name": _distribution_rows((r["vae_name"] for r in rows), is_weight=True, limit=20),
        "clip_name": _distribution_rows((r["clip_name"] for r in rows), is_weight=True, limit=20),
    }


def compute_sampling(conn: sqlite3.Connection) -> dict[str, Any]:
    recipe_rows = conn.execute(
        """
        SELECT steps, cfg_scale, sampler, scheduler, denoise, model_shift, size_text
        FROM recipe
        WHERE is_canonical = 1
        """
    ).fetchall()

    img_rows = conn.execute(
        """
        SELECT i.width, i.height, i.civitai_width, i.civitai_height, r.size_text
        FROM image i
        LEFT JOIN recipe r ON r.image_id = i.image_id AND r.is_canonical = 1
        """
    ).fetchall()

    resolutions: Counter[str] = Counter()
    aspects: Counter[str] = Counter()
    for r in img_rows:
        w, h = _parse_size(
            r["width"],
            r["height"],
            r["size_text"],
            r["civitai_width"],
            r["civitai_height"],
        )
        if w and h:
            resolutions[f"{w}x{h}"] += 1
            bucket = _aspect_bucket(w, h)
            if bucket:
                aspects[bucket] += 1

    return {
        "canonical_recipe_rows": len(recipe_rows),
        "steps": {
            "summary": _numeric_summary(r["steps"] for r in recipe_rows),
            "distribution": _distribution_rows((r["steps"] for r in recipe_rows), limit=25),
        },
        "cfg_scale": {
            "summary": _numeric_summary(r["cfg_scale"] for r in recipe_rows),
            "distribution": _distribution_rows((r["cfg_scale"] for r in recipe_rows), limit=25),
        },
        "sampler": _distribution_rows((r["sampler"] for r in recipe_rows), limit=25),
        "scheduler": _distribution_rows((r["scheduler"] for r in recipe_rows), limit=25),
        "denoise": {
            "summary": _numeric_summary(r["denoise"] for r in recipe_rows),
            "distribution": _distribution_rows((r["denoise"] for r in recipe_rows), limit=20),
        },
        "model_shift": {
            "summary": _numeric_summary(r["model_shift"] for r in recipe_rows),
            "distribution": _distribution_rows((r["model_shift"] for r in recipe_rows), limit=25),
        },
        "top_resolutions": [
            {"resolution": k, "count": v} for k, v in resolutions.most_common(20)
        ],
        "aspect_buckets": [
            {"aspect": k, "count": v} for k, v in aspects.most_common(15)
        ],
    }


def compute_loras(conn: sqlite3.Connection) -> dict[str, Any]:
    rows = conn.execute(
        """
        SELECT image_id, slug, role, name_or_file, civitai_version_id, strength, resource_type
        FROM lora_usage
        """
    ).fetchall()

    role_counts = Counter(r["role"] for r in rows)
    main_strengths: list[float] = []
    secondary_groups: dict[str, dict[str, Any]] = {}
    civitai_groups: dict[str, dict[str, Any]] = {}

    for r in rows:
        role = r["role"]
        strength = _finite_float(r["strength"])
        if role == "main":
            if strength is not None:
                main_strengths.append(strength)
        elif role == "secondary":
            label = _normalize_weight_name(r["name_or_file"]) or "(unknown)"
            key = label.lower()
            entry = secondary_groups.setdefault(
                key,
                {
                    "name_or_file": label,
                    "count": 0,
                    "slugs": set(),
                    "strengths": [],
                },
            )
            entry["count"] += 1
            entry["slugs"].add(r["slug"])
            if strength is not None:
                entry["strengths"].append(strength)
        elif role == "civitai_resource":
            vid = r["civitai_version_id"]
            label = _normalize_weight_name(r["name_or_file"]) or ""
            rtype = _normalize_text_token(r["resource_type"]) or ""
            key = f"{vid if vid is not None else 'none'}|{label.lower()}|{rtype.lower()}"
            entry = civitai_groups.setdefault(
                key,
                {
                    "civitai_version_id": vid,
                    "name_or_file": label or None,
                    "resource_type": rtype or None,
                    "count": 0,
                    "slugs": set(),
                    "strengths": [],
                },
            )
            entry["count"] += 1
            entry["slugs"].add(r["slug"])
            if strength is not None:
                entry["strengths"].append(strength)

    top_secondary = sorted(
        (
            {
                "name_or_file": e["name_or_file"],
                "count": e["count"],
                "card_count": len(e["slugs"]),
                "strength_summary": _numeric_summary(e["strengths"]),
            }
            for e in secondary_groups.values()
        ),
        key=lambda x: (-x["count"], -x["card_count"], x["name_or_file"].lower()),
    )[:25]

    top_civitai = sorted(
        (
            {
                "civitai_version_id": e["civitai_version_id"],
                "name_or_file": e["name_or_file"],
                "resource_type": e["resource_type"],
                "count": e["count"],
                "card_count": len(e["slugs"]),
                "strength_summary": _numeric_summary(e["strengths"]),
            }
            for e in civitai_groups.values()
        ),
        key=lambda x: (-x["count"], -x["card_count"], str(x["civitai_version_id"] or "")),
    )[:25]

    return {
        "total_rows": len(rows),
        "by_role": [
            {"role": role, "count": count}
            for role, count in role_counts.most_common()
        ],
        "main_strength": {
            "summary": _numeric_summary(main_strengths),
            "distribution": _distribution_rows(main_strengths, limit=25),
        },
        "top_secondary": top_secondary,
        "top_civitai_resources": top_civitai,
    }


def compute_workflow_diff(
    conn: sqlite3.Connection,
    studio_workflow_path: Path,
) -> dict[str, Any]:
    wp = Path(studio_workflow_path)
    if not wp.is_file():
        raise FileNotFoundError(f"studio workflow JSON not found: {wp}")
    studio_payload = _read_bounded_json_file(wp)
    studio_parsed = parse_workflow_json(studio_payload)

    wn_rows = conn.execute(
        """
        SELECT image_id, slug, graph_source, node_type, widgets_json
        FROM workflow_node
        """
    ).fetchall()

    source_images: dict[str, set[str]] = defaultdict(set)
    source_node_counts: Counter[str] = Counter()
    all_images: set[str] = set()
    all_slugs: set[str] = set()

    author_node_occ: Counter[str] = Counter()
    author_node_graphs: dict[str, set[str]] = defaultdict(set)
    author_node_sources: dict[str, set[str]] = defaultdict(set)

    wf_semantic_pool = _empty_semantic_pool()
    for r in wn_rows:
        img_id = r["image_id"]
        gsrc = r["graph_source"]
        ntype = r["node_type"]
        all_images.add(img_id)
        all_slugs.add(r["slug"])
        source_images[gsrc].add(img_id)
        source_node_counts[gsrc] += 1
        author_node_occ[ntype] += 1
        author_node_graphs[ntype].add(img_id)
        author_node_sources[ntype].add(gsrc)
        widgets = _parse_widgets_dict(ntype, r["widgets_json"])
        _extract_semantic_values(ntype, widgets, wf_semantic_pool)

    studio_types = studio_parsed["node_type_counts"]
    author_types_set = set(author_node_occ.keys())
    studio_types_set = set(studio_types.keys())

    author_only = sorted(
        (
            {
                "node_type": nt,
                "node_occurrences": author_node_occ[nt],
                "graph_count": len(author_node_graphs[nt]),
                "graph_sources": sorted(author_node_sources[nt]),
                "is_layout_only": nt in LAYOUT_ONLY_NODE_TYPES,
            }
            for nt in (author_types_set - studio_types_set)
        ),
        key=lambda x: (-x["graph_count"], -x["node_occurrences"], x["node_type"]),
    )
    studio_only = sorted(
        (
            {
                "node_type": nt,
                "studio_count": studio_types[nt],
                "is_layout_only": nt in LAYOUT_ONLY_NODE_TYPES,
            }
            for nt in (studio_types_set - author_types_set)
        ),
        key=lambda x: (-x["studio_count"], x["node_type"]),
    )
    shared = sorted(
        (
            {
                "node_type": nt,
                "studio_count": studio_types[nt],
                "author_graph_count": len(author_node_graphs[nt]),
                "author_node_occurrences": author_node_occ[nt],
                "graph_sources": sorted(author_node_sources[nt]),
                "is_layout_only": nt in LAYOUT_ONLY_NODE_TYPES,
            }
            for nt in (author_types_set & studio_types_set)
        ),
        key=lambda x: (-x["author_graph_count"], x["node_type"]),
    )

    wf_defaults = _summarize_semantic_pool(wf_semantic_pool)

    recipe_rows = conn.execute(
        """
        SELECT model_name, clip_name, vae_name, steps, cfg_scale, sampler, scheduler, denoise, model_shift
        FROM recipe
        WHERE is_canonical = 1
        """
    ).fetchall()
    main_lora_rows = conn.execute(
        "SELECT strength FROM lora_usage WHERE role = 'main' AND strength IS NOT NULL"
    ).fetchall()
    recipe_pool = _empty_semantic_pool()
    for r in recipe_rows:
        if r["model_name"]:
            name = _normalize_weight_name(r["model_name"])
            if name:
                recipe_pool["unet"].append(name)
        if r["clip_name"]:
            name = _normalize_weight_name(r["clip_name"])
            if name:
                recipe_pool["clip"].append(name)
        if r["vae_name"]:
            name = _normalize_weight_name(r["vae_name"])
            if name:
                recipe_pool["vae"].append(name)
        if r["steps"] is not None:
            recipe_pool["steps"].append(r["steps"])
        if r["cfg_scale"] is not None:
            recipe_pool["cfg"].append(r["cfg_scale"])
        if r["sampler"]:
            recipe_pool["sampler"].append(r["sampler"])
        if r["scheduler"]:
            recipe_pool["scheduler"].append(r["scheduler"])
        if r["denoise"] is not None:
            recipe_pool["denoise"].append(r["denoise"])
        if r["model_shift"] is not None:
            recipe_pool["shift"].append(r["model_shift"])
    for r in main_lora_rows:
        val = _finite_float(r["strength"])
        if val is not None:
            recipe_pool["lora_strength"].append(val)
    recipe_defaults = _summarize_semantic_pool(recipe_pool)

    weight_params = {"unet", "clip", "vae"}
    parameter_deltas: list[dict[str, Any]] = []
    for param in SEMANTIC_PARAM_ORDER:
        studio_pri, studio_num = _primary_semantic(studio_parsed["semantic_defaults"], param)
        wf_pri, wf_med = _primary_semantic(wf_defaults, param)
        rec_pri, rec_med = _primary_semantic(recipe_defaults, param)
        compare_author = wf_pri if wf_pri is not None else rec_pri
        compare_author_num = wf_med if wf_med is not None else rec_med
        is_weight = param in weight_params

        differs: bool | None
        if studio_pri is None and compare_author is None:
            differs = None
        elif studio_pri is None or compare_author is None:
            differs = True
        elif studio_num is not None and compare_author_num is not None:
            differs = abs(studio_num - compare_author_num) > 1e-6
        else:
            differs = _normalize_value_key(studio_pri, is_weight=is_weight) != _normalize_value_key(
                compare_author, is_weight=is_weight
            )

        parameter_deltas.append(
            {
                "parameter": param,
                "studio_value": studio_pri,
                "author_workflow_primary": wf_pri,
                "author_workflow_median": wf_med,
                "author_recipe_primary": rec_pri,
                "author_recipe_median": rec_med,
                "differs": differs,
            }
        )

    return {
        "studio_workflow_path": str(wp),
        "studio_graph_source": studio_parsed["graph_source"],
        "studio_node_count": studio_parsed["node_count"],
        "studio_node_type_counts": studio_types,
        "studio_semantic_defaults": studio_parsed["semantic_defaults"],
        "ignores_pos_size_node_ids": True,
        "author_graph_image_count": len(all_images),
        "author_card_count": len(all_slugs),
        "author_by_source": [
            {
                "graph_source": gsrc,
                "graph_image_count": len(source_images[gsrc]),
                "node_row_count": source_node_counts[gsrc],
            }
            for gsrc in sorted(source_node_counts.keys())
        ],
        "author_only_node_types": author_only,
        "studio_only_node_types": studio_only,
        "shared_node_types": shared,
        "author_workflow_semantic_defaults": wf_defaults,
        "author_canonical_recipe_defaults": recipe_defaults,
        "parameter_deltas": parameter_deltas,
    }


def compute_prompt_anatomy_and_alignment(
    conn: sqlite3.Connection,
    prompt_alignments_path: Path,
) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    ap = Path(prompt_alignments_path)
    if not ap.is_file():
        raise FileNotFoundError(f"prompt_alignments.json not found: {ap}")
    alignments_doc = _read_bounded_json_file(ap)
    char_list = alignments_doc.get("characters") if isinstance(alignments_doc, dict) else []
    align_by_slug: dict[str, dict[str, Any]] = {}
    if isinstance(char_list, list):
        for entry in char_list:
            if isinstance(entry, dict) and isinstance(entry.get("slug"), str):
                align_by_slug[entry["slug"].strip().lower()] = entry

    prompt_rows = conn.execute(
        """
        SELECT
            p.slug, p.word_count, p.char_count,
            p.has_hex_color, p.hex_tokens_json,
            p.has_primary_trigger, p.has_all_secondary,
            p.has_headroom_term, p.artifact_flags_json,
            c.trained_word_count
        FROM prompt p
        JOIN card c ON c.slug = p.slug
        WHERE p.is_canonical = 1
        """
    ).fetchall()

    total_p = len(prompt_rows)
    word_counts: list[int] = []
    hex_hits = 0
    hex_token_counts: Counter[str] = Counter()
    headroom_hits = 0
    primary_hits = 0
    all_sec_hits = 0
    multi_prompt_total = 0
    multi_prompt_all_sec_hits = 0
    artifact_counts: Counter[str] = Counter()

    for r in prompt_rows:
        word_counts.append(int(r["word_count"]))
        if r["has_hex_color"]:
            hex_hits += 1
        tokens = _safe_json_loads(r["hex_tokens_json"], [])
        if isinstance(tokens, list):
            for tok in tokens:
                if isinstance(tok, str) and tok.strip():
                    hex_token_counts[tok.strip().lower()] += 1
        if r["has_headroom_term"]:
            headroom_hits += 1
        if r["has_primary_trigger"]:
            primary_hits += 1
        if r["has_all_secondary"]:
            all_sec_hits += 1
        if int(r["trained_word_count"]) > 1:
            multi_prompt_total += 1
            if r["has_all_secondary"]:
                multi_prompt_all_sec_hits += 1
        flags = _safe_json_loads(r["artifact_flags_json"], [])
        if isinstance(flags, list):
            for flag in set(str(f).strip() for f in flags if str(f).strip()):
                artifact_counts[flag] += 1
        elif isinstance(flags, dict):
            for flag, enabled in flags.items():
                if enabled:
                    artifact_counts[str(flag).strip()] += 1

    card_rows = conn.execute(
        """
        SELECT
            slug, name, primary_trigger, trained_words_json, trained_word_count,
            filename_trigger, prefix_anomaly
        FROM card
        ORDER BY slug
        """
    ).fetchall()

    multi_cards_total = 0
    multi_cards_all_present = 0
    multi_cards_omitted = 0
    multi_cards_unmatched = 0
    omitted_details: list[dict[str, Any]] = []
    helper_present_cards = 0
    helper_omitted_cards = 0
    helper_details: list[dict[str, Any]] = []

    prefix_anomalies: list[dict[str, Any]] = []
    filename_drift: list[dict[str, Any]] = []
    filename_missing = 0

    card_alignment_status: dict[str, dict[str, Any]] = {}

    for c in card_rows:
        slug = c["slug"]
        slug_key = slug.strip().lower()
        primary = _normalize_text_token(c["primary_trigger"])
        filename_trig = _normalize_text_token(c["filename_trigger"])
        trained_words = [
            str(w).strip()
            for w in (_safe_json_loads(c["trained_words_json"], []) or [])
            if str(w).strip()
        ]
        secondary_words = trained_words[1:] if len(trained_words) > 1 else []
        is_prefix_anomaly = bool(c["prefix_anomaly"])
        align_entry = align_by_slug.get(slug_key)
        first_run_prompt = (
            str(align_entry.get("first_run_prompt") or "") if align_entry else ""
        )
        helper_words = (
            [str(w).strip() for w in (align_entry.get("helper_words") or []) if str(w).strip()]
            if align_entry
            else []
        )

        if is_prefix_anomaly:
            prefix_anomalies.append(
                {
                    "slug": slug,
                    "name": c["name"],
                    "primary_trigger": primary,
                    "filename_trigger": filename_trig,
                    "alignment_trigger": align_entry.get("trigger") if align_entry else None,
                }
            )

        if not primary or not filename_trig:
            filename_missing += 1
        elif primary.lower() != filename_trig.lower():
            filename_drift.append(
                {
                    "slug": slug,
                    "name": c["name"],
                    "primary_trigger": primary,
                    "filename_trigger": filename_trig,
                }
            )

        bucket = "single_tw"
        missing_secondary: list[str] = []
        missing_helpers: list[str] = []

        if int(c["trained_word_count"]) > 1 or secondary_words:
            multi_cards_total += 1
            if align_entry is None:
                multi_cards_unmatched += 1
                bucket = "multi_tw_missing"
            else:
                missing_secondary = [
                    w for w in secondary_words if not _phrase_present(w, first_run_prompt)
                ]
                if helper_words:
                    missing_helpers = [
                        w for w in helper_words if not _phrase_present(w, first_run_prompt)
                    ]
                    if missing_helpers:
                        helper_omitted_cards += 1
                    else:
                        helper_present_cards += 1
                    helper_details.append(
                        {
                            "slug": slug,
                            "name": c["name"],
                            "helper_words": helper_words,
                            "missing_helper_words": missing_helpers,
                        }
                    )

                if missing_secondary or missing_helpers:
                    multi_cards_omitted += 1
                    bucket = "multi_tw_missing"
                    omitted_details.append(
                        {
                            "slug": slug,
                            "name": c["name"],
                            "primary_trigger": primary,
                            "secondary_trained_words": secondary_words,
                            "missing_secondary_words": missing_secondary,
                            "helper_words": helper_words,
                            "missing_helper_words": missing_helpers,
                        }
                    )
                else:
                    multi_cards_all_present += 1
                    bucket = "multi_tw_ok"
        elif helper_words and align_entry is not None:
            missing_helpers = [
                w for w in helper_words if not _phrase_present(w, first_run_prompt)
            ]
            if missing_helpers:
                helper_omitted_cards += 1
                bucket = "multi_tw_missing"
            else:
                helper_present_cards += 1
            helper_details.append(
                {
                    "slug": slug,
                    "name": c["name"],
                    "helper_words": helper_words,
                    "missing_helper_words": missing_helpers,
                }
            )

        if is_prefix_anomaly:
            bucket = "prefix_anomaly"

        card_alignment_status[slug] = {
            "alignment_bucket": bucket,
            "missing_secondary_words": missing_secondary,
            "missing_helper_words": missing_helpers,
            "in_prompt_alignments": align_entry is not None,
        }

    report_section = {
        "canonical_prompt_count": total_p,
        "word_count": _numeric_summary(word_counts),
        "hex_color_count": hex_hits,
        "hex_color_rate": _rate(hex_hits, total_p),
        "top_hex_tokens": [
            {"token": tok, "count": cnt} for tok, cnt in hex_token_counts.most_common(15)
        ],
        "headroom_count": headroom_hits,
        "headroom_rate": _rate(headroom_hits, total_p),
        "primary_trigger_count": primary_hits,
        "primary_trigger_rate": _rate(primary_hits, total_p),
        "all_secondary_count": all_sec_hits,
        "all_secondary_rate": _rate(all_sec_hits, total_p),
        "multi_tw_prompt_count": multi_prompt_total,
        "multi_tw_prompt_all_secondary_count": multi_prompt_all_sec_hits,
        "multi_tw_prompt_all_secondary_rate": _rate(multi_prompt_all_sec_hits, multi_prompt_total),
        "artifact_rates": [
            {
                "flag": flag,
                "count": cnt,
                "rate": _rate(cnt, total_p),
            }
            for flag, cnt in artifact_counts.most_common()
        ],
        "prompt_alignments_join": {
            "path": str(ap),
            "alignment_characters_total": len(align_by_slug),
            "multi_trained_words_cards": multi_cards_total,
            "multi_tw_all_present_in_first_run": multi_cards_all_present,
            "multi_tw_omitted_in_first_run": multi_cards_omitted,
            "multi_tw_unmatched_in_alignments": multi_cards_unmatched,
            "helper_words_present_cards": helper_present_cards,
            "helper_words_omitted_cards": helper_omitted_cards,
            "helper_words_details": helper_details,
            "omitted_details": omitted_details,
            "prefix_anomaly_count": len(prefix_anomalies),
            "prefix_anomalies": prefix_anomalies,
            "filename_trigger_drift_count": len(filename_drift),
            "filename_trigger_drift": filename_drift,
            "filename_trigger_missing_count": filename_missing,
        },
    }
    return report_section, card_alignment_status


def _vault_locator_parts(rep_path: str) -> tuple[str, str] | None:
    """Parse ``vault:{slug}/{name}``; return ``None`` when the locator is unusable."""
    if not isinstance(rep_path, str) or not rep_path.startswith("vault:"):
        return None
    rest = rep_path[len("vault:") :]
    if "/" not in rest or "\\" in rest:
        return None
    slug, name = rest.split("/", 1)
    if (
        not slug
        or not name
        or "/" in name
        or "\\" in name
        or ":" in name
        or name in {".", ".."}
        or ".." in Path(name).parts
        or not cast_paths.is_safe_slug(slug)
    ):
        return None
    return slug, name


def _rebase_rep_path(
    rep_path: str,
    html_out: Path,
    corpus_root: Path | None = None,
) -> str:
    """Rebase a corpus-relative ``rep_path`` against ``html_out.parent``.

    Absolute targets are made relative directly; relative shelf targets are
    first anchored at ``corpus_root`` (default: the RLY corpus root). Vault
    locators ``vault:{slug}/{name}`` resolve against ``media_author_root()``
    and never against ``RLY_Thot``. On a cross-drive mismatch for a validated
    vault target, a ``file://`` URI is emitted; malformed vault locators
    return ``""`` so unusable raw strings are not echoed into HTML ``src``.
    """
    vault_parts = _vault_locator_parts(rep_path)
    if vault_parts is not None or (
        isinstance(rep_path, str) and rep_path.startswith("vault:")
    ):
        if vault_parts is None:
            return ""
        slug, name = vault_parts
        try:
            media_root = cast_paths.media_author_root()
        except cast_paths.CastPathError:
            return ""
        if media_root is None:
            return ""
        try:
            resolved_root = media_root.resolve()
            target = (media_root / slug / name).resolve()
            if target == resolved_root or not target.is_relative_to(resolved_root):
                return ""
            slug_dir = (media_root / slug).resolve()
            if target != slug_dir and not target.is_relative_to(slug_dir):
                return ""
            try:
                return Path(os.path.relpath(str(target), str(Path(html_out).parent))).as_posix()
            except ValueError:
                return target.as_uri()
        except (ValueError, OSError, RuntimeError):
            return ""

    raw = Path(rep_path)
    try:
        base = Path(html_out).parent
        target = raw if raw.is_absolute() else (Path(corpus_root) if corpus_root is not None else DEFAULT_CORPUS_ROOT) / raw
        return Path(os.path.relpath(str(target), str(base))).as_posix()
    except (ValueError, OSError, RuntimeError):
        return rep_path


def build_dashboard_payload(
    conn: sqlite3.Connection,
    report: dict[str, Any],
    card_alignment_status: dict[str, dict[str, Any]],
    *,
    link_mode: str = "relative",
    html_out: Path | None = None,
    corpus_root: Path | None = None,
) -> dict[str, Any]:
    if link_mode not in LINK_MODES:
        raise ValueError(f"link_mode must be one of {LINK_MODES}")

    cards = conn.execute(
        """
        SELECT
            c.slug, c.name, c.primary_trigger, c.trained_word_count,
            c.author_still_count, c.author_mp4_count, c.prefix_anomaly
        FROM card c
        ORDER BY c.slug
        """
    ).fetchall()

    prompt_stats: dict[str, list[int]] = defaultdict(list)
    for r in conn.execute(
        "SELECT slug, word_count FROM prompt WHERE is_canonical = 1"
    ).fetchall():
        prompt_stats[r["slug"]].append(int(r["word_count"]))

    recipe_models: dict[str, Counter[str]] = defaultdict(Counter)
    recipe_counts: Counter[str] = Counter()
    for r in conn.execute(
        "SELECT slug, model_name FROM recipe WHERE is_canonical = 1"
    ).fetchall():
        recipe_counts[r["slug"]] += 1
        norm = _normalize_weight_name(r["model_name"])
        if norm:
            recipe_models[r["slug"]][norm] += 1

    wf_counts: Counter[str] = Counter()
    for r in conn.execute(
        "SELECT slug, COUNT(DISTINCT image_id) AS cnt FROM workflow_node GROUP BY slug"
    ).fetchall():
        wf_counts[r["slug"]] = int(r["cnt"])

    rep_paths: dict[str, str] = {}
    for r in conn.execute(
        """
        SELECT slug, rel_path
        FROM image
        WHERE source_kind = 'local_still' AND rel_path IS NOT NULL AND rel_path != ''
        ORDER BY slug, image_id
        """
    ).fetchall():
        rep_paths.setdefault(r["slug"], str(r["rel_path"]))

    tier_order = {
        "workflow+recipe": 0,
        "recipe_only": 1,
        "prompt_only": 2,
        "no_meta": 3,
    }
    group_order = {"A-F": 0, "G-L": 1, "M-R": 2, "S-Z": 3}
    align_order = {
        "prefix_anomaly": 0,
        "multi_tw_missing": 1,
        "multi_tw_ok": 2,
        "single_tw": 3,
    }

    items: list[dict[str, Any]] = []
    for c in cards:
        slug = c["slug"]
        p_words = sorted(prompt_stats.get(slug, []))
        p_cnt = len(p_words)
        r_cnt = int(recipe_counts.get(slug, 0))
        wf_cnt = int(wf_counts.get(slug, 0))
        w_med_raw = _percentile([float(x) for x in p_words], 0.50) if p_words else None
        w_med = round(w_med_raw, 1) if w_med_raw is not None else None

        if wf_cnt > 0 and r_cnt > 0:
            meta_tier = "workflow+recipe"
        elif r_cnt > 0:
            meta_tier = "recipe_only"
        elif p_cnt > 0:
            meta_tier = "prompt_only"
        else:
            meta_tier = "no_meta"

        top_model = recipe_models[slug].most_common(1)[0][0] if recipe_models[slug] else None
        fam = _model_family(top_model)
        grp = _card_group(slug)
        al_info = card_alignment_status.get(slug, {})
        al_bucket = str(al_info.get("alignment_bucket") or "single_tw")

        status = (
            "rejected_blur"
            if al_bucket == "prefix_anomaly"
            else ("committed" if meta_tier == "workflow+recipe" else "review")
        )
        rep_path = rep_paths.get(slug) if link_mode != "none" else None
        if rep_path and link_mode == "relative" and html_out is not None:
            rep_path = _rebase_rep_path(rep_path, html_out, corpus_root)

        note_bits = [
            f"trigger={c['primary_trigger'] or '—'}",
            f"stills={c['author_still_count']}",
            f"wf_imgs={wf_cnt}",
            f"model={top_model or 'none'}",
        ]
        if al_info.get("missing_helper_words"):
            note_bits.append("missing_helpers=" + ", ".join(al_info["missing_helper_words"]))
        elif al_info.get("missing_secondary_words"):
            note_bits.append("missing_tw=" + ", ".join(al_info["missing_secondary_words"]))

        item: dict[str, Any] = {
            "id": slug,
            "label": str(c["name"]),
            "metadata_tier": meta_tier,
            "metadata_tier_order": tier_order[meta_tier],
            "card_group": grp,
            "card_group_order": group_order[grp],
            "model_family": fam,
            "alignment_bucket": al_bucket,
            "alignment_bucket_order": align_order.get(al_bucket, 9),
            "prompts": p_cnt,
            "recipes": r_cnt,
            "w_med": w_med,
            "status": status,
            "note": " · ".join(note_bits),
            "prompt_text": f"card={slug} | trigger={c['primary_trigger'] or '—'} | model={top_model or 'none'} | workflows={wf_cnt}",
        }
        if rep_path:
            item["path"] = rep_path
            item["thumb"] = rep_path
        items.append(item)

    if not items:
        items.append(
            {
                "id": "__empty__",
                "label": "No cards in corpus",
                "metadata_tier": "no_meta",
                "metadata_tier_order": 3,
                "card_group": "A-F",
                "card_group_order": 0,
                "model_family": "no-recipe",
                "alignment_bucket": "single_tw",
                "alignment_bucket_order": 3,
                "prompts": 0,
                "recipes": 0,
                "w_med": 0,
                "status": "review",
                "note": "Empty corpus database.",
                "prompt_text": "(empty corpus)",
            }
        )

    cov = report["coverage"]
    return {
        "title": f"RLY Author Corpus Macro Dashboard ({cov['cards']} cards, {cov['images']} images)",
        "refs": [],
        "axes": [
            {"id": "metadata_tier", "label": "Metadata Tier", "order_key": "metadata_tier_order"},
            {"id": "card_group", "label": "Card Group", "order_key": "card_group_order"},
            {"id": "model_family", "label": "Model Family"},
            {"id": "alignment_bucket", "label": "Alignment", "order_key": "alignment_bucket_order"},
        ],
        "items": items,
        "metrics": [
            {"id": "prompts", "label": "prompts", "higher_is_better": True},
            {"id": "recipes", "label": "recipes", "higher_is_better": True},
            {"id": "w_med", "label": "w_med", "higher_is_better": True},
        ],
        "filters": ["metadata_tier", "model_family", "alignment_bucket"],
        "default_y": "metadata_tier",
        "default_x": "card_group",
    }


def build_macro_report(
    *,
    db_path: Path = DEFAULT_DB_PATH,
    workflow_path: Path = DEFAULT_WORKFLOW_PATH,
    prompt_alignments_path: Path | None = None,
    link_mode: str = "relative",
    html_out: Path | None = None,
    corpus_root: Path | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Compute the macro report dict and companion dashboard payload read-only."""
    if prompt_alignments_path is None:
        prompt_alignments_path = default_alignments_path()
    conn = open_corpus_readonly(db_path)
    try:
        coverage = compute_coverage(conn)
        checkpoints = compute_checkpoints(conn)
        sampling = compute_sampling(conn)
        loras = compute_loras(conn)
        workflow_diff = compute_workflow_diff(conn, workflow_path)
        prompt_anatomy, card_alignment_status = compute_prompt_anatomy_and_alignment(
            conn, prompt_alignments_path
        )
        report = {
            "schema_version": REPORT_SCHEMA_VERSION,
            "db_path": str(Path(db_path)),
            "workflow_path": str(Path(workflow_path)),
            "prompt_alignments_path": str(Path(prompt_alignments_path)),
            "coverage": coverage,
            "checkpoints": checkpoints,
            "sampling": sampling,
            "loras": loras,
            "workflow_diff": workflow_diff,
            "prompt_anatomy": prompt_anatomy,
        }
        dashboard_payload = build_dashboard_payload(
            conn,
            report,
            card_alignment_status,
            link_mode=link_mode,
            html_out=html_out,
            corpus_root=corpus_root,
        )
    finally:
        conn.close()

    # Validate strict finite JSON serialization eagerly.
    _ensure_strict_finite_json(report)
    return report, dashboard_payload


def _md_cell(value: Any) -> str:
    if value is None:
        return "—"
    return str(value).replace("|", "\\|").replace("\n", " ")


def _md_pct(rate: float) -> str:
    return f"{rate * 100.0:.1f}%"


def _md_dist_table(rows: list[dict[str, Any]], label: str, limit: int = 12) -> list[str]:
    if not rows:
        return ["_(none)_"]
    lines = [f"| {label} | Count |", "| --- | ---: |"]
    for row in rows[:limit]:
        lines.append(f"| `{_md_cell(row['value'])}` | {row['count']} |")
    return lines


def _md_num_summary(summary: dict[str, Any] | None) -> str:
    if not summary:
        return "— (no values)"
    return (
        f"n={summary['count']}, min={summary['min']}, p10={summary['p10']}, "
        f"p25={summary['p25']}, median={summary['median']}, mean={summary['mean']}, "
        f"p75={summary['p75']}, p90={summary['p90']}, max={summary['max']}"
    )


def render_markdown_report(report: dict[str, Any]) -> str:
    cov = report["coverage"]
    ckpt = report["checkpoints"]
    samp = report["sampling"]
    loras = report["loras"]
    wdiff = report["workflow_diff"]
    pa = report["prompt_anatomy"]
    join = pa["prompt_alignments_join"]

    lines: list[str] = [
        "# RLY Author Corpus Macro Pipeline Report",
        "",
        f"- **Schema:** `{report['schema_version']}`",
        f"- **DB (read-only `?mode=ro`):** `{report['db_path']}`",
        f"- **Studio Baseline Workflow:** `{report['workflow_path']}`",
        f"- **Prompt Alignments (read-only):** `{report['prompt_alignments_path']}`",
        "",
        "## Coverage & Recovery",
        "",
        "| Metric | Value |",
        "| --- | ---: |",
        f"| Cards | {cov['cards']} |",
        f"| Images (total rows) | {cov['images']} |",
        f"| Author stills sum (`card.author_still_count`) | {cov['author_still_count_sum']} |",
        f"| Author MP4 sum (`card.author_mp4_count`) | {cov['author_mp4_count_sum']} |",
        f"| Civitai images sum (`card.civitai_image_count`) | {cov['civitai_image_count_sum']} |",
        f"| Disguised PNGs (`.jpg` with PNG magic) | {cov['is_disguised_png']} ({_md_pct(cov['disguised_png_rate_of_local_stills'])} of local stills) |",
        f"| `ftyp` videos | {cov['is_ftyp_video']} |",
        f"| Prompts (total / canonical) | {cov['prompts']['total']} / {cov['prompts']['canonical']} |",
        f"| Recipes (total / canonical) | {cov['recipes']['total']} / {cov['recipes']['canonical']} |",
        f"| Multi-`trainedWords` cards | {cov['multi_trained_words_cards']} |",
        f"| Prefix anomaly cards | {cov['prefix_anomaly_cards']} |",
        f"| Laplacian sharpness | {_md_cell(_md_num_summary(cov['laplacian_sharpness']))} |",
        "",
        "### Images by `source_kind`",
        "",
    ]
    if cov["by_source_kind"]:
        lines += ["| `source_kind` | Count |", "| --- | ---: |"]
        for row in cov["by_source_kind"]:
            lines.append(f"| `{row['source_kind']}` | {row['count']} |")
    else:
        lines.append("_(none)_")

    lines += ["", "### Images by `match_status`", ""]
    if cov["by_match_status"]:
        lines += ["| `match_status` | Count |", "| --- | ---: |"]
        for row in cov["by_match_status"]:
            lines.append(f"| `{row['match_status']}` | {row['count']} |")
    else:
        lines.append("_(none)_")

    lines += ["", "### Prompts by `prompt_source`", ""]
    if cov["prompts"]["by_source"]:
        lines += ["| `prompt_source` | Total | Canonical |", "| --- | ---: | ---: |"]
        for row in cov["prompts"]["by_source"]:
            lines.append(
                f"| `{row['prompt_source']}` | {row['count']} | {row['canonical_count']} |"
            )
    else:
        lines.append("_(none)_")

    lines += ["", "### Recipes by `recipe_source`", ""]
    if cov["recipes"]["by_source"]:
        lines += ["| `recipe_source` | Total | Canonical |", "| --- | ---: | ---: |"]
        for row in cov["recipes"]["by_source"]:
            lines.append(
                f"| `{row['recipe_source']}` | {row['count']} | {row['canonical_count']} |"
            )
    else:
        lines.append("_(none)_")

    lines += [
        "",
        "## Checkpoints & Quantization",
        "",
        f"Canonical recipe rows inspected: **{ckpt['canonical_recipe_rows']}**",
        "",
        "### Normalized `model_name`",
        "",
        *_md_dist_table(ckpt["model_name"], "Model"),
        "",
        "### `weight_dtype`",
        "",
        *_md_dist_table(ckpt["weight_dtype"], "Dtype"),
        "",
        "### `vae_name`",
        "",
        *_md_dist_table(ckpt["vae_name"], "VAE"),
        "",
        "### `clip_name`",
        "",
        *_md_dist_table(ckpt["clip_name"], "CLIP"),
        "",
        "## Sampling Recipe & Resolutions",
        "",
        f"- **Steps:** {_md_num_summary(samp['steps']['summary'])}",
        f"- **CFG scale:** {_md_num_summary(samp['cfg_scale']['summary'])}",
        f"- **Denoise:** {_md_num_summary(samp['denoise']['summary'])}",
        f"- **Model shift:** {_md_num_summary(samp['model_shift']['summary'])}",
        "",
        "### Sampler Distribution",
        "",
        *_md_dist_table(samp["sampler"], "Sampler"),
        "",
        "### Scheduler Distribution",
        "",
        *_md_dist_table(samp["scheduler"], "Scheduler"),
        "",
        "### Top Resolutions",
        "",
    ]
    if samp["top_resolutions"]:
        lines += ["| Resolution | Count |", "| --- | ---: |"]
        for row in samp["top_resolutions"][:15]:
            lines.append(f"| `{row['resolution']}` | {row['count']} |")
    else:
        lines.append("_(none)_")

    lines += ["", "### Aspect Ratio Buckets", ""]
    if samp["aspect_buckets"]:
        lines += ["| Aspect Bucket | Count |", "| --- | ---: |"]
        for row in samp["aspect_buckets"]:
            lines.append(f"| `{row['aspect']}` | {row['count']} |")
    else:
        lines.append("_(none)_")

    lines += [
        "",
        "## LoRA Usage",
        "",
        f"- **Total `lora_usage` rows:** {loras['total_rows']}",
        f"- **Main strength:** {_md_num_summary(loras['main_strength']['summary'])}",
        "",
        "### Top Secondary LoRAs",
        "",
    ]
    if loras["top_secondary"]:
        lines += ["| LoRA | Uses | Cards | Strength |", "| --- | ---: | ---: | --- |"]
        for row in loras["top_secondary"][:15]:
            lines.append(
                f"| `{_md_cell(row['name_or_file'])}` | {row['count']} | {row['card_count']} | {_md_cell(_md_num_summary(row['strength_summary']))} |"
            )
    else:
        lines.append("_(none)_")

    lines += ["", "### Top Civitai Resources", ""]
    if loras["top_civitai_resources"]:
        lines += ["| Version ID | Name | Type | Uses | Cards | Strength |", "| --- | --- | --- | ---: | ---: | --- |"]
        for row in loras["top_civitai_resources"][:15]:
            lines.append(
                f"| `{_md_cell(row['civitai_version_id'])}` | `{_md_cell(row['name_or_file'])}` | `{_md_cell(row['resource_type'])}` | {row['count']} | {row['card_count']} | {_md_cell(_md_num_summary(row['strength_summary']))} |"
            )
    else:
        lines.append("_(none)_")

    lines += [
        "",
        "## Workflow Graph Diff vs Studio Baseline",
        "",
        f"- **Studio graph:** `{wdiff['studio_graph_source']}` ({wdiff['studio_node_count']} nodes; layout `pos`/`size`/node IDs ignored)",
        f"- **Author embedded graphs:** {wdiff['author_graph_image_count']} images across {wdiff['author_card_count']} cards",
        "",
        "### Parameter Deltas",
        "",
        "| Parameter | Studio | Author WF Primary (Median) | Author Recipe Primary (Median) | Differs |",
        "| --- | --- | --- | --- | --- |",
    ]
    for row in wdiff["parameter_deltas"]:
        wf_cell = (
            f"`{_md_cell(row['author_workflow_primary'])}`"
            if row["author_workflow_primary"] is not None
            else "—"
        )
        if row["author_workflow_median"] is not None:
            wf_cell += f" (med `{row['author_workflow_median']}`)"
        rec_cell = (
            f"`{_md_cell(row['author_recipe_primary'])}`"
            if row["author_recipe_primary"] is not None
            else "—"
        )
        if row["author_recipe_median"] is not None:
            rec_cell += f" (med `{row['author_recipe_median']}`)"
        diff_label = "—" if row["differs"] is None else ("YES" if row["differs"] else "no")
        lines.append(
            f"| `{row['parameter']}` | `{_md_cell(row['studio_value'])}` | {wf_cell} | {rec_cell} | {diff_label} |"
        )

    lines += ["", "### Author-Only Node Types", ""]
    if wdiff["author_only_node_types"]:
        lines += ["| Node Type | Graphs | Occurrences | Sources |", "| --- | ---: | ---: | --- |"]
        for row in wdiff["author_only_node_types"][:25]:
            lines.append(
                f"| `{_md_cell(row['node_type'])}` | {row['graph_count']} | {row['node_occurrences']} | {', '.join(row['graph_sources'])} |"
            )
    else:
        lines.append("_(none)_")

    lines += ["", "### Studio-Only Node Types", ""]
    if wdiff["studio_only_node_types"]:
        lines += ["| Node Type | Studio Count |", "| --- | ---: |"]
        for row in wdiff["studio_only_node_types"]:
            lines.append(f"| `{_md_cell(row['node_type'])}` | {row['studio_count']} |")
    else:
        lines.append("_(none)_")

    lines += ["", "### Shared Node Types", ""]
    if wdiff["shared_node_types"]:
        lines += ["| Node Type | Studio Count | Author Graphs | Author Occurrences |", "| --- | ---: | ---: | ---: |"]
        for row in wdiff["shared_node_types"]:
            lines.append(
                f"| `{_md_cell(row['node_type'])}` | {row['studio_count']} | {row['author_graph_count']} | {row['author_node_occurrences']} |"
            )
    else:
        lines.append("_(none)_")

    lines += [
        "",
        "## Prompt Anatomy & `trainedWords` Alignment",
        "",
        f"- **Canonical prompts:** {pa['canonical_prompt_count']}",
        f"- **Word count:** {_md_num_summary(pa['word_count'])}",
        f"- **Hex color rate:** {pa['hex_color_count']} ({_md_pct(pa['hex_color_rate'])})",
        f"- **Headroom term rate:** {pa['headroom_count']} ({_md_pct(pa['headroom_rate'])})",
        f"- **Primary trigger present:** {pa['primary_trigger_count']} ({_md_pct(pa['primary_trigger_rate'])})",
        f"- **All secondary present (multi-`trainedWords` prompts):** {pa['multi_tw_prompt_all_secondary_count']} / {pa['multi_tw_prompt_count']} ({_md_pct(pa['multi_tw_prompt_all_secondary_rate'])})",
        "",
        "### Artifact Flag Rates",
        "",
    ]
    if pa["artifact_rates"]:
        lines += ["| Flag | Count | Rate |", "| --- | ---: | ---: |"]
        for row in pa["artifact_rates"]:
            lines.append(f"| `{_md_cell(row['flag'])}` | {row['count']} | {_md_pct(row['rate'])} |")
    else:
        lines.append("_(none)_")

    lines += [
        "",
        "### Read-Only `prompt_alignments.json` Join",
        "",
        f"- **Alignment cards:** {join['alignment_characters_total']}",
        f"- **Multi-`trainedWords` cards:** {join['multi_trained_words_cards']}",
        f"- **All secondary/helper words present in `first_run_prompt`:** {join['multi_tw_all_present_in_first_run']}",
        f"- **Omitted in `first_run_prompt`:** {join['multi_tw_omitted_in_first_run']}",
        f"- **Unmatched in `prompt_alignments.json`:** {join['multi_tw_unmatched_in_alignments']}",
        f"- **`helper_words` present / omitted cards:** {join['helper_words_present_cards']} / {join['helper_words_omitted_cards']}",
        f"- **Prefix anomalies:** {join['prefix_anomaly_count']}",
        f"- **Filename trigger drift:** {join['filename_trigger_drift_count']} (missing trigger on {join['filename_trigger_missing_count']} card(s))",
        "",
    ]
    if join["prefix_anomalies"]:
        lines += ["#### Prefix Anomalies", ""]
        for row in join["prefix_anomalies"]:
            lines.append(
                f"- `{row['slug']}`: primary=`{row['primary_trigger']}`, filename=`{row['filename_trigger']}`, alignment=`{row['alignment_trigger']}`"
            )
        lines.append("")

    if join["filename_trigger_drift"]:
        lines += ["#### Filename Trigger Drift", ""]
        for row in join["filename_trigger_drift"][:20]:
            lines.append(
                f"- `{row['slug']}`: primary=`{row['primary_trigger']}` vs filename=`{row['filename_trigger']}`"
            )
        lines.append("")

    if join["omitted_details"]:
        lines += [
            "#### Multi-`trainedWords` Omitted from `first_run_prompt`",
            "",
            "| Slug | Missing Secondary `trainedWords` | Missing `helper_words` |",
            "| --- | --- | --- |",
        ]
        for row in join["omitted_details"][:40]:
            sec = ", ".join(row["missing_secondary_words"]) or "—"
            hlp = ", ".join(row["missing_helper_words"]) or "—"
            lines.append(f"| `{row['slug']}` | {_md_cell(sec)} | {_md_cell(hlp)} |")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH)
    parser.add_argument("--workflow", type=Path, default=DEFAULT_WORKFLOW_PATH)
    parser.add_argument("--prompt-alignments", type=Path, default=None)
    parser.add_argument("--report-out", type=Path, default=None)
    parser.add_argument("--html-out", type=Path, default=None)
    parser.add_argument("--json-out", type=Path, default=None)
    parser.add_argument("--link-mode", choices=LINK_MODES, default="relative")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        alignments = (
            args.prompt_alignments
            if args.prompt_alignments is not None
            else default_alignments_path()
        )
        report, dashboard_payload = build_macro_report(
            db_path=args.db,
            workflow_path=args.workflow,
            prompt_alignments_path=alignments,
            link_mode=args.link_mode,
            html_out=args.html_out,
        )
        json_text = _ensure_strict_finite_json(report) + "\n"
        wrote_any = False
        if args.json_out is not None:
            atomic_write_text(args.json_out, json_text)
            sys.stdout.write(f"WROTE {args.json_out}\n")
            wrote_any = True
        if args.report_out is not None:
            md_text = render_markdown_report(report)
            atomic_write_text(args.report_out, md_text)
            sys.stdout.write(f"WROTE {args.report_out}\n")
            wrote_any = True
        if args.html_out is not None:
            write_matrix_html(
                dashboard_payload,
                args.html_out,
                link_mode=args.link_mode,
            )
            sys.stdout.write(f"WROTE {args.html_out}\n")
            wrote_any = True
        if not wrote_any:
            sys.stdout.write(json_text)
    except (FileNotFoundError, sqlite3.Error, ValueError, json.JSONDecodeError, RecursionError) as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
