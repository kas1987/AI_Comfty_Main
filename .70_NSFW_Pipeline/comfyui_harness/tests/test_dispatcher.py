"""L1/L2 tests for dispatcher.py — all external calls mocked."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import requests

from comfyui_harness.dispatcher import (
    COMFY_URL,
    build_positive_prompt,
    build_workflow,
    dispatch,
    save_workflow_json,
)


@dataclass
class _Recipe:
    """Minimal WorkflowRecipe stand-in for tests."""

    checkpoint: str = "PMP6_PR23_merge35.safetensors"
    checkpoint_path: str = ".01_Best\\PMP6_PR23_merge35.safetensors"
    checkpoint_family: str = "PMP"
    family_label: str = "Pony_PMP6"
    sampler: str = "euler_ancestral"
    scheduler: str = "normal"
    steps: int = 10
    cfg: float = 5.5
    width: int = 832
    height: int = 1216
    seed: int = 4000
    positive_prompt: str = "score_9, dark skin, anal sex"
    negative_prompt: str = "blurry, worst quality"
    loras: list = field(
        default_factory=lambda: [
            {
                "name": "TigOlBitties_PONY.safetensors",
                "strength_model": 0.35,
                "strength_clip": 0.35,
            },
            {"name": "tattoogirls-PN.safetensors", "strength_model": 0.4, "strength_clip": 0.4},
        ]
    )


@pytest.fixture
def recipe() -> _Recipe:
    return _Recipe()


@pytest.fixture
def no_lora_recipe() -> _Recipe:
    r = _Recipe()
    r.loras = []
    return r


# ── build_positive_prompt ─────────────────────────────────────────────────────


def test_positive_prompt_no_scene(recipe: _Recipe) -> None:
    result = build_positive_prompt(recipe)
    assert result == recipe.positive_prompt


def test_positive_prompt_with_scene(recipe: _Recipe) -> None:
    result = build_positive_prompt(recipe, scene_tags="outdoor, sunlight")
    assert result == f"{recipe.positive_prompt}, outdoor, sunlight"


def test_positive_prompt_empty_scene(recipe: _Recipe) -> None:
    assert build_positive_prompt(recipe, scene_tags="") == recipe.positive_prompt


# ── build_workflow ────────────────────────────────────────────────────────────


def test_build_workflow_node_count(recipe: _Recipe) -> None:
    wf = build_workflow(recipe, seed=1234)
    # 1 ckpt + 2 loras + 2 clips + 1 latent + 1 ksampler + 1 vae + 1 save = 9
    assert len(wf) == 9


def test_build_workflow_no_loras_node_count(no_lora_recipe: _Recipe) -> None:
    wf = build_workflow(no_lora_recipe, seed=1)
    # 1 ckpt + 0 loras + 2 clips + 1 latent + 1 ksampler + 1 vae + 1 save = 7
    assert len(wf) == 7


def test_build_workflow_checkpoint_path_used(recipe: _Recipe) -> None:
    wf = build_workflow(recipe, seed=1)
    assert wf["1"]["class_type"] == "CheckpointLoaderSimple"
    assert wf["1"]["inputs"]["ckpt_name"] == recipe.checkpoint_path


def test_build_workflow_ksampler_params(recipe: _Recipe) -> None:
    wf = build_workflow(recipe, seed=9999)
    ksampler = next(v for v in wf.values() if v["class_type"] == "KSampler")
    assert ksampler["inputs"]["seed"] == 9999
    assert ksampler["inputs"]["steps"] == recipe.steps
    assert ksampler["inputs"]["cfg"] == recipe.cfg
    assert ksampler["inputs"]["sampler_name"] == recipe.sampler
    assert ksampler["inputs"]["scheduler"] == recipe.scheduler


def test_build_workflow_lora_chain_connected(recipe: _Recipe) -> None:
    wf = build_workflow(recipe, seed=1)
    # Node "2" = first LoRA, "3" = second LoRA
    lora1 = wf["2"]
    lora2 = wf["3"]
    assert lora1["class_type"] == "LoraLoader"
    assert lora2["class_type"] == "LoraLoader"
    # Second LoRA's model input must reference first LoRA's output
    assert lora2["inputs"]["model"] == ["2", 0]
    assert lora2["inputs"]["clip"] == ["2", 1]


def test_build_workflow_positive_prompt_embedded(recipe: _Recipe) -> None:
    wf = build_workflow(recipe, seed=1)
    clip_encodes = [v for v in wf.values() if v["class_type"] == "CLIPTextEncode"]
    texts = [n["inputs"]["text"] for n in clip_encodes]
    assert recipe.positive_prompt in texts


def test_build_workflow_negative_prompt_embedded(recipe: _Recipe) -> None:
    wf = build_workflow(recipe, seed=1)
    clip_encodes = [v for v in wf.values() if v["class_type"] == "CLIPTextEncode"]
    texts = [n["inputs"]["text"] for n in clip_encodes]
    assert recipe.negative_prompt in texts


def test_build_workflow_scene_tags_appended(recipe: _Recipe) -> None:
    wf = build_workflow(recipe, seed=1, scene_tags="outdoor")
    clip_encodes = [v for v in wf.values() if v["class_type"] == "CLIPTextEncode"]
    texts = [n["inputs"]["text"] for n in clip_encodes]
    assert f"{recipe.positive_prompt}, outdoor" in texts


def test_build_workflow_empty_latent_dimensions(recipe: _Recipe) -> None:
    wf = build_workflow(recipe, seed=1)
    latent = next(v for v in wf.values() if v["class_type"] == "EmptyLatentImage")
    assert latent["inputs"]["width"] == recipe.width
    assert latent["inputs"]["height"] == recipe.height
    assert latent["inputs"]["batch_size"] == 1


def test_build_workflow_custom_output_prefix(recipe: _Recipe) -> None:
    wf = build_workflow(recipe, seed=1, output_prefix="custom/prefix")
    save = next(v for v in wf.values() if v["class_type"] == "SaveImage")
    assert save["inputs"]["filename_prefix"] == "custom/prefix"


# ── dispatch (mocked HTTP) ────────────────────────────────────────────────────


def test_dispatch_posts_to_comfy(recipe: _Recipe) -> None:
    wf = build_workflow(recipe, seed=1)
    mock_resp = MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {"prompt_id": "abc-123"}

    with patch("comfyui_harness.generation_run.requests.post", return_value=mock_resp) as mock_post:
        pid = dispatch(wf)

    assert pid == "abc-123"
    mock_post.assert_called_once()
    call_kwargs = mock_post.call_args
    assert call_kwargs[0][0] == f"{COMFY_URL}/prompt"
    body = call_kwargs[1]["json"]
    assert "prompt" in body


def test_dispatch_includes_client_id(recipe: _Recipe) -> None:
    wf = build_workflow(recipe, seed=1)
    mock_resp = MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {"prompt_id": "xyz"}

    with patch("comfyui_harness.generation_run.requests.post", return_value=mock_resp) as mock_post:
        dispatch(wf, client_id="test-client")

    body = mock_post.call_args[1]["json"]
    assert body.get("client_id") == "test-client"


def test_dispatch_raises_on_http_error(recipe: _Recipe) -> None:
    wf = build_workflow(recipe, seed=1)
    mock_resp = MagicMock()
    mock_resp.raise_for_status.side_effect = requests.HTTPError("400 Client Error")

    with patch("comfyui_harness.generation_run.requests.post", return_value=mock_resp):
        with pytest.raises(requests.HTTPError):
            dispatch(wf)


# ── save_workflow_json ────────────────────────────────────────────────────────


def test_save_workflow_json(tmp_path: Path, recipe: _Recipe) -> None:
    wf = build_workflow(recipe, seed=42)
    out = tmp_path / "workflow.json"
    save_workflow_json(wf, out)
    assert out.exists()
    import json

    loaded = json.loads(out.read_text())
    assert "1" in loaded  # checkpoint node
