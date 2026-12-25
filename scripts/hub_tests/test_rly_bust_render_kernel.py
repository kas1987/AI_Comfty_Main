"""CPU-only tests for the shared RLY still render kernel."""

from __future__ import annotations

import io
import json
import subprocess
from copy import deepcopy

import pytest
from PIL import Image

from scripts import rly_bust_render_kernel as kernel

CastPathError = kernel._cast_paths.CastPathError


def _idle_queue():
    return {"queue_running": [], "queue_pending": []}


def _router_result(stdout, returncode=0):
    return subprocess.CompletedProcess(["router", "status"], returncode, stdout, "")


def _unexpected(*args, **kwargs):
    pytest.fail(f"Unexpected call with {args!r}, {kwargs!r}")


@pytest.fixture(autouse=True)
def block_live_adapters(monkeypatch, tmp_path):
    monkeypatch.setattr(kernel.urllib.request, "urlopen", _unexpected)
    monkeypatch.setattr(kernel.subprocess, "run", _unexpected)
    media = tmp_path / "_empty_media"
    (media / "author").mkdir(parents=True)
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))
    monkeypatch.delenv("VEIL_RLY_ROOT", raising=False)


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
        {"slot": "look", "text": ""},
        {"model": ["1", 0], "seed": 11, "steps": 8, "cfg": 1.0,
         "sampler_name": "euler", "scheduler": "simple"},
        {"batch_size": 1, "width": 512, "height": 768},
        {"images": ["5", 0], "filename_prefix": "lane/ada"},
    ]
    patched["5"]["inputs"]["model"][0] = "changed"
    assert base == original


def _s2_graph(render_args):
    graph = deepcopy(render_args["base_prompt"])
    del graph["5"]
    graph["5"] = {"class_type": "RandomNoise", "inputs": {"noise_seed": 1}}
    graph["8"] = {"class_type": "RandomNoise", "inputs": {"noise_seed": 1}}
    graph["9"] = {"class_type": "SamplerCustomAdvanced", "inputs": {"noise": ["5", 0]}}
    graph["10"] = {"class_type": "CFGGuider", "inputs": {"cfg": 7.0}}
    graph["11"] = {"class_type": "CFGGuider", "inputs": {"cfg": 7.0}}
    graph["12"] = {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "dpmpp_sde"}}
    graph["13"] = {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "dpmpp_sde"}}
    graph["14"] = {
        "class_type": "BetaSamplingScheduler",
        "inputs": {"steps": 5, "alpha": 0.5, "beta": 0.7},
    }
    graph["15"] = {
        "class_type": "BetaSamplingScheduler",
        "inputs": {"steps": 6, "alpha": 0.5, "beta": 0.7},
    }
    graph["16"] = {
        "class_type": "Chromatic_PromptSlot",
        "inputs": {
            "slot": "lighting",
            "text": "Dark studio bathed in a saturated hot-pink and magenta backdrop",
        },
    }
    graph["17"] = {
        "class_type": "Chromatic_PromptSlot",
        "inputs": {"slot": "style", "text": "She is topless, bare shoulders and chest, no top."},
        "_meta": {"title": "Wardrobe & Props"},
    }
    graph["18"] = {
        "class_type": "Chromatic_PromptSlot",
        "inputs": {"slot": "style", "text": "Her large natural breasts rest heavy"},
        "_meta": {"title": "Anatomy & Skin"},
    }
    graph["19"] = {
        "class_type": "Chromatic_PromptSlot",
        "inputs": {"slot": "style", "text": "Shot from a slightly low angle on a 50mm lens"},
        "_meta": {"title": "Framing & Camera"},
    }
    return graph


def test_patch_s2_still_writes_recipe_seed_onto_random_noise(render_args):
    graph = _s2_graph(render_args)
    patched = kernel.patch_rly_still(
        graph,
        **{key: render_args[key] for key in ("name", "subject", "action", "filename_prefix", "recipe")},
    )
    assert patched["5"]["inputs"]["noise_seed"] == 11
    assert patched["8"]["inputs"]["noise_seed"] == 11
    assert patched["10"]["inputs"]["cfg"] == 1.0
    assert patched["11"]["inputs"]["cfg"] == 1.0
    # Live bust recipes still carry euler/simple/12; keep locked S2 defaults.
    assert patched["12"]["inputs"]["sampler_name"] == "dpmpp_sde"
    assert patched["13"]["inputs"]["sampler_name"] == "dpmpp_sde"
    assert patched["14"]["inputs"]["steps"] == 5
    assert patched["15"]["inputs"]["steps"] == 6


def test_patch_s2_applies_compatible_recipe_sampler_cfg_and_steps(render_args):
    graph = _s2_graph(render_args)
    recipe = dict(render_args["recipe"])
    recipe.update(sampler="dpmpp_sde", scheduler="beta57", steps=5, cfg=1.25)
    patched = kernel.patch_rly_still(
        graph,
        name=render_args["name"],
        subject=render_args["subject"],
        action=render_args["action"],
        filename_prefix=render_args["filename_prefix"],
        recipe=recipe,
    )
    assert patched["10"]["inputs"]["cfg"] == 1.25
    assert patched["12"]["inputs"]["sampler_name"] == "dpmpp_sde"
    assert patched["14"]["inputs"]["steps"] == 5
    assert patched["15"]["inputs"]["steps"] == 6


def test_patch_s2_strict_rejects_legacy_euler_simple(render_args):
    graph = _s2_graph(render_args)
    recipe = dict(render_args["recipe"])
    recipe["s2_strict"] = True
    with pytest.raises(ValueError, match="legacy euler/simple"):
        kernel.patch_rly_still(
            graph,
            name=render_args["name"],
            subject=render_args["subject"],
            action=render_args["action"],
            filename_prefix=render_args["filename_prefix"],
            recipe=recipe,
        )


def test_patch_s2_rejects_mixed_legacy_scheduler(render_args):
    graph = _s2_graph(render_args)
    recipe = dict(render_args["recipe"])
    recipe.update(sampler="dpmpp_sde", scheduler="simple")
    with pytest.raises(ValueError, match="incompatible sampler/scheduler"):
        kernel.patch_rly_still(
            graph,
            name=render_args["name"],
            subject=render_args["subject"],
            action=render_args["action"],
            filename_prefix=render_args["filename_prefix"],
            recipe=recipe,
        )


def test_patch_clears_unspecified_extra_prompt_slots(render_args):
    graph = _s2_graph(render_args)
    patched = kernel.patch_rly_still(graph, **_patch_kwargs(render_args))
    assert patched["4"]["inputs"]["text"] == ""
    assert patched["16"]["inputs"]["text"] == ""
    assert patched["17"]["inputs"]["text"] == ""
    assert patched["18"]["inputs"]["text"] == ""
    assert patched["19"]["inputs"]["text"] == ""
    assert patched["2"]["inputs"]["text"] == "Subject text"
    assert patched["3"]["inputs"]["text"] == "Action text"
    assert "neon" not in patched["16"]["inputs"]["text"].lower()
    assert "topless" not in patched["17"]["inputs"]["text"].lower()


def test_patch_applies_explicit_prompt_slot_overrides(render_args):
    graph = _s2_graph(render_args)
    recipe = dict(render_args["recipe"])
    recipe["prompt_slots"] = {"lighting": "soft window light", "style": "clean studio"}
    patched = kernel.patch_rly_still(
        graph,
        name=render_args["name"],
        subject=render_args["subject"],
        action=render_args["action"],
        filename_prefix=render_args["filename_prefix"],
        recipe=recipe,
    )
    assert patched["16"]["inputs"]["text"] == "soft window light"
    assert patched["17"]["inputs"]["text"] == "clean studio"
    assert patched["18"]["inputs"]["text"] == "clean studio"


def _png(path, size=(2, 2)):
    Image.new("RGB", size, color="green").save(path, format="PNG")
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


@pytest.mark.parametrize(
    "drop_key,expected_label",
    [
        ("1", "Chromatic_RLYCharacter"),
        ("2", r"Chromatic_PromptSlot\[subject\]"),
        ("3", r"Chromatic_PromptSlot\[action\]"),
        ("5", "sampler"),
        ("6", "EmptySD3LatentImage"),
        ("7", "SaveImage"),
    ],
)
def test_patch_rejects_missing_required_node_or_slot(render_args, drop_key, expected_label):
    graph = deepcopy(render_args["base_prompt"])
    del graph[drop_key]
    with pytest.raises(RuntimeError, match=expected_label):
        kernel.patch_rly_still(
            graph,
            **{key: render_args[key] for key in ("name", "subject", "action", "filename_prefix", "recipe")},
        )


def test_patch_reports_all_missing_required_nodes(render_args):
    with pytest.raises(RuntimeError) as exc_info:
        kernel.patch_rly_still(
            {},
            **{key: render_args[key] for key in ("name", "subject", "action", "filename_prefix", "recipe")},
        )
    message = str(exc_info.value)
    for label in (
        "Chromatic_RLYCharacter",
        "Chromatic_PromptSlot[subject]",
        "Chromatic_PromptSlot[action]",
        "sampler",
        "EmptySD3LatentImage",
        "SaveImage",
    ):
        assert label in message


def test_first_valid_plate_warns_when_falling_back(tmp_path, monkeypatch):
    monkeypatch.setattr(kernel, "_AUTHOR_SHELF", tmp_path)
    with pytest.warns(RuntimeWarning, match="falling back to '01.jpg'"):
        assert kernel._first_valid_plate("Missing") == "01.jpg"


def test_reuse_expected_size_skips_stale_and_reuses_match(render_args, monkeypatch):
    directory = render_args["reuse_dir"]
    matching = _png(directory / "ada_00001_.png", size=(8, 12))
    _png(directory / "ada_00002_.png", size=(2, 2))
    monkeypatch.setattr(kernel, "convert_rly_still_workflow", _unexpected)
    render_args["base_prompt"] = None

    result = kernel.render_still(
        **render_args,
        expected_size=(8, 12),
        preflight=_unexpected,
        poster=_unexpected,
        waiter=_unexpected,
        output_finder=_unexpected,
    )
    assert result == kernel.StillResult("Ada", matching, None, True, 0.0, True)


def test_reuse_expected_size_triggers_render_when_all_mismatch(render_args):
    directory = render_args["reuse_dir"]
    _png(directory / "ada_00001_.png", size=(2, 2))
    output = _png(directory / "rendered.png", size=(8, 12))
    calls = []

    result = kernel.render_still(
        **render_args,
        expected_size=(8, 12),
        preflight=lambda: calls.append("preflight"),
        poster=lambda *_args, **_kwargs: {"prompt_id": "p-9"},
        waiter=lambda *_args, **_kwargs: {},
        output_finder=lambda _: [output],
    )
    assert result.reused is False
    assert result.path == output
    assert calls == ["preflight"]


def test_render_default_http_poster_sends_client_id(render_args, monkeypatch):
    entry = {"outputs": {"7": {"images": [{"filename": "still.png", "subfolder": "lane"}]}}}
    media = render_args["reuse_dir"] / "lane"
    media.mkdir()
    output = _png(media / "still.png")
    monkeypatch.setattr(kernel, "_MEDIA_ROOT", media.parent)
    graph = render_args["base_prompt"]
    render_args["base_prompt"] = None
    monkeypatch.setattr(kernel, "convert_rly_still_workflow", lambda: graph)

    def urlopen(request, *, timeout):
        if isinstance(request, str):
            assert request.endswith("/history/p-2")
            return io.BytesIO(json.dumps({"p-2": entry}).encode())
        assert request.full_url.endswith("/prompt")
        assert request.get_method() == "POST"
        body = json.loads(request.data)
        assert body["client_id"] == "lane"
        assert body["prompt"]["7"]["inputs"]["filename_prefix"] == "lane/ada"
        assert body["prompt"]["1"]["inputs"]["character"] == "Ada"
        return io.BytesIO(b'{"prompt_id": "p-2"}')

    monkeypatch.setattr(kernel.urllib.request, "urlopen", urlopen)
    assert kernel.render_still(**render_args, preflight=lambda: None).path == output


@pytest.mark.parametrize("plate_value", ["__missing__", None, ""])
def test_render_resolves_first_valid_author_plate(render_args, tmp_path, monkeypatch, plate_value):
    shelf = tmp_path / "shelf"
    author = shelf / "Ada" / "author"
    author.mkdir(parents=True)
    (author / "01.jpg").write_bytes(b"corrupt")
    _png(author / "02.png")
    if plate_value == "__missing__":
        render_args["recipe"].pop("plate")
    else:
        render_args["recipe"]["plate"] = plate_value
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
    if plate_value == "__missing__":
        assert "plate" not in render_args["recipe"]
    else:
        assert render_args["recipe"]["plate"] == plate_value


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


@pytest.mark.parametrize("state", ["no output", "multi output", "missing", "corrupt"])
def test_render_rejects_bad_new_output(render_args, state):
    path = render_args["reuse_dir"] / "rendered.png"
    other = render_args["reuse_dir"] / "other.png"
    if state == "corrupt":
        path.write_bytes(b"corrupt")
    elif state == "multi output":
        _png(path)
        _png(other)
    with pytest.raises(
        RuntimeError,
        match="returned no still output|returned 2 outputs|Cannot verify PNG",
    ):
        kernel.render_still(
            **render_args,
            preflight=lambda: None,
            poster=lambda *_args, **_kwargs: {"prompt_id": "p-1"},
            waiter=lambda *_args, **_kwargs: {},
            output_finder=lambda _: (
                [] if state == "no output" else ([path, other] if state == "multi output" else [path])
            ),
        )


def test_wait_prompt_raises_on_error_status(monkeypatch):
    payload = {"p-err": {"status": {"status_str": "error", "messages": ["boom"]}}}
    monkeypatch.setattr(kernel, "_get_json", lambda *_args, **_kwargs: payload)
    with pytest.raises(RuntimeError, match="boom"):
        kernel._wait_prompt("p-err", timeout=5.0)


def test_wait_prompt_raises_timeout(monkeypatch):
    clock = iter([0.0, 0.5, 1.5, 2.5])
    monkeypatch.setattr(kernel.time, "monotonic", lambda: next(clock))
    monkeypatch.setattr(kernel.time, "sleep", lambda _s: None)
    monkeypatch.setattr(kernel, "_get_json", lambda *_args, **_kwargs: {})
    with pytest.raises(TimeoutError, match="did not complete within 2.0s"):
        kernel._wait_prompt("p-slow", timeout=2.0)


def test_output_paths_prefers_media_falls_back_to_comfy_and_errors_on_missing(tmp_path, monkeypatch):
    media_root = tmp_path / "media"
    comfy_root = tmp_path / "comfy"
    comfy_out = comfy_root / "output"
    monkeypatch.setattr(kernel, "_MEDIA_ROOT", media_root)
    monkeypatch.setattr(kernel, "_COMFY_ROOT", comfy_root)

    entry = {"outputs": {"7": {"images": [{"subfolder": "lane", "filename": "a.png"}]}}}
    with pytest.raises(RuntimeError) as exc_info:
        kernel._output_paths(entry)
    assert str(media_root) in str(exc_info.value)
    assert str(comfy_out) in str(exc_info.value)

    comfy_file = comfy_out / "lane" / "a.png"
    comfy_file.parent.mkdir(parents=True)
    _png(comfy_file)
    assert kernel._output_paths(entry) == [comfy_file]

    media_file = media_root / "lane" / "a.png"
    media_file.parent.mkdir(parents=True)
    _png(media_file)
    assert kernel._output_paths(entry) == [media_file]


def test_run_manifest_lane_preserves_reused_metadata_and_checkpoints(tmp_path, monkeypatch):
    out_path = tmp_path / "manifest.json"
    existing = [
        {
            "name": "Ada",
            "path": str(tmp_path / "ada.png"),
            "prompt_id": "p-orig",
            "elapsed_s": 42.5,
            "subject_prompt": "original subject",
            "review_status": "reviewed",
        }
    ]
    out_path.write_text(json.dumps(existing), encoding="utf-8")
    monkeypatch.setattr(kernel, "check_comfy_idle", _unexpected)

    writes = []
    real_write = kernel._write_manifest

    def spy_write(path, rows, **kwargs):
        writes.append(deepcopy(rows))
        real_write(path, rows, **kwargs)

    monkeypatch.setattr(kernel, "_write_manifest", spy_write)

    def render_item(item, prior):
        if item["name"] == "Ada":
            assert prior is not None and prior["review_status"] == "reviewed"
            return (
                {
                    "name": "Ada",
                    "path": str(tmp_path / "ada.png"),
                    "prompt_id": None,
                    "elapsed_s": 0.0,
                    "subject_prompt": "new subject",
                    "review_status": "unreviewed",
                },
                kernel.StillResult("Ada", tmp_path / "ada.png", None, True, 0.0, True),
            )
        return (
            {
                "name": "Bea",
                "path": str(tmp_path / "bea.png"),
                "prompt_id": "p-bea",
                "elapsed_s": 10.2,
                "subject_prompt": "bea subject",
            },
            kernel.StillResult("Bea", tmp_path / "bea.png", "p-bea", False, 10.2, True),
        )

    rows = kernel.run_manifest_lane(
        [{"name": "Ada"}, {"name": "Bea"}],
        out_path,
        row_key=lambda row: row["name"],
        render_item=render_item,
    )
    assert len(rows) == 2
    assert rows[0] == existing[0]
    assert rows[1]["review_status"] == "unreviewed"
    assert rows[1]["prompt_id"] == "p-bea"
    # Ada matched existing identically after preserving metadata, so only Bea wrote.
    assert len(writes) == 1
    assert json.loads(out_path.read_text(encoding="utf-8")) == rows


def test_run_manifest_lane_checkpoints_reused_metadata_change_and_rejects_bad_manifest(
    tmp_path, monkeypatch
):
    out_path = tmp_path / "manifest.json"
    out_path.write_text(json.dumps({"not": "a list"}), encoding="utf-8")
    with pytest.raises(RuntimeError, match="must be a JSON array"):
        kernel.run_manifest_lane(
            [{"name": "Ada"}],
            out_path,
            row_key=lambda row: row["name"],
            render_item=_unexpected,
        )

    out_path.write_text(
        json.dumps([{"name": "Ada", "prompt_id": "p-1", "elapsed_s": 5.0}]),
        encoding="utf-8",
    )
    monkeypatch.setattr(kernel, "check_comfy_idle", _unexpected)
    writes = []
    real_write = kernel._write_manifest
    monkeypatch.setattr(kernel, "_write_manifest", lambda p, r, **kw: (writes.append(deepcopy(r)), real_write(p, r, **kw)))

    rows = kernel.run_manifest_lane(
        [{"name": "Ada"}],
        out_path,
        row_key=lambda row: row["name"],
        render_item=lambda item, prior: (
            {"name": "Ada", "prompt_id": None, "elapsed_s": 0.0, "extra": True},
            kernel.StillResult("Ada", tmp_path / "ada.png", None, True, 0.0, True),
        ),
    )
    assert rows == [
        {
            "name": "Ada",
            "prompt_id": "p-1",
            "elapsed_s": 5.0,
            "extra": True,
            "review_status": "unreviewed",
        }
    ]
    assert len(writes) == 1


def test_run_manifest_lane_envelope_and_subset_preservation(tmp_path):
    out_path = tmp_path / "env.json"
    out_path.write_text(
        json.dumps(
            {
                "schema": "test.v1",
                "count": 2,
                "stills": [
                    {"slug": "ada", "prompt_id": "p-ada", "elapsed_s": 1.0, "review_status": "reviewed"},
                    {"slug": "bea", "prompt_id": "p-bea", "elapsed_s": 2.0, "review_status": "unreviewed"},
                ],
            }
        ),
        encoding="utf-8",
    )

    def build_env(rows):
        return {"schema": "test.v1", "count": len(rows), "stills": rows}

    # Subset run only touches 'bea'; 'ada' must remain untouched.
    rows = kernel.run_manifest_lane(
        [{"slug": "bea"}],
        out_path,
        row_key=lambda row: row["slug"],
        render_item=lambda item, prior: (
            {"slug": "bea", "prompt_id": "p-bea-2", "elapsed_s": 3.0},
            kernel.StillResult("Bea", tmp_path / "bea.png", "p-bea-2", False, 3.0, True),
        ),
        rows_key="stills",
        envelope_builder=build_env,
    )
    assert [r["slug"] for r in rows] == ["ada", "bea"]
    assert rows[0]["review_status"] == "reviewed"
    assert rows[1]["prompt_id"] == "p-bea-2"
    disk = json.loads(out_path.read_text(encoding="utf-8"))
    assert disk["schema"] == "test.v1" and disk["count"] == 2 and disk["stills"] == rows


def test_run_manifest_lane_midway_failure_preserves_prior_checkpoint(tmp_path):
    out_path = tmp_path / "manifest.json"

    def render_item(item, _prior):
        if item["name"] == "Bea":
            raise RuntimeError("boom")
        return (
            {"name": "Ada", "prompt_id": "p-1", "elapsed_s": 3.0},
            kernel.StillResult("Ada", tmp_path / "ada.png", "p-1", False, 3.0, True),
        )

    with pytest.raises(RuntimeError, match="boom"):
        kernel.run_manifest_lane(
            [{"name": "Ada"}, {"name": "Bea"}],
            out_path,
            row_key=lambda row: row["name"],
            render_item=render_item,
        )
    assert json.loads(out_path.read_text(encoding="utf-8")) == [
        {"name": "Ada", "prompt_id": "p-1", "elapsed_s": 3.0, "review_status": "unreviewed"}
    ]


def test_merge_reused_row_does_not_stamp_overridden_lora_strength() -> None:
    unlabeled = kernel._merge_reused_row(
        {"slug": "ada", "lora_strength": 0.75, "reused": True},
        {"slug": "ada", "prompt_id": "p-1", "elapsed_s": 4.0, "review_status": "approved"},
    )
    assert "lora_strength" not in unlabeled
    assert unlabeled["prompt_id"] == "p-1"

    mismatched = kernel._merge_reused_row(
        {"slug": "ada", "lora_strength": 0.75, "reused": True},
        {
            "slug": "ada",
            "prompt_id": "p-1",
            "elapsed_s": 4.0,
            "review_status": "approved",
            "lora_strength": 1.0,
        },
    )
    assert mismatched["lora_strength"] == 1.0


def _patch_kwargs(render_args):
    return {key: render_args[key] for key in ("name", "subject", "action", "filename_prefix", "recipe")}


def test_patch_omitted_knobs_leave_character_strength_plate_triple(render_args):
    patched = kernel.patch_rly_still(render_args["base_prompt"], **_patch_kwargs(render_args))
    assert patched["1"]["inputs"] == {"character": "Ada", "strength": 0.85, "plate": "03.png"}
    assert "include_text_layers" not in patched["1"]["inputs"]
    assert "z1_framing" not in patched["1"]["inputs"]


def test_patch_include_text_layers_true(render_args):
    patched = kernel.patch_rly_still(
        render_args["base_prompt"],
        **_patch_kwargs(render_args),
        include_text_layers=True,
    )
    assert patched["1"]["inputs"]["include_text_layers"] is True
    assert patched["1"]["inputs"]["character"] == "Ada"
    assert patched["1"]["inputs"]["strength"] == 0.85
    assert patched["1"]["inputs"]["plate"] == "03.png"


@pytest.mark.parametrize(
    "zones,expected",
    [
        ((0.75, 0.8, 1.0, 1.0, 0.6), (0.75, 0.8, 1.0, 1.0, 0.6)),
        (
            {"Z1": 0.75, "Z2": 0.8, "Z3": 1.0, "Z4": 1.0, "Z5": 0.6},
            (0.75, 0.8, 1.0, 1.0, 0.6),
        ),
        (
            {"z1": 1.0, "z2": 1.0, "z3": 1.0, "z4": 1.0, "z5": 1.0},
            (1.0, 1.0, 1.0, 1.0, 1.0),
        ),
    ],
)
def test_patch_zones_tuple_and_mapping(render_args, zones, expected):
    patched = kernel.patch_rly_still(
        render_args["base_prompt"],
        **_patch_kwargs(render_args),
        zones=zones,
    )
    inputs = patched["1"]["inputs"]
    assert (
        inputs["z1_framing"],
        inputs["z2_pose"],
        inputs["z3_identity"],
        inputs["z4_volume"],
        inputs["z5_finish"],
    ) == expected


@pytest.mark.parametrize(
    "zones,match",
    [
        ((True, 0.8, 1.0, 1.0, 0.2), "finite float"),
        ((float("nan"), 0.8, 1.0, 1.0, 0.2), "finite float"),
        ((2.1, 0.8, 1.0, 1.0, 0.2), "finite float"),
        ((0.0, 0.8, 1.0, 1.0), "length 5"),
        ({"Z1": True, "Z2": 0.8, "Z3": 1.0, "Z4": 1.0, "Z5": 0.2}, "finite float"),
        (
            {"Z1": 0.75, "Z2": 0.8, "Z3": 1.0, "Z4": 1.0, "Z5": 0.6, "Z6": 0.1},
            "unknown keys",
        ),
    ],
)
def test_patch_rejects_invalid_zones(render_args, zones, match):
    with pytest.raises(RuntimeError, match=match):
        kernel.patch_rly_still(
            render_args["base_prompt"],
            **_patch_kwargs(render_args),
            zones=zones,
        )


def test_patch_unet_name_override_and_rejects_double_backslash(render_args):
    graph = deepcopy(render_args["base_prompt"])
    graph["8"] = {
        "class_type": "UNETLoader",
        "inputs": {"unet_name": "keep.safetensors", "weight_dtype": "default"},
    }
    override = r"Krea-2\NSFW\FP8 (native 4070)\lustify-v10-krea-turbo-fp8.safetensors"
    patched = kernel.patch_rly_still(
        graph,
        **_patch_kwargs(render_args),
        unet_name=override,
    )
    assert patched["8"]["inputs"]["unet_name"] == override
    assert patched["8"]["inputs"]["weight_dtype"] == "default"
    with pytest.raises(RuntimeError, match="single backslashes"):
        kernel.patch_rly_still(
            graph,
            **_patch_kwargs(render_args),
            unet_name=r"Krea-2\\NSFW\\model.safetensors",
        )


def test_patch_missing_unet_loader_fails_loud(render_args):
    with pytest.raises(RuntimeError, match="UNETLoader"):
        kernel.patch_rly_still(
            render_args["base_prompt"],
            **_patch_kwargs(render_args),
            unet_name="Krea-2\\host.safetensors",
        )


@pytest.mark.parametrize(
    "unet_name,match",
    [
        (r"..\secret.safetensors", r"\.\."),
        (r"Krea-2\..\other.safetensors", r"\.\."),
        (r"C:\Windows\model.safetensors", "relative path"),
        ("/abs/model.safetensors", "relative path"),
        (r"\abs\model.safetensors", "relative path"),
    ],
)
def test_patch_rejects_unet_name_traversal(render_args, unet_name, match):
    graph = deepcopy(render_args["base_prompt"])
    graph["8"] = {
        "class_type": "UNETLoader",
        "inputs": {"unet_name": "keep.safetensors", "weight_dtype": "default"},
    }
    with pytest.raises(RuntimeError, match=match):
        kernel.patch_rly_still(
            graph,
            **_patch_kwargs(render_args),
            unet_name=unet_name,
        )


def test_patch_falls_back_to_recipe_host_only_when_it_is_a_model_path(render_args):
    graph = deepcopy(render_args["base_prompt"])
    graph["8"] = {
        "class_type": "UNETLoader",
        "inputs": {"unet_name": "keep.safetensors", "weight_dtype": "default"},
    }
    live_host = r"Krea-2\NSFW\FP8 (native 4070)\gonzaLomoKrea2_v50_fp8.safetensors"
    recipe = dict(render_args["recipe"])
    recipe["host"] = live_host
    patched = kernel.patch_rly_still(
        graph,
        name=render_args["name"],
        subject=render_args["subject"],
        action=render_args["action"],
        filename_prefix=render_args["filename_prefix"],
        recipe=recipe,
    )
    assert patched["8"]["inputs"]["unet_name"] == live_host

    recipe["host"] = "krea2"
    patched_label = kernel.patch_rly_still(
        graph,
        name=render_args["name"],
        subject=render_args["subject"],
        action=render_args["action"],
        filename_prefix=render_args["filename_prefix"],
        recipe=recipe,
    )
    assert patched_label["8"]["inputs"]["unet_name"] == "keep.safetensors"


@pytest.mark.parametrize("name", ["..", "../Ada", r"Ada\..\Bea", "Ada/Bea", "Ada\x00"])
def test_first_valid_plate_rejects_unsafe_character_name(name):
    with pytest.raises(RuntimeError, match="unsafe character name"):
        kernel._first_valid_plate(name)


def test_first_valid_plate_rejects_symlink_escape(tmp_path, monkeypatch):
    shelf = tmp_path / "shelf"
    outside = tmp_path / "outside"
    outside.mkdir()
    Image.new("RGB", (4, 4), color="red").save(outside / "leak.jpg", format="JPEG")
    shelf.mkdir()
    link = shelf / "Ada"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("directory symlinks are not available")
    monkeypatch.setattr(kernel, "_AUTHOR_SHELF", shelf)
    with pytest.raises(RuntimeError, match="outside the author shelf"):
        kernel._first_valid_plate("Ada")


def test_first_valid_plate_skips_author_file_symlink_escape(tmp_path, monkeypatch):
    shelf = tmp_path / "shelf"
    author = shelf / "Ada" / "author"
    author.mkdir(parents=True)
    outside = tmp_path / "outside.jpg"
    Image.new("RGB", (4, 4), color="red").save(outside, format="JPEG")
    link = author / "01.jpg"
    try:
        link.symlink_to(outside)
    except OSError:
        pytest.skip("file symlinks are not available")
    Image.new("RGB", (4, 4), color="navy").save(author / "02.jpg", format="JPEG")
    monkeypatch.setattr(kernel, "_AUTHOR_SHELF", shelf)
    assert kernel._first_valid_plate("Ada") == "02.jpg"


@pytest.mark.parametrize("brand", [b"3g2a", b"3gp6"])
def test_first_valid_plate_skips_extra_video_brands(tmp_path, monkeypatch, brand):
    shelf = tmp_path / "shelf"
    folder = shelf / "Chelsea"
    author = folder / "author"
    author.mkdir(parents=True)
    (author / "01.jpg").write_bytes(b"\x00\x00\x00\x18ftyp" + brand + b"\x00" * 32)
    root_still = folder / "fallback.jpeg"
    Image.new("RGB", (4, 4), color="navy").save(root_still, format="JPEG")
    monkeypatch.setattr(kernel, "_AUTHOR_SHELF", shelf)
    assert kernel._first_valid_plate("Chelsea") == root_still.name


def test_first_valid_plate_skips_ftypisom_mp4_and_falls_back_to_root_jpeg(tmp_path, monkeypatch):
    shelf = tmp_path / "shelf"
    folder = shelf / "Chelsea"
    author = folder / "author"
    author.mkdir(parents=True)
    (author / "01.jpg").write_bytes(b"\x00\x00\x00\x18ftypisom" + b"\x00" * 32)
    root_still = folder / "RLY-thot_shot-KREA2-chelsea-v1-trigger-rlychelsea.jpeg"
    Image.new("RGB", (4, 4), color="navy").save(root_still, format="JPEG")
    monkeypatch.setattr(kernel, "_AUTHOR_SHELF", shelf)
    assert kernel._first_valid_plate("Chelsea") == root_still.name


def test_real_converter_path_converts_minimal_ui_graph(tmp_path):
    assert kernel._CONVERTER_PATH.is_file()
    assert kernel._CONVERTER_PATH.name == "workflow_ui_to_api.py"
    workflow = tmp_path / "minimal_ui.json"
    workflow.write_text(
        json.dumps(
            {
                "nodes": [
                    {
                        "id": 1,
                        "type": "SaveImage",
                        "inputs": [{"name": "images", "type": "IMAGE", "link": None}],
                        "outputs": [],
                        "widgets_values": ["smoke"],
                    }
                ],
                "links": [],
            }
        ),
        encoding="utf-8",
    )
    object_info = {
        "SaveImage": {
            "input": {
                "required": {
                    "images": ["IMAGE"],
                    "filename_prefix": ["STRING", {"default": "ComfyUI"}],
                }
            }
        }
    }
    prompt = kernel.convert_rly_still_workflow(workflow, object_info=object_info)
    assert prompt["1"]["class_type"] == "SaveImage"
    assert prompt["1"]["inputs"]["filename_prefix"] == "smoke"


def test_contained_files_returns_resolved_canonical_paths(tmp_path):
    root = tmp_path / "shelf"
    sub = root / "sub"
    sub.mkdir(parents=True)
    real = root / "01.jpg"
    real.write_bytes(b"ok")
    traversal = sub / ".." / "01.jpg"
    contained = kernel._contained_files([traversal], root)
    assert contained == [real.resolve()]


def test_first_valid_plate_prefers_media_author_dir(tmp_path, monkeypatch):
    shelf = tmp_path / "shelf"
    author = shelf / "Ada" / "author"
    author.mkdir(parents=True)
    _png(author / "shelf.png")
    media = tmp_path / "media_vault"
    vault = media / "author" / "ada"
    vault.mkdir(parents=True)
    _png(vault / "vault.png")
    monkeypatch.setattr(kernel, "_AUTHOR_SHELF", shelf)
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))
    assert kernel._first_valid_plate("Ada") == "vault.png"


def test_first_valid_plate_falls_back_to_shelf_author(tmp_path, monkeypatch):
    shelf = tmp_path / "shelf"
    author = shelf / "Ada" / "author"
    author.mkdir(parents=True)
    _png(author / "shelf.png")
    media = tmp_path / "media_vault"
    (media / "author").mkdir(parents=True)
    monkeypatch.setattr(kernel, "_AUTHOR_SHELF", shelf)
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))
    assert kernel._first_valid_plate("Ada") == "shelf.png"


def test_first_valid_plate_rejects_escaping_media_author_symlink(tmp_path, monkeypatch):
    shelf = tmp_path / "shelf"
    folder = shelf / "Ada"
    author = folder / "author"
    author.mkdir(parents=True)
    _png(author / "shelf.png")
    media = tmp_path / "media_vault"
    author_root = media / "author"
    author_root.mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    _png(outside / "leak.png")
    try:
        (author_root / "ada").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("directory symlinks are not available")
    monkeypatch.setattr(kernel, "_AUTHOR_SHELF", shelf)
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))
    # Escaping vault folder is rejected; do not fall back to shelf or '01.jpg'.
    with pytest.raises(CastPathError, match="escapes|containment"):
        kernel._first_valid_plate("Ada")


def test_first_valid_plate_escaping_vault_dir_never_returns_fake_plate(
    tmp_path, monkeypatch
):
    shelf = tmp_path / "shelf"
    folder = shelf / "Ada"
    author = folder / "author"
    author.mkdir(parents=True)
    _png(author / "shelf.png")
    media = tmp_path / "media_vault"
    author_root = media / "author"
    author_root.mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    _png(outside / "leak.png")
    try:
        (author_root / "ada").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("directory symlinks are not available")
    monkeypatch.setattr(kernel, "_AUTHOR_SHELF", shelf)
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))
    with pytest.raises(CastPathError, match="escapes|containment"):
        kernel._first_valid_plate("Ada")


def test_first_valid_plate_empty_vault_does_not_fall_back_to_shelf(
    tmp_path, monkeypatch
):
    shelf = tmp_path / "shelf"
    folder = shelf / "Ada"
    author = folder / "author"
    author.mkdir(parents=True)
    _png(author / "shelf.png")
    _png(folder / "root.png")
    media = tmp_path / "media_vault"
    vault = media / "author" / "ada"
    vault.mkdir(parents=True)
    monkeypatch.setattr(kernel, "_AUTHOR_SHELF", shelf)
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))
    with pytest.warns(RuntimeWarning, match="falling back to '01.jpg'"):
        plate = kernel._first_valid_plate("Ada")
    assert plate == "01.jpg"
    assert plate != "shelf.png"
    assert plate != "root.png"


def test_character_slug_rejects_duplicate_json_keys(tmp_path, monkeypatch):
    shelf = tmp_path / "shelf"
    folder = shelf / "Ada"
    folder.mkdir(parents=True)
    (folder / "character.json").write_text(
        '{"slug": "ada", "slug": "bea"}',
        encoding="utf-8",
    )
    media = tmp_path / "media_vault"
    (media / "author" / "ada").mkdir(parents=True)
    _png(media / "author" / "ada" / "vault.png")
    monkeypatch.setattr(kernel, "_AUTHOR_SHELF", shelf)
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))
    with pytest.raises(ValueError, match="duplicate JSON key"):
        kernel._character_slug("Ada", folder)
    with pytest.raises(ValueError, match="duplicate JSON key"):
        kernel._first_valid_plate("Ada")


@pytest.mark.parametrize("media_root", ["", "   "])
def test_first_valid_plate_blank_media_root_raises(tmp_path, monkeypatch, media_root):
    shelf = tmp_path / "shelf"
    author = shelf / "Ada" / "author"
    author.mkdir(parents=True)
    _png(author / "shelf.png")
    monkeypatch.setattr(kernel, "_AUTHOR_SHELF", shelf)
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", media_root)
    with pytest.raises(CastPathError, match="VEIL_RLY_MEDIA_ROOT"):
        kernel._first_valid_plate("Ada")


def test_first_valid_plate_missing_media_root_raises(tmp_path, monkeypatch):
    shelf = tmp_path / "shelf"
    author = shelf / "Ada" / "author"
    author.mkdir(parents=True)
    _png(author / "shelf.png")
    missing = tmp_path / "missing_media_vault"
    monkeypatch.setattr(kernel, "_AUTHOR_SHELF", shelf)
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(missing))
    with pytest.raises(CastPathError, match="VEIL_RLY_MEDIA_ROOT"):
        kernel._first_valid_plate("Ada")
