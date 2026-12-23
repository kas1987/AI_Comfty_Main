"""Hermetic tests for scripts/rly_identity_eval.py (ADR 0043 Q3)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import rly_identity_eval as ident  # noqa: E402


def _write_rgb(path: Path, color: tuple[int, int, int], size: tuple[int, int] = (32, 40)) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, color).save(path)


def _write_ftyp_jpg(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x00\x00\x00\x18ftypisom" + b"\x00" * 24)


class CountingEmbedder:
    def __init__(self, table: dict[str, np.ndarray | None]) -> None:
        self.table = table
        self.calls: list[str] = []

    def __call__(self, path: Path) -> np.ndarray | None:
        name = Path(path).name
        self.calls.append(name)
        if name not in self.table:
            return None
        value = self.table[name]
        if value is None:
            return None
        return np.asarray(value, dtype=np.float64)


def _author_dir(tmp_path: Path) -> Path:
    author = tmp_path / "author"
    _write_rgb(author / "01.jpg", (220, 40, 40))
    _write_rgb(author / "02.jpg", (40, 40, 220))
    return author


def test_resolve_providers_cpu_always_cpu(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ident, "_cuda_execution_provider_available", lambda: True)
    assert ident.resolve_providers("cpu") == ["CPUExecutionProvider"]


def test_resolve_providers_cuda_and_auto_prefer_cuda(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ident, "_cuda_execution_provider_available", lambda: True)
    expected = ["CUDAExecutionProvider", "CPUExecutionProvider"]
    assert ident.resolve_providers("cuda") == expected
    assert ident.resolve_providers("auto") == expected


def test_resolve_providers_cuda_fails_closed_auto_falls_back(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(ident, "_cuda_execution_provider_available", lambda: False)
    with pytest.raises(RuntimeError, match="CUDAExecutionProvider"):
        ident.resolve_providers("cuda")
    assert ident.resolve_providers("auto") == ["CPUExecutionProvider"]


def test_resolve_providers_rejects_unknown_device() -> None:
    with pytest.raises(ValueError, match="device must be one of"):
        ident.resolve_providers("tpu")


def test_cosine_none_zero_norm_and_nan_return_none() -> None:
    unit = [1.0, 0.0, 0.0]
    assert ident.cosine_similarity(None, unit) is None
    assert ident.cosine_similarity(unit, None) is None
    assert ident.cosine_similarity([0.0, 0.0, 0.0], unit) is None
    assert ident.cosine_similarity(unit, [0.0, 0.0, 0.0]) is None
    assert ident.cosine_similarity([float("nan"), 1.0], unit) is None
    assert ident.cosine_similarity([float("inf"), 0.0], unit) is None
    assert ident.cosine_similarity(unit, unit) == pytest.approx(1.0)


def test_ftyp_video_skipped_even_when_named_jpg(tmp_path: Path) -> None:
    author = tmp_path / "author"
    _write_rgb(author / "01.jpg", (10, 20, 30))
    _write_ftyp_jpg(author / "02.jpg")
    names = [path.name for path in ident.iter_author_images(author)]
    assert names == ["01.jpg"]
    assert ident.is_ftyp_container(author / "02.jpg") is True
    assert ident.is_readable_author_image(author / "02.jpg") is False


def test_centroid_is_unit_norm(tmp_path: Path) -> None:
    author = _author_dir(tmp_path)
    embed = CountingEmbedder(
        {
            "01.jpg": np.array([1.0, 0.0, 0.0]),
            "02.jpg": np.array([0.0, 1.0, 0.0]),
        }
    )
    centroid = ident.compute_or_load_centroid(author, embed_fn=embed)
    assert float(np.linalg.norm(centroid)) == pytest.approx(1.0)
    assert centroid[0] == pytest.approx(centroid[1])


def test_cache_hit_skips_reembedding(tmp_path: Path) -> None:
    author = _author_dir(tmp_path)
    cache_dir = tmp_path / "cache"
    embed = CountingEmbedder(
        {
            "01.jpg": np.array([1.0, 0.0, 0.0]),
            "02.jpg": np.array([0.0, 1.0, 0.0]),
        }
    )
    first = ident.compute_or_load_centroid(
        author, embed_fn=embed, cache_dir=cache_dir, character_key="phoenix"
    )
    assert embed.calls == ["01.jpg", "02.jpg"]
    second = ident.compute_or_load_centroid(
        author, embed_fn=embed, cache_dir=cache_dir, character_key="phoenix"
    )
    assert embed.calls == ["01.jpg", "02.jpg"]
    np.testing.assert_allclose(first, second)
    cache_files = list(cache_dir.glob("*.centroid.json"))
    assert len(cache_files) == 1
    cached = json.loads(cache_files[0].read_text(encoding="utf-8"))
    assert cached["schema"] == ident.CACHE_SCHEMA
    json.dumps(cached, allow_nan=False)


def test_mtime_change_invalidates_cache(tmp_path: Path) -> None:
    author = _author_dir(tmp_path)
    cache_dir = tmp_path / "cache"
    embed = CountingEmbedder(
        {
            "01.jpg": np.array([1.0, 0.0, 0.0]),
            "02.jpg": np.array([0.0, 1.0, 0.0]),
        }
    )
    ident.compute_or_load_centroid(
        author, embed_fn=embed, cache_dir=cache_dir, character_key="phoenix"
    )
    target = author / "01.jpg"
    stat = target.stat()
    os.utime(target, ns=(stat.st_atime_ns, stat.st_mtime_ns + 5_000_000))
    ident.compute_or_load_centroid(
        author, embed_fn=embed, cache_dir=cache_dir, character_key="phoenix"
    )
    assert embed.calls == ["01.jpg", "02.jpg", "01.jpg", "02.jpg"]


def test_size_change_invalidates_cache(tmp_path: Path) -> None:
    author = _author_dir(tmp_path)
    cache_dir = tmp_path / "cache"
    embed = CountingEmbedder(
        {
            "01.jpg": np.array([1.0, 0.0, 0.0]),
            "02.jpg": np.array([0.0, 1.0, 0.0]),
        }
    )
    ident.compute_or_load_centroid(
        author, embed_fn=embed, cache_dir=cache_dir, character_key="phoenix"
    )
    _write_rgb(author / "02.jpg", (40, 40, 220), size=(48, 60))
    ident.compute_or_load_centroid(
        author, embed_fn=embed, cache_dir=cache_dir, character_key="phoenix"
    )
    assert embed.calls.count("01.jpg") == 2
    assert embed.calls.count("02.jpg") == 2


def test_evaluate_images_mocked_embedder_scores(tmp_path: Path) -> None:
    author = _author_dir(tmp_path)
    still = tmp_path / "still.png"
    base = tmp_path / "base.png"
    _write_rgb(still, (200, 30, 30), size=(40, 60))
    _write_rgb(base, (30, 30, 200), size=(40, 60))
    embed = CountingEmbedder(
        {
            "01.jpg": np.array([1.0, 0.0, 0.0]),
            "02.jpg": np.array([0.0, 1.0, 0.0]),
            "still.png": np.array([1.0, 0.0, 0.0]),
            "base.png": np.array([0.0, 1.0, 0.0]),
        }
    )
    report = ident.evaluate_images(
        author,
        [{"id": "still-a", "path": str(still)}],
        base_image=base,
        cache_dir=tmp_path / "cache",
        embed_fn=embed,
        device="cpu",
        character_key="phoenix",
    )
    row = report["rows"][0]
    assert row["id"] == "still-a"
    assert row["cos_auth"] == pytest.approx(0.70710678118, rel=1e-6)
    assert row["cos_auth_max"] == pytest.approx(1.0)
    assert row["cos_base"] == pytest.approx(0.0)
    assert row["mae_base"] is not None and row["mae_base"] > 0
    assert report["centroid_norm"] == pytest.approx(1.0)
    ident.dumps_strict(report)


def test_evaluate_images_cache_hit_does_not_reembed_author(tmp_path: Path) -> None:
    author = _author_dir(tmp_path)
    still = tmp_path / "still.png"
    _write_rgb(still, (12, 34, 56))
    embed = CountingEmbedder(
        {
            "01.jpg": np.array([1.0, 0.0, 0.0]),
            "02.jpg": np.array([0.0, 1.0, 0.0]),
            "still.png": np.array([0.5, 0.5, 0.0]),
        }
    )
    kwargs = dict(
        author_dir=author,
        items=[still],
        cache_dir=tmp_path / "cache",
        embed_fn=embed,
        device="cpu",
        character_key="phoenix",
    )
    ident.evaluate_images(**kwargs)
    first_author_calls = [name for name in embed.calls if name in {"01.jpg", "02.jpg"}]
    ident.evaluate_images(**kwargs)
    second_author_calls = [name for name in embed.calls if name in {"01.jpg", "02.jpg"}]
    assert first_author_calls == ["01.jpg", "02.jpg"]
    assert second_author_calls == ["01.jpg", "02.jpg"]
    assert embed.calls.count("still.png") == 2


def test_dumps_strict_rejects_nan() -> None:
    with pytest.raises(ValueError):
        ident.dumps_strict({"cos_auth": float("nan")})
    with pytest.raises(ValueError):
        json.dumps({"cos_auth": float("nan")}, allow_nan=False)


def test_cli_output_json_is_strict(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    author = _author_dir(tmp_path)
    still = tmp_path / "still.png"
    _write_rgb(still, (9, 9, 9))
    out = tmp_path / "eval.json"
    embed = CountingEmbedder(
        {
            "01.jpg": np.array([1.0, 0.0, 0.0]),
            "02.jpg": np.array([0.0, 1.0, 0.0]),
            "still.png": np.array([1.0, 0.0, 0.0]),
        }
    )
    monkeypatch.setattr(ident, "make_insightface_embedder", lambda **_kwargs: embed)
    rc = ident.main(
        [
            "--author-dir",
            str(author),
            "--image",
            str(still),
            "--cache-dir",
            str(tmp_path / "cache"),
            "--character-key",
            "phoenix",
            "--device",
            "cpu",
            "--output-json",
            str(out),
        ]
    )
    assert rc == 0
    payload = json.loads(out.read_text(encoding="utf-8"))
    json.dumps(payload, allow_nan=False)
    assert payload["rows"][0]["cos_auth"] is not None
    assert "NaN" not in out.read_text(encoding="utf-8")


def test_ftyp_author_file_is_not_embedded(tmp_path: Path) -> None:
    author = tmp_path / "author"
    _write_rgb(author / "01.jpg", (1, 2, 3))
    _write_ftyp_jpg(author / "clip.jpg")
    embed = CountingEmbedder({"01.jpg": np.array([0.0, 0.0, 1.0]), "clip.jpg": np.array([1.0, 0.0, 0.0])})
    ident.compute_or_load_centroid(author, embed_fn=embed)
    assert embed.calls == ["01.jpg"]


def _write_ftyp_brand(path: Path, brand: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x00\x00\x00\x18ftyp" + brand + b"\x00" * 24)


def test_avif_heic_ftyp_is_not_treated_as_video(tmp_path: Path) -> None:
    avif = tmp_path / "still.avif"
    heic = tmp_path / "still.heic"
    _write_ftyp_brand(avif, b"avif")
    _write_ftyp_brand(heic, b"heic")
    assert ident.is_ftyp_container(avif) is True
    assert ident.is_ftyp_video(avif) is False
    assert ident.is_ftyp_video(heic) is False
    assert ident.is_ftyp_video(tmp_path / "missing.jpg") is False


def test_unreadable_author_jpg_is_excluded_from_cache_key(tmp_path: Path) -> None:
    author = tmp_path / "author"
    _write_rgb(author / "01.jpg", (10, 20, 30))
    (author / "bad.jpg").write_bytes(b"not-an-image")
    names = [path.name for path in ident.iter_author_images(author)]
    assert names == ["01.jpg"]
    key_with_junk = ident.author_cache_key(author)
    (author / "bad.jpg").unlink()
    assert ident.author_cache_key(author) == key_with_junk


def test_cache_key_changes_with_embedder_metadata(tmp_path: Path) -> None:
    author = _author_dir(tmp_path)
    cache_dir = tmp_path / "cache"
    embed = CountingEmbedder(
        {
            "01.jpg": np.array([1.0, 0.0, 0.0]),
            "02.jpg": np.array([0.0, 1.0, 0.0]),
        }
    )
    ident.compute_or_load_centroid(
        author,
        embed_fn=embed,
        cache_dir=cache_dir,
        character_key="phoenix",
        model_name="buffalo_l",
        model_root=tmp_path / "root_a",
        providers=["CPUExecutionProvider"],
    )
    ident.compute_or_load_centroid(
        author,
        embed_fn=embed,
        cache_dir=cache_dir,
        character_key="phoenix",
        model_name="antelopev2",
        model_root=tmp_path / "root_a",
        providers=["CPUExecutionProvider"],
    )
    assert embed.calls == ["01.jpg", "02.jpg", "01.jpg", "02.jpg"]
    cache_files = list(cache_dir.glob("*.centroid.json"))
    assert len(cache_files) == 2
    buffalo_key = ident.author_cache_key(
        author,
        character_key="phoenix",
        model_name="buffalo_l",
        model_root=tmp_path / "root_a",
        providers=["CPUExecutionProvider"],
    )
    buffalo_cache = cache_dir / f"{buffalo_key}.centroid.json"
    payload = json.loads(buffalo_cache.read_text(encoding="utf-8"))
    payload["model_name"] = "spoofed"
    buffalo_cache.write_text(json.dumps(payload), encoding="utf-8")
    ident.compute_or_load_centroid(
        author,
        embed_fn=embed,
        cache_dir=cache_dir,
        character_key="phoenix",
        model_name="buffalo_l",
        model_root=tmp_path / "root_a",
        providers=["CPUExecutionProvider"],
    )
    assert embed.calls.count("01.jpg") == 3


def test_zero_norm_or_nan_cache_is_a_miss(tmp_path: Path) -> None:
    author = _author_dir(tmp_path)
    cache_dir = tmp_path / "cache"
    embed = CountingEmbedder(
        {
            "01.jpg": np.array([1.0, 0.0, 0.0]),
            "02.jpg": np.array([0.0, 1.0, 0.0]),
        }
    )
    ident.compute_or_load_centroid(
        author, embed_fn=embed, cache_dir=cache_dir, character_key="phoenix"
    )
    cache_file = next(cache_dir.glob("*.centroid.json"))
    payload = json.loads(cache_file.read_text(encoding="utf-8"))
    payload["centroid"] = [0.0, 0.0, 0.0]
    cache_file.write_text(json.dumps(payload), encoding="utf-8")
    ident.compute_or_load_centroid(
        author, embed_fn=embed, cache_dir=cache_dir, character_key="phoenix"
    )
    assert embed.calls.count("01.jpg") == 2

    payload = json.loads(cache_file.read_text(encoding="utf-8"))
    payload["centroid"] = [float("nan"), 0.0, 1.0]
    cache_file.write_text(json.dumps(payload), encoding="utf-8")
    ident.compute_or_load_centroid(
        author, embed_fn=embed, cache_dir=cache_dir, character_key="phoenix"
    )
    assert embed.calls.count("01.jpg") == 3

    payload = json.loads(cache_file.read_text(encoding="utf-8"))
    payload["embeddings"]["01.jpg"] = [float("nan"), 0.0, 0.0]
    cache_file.write_text(json.dumps(payload), encoding="utf-8")
    ident.compute_or_load_centroid(
        author, embed_fn=embed, cache_dir=cache_dir, character_key="phoenix"
    )
    assert embed.calls.count("01.jpg") == 4


def test_cache_filename_uses_hash_not_sanitized_character_key(tmp_path: Path) -> None:
    author = _author_dir(tmp_path)
    cache_dir = tmp_path / "cache"
    embed = CountingEmbedder(
        {
            "01.jpg": np.array([1.0, 0.0, 0.0]),
            "02.jpg": np.array([0.0, 1.0, 0.0]),
        }
    )
    ident.compute_or_load_centroid(
        author, embed_fn=embed, cache_dir=cache_dir, character_key="a/b"
    )
    ident.compute_or_load_centroid(
        author, embed_fn=embed, cache_dir=cache_dir, character_key="a_b"
    )
    names = sorted(path.name for path in cache_dir.glob("*.centroid.json"))
    assert len(names) == 2
    assert all(name.endswith(".centroid.json") for name in names)
    assert "a_b.centroid.json" not in names
    key_ab = ident.author_cache_key(
        author,
        character_key="a/b",
        model_name=ident.DEFAULT_MODEL_NAME,
        model_root=ident.DEFAULT_INSIGHTFACE_ROOT,
        providers=["CPUExecutionProvider"],
    )
    assert f"{key_ab}.centroid.json" in names


def test_cli_validates_author_dir_before_embedder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def boom(**_kwargs):
        raise AssertionError("InsightFace must not be constructed")

    monkeypatch.setattr(ident, "make_insightface_embedder", boom)
    rc = ident.main(
        [
            "--author-dir",
            str(tmp_path / "missing"),
            "--image",
            str(tmp_path / "still.png"),
            "--device",
            "cpu",
        ]
    )
    captured = capsys.readouterr()
    assert rc == 2
    assert "author dir not found" in captured.err
    assert captured.err.count("\n") == 1


def test_cli_bad_items_json_returns_2_before_embedder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    author = _author_dir(tmp_path)
    items = tmp_path / "items.json"
    items.write_text("{not json", encoding="utf-8")

    def boom(**_kwargs):
        raise AssertionError("InsightFace must not be constructed")

    monkeypatch.setattr(ident, "make_insightface_embedder", boom)
    rc = ident.main(
        [
            "--author-dir",
            str(author),
            "--items-json",
            str(items),
            "--device",
            "cpu",
        ]
    )
    captured = capsys.readouterr()
    assert rc == 2
    assert captured.err.strip()
    assert "\n" not in captured.err.strip()


def test_cli_cuda_unavailable_returns_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    author = _author_dir(tmp_path)
    still = tmp_path / "still.png"
    _write_rgb(still, (1, 2, 3))
    monkeypatch.setattr(ident, "_cuda_execution_provider_available", lambda: False)
    rc = ident.main(
        [
            "--author-dir",
            str(author),
            "--image",
            str(still),
            "--device",
            "cuda",
        ]
    )
    captured = capsys.readouterr()
    assert rc == 2
    assert "CUDAExecutionProvider" in captured.err


def test_item_path_accepts_still_path() -> None:
    assert ident._item_path({"still_path": "a.png", "slug": "phoenix"}) == Path("a.png")


def test_item_path_precedence_and_agreement() -> None:
    # Agreeing values resolve to the shared path without raising.
    assert ident._item_path({"path": "p.png", "still_path": "p.png"}) == Path("p.png")
    assert ident._item_path({"still_path": "s.png", "image": "s.png"}) == Path("s.png")


def test_load_items_unwraps_stills_envelope(tmp_path: Path) -> None:
    payload = {"stills": [{"still_path": "a.png", "slug": "phoenix"}]}
    items_json = tmp_path / "items.json"
    items_json.write_text(json.dumps(payload), encoding="utf-8")
    loaded = ident._load_items(items_json, [])
    assert loaded == [{"still_path": "a.png", "slug": "phoenix"}]
    assert ident._item_path(loaded[0]) == Path("a.png")


def test_item_path_conflicting_keys_fail_loud() -> None:
    with pytest.raises(ValueError, match="conflicting image paths"):
        ident._item_path({"path": "a.png", "still_path": "b.png"})
    with pytest.raises(ValueError, match="conflicting image paths"):
        ident._item_path({"still_path": "a.png", "image": "b.png"})
    with pytest.raises(ValueError, match="conflicting image paths"):
        ident._item_path({"image": "a.png", "file": "b.png"})


def test_item_path_empty_and_missing_keys_fail_loud() -> None:
    for bad in ({}, {"slug": "phoenix"}, {"path": ""}, {"still_path": "  "}, {"image": None}):
        with pytest.raises(ValueError, match="missing an image path"):
            ident._item_path(bad)
    with pytest.raises(ValueError, match="missing an image path"):
        ident._item_path(123)


def _two_stills(tmp_path: Path) -> tuple[Path, Path]:
    still_a = tmp_path / "a.png"
    still_b = tmp_path / "b.png"
    _write_rgb(still_a, (200, 30, 30), size=(40, 60))
    _write_rgb(still_b, (30, 30, 200), size=(40, 60))
    return still_a, still_b


def _two_still_embed() -> CountingEmbedder:
    return CountingEmbedder(
        {
            "01.jpg": np.array([1.0, 0.0, 0.0]),
            "02.jpg": np.array([0.0, 1.0, 0.0]),
            "a.png": np.array([1.0, 0.0, 0.0]),
            "b.png": np.array([0.0, 1.0, 0.0]),
        }
    )


def test_multi_slug_without_character_key_raises(tmp_path: Path) -> None:
    author = _author_dir(tmp_path)
    still_a, still_b = _two_stills(tmp_path)
    items = [
        {"id": "c-row", "path": str(still_a), "slug": "christine"},
        {"id": "p-row", "path": str(still_b), "slug": "phoenix"},
    ]
    with pytest.raises(ValueError, match="character-key"):
        ident.evaluate_images(author, items, embed_fn=_two_still_embed(), device="cpu")


def test_multi_slug_scores_only_matching_character(tmp_path: Path) -> None:
    author = _author_dir(tmp_path)
    still_a, still_b = _two_stills(tmp_path)
    items = [
        {"id": "c-row", "path": str(still_a), "slug": "christine"},
        {"id": "p-row", "path": str(still_b), "slug": "  PHOENIX "},
    ]
    report = ident.evaluate_images(
        author, items, embed_fn=_two_still_embed(), device="cpu", character_key="Phoenix"
    )
    assert [row["id"] for row in report["rows"]] == ["p-row"]
    ident.dumps_strict(report)


def test_multi_slug_zero_match_raises(tmp_path: Path) -> None:
    author = _author_dir(tmp_path)
    still_a, still_b = _two_stills(tmp_path)
    items = [
        {"id": "c-row", "path": str(still_a), "slug": "christine"},
        {"id": "p-row", "path": str(still_b), "slug": "phoenix"},
    ]
    with pytest.raises(ValueError, match="no items match"):
        ident.evaluate_images(
            author, items, embed_fn=_two_still_embed(), device="cpu", character_key="nobody"
        )


def test_single_normalized_slug_needs_no_key(tmp_path: Path) -> None:
    author = _author_dir(tmp_path)
    still_a, still_b = _two_stills(tmp_path)
    items = [
        {"id": "p-one", "path": str(still_a), "slug": "Phoenix"},
        {"id": "p-two", "path": str(still_b), "slug": " phoenix "},
    ]
    report = ident.evaluate_images(author, items, embed_fn=_two_still_embed(), device="cpu")
    assert [row["id"] for row in report["rows"]] == ["p-one", "p-two"]


def test_forged_scores_never_passthrough(tmp_path: Path) -> None:
    author = _author_dir(tmp_path)
    still = tmp_path / "still.png"
    base = tmp_path / "base.png"
    _write_rgb(still, (200, 30, 30), size=(40, 60))
    _write_rgb(base, (30, 30, 200), size=(40, 60))
    embed = CountingEmbedder(
        {
            "01.jpg": np.array([1.0, 0.0, 0.0]),
            "02.jpg": np.array([0.0, 1.0, 0.0]),
            "still.png": np.array([1.0, 0.0, 0.0]),
            "base.png": np.array([0.0, 1.0, 0.0]),
        }
    )
    report = ident.evaluate_images(
        author,
        [
            {
                "id": "s",
                "path": str(still),
                "cos_auth": 0.99,
                "cos_auth_max": 0.99,
                "cos_base": 0.99,
                "mae_base": 0.0,
                "note": "kept",
            }
        ],
        base_image=base,
        embed_fn=embed,
        device="cpu",
        character_key="phoenix",
    )
    row = report["rows"][0]
    assert row["cos_auth"] == pytest.approx(0.70710678118, rel=1e-6)
    assert row["cos_auth_max"] == pytest.approx(1.0)
    assert row["cos_base"] == pytest.approx(0.0)
    assert row["mae_base"] is not None and row["mae_base"] > 0
    assert row["note"] == "kept"


def test_row_path_preserves_original_string(tmp_path: Path) -> None:
    author = _author_dir(tmp_path)
    subdir = tmp_path / "stills"
    still = subdir / "a.png"
    _write_rgb(still, (200, 30, 30), size=(40, 60))
    weird = str(subdir) + (os.sep * 2) + "a.png"
    assert weird != str(Path(weird))
    report = ident.evaluate_images(
        author,
        [{"id": "weird", "path": weird}],
        embed_fn=_two_still_embed(),
        device="cpu",
    )
    assert report["rows"][0]["path"] == weird
    assert report["rows"][0]["identity_status"] == "scored"
    assert report["rows"][0]["fail_reason"] is None


def test_strict_path_types_rejected() -> None:
    for bad in (["a.png"], False, "", "   ", 123, {"a": 1}):
        with pytest.raises(ValueError):
            ident._item_path({"path": bad})
    assert ident._item_path({"path": Path("a.png")}) == Path("a.png")


def test_nul_path_rejected() -> None:
    with pytest.raises(ValueError, match="NUL"):
        ident._item_path({"path": "a\x00.png"})
    with pytest.raises(ValueError, match="NUL"):
        ident._item_path("a\x00.png")


def test_items_validated_before_embedder_init(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    author = _author_dir(tmp_path)

    def boom(**_kwargs):
        raise AssertionError("embedder must not be constructed")

    monkeypatch.setattr(ident, "make_insightface_embedder", boom)
    with pytest.raises(ValueError):
        ident.evaluate_images(author, [{"path": ["a.png"]}], device="cpu")
    with pytest.raises(ValueError, match="character-key"):
        ident.evaluate_images(
            author,
            [
                {"path": "a.png", "slug": "christine"},
                {"path": "b.png", "slug": "phoenix"},
            ],
            device="cpu",
        )


def test_items_and_stills_together_rejected(tmp_path: Path) -> None:
    manifest = tmp_path / "items.json"
    manifest.write_text(
        json.dumps({"items": [{"path": "a.png"}], "stills": [{"path": "b.png"}]}),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="both"):
        ident._load_items(manifest, [])


def test_bom_manifest_loads(tmp_path: Path) -> None:
    manifest = tmp_path / "items.json"
    manifest.write_text(json.dumps([{"path": "a.png"}]), encoding="utf-8-sig")
    assert manifest.read_bytes()[:3] == b"\xef\xbb\xbf"
    assert ident._load_items(manifest, []) == [{"path": "a.png"}]


def test_backslash_forward_slash_paths_agree() -> None:
    assert ident._item_path({"path": "s\\a.png", "still_path": "s/a.png"}) == Path("s/a.png")
    assert ident._item_path({"path": "S/A.png", "still_path": "s/a.png"}) == Path("S/A.png")
    with pytest.raises(ValueError, match="conflicting image paths"):
        ident._item_path({"path": "s/a.png", "still_path": "s/b.png"})


def test_none_embed_records_unscored_no_face(tmp_path: Path) -> None:
    author = _author_dir(tmp_path)
    still = tmp_path / "still.png"
    _write_rgb(still, (9, 9, 9))
    embed = CountingEmbedder(
        {
            "01.jpg": np.array([1.0, 0.0, 0.0]),
            "02.jpg": np.array([0.0, 1.0, 0.0]),
            "still.png": None,
        }
    )
    report = ident.evaluate_images(
        author, [still], embed_fn=embed, device="cpu", character_key="phoenix"
    )
    row = report["rows"][0]
    assert row["cos_auth"] is None
    assert row["identity_status"] == "unscored_no_face"
    assert row["fail_reason"] == "no_face"
    ident.dumps_strict(report)


def test_embed_exception_records_unscored_error(tmp_path: Path) -> None:
    author = _author_dir(tmp_path)
    still = tmp_path / "still.png"
    _write_rgb(still, (9, 9, 9))

    class Boom:
        def __call__(self, path: Path):
            name = Path(path).name
            if name == "still.png":
                raise RuntimeError("detector exploded")
            if name == "01.jpg":
                return np.array([1.0, 0.0, 0.0])
            if name == "02.jpg":
                return np.array([0.0, 1.0, 0.0])
            return None

    report = ident.evaluate_images(
        author, [still], embed_fn=Boom(), device="cpu", character_key="phoenix"
    )
    row = report["rows"][0]
    assert row["cos_auth"] is None
    assert row["identity_status"] == "unscored_error"
    assert "detector exploded" in (row["fail_reason"] or "")


def test_skipped_author_plates_are_listed(tmp_path: Path) -> None:
    author = _author_dir(tmp_path)
    still = tmp_path / "still.png"
    _write_rgb(still, (9, 9, 9))
    embed = CountingEmbedder(
        {
            "01.jpg": np.array([1.0, 0.0, 0.0]),
            "02.jpg": None,
            "still.png": np.array([1.0, 0.0, 0.0]),
        }
    )
    report = ident.evaluate_images(
        author, [still], embed_fn=embed, device="cpu", character_key="phoenix"
    )
    assert report["n_author_embedded"] == 1
    skipped = report["skipped_author_plates"]
    assert skipped == [{"name": "02.jpg", "reason": "no_face"}]
    assert report["rows"][0]["identity_status"] == "scored"


def test_cli_null_candidate_still_exits_0(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    author = _author_dir(tmp_path)
    still = tmp_path / "still.png"
    _write_rgb(still, (9, 9, 9))
    out = tmp_path / "eval.json"
    embed = CountingEmbedder(
        {
            "01.jpg": np.array([1.0, 0.0, 0.0]),
            "02.jpg": np.array([0.0, 1.0, 0.0]),
            "still.png": None,
        }
    )
    monkeypatch.setattr(ident, "make_insightface_embedder", lambda **_kwargs: embed)
    rc = ident.main(
        [
            "--author-dir",
            str(author),
            "--image",
            str(still),
            "--device",
            "cpu",
            "--output-json",
            str(out),
        ]
    )
    assert rc == 0
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["rows"][0]["cos_auth"] is None
    assert payload["rows"][0]["identity_status"] == "unscored_no_face"
