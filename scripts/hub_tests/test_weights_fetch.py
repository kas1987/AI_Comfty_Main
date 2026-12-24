"""Tests for scripts/weights_fetch.py."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from weights_fetch import (  # noqa: E402
    DEFAULT_KREA2_FP8_TARGETS,
    GIB,
    WeightTarget,
    _filter_targets,
    fetch_weights,
)


class FakeTransport:
    """In-memory/tmp_path fake transport for testing fetch_weights."""

    def __init__(self, *, hf_bytes: int = 1024, civitai_bytes: int = 1024) -> None:
        self.hf_bytes = hf_bytes
        self.civitai_bytes = civitai_bytes
        self.hf_calls: list[tuple[str, Path, int]] = []
        self.civitai_calls: list[tuple[str, Path, str]] = []

    def download_hf(self, target: WeightTarget, dest: Path, workers: int) -> Path:
        self.hf_calls.append((target.local_name, dest, workers))
        out = dest / target.remote_name
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(b"x" * self.hf_bytes)
        return out

    def download_civitai(
        self, target: WeightTarget, tmp_path: Path, token: str
    ) -> None:
        self.civitai_calls.append((target.local_name, tmp_path, token))
        tmp_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path.write_bytes(b"y" * self.civitai_bytes)


def _tiny_bounds(min_bytes: int = 500, max_bytes: int = 2000) -> tuple[float, float]:
    return (min_bytes / GIB, max_bytes / GIB)


def test_idempotent_skip(tmp_path: Path) -> None:
    min_gb, max_gb = _tiny_bounds()
    target = WeightTarget(
        kind="hf",
        repo="org/repo",
        remote_name="model.safetensors",
        local_name="model.safetensors",
        min_gb=min_gb,
        max_gb=max_gb,
    )
    existing = tmp_path / "model.safetensors"
    existing.write_bytes(b"a" * 1024)

    transport = FakeTransport()
    hook_calls: list[str] = []

    results = fetch_weights(
        [target],
        tmp_path,
        pause_seconds=0,
        transport=transport,
        sidecar_hook=lambda t, d: hook_calls.append(t.local_name),
    )

    assert len(results) == 1
    assert results[0].status == "skipped"
    assert results[0].size_bytes == 1024
    assert transport.hf_calls == []
    assert hook_calls == []


def test_civitai_size_band_rejection_cleans_partial(tmp_path: Path) -> None:
    min_gb, max_gb = _tiny_bounds(min_bytes=500, max_bytes=2000)
    target = WeightTarget(
        kind="civitai",
        model_id=1,
        version_id=2,
        file_id=3,
        local_name="lustify.safetensors",
        min_gb=min_gb,
        max_gb=max_gb,
    )
    transport = FakeTransport(civitai_bytes=100)  # undersized

    results = fetch_weights(
        [target],
        tmp_path,
        pause_seconds=0,
        transport=transport,
        token_resolver=lambda kind: "tok_123" if kind == "civitai" else None,
    )

    assert len(results) == 1
    assert results[0].status == "failed"
    assert "size out of band" in results[0].detail
    assert not (tmp_path / "lustify.safetensors").exists()
    assert not (tmp_path / "lustify.safetensors.partial").exists()


def test_nested_hf_move_and_empty_subdir_cleanup(tmp_path: Path) -> None:
    min_gb, max_gb = _tiny_bounds()
    target = WeightTarget(
        kind="hf",
        repo="colosslabs/repo",
        remote_name="diffusion_models/nested/coloss.safetensors",
        local_name="coloss_local.safetensors",
        min_gb=min_gb,
        max_gb=max_gb,
    )
    unrelated = tmp_path / "keep_me" / "note.txt"
    unrelated.parent.mkdir(parents=True)
    unrelated.write_text("keep", encoding="utf-8")

    transport = FakeTransport(hf_bytes=1024)
    results = fetch_weights(
        [target],
        tmp_path,
        pause_seconds=0,
        transport=transport,
    )

    assert len(results) == 1
    assert results[0].status == "downloaded"
    assert (tmp_path / "coloss_local.safetensors").is_file()
    assert not (tmp_path / "diffusion_models").exists()
    assert unrelated.is_file()


def test_max_items_limit(tmp_path: Path) -> None:
    min_gb, max_gb = _tiny_bounds()
    targets = [
        WeightTarget(
            kind="hf",
            repo="org/r1",
            remote_name="a.safetensors",
            local_name="a.safetensors",
            min_gb=min_gb,
            max_gb=max_gb,
        ),
        WeightTarget(
            kind="hf",
            repo="org/r2",
            remote_name="b.safetensors",
            local_name="b.safetensors",
            min_gb=min_gb,
            max_gb=max_gb,
        ),
        WeightTarget(
            kind="hf",
            repo="org/r3",
            remote_name="c.safetensors",
            local_name="c.safetensors",
            min_gb=min_gb,
            max_gb=max_gb,
        ),
    ]
    transport = FakeTransport(hf_bytes=1024)

    results = fetch_weights(
        targets,
        tmp_path,
        max_items=2,
        pause_seconds=0,
        transport=transport,
    )

    assert [r.local_name for r in results] == ["a.safetensors", "b.safetensors"]
    assert len(transport.hf_calls) == 2
    assert not (tmp_path / "c.safetensors").exists()


def test_civitai_missing_token_skips(tmp_path: Path) -> None:
    min_gb, max_gb = _tiny_bounds()
    target = WeightTarget(
        kind="civitai",
        model_id=573152,
        version_id=3112728,
        file_id=2997637,
        local_name="lustify-v10-krea-turbo-fp8.safetensors",
        min_gb=min_gb,
        max_gb=max_gb,
    )
    transport = FakeTransport(civitai_bytes=1024)

    results = fetch_weights(
        [target],
        tmp_path,
        pause_seconds=0,
        transport=transport,
        token_resolver=lambda _kind: None,
    )

    assert len(results) == 1
    assert results[0].status == "skipped"
    assert "missing civitai token" in results[0].detail
    assert transport.civitai_calls == []


def test_sidecar_hook_invoked_only_on_download(tmp_path: Path) -> None:
    min_gb, max_gb = _tiny_bounds()
    t_dl = WeightTarget(
        kind="hf",
        repo="org/r1",
        remote_name="dl.safetensors",
        local_name="dl.safetensors",
        min_gb=min_gb,
        max_gb=max_gb,
    )
    t_skip = WeightTarget(
        kind="hf",
        repo="org/r2",
        remote_name="skip.safetensors",
        local_name="skip.safetensors",
        min_gb=min_gb,
        max_gb=max_gb,
    )
    (tmp_path / "skip.safetensors").write_bytes(b"z" * 1024)

    hook_calls: list[tuple[str, Path]] = []
    transport = FakeTransport(hf_bytes=1024)

    results = fetch_weights(
        [t_dl, t_skip],
        tmp_path,
        pause_seconds=0,
        transport=transport,
        sidecar_hook=lambda t, d: hook_calls.append((t.local_name, d)),
    )

    assert [r.status for r in results] == ["downloaded", "skipped"]
    assert hook_calls == [("dl.safetensors", tmp_path)]


def test_filter_targets_by_stem_or_filename() -> None:
    matched = _filter_targets(
        DEFAULT_KREA2_FP8_TARGETS,
        "Krea2-Ronin-V1-fp8, lustify-v10-krea-turbo-fp8.safetensors",
    )
    assert [t.local_name for t in matched] == [
        "Krea2-Ronin-V1-fp8.safetensors",
        "lustify-v10-krea-turbo-fp8.safetensors",
    ]


@pytest.mark.parametrize(("local", "remote"), [
    ("../keep", "x"), ("..\\keep", "x"), ("C:keep", "x"), ("x:stream", "x"),
    ("x", "../keep"), ("x", "nested/../../keep"), ("x", "/absolute"), ("x", ""),
])
def test_unsafe_names_rejected_before_transport(tmp_path, local, remote):
    keep = tmp_path / "keep"
    keep.write_bytes(b"preserve")
    transport = FakeTransport()
    target = WeightTarget("hf", local, remote_name=remote)
    result, = fetch_weights([target], tmp_path / "dest", transport=transport)
    assert result.status == "failed"
    assert not transport.hf_calls
    assert keep.read_bytes() == b"preserve"


def test_hf_transport_cannot_move_external_file(tmp_path, monkeypatch):
    keep = tmp_path / "keep"
    keep.write_bytes(b"preserve")
    transport = FakeTransport()
    monkeypatch.setattr(transport, "download_hf", lambda *args: keep)
    target = WeightTarget("hf", "x", remote_name="x", min_gb=0)
    result, = fetch_weights([target], tmp_path / "dest", transport=transport)
    assert result.status == "failed"
    assert keep.read_bytes() == b"preserve"
    assert not (tmp_path / "dest" / "x").exists()


@pytest.mark.parametrize("kind", ["hf", "civitai"])
def test_failed_replacement_preserves_old_weight(tmp_path, kind):
    weight = tmp_path / "model"
    weight.write_bytes(b"old")
    target = WeightTarget(kind, "model", remote_name="model")
    result, = fetch_weights([target], tmp_path, transport=FakeTransport(),
                            token_resolver=lambda _: "fake")
    assert result.status == "failed"
    assert weight.read_bytes() == b"old"
    assert list(tmp_path.iterdir()) == [weight]


def test_civitai_adapter_strips_authorization_on_redirect(tmp_path, monkeypatch):
    import io
    import urllib.request

    from weights_fetch import CivitaiHttpAdapter

    seen_requests: list[urllib.request.Request] = []

    class FakeRedirectResp(io.BytesIO):
        status = 307
        code = 307
        reason = "Temporary Redirect"
        headers = {"Location": "https://r2.example.invalid/signed?sig=abc"}

        def geturl(self):
            return "https://civitai.com/api/download/models/1?fileId=2"

    class FakeFinalResp(io.BytesIO):
        status = 200
        code = 200
        reason = "OK"
        headers = {}

        def geturl(self):
            return "https://r2.example.invalid/signed?sig=abc"

    def fake_build_opener(*handlers):
        class _Opener:
            def open(self, req, timeout=120):
                seen_requests.append(req)
                redir_req = handlers[0].redirect_request(
                    req,
                    FakeRedirectResp(b""),
                    307,
                    "Temporary Redirect",
                    {"Location": "https://r2.example.invalid/signed?sig=abc"},
                    "https://r2.example.invalid/signed?sig=abc",
                )
                seen_requests.append(redir_req)
                return FakeFinalResp(b"payload")

        return _Opener()

    monkeypatch.setattr(urllib.request, "build_opener", fake_build_opener)
    out = tmp_path / "model.partial"
    target = WeightTarget("civitai", "model.safetensors", version_id=1, file_id=2)
    CivitaiHttpAdapter().download_civitai(target, out, "secret-token")
    assert out.read_bytes() == b"payload"
    assert seen_requests[0].get_header("Authorization") == "Bearer secret-token"
    assert seen_requests[1].get_header("Authorization") is None
    assert "Authorization" not in seen_requests[1].unredirected_hdrs
