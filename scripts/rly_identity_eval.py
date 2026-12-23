#!/usr/bin/env python3
"""Cached ArcFace identity evaluator for RLY author plates (ADR 0043 Q3).

Reusable CPU/CUDA-selectable helper that:

* resolves ONNX Runtime providers from ``--device {auto,cpu,cuda}``;
* caches each character's author-folder centroid on disk, keyed by sorted
  readable image names plus ``st_size``, ``st_mtime_ns``, and embedder metadata;
* skips ISO BMFF / MP4 files whose ``ftyp`` brand is a known video brand even
  when they are misnamed ``.jpg`` (AVIF/HEIC still reach PIL);
* scores candidate stills with cosine vs the author centroid (and optional
  max-author, base-image cosine, and RGB MAE);
* writes strict JSON (``allow_nan=False``).

Heavy InsightFace / OpenCV imports stay lazy so unit tests can inject a mock
embedder and never touch the GPU.

Usage:
    python scripts/rly_identity_eval.py --author-dir AUTHOR --image STILL \\
        --device cpu --output-json out.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sys
import tempfile
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INSIGHTFACE_ROOT = REPO_ROOT / "Models" / "insightface"
DEFAULT_MODEL_NAME = "buffalo_l"
CACHE_SCHEMA = "rly.identity_centroid.v1"
IMAGE_SUFFIXES = frozenset({".jpg", ".jpeg", ".png", ".webp"})
DEVICE_CHOICES = ("auto", "cpu", "cuda")
MAE_SIZE = (208, 304)
FTYP_VIDEO_BRANDS = frozenset(
    {
        b"isom",
        b"iso2",
        b"mp41",
        b"mp42",
        b"qt  ",
        b"M4V ",
        b"avc1",
        b"mp71",
        b"f4v ",
        b"3gp4",
        b"3gp5",
        b"3g2a",
        b"3gp6",
    }
)

EmbedFn = Callable[[Path], Any]


def resolve_providers(device: str) -> list[str]:
    """Return ONNX Runtime providers for ``device``.

    ``cpu`` always stays on CPU. ``auto`` prefers CUDA when that execution
    provider is installed, otherwise it falls back to CPU. ``cuda`` fails
    closed when CUDA / onnxruntime is unavailable.
    """
    key = str(device or "").strip().lower()
    if key not in DEVICE_CHOICES:
        raise ValueError(f"device must be one of {DEVICE_CHOICES}, got {device!r}")
    if key == "cpu":
        return ["CPUExecutionProvider"]
    cuda_ok = _cuda_execution_provider_available()
    if key == "cuda":
        if not cuda_ok:
            raise RuntimeError(
                "device='cuda' requires CUDAExecutionProvider / onnxruntime"
            )
        return ["CUDAExecutionProvider", "CPUExecutionProvider"]
    if cuda_ok:
        return ["CUDAExecutionProvider", "CPUExecutionProvider"]
    return ["CPUExecutionProvider"]


def _cuda_execution_provider_available() -> bool:
    try:
        import onnxruntime as ort
    except Exception:
        return False
    try:
        providers = ort.get_available_providers()
    except Exception:
        return False
    return "CUDAExecutionProvider" in providers


def is_ftyp_container(path: Path) -> bool:
    """True when ``path`` starts with an ISO BMFF ``ftyp`` brand box."""
    try:
        with Path(path).open("rb") as handle:
            header = handle.read(12)
    except OSError:
        return False
    return len(header) >= 8 and header[4:8] == b"ftyp"


def is_ftyp_video(path: Path) -> bool:
    """True when ``path`` is an ``ftyp`` box with a known video brand."""
    try:
        with Path(path).open("rb") as handle:
            header = handle.read(12)
    except OSError:
        return False
    return (
        len(header) >= 12
        and header[4:8] == b"ftyp"
        and header[8:12] in FTYP_VIDEO_BRANDS
    )


def _pil_readable(path: Path) -> bool:
    try:
        from PIL import Image
    except Exception:
        return False
    try:
        with Image.open(path) as image:
            image.verify()
        return True
    except Exception:
        return False


def is_readable_author_image(path: Path) -> bool:
    """True for a PIL-readable image file that is not a video ``ftyp`` brand."""
    candidate = Path(path)
    if not candidate.is_file():
        return False
    if candidate.suffix.lower() not in IMAGE_SUFFIXES:
        return False
    if is_ftyp_video(candidate):
        return False
    return _pil_readable(candidate)


def iter_author_images(author_dir: Path) -> list[Path]:
    """Sorted readable author images, skipping ``ftyp`` video brands."""
    root = Path(author_dir)
    if not root.is_dir():
        raise FileNotFoundError(f"author dir not found: {root}")
    found: list[Path] = []
    for path in sorted(root.iterdir(), key=lambda item: item.name):
        if is_readable_author_image(path):
            found.append(path)
    return found


def author_source_records(author_dir: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for path in iter_author_images(author_dir):
        stat = path.stat()
        records.append(
            {
                "name": path.name,
                "size": int(stat.st_size),
                "mtime_ns": int(stat.st_mtime_ns),
            }
        )
    return records


def _normalize_model_root(model_root: Path | str | None) -> str | None:
    if model_root is None:
        return None
    return str(Path(model_root))


def _normalize_providers(providers: Sequence[str] | None) -> list[str] | None:
    if providers is None:
        return None
    return [str(item) for item in providers]


def author_cache_key(
    author_dir: Path,
    *,
    character_key: str | None = None,
    model_name: str | None = None,
    model_root: Path | str | None = None,
    providers: Sequence[str] | None = None,
) -> str:
    """Hash readable sources plus embedder identity (model, root, providers)."""
    digest = hashlib.sha256()
    digest.update(CACHE_SCHEMA.encode("utf-8"))
    digest.update(b"\0")
    if character_key:
        digest.update(str(character_key).encode("utf-8"))
        digest.update(b"\0")
    digest.update(str(model_name or "").encode("utf-8"))
    digest.update(b"\0")
    digest.update(str(_normalize_model_root(model_root) or "").encode("utf-8"))
    digest.update(b"\0")
    for provider in _normalize_providers(providers) or []:
        digest.update(provider.encode("utf-8"))
        digest.update(b"\0")
    digest.update(b"\n")
    for record in author_source_records(author_dir):
        digest.update(record["name"].encode("utf-8"))
        digest.update(b"\0")
        digest.update(str(record["size"]).encode("ascii"))
        digest.update(b"\0")
        digest.update(str(record["mtime_ns"]).encode("ascii"))
        digest.update(b"\n")
    return digest.hexdigest()


def centroid_cache_path(cache_dir: Path, cache_key: str) -> Path:
    return Path(cache_dir) / f"{cache_key}.centroid.json"


def _as_vector(value: Any) -> np.ndarray | None:
    if value is None:
        return None
    try:
        array = np.asarray(value, dtype=np.float64).reshape(-1)
    except (TypeError, ValueError):
        return None
    if array.size == 0:
        return None
    return array


def cosine_similarity(a: Any, b: Any) -> float | None:
    """Cosine similarity, or ``None`` for missing, zero-norm, or non-finite input."""
    va = _as_vector(a)
    vb = _as_vector(b)
    if va is None or vb is None:
        return None
    if va.shape != vb.shape:
        return None
    if not np.all(np.isfinite(va)) or not np.all(np.isfinite(vb)):
        return None
    norm_a = float(np.linalg.norm(va))
    norm_b = float(np.linalg.norm(vb))
    if (
        norm_a == 0.0
        or norm_b == 0.0
        or not math.isfinite(norm_a)
        or not math.isfinite(norm_b)
    ):
        return None
    sim = float(np.dot(va, vb) / (norm_a * norm_b))
    if not math.isfinite(sim):
        return None
    return sim


def _unit_centroid(vectors: Sequence[np.ndarray]) -> np.ndarray:
    stacked = np.stack([np.asarray(vec, dtype=np.float64).reshape(-1) for vec in vectors], axis=0)
    centroid = stacked.mean(axis=0)
    if not np.all(np.isfinite(centroid)):
        raise ValueError("author centroid is non-finite")
    norm = float(np.linalg.norm(centroid))
    if norm == 0.0 or not math.isfinite(norm):
        raise ValueError("author centroid has zero or non-finite norm")
    return (centroid / norm).astype(np.float64)


def atomic_write_json(path: Path, payload: Mapping[str, Any]) -> None:
    """Write JSON with ``allow_nan=False`` via temp file + replace."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    text = dumps_strict(payload)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{target.name}.",
        suffix=".tmp",
        dir=str(target.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.write("\n")
        os.replace(tmp_path, target)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def dumps_strict(payload: Any) -> str:
    """``json.dumps`` that refuses NaN / Infinity."""
    return json.dumps(_json_ready(payload), indent=2, ensure_ascii=False, allow_nan=False)


def _json_ready(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {str(key): _json_ready(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_ready(item) for item in value]
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, np.ndarray):
        return _json_ready(value.tolist())
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.integer,)):
        return int(value)
    return value


def _finite_or_none(value: Any) -> float | None:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number


def mae_rgb(path_a: Path, path_b: Path, *, size: tuple[int, int] = MAE_SIZE) -> float | None:
    """Mean absolute RGB error after a shared resize, or ``None`` on failure."""
    try:
        from PIL import Image
    except Exception:
        return None
    try:
        with Image.open(path_a) as image_a:
            rgb_a = image_a.convert("RGB").resize(size)
            arr_a = np.asarray(rgb_a, dtype=np.float32)
        with Image.open(path_b) as image_b:
            rgb_b = image_b.convert("RGB").resize(size)
            arr_b = np.asarray(rgb_b, dtype=np.float32)
    except Exception:
        return None
    if arr_a.shape != arr_b.shape:
        return None
    value = float(np.mean(np.abs(arr_a - arr_b)))
    return _finite_or_none(value)


def _empty_embed_diag() -> dict[str, Any]:
    return {
        "face_count": None,
        "det_score": None,
        "fail_reason": None,
        "error": False,
    }


def _embed_path_detailed(
    embed_fn: EmbedFn, path: Path
) -> tuple[np.ndarray | None, dict[str, Any]]:
    """Embed ``path`` and keep the failure reason instead of swallowing it."""
    diag = _empty_embed_diag()
    try:
        raw = embed_fn(Path(path))
    except Exception as exc:
        diag["error"] = True
        message = str(exc).splitlines()[0] if str(exc) else type(exc).__name__
        diag["fail_reason"] = f"{type(exc).__name__}: {message}"[:400]
        return None, diag
    extra = getattr(embed_fn, "last_diag", None)
    if isinstance(extra, Mapping):
        if extra.get("face_count") is not None:
            try:
                diag["face_count"] = int(extra["face_count"])
            except (TypeError, ValueError):
                diag["face_count"] = None
        diag["det_score"] = _finite_or_none(extra.get("det_score"))
        if extra.get("fail_reason"):
            diag["fail_reason"] = str(extra["fail_reason"])[:400]
        if extra.get("error"):
            diag["error"] = True
    vector = _as_vector(raw)
    if vector is None:
        if not diag["fail_reason"]:
            diag["fail_reason"] = "no_face"
        return None, diag
    if not np.all(np.isfinite(vector)):
        diag["error"] = True
        diag["fail_reason"] = "non_finite_embedding"
        return None, diag
    diag["fail_reason"] = None
    diag["error"] = False
    return vector, diag


def _embed_path(embed_fn: EmbedFn, path: Path) -> np.ndarray | None:
    vector, _diag = _embed_path_detailed(embed_fn, path)
    return vector


def _candidate_identity_fields(
    embedding: np.ndarray | None,
    cosine: float | None,
    diag: Mapping[str, Any],
) -> dict[str, Any]:
    if embedding is not None and cosine is not None:
        status = "scored"
        fail_reason = None
    elif diag.get("error"):
        status = "unscored_error"
        fail_reason = diag.get("fail_reason") or "embed_error"
    else:
        status = "unscored_no_face"
        fail_reason = diag.get("fail_reason") or "no_face"
    face_count = diag.get("face_count")
    if face_count is not None:
        try:
            face_count = int(face_count)
        except (TypeError, ValueError):
            face_count = None
    return {
        "identity_status": status,
        "face_count": face_count,
        "det_score": _finite_or_none(diag.get("det_score")),
        "fail_reason": fail_reason,
    }


def _unit_centroid_ok(centroid: np.ndarray) -> bool:
    if centroid.size == 0 or not np.all(np.isfinite(centroid)):
        return False
    norm = float(np.linalg.norm(centroid))
    return math.isfinite(norm) and norm > 0.0 and abs(norm - 1.0) <= 1e-3


def _embeddings_finite(raw: Any) -> bool:
    if raw is None:
        return True
    if not isinstance(raw, Mapping):
        return False
    for value in raw.values():
        vector = _as_vector(value)
        if vector is None or not np.all(np.isfinite(vector)):
            return False
    return True


def _cache_model_matches(
    payload: Mapping[str, Any],
    *,
    model_name: str | None,
    model_root: Path | str | None,
    providers: Sequence[str] | None,
) -> bool:
    if payload.get("model_name") != model_name:
        return False
    if payload.get("model_root") != _normalize_model_root(model_root):
        return False
    stored = payload.get("providers")
    expected = _normalize_providers(providers)
    if stored is None and expected is None:
        return True
    if not isinstance(stored, list) or expected is None:
        return False
    return [str(item) for item in stored] == expected


def _load_cache(
    cache_path: Path,
    expected_key: str,
    *,
    model_name: str | None = None,
    model_root: Path | str | None = None,
    providers: Sequence[str] | None = None,
) -> dict[str, Any] | None:
    if not cache_path.is_file():
        return None
    try:
        payload = json.loads(cache_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(payload, dict):
        return None
    if payload.get("schema") != CACHE_SCHEMA:
        return None
    if payload.get("cache_key") != expected_key:
        return None
    if not _cache_model_matches(
        payload,
        model_name=model_name,
        model_root=model_root,
        providers=providers,
    ):
        return None
    centroid = _as_vector(payload.get("centroid"))
    if centroid is None or not _unit_centroid_ok(centroid):
        return None
    if not _embeddings_finite(payload.get("embeddings")):
        return None
    return payload


def compute_or_load_centroid(
    author_dir: Path | str,
    *,
    embed_fn: EmbedFn,
    cache_dir: Path | str | None = None,
    character_key: str | None = None,
    model_name: str | None = None,
    model_root: Path | str | None = None,
    providers: Sequence[str] | None = None,
) -> np.ndarray:
    """Return the unit-norm author centroid, using the on-disk cache when valid."""
    centroid, _meta = compute_or_load_centroid_record(
        author_dir,
        embed_fn=embed_fn,
        cache_dir=cache_dir,
        character_key=character_key,
        model_name=model_name,
        model_root=model_root,
        providers=providers,
    )
    return centroid


def compute_or_load_centroid_record(
    author_dir: Path | str,
    *,
    embed_fn: EmbedFn,
    cache_dir: Path | str | None = None,
    character_key: str | None = None,
    model_name: str | None = None,
    model_root: Path | str | None = None,
    providers: Sequence[str] | None = None,
) -> tuple[np.ndarray, dict[str, Any]]:
    root = Path(author_dir)
    sources = author_source_records(root)
    resolved_model = model_name if model_name is not None else DEFAULT_MODEL_NAME
    resolved_root = model_root if model_root is not None else DEFAULT_INSIGHTFACE_ROOT
    resolved_providers = (
        list(providers) if providers is not None else ["CPUExecutionProvider"]
    )
    cache_key = author_cache_key(
        root,
        character_key=character_key,
        model_name=resolved_model,
        model_root=resolved_root,
        providers=resolved_providers,
    )
    cache_path: Path | None = None
    if cache_dir is not None:
        cache_path = centroid_cache_path(Path(cache_dir), cache_key)
        cached = _load_cache(
            cache_path,
            cache_key,
            model_name=resolved_model,
            model_root=resolved_root,
            providers=resolved_providers,
        )
        if cached is not None:
            centroid = _as_vector(cached["centroid"])
            assert centroid is not None
            embeddings = {
                str(name): _as_vector(vec)
                for name, vec in dict(cached.get("embeddings") or {}).items()
            }
            embedded_names = {name for name, vec in embeddings.items() if vec is not None}
            skipped = cached.get("skipped_author_plates")
            if not isinstance(skipped, list):
                skipped = [
                    {"name": record["name"], "reason": "embed_failed"}
                    for record in sources
                    if record["name"] not in embedded_names
                ]
            meta = {
                "cache_hit": True,
                "cache_key": cache_key,
                "cache_path": str(cache_path),
                "sources": sources,
                "embeddings": {name: vec for name, vec in embeddings.items() if vec is not None},
                "n_embedded": int(cached.get("n_embedded") or len(embeddings)),
                "skipped_author_plates": skipped,
            }
            return centroid.astype(np.float64), meta

    embeddings_map: dict[str, np.ndarray] = {}
    vectors: list[np.ndarray] = []
    skipped_author_plates: list[dict[str, str]] = []
    for path in iter_author_images(root):
        vector, diag = _embed_path_detailed(embed_fn, path)
        if vector is None:
            skipped_author_plates.append(
                {
                    "name": path.name,
                    "reason": str(diag.get("fail_reason") or "embed_failed"),
                }
            )
            continue
        embeddings_map[path.name] = vector
        vectors.append(vector)
    if not vectors:
        raise ValueError(f"no readable author embeddings in {root}")
    centroid = _unit_centroid(vectors)
    record = {
        "schema": CACHE_SCHEMA,
        "cache_key": cache_key,
        "character_key": character_key,
        "model_name": resolved_model,
        "model_root": _normalize_model_root(resolved_root),
        "providers": resolved_providers,
        "sources": sources,
        "n_embedded": len(vectors),
        "centroid": centroid.tolist(),
        "embeddings": {name: vec.tolist() for name, vec in embeddings_map.items()},
        "skipped_author_plates": skipped_author_plates,
    }
    if cache_path is not None:
        atomic_write_json(cache_path, record)
    meta = {
        "cache_hit": False,
        "cache_key": cache_key,
        "cache_path": str(cache_path) if cache_path is not None else None,
        "sources": sources,
        "embeddings": embeddings_map,
        "n_embedded": len(vectors),
        "skipped_author_plates": skipped_author_plates,
    }
    return centroid, meta


_SLUG_SEP_RE = re.compile(r"[\s_-]+")
_RESERVED_SCORE_KEYS = frozenset(
    {
        "cos_auth",
        "cos_auth_max",
        "cos_base",
        "mae_base",
        "identity_status",
        "face_count",
        "det_score",
        "fail_reason",
    }
)
_PATH_KEYS = ("path", "still_path", "image", "file")


def _normalize_slug(value: Any) -> str:
    """Normalize a character slug for comparison (lower, separators to ``_``)."""
    return _SLUG_SEP_RE.sub("_", str(value).strip().lower()).strip("_")


def _normalize_path_text(text: str) -> str:
    """Normalize a path string for conflict comparison only."""
    return text.replace("\\", "/").strip().lower()


def _item_path_text(item: Any) -> str:
    """Return the original non-blank path string for an item (ADR 0050).

    Accepted mapping keys, in precedence order: ``path`` > ``still_path``
    > ``image`` > ``file``. Only non-blank ``str``/``Path`` values count;
    anything else (lists, bools, numbers, NUL bytes) fails loud.
    """
    if isinstance(item, str):
        if not item.strip():
            raise ValueError(f"item path must be a non-blank string, got {item!r}")
        if "\x00" in item:
            raise ValueError("item path contains a NUL byte")
        return item
    if isinstance(item, Path):
        text = str(item)
        if not text.strip():
            raise ValueError(f"item path must be a non-blank string, got {item!r}")
        if "\x00" in text:
            raise ValueError("item path contains a NUL byte")
        return text
    if isinstance(item, Mapping):
        candidates: list[tuple[str, str]] = []
        for key in _PATH_KEYS:
            raw = item.get(key)
            if raw is None or isinstance(raw, bool):
                continue
            if isinstance(raw, Path):
                text = str(raw)
            elif isinstance(raw, str):
                text = raw
            else:
                continue
            if not text.strip():
                continue
            if "\x00" in text:
                raise ValueError(f"item path for {key!r} contains a NUL byte")
            candidates.append((key, text))
        if not candidates:
            raise ValueError(
                "item is missing an image path "
                "(expected one of 'path', 'still_path', 'image', 'file'): "
                f"{item!r}"
            )
        distinct = {_normalize_path_text(text) for _, text in candidates}
        if len(distinct) > 1:
            detail = ", ".join(f"{key}={text!r}" for key, text in candidates)
            raise ValueError(f"item has conflicting image paths: {detail}")
        return candidates[0][1]
    raise ValueError(
        "item is missing an image path "
        "(expected one of 'path', 'still_path', 'image', 'file'): "
        f"{item!r}"
    )


def _item_path(item: Any) -> Path:
    """Resolve a candidate still path from an item (ADR 0050).

    Accepted mapping keys, in precedence order: ``path`` > ``still_path``
    > ``image`` > ``file``. When two or more of these keys hold non-empty
    values that disagree (compared normalized: ``\\`` to ``/``, stripped,
    lowercased), this fails loud with ``ValueError``.
    """
    return Path(_item_path_text(item).strip())


def _select_character_entries(
    entries: list[tuple[Any, Path, str]],
    character_key: str | None,
) -> list[tuple[Any, Path, str]]:
    """Filter multi-slug manifests to the requested character (H2 safety).

    Single-slug or slug-less lists pass through unchanged. When two or more
    distinct normalized slugs appear, ``character_key`` is required and only
    matching rows are scored, so one character is never scored against
    another character's centroid.
    """
    slugs: set[str] = set()
    for item, _, _ in entries:
        if isinstance(item, Mapping):
            raw = item.get("slug")
            if raw is not None and str(raw).strip():
                slugs.add(_normalize_slug(raw))
    if len(slugs) <= 1:
        return entries
    if character_key is None or not str(character_key).strip():
        raise ValueError(
            "items span multiple characters "
            f"({', '.join(sorted(slugs))}); "
            "pass --character-key / character_key to select one"
        )
    want = _normalize_slug(character_key)
    selected = [
        entry
        for entry in entries
        if isinstance(entry[0], Mapping)
        and entry[0].get("slug") is not None
        and str(entry[0].get("slug")).strip()
        and _normalize_slug(entry[0].get("slug")) == want
    ]
    if not selected:
        raise ValueError(
            f"no items match character_key={character_key!r} "
            f"(slugs: {', '.join(sorted(slugs))})"
        )
    return selected


def _resolve_and_select(
    items: Sequence[Any],
    character_key: str | None,
) -> list[tuple[Any, Path, str]]:
    """Resolve every item path, then apply multi-slug character selection."""
    entries: list[tuple[Any, Path, str]] = [
        (item, _item_path(item), _item_path_text(item)) for item in items
    ]
    return _select_character_entries(entries, character_key)


def _item_id(item: Any, path: Path) -> str:
    if isinstance(item, Mapping) and item.get("id"):
        return str(item["id"])
    return path.name


def make_insightface_embedder(
    *,
    device: str = "cpu",
    model_name: str = DEFAULT_MODEL_NAME,
    root: Path | str | None = None,
    det_size: tuple[int, int] = (640, 640),
) -> EmbedFn:
    """Build a lazy InsightFace embedder. Imported only when the CLI needs it."""
    providers = resolve_providers(device)
    insight_root = Path(root) if root is not None else DEFAULT_INSIGHTFACE_ROOT
    from insightface.app import FaceAnalysis
    import cv2
    from PIL import Image

    app = FaceAnalysis(name=model_name, root=str(insight_root), providers=providers)
    ctx_id = 0 if providers and providers[0] == "CUDAExecutionProvider" else -1
    app.prepare(ctx_id=ctx_id, det_size=det_size)

    def embed(path: Path) -> np.ndarray | None:
        embed.last_diag = _empty_embed_diag()
        image_path = Path(path)
        if is_ftyp_video(image_path):
            embed.last_diag = {
                "face_count": None,
                "det_score": None,
                "fail_reason": "ftyp_video",
                "error": True,
            }
            return None
        try:
            with Image.open(image_path) as image:
                rgb = np.asarray(image.convert("RGB"), dtype=np.uint8)
        except Exception:
            embed.last_diag = {
                "face_count": None,
                "det_score": None,
                "fail_reason": "unreadable_image",
                "error": True,
            }
            return None
        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        faces = app.get(bgr)
        face_count = 0 if not faces else len(faces)
        if not faces:
            embed.last_diag = {
                "face_count": 0,
                "det_score": None,
                "fail_reason": "no_face",
                "error": False,
            }
            return None
        face = max(faces, key=lambda item: (item.bbox[2] - item.bbox[0]) * (item.bbox[3] - item.bbox[1]))
        embedding = getattr(face, "normed_embedding", None)
        if embedding is None:
            embedding = getattr(face, "embedding", None)
        vector = _as_vector(embedding)
        det_score = _finite_or_none(getattr(face, "det_score", None))
        if vector is None:
            embed.last_diag = {
                "face_count": face_count,
                "det_score": det_score,
                "fail_reason": "missing_embedding",
                "error": True,
            }
            return None
        embed.last_diag = {
            "face_count": face_count,
            "det_score": det_score,
            "fail_reason": None,
            "error": False,
        }
        return vector

    embed.last_diag = _empty_embed_diag()
    return embed


def evaluate_images(
    author_dir: Path | str,
    items: Sequence[Any],
    *,
    base_image: Path | str | None = None,
    cache_dir: Path | str | None = None,
    embed_fn: EmbedFn | None = None,
    device: str = "cpu",
    character_key: str | None = None,
    model_name: str | None = None,
    model_root: Path | str | None = None,
) -> dict[str, Any]:
    """Score ``items`` against the author centroid.

    Each row always includes ``cos_auth``. ``cos_auth_max`` is filled when at
    least one author embedding exists. ``cos_base`` and ``mae_base`` are filled
    when ``base_image`` is provided.
    """
    resolved_model = model_name if model_name is not None else DEFAULT_MODEL_NAME
    resolved_root = model_root if model_root is not None else DEFAULT_INSIGHTFACE_ROOT
    providers = resolve_providers(device)
    entries = _resolve_and_select(items, character_key)
    if embed_fn is None:
        embed_fn = make_insightface_embedder(
            device=device,
            model_name=resolved_model,
            root=resolved_root,
        )
    root = Path(author_dir)
    centroid, meta = compute_or_load_centroid_record(
        root,
        embed_fn=embed_fn,
        cache_dir=cache_dir,
        character_key=character_key,
        model_name=resolved_model,
        model_root=resolved_root,
        providers=providers,
    )
    author_vectors = [
        vec for vec in meta.get("embeddings", {}).values() if _as_vector(vec) is not None
    ]
    base_path = Path(base_image) if base_image is not None else None
    base_emb = _embed_path(embed_fn, base_path) if base_path is not None else None

    rows: list[dict[str, Any]] = []
    for item, path, original in entries:
        if is_ftyp_video(path):
            embedding, diag = None, {
                "face_count": None,
                "det_score": None,
                "fail_reason": "ftyp_video",
                "error": True,
            }
        else:
            embedding, diag = _embed_path_detailed(embed_fn, path)
        cos_auth = cosine_similarity(embedding, centroid)
        row: dict[str, Any] = {
            "id": _item_id(item, path),
            "path": original,
            "cos_auth": cos_auth,
        }
        if author_vectors:
            sims = [
                sim
                for sim in (cosine_similarity(embedding, author) for author in author_vectors)
                if sim is not None
            ]
            row["cos_auth_max"] = max(sims) if sims else None
        if base_path is not None:
            row["cos_base"] = cosine_similarity(embedding, base_emb)
            row["mae_base"] = mae_rgb(path, base_path)
        if isinstance(item, Mapping):
            for key, value in item.items():
                if (
                    key not in row
                    and key not in _PATH_KEYS
                    and key not in _RESERVED_SCORE_KEYS
                ):
                    row[key] = value
        row.update(_candidate_identity_fields(embedding, cos_auth, diag))
        rows.append(row)

    skipped = meta.get("skipped_author_plates")
    if not isinstance(skipped, list):
        skipped = []
    n_author_embedded = int(meta.get("n_embedded") or 0)
    sources = meta.get("sources") or []
    report: dict[str, Any] = {
        "schema": "rly.identity_eval.v1",
        "author_dir": str(root),
        "character_key": character_key,
        "device": device,
        "providers": providers,
        "cache_hit": bool(meta.get("cache_hit")),
        "cache_key": meta.get("cache_key"),
        "n_author_embedded": n_author_embedded,
        "centroid_norm": float(np.linalg.norm(centroid)),
        "base_image": str(base_path) if base_path is not None else None,
        "rows": rows,
    }
    if n_author_embedded < len(sources) or skipped:
        report["skipped_author_plates"] = skipped
    return report


def _load_items(items_json: Path | None, images: Iterable[str]) -> list[Any]:
    loaded: list[Any] = []
    if items_json is not None:
        payload = json.loads(Path(items_json).read_text(encoding="utf-8-sig"))
        if (
            isinstance(payload, dict)
            and "items" in payload
            and "stills" in payload
        ):
            raise ValueError(
                "--items-json must not contain both 'items' and 'stills'"
            )
        if isinstance(payload, list):
            loaded.extend(payload)
        elif isinstance(payload, dict) and isinstance(payload.get("items"), list):
            loaded.extend(payload["items"])
        elif isinstance(payload, dict) and isinstance(payload.get("stills"), list):
            # ADR 0050: hub stills envelope; unwrapped like "items".
            loaded.extend(payload["stills"])
        else:
            raise ValueError(
                "--items-json must be a list or an object with an 'items' "
                "or 'stills' list"
            )
    for image in images:
        loaded.append(image)
    if not loaded:
        raise ValueError("provide --image and/or --items-json")
    return loaded


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--author-dir", required=True, type=Path)
    parser.add_argument("--image", action="append", default=[], help="Candidate still (repeatable)")
    parser.add_argument("--items-json", type=Path, default=None)
    parser.add_argument("--base-image", type=Path, default=None)
    parser.add_argument("--cache-dir", type=Path, default=None)
    parser.add_argument("--character-key", default=None)
    parser.add_argument("--device", choices=DEVICE_CHOICES, default="cpu")
    parser.add_argument("--insightface-root", type=Path, default=None)
    parser.add_argument("--model-name", default=DEFAULT_MODEL_NAME)
    parser.add_argument("--output-json", type=Path, default=None)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        author_dir = Path(args.author_dir)
        if not author_dir.is_dir():
            raise FileNotFoundError(f"author dir not found: {author_dir}")
        items = _load_items(args.items_json, args.image)
        _resolve_and_select(items, args.character_key)
        embed_fn = make_insightface_embedder(
            device=args.device,
            model_name=args.model_name,
            root=args.insightface_root,
        )
        report = evaluate_images(
            author_dir,
            items,
            base_image=args.base_image,
            cache_dir=args.cache_dir,
            embed_fn=embed_fn,
            device=args.device,
            character_key=args.character_key,
            model_name=args.model_name,
            model_root=args.insightface_root,
        )
        text = dumps_strict(report)
        if args.output_json is not None:
            atomic_write_json(args.output_json, report)
        else:
            sys.stdout.write(text)
            sys.stdout.write("\n")
        return 0
    except (
        ModuleNotFoundError,
        FileNotFoundError,
        json.JSONDecodeError,
        ValueError,
        OSError,
        RuntimeError,
    ) as exc:
        message = str(exc).splitlines()[0] if str(exc) else exc.__class__.__name__
        sys.stderr.write(f"{message}\n")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
