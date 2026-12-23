#!/usr/bin/env python3
"""Schema-driven, iPad-first XY matrix HTML builder (ADR 0043 Q4).

Accepts a generic JSON payload::

    {"title": ..., "refs": [...], "axes": [...], "items": [...]}

and also adapts Phoenix-style nested dicts
(``{ckpt_id: {arm_id: {path, thumb, cos_auth, ...}}}``).

The page is self-contained: switchable X/Y axes, Swap X↔Y, tap a header to
zoom, multi-select compare, metric highlight, S/M/L density, filter chips,
and a lightbox with previous/next plus Open Full PNG.

``--link-mode {file,relative,none}`` controls full-resolution hrefs.
Pure stdlib. HTML is written atomically.

Usage:
    python scripts/rly_xy_matrix.py --input matrix.json --output index.html \\
        --link-mode relative
    python scripts/rly_xy_matrix.py --lab-eval-jsonl lab_eval.jsonl \\
        --stills-manifest stills_manifest.json --output index.html
"""

from __future__ import annotations

import argparse
import html
import json
import math
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any
from urllib.parse import quote

LINK_MODES = ("file", "relative", "none")
SCHEMA_KEYS = ("title", "refs", "axes", "items")
PLACEHOLDER_RE = re.compile(r"__TITLE__|__DATA_JSON__")
JS_UNSAFE_RE = re.compile(r"</|<!--|\u2028|\u2029")
JS_REPLACEMENTS = {
    "</": "<\\/",
    "<!--": "<\\!--",
    "\u2028": "\\u2028",
    "\u2029": "\\u2029",
}
SKIP_ITEM_KEYS = frozenset({"path", "thumb", "href", "id"})
ALLOWED_URL_SCHEMES = frozenset({"http", "https", "file"})
BLOCKED_URL_SCHEMES = frozenset({"javascript", "data", "vbscript"})
CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")
URL_SCHEME_RE = re.compile(r"^([A-Za-z][A-Za-z0-9+.-]*):")
WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:[\\/]")
LAB_EVAL_KEYS = frozenset(
    {
        "schema",
        "slug",
        "still_path",
        "sha256",
        "lap1024",
        "spec_clip_pct",
        "noise_proxy",
        "max_edge",
        "spec_threshold",
        "cos_auth",
        "cos_auth_max",
        "cos_base",
        "mae_base",
    }
)
LAB_METRICS = (
    ("cos_auth", "ArcFace cos_auth", True),
    ("lap1024", "Laplacian @1024", True),
    ("spec_clip_pct", "Specular clip %", False),
)
LAB_OPTIONAL_AXES = (("prompt_arm", "Prompt arm"), ("host", "Host"))
LAB_UNSPECIFIED = "unspecified"
SHA256_RE = re.compile(r"[0-9a-f]{64}")
MAX_SEED = 2**64 - 1


class MatrixSchemaError(ValueError):
    """Raised when a matrix payload cannot be rendered."""


def js_embed(obj: Any) -> str:
    """JSON-encode ``obj`` for embedding inside a ``<script>`` tag."""
    dumped = json.dumps(obj, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
    return JS_UNSAFE_RE.sub(lambda match: JS_REPLACEMENTS[match.group(0)], dumped)


def _walk_finite(value: Any, trail: str) -> None:
    if isinstance(value, float):
        if not math.isfinite(value):
            raise MatrixSchemaError(f"non-finite number at {trail}")
        return
    if isinstance(value, dict):
        for key, item in value.items():
            _walk_finite(item, f"{trail}.{key}")
        return
    if isinstance(value, list):
        for index, item in enumerate(value):
            _walk_finite(item, f"{trail}[{index}]")


def is_schema_payload(payload: Any) -> bool:
    return isinstance(payload, dict) and all(key in payload for key in SCHEMA_KEYS)


def is_phoenix_matrix(payload: Any) -> bool:
    if not isinstance(payload, dict) or not payload:
        return False
    if is_schema_payload(payload):
        return False
    for outer_key, inner in payload.items():
        if not isinstance(outer_key, str) or not isinstance(inner, dict) or not inner:
            return False
        for cell_key, record in inner.items():
            if not isinstance(cell_key, str) or not isinstance(record, dict):
                return False
    return True


def adapt_phoenix_matrix(
    matrix: dict[str, Any],
    *,
    title: str = "XY Matrix",
    refs: list[dict[str, Any]] | None = None,
    y_axis: str = "ckpt",
    x_axis: str = "arm",
) -> dict[str, Any]:
    """Convert a Phoenix-style nested dict into the generic schema."""
    if not is_phoenix_matrix(matrix):
        raise MatrixSchemaError("payload is not a phoenix-style nested matrix")
    items: list[dict[str, Any]] = []
    y_order = 0
    x_seen: dict[str, int] = {}
    metric_ids: list[str] = []
    for y_id, columns in matrix.items():
        x_order_local = 0
        for x_id, record in columns.items():
            if x_id not in x_seen:
                x_seen[x_id] = len(x_seen)
            item: dict[str, Any] = {
                "id": f"{y_id}__{x_id}",
                y_axis: y_id,
                x_axis: x_id,
                f"{y_axis}_order": y_order,
                f"{x_axis}_order": x_seen[x_id],
                "label": f"{y_id} · {x_id}",
                "path": record.get("path"),
                "thumb": record.get("thumb"),
            }
            for key, value in record.items():
                if key in {"path", "thumb"}:
                    continue
                item[key] = value
                if (
                    key not in metric_ids
                    and isinstance(value, (int, float))
                    and not isinstance(value, bool)
                ):
                    metric_ids.append(key)
            items.append(item)
            x_order_local += 1
        y_order += 1
    metrics = [_metric_spec(metric_id) for metric_id in metric_ids]
    return {
        "title": title,
        "refs": list(refs or []),
        "axes": [
            {"id": y_axis, "label": y_axis, "order_key": f"{y_axis}_order"},
            {"id": x_axis, "label": x_axis, "order_key": f"{x_axis}_order"},
        ],
        "items": items,
        "metrics": metrics,
        "filters": [y_axis, x_axis],
        "default_y": y_axis,
        "default_x": x_axis,
    }


def _metric_spec(metric_id: str) -> dict[str, Any]:
    lower_better = metric_id in {"cos_base", "mae_base", "asym", "elapsed_s"}
    return {
        "id": metric_id,
        "label": metric_id,
        "higher_is_better": not lower_better,
    }


def _validate_metrics(metrics: list[Any]) -> None:
    """Require every metric to be a dict with a unique non-empty string ``id``.

    Tile rendering looks up ``item[metric.id]``. A legacy ``{key, label}``
    object without ``id`` would make every tile value render as ``—``.
    """
    seen_ids: set[str] = set()
    for index, metric in enumerate(metrics):
        if not isinstance(metric, dict):
            raise MatrixSchemaError(
                f"metrics[{index}] must be an object with a non-empty string id; "
                "metrics require id so tile values don't silently render as —"
            )
        metric_id = metric.get("id")
        if not isinstance(metric_id, str) or not metric_id.strip():
            raise MatrixSchemaError(
                f"metrics[{index}] is missing a non-empty string id "
                f"(got {metric_id!r}); metrics require id so tile values "
                "don't silently render as —"
            )
        if metric_id != metric_id.strip():
            raise MatrixSchemaError(
                f"metrics[{index}] id must not have leading or trailing "
                f"whitespace (got {metric_id!r})"
            )
        if metric_id in seen_ids:
            raise MatrixSchemaError(f"duplicate metric id {metric_id!r}")
        seen_ids.add(metric_id)


def validate_payload(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise MatrixSchemaError("payload must be a JSON object")
    if not payload:
        raise MatrixSchemaError("payload must not be empty")
    _walk_finite(payload, "$")
    if is_phoenix_matrix(payload):
        payload = adapt_phoenix_matrix(payload)
    missing = [key for key in SCHEMA_KEYS if key not in payload]
    if missing:
        raise MatrixSchemaError("payload missing keys: " + ", ".join(missing))
    title = payload.get("title")
    if not isinstance(title, str) or not title.strip():
        raise MatrixSchemaError("title must be a non-empty string")
    refs = payload.get("refs")
    axes = payload.get("axes")
    items = payload.get("items")
    if not isinstance(refs, list):
        raise MatrixSchemaError("refs must be a list")
    if not isinstance(axes, list) or not axes:
        raise MatrixSchemaError("axes must be a non-empty list")
    if not isinstance(items, list) or not items:
        raise MatrixSchemaError("items must be a non-empty list")
    axis_ids: list[str] = []
    for index, axis in enumerate(axes):
        if not isinstance(axis, dict) or not axis.get("id"):
            raise MatrixSchemaError(f"axes[{index}] must be an object with id")
        axis_id = axis.get("id")
        if not isinstance(axis_id, str) or not axis_id.strip():
            raise MatrixSchemaError(f"axes[{index}].id must be a non-empty string")
        if "label" in axis and axis["label"] is not None and not isinstance(axis["label"], str):
            raise MatrixSchemaError(f"axes[{index}].label must be a string")
        axis_ids.append(axis_id)
    seen_ids: set[str] = set()
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            raise MatrixSchemaError(f"items[{index}] must be an object")
        item_id = item.get("id")
        if not item_id:
            raise MatrixSchemaError(f"items[{index}] is missing id")
        if str(item_id) in seen_ids:
            raise MatrixSchemaError(f"duplicate item id {item_id!r}")
        seen_ids.add(str(item_id))
        for axis_id in axis_ids:
            if axis_id not in item:
                raise MatrixSchemaError(f"items[{index}] missing axis {axis_id!r}")
            if not isinstance(item[axis_id], str):
                raise MatrixSchemaError(
                    f"items[{index}] axis {axis_id!r} must be a string"
                )
    metrics = payload.get("metrics")
    if metrics is None:
        inferred: list[str] = []
        for item in items:
            for key, value in item.items():
                if key in SKIP_ITEM_KEYS or key in axis_ids or key.endswith("_order"):
                    continue
                if key not in inferred and isinstance(value, (int, float)) and not isinstance(value, bool):
                    inferred.append(key)
        payload = dict(payload)
        payload["metrics"] = [_metric_spec(metric_id) for metric_id in inferred]
        metrics = payload["metrics"]
    elif not isinstance(metrics, list):
        raise MatrixSchemaError("metrics must be a list")
    _validate_metrics(metrics)
    filters = payload.get("filters")
    if filters is None:
        payload = dict(payload)
        payload["filters"] = list(axis_ids)
    elif not isinstance(filters, list):
        raise MatrixSchemaError("filters must be a list")
    payload = dict(payload)
    payload.setdefault("default_y", axis_ids[0])
    payload.setdefault("default_x", axis_ids[1] if len(axis_ids) > 1 else axis_ids[0])
    return payload


def normalize_payload(payload: Any, *, title: str | None = None) -> dict[str, Any]:
    if is_phoenix_matrix(payload):
        adapted = adapt_phoenix_matrix(payload, title=title or "XY Matrix")
        return validate_payload(adapted)
    validated = validate_payload(payload)
    if title:
        validated = dict(validated)
        validated["title"] = title
    return validated


def _lab_readiness() -> Any:
    """Import the ``rly.lab_eval.v1`` producer lazily (stdlib-only at import).

    Its parsing and join-key helpers are reused so this reader cannot drift
    from the writer.
    """
    try:
        import rly_lab_readiness
    except ImportError:  # imported from outside scripts/
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import rly_lab_readiness
    return rly_lab_readiness


def _lab_identity(
    lab: Any, row: dict[str, Any], label: str, blocked: set[str]
) -> tuple[str, str]:
    """Return ``(normalized slug, normalized still path)`` for one row."""
    slug = lab._norm_eval_slug(lab._required_text(row, "slug", label))
    if not lab._is_safe_slug(slug):
        raise MatrixSchemaError(f"{label}.slug is not a safe slug: {row['slug']!r}")
    if slug in blocked:
        raise MatrixSchemaError(f"{label}.slug is excluded or archived under-21: {slug}")
    still_path = lab._required_text(row, "still_path", label)
    key = lab._norm_eval_path(still_path)
    if key.startswith("//") or still_path.strip().replace("\\", "/").startswith("//"):
        raise MatrixSchemaError(f"{label}.still_path must not be a UNC/network path")
    return slug, key


def _check_lab_eval_row(lab: Any, row: Any, label: str) -> None:
    """Enforce the exact 13-key ``rly.lab_eval.v1`` contract on one row."""
    if not isinstance(row, dict):
        raise MatrixSchemaError(f"{label} must be a JSON object")
    if row.get("schema") != lab.LAB_EVAL_SCHEMA:
        raise MatrixSchemaError(
            f"{label}.schema must be {lab.LAB_EVAL_SCHEMA!r} (got {row.get('schema')!r})"
        )
    if row.keys() != LAB_EVAL_KEYS:
        raise MatrixSchemaError(
            f"{label} keys do not match {lab.LAB_EVAL_SCHEMA}: "
            f"missing {sorted(LAB_EVAL_KEYS - row.keys())}, "
            f"unexpected {sorted(row.keys() - LAB_EVAL_KEYS)}"
        )
    if not isinstance(row["sha256"], str) or not SHA256_RE.fullmatch(row["sha256"]):
        raise MatrixSchemaError(f"{label}.sha256 must be 64 lowercase hex characters")
    for field, expected in (("max_edge", 1024), ("spec_threshold", 250)):
        if type(row[field]) is not int or row[field] != expected:
            raise MatrixSchemaError(f"{label}.{field} must be {expected}")
    # float max, not inf: a huge JSON integer would become Infinity in the browser.
    ceiling = sys.float_info.max
    for field, high in (("lap1024", ceiling), ("spec_clip_pct", 100), ("noise_proxy", ceiling)):
        lab._bounded_number(row[field], f"{label}.{field}", 0, high)
    for field, (low, high) in lab.IDENTITY_FIELD_RANGES.items():
        if row[field] is not None:
            lab._bounded_number(row[field], f"{label}.{field}", low, high)


def _load_lab_eval_rows(
    lab: Any, path: Path, blocked: set[str]
) -> dict[str, tuple[str, dict[str, Any]]]:
    """Index strict ``rly.lab_eval.v1`` rows by normalized still path."""
    limit = lab.MAX_JSON_FIELD_BYTES
    with path.open("rb") as handle:
        raw = handle.read(limit + 1)
    if len(raw) > limit:
        raise MatrixSchemaError(f"lab eval JSONL exceeds {limit} bytes: {path}")
    lines = raw.decode("utf-8-sig").split("\n")
    if not lines[-1].strip():
        lines.pop()
    if not lines:
        raise MatrixSchemaError(f"lab eval JSONL has no rows: {path}")
    rows: dict[str, tuple[str, dict[str, Any]]] = {}
    for number, line in enumerate(lines, start=1):
        label = f"lab eval line {number}"
        try:
            row = json.loads(
                line,
                parse_constant=lab._reject_json_constant,
                parse_float=lab._finite_json_float,
                object_pairs_hook=lab._reject_duplicate_keys,
            )
        except (ValueError, RecursionError) as exc:
            raise MatrixSchemaError(f"{label} is not strict JSON: {exc}") from exc
        _check_lab_eval_row(lab, row, label)
        slug, key = _lab_identity(lab, row, label, blocked)
        if key in rows:
            raise MatrixSchemaError(f"{label}.still_path is a duplicate: {row['still_path']}")
        rows[key] = (slug, row)
    return rows


def _load_lab_stills(
    lab: Any, path: Path, blocked: set[str]
) -> dict[str, tuple[str, dict[str, Any]]]:
    """Index stills-manifest rows by normalized still path."""
    stills = lab._load_strict_json_object(path, "stills manifest").get("stills")
    if not isinstance(stills, list) or not stills:
        raise MatrixSchemaError("stills manifest must have a non-empty 'stills' list")
    rows: dict[str, tuple[str, dict[str, Any]]] = {}
    for index, row in enumerate(stills):
        label = f"stills[{index}]"
        if not isinstance(row, dict):
            raise MatrixSchemaError(f"{label} must be an object")
        slug, key = _lab_identity(lab, row, label, blocked)
        if key in rows:
            raise MatrixSchemaError(f"{label}.still_path is a duplicate: {row['still_path']}")
        for field in ("res_arm", "sampler_arm"):
            lab._required_text(row, field, label)
        for field in ("prompt_arm", "host", "thumb"):
            if row.get(field) is not None:
                lab._required_text(row, field, label)
        seed = row.get("seed")
        if seed is not None and (type(seed) is not int or not 0 <= seed <= MAX_SEED):
            raise MatrixSchemaError(f"{label}.seed must be an integer in [0, {MAX_SEED}]")
        rows[key] = (slug, row)
    return rows


def _build_lab_payload(
    lab_eval_jsonl: Path, stills_manifest: Path, title: str
) -> dict[str, Any]:
    lab = _lab_readiness()
    archived = lab._archived_slugs(lab.REPO_ROOT)
    if archived is None:
        raise MatrixSchemaError("under-21 archive roster is missing or invalid")
    blocked = {lab._norm_eval_slug(slug) for slug in lab.EXCLUDED_SLUGS | archived}
    evals = _load_lab_eval_rows(lab, lab_eval_jsonl, blocked)
    stills = _load_lab_stills(lab, stills_manifest, blocked)
    for key, (_, row) in evals.items():
        if key not in stills:
            raise MatrixSchemaError(
                f"lab eval still is unmatched in the stills manifest: {row['still_path']}"
            )
    for key, (_, still) in stills.items():
        if key not in evals:
            raise MatrixSchemaError(
                f"stills manifest row is unmatched in the lab eval JSONL: {still['still_path']}"
            )

    optional = [
        (axis_id, label)
        for axis_id, label in LAB_OPTIONAL_AXES
        if any(still.get(axis_id) is not None for _, still in stills.values())
    ]
    axes = [("slug", "Slug"), ("arm", "Resolution × Sampler"), *optional]
    orders: dict[str, dict[str, int]] = {axis_id: {} for axis_id, _ in axes}
    items: list[dict[str, Any]] = []
    for index, (key, (slug, row)) in enumerate(evals.items()):
        still_slug, still = stills[key]
        if still_slug != slug:
            raise MatrixSchemaError(
                f"conflicting slug for {row['still_path']}: "
                f"lab eval {slug!r}, stills manifest {still_slug!r}"
            )
        values = {
            "slug": slug,
            "arm": f"{still['res_arm'].strip()} × {still['sampler_arm'].strip()}",
        }
        for axis_id, _ in optional:
            values[axis_id] = (still.get(axis_id) or LAB_UNSPECIFIED).strip()
        # No path in the id: link_mode="none" must not leak filesystem paths.
        item: dict[str, Any] = {"id": f"lab_{index:04d}", **values}
        for axis_id, value in values.items():
            item[f"{axis_id}_order"] = orders[axis_id].setdefault(value, len(orders[axis_id]))
        label_bits = list(values.values())
        if still.get("seed") is not None:
            item["seed"] = still["seed"]
            item["recipe"] = f"seed {still['seed']}"
            label_bits.append(item["recipe"])
        item["label"] = " · ".join(label_bits)
        item["path"] = row["still_path"]
        item["thumb"] = still.get("thumb") or row["still_path"]
        for metric_id, _, _ in LAB_METRICS:
            item[metric_id] = row[metric_id]
        items.append(item)

    return validate_payload(
        {
            "title": title,
            "refs": [],
            "axes": [
                {"id": axis_id, "label": label, "order_key": f"{axis_id}_order"}
                for axis_id, label in axes
            ],
            "items": items,
            "metrics": [
                {"id": metric_id, "label": label, "higher_is_better": higher}
                for metric_id, label, higher in LAB_METRICS
            ],
            "filters": [axis_id for axis_id, _ in axes],
            "default_y": "slug",
            "default_x": "arm",
        }
    )


def build_lab_xy_payload(
    lab_eval_jsonl: Path,
    stills_manifest: Path,
    *,
    title: str = "RLY Lab Evaluation Matrix",
) -> dict[str, Any]:
    """Join ``rly.lab_eval.v1`` rows with their stills manifest (ADR 0050).

    Rows join one-to-one on the normalized ``still_path``. An unscored still
    keeps ``cos_auth`` as ``None``. Any unreadable, malformed, duplicate,
    unmatched, or conflicting row raises :class:`MatrixSchemaError`.
    """
    try:
        return _build_lab_payload(Path(lab_eval_jsonl), Path(stills_manifest), title)
    except MatrixSchemaError:
        raise
    except (ValueError, OSError) as exc:
        raise MatrixSchemaError(str(exc)) from exc


def file_url(path: Path) -> str:
    resolved = Path(path).resolve()
    as_posix = resolved.as_posix()
    if os.name == "nt":
        return "file:///" + quote(as_posix, safe="/:")
    return "file://" + quote(as_posix, safe="/")


def relative_posix(path: Path, output_dir: Path) -> str:
    target = Path(path)
    base = Path(output_dir)
    if not target.is_absolute():
        return target.as_posix()
    try:
        rel = os.path.relpath(str(target.resolve()), str(base.resolve()))
    except ValueError:
        return target.as_posix()
    return Path(rel).as_posix()


def _normalize_media_text(value: Any) -> str | None:
    if value is None:
        return None
    text = CONTROL_CHARS_RE.sub("", str(value)).strip()
    return text or None


def _url_scheme(text: str) -> str | None:
    if WINDOWS_DRIVE_RE.match(text):
        return None
    match = URL_SCHEME_RE.match(text)
    if match is None:
        return None
    return match.group(1).lower()


def sanitize_media_ref(value: Any) -> str | None:
    """Return a safe href/thumb, or ``None`` when the value must be dropped.

    Allowed values are relative/absolute filesystem paths plus ``http:``,
    ``https:``, and ``file:`` URLs. ``javascript:``, ``data:``, ``vbscript:``,
    protocol-relative ``//...``, and any other scheme are rejected after
    stripping control characters and surrounding whitespace.
    """
    text = _normalize_media_text(value)
    if text is None:
        return None
    if text.startswith("//") or text.startswith("\\\\"):
        return None
    scheme = _url_scheme(text)
    if scheme is None:
        return text
    if scheme in BLOCKED_URL_SCHEMES or scheme not in ALLOWED_URL_SCHEMES:
        return None
    return text


def href_for(path_value: Any, *, link_mode: str, output_dir: Path) -> str | None:
    if link_mode not in LINK_MODES:
        raise ValueError(f"link_mode must be one of {LINK_MODES}")
    safe = sanitize_media_ref(path_value)
    if link_mode == "none" or safe is None:
        return None
    scheme = _url_scheme(safe)
    if scheme in ALLOWED_URL_SCHEMES:
        return safe
    raw = Path(safe)
    if link_mode == "file":
        target = raw if raw.is_absolute() else (Path(output_dir) / raw)
        produced = file_url(target)
    else:
        produced = relative_posix(raw if raw.is_absolute() else raw, Path(output_dir))
    return sanitize_media_ref(produced)


def thumb_for(path_value: Any, *, link_mode: str, output_dir: Path) -> str | None:
    """Sanitize a thumbnail and apply ``link_mode`` to filesystem paths.

    ``link_mode='none'`` still keeps a sanitized relative thumb so the viewer
    can show images, but unsafe schemes never pass under any mode.
    """
    if link_mode not in LINK_MODES:
        raise ValueError(f"link_mode must be one of {LINK_MODES}")
    safe = sanitize_media_ref(path_value)
    if safe is None:
        return None
    scheme = _url_scheme(safe)
    if scheme in ALLOWED_URL_SCHEMES:
        if link_mode == "none":
            return None
        return safe
    if link_mode == "none":
        if scheme is not None:
            return None
        if safe.startswith("/") or safe.startswith("\\"):
            return None
        if re.match(r"^[A-Za-z]:", safe):
            return None
        if ".." in re.split(r"[\\/]+", safe):
            return None
        return safe
    return href_for(safe, link_mode=link_mode, output_dir=output_dir)


def apply_link_mode(
    payload: dict[str, Any],
    *,
    link_mode: str,
    output_dir: Path,
) -> dict[str, Any]:
    prepared = json.loads(json.dumps(payload, allow_nan=False))
    for ref in prepared.get("refs") or []:
        if not isinstance(ref, dict):
            continue
        source = ref.get("path") or ref.get("href")
        ref["href"] = href_for(source, link_mode=link_mode, output_dir=output_dir)
        ref["thumb"] = thumb_for(ref.get("thumb"), link_mode=link_mode, output_dir=output_dir)
        safe_path = sanitize_media_ref(ref.get("path"))
        if link_mode == "none" or safe_path is None:
            ref.pop("path", None)
        else:
            ref["path"] = safe_path
        if sanitize_media_ref(ref.get("href")) is None:
            ref["href"] = None
    for item in prepared.get("items") or []:
        if not isinstance(item, dict):
            continue
        source = item.get("path") or item.get("href")
        item["href"] = href_for(source, link_mode=link_mode, output_dir=output_dir)
        item["thumb"] = thumb_for(item.get("thumb"), link_mode=link_mode, output_dir=output_dir)
        safe_path = sanitize_media_ref(item.get("path"))
        if link_mode == "none" or safe_path is None:
            item.pop("path", None)
        else:
            item["path"] = safe_path
        if sanitize_media_ref(item.get("href")) is None:
            item["href"] = None
    prepared["link_mode"] = link_mode
    return prepared


def substitute_placeholders(template: str, mapping: dict[str, str]) -> str:
    def replace(match: re.Match[str]) -> str:
        return mapping[match.group(0)]

    return PLACEHOLDER_RE.sub(replace, template)


def render_html(
    payload: Any,
    *,
    link_mode: str = "relative",
    output_dir: Path | str | None = None,
    title: str | None = None,
) -> str:
    normalized = normalize_payload(payload, title=title)
    html_dir = Path(output_dir) if output_dir is not None else Path(".")
    prepared = apply_link_mode(normalized, link_mode=link_mode, output_dir=html_dir)
    mapping = {
        "__TITLE__": html.escape(str(prepared["title"]), quote=True),
        "__DATA_JSON__": js_embed(prepared),
    }
    return substitute_placeholders(HTML_TEMPLATE, mapping)


def atomic_write_text(path: Path, text: str) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{target.name}.",
        suffix=".tmp",
        dir=str(target.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, target)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def write_matrix_html(
    payload: Any,
    output_html: Path | str,
    *,
    link_mode: str = "relative",
    title: str | None = None,
) -> Path:
    target = Path(output_html)
    page = render_html(
        payload,
        link_mode=link_mode,
        output_dir=target.parent,
        title=title,
    )
    atomic_write_text(target, page)
    return target


def load_json(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--input", default=None, type=Path)
    parser.add_argument(
        "--lab-eval-jsonl",
        default=None,
        type=Path,
        help="rly.lab_eval.v1 JSONL; replaces --input and needs --stills-manifest",
    )
    parser.add_argument("--stills-manifest", default=None, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--link-mode", choices=LINK_MODES, default="relative")
    parser.add_argument("--title", default=None)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    lab_mode = args.lab_eval_jsonl is not None
    if lab_mode != (args.stills_manifest is not None):
        parser.error("--lab-eval-jsonl and --stills-manifest must be used together")
    if lab_mode == (args.input is not None):
        parser.error("provide either --input or --lab-eval-jsonl with --stills-manifest")
    try:
        if lab_mode:
            payload = build_lab_xy_payload(args.lab_eval_jsonl, args.stills_manifest)
        else:
            payload = load_json(args.input)
        write_matrix_html(
            payload,
            args.output,
            link_mode=args.link_mode,
            title=args.title,
        )
    except MatrixSchemaError as exc:
        sys.stderr.write(f"{exc}\n")
        return 2
    sys.stdout.write(f"WROTE {args.output}\n")
    return 0


HTML_TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>__TITLE__</title>
<style>
  /* VS Code 1.151.0 workbench tokens from apps/rly-hitl/src/vscode-tokens.css */
  :root,
  body[data-theme="blue"] {
    color-scheme: dark;
    --font-ui: "Segoe WPC", "Segoe UI", system-ui, -apple-system, sans-serif;
    --font-mono: Consolas, "Cascadia Code", "SF Mono", monospace;
    --bg: #002451;
    --chrome: #001126;
    --sidebar: #001c40;
    --panel: #001c40;
    --panel2: #001733;
    --card: #001c40;
    --card-hdr: #001733a8;
    --border: #404f7d;
    --border-soft: #404f7d66;
    --text: #d6e4f5;
    --text-hi: #f4f8ff;
    --muted: #99b3d6;
    --accent: #bbdaff;
    --btn-bg: #0e639c;
    --btn-hover: #1177bb;
    --btn-fg: #ffffff;
    --ok: #d1f1a9;
    --ok-bg: #1e3a24;
    --warn: #ffe580;
    --warn-bg: #4a3d12;
    --bad: #ff9da4;
    --bad-bg: #5a2430;
    --blur-bg: rgba(255, 157, 164, 0.18);
    --blur-fg: #ffd5d8;
    --media-bg: #001126;
    --shadow-card: 0 2px 10px rgba(0, 6, 18, 0.28);
    --cell-w: 196px;
  }
  body[data-theme="purple"] {
    --bg: #1a1230;
    --chrome: #100a1c;
    --sidebar: #161028;
    --panel: #22183c;
    --panel2: #140e24;
    --card: #22183c;
    --card-hdr: #191130b8;
    --border: #5a4578;
    --border-soft: #5a457866;
    --text: #efe6ff;
    --text-hi: #f6f0ff;
    --muted: #c3b0e0;
    --accent: #d2b4ff;
    --btn-bg: #7a4dcc;
    --btn-hover: #8d63db;
    --btn-fg: #ffffff;
    --ok: #d1f1a9;
    --ok-bg: #1e3a24;
    --warn: #ffe580;
    --warn-bg: #4a3d12;
    --bad: #ff9ec8;
    --bad-bg: #5a2440;
    --blur-bg: rgba(255, 158, 200, 0.18);
    --blur-fg: #ffd6e8;
    --media-bg: #110b20;
    --shadow-card: 0 2px 10px rgba(8, 3, 18, 0.34);
  }
  body[data-theme="dark"] {
    --bg: #1f1f1f;
    --chrome: #181818;
    --sidebar: #181818;
    --panel: #202020;
    --panel2: #2b2b2b;
    --card: #252526;
    --card-hdr: #1e1e1fcc;
    --border: #3c3c3c;
    --border-soft: #2b2b2b;
    --text: #cccccc;
    --text-hi: #e5e5e5;
    --muted: #9d9d9d;
    --accent: #0078d4;
    --btn-bg: #0078d4;
    --btn-hover: #026ec1;
    --btn-fg: #ffffff;
    --ok: #89d185;
    --ok-bg: #1e3a24;
    --warn: #cca700;
    --warn-bg: #4d3d00;
    --bad: #f85149;
    --bad-bg: #5a1d1d;
    --blur-bg: rgba(248, 81, 73, 0.18);
    --blur-fg: #ffaba6;
    --media-bg: #141414;
    --shadow-card: 0 2px 10px rgba(0, 0, 0, 0.32);
  }
  * { box-sizing:border-box; -webkit-tap-highlight-color:transparent; }
  body { margin:0; font-family:var(--font-ui); background:var(--bg); color:var(--text); font-size:12px; padding-bottom:26px; }
  .topbar {
    position:sticky; top:0; z-index:30; background:var(--chrome);
    border-bottom:1px solid var(--border-soft); padding:6px 10px; display:flex; flex-direction:column; gap:6px;
  }
  .row { display:flex; align-items:center; gap:5px; flex-wrap:wrap; }
  .brand { font-weight:700; font-size:13px; color:var(--text-hi); letter-spacing:.01em; margin-right:4px; }
  a.btn, button.btn, select.ctrl {
    border:1px solid var(--border); background:var(--panel2); color:var(--text); border-radius:5px;
    padding:4px 8px; height:26px; font-size:11.5px; font-weight:600; cursor:pointer; text-decoration:none;
    touch-action:manipulation; font-family:inherit; line-height:1; display:inline-flex; align-items:center; gap:4px;
    transition:background 140ms cubic-bezier(.2,0,0,1), border-color 140ms cubic-bezier(.2,0,0,1);
  }
  a.btn:hover, button.btn:hover, select.ctrl:hover { border-color:var(--accent); }
  button.btn.active { background:var(--btn-bg); border-color:var(--accent); color:var(--btn-fg); }
  button.btn.ok { background:var(--ok-bg); border-color:var(--ok); color:var(--ok); }
  button.btn.warn { background:var(--warn-bg); border-color:var(--warn); color:var(--warn); }
  button.btn.blur-active { background:var(--blur-bg); border-color:var(--bad); color:var(--blur-fg); }
  label.fld { display:inline-flex; align-items:center; gap:4px; font-size:10.5px; color:var(--muted); font-weight:700; }
  .filters { display:flex; gap:5px; flex-wrap:wrap; align-items:center; }
  .chip {
    border:1px solid var(--border-soft); background:var(--panel2); color:var(--text); border-radius:999px;
    padding:3px 8px; font-size:11px; font-weight:600; cursor:pointer; touch-action:manipulation;
  }
  .chip.on { background:var(--btn-bg); border-color:var(--accent); color:var(--btn-fg); }
  .refbar {
    display:flex; gap:8px; align-items:center; padding:6px 10px; background:var(--chrome);
    border-bottom:1px solid var(--border-soft); overflow-x:auto;
  }
  .refbar.hidden { display:none; }
  .refcard { display:flex; align-items:center; gap:6px; background:var(--card); border:1px solid var(--border-soft); border-radius:6px; padding:3px 7px 3px 3px; flex:0 0 auto; color:var(--text-hi); text-decoration:none; font-size:11px; font-weight:600; overflow:hidden; }
  .refcard img { width:36px; height:50px; object-fit:cover; border-radius:4px; display:block; }
  .refnote { font-size:11px; color:var(--muted); line-height:1.35; }
  .zoom-banner {
    display:none; padding:6px 10px; background:var(--btn-bg); color:var(--btn-fg); border-bottom:1px solid var(--accent);
    align-items:center; justify-content:space-between; gap:8px; font-size:11.5px; font-weight:600;
  }
  .zoom-banner.on { display:flex; }
  .wrap { overflow-x:auto; padding:8px; -webkit-overflow-scrolling:touch; }
  table.xy {
    border-collapse:separate; border-spacing:6px; width:100%; table-layout:fixed;
    min-width:calc(124px + var(--col-count, 1) * var(--cell-w));
  }
  table.xy th {
    background:var(--panel2); border:1px solid var(--border-soft); border-radius:6px; padding:6px 6px;
    font-size:11.5px; font-weight:700; color:var(--text-hi); text-align:center; vertical-align:middle;
    position:relative; cursor:pointer; user-select:none;
    transition:border-color 140ms cubic-bezier(.2,0,0,1), background 140ms cubic-bezier(.2,0,0,1);
  }
  table.xy th.colh { min-width:var(--cell-w); }
  table.xy th.colh:hover, table.xy th.rowh:hover { border-color:var(--accent); border-top:2px solid var(--accent); }
  table.xy th.rowh { position:sticky; left:0; z-index:10; width:124px; min-width:110px; max-width:140px; text-align:left; background:var(--chrome); }
  table.xy th.corner { position:sticky; left:0; z-index:11; width:124px; cursor:default; color:var(--muted); font-size:10px; background:var(--chrome); }
  table.xy th .zhint { display:block; font-family:var(--font-mono); font-size:9px; color:var(--muted); font-weight:500; margin-top:2px; }
  table.xy td { vertical-align:top; padding:0; }
  .cellstack { display:flex; flex-direction:column; gap:6px; width:100%; }
  .emptycell { width:100%; min-height:70px; border:1px dashed var(--border-soft); border-radius:6px; display:flex; align-items:center; justify-content:center; color:var(--muted); font-size:10px; }
  .tile {
    background:var(--card); border:1px solid var(--border-soft); border-radius:6px; overflow:hidden;
    display:flex; flex-direction:column; position:relative; box-shadow:var(--shadow-card);
  }
  .tile.best { border:2px solid var(--ok); }
  .tile.picked { border:2px solid var(--accent); }
  .tile.warn { border-color:var(--bad); }
  .imgbtn { display:block; border:0; padding:0; margin:0; background:var(--media-bg); aspect-ratio:2/3; cursor:pointer; width:100%; height:auto; flex:0 0 auto; overflow:hidden; }
  .imgbtn img { width:100%; height:100%; object-fit:cover; display:block; }
  body.hide-meta .tmeta { display:none; }
  .selbtn {
    position:absolute; top:5px; right:5px; width:22px; height:22px; border-radius:5px;
    border:1px solid var(--border); background:var(--chrome); color:var(--text-hi);
    font-size:12px; font-weight:800; line-height:1; cursor:pointer; display:flex; align-items:center; justify-content:center; opacity:.88;
  }
  .tile.picked .selbtn { background:var(--btn-bg); border-color:var(--accent); color:var(--btn-fg); opacity:1; }
  .tmeta { padding:5px 6px; font-size:10px; line-height:1.3; background:var(--card-hdr); }
  .tname { font-weight:700; color:var(--text-hi); font-size:10.5px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
  .tnums { font-family:var(--font-mono); font-variant-numeric:tabular-nums; color:var(--text); }
  .tnums b.hi { color:var(--ok); }
  .tsub { color:var(--muted); font-size:9.5px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
  .s-blur { color:var(--bad); }
  .s-rev { color:var(--warn); }
  .s-ok { color:var(--ok); }
  .statusbar {
    position:fixed; left:0; right:0; bottom:0; height:22px; z-index:40;
    background:var(--chrome); border-top:1px solid var(--border-soft); color:var(--text);
    display:flex; align-items:center; justify-content:space-between; padding:0 10px;
    font-size:11px; font-family:var(--font-ui);
  }
  .statusbar .pill { background:var(--btn-bg); color:var(--btn-fg); padding:0 8px; height:22px; display:inline-flex; align-items:center; font-weight:600; margin-left:-10px; }
  .modal {
    display:none; position:fixed; inset:0; z-index:50; background:rgba(0,0,0,.92);
    flex-direction:column; padding:10px; overflow:hidden;
  }
  .modal.on { display:flex; }
  #compareModal { overflow-y:auto; }
  .mhead { display:flex; justify-content:space-between; align-items:center; gap:8px; margin-bottom:10px; flex-wrap:wrap; background:var(--chrome); padding:8px 10px; border-radius:6px; border:1px solid var(--border-soft); flex:0 0 auto; }
  .cgrid { display:grid; grid-template-columns:repeat(auto-fit,minmax(210px,1fr)); gap:8px; }
  .lb-body {
    flex:1; min-height:0; display:grid; grid-template-columns:minmax(0, 1fr) 340px; gap:12px; align-items:stretch; overflow:hidden;
  }
  .lb-stage {
    position:relative; min-width:0; min-height:0; display:flex; align-items:center; justify-content:center;
    background:var(--media-bg); border:1px solid var(--border-soft); border-radius:8px; padding:8px; overflow:hidden;
  }
  .lb-stage img { max-width:100%; max-height:calc(100vh - 96px); width:auto; height:auto; border-radius:6px; object-fit:contain; display:block; }
  .lb-side { display:flex; flex-direction:column; gap:10px; min-width:0; min-height:0; overflow-y:auto; -webkit-overflow-scrolling:touch; }
  .lb-card {
    background:var(--card); border:1px solid var(--border); border-radius:14px; padding:12px 14px;
    box-shadow:var(--shadow-card); display:flex; flex-direction:column; gap:8px;
  }
  .lb-card-title { font-size:10.5px; font-weight:700; text-transform:uppercase; letter-spacing:.05em; color:var(--accent); }
  .lb-pills { display:flex; flex-wrap:wrap; gap:6px; }
  .lb-pill {
    display:inline-flex; align-items:center; gap:4px; border-radius:999px; padding:4px 9px;
    background:var(--panel2); border:1px solid var(--border-soft); color:var(--text-hi);
    font-family:var(--font-mono); font-size:11px; font-variant-numeric:tabular-nums;
  }
  .lb-note { font-size:11.5px; color:var(--text); line-height:1.45; }
  .lb-prompt {
    font-family:var(--font-mono); font-size:11px; line-height:1.5; color:var(--text-hi);
    background:var(--chrome); border:1px solid var(--border-soft); border-radius:10px;
    padding:9px 11px; white-space:pre-wrap; word-break:break-word; max-height:44vh; overflow-y:auto;
  }
  @media (max-width:959px) {
    .lb-body { grid-template-columns:1fr; overflow-y:auto; align-content:start; }
    .lb-stage { min-height:48vh; }
    .lb-stage img { max-height:60vh; }
    .lb-side { overflow-y:visible; }
    .lb-prompt { max-height:32vh; }
  }
  @media (min-width:600px) and (max-width:959px) {
    .lb-side { display:grid; grid-template-columns:repeat(2, minmax(0, 1fr)); align-items:start; }
  }
  .size-s { --cell-w:148px; }
  .size-m { --cell-w:196px; }
  .size-l { --cell-w:260px; }
  @media (min-width:1100px) { .size-m { --cell-w:210px; } }
  body.blur-on .imgbtn img,
  body.blur-on .refcard img,
  body.blur-on #lbImg {
    filter:blur(24px) saturate(.7);
    transform:scale(1.08);
    transition:filter 160ms ease, transform 160ms ease;
  }
  #lbImg { transition:filter 160ms ease, transform 160ms ease; }
</style>
</head>
<body class="size-m blur-on" data-theme="blue">
<div class="topbar">
  <div class="row">
    <span class="brand" id="brandTitle">XY Matrix</span>
    <label class="fld">Y (rows)
      <select class="ctrl" id="yAxis"></select>
    </label>
    <button class="btn" id="swapBtn" type="button" title="Swap X and Y">⇄ Swap X↔Y</button>
    <label class="fld">X (cols)
      <select class="ctrl" id="xAxis"></select>
    </label>
    <label class="fld">Best
      <select class="ctrl" id="metricSel"></select>
    </label>
    <div class="row" id="sizeBtns">
      <button class="btn" data-sz="size-s" type="button">S</button>
      <button class="btn active" data-sz="size-m" type="button">M</button>
      <button class="btn" data-sz="size-l" type="button">L</button>
    </div>
    <button class="btn active" id="metaBtn" type="button" title="Toggle card info bar (M)" aria-pressed="true">🏷️ Info</button>
    <button class="btn" id="refToggle" type="button">Refs</button>
    <button class="btn blur-active" id="blurBtn" type="button" title="Toggle privacy blur (B)">🙈 Blur</button>
    <button class="btn" id="themeBtn" type="button" title="Cycle VS Code theme (Blue / Purple / Dark)">🎨 Blue</button>
    <button class="btn ok" id="compareBtn" type="button">Compare Selected (0)</button>
    <button class="btn" id="clearSelBtn" type="button">Clear</button>
  </div>
  <div class="filters" id="filterRoot"></div>
</div>

<div class="refbar" id="refBar"></div>
<div class="zoom-banner" id="zoomBanner">
  <span id="zoomLabel"></span>
  <button class="btn warn" id="resetZoomBtn" type="button">Show full matrix</button>
</div>
<div class="wrap"><table class="xy" id="xyTable"></table></div>
<div class="statusbar">
  <span class="pill" id="statusMode">RLY XY · VS Code</span>
  <span id="statusInfo">B: blur · Tap header to zoom</span>
</div>

<div class="modal" id="compareModal">
  <div class="mhead">
    <strong style="font-size:15px">Side-by-Side Comparison</strong>
    <div class="row">
      <button class="btn" id="cmpIncludeRefs" type="button">Include Author Refs</button>
      <button class="btn blur-active" id="cmpBlurBtn" type="button">🙈 Blur</button>
      <button class="btn warn" id="closeCmpBtn" type="button">Close</button>
    </div>
  </div>
  <div class="cgrid" id="compareGrid"></div>
</div>

<div class="modal" id="lightbox">
  <div class="mhead">
    <strong id="lbTitle" style="font-size:14px"></strong>
    <div class="row">
      <button class="btn" id="lbPrev" type="button">←</button>
      <button class="btn" id="lbNext" type="button">→</button>
      <button class="btn blur-active" id="lbBlurBtn" type="button">🙈 Blur</button>
      <a class="btn ok" id="lbFull" target="_blank" rel="noopener">Open Full PNG</a>
      <button class="btn warn" id="lbClose" type="button">Close</button>
    </div>
  </div>
  <div class="lb-body">
    <div class="lb-stage">
      <img id="lbImg" alt="">
    </div>
    <div class="lb-side">
      <div class="lb-card">
        <div class="lb-card-title">Metadata &amp; Telemetry</div>
        <div class="lb-pills" id="lbMetaPills"></div>
        <div class="lb-note" id="lbMetaNote"></div>
      </div>
      <div class="lb-card">
        <div class="lb-card-title">Prompt &amp; Settings</div>
        <div class="lb-pills" id="lbSettingPills"></div>
        <div class="lb-prompt" id="lbPromptText"></div>
      </div>
    </div>
  </div>
</div>

<script>
const PAYLOAD = __DATA_JSON__;
const ITEMS = PAYLOAD.items || [];
const REFS = PAYLOAD.refs || [];
const AXES = PAYLOAD.axes || [];
const METRICS = PAYLOAD.metrics || [];
const FILTERS = PAYLOAD.filters || AXES.map(a => a.id);

const AXIS_LABELS = {};
const AXIS_ORDER_KEYS = {};
for (const ax of AXES) {
  AXIS_LABELS[ax.id] = ax.label || ax.id;
  if (ax.order_key) AXIS_ORDER_KEYS[ax.id] = ax.order_key;
}

let yAxis = PAYLOAD.default_y || (AXES[0] && AXES[0].id) || "";
let xAxis = PAYLOAD.default_x || (AXES[1] && AXES[1].id) || yAxis;
let metric = (METRICS[0] && METRICS[0].id) || "";
let zoomRow = null;
let zoomCol = null;
let includeRefsInCmp = true;
const selected = new Set();
const activeFilters = {};
for (const fid of FILTERS) {
  activeFilters[fid] = new Set(ITEMS.map(it => String(it[fid] ?? "")));
}

let lbList = [];
let lbIdx = 0;

function axisKey(it, ax) { return String(it[ax] ?? ""); }
function axisValues(ax, pool) {
  const seen = new Map();
  const orderKey = AXIS_ORDER_KEYS[ax];
  for (const it of pool) {
    const k = axisKey(it, ax);
    if (seen.has(k)) continue;
    let ord = 99;
    if (orderKey && it[orderKey] !== undefined && it[orderKey] !== null) ord = Number(it[orderKey]);
    else ord = seen.size;
    seen.set(k, ord);
  }
  return [...seen.entries()].sort((a,b) => a[1] - b[1] || String(a[0]).localeCompare(String(b[0]))).map(e => e[0]);
}

function fmt(v, d=4) { return (v === null || v === undefined || v === "") ? "—" : (typeof v === "number" ? Number(v).toFixed(d) : String(v)); }
function statusClass(s) {
  if (s === "committed") return "s-ok";
  if (s === "rejected_blur") return "s-blur";
  return "s-rev";
}
function metricMeta(id) {
  return METRICS.find(m => m.id === id) || { id: id, label: id, higher_is_better: true };
}
function itemVisible(it) {
  for (const fid of FILTERS) {
    const set = activeFilters[fid];
    if (set && set.size && !set.has(String(it[fid] ?? ""))) return false;
  }
  return true;
}

function fillAxisSelect(sel, current) {
  sel.textContent = "";
  for (const ax of AXES) {
    const opt = document.createElement("option");
    opt.value = ax.id; opt.textContent = ax.label || ax.id;
    if (ax.id === current) opt.selected = true;
    sel.appendChild(opt);
  }
}
function fillMetricSelect() {
  const sel = document.getElementById("metricSel");
  sel.textContent = "";
  if (!METRICS.length) {
    const opt = document.createElement("option");
    opt.value = ""; opt.textContent = "—";
    sel.appendChild(opt);
    return;
  }
  for (const m of METRICS) {
    const opt = document.createElement("option");
    opt.value = m.id;
    opt.textContent = (m.label || m.id) + (m.higher_is_better === false ? " ↓" : " ↑");
    sel.appendChild(opt);
  }
  sel.value = metric;
}

function buildRefs() {
  const bar = document.getElementById("refBar");
  bar.textContent = "";
  for (const r of REFS) {
    const a = document.createElement(r.href ? "a" : "div");
    a.className = "refcard";
    if (r.href) { a.href = r.href; a.target = "_blank"; a.rel = "noopener"; }
    const img = document.createElement("img"); img.src = r.thumb || ""; img.alt = r.label || "";
    const sp = document.createElement("span"); sp.textContent = r.label || "";
    a.appendChild(img); a.appendChild(sp); bar.appendChild(a);
  }
  const note = document.createElement("div");
  note.className = "refnote";
  note.textContent = "Tap any row/column header to zoom that lane. Tap + on tiles to multi-select and Compare Selected. Tap any image to open the lightbox.";
  bar.appendChild(note);
}

function buildFilterChips() {
  const root = document.getElementById("filterRoot");
  root.textContent = "";
  for (const fid of FILTERS) {
    const wrap = document.createElement("div");
    wrap.className = "filters";
    const lab = document.createElement("span");
    lab.style.fontSize = "11px"; lab.style.color = "#9aa5b8";
    lab.textContent = (AXIS_LABELS[fid] || fid) + ":";
    wrap.appendChild(lab);
    const values = axisValues(fid, ITEMS);
    const active = activeFilters[fid] || new Set(values);
    activeFilters[fid] = active;
    for (const val of values) {
      const b = document.createElement("button");
      b.type = "button"; b.className = "chip" + (active.has(val) ? " on" : ""); b.textContent = val || "—";
      b.addEventListener("click", () => {
        if (active.has(val) && active.size > 1) active.delete(val);
        else active.add(val);
        zoomRow = null; zoomCol = null;
        buildFilterChips(); render();
      });
      wrap.appendChild(b);
    }
    root.appendChild(wrap);
  }
}

function bestId(pool) {
  if (!metric) return null;
  const higher = metricMeta(metric).higher_is_better !== false;
  let best = null, bestV = null;
  for (const it of pool) {
    const v = it[metric];
    if (v === null || v === undefined || typeof v !== "number") continue;
    if (best === null || (higher ? v > bestV : v < bestV)) { best = it.id; bestV = v; }
  }
  return best;
}

function makeTile(it, winnerId, listForLb) {
  const t = document.createElement("div");
  t.className = "tile" +
    (selected.has(it.id) ? " picked" : "") +
    (it.id === winnerId ? " best" : "") +
    (it.status === "rejected_blur" ? " warn" : "");

  const btn = document.createElement("button");
  btn.type = "button"; btn.className = "imgbtn";
  const img = document.createElement("img");
  img.src = it.thumb || ""; img.loading = "lazy"; img.alt = it.label || it.id;
  btn.appendChild(img);
  btn.addEventListener("click", () => openLightbox(listForLb, listForLb.findIndex(x => x.id === it.id)));

  const sb = document.createElement("button");
  sb.type = "button"; sb.className = "selbtn";
  sb.textContent = selected.has(it.id) ? "✓" : "+";
  sb.title = "Select for comparison";
  sb.addEventListener("click", (ev) => {
    ev.stopPropagation();
    if (selected.has(it.id)) selected.delete(it.id);
    else selected.add(it.id);
    updateCompareBtn();
    render();
  });

  const meta = document.createElement("div"); meta.className = "tmeta";
  const nm = document.createElement("div"); nm.className = "tname"; nm.textContent = it.label || it.id;
  const nums = document.createElement("div"); nums.className = "tnums";
  const bits = [];
  for (const m of METRICS.slice(0, 3)) {
    bits.push((m.label || m.id) + " " + fmt(it[m.id]));
  }
  nums.textContent = bits.join(" · ");
  const sub = document.createElement("div"); sub.className = "tsub " + statusClass(it.status);
  sub.textContent = it.status ? String(it.status) : (AXIS_LABELS[xAxis] + ": " + axisKey(it, xAxis));

  meta.appendChild(nm); meta.appendChild(nums); meta.appendChild(sub);
  t.appendChild(btn); t.appendChild(sb); t.appendChild(meta);
  return t;
}

function updateCompareBtn() {
  document.getElementById("compareBtn").textContent = "Compare Selected (" + selected.size + ")";
}

function render() {
  const pool = ITEMS.filter(itemVisible);
  let rows = axisValues(yAxis, pool);
  let cols = axisValues(xAxis, pool);
  if (zoomRow !== null && rows.includes(zoomRow)) rows = [zoomRow];
  else zoomRow = null;
  if (zoomCol !== null && cols.includes(zoomCol)) cols = [zoomCol];
  else zoomCol = null;

  const zb = document.getElementById("zoomBanner");
  if (zoomRow !== null || zoomCol !== null) {
    zb.classList.add("on");
    document.getElementById("zoomLabel").textContent =
      "Zoomed: " + (zoomRow ? AXIS_LABELS[yAxis] + " = " + zoomRow : "All rows") +
      "  ×  " + (zoomCol ? AXIS_LABELS[xAxis] + " = " + zoomCol : "All cols");
  } else {
    zb.classList.remove("on");
  }

  const shownPool = pool.filter(it => rows.includes(axisKey(it, yAxis)) && cols.includes(axisKey(it, xAxis)));
  const winnerId = bestId(shownPool);

  const tbl = document.getElementById("xyTable");
  tbl.style.setProperty("--col-count", String(Math.max(cols.length, 1)));
  tbl.textContent = "";

  const thead = document.createElement("thead");
  const hr = document.createElement("tr");
  const corner = document.createElement("th"); corner.className = "corner";
  corner.textContent = (AXIS_LABELS[yAxis] || yAxis) + " ↓ / " + (AXIS_LABELS[xAxis] || xAxis) + " →";
  hr.appendChild(corner);

  for (const col of cols) {
    const th = document.createElement("th"); th.className = "colh";
    th.textContent = col;
    const h = document.createElement("span"); h.className = "zhint";
    h.textContent = (zoomCol === col) ? "tap to unzoom" : "tap to zoom col";
    th.appendChild(h);
    th.addEventListener("click", () => { zoomCol = (zoomCol === col) ? null : col; render(); });
    hr.appendChild(th);
  }
  thead.appendChild(hr); tbl.appendChild(thead);

  const tbody = document.createElement("tbody");
  for (const row of rows) {
    const tr = document.createElement("tr");
    const rh = document.createElement("th"); rh.className = "rowh";
    rh.textContent = row;
    const h = document.createElement("span"); h.className = "zhint";
    h.textContent = (zoomRow === row) ? "tap to unzoom" : "tap to zoom row";
    rh.appendChild(h);
    rh.addEventListener("click", () => { zoomRow = (zoomRow === row) ? null : row; render(); });
    tr.appendChild(rh);

    for (const col of cols) {
      const td = document.createElement("td");
      const matches = shownPool.filter(it => axisKey(it, yAxis) === row && axisKey(it, xAxis) === col);
      if (!matches.length) {
        const em = document.createElement("div"); em.className = "emptycell"; em.textContent = "—";
        td.appendChild(em);
      } else {
        const stack = document.createElement("div"); stack.className = "cellstack";
        for (const it of matches) stack.appendChild(makeTile(it, winnerId, shownPool));
        td.appendChild(stack);
      }
      tr.appendChild(td);
    }
    tbody.appendChild(tr);
  }
  tbl.appendChild(tbody);
  const st = document.getElementById("statusInfo");
  if (st) st.textContent = `${rows.length}×${cols.length} · ${shownPool.length} shown · B: blur`;
}

function openLightbox(list, idx) {
  if (!list.length || idx < 0) return;
  lbList = list; lbIdx = idx;
  updateLightbox();
  document.getElementById("lightbox").classList.add("on");
}
function addLbPill(container, text) {
  const sp = document.createElement("span");
  sp.className = "lb-pill";
  sp.textContent = text;
  container.appendChild(sp);
}
function updateLightbox() {
  const it = lbList[lbIdx];
  if (!it) return;
  document.getElementById("lbTitle").textContent = it.label || it.id;
  const img = document.getElementById("lbImg");
  img.onerror = () => { if (it.thumb && img.src !== it.thumb) { img.onerror = null; img.src = it.thumb; } };
  img.src = it.href || it.thumb || "";
  const full = document.getElementById("lbFull");
  if (it.href) {
    full.style.display = "";
    full.href = it.href;
  } else {
    full.style.display = "none";
    full.removeAttribute("href");
  }
  const mp = document.getElementById("lbMetaPills"); mp.textContent = "";
  const mn = document.getElementById("lbMetaNote"); mn.textContent = "";
  const sp = document.getElementById("lbSettingPills"); sp.textContent = "";
  const pt = document.getElementById("lbPromptText"); pt.textContent = "";
  for (const m of METRICS) addLbPill(mp, (m.label || m.id) + ": " + fmt(it[m.id]));
  if (it.status) addLbPill(mp, String(it.status));
  mn.textContent = it.note ? String(it.note) : "";
  for (const ax of AXES) addLbPill(sp, (ax.label || ax.id) + ": " + axisKey(it, ax.id));
  if (it.recipe) addLbPill(sp, String(it.recipe));
  pt.textContent = it.prompt_text ? String(it.prompt_text) : "(no prompt recorded)";
}
document.getElementById("lbPrev").addEventListener("click", () => { lbIdx = (lbIdx - 1 + lbList.length) % lbList.length; updateLightbox(); });
document.getElementById("lbNext").addEventListener("click", () => { lbIdx = (lbIdx + 1) % lbList.length; updateLightbox(); });
document.getElementById("lbClose").addEventListener("click", () => document.getElementById("lightbox").classList.remove("on"));

function renderCompare() {
  const grid = document.getElementById("compareGrid");
  grid.textContent = "";
  if (includeRefsInCmp) {
    for (const r of REFS) {
      const t = document.createElement("div"); t.className = "tile";
      const a = document.createElement(r.href ? "a" : "div");
      if (r.href) { a.href = r.href; a.target = "_blank"; a.rel = "noopener"; }
      a.className = "imgbtn";
      const img = document.createElement("img"); img.src = r.thumb || ""; a.appendChild(img);
      const m = document.createElement("div"); m.className = "tmeta";
      const nm = document.createElement("div"); nm.className = "tname"; nm.textContent = (r.label || "") + " (Original)";
      m.appendChild(nm); t.appendChild(a); t.appendChild(m); grid.appendChild(t);
    }
  }
  const picks = ITEMS.filter(it => selected.has(it.id));
  const win = bestId(picks);
  for (const it of picks) grid.appendChild(makeTile(it, win, picks));
}

document.getElementById("compareBtn").addEventListener("click", () => {
  if (!selected.size) return;
  renderCompare();
  document.getElementById("compareModal").classList.add("on");
});
document.getElementById("closeCmpBtn").addEventListener("click", () => document.getElementById("compareModal").classList.remove("on"));
document.getElementById("cmpIncludeRefs").addEventListener("click", () => {
  includeRefsInCmp = !includeRefsInCmp; renderCompare();
});
document.getElementById("clearSelBtn").addEventListener("click", () => { selected.clear(); updateCompareBtn(); render(); });
document.getElementById("refToggle").addEventListener("click", () => document.getElementById("refBar").classList.toggle("hidden"));
document.getElementById("resetZoomBtn").addEventListener("click", () => { zoomRow = null; zoomCol = null; render(); });

document.getElementById("yAxis").addEventListener("change", (e) => { yAxis = e.target.value; zoomRow = null; render(); });
document.getElementById("xAxis").addEventListener("change", (e) => { xAxis = e.target.value; zoomCol = null; render(); });
document.getElementById("swapBtn").addEventListener("click", () => {
  const tmp = yAxis; yAxis = xAxis; xAxis = tmp;
  const zr = zoomRow; zoomRow = zoomCol; zoomCol = zr;
  document.getElementById("yAxis").value = yAxis;
  document.getElementById("xAxis").value = xAxis;
  render();
});
document.getElementById("metricSel").addEventListener("change", (e) => { metric = e.target.value; render(); });

document.getElementById("sizeBtns").addEventListener("click", (e) => {
  const b = e.target.closest("button"); if (!b) return;
  document.body.classList.remove("size-s", "size-m", "size-l");
  document.body.classList.add(b.dataset.sz);
  for (const x of document.querySelectorAll("#sizeBtns button")) x.classList.toggle("active", x === b);
});

let blurOn = true;
function setBlur(on) {
  blurOn = !!on;
  document.body.classList.toggle("blur-on", blurOn);
  for (const id of ["blurBtn", "lbBlurBtn", "cmpBlurBtn"]) {
    const el = document.getElementById(id);
    if (!el) continue;
    el.classList.toggle("blur-active", blurOn);
    el.textContent = blurOn ? "🙈 Blur" : "👁 Clear";
  }
}
document.getElementById("blurBtn").addEventListener("click", () => setBlur(!blurOn));
document.getElementById("lbBlurBtn").addEventListener("click", () => setBlur(!blurOn));
document.getElementById("cmpBlurBtn").addEventListener("click", () => setBlur(!blurOn));

const THEMES = ["blue", "purple", "dark"];
const THEME_LABELS = { blue: "Blue", purple: "Purple", dark: "Dark" };
let themeIdx = 0;
try {
  const savedT = localStorage.getItem("rly_xy_theme");
  const idx = THEMES.indexOf(savedT);
  if (idx >= 0) themeIdx = idx;
} catch (_) {}
function applyTheme() {
  const t = THEMES[themeIdx];
  document.body.dataset.theme = t;
  const tb = document.getElementById("themeBtn");
  if (tb) tb.textContent = "🎨 " + THEME_LABELS[t];
  try { localStorage.setItem("rly_xy_theme", t); } catch (_) {}
}
document.getElementById("themeBtn").addEventListener("click", () => {
  themeIdx = (themeIdx + 1) % THEMES.length;
  applyTheme();
});
applyTheme();

let showMeta = true;
function setMeta(on) {
  showMeta = !!on;
  document.body.classList.toggle("hide-meta", !showMeta);
  const mb = document.getElementById("metaBtn");
  if (mb) {
    mb.classList.toggle("active", showMeta);
    mb.setAttribute("aria-pressed", String(showMeta));
  }
}
document.getElementById("metaBtn").addEventListener("click", () => setMeta(!showMeta));
setMeta(true);

document.addEventListener("keydown", (ev) => {
  const t = ev.target;
  if (t && (t.tagName === "INPUT" || t.tagName === "SELECT" || t.tagName === "TEXTAREA" || t.isContentEditable)) return;
  if (ev.ctrlKey || ev.metaKey || ev.altKey) return;
  if (ev.key === "b" || ev.key === "B") {
    setBlur(!blurOn);
  } else if (ev.key === "m" || ev.key === "M") {
    setMeta(!showMeta);
  } else if (ev.key === "Escape") {
    document.getElementById("lightbox").classList.remove("on");
    document.getElementById("compareModal").classList.remove("on");
  } else if (document.getElementById("lightbox").classList.contains("on")) {
    if (ev.key === "ArrowLeft") document.getElementById("lbPrev").click();
    if (ev.key === "ArrowRight") document.getElementById("lbNext").click();
  }
});

document.getElementById("brandTitle").textContent = PAYLOAD.title || "XY Matrix";
fillAxisSelect(document.getElementById("yAxis"), yAxis);
fillAxisSelect(document.getElementById("xAxis"), xAxis);
fillMetricSelect();
buildRefs();
buildFilterChips();
render();
</script>
</body>
</html>
"""


if __name__ == "__main__":
    raise SystemExit(main())
