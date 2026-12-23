"""Unified checkpoint sidecar synthesis behind a MetadataProvider seam."""

from __future__ import annotations

import json
import math
import re
import shutil
import time
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path, PureWindowsPath
from typing import Any, Callable, Protocol

HUB_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FP8_DIR = HUB_ROOT / "Models" / "diffusion_models" / "Krea-2" / "NSFW" / "FP8 (native 4070)"
FP8_META_DIR = DEFAULT_FP8_DIR / "Meta"
FP8_DOCS_DIR = DEFAULT_FP8_DIR / "Docs"
FP8_LOGS_DIR = DEFAULT_FP8_DIR / "Logs"
META_MIRROR = HUB_ROOT / "Models" / "diffusion_models" / "Krea-2" / "NSFW" / "NVFP" / "Meta"


def quant_sidecar_dirs(weights_dir: Path, local_stem: str) -> tuple[Path, Path]:
    """Return (meta_dir, docs_dir for stem) for Krea-2 NSFW quant folders."""
    meta_dir = weights_dir / "Meta"
    docs_dir = weights_dir / "Docs" / local_stem
    return meta_dir, docs_dir


def _get_json(url: str) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.load(resp)


@dataclass
class UpstreamModelInfo:
    """Normalized checkpoint metadata returned by a MetadataProvider."""

    source: str
    local_stem: str
    base_model: str
    description: str
    first_non_markdown_line: str
    preview_url: str
    notes: str
    sha256: str
    size_expected_bytes: int | None
    quantization: str
    tags: list[str] = field(default_factory=list)
    extra_metadata: dict[str, Any] = field(default_factory=dict)
    raw_archive_filename: str = ""
    raw_archive_payload: dict[str, Any] = field(default_factory=dict)
    readme_text: str | None = None
    description_md: str | None = None
    readme_images: list[tuple[str, bytes | Path]] = field(default_factory=list)
    create_images_dir: bool = False


class MetadataProvider(Protocol):
    """Protocol for upstream checkpoint metadata providers."""

    def fetch(self, local_stem: str) -> UpstreamModelInfo:
        """Fetch and normalize metadata for ``local_stem``."""
        ...


class CivitaiProvider:
    """MetadataProvider adapter for Civitai model versions."""

    def __init__(
        self,
        model_id: int,
        version_id: int,
        file_id: int,
        remote_filename: str = "",
        getter: Callable[[str], dict[str, Any]] = _get_json,
    ) -> None:
        self.model_id = model_id
        self.version_id = version_id
        self.file_id = file_id
        self.remote_filename = remote_filename
        self._getter = getter

    def fetch(self, local_stem: str) -> UpstreamModelInfo:
        model = self._getter(f"https://civitai.com/api/v1/models/{self.model_id}")
        version = self._getter(f"https://civitai.com/api/v1/model-versions/{self.version_id}")

        file_row = next((f for f in version.get("files") or []
                         if isinstance(f, dict) and f.get("id") == self.file_id), None)
        if not file_row:
            raise SystemExit(f"file id {self.file_id} not in version {self.version_id}")

        size_kb = file_row.get("sizeKB")
        size_bytes = None
        if size_kb is not None:
            if type(size_kb) not in (int, float, str):
                raise ValueError("invalid Civitai sizeKB")
            size = float(size_kb) * 1024
            if not math.isfinite(size) or size < 0:
                raise ValueError("invalid Civitai sizeKB")
            size_bytes = int(size)
        remote_name = self.remote_filename or file_row.get("name") or "checkpoint.safetensors"

        civ_json = {
            "model_id": self.model_id,
            "version_id": self.version_id,
            "file_id": self.file_id,
            "model_url": f"https://civitai.com/models/{self.model_id}",
            "version_url": f"https://civitai.com/models/{self.model_id}?modelVersionId={self.version_id}",
            "download_api": f"https://civitai.com/api/download/models/{self.version_id}?fileId={self.file_id}",
            "model": {
                "name": model.get("name"),
                "type": model.get("type"),
                "nsfw": model.get("nsfw"),
                "tags": model.get("tags"),
                "creator": (model.get("creator") or {}).get("username"),
            },
            "version": {
                "name": version.get("name"),
                "baseModel": version.get("baseModel"),
                "description": version.get("description"),
                "trainedWords": version.get("trainedWords"),
                "stats": version.get("stats"),
                "files": version.get("files"),
            },
            "target_file": file_row,
            "fetched_at_unix": int(time.time()),
        }

        desc = (version.get("description") or model.get("description") or "").strip()
        description_line = ""
        for line in desc.splitlines():
            line = line.strip()
            if line and not line.startswith(("!", "[", "<")):
                description_line = line[:2000]
                break

        preview_url = ""
        images = version.get("images") or []
        if images and isinstance(images[0], dict):
            meta = images[0].get("url") or (images[0].get("meta") or {}).get("image", "")
            if isinstance(meta, str):
                preview_url = meta

        tags = []
        for tag in model.get("tags") or []:
            name = tag.get("name") if isinstance(tag, dict) else tag
            if isinstance(name, str) and name.strip():
                tags.append(name.strip())

        fp = (file_row.get("metadata") or {}).get("fp") or ""
        sha256 = (file_row.get("hashes") or {}).get("SHA256") or ""

        return UpstreamModelInfo(
            source="civitai",
            local_stem=local_stem,
            base_model=version.get("baseModel") or "Krea 2",
            description=desc,
            first_non_markdown_line=description_line,
            preview_url=preview_url,
            notes=f"Civitai {model.get('name')} {version.get('name')}",
            sha256=sha256,
            size_expected_bytes=size_bytes,
            quantization=fp.upper() if fp else "FP8",
            tags=tags[:32],
            extra_metadata={
                "civitai": {
                    "modelId": self.model_id,
                    "modelVersionId": self.version_id,
                    "fileId": self.file_id,
                    "model_name": model.get("name"),
                    "version_name": version.get("name"),
                    "creator": (model.get("creator") or {}).get("username"),
                    "remote_filename": remote_name,
                },
            },
            raw_archive_filename=f"{local_stem}.civitai.json",
            raw_archive_payload=civ_json,
            description_md=desc or None,
        )


def _card_dict(info: Any) -> dict[str, Any]:
    card = info.card_data
    if card is None:
        return {}
    if hasattr(card, "to_dict"):
        return card.to_dict()
    if isinstance(card, dict):
        return card
    return {k: getattr(card, k) for k in dir(card) if not k.startswith("_")}


def _siblings(info: Any) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for s in info.siblings or []:
        out.append(
            {
                "filename": s.rfilename,
                "size": getattr(s, "size", None),
                "lfs": getattr(s, "lfs", None),
            }
        )
    return out


class HuggingFaceProvider:
    """MetadataProvider adapter for Hugging Face Hub repositories."""

    def __init__(
        self,
        repo_id: str,
        remote_file: str,
        download_readme_images: bool = False,
    ) -> None:
        self.repo_id = repo_id
        self.remote_file = remote_file
        self.download_readme_images = download_readme_images

    def fetch(self, local_stem: str) -> UpstreamModelInfo:
        from huggingface_hub import hf_hub_download, hf_hub_url, model_info
        from huggingface_hub import utils as hf_utils
        from huggingface_hub.utils import EntryNotFoundError

        entry_not_found_errors = (
            EntryNotFoundError,
            getattr(hf_utils, "RemoteEntryNotFoundError", EntryNotFoundError),
        )

        info = model_info(self.repo_id)
        card = _card_dict(info)

        file_meta = next((s for s in info.siblings or [] if s.rfilename == self.remote_file), None)
        if file_meta is None:
            raise FileNotFoundError(f"{self.remote_file} absent from {self.repo_id} at {info.sha}")
        hub_size = getattr(file_meta, "size", None)
        sibling_names = {s.rfilename for s in info.siblings or []}

        readme_text: str | None = None
        if "README.md" in sibling_names:
            try:
                readme_src = hf_hub_download(self.repo_id, "README.md", revision=info.sha)
                readme_text = Path(readme_src).read_text(encoding="utf-8", errors="replace")
            except entry_not_found_errors:
                readme_text = None

        hub_json = {
            "repo_id": self.repo_id,
            "revision": info.sha,
            "created_at": str(info.created_at) if info.created_at else None,
            "last_modified": str(info.last_modified) if info.last_modified else None,
            "pipeline_tag": info.pipeline_tag,
            "tags": list(info.tags or []),
            "card_data": card,
            "siblings": _siblings(info),
            "target_file": {
                "remote": self.remote_file,
                "resolve_url": hf_hub_url(self.repo_id, self.remote_file, revision=info.sha),
                "blob_url": f"https://huggingface.co/{self.repo_id}/blob/{info.sha}/{self.remote_file}",
                "size_bytes": hub_size,
            },
            "fetched_at_unix": int(time.time()),
        }

        base_model = card.get("base_model")
        if isinstance(base_model, list):
            base_model_str = ", ".join(base_model)
        else:
            base_model_str = str(base_model) if base_model else "krea/Krea-2-Turbo"

        description_line = ""
        if readme_text is not None:
            body = re.sub(r"\A---\r?\n.*?\n---(?:\r?\n|$)", "", readme_text, count=1, flags=re.S)
            for line in body.splitlines():
                line = line.strip()
                if line and not line.startswith(("#", "!", "<", "|", "[")):
                    description_line = line[:2000]
                    break

        preview_url = (
            f"https://huggingface.co/{self.repo_id}/resolve/{info.sha}/images/00.png"
            if "images/00.png" in sibling_names
            else ""
        )

        readme_images: list[tuple[str, bytes | Path]] = []
        if self.download_readme_images:
            for s in info.siblings or []:
                if s.rfilename.startswith("images/") and not s.rfilename.endswith(".md"):
                    local = hf_hub_download(self.repo_id, s.rfilename, revision=info.sha)
                    readme_images.append((Path(s.rfilename).name, Path(local)))

        quant = "FP8" if "fp8" in self.remote_file.lower() or "fp8" in local_stem.lower() else ""

        return UpstreamModelInfo(
            source="huggingface",
            local_stem=local_stem,
            base_model=base_model_str,
            description=readme_text or "",
            first_non_markdown_line=description_line,
            preview_url=preview_url,
            notes=f"HF {self.repo_id} @ {info.sha[:12]}",
            sha256="",
            size_expected_bytes=hub_size,
            quantization=quant,
            tags=list(info.tags or [])[:32],
            extra_metadata={
                "huggingface": {
                    "repo_id": self.repo_id,
                    "revision": info.sha,
                    "remote_file": self.remote_file,
                    "model_url": f"https://huggingface.co/{self.repo_id}",
                    "license": card.get("license_name") or card.get("license"),
                    "license_link": card.get("license_link"),
                },
            },
            raw_archive_filename=f"{local_stem}.hub.json",
            raw_archive_payload=hub_json,
            readme_text=readme_text,
            readme_images=readme_images,
            create_images_dir=self.download_readme_images,
        )


def _check_filename(name: str) -> None:
    if not name.strip() or name.endswith((" ", ".")) or ":" in name or PureWindowsPath(name).name != name:
        raise ValueError(f"unsafe sidecar filename: {name!r}")


def write_checkpoint_sidecar(
    provider: MetadataProvider,
    local_stem: str,
    dest_dir: Path,
    *,
    mirror_dir: Path | None = META_MIRROR,
    sub_type: str = "checkpoint",
) -> dict[str, Path]:
    """Fetch metadata via ``provider`` and write LoRA-Manager + raw sidecar files."""
    _check_filename(local_stem)
    info = provider.fetch(local_stem)
    raw_filename = info.raw_archive_filename or f"{local_stem}.{info.source}.json"
    _check_filename(raw_filename)
    for name, _ in info.readme_images:
        _check_filename(name)
    if not isinstance(info.sha256, str) or (info.sha256 and not re.fullmatch(r"[0-9a-fA-F]{64}", info.sha256)):
        raise ValueError("invalid SHA-256 in sidecar metadata")

    weight_path = dest_dir / f"{local_stem}.safetensors"
    meta_dir, docs_dir = quant_sidecar_dirs(dest_dir, local_stem)
    meta_dir.mkdir(parents=True, exist_ok=True)
    docs_dir.mkdir(parents=True, exist_ok=True)
    on_disk_size = weight_path.stat().st_size if weight_path.is_file() else None
    modified = weight_path.stat().st_mtime if weight_path.is_file() else time.time()

    paths: dict[str, Path] = {}

    raw_path = docs_dir / raw_filename
    raw_path.write_text(json.dumps(info.raw_archive_payload, indent=2, ensure_ascii=False), encoding="utf-8")
    if raw_filename.endswith(".civitai.json"):
        paths["civitai_json"] = raw_path
    elif raw_filename.endswith(".hub.json"):
        paths["hub_json"] = raw_path
    else:
        paths["raw_archive"] = raw_path

    if info.description_md:
        desc_path = docs_dir / f"{local_stem}.description.md"
        desc_path.write_text(info.description_md, encoding="utf-8")
        paths["description"] = desc_path

    readme_path: Path | None = None
    if info.readme_text is not None:
        readme_path = docs_dir / f"{local_stem}.README.md"
        readme_path.write_text(info.readme_text, encoding="utf-8")
        paths["readme"] = readme_path

    if info.readme_images or info.create_images_dir:
        img_dir = docs_dir / "images"
        img_dir.mkdir(exist_ok=True)
        for name, content in info.readme_images:
            target = img_dir / name
            if isinstance(content, Path):
                shutil.copy2(content, target)
            else:
                target.write_bytes(content)
        paths["images_dir"] = img_dir

    extra = dict(info.extra_metadata)
    civitai_block = extra.pop("civitai", {}) if info.source == "civitai" else {}
    if "huggingface" in extra and isinstance(extra["huggingface"], dict):
        hf_block = dict(extra["huggingface"])
        hf_block.setdefault("readme", str(readme_path).replace("\\", "/") if readme_path is not None else "")
        hf_block.setdefault("hub_json", str(raw_path).replace("\\", "/"))
        extra["huggingface"] = hf_block

    lm_meta: dict[str, Any] = {
        "file_name": local_stem,
        "model_name": local_stem,
        "file_path": str(weight_path).replace("\\", "/"),
        "size": on_disk_size if on_disk_size is not None else info.size_expected_bytes or 0,
        "size_expected_bytes": info.size_expected_bytes,
        "modified": modified,
        "sha256": info.sha256,
        "base_model": info.base_model,
        "preview_url": info.preview_url,
        "preview_nsfw_level": 0,
        "notes": info.notes,
        "from_civitai": info.source == "civitai",
        "civitai": civitai_block,
        "tags": list(info.tags)[:32],
        "modelDescription": info.first_non_markdown_line,
        "civitai_deleted": False,
        "favorite": False,
        "exclude": False,
        "db_checked": False,
        "skip_metadata_refresh": False,
        "metadata_source": info.source,
        "last_checked_at": int(time.time()),
        "hash_status": "completed" if info.sha256 else ("pending" if not weight_path.is_file() else "unknown"),
        "autov3": None,
        "quantization": info.quantization,
        "sub_type": sub_type,
    }
    lm_meta.update(extra)

    meta_path = meta_dir / f"{local_stem}.metadata.json"
    meta_path.write_text(json.dumps(lm_meta, indent=2, ensure_ascii=False), encoding="utf-8")
    paths["metadata"] = meta_path

    if mirror_dir is not None:
        mirror_dir.mkdir(parents=True, exist_ok=True)
        mirror = mirror_dir / f"{local_stem}.metadata.json"
        shutil.copy2(meta_path, mirror)
        paths["metadata_mirror"] = mirror

    return paths


def fetch_sidecar_for_target(
    target: Any, dest_dir: Path, *, mirror_dir: Path | None = META_MIRROR,
    sub_type: str = "checkpoint",
) -> dict[str, Path]:
    """Write sidecars for a ``WeightTarget``-like object (``weights_fetch`` hook)."""
    stem = target.local_name.removesuffix(".safetensors")
    if target.kind == "hf":
        provider = HuggingFaceProvider(target.repo, target.remote_name)
    elif target.kind == "civitai":
        provider = CivitaiProvider(
            target.model_id,
            target.version_id,
            target.file_id,
        )
    else:
        raise ValueError(f"unknown target kind: {target.kind}")
    return write_checkpoint_sidecar(provider, stem, dest_dir, mirror_dir=mirror_dir, sub_type=sub_type)
