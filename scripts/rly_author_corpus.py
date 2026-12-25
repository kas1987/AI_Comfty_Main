#!/usr/bin/env python3
"""Offline CPU harvester for the RLY author corpus projection (ADR 0044).

Pure-stdlib + lazy PIL extractor that harvests:
1. Local ``RLY_Thot/*/author/*`` embedded PNG/EXIF/XMP metadata
   (``parameters``, ``so_loader_core_*``, ``so_prompt_core_*``,
   ``so_generation_info``, ComfyUI ``workflow`` and ``prompt`` graphs),
   regardless of disguised ``.jpg`` extensions;
2. Local ``*.metadata.json`` Civitai showcase fields, selecting the canonical
   metadata file via ``Path(character_json["lora"]).stem + ".metadata.json"``
   when present;
3. Strict 1-based stem + ``(width, height)`` Civitai slot pairing (preserving
   both unpaired local stills and unmatched ``civitai_only`` slots without
   naive-zip mispairing).

Outputs an atomic ``STRICT`` SQLite projection matching
``docs/rly/schema/rly_author_corpus_v1.sql``, optional strict JSON summary
(``allow_nan=False``), and optional ``--backfill-txt`` sidecar writing for
unmatched (``dim_mismatch`` / ``extra_beyond_civitai``) local stills with
genuine embedded prompts only (ADR-0044 Q3; OFF by default). Contract:
``--backfill-txt`` + ``--dry-run`` counts candidates/skipped-existing but
writes nothing; without ``--dry-run`` it writes only those candidates, and
existing ``.txt`` files are kept unless ``--overwrite`` is also given.

Zero network calls, zero GPU imports at top level, zero mutations to live
media, ``character.json``, ``*.metadata.json``, or ADR 0030 files.
``--backfill-txt`` stays read-only on the media vault unless
``--allow-vault-write`` is also passed; hub-shelf backfill is unchanged.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import struct
import sys
import tempfile
from typing import Any
import zlib

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import rly_cast_paths as cast_paths  # noqa: E402

DEFAULT_ROOT = REPO_ROOT / "Models" / "loras" / "Krea2" / "characters" / "RLY_Thot"
DEFAULT_SCHEMA = REPO_ROOT / "docs" / "rly" / "schema" / "rly_author_corpus_v1.sql"
DEFAULT_DB = REPO_ROOT / ".80_DBs" / "rly_author_corpus" / "rly_author_corpus.db"

SCHEMA_VERSION = "rly.author_corpus.v1"
MAX_CHUNK_BYTES = 4 * 1024 * 1024  # 4 MiB cap per text chunk / JSON payload
MAX_JSON_FIELD_BYTES = 4 * 1024 * 1024
MAX_IMAGE_FILE_BYTES = 64 * 1024 * 1024  # skip PIL/cv2 decode of huge files
MAX_IMAGE_PIXELS_LIMIT = 50_000_000  # header dimension gate before decode
MAX_PNG_CHUNKS = 10_000  # chunk-count budget for the PNG walk
MAX_PNG_TOTAL_BYTES = 64 * 1024 * 1024  # summed chunk-length budget
BACKFILL_MATCH_STATUSES = frozenset({"dim_mismatch", "extra_beyond_civitai"})

IMAGE_SUFFIXES = frozenset({".jpg", ".jpeg", ".png", ".webp"})
JPEG_SUFFIXES = frozenset({".jpg", ".jpeg"})
VIDEO_SUFFIXES = frozenset({".mp4", ".m4v", ".mov", ".webm"})

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
JPEG_SIGNATURE = b"\xff\xd8\xff"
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

PROMPT_PRIORITY = (
    "so_prompt_core",
    "civitai_slot",
    "png_parameters",
    "exif_parameters",
    "comfy_prompt_graph",
)
RECIPE_PRIORITY = (
    "so_loader_core",
    "civitai_meta",
    "png_parameters",
    "comfy_prompt_graph",
    "comfy_workflow_graph",
)
EMBEDDED_BACKFILL_SOURCES = frozenset(
    {
        "so_prompt_core",
        "png_parameters",
        "exif_parameters",
        "comfy_prompt_graph",
    }
)

_HEX_COLOR_RE = re.compile(r"#[0-9A-Fa-f]{6}\b")
_HEADROOM_RE = re.compile(r"\bheadroom\b", re.IGNORECASE)
_HADOW_RE = re.compile(r"\bhadow\b", re.IGNORECASE)
_STRIPPED_BEFORE_COMMA_RE = re.compile(
    r"\b(?:with|of|and|in|a|the)\s*,", re.IGNORECASE
)
_SPACE_BEFORE_PUNCT_RE = re.compile(r"\s+[,.;:!?]")
_FILENAME_TRIGGER_RE = re.compile(r"trigger-([A-Za-z0-9_]+)", re.IGNORECASE)
_LORA_TAG_RE = re.compile(r"<lora:([^:>]+)(?::([^:>]+))?(?::[^>]+)?>", re.IGNORECASE)
_SIZE_RE = re.compile(r"^\s*(\d+)\s*[xX×]\s*(\d+)\s*$")
_STEPS_LINE_RE = re.compile(r"(?:^|\n)[ \t]*Steps[ \t]*:")
_NEG_PROMPT_RE = re.compile(r"(?:^|\n)[ \t]*Negative prompt[ \t]*:[ \t]*", re.IGNORECASE)
_INT_STR_RE = re.compile(r"^[+-]?\d+$")

_PROMPT_NODE_TYPES = frozenset({"CLIPTextEncode", "CLIPTextEncodeSDXL", "CLIPTextEncodeFlux"})
_STRING_NODE_TYPES = frozenset(
    {
        "PrimitiveString",
        "PrimitiveStringMultiline",
        "StringConstant",
        "StringConstantMultiline",
        "Text Multiline",
        "Note",
        "ShowText|pysssss",
        "CR Text",
    }
)
_SAMPLER_NODE_TYPES = frozenset({"KSampler", "KSamplerAdvanced"})
_LORA_NODE_TYPES = frozenset({"LoraLoader", "LoraLoaderModelOnly", "Power Lora Loader (rgthree)"})
_SHIFT_NODE_TYPES = frozenset({"ModelSamplingAuraFlow", "ModelSamplingSD3", "ModelSamplingFlux"})


# ---------------------------------------------------------------------------
# Strict helpers (numerics, containment, JSON, magic bytes)
# ---------------------------------------------------------------------------


def _safe_int(value: Any) -> int | None:
    """Parse integer strictly, rejecting ``bool``, ``NaN``, ``Inf``, and junk."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if not math.isfinite(value) or not value.is_integer():
            return None
        return int(value)
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        if _INT_STR_RE.match(text):
            try:
                return int(text, 10)
            except ValueError:
                return None
        return None
    return None


def _safe_float(value: Any) -> float | None:
    """Parse finite float strictly, rejecting ``bool``, ``NaN``, ``Inf``, and junk."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        fval = float(value)
        return fval if math.isfinite(fval) else None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            fval = float(text)
        except ValueError:
            return None
        return fval if math.isfinite(fval) else None
    return None


def _clean_str(value: Any, *, max_bytes: int = MAX_JSON_FIELD_BYTES) -> str | None:
    if value is None or isinstance(value, (bool, dict, list)):
        return None
    text = str(value).strip()
    if not text:
        return None
    encoded = text.encode("utf-8", errors="replace")
    if len(encoded) > max_bytes:
        return None
    return text


def _sanitize_json_value(value: Any) -> Any:
    """Convert non-finite floats to ``None`` so ``allow_nan=False`` succeeds."""
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, bool) or value is None or isinstance(value, (int, str)):
        return value
    if isinstance(value, list):
        return [_sanitize_json_value(item) for item in value]
    if isinstance(value, tuple):
        return [_sanitize_json_value(item) for item in value]
    if isinstance(value, dict):
        return {str(k): _sanitize_json_value(v) for k, v in value.items()}
    return str(value)


def _json_dumps_strict(value: Any, *, max_bytes: int = MAX_JSON_FIELD_BYTES) -> str | None:
    sanitized = _sanitize_json_value(value)
    text = json.dumps(sanitized, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    if len(text.encode("utf-8", errors="replace")) > max_bytes:
        return None
    return text


def _reject_json_constant(value: str) -> Any:
    raise ValueError(f"non-finite JSON constant not allowed: {value}")


def _safe_json_loads(text: Any, *, max_bytes: int = MAX_JSON_FIELD_BYTES) -> Any:
    if not isinstance(text, str):
        return None
    if len(text.encode("utf-8", errors="replace")) > max_bytes:
        return None
    try:
        return json.loads(text, parse_constant=_reject_json_constant)
    except (ValueError, TypeError, RecursionError):
        return None


def _read_bounded_json_file(path: Path, *, max_bytes: int = MAX_JSON_FIELD_BYTES) -> dict[str, Any] | None:
    try:
        st = path.stat()
        if st.st_size > max_bytes:
            return None
        raw = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    parsed = _safe_json_loads(raw, max_bytes=max_bytes)
    return parsed if isinstance(parsed, dict) else None


def _is_contained(path: Path, root_resolved: Path) -> bool:
    """Return True iff ``path`` resolves inside ``root_resolved``."""
    try:
        resolved = path.resolve()
    except (OSError, ValueError, RuntimeError):
        return False
    return resolved.is_relative_to(root_resolved)


def _author_slug_for_card(char_json: dict[str, Any] | None, char_dir: Path) -> str:
    """Prefer a safe card slug; otherwise normalize the shelf folder name."""
    raw = _clean_str((char_json or {}).get("slug"))
    if raw:
        candidate = raw.strip().lower()
        if cast_paths.is_safe_slug(candidate):
            return candidate
    return re.sub(r"[\s_-]+", "_", char_dir.name.strip().lower())


def _harvest_rel_path(
    file_path: Path,
    root_resolved: Path,
    containment_root: Path,
    *,
    author_slug: str,
    author_in_vault: bool,
) -> str:
    """Keep shelf-relative paths; vault files use ``vault:{slug}/{name}``."""
    resolved = file_path.resolve()
    if author_in_vault:
        if not cast_paths.is_safe_slug(author_slug):
            raise cast_paths.CastPathError(
                f"vault rel_path requires a safe slug, got {author_slug!r}"
            )
        return f"vault:{author_slug}/{resolved.name}"
    try:
        return resolved.relative_to(root_resolved).as_posix()
    except ValueError:
        return resolved.relative_to(containment_root).as_posix()


def _author_dir_is_media_vault(author_dir: Path) -> bool:
    """True when ``author_dir`` resolves strictly inside ``media_author_root()``.

    Propagates ``CastPathError`` when media-root membership cannot be proved,
    so ``--backfill-txt`` cannot treat an unknown vault as a writable shelf.
    """
    media_root = cast_paths.media_author_root()
    if media_root is None:
        return False
    try:
        resolved_author = Path(author_dir).resolve()
        resolved_media = media_root.resolve()
    except OSError as exc:
        raise cast_paths.CastPathError(
            f"cannot prove vault membership for {author_dir}: {exc}"
        ) from exc
    return resolved_author != resolved_media and resolved_author.is_relative_to(resolved_media)


def sniff_magic_format(path: Path) -> tuple[str, bool]:
    """Return ``(detected_format, is_ftyp_video)`` by inspecting magic bytes."""
    try:
        with path.open("rb") as handle:
            header = handle.read(16)
    except OSError:
        return "unreadable", False
    if header.startswith(PNG_SIGNATURE):
        return "png", False
    if header.startswith(JPEG_SIGNATURE):
        return "jpeg", False
    if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return "webp", False
    if len(header) >= 12 and header[4:8] == b"ftyp":
        is_video = header[8:12] in FTYP_VIDEO_BRANDS
        return ("ftyp_video" if is_video else "ftyp_other"), is_video
    if len(header) >= 8 and header[4:8] == b"ftyp":
        return "ftyp_other", False
    return "unknown", False


def _bounded_zlib_decompress(payload: bytes, max_bytes: int = MAX_CHUNK_BYTES) -> bytes | None:
    try:
        decompressor = zlib.decompressobj()
        out = decompressor.decompress(payload, max_bytes + 1)
        if len(out) > max_bytes or not decompressor.eof:
            return None
        return out
    except zlib.error:
        return None


# ---------------------------------------------------------------------------
# Pure-stdlib PNG chunk reader + lazy PIL EXIF/size helpers
# ---------------------------------------------------------------------------


def _read_png_chunks(path: Path) -> tuple[dict[str, str], bytes | None, tuple[int, int] | None, bool]:
    """Read PNG text chunks, raw eXIf bytes, IHDR size, and XMP presence safely."""
    texts: dict[str, str] = {}
    exif_bytes: bytes | None = None
    ihdr_size: tuple[int, int] | None = None
    has_xmp = False
    chunk_count = 0
    total_chunk_bytes = 0
    try:
        with path.open("rb") as fh:
            if fh.read(8) != PNG_SIGNATURE:
                return texts, exif_bytes, ihdr_size, has_xmp
            while True:
                chunk_count += 1
                if chunk_count > MAX_PNG_CHUNKS:
                    break
                hdr = fh.read(8)
                if len(hdr) < 8:
                    break
                length, chunk_type = struct.unpack(">I4s", hdr)
                if chunk_type == b"IEND":
                    break
                total_chunk_bytes += int(length)
                if total_chunk_bytes > MAX_PNG_TOTAL_BYTES:
                    break
                if length > MAX_CHUNK_BYTES:
                    fh.seek(length + 4, os.SEEK_CUR)
                    continue
                data = fh.read(length)
                if len(data) < length:
                    break
                fh.seek(4, os.SEEK_CUR)  # CRC
                if chunk_type == b"IHDR" and length >= 8:
                    w, h = struct.unpack(">II", data[:8])
                    if w > 0 and h > 0:
                        ihdr_size = (w, h)
                elif chunk_type == b"tEXt":
                    sep = data.find(b"\x00")
                    if sep > 0:
                        key = data[:sep].decode("latin-1", errors="replace")
                        val = data[sep + 1 :].decode("utf-8", errors="replace")
                        if key == "XML:com.adobe.xmp":
                            has_xmp = True
                        texts[key] = val
                elif chunk_type == b"zTXt":
                    sep = data.find(b"\x00")
                    if sep > 0 and sep + 2 <= len(data) and data[sep + 1] == 0:
                        key = data[:sep].decode("latin-1", errors="replace")
                        raw = _bounded_zlib_decompress(data[sep + 2 :])
                        if raw is not None:
                            val = raw.decode("utf-8", errors="replace")
                            if key == "XML:com.adobe.xmp":
                                has_xmp = True
                            texts[key] = val
                elif chunk_type == b"iTXt":
                    sep = data.find(b"\x00")
                    if sep <= 0 or sep + 3 > len(data):
                        continue
                    key = data[:sep].decode("latin-1", errors="replace")
                    comp_flag = data[sep + 1]
                    comp_method = data[sep + 2]
                    rest = data[sep + 3 :]
                    lang_end = rest.find(b"\x00")
                    if lang_end < 0:
                        continue
                    trans_end = rest.find(b"\x00", lang_end + 1)
                    if trans_end < 0:
                        continue
                    payload = rest[trans_end + 1 :]
                    if comp_flag == 1:
                        if comp_method != 0:
                            continue
                        raw = _bounded_zlib_decompress(payload)
                        if raw is None:
                            continue
                        val = raw.decode("utf-8", errors="replace")
                    else:
                        val = payload.decode("utf-8", errors="replace")
                    if key == "XML:com.adobe.xmp":
                        has_xmp = True
                    texts[key] = val
                elif chunk_type == b"eXIf":
                    exif_bytes = data
    except (OSError, struct.error):
        pass
    return texts, exif_bytes, ihdr_size, has_xmp


def _decode_exif_user_comment(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        text = value.replace("\x00", "").strip()
        return text if text and len(text.encode("utf-8", errors="replace")) <= MAX_CHUNK_BYTES else None
    if isinstance(value, bytes):
        if len(value) > MAX_CHUNK_BYTES:
            return None
        prefix = value[:8]
        if prefix == b"UNICODE\x00":
            body = value[8:]
            for enc in ("utf-16-be", "utf-16-le", "utf-8"):
                try:
                    decoded = body.decode(enc).replace("\x00", "").strip()
                    if decoded:
                        return decoded
                except UnicodeDecodeError:
                    continue
            return None
        if prefix == b"ASCII\x00\x00\x00":
            decoded = value[8:].decode("utf-8", errors="replace").replace("\x00", "").strip()
            return decoded or None
        decoded = value.decode("utf-8", errors="replace").replace("\x00", "").strip()
        return decoded or None
    return None


def _extract_exif_fields(exif_bytes: bytes | None, pil_exif: Any = None) -> tuple[bool, str | None]:
    """Extract ``(has_exif, exif_parameters_text)`` from raw eXIf bytes or PIL Exif."""
    exif_obj = pil_exif
    has_exif = bool(exif_bytes)
    if exif_obj is None and exif_bytes:
        try:
            from PIL import Image

            loaded = Image.Exif()
            loaded.load(exif_bytes)
            exif_obj = loaded
        except Exception:
            exif_obj = None
    if exif_obj is not None:
        try:
            if len(exif_obj) > 0:
                has_exif = True
            for tag in (37510, 270):  # UserComment, ImageDescription
                raw = exif_obj.get(tag)
                text = _decode_exif_user_comment(raw)
                if text:
                    return True, text
        except Exception:
            pass
    return has_exif, None


def _read_image_metadata(
    path: Path,
    detected_format: str,
) -> dict[str, Any]:
    """Inspect a local still and return dimensions, embedded chunks, and flags."""
    result: dict[str, Any] = {
        "width": None,
        "height": None,
        "texts": {},
        "exif_text": None,
        "has_exif": False,
        "has_xmp": False,
    }
    exif_bytes: bytes | None = None
    if detected_format == "png":
        texts, exif_bytes, ihdr_size, has_xmp = _read_png_chunks(path)
        result["texts"] = texts
        result["has_xmp"] = has_xmp
        if ihdr_size:
            result["width"], result["height"] = ihdr_size
        has_exif, exif_text = _extract_exif_fields(exif_bytes)
        result["has_exif"] = has_exif
        result["exif_text"] = exif_text

    # Lazy PIL open for authoritative size, JPEG/WebP EXIF/XMP, and fallback.
    # File-size gate first so crafted huge files never reach a full decode;
    # header dimensions are checked before any pixel data is decoded, and
    # PIL's global MAX_IMAGE_PIXELS is never mutated.
    try:
        if path.stat().st_size > MAX_IMAGE_FILE_BYTES:
            return result
    except OSError:
        return result
    try:
        from PIL import Image

        with Image.open(path) as im:
            w, h = im.size
            if w > 0 and h > 0:
                if int(w) * int(h) > MAX_IMAGE_PIXELS_LIMIT:
                    return result
                result["width"], result["height"] = int(w), int(h)
            info = im.info or {}
            if isinstance(info.get("xmp"), (str, bytes)) or "XML:com.adobe.xmp" in info:
                result["has_xmp"] = True
            if detected_format != "png":
                # Also grab any text keys PIL surfaces for webp/jpeg.
                for k, v in info.items():
                    if k in ("parameters", "workflow", "prompt") and isinstance(v, str):
                        if len(v.encode("utf-8", errors="replace")) <= MAX_CHUNK_BYTES:
                            result["texts"].setdefault(k, v)
                pil_exif = None
                try:
                    pil_exif = im.getexif()
                except Exception:
                    pil_exif = None
                has_exif, exif_text = _extract_exif_fields(info.get("exif"), pil_exif)
                if has_exif:
                    result["has_exif"] = True
                if exif_text and not result["exif_text"]:
                    result["exif_text"] = exif_text
            elif not result["exif_text"] and "exif" in info:
                raw_ex = info.get("exif")
                has_exif, exif_text = _extract_exif_fields(
                    raw_ex if isinstance(raw_ex, bytes) else None
                )
                if has_exif:
                    result["has_exif"] = True
                if exif_text:
                    result["exif_text"] = exif_text
    except Exception:
        pass
    return result


def _compute_laplacian_var(path: Path) -> float | None:
    """Optional CPU Laplacian variance via lazy ``cv2`` + ``numpy`` import."""
    try:
        if path.stat().st_size > MAX_IMAGE_FILE_BYTES:
            return None
    except OSError:
        return None
    try:
        import cv2
        import numpy as np
    except Exception:
        return None
    try:
        data = np.fromfile(str(path), dtype=np.uint8)
        if data.size == 0 or data.size > MAX_IMAGE_FILE_BYTES:
            return None
        gray = cv2.imdecode(data, cv2.IMREAD_GRAYSCALE)
        if gray is None or gray.size > MAX_IMAGE_PIXELS_LIMIT:
            return None
        return _safe_float(float(cv2.Laplacian(gray, cv2.CV_64F).var()))
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Prompt feature analysis & A1111 parameters parsing
# ---------------------------------------------------------------------------


def _is_workflow_placeholder(text: str) -> bool:
    stripped = text.strip().lower()
    if not stripped:
        return False
    if stripped in {"workflow attached.", "workflow attached"}:
        return True
    return "workflow attached" in stripped and len(stripped) < 40


def _compute_prompt_features(
    prompt_text: str,
    primary_trigger: str | None,
    trained_words: list[str],
) -> dict[str, Any]:
    lowered = prompt_text.lower()
    hex_tokens: list[str] = []
    seen_hex: set[str] = set()
    for tok in _HEX_COLOR_RE.findall(prompt_text):
        key = tok.lower()
        if key not in seen_hex:
            seen_hex.add(key)
            hex_tokens.append(tok)

    has_primary = 0
    if primary_trigger:
        pt = primary_trigger.strip()
        if pt:
            if pt.replace("_", "").isalnum():
                has_primary = int(
                    bool(re.search(rf"\b{re.escape(pt)}\b", prompt_text, re.IGNORECASE))
                )
            else:
                has_primary = int(pt.lower() in lowered)

    secondary = [w.strip() for w in trained_words[1:] if isinstance(w, str) and w.strip()]
    has_all_secondary = 1 if all(w.lower() in lowered for w in secondary) else 0

    flags: list[str] = []
    if "  " in prompt_text:
        flags.append("double_space")
    if _HADOW_RE.search(prompt_text):
        flags.append("hadow_typo")
    if _STRIPPED_BEFORE_COMMA_RE.search(prompt_text):
        flags.append("stripped_before_comma")
    if _SPACE_BEFORE_PUNCT_RE.search(prompt_text):
        flags.append("space_before_punct")
    if _is_workflow_placeholder(prompt_text):
        flags.append("workflow_placeholder")
    flags.sort()

    return {
        "word_count": len(prompt_text.split()),
        "char_count": len(prompt_text),
        "has_hex_color": int(bool(hex_tokens)),
        "hex_tokens_json": _json_dumps_strict(hex_tokens) or "[]",
        "has_primary_trigger": has_primary,
        "has_all_secondary": has_all_secondary,
        "has_headroom_term": int(bool(_HEADROOM_RE.search(prompt_text))),
        "artifact_flags_json": _json_dumps_strict(flags) or "[]",
    }


def _parse_kv_footer(footer: str) -> dict[str, str]:
    """Parse A1111 footer ``Key: value, Key2: "a, b", Hashes: {...}`` safely."""
    pairs: dict[str, str] = {}
    items: list[str] = []
    buf: list[str] = []
    in_quote = False
    brace_depth = 0
    bracket_depth = 0
    escape = False

    for ch in footer:
        if escape:
            buf.append(ch)
            escape = False
            continue
        if ch == "\\" and in_quote:
            buf.append(ch)
            escape = True
            continue
        if ch == '"':
            in_quote = not in_quote
            buf.append(ch)
            continue
        if not in_quote:
            if ch == "{":
                brace_depth += 1
            elif ch == "}":
                brace_depth = max(0, brace_depth - 1)
            elif ch == "[":
                bracket_depth += 1
            elif ch == "]":
                bracket_depth = max(0, bracket_depth - 1)
            elif ch == "," and brace_depth == 0 and bracket_depth == 0:
                items.append("".join(buf).strip())
                buf = []
                continue
        buf.append(ch)
    if buf:
        items.append("".join(buf).strip())

    for item in items:
        if ":" not in item:
            continue
        key, val = item.split(":", 1)
        key = key.strip()
        val = val.strip()
        if len(val) >= 2 and val[0] == '"' and val[-1] == '"':
            val = val[1:-1]
        if key:
            pairs[key] = val
    return pairs


def _parse_a1111_parameters(text: str) -> dict[str, Any]:
    """Parse A1111/Comfy/Krea2 ``parameters`` into prompt, negative, recipe, loras."""
    out: dict[str, Any] = {
        "positive": None,
        "negative": None,
        "kv": {},
        "loras": [],
    }
    if not text or not text.strip():
        return out

    footer_matches = list(_STEPS_LINE_RE.finditer(text))
    if footer_matches:
        split_at = footer_matches[-1].start()
        body = text[:split_at].strip()
        footer = text[split_at:].strip()
        out["kv"] = _parse_kv_footer(footer)
    else:
        body = text.strip()

    neg_match = _NEG_PROMPT_RE.search(body)
    if neg_match:
        positive = body[: neg_match.start()].strip()
        negative = body[neg_match.end() :].strip()
        out["positive"] = positive or None
        out["negative"] = negative or None
    else:
        out["positive"] = body or None

    kv = out["kv"]
    lora_hashes: dict[str, str] = {}
    lh_raw = kv.get("Lora hashes")
    if lh_raw:
        for chunk in lh_raw.split(","):
            if ":" in chunk:
                lname, lhash = chunk.rsplit(":", 1)
                lname = lname.strip()
                lhash = lhash.strip()
                if lname:
                    lora_hashes[lname] = lhash

    seen_lora: set[str] = set()
    for match in _LORA_TAG_RE.finditer(text):
        lname = match.group(1).strip()
        strength = _safe_float(match.group(2)) if match.group(2) else None
        key = lname.lower()
        seen_lora.add(key)
        lhash = lora_hashes.get(lname)
        if lhash is None:
            for k, v in lora_hashes.items():
                if k.lower() == key or Path(k).stem.lower() == Path(lname).stem.lower():
                    lhash = v
                    break
        out["loras"].append(
            {
                "role": "unknown",
                "name_or_file": lname,
                "civitai_version_id": None,
                "lora_hash": lhash,
                "strength": strength,
                "resource_type": "lora",
            }
        )
    for lname, lhash in lora_hashes.items():
        if lname.lower() not in seen_lora:
            out["loras"].append(
                {
                    "role": "unknown",
                    "name_or_file": lname,
                    "civitai_version_id": None,
                    "lora_hash": lhash,
                    "strength": None,
                    "resource_type": "lora",
                }
            )
    return out


def _recipe_from_kv(kv: dict[str, str], source: str) -> dict[str, Any] | None:
    if not kv:
        return None
    size_text = _clean_str(kv.get("Size"))
    return {
        "recipe_source": source,
        "model_name": _clean_str(kv.get("Model")),
        "model_hash": _clean_str(kv.get("Model hash")),
        "weight_dtype": _clean_str(kv.get("Weight dtype")),
        "steps": _safe_int(kv.get("Steps")),
        "cfg_scale": _safe_float(kv.get("CFG scale")),
        "sampler": _clean_str(kv.get("Sampler")),
        "scheduler": _clean_str(kv.get("Schedule type") or kv.get("Scheduler")),
        "denoise": _safe_float(kv.get("Denoising strength")),
        "model_shift": _safe_float(kv.get("Model shift")),
        "seed": _clean_str(kv.get("Seed")),
        "vae_name": _clean_str(kv.get("VAE")),
        "clip_name": _clean_str(kv.get("CLIP")),
        "size_text": size_text,
        "engine": _clean_str(kv.get("Engine")),
        "raw_json": _json_dumps_strict(kv),
    }


# ---------------------------------------------------------------------------
# so_loader_core_* / so_prompt_core_* / so_generation_info parser
# ---------------------------------------------------------------------------


def _decode_so_value(raw: str | None) -> Any:
    if raw is None:
        return None
    parsed = _safe_json_loads(raw)
    if parsed is not None:
        return parsed
    stripped = raw.strip()
    if len(stripped) >= 2 and stripped[0] == '"' and stripped[-1] == '"':
        return stripped[1:-1]
    return stripped


def _extract_so_payload(
    texts: dict[str, str],
    fallback_kv: dict[str, str],
) -> tuple[dict[str, Any] | None, dict[str, Any] | None, list[dict[str, Any]], bool]:
    """Return ``(prompt_dict, recipe_dict, lora_rows, has_so_loader)``."""
    has_so_loader = any(k.startswith("so_loader_core_") for k in texts)
    has_so_prompt = any(
        k.startswith("so_prompt_core_") or k == "so_generation_info" for k in texts
    )
    if not has_so_loader and not has_so_prompt:
        return None, None, [], False

    gen_info = _safe_json_loads(texts.get("so_generation_info"))
    gen_info = gen_info if isinstance(gen_info, dict) else {}

    # Prompt extraction
    pos_prompt: str | None = _clean_str(gen_info.get("positive_prompt"))
    neg_prompt: str | None = _clean_str(gen_info.get("negative_prompt"))
    if not pos_prompt:
        for key in ("so_prompt_core_resolved", "so_prompt_core_source_prompt", "so_prompt_core_final_prompt"):
            if key not in texts:
                continue
            val = _decode_so_value(texts[key])
            if isinstance(val, dict):
                for field in ("final_prompt", "assembled_prompt", "reusable_prompt", "source_prompt"):
                    cand = _clean_str(val.get(field))
                    if cand:
                        pos_prompt = cand
                        break
            else:
                cand = _clean_str(val)
                if cand:
                    pos_prompt = cand
            if pos_prompt:
                break

    prompt_dict: dict[str, Any] | None = None
    if pos_prompt:
        prompt_dict = {
            "prompt_source": "so_prompt_core",
            "prompt_text": pos_prompt,
            "negative_text": neg_prompt,
        }

    # LoRA rows
    lora_rows: list[dict[str, Any]] = []
    main_file = _clean_str(_decode_so_value(texts.get("so_loader_core_main_file")))
    main_strength = _safe_float(_decode_so_value(texts.get("so_loader_core_main_strength")))
    if main_file:
        lora_rows.append(
            {
                "usage_source": "so_loader_core",
                "role": "main",
                "name_or_file": main_file,
                "civitai_version_id": None,
                "lora_hash": None,
                "strength": main_strength,
                "resource_type": "lora",
            }
        )
    sec_raw = _decode_so_value(texts.get("so_loader_core_secondary_loras"))
    if isinstance(sec_raw, list):
        for entry in sec_raw:
            if isinstance(entry, dict):
                sfile = _clean_str(entry.get("file") or entry.get("name"))
                sstr = _safe_float(entry.get("strength"))
            else:
                sfile = _clean_str(entry)
                sstr = None
            if sfile:
                lora_rows.append(
                    {
                        "usage_source": "so_loader_core",
                        "role": "secondary",
                        "name_or_file": sfile,
                        "civitai_version_id": None,
                        "lora_hash": None,
                        "strength": sstr,
                        "resource_type": "lora",
                    }
                )

    # Recipe extraction
    recipe_dict: dict[str, Any] | None = None
    if has_so_loader:
        diff_model = _clean_str(_decode_so_value(texts.get("so_loader_core_diffusion_model")))
        weight_dtype = _clean_str(_decode_so_value(texts.get("so_loader_core_weight_dtype")))
        main_trigger = _clean_str(_decode_so_value(texts.get("so_loader_core_main_trigger")))
        gw = _safe_int(gen_info.get("width"))
        gh = _safe_int(gen_info.get("height"))
        size_text = (
            f"{gw}x{gh}"
            if (gw is not None and gh is not None)
            else _clean_str(fallback_kv.get("Size"))
        )
        raw_payload = {
            "diffusion_model": diff_model,
            "weight_dtype": weight_dtype,
            "main_file": main_file,
            "main_strength": main_strength,
            "main_trigger": main_trigger,
            "secondary_loras": sec_raw if isinstance(sec_raw, list) else None,
            "so_generation_info": {
                k: v for k, v in gen_info.items() if k not in ("positive_prompt", "negative_prompt")
            }
            if gen_info
            else None,
        }
        recipe_dict = {
            "recipe_source": "so_loader_core",
            "model_name": diff_model or _clean_str(fallback_kv.get("Model")),
            "model_hash": _clean_str(fallback_kv.get("Model hash")),
            "weight_dtype": weight_dtype,
            "steps": _safe_int(gen_info.get("steps"))
            if gen_info.get("steps") is not None
            else _safe_int(fallback_kv.get("Steps")),
            "cfg_scale": _safe_float(gen_info.get("cfg"))
            if gen_info.get("cfg") is not None
            else _safe_float(fallback_kv.get("CFG scale")),
            "sampler": _clean_str(gen_info.get("sampler_name")) or _clean_str(fallback_kv.get("Sampler")),
            "scheduler": _clean_str(gen_info.get("scheduler"))
            or _clean_str(fallback_kv.get("Schedule type") or fallback_kv.get("Scheduler")),
            "denoise": _safe_float(gen_info.get("denoise"))
            if gen_info.get("denoise") is not None
            else _safe_float(fallback_kv.get("Denoising strength")),
            "model_shift": _safe_float(gen_info.get("shift"))
            if gen_info.get("shift") is not None
            else _safe_float(fallback_kv.get("Model shift")),
            "seed": _clean_str(gen_info.get("seed_used")) or _clean_str(fallback_kv.get("Seed")),
            "vae_name": _clean_str(gen_info.get("vae_name")) or _clean_str(fallback_kv.get("VAE")),
            "clip_name": None,
            "size_text": size_text,
            "engine": "so_loader_core",
            "raw_json": _json_dumps_strict(raw_payload),
        }

    return prompt_dict, recipe_dict, lora_rows, has_so_loader


# ---------------------------------------------------------------------------
# ComfyUI workflow (GUI) & prompt (API) parsers
# ---------------------------------------------------------------------------


def _resolve_prompt_graph_text(
    graph: dict[str, Any],
    ref: Any,
    *,
    depth: int = 0,
    visited: set[str] | None = None,
) -> str | None:
    """Resolve text input through up to 5 link hops in a cycle-safe manner."""
    if depth > 5:
        return None
    if isinstance(ref, str):
        return _clean_str(ref)
    if not (isinstance(ref, list) and len(ref) >= 1 and isinstance(ref[0], (str, int))):
        return None
    nid = str(ref[0])
    seen = set() if visited is None else visited
    if nid in seen:
        return None
    seen.add(nid)
    node = graph.get(nid)
    if not isinstance(node, dict):
        return None
    inputs = node.get("inputs")
    if not isinstance(inputs, dict):
        return None
    ctype = str(node.get("class_type") or "")
    for key in ("value", "text", "string", "prompt", "text_g", "text_l"):
        if key in inputs:
            val = inputs[key]
            if isinstance(val, str) and val.strip():
                return val.strip()
            resolved = _resolve_prompt_graph_text(graph, val, depth=depth + 1, visited=seen)
            if resolved:
                return resolved
    if ctype in _STRING_NODE_TYPES:
        for val in inputs.values():
            if isinstance(val, str) and val.strip():
                return val.strip()
    return None


def _parse_comfy_prompt_graph(
    raw_text: str,
) -> tuple[list[dict[str, Any]], dict[str, Any] | None, dict[str, Any] | None, list[dict[str, Any]]]:
    """Parse ComfyUI API ``prompt`` dict into nodes, prompt, recipe, and loras."""
    parsed = _safe_json_loads(raw_text)
    if not isinstance(parsed, dict):
        return [], None, None, []

    nodes: list[dict[str, Any]] = []
    loras: list[dict[str, Any]] = []
    model_name = weight_dtype = vae_name = clip_name = sampler = scheduler = seed = None
    steps = None
    cfg_scale = denoise = model_shift = None
    pos_text = neg_text = None
    pos_ref = neg_ref = None

    for nid in sorted(parsed.keys(), key=lambda x: str(x)):
        node = parsed[nid]
        if not isinstance(node, dict):
            continue
        ctype = _clean_str(node.get("class_type"))
        if not ctype:
            continue
        inputs = node.get("inputs") if isinstance(node.get("inputs"), dict) else {}
        nodes.append(
            {
                "graph_source": "prompt",
                "node_id": str(nid),
                "node_type": ctype,
                "widgets_json": _json_dumps_strict(inputs),
            }
        )
        if ctype == "UNETLoader" and model_name is None:
            model_name = _clean_str(inputs.get("unet_name"))
            weight_dtype = _clean_str(inputs.get("weight_dtype"))
        elif ctype == "CheckpointLoaderSimple" and model_name is None:
            model_name = _clean_str(inputs.get("ckpt_name"))
        elif ctype == "CLIPLoader" and clip_name is None:
            clip_name = _clean_str(inputs.get("clip_name"))
        elif ctype == "VAELoader" and vae_name is None:
            vae_name = _clean_str(inputs.get("vae_name"))
        elif ctype in _SHIFT_NODE_TYPES and model_shift is None:
            model_shift = _safe_float(inputs.get("shift"))
        elif ctype in _SAMPLER_NODE_TYPES and steps is None:
            steps = _safe_int(inputs.get("steps"))
            cfg_scale = _safe_float(inputs.get("cfg"))
            sampler = _clean_str(inputs.get("sampler_name"))
            scheduler = _clean_str(inputs.get("scheduler"))
            denoise = _safe_float(inputs.get("denoise"))
            seed_raw = inputs.get("seed") if "seed" in inputs else inputs.get("noise_seed")
            if not isinstance(seed_raw, list):
                seed = _clean_str(seed_raw)
            pos_ref = inputs.get("positive")
            neg_ref = inputs.get("negative")
        elif ctype in _LORA_NODE_TYPES:
            lname = _clean_str(inputs.get("lora_name"))
            lstrength = _safe_float(
                inputs.get("strength_model")
                if "strength_model" in inputs
                else inputs.get("strength")
            )
            if lname:
                loras.append(
                    {
                        "usage_source": "comfy_prompt_graph",
                        "role": "workflow_node",
                        "name_or_file": lname,
                        "civitai_version_id": None,
                        "lora_hash": None,
                        "strength": lstrength,
                        "resource_type": "lora",
                    }
                )

    if pos_ref is not None:
        pos_text = _resolve_prompt_graph_text(parsed, pos_ref)
    if neg_ref is not None:
        neg_text = _resolve_prompt_graph_text(parsed, neg_ref)
    if not pos_text:
        for nid in sorted(parsed.keys(), key=lambda x: str(x)):
            node = parsed[nid]
            if not isinstance(node, dict):
                continue
            if node.get("class_type") in _PROMPT_NODE_TYPES:
                inputs = node.get("inputs") if isinstance(node.get("inputs"), dict) else {}
                cand = _resolve_prompt_graph_text(parsed, inputs.get("text"))
                if cand:
                    pos_text = cand
                    break

    prompt_dict = (
        {
            "prompt_source": "comfy_prompt_graph",
            "prompt_text": pos_text,
            "negative_text": neg_text,
        }
        if pos_text
        else None
    )

    recipe_dict = None
    if any(
        v is not None
        for v in (model_name, vae_name, clip_name, steps, cfg_scale, sampler, scheduler, model_shift)
    ):
        recipe_dict = {
            "recipe_source": "comfy_prompt_graph",
            "model_name": model_name,
            "model_hash": None,
            "weight_dtype": weight_dtype,
            "steps": steps,
            "cfg_scale": cfg_scale,
            "sampler": sampler,
            "scheduler": scheduler,
            "denoise": denoise,
            "model_shift": model_shift,
            "seed": seed,
            "vae_name": vae_name,
            "clip_name": clip_name,
            "size_text": None,
            "engine": "comfyui",
            "raw_json": _json_dumps_strict(
                {
                    "unet_name": model_name,
                    "weight_dtype": weight_dtype,
                    "clip_name": clip_name,
                    "vae_name": vae_name,
                    "steps": steps,
                    "cfg": cfg_scale,
                    "sampler_name": sampler,
                    "scheduler": scheduler,
                    "denoise": denoise,
                    "shift": model_shift,
                    "seed": seed,
                }
            ),
        }
    return nodes, prompt_dict, recipe_dict, loras


def _parse_comfy_workflow_graph(
    raw_text: str,
) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    """Parse ComfyUI GUI ``workflow`` JSON (``nodes[]``) into nodes + recipe hints."""
    parsed = _safe_json_loads(raw_text)
    if not isinstance(parsed, dict):
        return [], None
    raw_nodes = parsed.get("nodes")
    if not isinstance(raw_nodes, list):
        return [], None

    nodes: list[dict[str, Any]] = []
    model_name = weight_dtype = vae_name = clip_name = sampler = scheduler = seed = None
    steps = None
    cfg_scale = denoise = model_shift = None

    for item in raw_nodes:
        if not isinstance(item, dict):
            continue
        ntype = _clean_str(item.get("type"))
        if not ntype:
            continue
        nid = str(item.get("id", ""))
        widgets = item.get("widgets_values")
        nodes.append(
            {
                "graph_source": "workflow",
                "node_id": nid,
                "node_type": ntype,
                "widgets_json": _json_dumps_strict(widgets) if widgets is not None else None,
            }
        )
        if not isinstance(widgets, list):
            continue
        if ntype == "UNETLoader" and widgets and model_name is None:
            model_name = _clean_str(widgets[0])
            if len(widgets) > 1:
                weight_dtype = _clean_str(widgets[1])
        elif ntype == "CLIPLoader" and widgets and clip_name is None:
            clip_name = _clean_str(widgets[0])
        elif ntype == "VAELoader" and widgets and vae_name is None:
            vae_name = _clean_str(widgets[0])
        elif ntype in _SHIFT_NODE_TYPES and widgets and model_shift is None:
            model_shift = _safe_float(widgets[0])
        elif ntype == "KSampler" and len(widgets) >= 6 and steps is None:
            seed = _clean_str(widgets[0])
            # widgets[1] is usually "randomize" / "fixed"
            idx_base = 2 if len(widgets) >= 7 and isinstance(widgets[1], str) else 1
            if len(widgets) >= idx_base + 5:
                steps = _safe_int(widgets[idx_base])
                cfg_scale = _safe_float(widgets[idx_base + 1])
                sampler = _clean_str(widgets[idx_base + 2])
                scheduler = _clean_str(widgets[idx_base + 3])
                denoise = _safe_float(widgets[idx_base + 4])

    recipe_dict = None
    if any(
        v is not None
        for v in (model_name, vae_name, clip_name, steps, cfg_scale, sampler, scheduler, model_shift)
    ):
        recipe_dict = {
            "recipe_source": "comfy_workflow_graph",
            "model_name": model_name,
            "model_hash": None,
            "weight_dtype": weight_dtype,
            "steps": steps,
            "cfg_scale": cfg_scale,
            "sampler": sampler,
            "scheduler": scheduler,
            "denoise": denoise,
            "model_shift": model_shift,
            "seed": seed,
            "vae_name": vae_name,
            "clip_name": clip_name,
            "size_text": None,
            "engine": "comfyui",
            "raw_json": _json_dumps_strict(
                {
                    "unet_name": model_name,
                    "weight_dtype": weight_dtype,
                    "clip_name": clip_name,
                    "vae_name": vae_name,
                    "steps": steps,
                    "cfg": cfg_scale,
                    "sampler_name": sampler,
                    "scheduler": scheduler,
                    "denoise": denoise,
                    "shift": model_shift,
                    "seed": seed,
                }
            ),
        }
    return nodes, recipe_dict


# ---------------------------------------------------------------------------
# Civitai metadata helpers
# ---------------------------------------------------------------------------


def _select_metadata_file(
    char_dir: Path,
    character_json: dict[str, Any] | None,
    root_resolved: Path,
) -> Path | None:
    """Prefer ``Path(character_json['lora']).stem + '.metadata.json'`` else first sorted."""
    if character_json:
        lora_val = character_json.get("lora")
        if isinstance(lora_val, str) and lora_val.strip():
            stem = Path(lora_val.strip()).stem
            if stem:
                preferred = char_dir / f"{stem}.metadata.json"
                if preferred.is_file() and _is_contained(preferred, root_resolved):
                    return preferred
    candidates = sorted(
        p
        for p in char_dir.glob("*.metadata.json")
        if p.is_file() and _is_contained(p, root_resolved)
    )
    return candidates[0] if candidates else None


def _parse_civitai_slot(
    civ_img: dict[str, Any],
) -> tuple[dict[str, Any] | None, dict[str, Any] | None, list[dict[str, Any]]]:
    meta = civ_img.get("meta")
    if not isinstance(meta, dict):
        return None, None, []

    prompt_text = _clean_str(meta.get("prompt"))
    neg_text = _clean_str(meta.get("negativePrompt") or meta.get("negative_prompt"))
    prompt_dict = (
        {
            "prompt_source": "civitai_slot",
            "prompt_text": prompt_text,
            "negative_text": neg_text,
        }
        if prompt_text
        else None
    )

    vaes = meta.get("vaes")
    vae_name = None
    if isinstance(vaes, list) and vaes:
        vae_name = _clean_str(vaes[0])
    elif meta.get("vae"):
        vae_name = _clean_str(meta.get("vae"))

    recipe_fields = {
        "model_name": _clean_str(meta.get("Model") or meta.get("model")),
        "model_hash": _clean_str(meta.get("Model hash") or meta.get("modelHash")),
        "weight_dtype": None,
        "steps": _safe_int(meta.get("steps")),
        "cfg_scale": _safe_float(
            meta.get("cfgScale") if "cfgScale" in meta else meta.get("cfg")
        ),
        "sampler": _clean_str(meta.get("sampler")),
        "scheduler": _clean_str(meta.get("scheduler")),
        "denoise": _safe_float(meta.get("denoise")),
        "model_shift": _safe_float(meta.get("shift")),
        "seed": _clean_str(meta.get("seed")),
        "vae_name": vae_name,
        "clip_name": None,
        "size_text": _clean_str(meta.get("Size") or meta.get("size")),
        "engine": _clean_str(meta.get("engine")),
    }
    recipe_dict = None
    if any(v is not None for v in recipe_fields.values()):
        slim_meta = {k: v for k, v in meta.items() if k != "prompt"}
        recipe_dict = {
            "recipe_source": "civitai_meta",
            **recipe_fields,
            "raw_json": _json_dumps_strict(slim_meta),
        }

    loras: list[dict[str, Any]] = []
    resources = meta.get("civitaiResources")
    if isinstance(resources, list):
        for res in resources:
            if not isinstance(res, dict):
                continue
            loras.append(
                {
                    "usage_source": "civitai_resource",
                    "role": "civitai_resource",
                    "name_or_file": _clean_str(res.get("modelVersionName") or res.get("name")),
                    "civitai_version_id": _safe_int(res.get("modelVersionId")),
                    "lora_hash": None,
                    "strength": _safe_float(res.get("weight")),
                    "resource_type": _clean_str(res.get("type")),
                }
            )
    return prompt_dict, recipe_dict, loras


# ---------------------------------------------------------------------------
# Canonicalization & harvest
# ---------------------------------------------------------------------------


def _mark_canonical(rows: list[dict[str, Any]], source_key: str, priority: tuple[str, ...]) -> None:
    if not rows:
        return
    prio_map = {src: idx for idx, src in enumerate(priority)}
    best_idx = 0
    best_key = (1, len(priority) + 1)
    for idx, row in enumerate(rows):
        row["is_canonical"] = 0
        is_ph = 0
        if source_key == "prompt_source":
            is_ph = 1 if _is_workflow_placeholder(row.get("prompt_text", "")) else 0
        rank = (is_ph, prio_map.get(row[source_key], len(priority)))
        if rank < best_key:
            best_key = rank
            best_idx = idx
    rows[best_idx]["is_canonical"] = 1


def _write_sidecar_atomic(target: Path, text: str, *, overwrite: bool = True) -> None:
    """Write ``text`` to ``target`` after flush+fsync of the temp file.

    With ``overwrite`` the temp file atomically replaces ``target``. Without
    it, ``os.link`` (``O_CREAT|O_EXCL`` semantics) creates ``target``
    exclusively, so a file appearing after any existence check (TOCTOU race)
    is never clobbered; ``FileExistsError`` is raised instead.
    """
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=str(target.parent),
            prefix=f".{target.stem}.",
            suffix=".tmp.txt",
            delete=False,
        ) as fh:
            tmp_path = Path(fh.name)
            fh.write(text)
            if not text.endswith("\n"):
                fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        if overwrite:
            os.replace(str(tmp_path), str(target))
        else:
            os.link(str(tmp_path), str(target))
            tmp_path.unlink()
    except Exception:
        if tmp_path is not None and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        raise


def harvest_corpus(
    root: Path,
    *,
    with_sharpness: bool = False,
    backfill_txt: bool = False,
    overwrite: bool = False,
    dry_run: bool = False,
    allow_vault_write: bool = False,
) -> dict[str, Any]:
    """Scan ``root`` offline and return normalized corpus tables + summary stats."""
    root_resolved = root.resolve()
    if not root_resolved.is_dir():
        raise FileNotFoundError(f"RLY_Thot root directory not found: {root}")

    # Fail closed before any card scan or sidecar write when the vault root
    # cannot be proved (blank/invalid VEIL_RLY_MEDIA_ROOT, malformed TOML).
    cast_paths.media_author_root()

    cards: list[dict[str, Any]] = []
    images: list[dict[str, Any]] = []
    prompts: list[dict[str, Any]] = []
    recipes: list[dict[str, Any]] = []
    lora_usages: list[dict[str, Any]] = []
    workflow_nodes: list[dict[str, Any]] = []

    skipped_outside_root = 0
    skipped_no_metadata = 0
    backfill_candidates = 0
    backfill_written = 0
    backfill_skipped_existing = 0
    backfill_skipped_vault = 0
    vault_write_warned = False

    for char_dir in sorted(root_resolved.iterdir(), key=lambda p: p.name):
        if not char_dir.is_dir():
            continue
        if not _is_contained(char_dir, root_resolved):
            skipped_outside_root += 1
            continue

        char_json_path = char_dir / "character.json"
        char_json = None
        if char_json_path.is_file() and _is_contained(char_json_path, root_resolved):
            char_json = _read_bounded_json_file(char_json_path)

        meta_path = _select_metadata_file(char_dir, char_json, root_resolved)
        if meta_path is None:
            skipped_no_metadata += 1
            continue
        meta_doc = _read_bounded_json_file(meta_path)
        if meta_doc is None:
            skipped_no_metadata += 1
            continue

        civ = meta_doc.get("civitai") if isinstance(meta_doc.get("civitai"), dict) else {}
        slug = _clean_str((char_json or {}).get("slug")) or char_dir.name.lower()
        name = _clean_str((char_json or {}).get("name")) or char_dir.name

        raw_tw = civ.get("trainedWords")
        trained_words = (
            [str(w).strip() for w in raw_tw if isinstance(w, str) and w.strip()]
            if isinstance(raw_tw, list)
            else []
        )
        primary_trigger = (
            trained_words[0] if trained_words else _clean_str((char_json or {}).get("trigger"))
        )
        lora_name = _clean_str((char_json or {}).get("lora")) or meta_path.name
        fn_match = _FILENAME_TRIGGER_RE.search(lora_name)
        filename_trigger = fn_match.group(1) if fn_match else None
        prefix_anomaly = int(
            bool(
                (
                    filename_trigger
                    and primary_trigger
                    and filename_trigger.lower() != primary_trigger.lower()
                )
                or (primary_trigger and not primary_trigger.lower().startswith("rly"))
            )
        )

        creator_obj = civ.get("creator") if isinstance(civ.get("creator"), dict) else {}
        stats_obj = civ.get("stats") if isinstance(civ.get("stats"), dict) else None
        civ_images = civ.get("images") if isinstance(civ.get("images"), list) else []

        author_slug = _author_slug_for_card(char_json, char_dir)
        resolution = cast_paths.resolve_author_dir_result(author_slug, char_dir)
        author_containment = root_resolved
        author_in_vault = False
        author_dir: Path | None = None
        local_files: list[Path] = []
        if resolution.status == "rejected":
            raise cast_paths.CastPathError(
                resolution.reason
                or f"vault author directory for {author_slug!r} failed containment"
            )
        if resolution.status in {"vault_hit", "shelf_fallback"}:
            author_dir = resolution.author_dir
            if author_dir is None or resolution.containment_root is None:
                raise cast_paths.CastPathError(
                    f"author directory resolution for {author_slug!r} is incomplete"
                )
            try:
                author_containment = Path(resolution.containment_root).resolve()
            except OSError as exc:
                raise cast_paths.CastPathError(
                    f"author containment for {author_slug!r} cannot be resolved: {exc}"
                ) from exc
            if not _is_contained(author_dir, author_containment):
                skipped_outside_root += 1
                author_dir = None
            else:
                # vault_hit (even empty) never merges shelf files.
                author_in_vault = resolution.source == "vault"
                for entry in sorted(author_dir.iterdir(), key=lambda p: p.name):
                    if not entry.is_file():
                        continue
                    if not _is_contained(entry, author_containment):
                        skipped_outside_root += 1
                        continue
                    if entry.suffix.lower() in IMAGE_SUFFIXES or entry.suffix.lower() in VIDEO_SUFFIXES:
                        local_files.append(entry)

        author_still_count = 0
        author_mp4_count = 0
        matched_civitai_indices: set[int] = set()

        for file_path in local_files:
            suffix = file_path.suffix.lower()
            detected_format, is_ftyp_video = sniff_magic_format(file_path)
            is_disguised_png = int(suffix in JPEG_SUFFIXES and detected_format == "png")
            is_video = suffix in VIDEO_SUFFIXES or is_ftyp_video
            source_kind = "local_mp4" if is_video else "local_still"
            image_id = f"{slug}:local:{file_path.name}"
            stem = file_path.stem
            try:
                file_size_bytes = file_path.stat().st_size
            except OSError:
                file_size_bytes = None
            rel_path = _harvest_rel_path(
                file_path,
                root_resolved,
                author_containment,
                author_slug=author_slug,
                author_in_vault=author_in_vault,
            )

            if is_video:
                author_mp4_count += 1
                match_status = (
                    "ftyp_video_disguised"
                    if (is_ftyp_video and suffix in IMAGE_SUFFIXES)
                    else "local_mp4"
                )
                images.append(
                    {
                        "image_id": image_id,
                        "slug": slug,
                        "source_kind": source_kind,
                        "file_name": file_path.name,
                        "rel_path": rel_path,
                        "stem": stem,
                        "civitai_index": None,
                        "match_status": match_status,
                        "detected_format": detected_format,
                        "is_disguised_png": is_disguised_png,
                        "is_ftyp_video": int(is_ftyp_video),
                        "width": None,
                        "height": None,
                        "civitai_width": None,
                        "civitai_height": None,
                        "aspect_ratio": None,
                        "file_size_bytes": file_size_bytes,
                        "nsfw_level": None,
                        "civitai_type": "video",
                        "has_embedded_meta": 0,
                        "has_parameters": 0,
                        "has_workflow": 0,
                        "has_prompt_graph": 0,
                        "has_so_loader": 0,
                        "has_exif": 0,
                        "has_xmp": 0,
                        "laplacian_var": None,
                    }
                )
                continue

            author_still_count += 1
            meta_info = _read_image_metadata(file_path, detected_format)
            width = meta_info["width"]
            height = meta_info["height"]
            aspect_ratio = (
                _safe_float(width / height) if (width and height and height > 0) else None
            )
            texts = meta_info["texts"]
            exif_text = meta_info["exif_text"]
            has_parameters = int("parameters" in texts and bool(texts["parameters"].strip()))
            has_workflow = int("workflow" in texts and bool(texts["workflow"].strip()))
            has_prompt_graph = int("prompt" in texts and bool(texts["prompt"].strip()))
            has_exif = int(bool(meta_info["has_exif"]))
            has_xmp = int(bool(meta_info["has_xmp"]))

            # Strict 1-based stem + (width, height) Civitai pairing
            civitai_index: int | None = None
            civitai_width: int | None = None
            civitai_height: int | None = None
            nsfw_level: int | None = None
            civitai_type: str | None = None
            matched_civ_img: dict[str, Any] | None = None

            if stem.isdigit():
                slot_idx = int(stem)
                if 1 <= slot_idx <= len(civ_images):
                    cand = civ_images[slot_idx - 1]
                    if isinstance(cand, dict):
                        cw = _safe_int(cand.get("width"))
                        ch = _safe_int(cand.get("height"))
                        civitai_width = cw
                        civitai_height = ch
                        ctype = _clean_str(cand.get("type"))
                        if (
                            width is not None
                            and height is not None
                            and cw == width
                            and ch == height
                            and (ctype is None or ctype.lower() != "video")
                        ):
                            match_status = "matched"
                            civitai_index = slot_idx
                            matched_civitai_indices.add(slot_idx)
                            matched_civ_img = cand
                            nsfw_level = _safe_int(cand.get("nsfwLevel"))
                            civitai_type = ctype
                        else:
                            match_status = "dim_mismatch"
                    else:
                        match_status = "dim_mismatch"
                elif slot_idx > len(civ_images):
                    match_status = "extra_beyond_civitai"
                else:
                    match_status = "non_numeric_stem"
            else:
                match_status = "non_numeric_stem"

            img_prompts: list[dict[str, Any]] = []
            img_recipes: list[dict[str, Any]] = []
            img_loras: list[dict[str, Any]] = []
            img_nodes: list[dict[str, Any]] = []

            # 1) A1111 parameters
            parsed_params: dict[str, Any] = {"positive": None, "negative": None, "kv": {}, "loras": []}
            if has_parameters:
                parsed_params = _parse_a1111_parameters(texts["parameters"])
                if parsed_params["positive"]:
                    img_prompts.append(
                        {
                            "prompt_source": "png_parameters",
                            "prompt_text": parsed_params["positive"],
                            "negative_text": parsed_params["negative"],
                        }
                    )
                rec = _recipe_from_kv(parsed_params["kv"], "png_parameters")
                if rec:
                    img_recipes.append(rec)
                for lrow in parsed_params["loras"]:
                    img_loras.append({"usage_source": "png_parameters", **lrow})

            # 2) EXIF parameters (when PNG parameters absent)
            if exif_text and not has_parameters:
                parsed_exif = _parse_a1111_parameters(exif_text)
                if parsed_exif["positive"]:
                    img_prompts.append(
                        {
                            "prompt_source": "exif_parameters",
                            "prompt_text": parsed_exif["positive"],
                            "negative_text": parsed_exif["negative"],
                        }
                    )

            # 3) so_loader_core_* / so_prompt_core_*
            so_prompt, so_recipe, so_loras, has_so_loader = _extract_so_payload(
                texts, parsed_params["kv"]
            )
            if so_prompt:
                img_prompts.append(so_prompt)
            if so_recipe:
                img_recipes.append(so_recipe)
            img_loras.extend(so_loras)

            # 4) ComfyUI prompt graph (API)
            if has_prompt_graph:
                pnodes, pprompt, precipe, ploras = _parse_comfy_prompt_graph(texts["prompt"])
                img_nodes.extend(pnodes)
                if pprompt:
                    img_prompts.append(pprompt)
                if precipe:
                    img_recipes.append(precipe)
                img_loras.extend(ploras)

            # 5) ComfyUI workflow graph (GUI)
            if has_workflow:
                wnodes, wrecipe = _parse_comfy_workflow_graph(texts["workflow"])
                img_nodes.extend(wnodes)
                if wrecipe:
                    img_recipes.append(wrecipe)

            # 6) Civitai slot (ONLY when strictly paired)
            if matched_civ_img is not None:
                cprompt, crecipe, cloras = _parse_civitai_slot(matched_civ_img)
                if cprompt:
                    img_prompts.append(cprompt)
                if crecipe:
                    img_recipes.append(crecipe)
                img_loras.extend(cloras)

            # Deduplicate prompt/recipe per source (keep first seen)
            seen_psrc: set[str] = set()
            dedup_prompts: list[dict[str, Any]] = []
            for p in img_prompts:
                if p["prompt_source"] not in seen_psrc:
                    seen_psrc.add(p["prompt_source"])
                    feats = _compute_prompt_features(
                        p["prompt_text"], primary_trigger, trained_words
                    )
                    dedup_prompts.append(
                        {
                            "image_id": image_id,
                            "slug": slug,
                            **p,
                            **feats,
                            "is_canonical": 0,
                        }
                    )
            _mark_canonical(dedup_prompts, "prompt_source", PROMPT_PRIORITY)
            prompts.extend(dedup_prompts)

            seen_rsrc: set[str] = set()
            dedup_recipes: list[dict[str, Any]] = []
            for r in img_recipes:
                if r["recipe_source"] not in seen_rsrc:
                    seen_rsrc.add(r["recipe_source"])
                    dedup_recipes.append(
                        {
                            "image_id": image_id,
                            "slug": slug,
                            **r,
                            "is_canonical": 0,
                        }
                    )
            _mark_canonical(dedup_recipes, "recipe_source", RECIPE_PRIORITY)
            recipes.extend(dedup_recipes)

            for lrow in img_loras:
                lora_usages.append({"image_id": image_id, "slug": slug, **lrow})
            for nrow in img_nodes:
                workflow_nodes.append({"image_id": image_id, "slug": slug, **nrow})

            has_embedded_meta = int(
                bool(
                    has_parameters
                    or has_workflow
                    or has_prompt_graph
                    or has_so_loader
                    or has_exif
                    or has_xmp
                )
            )
            lap_var = _compute_laplacian_var(file_path) if with_sharpness else None

            images.append(
                {
                    "image_id": image_id,
                    "slug": slug,
                    "source_kind": source_kind,
                    "file_name": file_path.name,
                    "rel_path": rel_path,
                    "stem": stem,
                    "civitai_index": civitai_index,
                    "match_status": match_status,
                    "detected_format": detected_format,
                    "is_disguised_png": is_disguised_png,
                    "is_ftyp_video": int(is_ftyp_video),
                    "width": width,
                    "height": height,
                    "civitai_width": civitai_width,
                    "civitai_height": civitai_height,
                    "aspect_ratio": aspect_ratio,
                    "file_size_bytes": file_size_bytes,
                    "nsfw_level": nsfw_level,
                    "civitai_type": civitai_type,
                    "has_embedded_meta": has_embedded_meta,
                    "has_parameters": has_parameters,
                    "has_workflow": has_workflow,
                    "has_prompt_graph": has_prompt_graph,
                    "has_so_loader": int(has_so_loader),
                    "has_exif": has_exif,
                    "has_xmp": has_xmp,
                    "laplacian_var": lap_var,
                }
            )

            # Optional --backfill-txt (ADR-0044 Q3): unmatched-only, strictly
            # from THIS image's own embedded prompt. Matched stills never write.
            if backfill_txt and match_status in BACKFILL_MATCH_STATUSES:
                emb_candidates = [
                    p
                    for p in dedup_prompts
                    if p["prompt_source"] in EMBEDDED_BACKFILL_SOURCES
                    and p["prompt_text"].strip()
                    and not _is_workflow_placeholder(p["prompt_text"])
                ]
                if emb_candidates:
                    prio_map = {src: idx for idx, src in enumerate(PROMPT_PRIORITY)}
                    emb_candidates.sort(key=lambda p: prio_map.get(p["prompt_source"], 99))
                    best_prompt_text = emb_candidates[0]["prompt_text"]
                    target_txt = file_path.with_suffix(".txt")
                    if _is_contained(target_txt, author_containment):
                        # Re-prove vault membership before any write. A failed
                        # media-root re-read must not fall through to shelf writes.
                        reproved_vault = _author_dir_is_media_vault(
                            author_dir if author_dir is not None else file_path.parent
                        )
                        proven_vault = author_in_vault or reproved_vault
                        if proven_vault and not allow_vault_write:
                            if not vault_write_warned:
                                print(
                                    "warning: --backfill-txt is read-only on the media vault; "
                                    "pass --allow-vault-write to write .txt sidecars there",
                                    file=sys.stderr,
                                )
                                vault_write_warned = True
                            backfill_skipped_vault += 1
                        elif target_txt.exists() and not overwrite:
                            backfill_skipped_existing += 1
                        else:
                            backfill_candidates += 1
                            if not dry_run:
                                try:
                                    _write_sidecar_atomic(
                                        target_txt, best_prompt_text, overwrite=overwrite
                                    )
                                except FileExistsError:
                                    # Appeared after the check above (TOCTOU).
                                    backfill_skipped_existing += 1
                                else:
                                    backfill_written += 1

        # Unmatched Civitai slots -> civitai_only rows
        for idx, civ_img in enumerate(civ_images, start=1):
            if idx in matched_civitai_indices or not isinstance(civ_img, dict):
                continue
            cw = _safe_int(civ_img.get("width"))
            ch = _safe_int(civ_img.get("height"))
            aspect_ratio = _safe_float(cw / ch) if (cw and ch and ch > 0) else None
            image_id = f"{slug}:civitai:{idx:02d}"
            images.append(
                {
                    "image_id": image_id,
                    "slug": slug,
                    "source_kind": "civitai_only",
                    "file_name": None,
                    "rel_path": None,
                    "stem": f"{idx:02d}",
                    "civitai_index": idx,
                    "match_status": "civitai_only",
                    "detected_format": None,
                    "is_disguised_png": 0,
                    "is_ftyp_video": 0,
                    "width": None,
                    "height": None,
                    "civitai_width": cw,
                    "civitai_height": ch,
                    "aspect_ratio": aspect_ratio,
                    "file_size_bytes": None,
                    "nsfw_level": _safe_int(civ_img.get("nsfwLevel")),
                    "civitai_type": _clean_str(civ_img.get("type")),
                    "has_embedded_meta": 0,
                    "has_parameters": 0,
                    "has_workflow": 0,
                    "has_prompt_graph": 0,
                    "has_so_loader": 0,
                    "has_exif": 0,
                    "has_xmp": 0,
                    "laplacian_var": None,
                }
            )
            cprompt, crecipe, cloras = _parse_civitai_slot(civ_img)
            if cprompt:
                feats = _compute_prompt_features(
                    cprompt["prompt_text"], primary_trigger, trained_words
                )
                prompts.append(
                    {
                        "image_id": image_id,
                        "slug": slug,
                        **cprompt,
                        **feats,
                        "is_canonical": 1,
                    }
                )
            if crecipe:
                recipes.append(
                    {
                        "image_id": image_id,
                        "slug": slug,
                        **crecipe,
                        "is_canonical": 1,
                    }
                )
            for lrow in cloras:
                lora_usages.append({"image_id": image_id, "slug": slug, **lrow})

        cards.append(
            {
                "slug": slug,
                "name": name,
                "metadata_file": meta_path.name,
                "primary_trigger": primary_trigger,
                "trained_words_json": _json_dumps_strict(trained_words) or "[]",
                "trained_word_count": len(trained_words),
                "base_model": _clean_str(civ.get("baseModel") or meta_doc.get("base_model")),
                "civitai_model_id": _safe_int(civ.get("modelId")),
                "civitai_version_id": _safe_int(civ.get("id")),
                "creator_name": _clean_str(creator_obj.get("username")),
                "stats_json": _json_dumps_strict(stats_obj) if stats_obj is not None else None,
                "author_still_count": author_still_count,
                "author_mp4_count": author_mp4_count,
                "civitai_image_count": len(civ_images),
                "filename_trigger": filename_trigger,
                "prefix_anomaly": prefix_anomaly,
            }
        )

    match_counts: dict[str, int] = {}
    for im in images:
        key = im["match_status"]
        match_counts[key] = match_counts.get(key, 0) + 1

    prompt_source_counts: dict[str, int] = {}
    for pr in prompts:
        key = pr["prompt_source"]
        prompt_source_counts[key] = prompt_source_counts.get(key, 0) + 1

    recipe_source_counts: dict[str, int] = {}
    for rc in recipes:
        key = rc["recipe_source"]
        recipe_source_counts[key] = recipe_source_counts.get(key, 0) + 1

    summary = {
        "schema_version": SCHEMA_VERSION,
        "root": str(root_resolved),
        "dry_run": dry_run,
        "card_count": len(cards),
        "image_count": len(images),
        "prompt_count": len(prompts),
        "recipe_count": len(recipes),
        "lora_usage_count": len(lora_usages),
        "workflow_node_count": len(workflow_nodes),
        "disguised_png_count": sum(im["is_disguised_png"] for im in images),
        "ftyp_video_count": sum(im["is_ftyp_video"] for im in images),
        "match_status_counts": dict(sorted(match_counts.items())),
        "prompt_source_counts": dict(sorted(prompt_source_counts.items())),
        "recipe_source_counts": dict(sorted(recipe_source_counts.items())),
        "prefix_anomaly_cards": sorted(c["slug"] for c in cards if c["prefix_anomaly"]),
        "skipped_outside_root": skipped_outside_root,
        "skipped_no_metadata": skipped_no_metadata,
        "backfill": {
            "enabled": backfill_txt,
            "overwrite": overwrite,
            "allow_vault_write": allow_vault_write,
            "candidates": backfill_candidates,
            "written": backfill_written,
            "skipped_existing": backfill_skipped_existing,
            "skipped_vault": backfill_skipped_vault,
        },
    }

    return {
        "cards": cards,
        "images": images,
        "prompts": prompts,
        "recipes": recipes,
        "lora_usages": lora_usages,
        "workflow_nodes": workflow_nodes,
        "summary": summary,
    }


def write_sqlite_atomic(corpus: dict[str, Any], schema_path: Path, db_path: Path) -> str:
    """Build SQLite DB atomically from ``schema_path`` and return ``ddl_sha256``."""
    ddl_bytes = schema_path.read_bytes().replace(b"\r\n", b"\n")
    ddl_sha256 = hashlib.sha256(ddl_bytes).hexdigest()
    ddl_text = ddl_bytes.decode("utf-8")

    db_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_fd, tmp_name = tempfile.mkstemp(
        dir=str(db_path.parent),
        prefix=f".{db_path.stem}.",
        suffix=".tmp.db",
    )
    os.close(tmp_fd)
    tmp_path = Path(tmp_name)
    built_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    conn: sqlite3.Connection | None = None
    try:
        conn = sqlite3.connect(str(tmp_path))
        conn.execute("PRAGMA journal_mode = DELETE;")
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.executescript(ddl_text)
        conn.execute("PRAGMA foreign_keys = ON;")

        conn.executemany(
            """
            INSERT INTO card (
                slug, name, metadata_file, primary_trigger, trained_words_json,
                trained_word_count, base_model, civitai_model_id, civitai_version_id,
                creator_name, stats_json, author_still_count, author_mp4_count,
                civitai_image_count, filename_trigger, prefix_anomaly
            ) VALUES (
                :slug, :name, :metadata_file, :primary_trigger, :trained_words_json,
                :trained_word_count, :base_model, :civitai_model_id, :civitai_version_id,
                :creator_name, :stats_json, :author_still_count, :author_mp4_count,
                :civitai_image_count, :filename_trigger, :prefix_anomaly
            )
            """,
            corpus["cards"],
        )
        conn.executemany(
            """
            INSERT INTO image (
                image_id, slug, source_kind, file_name, rel_path, stem,
                civitai_index, match_status, detected_format, is_disguised_png,
                is_ftyp_video, width, height, civitai_width, civitai_height,
                aspect_ratio, file_size_bytes, nsfw_level, civitai_type,
                has_embedded_meta, has_parameters, has_workflow, has_prompt_graph,
                has_so_loader, has_exif, has_xmp, laplacian_var
            ) VALUES (
                :image_id, :slug, :source_kind, :file_name, :rel_path, :stem,
                :civitai_index, :match_status, :detected_format, :is_disguised_png,
                :is_ftyp_video, :width, :height, :civitai_width, :civitai_height,
                :aspect_ratio, :file_size_bytes, :nsfw_level, :civitai_type,
                :has_embedded_meta, :has_parameters, :has_workflow, :has_prompt_graph,
                :has_so_loader, :has_exif, :has_xmp, :laplacian_var
            )
            """,
            corpus["images"],
        )
        conn.executemany(
            """
            INSERT INTO prompt (
                image_id, slug, prompt_source, is_canonical, prompt_text,
                negative_text, word_count, char_count, has_hex_color,
                hex_tokens_json, has_primary_trigger, has_all_secondary,
                has_headroom_term, artifact_flags_json
            ) VALUES (
                :image_id, :slug, :prompt_source, :is_canonical, :prompt_text,
                :negative_text, :word_count, :char_count, :has_hex_color,
                :hex_tokens_json, :has_primary_trigger, :has_all_secondary,
                :has_headroom_term, :artifact_flags_json
            )
            """,
            corpus["prompts"],
        )
        conn.executemany(
            """
            INSERT INTO recipe (
                image_id, slug, recipe_source, is_canonical, model_name,
                model_hash, weight_dtype, steps, cfg_scale, sampler, scheduler,
                denoise, model_shift, seed, vae_name, clip_name, size_text,
                engine, raw_json
            ) VALUES (
                :image_id, :slug, :recipe_source, :is_canonical, :model_name,
                :model_hash, :weight_dtype, :steps, :cfg_scale, :sampler, :scheduler,
                :denoise, :model_shift, :seed, :vae_name, :clip_name, :size_text,
                :engine, :raw_json
            )
            """,
            corpus["recipes"],
        )
        conn.executemany(
            """
            INSERT INTO lora_usage (
                image_id, slug, usage_source, role, name_or_file,
                civitai_version_id, lora_hash, strength, resource_type
            ) VALUES (
                :image_id, :slug, :usage_source, :role, :name_or_file,
                :civitai_version_id, :lora_hash, :strength, :resource_type
            )
            """,
            corpus["lora_usages"],
        )
        conn.executemany(
            """
            INSERT INTO workflow_node (
                image_id, slug, graph_source, node_id, node_type, widgets_json
            ) VALUES (
                :image_id, :slug, :graph_source, :node_id, :node_type, :widgets_json
            )
            """,
            corpus["workflow_nodes"],
        )
        conn.execute(
            """
            INSERT INTO corpus_meta (
                id, schema_version, ddl_sha256, card_count, image_count,
                prompt_count, recipe_count, workflow_count, built_at_utc
            ) VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                SCHEMA_VERSION,
                ddl_sha256,
                len(corpus["cards"]),
                len(corpus["images"]),
                len(corpus["prompts"]),
                len(corpus["recipes"]),
                len({row["image_id"] for row in corpus["workflow_nodes"]}),
                built_at,
            ),
        )
        conn.commit()

        integrity = conn.execute("PRAGMA integrity_check;").fetchall()
        if integrity != [("ok",)]:
            raise RuntimeError(f"SQLite integrity_check failed: {integrity!r}")
        fk_errors = conn.execute("PRAGMA foreign_key_check;").fetchall()
        if fk_errors:
            raise RuntimeError(f"SQLite foreign_key_check failed: {fk_errors!r}")
        conn.close()
        conn = None
        os.replace(str(tmp_path), str(db_path))
        return ddl_sha256
    except Exception:
        if conn is not None:
            conn.close()
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        raise


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Harvest RLY author embedded metadata and Civitai JSON into STRICT SQLite."
    )
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT, help="RLY_Thot shelf root")
    parser.add_argument("--schema", type=Path, default=DEFAULT_SCHEMA, help="SQLite DDL path")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="Output SQLite DB path")
    parser.add_argument("--json-out", type=Path, default=None, help="Optional strict JSON summary")
    parser.add_argument(
        "--with-sharpness",
        action="store_true",
        help="Compute CPU Laplacian variance lazily via cv2/numpy",
    )
    parser.add_argument(
        "--backfill-txt",
        action="store_true",
        help=(
            "Write verbatim .txt sidecars ONLY from each unmatched "
            "(dim_mismatch/extra_beyond_civitai) image's own embedded prompt; "
            "suppressed under --dry-run (candidates are still counted). "
            "Media-vault author dirs stay read-only unless --allow-vault-write"
        ),
    )
    parser.add_argument(
        "--allow-vault-write",
        action="store_true",
        help="Allow --backfill-txt to write .txt sidecars into the media vault",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Allow --backfill-txt to overwrite existing .txt sidecars",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Do not write SQLite DB or .txt sidecars (backfill candidates still counted)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        corpus = harvest_corpus(
            args.root,
            with_sharpness=args.with_sharpness,
            backfill_txt=args.backfill_txt,
            overwrite=args.overwrite,
            dry_run=args.dry_run,
            allow_vault_write=args.allow_vault_write,
        )
        summary = corpus["summary"]

        if not args.dry_run:
            ddl_sha256 = write_sqlite_atomic(corpus, args.schema, args.db)
            summary["db_path"] = str(args.db.resolve())
            summary["ddl_sha256"] = ddl_sha256
        else:
            ddl_bytes = args.schema.read_bytes().replace(b"\r\n", b"\n")
            summary["ddl_sha256"] = hashlib.sha256(ddl_bytes).hexdigest()

        payload = json.dumps(
            _sanitize_json_value(summary), indent=2, ensure_ascii=False, allow_nan=False
        )
        if args.json_out is not None:
            args.json_out.parent.mkdir(parents=True, exist_ok=True)
            tmp_json: Path | None = None
            try:
                with tempfile.NamedTemporaryFile(
                    mode="w",
                    encoding="utf-8",
                    newline="\n",
                    dir=str(args.json_out.parent),
                    prefix=f".{args.json_out.stem}.",
                    suffix=".tmp.json",
                    delete=False,
                ) as fh:
                    tmp_json = Path(fh.name)
                    fh.write(payload + "\n")
                os.replace(str(tmp_json), str(args.json_out))
            except Exception:
                if tmp_json is not None and tmp_json.exists():
                    try:
                        tmp_json.unlink()
                    except OSError:
                        pass
                raise
        print(payload)
        return 0
    except cast_paths.CastPathError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
