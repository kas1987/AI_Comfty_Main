"""CPU-only tests for the shared RLY still render kernel."""

from __future__ import annotations

import io
import json
import subprocess
from copy import deepcopy

import pytest
from PIL import Image

from scripts import rly_bust_render_kernel as kernel


def _idle_queue():
    return {"queue_running": [], "queue_pending": []}


def _router_result(stdout, returncode=0):
    return subprocess.CompletedProcess(["router", "status"], returncode, stdout, "")


def _unexpected(*args, **kwargs):
    pytest.fail(f"Unexpected call with {args!r}, {kwargs!r}")


@pytest.fixture(autouse=True)
def block_live_adapters(monkeypatch):
    monkeypatch.setattr(kernel.urllib.request, "urlopen", _unexpected)
    monkeypatch.setattr(kernel.subprocess, "run", _unexpected)


@pytest.mark.parametrize("holder", ["idle", "comfy"])
def test_idle_queue_and_router(holder):
    status = {"holder": holder, "device": {"memory_used_mib": 123}}
    result = kernel.check_comfy_idle(
        router_runner=lambda: _router_result(json.dumps(status)),
        queue_reader=_idle_queue,
    )
    assert result == {
        "queue_running": 0,
        "queue_pending": 0,
        "router_holder": holder,
        "device_vram_used_mib": 123,
    }


@pytest.mark.parametrize(
    "queue",
    [
        {},
        None,
        [],
        {"queue_running": [], "queue_pending": None},
        {"queue_running": None, "queue_pending": []},
        {"queue_running": {}, "queue_pending": []},
        {"queue_running": [], "queue_pending": ""},
        {"queue_running": [], "queue_pending": 0},
        {"queue_running": (), "queue_pending": []},
        {"queue_running": []},
    ],
)
def test_invalid_queue_payload_is_rejected(queue):
    with pytest.raises(RuntimeError, match="JSON object|must both be JSON arrays"):
        kernel.check_comfy_idle(router_runner=_unexpected, queue_reader=lambda: queue)


@pytest.mark.parametrize("running,pending", [([["active"]], []), ([], [["waiting"]])])
def test_busy_queue_is_rejected(running, pending):
    with pytest.raises(RuntimeError, match=rf"busy \(running={len(running)}, pending={len(pending)}\)"):
        kernel.check_comfy_idle(
            router_runner=_unexpected,
            queue_reader=lambda: {"queue_running": running, "queue_pending": pending},
        )


@pytest.mark.parametrize("body", [b"malformed", b"\xff"])
def test_unreadable_queue_json_is_rejected(monkeypatch, body):
    monkeypatch.setattr(kernel.urllib.request, "urlopen", lambda *_args, **_kwargs: io.BytesIO(body))
    with pytest.raises(RuntimeError, match="queue could not be read"):
        kernel.check_comfy_idle(router_runner=_unexpected)


def test_unreachable_queue_is_rejected():
    def read_queue():
        raise TimeoutError("queue unavailable")

    with pytest.raises(RuntimeError, match="queue could not be read: queue unavailable"):
        kernel.check_comfy_idle(router_runner=_unexpected, queue_reader=read_queue)


@pytest.mark.parametrize(
    "stdout,returncode,error",
    [
        (None, 0, "status could not be read"),
        ("  ", 0, "status could not be read"),
        ('{"holder": "idle"}', 1, "status could not be read"),
        ("malformed", 0, "status could not be parsed"),
        ("null", 0, "status must be a JSON object"),
        ("{}", 0, "holder must be idle or comfy"),
        ('{"holder": "lmstudio"}', 0, "holder must be idle or comfy"),
        ('{"holder": []}', 0, "holder must be idle or comfy"),
    ],
)
def test_router_status_fails_closed(stdout, returncode, error):
    with pytest.raises(RuntimeError, match=error):
        kernel.check_comfy_idle(
            router_runner=lambda: _router_result(stdout, returncode),
            queue_reader=_idle_queue,
        )


def test_missing_router_venv_fails_closed(tmp_path, monkeypatch):
    monkeypatch.setattr(kernel, "_ROUTER_PYTHON", tmp_path / "python.exe")
    with pytest.raises(RuntimeError, match="venv python is missing"):
        kernel.check_comfy_idle(queue_reader=_idle_queue)


def test_default_router_uses_venv(tmp_path, monkeypatch):
    python = tmp_path / "python.exe"
    python.touch()
    monkeypatch.setattr(kernel, "_ROUTER_PYTHON", python)

    def run(command, **kwargs):
        assert command == [str(python), "-m", "chromatic_router", "status"]
        assert kwargs == {"capture_output": True, "text": True, "timeout": 30, "check": False}
        return _router_result('{"holder": "idle"}')

    monkeypatch.setattr(kernel.subprocess, "run", run)
    assert kernel.check_comfy_idle(queue_reader=_idle_queue)["router_holder"] == "idle"


def test_workflow_conversion_loads_graph_and_uses_object_info(tmp_path, monkeypatch):
    converter = tmp_path / "workflow_ui_to_api.py"
    converter.write_text(
        "import json\n"
        "def convert_path(path, object_info):\n"
        "    return {object_info['id']: json.loads(path.read_text(encoding='utf-8'))}\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(kernel, "_CONVERTER_PATH", converter)
    workflow = tmp_path / "workflow.json"
    workflow.write_text('{"nodes": []}', encoding="utf-8")
    monkeypatch.chdir(tmp_path.parent)
    assert kernel.convert_rly_still_workflow(workflow, object_info={"id": "fake"}) == {
        "fake": {"nodes": []}
    }


@pytest.fixture
def render_args(tmp_path):
    return {
        "name": "Ada",
        "subject": "Subject text",
        "action": "Action text",
        "filename_prefix": "lane/ada",
        "recipe": {
            "lora_strength": 0.85,
            "seed": 11,
            "steps": 8,
            "cfg": 1.0,
            "sampler": "euler",
            "scheduler": "simple",
            "width": 512,
            "height": 768,
            "plate": "03.png",
        },
        "reuse_dir": tmp_path,
        "reuse_stem": "ada",
        "client_id": "lane",
        "base_prompt": {
            "1": {"class_type": "Chromatic_RLYCharacter", "inputs": {"plate": "default.jpg"}},
            "2": {"class_type": "Chromatic_PromptSlot", "inputs": {"slot": "subject"}},
            "3": {"class_type": "Chromatic_PromptSlot", "inputs": {"slot": "action"}},
            "4": {"class_type": "Chromatic_PromptSlot", "inputs": {"slot": "look", "text": "kept"}},
            "5": {"class_type": "KSampler", "inputs": {"model": ["1", 0]}},
            "6": {"class_type": "EmptySD3LatentImage", "inputs": {"batch_size": 1}},
            "7": {"class_type": "SaveImage", "inputs": {"images": ["5", 0]}},
        },
    }


def test_patch_applies_only_rly_still_inputs_and_copies_nested_links(render_args, monkeypatch):
    monkeypatch.setattr(kernel, "_first_valid_plate", _unexpected)
    base = render_args["base_prompt"]
    original = deepcopy(base)
    patched = kernel.patch_rly_still(
        base, **{key: render_args[key] for key in ("name", "subject", "action", "filename_prefix", "recipe")}
    )
    assert [node["inputs"] for node in patched.values()] == [
        {"character": "Ada", "strength": 0.85, "plate": "03.png"},
        {"slot": "subject", "text": "Subject text"},
        {"slot": "action", "text": "Action text"},
        {"slot": "look", "text": "kept"},
        {"model": ["1", 0], "seed": 11, "steps": 8, "cfg": 1.0,
         "sampler_name": "euler", "scheduler": "simple"},
        {"batch_size": 1, "width": 512, "height": 768},
        {"images": ["5", 0], "filename_prefix": "lane/ada"},
    ]
    patched["5"]["inputs"]["model"][0] = "changed"
    assert base == original


def _png(path):
    Image.new("RGB", (2, 2), color="green").save(path, format="PNG")
    return path


@pytest.mark.parametrize("content", ["missing", "empty", "corrupt", "partial", "jpeg"])
def test_verify_png_rejects_bad_files(tmp_path, content):
    path = tmp_path / "bad.png"
    if content == "empty":
        path.touch()
    elif content == "corrupt":
        path.write_bytes(b"corrupt")
    elif content == "partial":
        _png(path)
        path.write_bytes(path.read_bytes()[:-1])
    elif content == "jpeg":
        Image.new("RGB", (2, 2)).save(path, format="JPEG")
    with pytest.raises(RuntimeError, match="Cannot verify PNG .*bad.png"):
        kernel.verify_png(path)


def test_reuse_verifies_newest_valid_png_and_skips_all_render_adapters(render_args, monkeypatch):
    directory = render_args["reuse_dir"]
    _png(directory / "ada_00001_.png")
    newest_valid = _png(directory / "ada_00002_.png")
    (directory / "ada_00003_.png").write_bytes(b"corrupt")
    (directory / "ada_00004_.png").mkdir()
    _png(directory / "another_00005_.png")
    monkeypatch.setattr(kernel, "convert_rly_still_workflow", _unexpected)
    render_args["base_prompt"] = None
    verified = []

    def verify(path):
        verified.append(path.name)
        kernel.verify_png(path)

    result = kernel.render_still(
        **render_args,
        preflight=_unexpected,
        poster=_unexpected,
        waiter=_unexpected,
        output_finder=_unexpected,
        verifier=verify,
    )
    assert result == kernel.StillResult("Ada", newest_valid, None, True, 0.0, True)
    assert verified == ["ada_00003_.png", "ada_00002_.png"]


@pytest.mark.parametrize("client_id", ["rly-bust-round2", "rly-bust-angles"])
@pytest.mark.parametrize("corrupt_reuse", [False, True])
def test_render_still_happy_path(render_args, client_id, corrupt_reuse):
    directory = render_args["reuse_dir"]
    if corrupt_reuse:
        (directory / "ada_00001_.png").write_bytes(b"corrupt")
    output = _png(directory / "rendered.png")
    entry = {"outputs": {}}
    calls = []

    def preflight():
        calls.append("preflight")

    def poster(prompt, *, client_id):
        calls.append(("post", client_id))
        assert prompt["7"]["inputs"]["filename_prefix"] == "lane/ada"
        return {"prompt_id": "p-1"}

    def waiter(prompt_id, *, timeout):
        calls.append(("wait", prompt_id, timeout))
        return entry

    def output_finder(history):
        assert history is entry
        calls.append("find")
        return [output]

    render_args["client_id"] = client_id
    result = kernel.render_still(
        **render_args, timeout=12.5, preflight=preflight, poster=poster, waiter=waiter,
        output_finder=output_finder,
    )
    assert result == kernel.StillResult("Ada", output, "p-1", False, result.elapsed_s, True)
    assert result.elapsed_s >= 0
    assert calls == ["preflight", ("post", client_id), ("wait", "p-1", 12.5), "find"]


def test_render_default_http_poster_sends_client_id(render_args, monkeypatch):
    entry = {"outputs": {"7": {"images": [{"filename": "still.png", "subfolder": "lane"}]}}}
    media = render_args["reuse_dir"] / "lane"
    media.mkdir()
    output = _png(media / "still.png")
    monkeypatch.setattr(kernel, "_MEDIA_ROOT", media.parent)
    render_args["base_prompt"] = None
    graph = {"7": {"class_type": "SaveImage", "inputs": {}}}
    monkeypatch.setattr(kernel, "convert_rly_still_workflow", lambda: graph)

    def urlopen(request, *, timeout):
        if isinstance(request, str):
            assert request.endswith("/history/p-2")
            return io.BytesIO(json.dumps({"p-2": entry}).encode())
        assert request.full_url.endswith("/prompt")
        assert request.get_method() == "POST"
        assert json.loads(request.data) == {
            "client_id": "lane",
            "prompt": {"7": {"class_type": "SaveImage", "inputs": {"filename_prefix": "lane/ada"}}},
        }
        return io.BytesIO(b'{"prompt_id": "p-2"}')

    monkeypatch.setattr(kernel.urllib.request, "urlopen", urlopen)
    assert kernel.render_still(**render_args, preflight=lambda: None).path == output


def test_render_resolves_first_valid_author_plate(render_args, tmp_path, monkeypatch):
    shelf = tmp_path / "shelf"
    author = shelf / "Ada" / "author"
    author.mkdir(parents=True)
    (author / "01.jpg").write_bytes(b"corrupt")
    _png(author / "02.png")
    render_args["recipe"].pop("plate")
    monkeypatch.setattr(kernel, "_AUTHOR_SHELF", shelf)
    output = _png(tmp_path / "rendered.png")

    def poster(prompt, *, client_id):
        assert prompt["1"]["inputs"]["plate"] == "02.png"
        return {"prompt_id": "p-1"}

    result = kernel.render_still(
        **render_args, preflight=lambda: None, poster=poster,
        waiter=lambda *_args, **_kwargs: {}, output_finder=lambda _: [output],
    )
    assert result.path == output
    assert "plate" not in render_args["recipe"]


def test_preflight_failure_blocks_render(render_args, monkeypatch):
    def busy():
        raise RuntimeError("busy")

    monkeypatch.setattr(kernel, "check_comfy_idle", busy)
    monkeypatch.setattr(kernel, "convert_rly_still_workflow", _unexpected)
    render_args["base_prompt"] = None
    with pytest.raises(RuntimeError, match="busy"):
        kernel.render_still(**render_args, poster=_unexpected, waiter=_unexpected)


@pytest.mark.parametrize("queued", [{}, {"prompt_id": "p", "node_errors": {"7": "invalid"}}])
def test_post_rejection_blocks_wait(render_args, queued):
    with pytest.raises(RuntimeError, match="did not accept the prompt"):
        kernel.render_still(
            **render_args, preflight=lambda: None, poster=lambda *_args, **_kwargs: queued,
            waiter=_unexpected,
        )


@pytest.mark.parametrize("state", ["no output", "missing", "corrupt"])
def test_render_rejects_bad_new_output(render_args, state):
    path = render_args["reuse_dir"] / "rendered.png"
    if state == "corrupt":
        path.write_bytes(b"corrupt")
    with pytest.raises(RuntimeError, match="returned no still output|Cannot verify PNG"):
        kernel.render_still(
            **render_args,
            preflight=lambda: None,
            poster=lambda *_args, **_kwargs: {"prompt_id": "p-1"},
            waiter=lambda *_args, **_kwargs: {},
            output_finder=lambda _: [] if state == "no output" else [path],
        )
