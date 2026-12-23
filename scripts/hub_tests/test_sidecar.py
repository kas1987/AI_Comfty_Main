"""Tests for unified checkpoint sidecar synthesis (scripts/sidecar.py)."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts.sidecar import (
    HUB_ROOT,
    CivitaiProvider,
    HuggingFaceProvider,
    UpstreamModelInfo,
    write_checkpoint_sidecar,
)

LORA_MANAGER_REQUIRED_KEYS = {
    "file_name",
    "model_name",
    "file_path",
    "size",
    "size_expected_bytes",
    "modified",
    "sha256",
    "base_model",
    "preview_url",
    "preview_nsfw_level",
    "notes",
    "from_civitai",
    "civitai",
    "tags",
    "modelDescription",
    "civitai_deleted",
    "favorite",
    "exclude",
    "db_checked",
    "skip_metadata_refresh",
    "metadata_source",
    "last_checked_at",
    "hash_status",
    "autov3",
    "quantization",
    "sub_type",
}


class FakeProvider:
    """In-memory MetadataProvider for unit testing without network calls."""

    def __init__(self, info: UpstreamModelInfo) -> None:
        self._info = info
        self.calls: list[str] = []

    def fetch(self, local_stem: str) -> UpstreamModelInfo:
        self.calls.append(local_stem)
        return self._info


def test_hub_root_is_repo_root() -> None:
    expected = Path(__file__).resolve().parent.parent.parent
    assert HUB_ROOT == expected


def test_write_checkpoint_sidecar_schema_and_mirror(tmp_path: Path) -> None:
    dest_dir = tmp_path / "dest"
    mirror_dir = tmp_path / "mirror"
    stem = "test-model-fp8"

    info = UpstreamModelInfo(
        source="civitai",
        local_stem=stem,
        base_model="Krea 2",
        description="Line 1\nLine 2",
        first_non_markdown_line="Line 1",
        preview_url="https://example.com/preview.png",
        notes="Civitai TestModel v1",
        sha256="deadbeef" * 8,
        size_expected_bytes=123456,
        quantization="FP8",
        tags=["realistic", "krea"],
        extra_metadata={"civitai": {"modelId": 1, "modelVersionId": 2, "fileId": 3}},
        raw_archive_filename=f"{stem}.civitai.json",
        raw_archive_payload={"model_id": 1, "version_id": 2, "file_id": 3},
        description_md="Line 1\nLine 2",
        readme_images=[("00.png", b"png-bytes")],
    )
    provider = FakeProvider(info)

    paths = write_checkpoint_sidecar(provider, stem, dest_dir, mirror_dir=mirror_dir)

    assert provider.calls == [stem]
    docs = dest_dir / "Docs" / stem
    assert paths["metadata"] == dest_dir / "Meta" / f"{stem}.metadata.json"
    assert paths["metadata_mirror"] == mirror_dir / f"{stem}.metadata.json"
    assert paths["civitai_json"] == docs / f"{stem}.civitai.json"
    assert paths["description"] == docs / f"{stem}.description.md"
    assert paths["images_dir"] == docs / "images"
    assert (docs / "images" / "00.png").read_bytes() == b"png-bytes"

    meta = json.loads(paths["metadata"].read_text(encoding="utf-8"))
    assert LORA_MANAGER_REQUIRED_KEYS.issubset(meta.keys())
    assert meta["file_name"] == stem
    assert meta["model_name"] == stem
    assert meta["size"] == 123456
    assert meta["size_expected_bytes"] == 123456
    assert meta["sha256"] == "deadbeef" * 8
    assert meta["hash_status"] == "completed"
    assert meta["from_civitai"] is True
    assert meta["metadata_source"] == "civitai"
    assert meta["modelDescription"] == "Line 1"
    assert meta["preview_url"] == "https://example.com/preview.png"
    assert meta["quantization"] == "FP8"
    assert meta["sub_type"] == "checkpoint"
    assert meta["civitai"] == {"modelId": 1, "modelVersionId": 2, "fileId": 3}

    # Mirror matches primary metadata.json byte-for-byte
    assert paths["metadata_mirror"].read_text(encoding="utf-8") == paths["metadata"].read_text(encoding="utf-8")


def test_write_checkpoint_sidecar_no_mirror_and_missing_optional_fields(tmp_path: Path) -> None:
    dest_dir = tmp_path / "dest"
    dest_dir.mkdir()
    stem = "bare-model"
    # Create an on-disk weight to test on-disk size precedence and hash_status='unknown'
    weight = dest_dir / f"{stem}.safetensors"
    weight.write_bytes(b"0123456789")

    info = UpstreamModelInfo(
        source="huggingface",
        local_stem=stem,
        base_model="krea/Krea-2-Turbo",
        description="",
        first_non_markdown_line="",
        preview_url="",
        notes="HF org/repo @ abcdef123456",
        sha256="",
        size_expected_bytes=999,
        quantization="",
        tags=[],
        extra_metadata={"huggingface": {"repo_id": "org/repo"}},
        raw_archive_filename=f"{stem}.hub.json",
        raw_archive_payload={"repo_id": "org/repo"},
        readme_text=None,
        description_md=None,
        readme_images=[],
    )
    provider = FakeProvider(info)

    paths = write_checkpoint_sidecar(provider, stem, dest_dir, mirror_dir=None)

    assert "metadata_mirror" not in paths
    assert "readme" not in paths
    assert "description" not in paths
    assert "images_dir" not in paths
    docs = dest_dir / "Docs" / stem
    assert not (docs / f"{stem}.README.md").exists()
    assert not (docs / f"{stem}.description.md").exists()
    assert not (docs / "images").exists()

    meta = json.loads(paths["metadata"].read_text(encoding="utf-8"))
    assert meta["from_civitai"] is False
    assert meta["civitai"] == {}
    assert meta["preview_url"] == ""
    assert meta["modelDescription"] == ""
    assert meta["size"] == 10
    assert meta["size_expected_bytes"] == 999
    assert meta["hash_status"] == "unknown"
    assert meta["huggingface"]["readme"] == ""
    assert meta["huggingface"]["hub_json"].endswith(f"{stem}.hub.json")


def test_civitai_provider_download_api_and_normalization(tmp_path: Path) -> None:
    def fake_getter(url: str) -> dict:
        if "/models/" in url:
            return {
                "name": "Lustify",
                "type": "Checkpoint",
                "nsfw": True,
                "tags": [{"name": "photorealistic"}, "direct", {}, None],
                "creator": {"username": "tester"},
            }
        return {
            "name": "v10",
            "baseModel": "Krea 2",
            "description": "![banner](x.png)\nReal description line\nMore text",
            "trainedWords": [],
            "stats": {},
            "files": [
                {
                    "id": 777,
                    "name": "lustify_v10.safetensors",
                    "sizeKB": 100,
                    "metadata": {"fp": "fp8"},
                    "hashes": {"SHA256": "ABCD1234" * 8},
                }
            ],
            "images": [{"url": "https://image.civitai.com/sample.jpeg"}],
        }

    provider = CivitaiProvider(model_id=111, version_id=222, file_id=777, getter=fake_getter)
    paths = write_checkpoint_sidecar(provider, "lustify-v10", tmp_path, mirror_dir=None)

    civ_json = json.loads(paths["civitai_json"].read_text(encoding="utf-8"))
    assert civ_json["download_api"] == "https://civitai.com/api/download/models/222?fileId=777"

    meta = json.loads(paths["metadata"].read_text(encoding="utf-8"))
    assert meta["modelDescription"] == "Real description line"
    assert meta["preview_url"] == "https://image.civitai.com/sample.jpeg"
    assert meta["sha256"] == "ABCD1234" * 8
    assert meta["tags"] == ["photorealistic", "direct"]
    assert meta["quantization"] == "FP8"


def test_null_preview_metadata_and_bad_hash(tmp_path):
    def get(url):
        return {"images": [{"meta": None}], "files": [None, {"id": 3, "hashes": {"SHA256": "bad"}}]}

    provider = CivitaiProvider(1, 2, 3, getter=get)
    assert provider.fetch("model").preview_url == ""
    with pytest.raises(ValueError, match="SHA-256"):
        write_checkpoint_sidecar(provider, "model", tmp_path, mirror_dir=None)
    assert not list(tmp_path.iterdir())


def test_civitai_numeric_string_size_and_empty_local_weight(tmp_path):
    def get(url):
        return {"files": [{"id": 3, "sizeKB": "1.5"}]}

    (tmp_path / "model.safetensors").touch()
    paths = write_checkpoint_sidecar(CivitaiProvider(1, 2, 3, getter=get), "model", tmp_path, mirror_dir=None)
    meta = json.loads(paths["metadata"].read_text(encoding="utf-8"))
    assert meta["size_expected_bytes"] == 1536
    assert meta["size"] == 0


@pytest.mark.parametrize("invalid", [True, -1, float("inf")])
def test_civitai_invalid_size(invalid):
    def get(url):
        return {"files": [{"id": 3, "sizeKB": invalid}]}

    with pytest.raises(ValueError, match="sizeKB"):
        CivitaiProvider(1, 2, 3, getter=get).fetch("model")


@pytest.mark.parametrize("field", ["stem", "archive", "image"])
def test_sidecar_paths_must_be_filenames(field, tmp_path):
    info = UpstreamModelInfo("test", "model", "", "", "", "", "", "", None, "")
    stem = "model"
    if field == "stem":
        stem = "../escape"
    elif field == "archive":
        info.raw_archive_filename = "../escape.json"
    else:
        info.readme_images = [(r"..\escape.png", b"x")]
    with pytest.raises(ValueError, match="unsafe sidecar"):
        write_checkpoint_sidecar(FakeProvider(info), stem, tmp_path / "dest", mirror_dir=None)
    assert not list(tmp_path.iterdir())


def test_hf_missing_target_stops_before_readme(monkeypatch):
    info = SimpleNamespace(sha="abc", card_data=None, siblings=[SimpleNamespace(rfilename="README.md")])
    monkeypatch.setattr("huggingface_hub.model_info", lambda repo_id: info)
    monkeypatch.setattr("huggingface_hub.hf_hub_download", lambda *a, **kw: pytest.fail("download"))
    with pytest.raises(FileNotFoundError, match="missing.safetensors"):
        HuggingFaceProvider("org/repo", "missing.safetensors").fetch("model")


@pytest.mark.parametrize("header", ["", "---\nlicense: test\n---\n"])
def test_hf_description_with_or_without_front_matter(monkeypatch, tmp_path, header):
    readme = tmp_path / "README.md"
    readme.write_text(header + "# Title\nFirst line\n---\nSecond section", encoding="utf-8")
    info = SimpleNamespace(
        sha="abc", card_data=None, tags=[], created_at=None, last_modified=None, pipeline_tag=None,
        siblings=[SimpleNamespace(rfilename=name) for name in ("README.md", "model.safetensors")],
    )
    monkeypatch.setattr("huggingface_hub.model_info", lambda repo_id: info)
    monkeypatch.setattr("huggingface_hub.hf_hub_download", lambda *a, **kw: readme)
    monkeypatch.setattr("huggingface_hub.hf_hub_url", lambda *a, **kw: "fixture")
    result = HuggingFaceProvider("org/repo", "model.safetensors").fetch("model")
    assert result.first_non_markdown_line == "First line"


def test_hf_provider_checks_siblings_before_readme_and_preview(monkeypatch, tmp_path: Path) -> None:
    download_calls: list[str] = []

    fake_info = SimpleNamespace(
        sha="abcdef1234567890",
        created_at=None,
        last_modified=None,
        pipeline_tag="text-to-image",
        tags=["krea"],
        card_data={"base_model": "krea/Krea-2-Turbo"},
        siblings=[
            SimpleNamespace(rfilename="model-fp8.safetensors", size=4096, lfs=None),
        ],
    )

    monkeypatch.setattr("huggingface_hub.model_info", lambda repo_id: fake_info)
    monkeypatch.setattr(
        "huggingface_hub.hf_hub_url",
        lambda repo_id, filename, revision=None: f"https://huggingface.co/{repo_id}/resolve/{revision}/{filename}",
    )

    def fake_download(repo_id: str, filename: str, revision: str | None = None) -> str:
        download_calls.append(filename)
        raise AssertionError("hf_hub_download should not be called when README.md is not in siblings")

    monkeypatch.setattr("huggingface_hub.hf_hub_download", fake_download)

    provider = HuggingFaceProvider("org/krea-model", "model-fp8.safetensors", download_readme_images=False)
    paths = write_checkpoint_sidecar(provider, "krea-model-fp8", tmp_path, mirror_dir=None)

    assert download_calls == []
    assert "readme" not in paths
    meta = json.loads(paths["metadata"].read_text(encoding="utf-8"))
    assert meta["preview_url"] == ""
    assert meta["modelDescription"] == ""
    assert meta["quantization"] == "FP8"
