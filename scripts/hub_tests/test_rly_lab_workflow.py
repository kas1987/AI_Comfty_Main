"""Unit tests for scripts/rly_lab_workflow.py (ADR 0046 / 0047)."""

from __future__ import annotations

import hashlib
import json
import math
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "scripts"
LIVE_MANIFEST = REPO_ROOT / "docs" / "rly" / "lab_krea2_author_ab" / "lab_manifest.json"
SCRIPT = SCRIPTS_DIR / "rly_lab_workflow.py"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import rly_lab_workflow as lab  # noqa: E402

RES_ARMS = ("R0_1mp", "R1_18mp", "R2_25mp")
SAMPLER_ARMS = ("S0_control", "S1_lds_ab2", "S2_christine_2stage", "S3_jada_2stage")
PROMPT = "lab unit-test still of an adult portrait"


def _live_manifest() -> dict:
    return json.loads(LIVE_MANIFEST.read_text(encoding="utf-8"))


def _write_manifest(tmp_path: Path, payload, name: str = "manifest.json") -> Path:
    path = tmp_path / name
    if isinstance(payload, str):
        path.write_text(payload, encoding="utf-8")
    else:
        path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _build(res_arm: str, sampler_arm: str, **kwargs):
    manifest = lab.load_valid_manifest(LIVE_MANIFEST)
    return lab.build_lab_graph(
        manifest,
        res_arm_id=res_arm,
        sampler_arm_id=sampler_arm,
        prompt=PROMPT,
        **kwargs,
    )


def _class_types(graph: dict) -> list[str]:
    return [node["class_type"] for node in graph.values()]


def _nodes_of(graph: dict, class_type: str) -> list[dict]:
    return [node for node in graph.values() if node["class_type"] == class_type]


def _assert_links(graph: dict) -> None:
    lab.validate_graph_links(graph)
    ids = set(graph)
    for node in graph.values():
        for value in node["inputs"].values():
            if isinstance(value, list) and len(value) == 2:
                assert value[0] in ids
                assert type(value[1]) is int
                assert value[1] >= 0


@pytest.mark.parametrize("res_arm", RES_ARMS)
@pytest.mark.parametrize("sampler_arm", SAMPLER_ARMS)
def test_all_twelve_combinations_build(res_arm: str, sampler_arm: str) -> None:
    built = _build(res_arm, sampler_arm)
    graph = built["graph"]
    meta = built["meta"]
    _assert_links(graph)
    types = _class_types(graph)
    assert "EmptySD3LatentImage" in types
    assert "EmptyLatentImage" not in types
    assert "LoraLoader" not in types
    assert meta["true_base"] is True
    assert meta["true_base_policy"] == "omit_lora_loader"
    latent = _nodes_of(graph, "EmptySD3LatentImage")[0]["inputs"]
    manifest = _live_manifest()
    arm = next(a for a in manifest["resolution_arms_adr_0046"] if a["id"] == res_arm)
    assert latent["width"] == arm["width"]
    assert latent["height"] == arm["height"]
    json.dumps(built, allow_nan=False)


def test_r0_uses_vaedecode() -> None:
    graph = _build("R0_1mp", "S0_control")["graph"]
    assert "VAEDecode" in _class_types(graph)
    assert "VAEDecodeTiled" not in _class_types(graph)


@pytest.mark.parametrize("res_arm", ["R1_18mp", "R2_25mp"])
def test_high_res_uses_tiled_vae_exact_values(res_arm: str) -> None:
    graph = _build(res_arm, "S0_control")["graph"]
    tiled = _nodes_of(graph, "VAEDecodeTiled")
    assert len(tiled) == 1
    inputs = tiled[0]["inputs"]
    assert inputs["tile_size"] == 512
    assert inputs["overlap"] == 64
    assert "VAEDecode" not in _class_types(graph)


def test_s0_is_single_ksampler_euler_simple_12() -> None:
    graph = _build("R0_1mp", "S0_control")["graph"]
    samplers = _nodes_of(graph, "KSampler")
    assert len(samplers) == 1
    inputs = samplers[0]["inputs"]
    assert inputs["sampler_name"] == "euler"
    assert inputs["scheduler"] == "simple"
    assert inputs["steps"] == 12
    assert inputs["cfg"] == 1.0
    assert inputs["denoise"] == 1.0
    assert "SamplerCustomAdvanced" not in _class_types(graph)


def test_s1_uses_installed_lds_class_not_guessed_sampler_name() -> None:
    built = _build("R0_1mp", "S1_lds_ab2")
    graph = built["graph"]
    types = _class_types(graph)
    assert "LDSKrea2PresetSampler" in types
    assert "SamplerCustomAdvanced" in types
    assert "KSampler" not in types
    lds = _nodes_of(graph, "LDSKrea2PresetSampler")[0]
    assert lds["inputs"]["preset"] == "balanced"
    sched = _nodes_of(graph, "BasicScheduler")[0]["inputs"]
    assert sched["scheduler"] == "simple"
    assert sched["steps"] == 8
    assert built["meta"]["lds_class"] == "LDSKrea2PresetSampler"


def test_s2_auraflow_shift_and_two_stage() -> None:
    built = _build("R1_18mp", "S2_christine_2stage")
    graph = built["graph"]
    aura = _nodes_of(graph, "ModelSamplingAuraFlow")
    assert len(aura) == 1
    assert aura[0]["inputs"]["shift"] == 5.0
    # AuraFlow output feeds both BetaSamplingScheduler nodes and guid/samplers.
    aura_id = next(nid for nid, n in graph.items() if n["class_type"] == "ModelSamplingAuraFlow")
    advanced = _nodes_of(graph, "SamplerCustomAdvanced")
    assert len(advanced) == 2
    selects = [n["inputs"]["sampler_name"] for n in _nodes_of(graph, "KSamplerSelect")]
    assert selects == ["dpmpp_sde", "dpmpp_sde"]
    assert "BasicScheduler" not in _class_types(graph)
    betas = _nodes_of(graph, "BetaSamplingScheduler")
    assert len(betas) == 2
    assert [n["inputs"]["alpha"] for n in betas] == [0.5, 0.5]
    assert [n["inputs"]["beta"] for n in betas] == [0.7, 0.7]
    # Pass 1 = 5 steps (denoise 1.0); Pass 2 total = int(3/0.45) = 6 steps.
    assert [n["inputs"]["steps"] for n in betas] == [5, 6]
    for node in betas:
        assert node["inputs"]["model"] == [aura_id, 0]
    splits = _nodes_of(graph, "SplitSigmas")
    assert len(splits) == 1
    assert splits[0]["inputs"]["step"] == 3
    beta2_id = next(nid for nid, n in graph.items() if n["class_type"] == "BetaSamplingScheduler" and n["inputs"]["steps"] == 6)
    assert splits[0]["inputs"]["sigmas"] == [beta2_id, 0]
    split_id = next(nid for nid, n in graph.items() if n["class_type"] == "SplitSigmas")
    # Pass 2 SamplerCustomAdvanced consumes low slot [1]; pass 1 consumes beta directly.
    assert advanced[1]["inputs"]["sigmas"] == [split_id, 1]
    beta1_id = next(nid for nid, n in graph.items() if n["class_type"] == "BetaSamplingScheduler" and n["inputs"]["steps"] == 5)
    assert advanced[0]["inputs"]["sigmas"] == [beta1_id, 0]
    # Second pass latent comes from first pass output.
    adv_ids = [nid for nid, n in graph.items() if n["class_type"] == "SamplerCustomAdvanced"]
    assert graph[adv_ids[1]]["inputs"]["latent_image"] == [adv_ids[0], 0]
    assert built["meta"]["missing_runtime"] == []


def test_s3_two_stage_jada_samplers() -> None:
    built = _build("R2_25mp", "S3_jada_2stage")
    graph = built["graph"]
    assert "ModelSamplingAuraFlow" not in _class_types(graph)
    selects = [n["inputs"]["sampler_name"] for n in _nodes_of(graph, "KSamplerSelect")]
    assert selects == ["er_sde", "exp_heun_2_x0"]
    scheds = _nodes_of(graph, "BasicScheduler")
    assert [n["inputs"]["scheduler"] for n in scheds] == ["beta", "sgm_uniform"]
    assert [n["inputs"]["steps"] for n in scheds] == [9, 3]
    assert [n["inputs"]["denoise"] for n in scheds] == [1.0, 0.3]
    assert built["meta"]["missing_runtime"] == []


def test_lora_strength_zero_omits_loader_even_if_path_given() -> None:
    built = _build(
        "R0_1mp",
        "S0_control",
        lora=r"Krea2\style\realism\realism_engine_krea2_v3.1.safetensors",
        lora_strength=0.0,
    )
    assert "LoraLoader" not in _class_types(built["graph"])
    assert built["meta"]["true_base"] is True


def test_nonzero_lora_inserts_loader() -> None:
    built = _build(
        "R0_1mp",
        "S0_control",
        lora=r"Krea2\style\realism\realism_engine_krea2_v3.1.safetensors",
        lora_strength=0.8,
    )
    loaders = _nodes_of(built["graph"], "LoraLoader")
    assert len(loaders) == 1
    assert loaders[0]["inputs"]["strength_model"] == 0.8
    assert loaders[0]["inputs"]["lora_name"].count("\\") >= 1
    assert "\\\\" not in loaders[0]["inputs"]["lora_name"]
    ksampler = _nodes_of(built["graph"], "KSampler")[0]
    assert ksampler["inputs"]["model"][0] in built["graph"]
    assert built["graph"][ksampler["inputs"]["model"][0]]["class_type"] == "LoraLoader"


@pytest.mark.parametrize(
    "bad",
    [
        "",
        "   ",
        r"Krea2\\style\\x.safetensors",
        r"..\escape.safetensors",
        r"Krea2\..\x.safetensors",
        r"D:\Models\loras\x.safetensors",
        "/abs/x.safetensors",
    ],
)
def test_bad_lora_path_rejected(bad: str) -> None:
    with pytest.raises(lab.LabWorkflowError):
        _build("R0_1mp", "S0_control", lora=bad, lora_strength=0.7)


@pytest.mark.parametrize(
    "bad",
    [
        r"Krea-2\\NSFW\\FP8 (native 4070)\\gonzaLomoKrea2_v50_fp8.safetensors",
        r"..\gonza.safetensors",
        r"D:\Models\diffusion_models\x.safetensors",
        "",
    ],
)
def test_bad_unet_path_rejected(bad: str) -> None:
    with pytest.raises(lab.LabWorkflowError):
        _build("R0_1mp", "S0_control", unet=bad)


def test_default_unet_uses_single_backslashes() -> None:
    graph = _build("R0_1mp", "S0_control")["graph"]
    unet = _nodes_of(graph, "UNETLoader")[0]["inputs"]["unet_name"]
    assert "\\\\" not in unet
    assert "\\" in unet
    assert not Path(unet).is_absolute()


def test_bad_manifest_fence_fails_loud(tmp_path: Path) -> None:
    payload = _live_manifest()
    payload["fences"]["gpu_auto_run"] = True
    path = _write_manifest(tmp_path, payload)
    with pytest.raises(lab.LabWorkflowError, match="gpu_auto_run"):
        lab.load_valid_manifest(path)


def test_nonfinite_manifest_rejected(tmp_path: Path) -> None:
    path = tmp_path / "nan.json"
    path.write_text('{"schema": "rly.lab_krea2_author_ab.v1", "x": NaN}', encoding="utf-8")
    with pytest.raises(lab.LabWorkflowError):
        lab.load_valid_manifest(path)


def test_dumps_strict_rejects_nan() -> None:
    with pytest.raises(ValueError):
        lab.dumps_strict({"x": math.nan})
    with pytest.raises(ValueError):
        lab.dumps_strict({"x": math.inf})


def test_atomic_write_json_fsyncs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[int] = []
    real_fsync = __import__("os").fsync

    def _spy(fd: int) -> None:
        calls.append(fd)
        real_fsync(fd)

    monkeypatch.setattr(__import__("os"), "fsync", _spy)
    out = tmp_path / "sub" / "graph.json"
    graph = _build("R0_1mp", "S0_control")["graph"]
    lab.atomic_write_json(out, graph)
    loaded = json.loads(out.read_text(encoding="utf-8"))
    assert loaded == graph
    assert calls, "expected os.fsync to be called"
    assert list(tmp_path.rglob("*.tmp")) == []


def test_matrix_dry_run_builds_twelve() -> None:
    report = lab.matrix_dry_run(LIVE_MANIFEST)
    assert report["ok"] is True
    assert report["combinations"] == 12
    pairs = {(c["res_arm"], c["sampler_arm"]) for c in report["combos"]}
    assert pairs == {(r, s) for r in RES_ARMS for s in SAMPLER_ARMS}
    assert report["install"]["lds_class_present"] is True
    assert report["install"]["sampler_has_exp_heun_2_x0"] is True
    assert report["install"]["scheduler_has_beta57"] is False
    assert report["install"]["beta_sampling_scheduler_present"] is True
    assert report["install"]["split_sigmas_present"] is True
    assert report["install"]["core_beta57_present"] is True
    assert report["missing_runtime"] == []
    assert all(c["missing_runtime"] == [] for c in report["combos"])
    json.dumps(report, allow_nan=False)


def test_inspect_install_finds_core_and_lds_classes() -> None:
    install = lab.inspect_install()
    for name in (
        "EmptySD3LatentImage",
        "VAEDecodeTiled",
        "ModelSamplingAuraFlow",
        "SamplerCustomAdvanced",
        "LDSKrea2PresetSampler",
        "KSampler",
    ):
        assert name in install["class_sources"], name
        assert name not in install["missing_classes"]
    source = install["class_sources"]["VAEDecodeTiled"]
    assert '"tile_size"' in source
    assert '"overlap"' in source
    lds = install["class_sources"]["LDSKrea2PresetSampler"]
    assert '"preset"' in lds or "'preset'" in lds


def test_cli_build_and_dry_run_exit_codes(tmp_path: Path) -> None:
    out = tmp_path / "graph.json"
    rc = lab.main(
        [
            "build",
            "--manifest",
            str(LIVE_MANIFEST),
            "--res-arm",
            "R0_1mp",
            "--sampler-arm",
            "S0_control",
            "--prompt",
            PROMPT,
            "--out",
            str(out),
        ]
    )
    assert rc == 0
    graph = json.loads(out.read_text(encoding="utf-8"))
    _assert_links(graph)
    assert graph["6"]["class_type"] == "EmptySD3LatentImage" or any(
        n["class_type"] == "EmptySD3LatentImage" for n in graph.values()
    )

    rc_dry = lab.main(["matrix-dry-run", "--manifest", str(LIVE_MANIFEST)])
    assert rc_dry == 0

    rc_bad = lab.main(
        [
            "build",
            "--manifest",
            str(LIVE_MANIFEST),
            "--res-arm",
            "NOPE",
            "--sampler-arm",
            "S0_control",
            "--prompt",
            PROMPT,
        ]
    )
    assert rc_bad == 2

    rc_sep = lab.main(
        [
            "build",
            "--manifest",
            str(LIVE_MANIFEST),
            "--res-arm",
            "R0_1mp",
            "--sampler-arm",
            "S0_control",
            "--prompt",
            PROMPT,
            "--unet",
            r"Krea-2\\NSFW\\x.safetensors",
        ]
    )
    assert rc_sep == 2


def test_cli_subprocess_matrix_dry_run() -> None:
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "matrix-dry-run", "--manifest", str(LIVE_MANIFEST)],
        capture_output=True,
        text=True,
        check=False,
        cwd=str(REPO_ROOT),
    )
    assert proc.returncode == 0, proc.stderr
    payload = json.loads(proc.stdout)
    assert payload["ok"] is True
    assert payload["combinations"] == 12


def test_weight_paths_in_graph_are_relative() -> None:
    graph = _build("R2_25mp", "S2_christine_2stage")["graph"]
    for node in graph.values():
        for key in ("unet_name", "clip_name", "vae_name", "lora_name"):
            value = node["inputs"].get(key)
            if isinstance(value, str):
                assert "\\\\" not in value
                assert not (len(value) >= 2 and value[1] == ":")
                assert ".." not in value.replace("\\", "/").split("/")


def test_s6_s1_rejects_non_lds_pack_sampler(tmp_path: Path) -> None:
    payload = _live_manifest()
    for arm in payload["sampler_arms_adr_0047"]:
        if arm["id"] == "S1_lds_ab2":
            arm["stages"][0]["sampler"] = "euler"
    path = _write_manifest(tmp_path, payload)
    manifest = lab.load_valid_manifest(path)
    with pytest.raises(ValueError, match="lds_krea_sampler"):
        lab.build_lab_graph(
            manifest,
            res_arm_id="R0_1mp",
            sampler_arm_id="S1_lds_ab2",
            prompt=PROMPT,
        )


def test_s6_cli_build_refuses_out_equal_to_manifest(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    src = tmp_path / "manifest.json"
    src.write_text(LIVE_MANIFEST.read_text(encoding="utf-8"), encoding="utf-8")
    before = src.read_bytes()
    rc = lab.main(
        [
            "build",
            "--manifest",
            str(src),
            "--res-arm",
            "R0_1mp",
            "--sampler-arm",
            "S0_control",
            "--prompt",
            PROMPT,
            "--out",
            str(tmp_path / "." / "manifest.json"),
        ]
    )
    captured = capsys.readouterr()
    assert rc == 2
    payload = json.loads(captured.out)
    assert payload["ok"] is False
    assert any("manifest" in err.lower() for err in payload["errors"])
    assert src.read_bytes() == before


@pytest.mark.parametrize(
    "bad",
    [
        "Krea2//style/x.safetensors",
        "Krea2/style//x.safetensors",
        r"Krea2\/style/x.safetensors",
        "Krea2\\\\style//x.safetensors".replace("\\\\", "\\"),
    ],
)
def test_s6_normalize_weight_path_rejects_double_slash(bad: str) -> None:
    with pytest.raises(lab.LabWorkflowError, match="//|separator|backslash"):
        lab.normalize_weight_path(bad, field="lora")


LORA1 = r"Krea2\style\realism\realism_engine_krea2_v3.1.safetensors"
LORA2 = r"Krea2\character\phoenix\phoenix_krea2.safetensors"


def _save_prefix(built: dict) -> str:
    saves = _nodes_of(built["graph"], "SaveImage")
    assert len(saves) == 1
    return saves[0]["inputs"]["filename_prefix"]


@pytest.mark.parametrize("res_arm", RES_ARMS)
@pytest.mark.parametrize("sampler_arm", SAMPLER_ARMS)
def test_missing_runtime_empty_all_twelve(res_arm: str, sampler_arm: str) -> None:
    assert _build(res_arm, sampler_arm)["meta"]["missing_runtime"] == []


def test_inspect_install_finds_beta_and_split() -> None:
    install = lab.inspect_install()
    assert "BetaSamplingScheduler" in install["class_sources"]
    assert "SplitSigmas" in install["class_sources"]
    assert "BetaSamplingScheduler" not in install["missing_classes"]
    assert "SplitSigmas" not in install["missing_classes"]


def test_lora2_chains_second_loader() -> None:
    built = _build(
        "R0_1mp", "S0_control",
        lora=LORA1, lora_strength=0.6, lora2=LORA2, lora2_strength=1.0,
    )
    graph = built["graph"]
    loaders = _nodes_of(graph, "LoraLoader")
    assert len(loaders) == 2
    assert [n["inputs"]["strength_model"] for n in loaders] == [0.6, 1.0]
    assert [n["inputs"]["lora_name"] for n in loaders] == [LORA1, LORA2]
    ids = [nid for nid, n in graph.items() if n["class_type"] == "LoraLoader"]
    # Second loader chains model/clip from first loader outputs.
    assert graph[ids[1]]["inputs"]["model"] == [ids[0], 0]
    assert graph[ids[1]]["inputs"]["clip"] == [ids[0], 1]
    ksampler = _nodes_of(graph, "KSampler")[0]
    assert graph[ksampler["inputs"]["model"][0]]["class_type"] == "LoraLoader"
    assert ksampler["inputs"]["model"] == [ids[1], 0]
    # Conditioning clip comes from second loader clip slot.
    pos = _nodes_of(graph, "CLIPTextEncode")[0]
    assert pos["inputs"]["clip"] == [ids[1], 1]
    assert built["meta"]["true_base"] is False
    assert built["meta"]["lora_tag"] == "lA0p6_lB1p0"
    _assert_links(graph)


def test_lora2_omitted_at_zero_even_if_path_given() -> None:
    built = _build(
        "R0_1mp", "S0_control",
        lora=LORA1, lora_strength=0.6, lora2=LORA2, lora2_strength=0.0,
    )
    assert len(_nodes_of(built["graph"], "LoraLoader")) == 1
    assert built["meta"]["lora2"] is None
    assert built["meta"]["lora_tag"] == "lA0p6"


def test_lora2_only_chains_from_unet() -> None:
    built = _build("R0_1mp", "S0_control", lora2=LORA2, lora2_strength=1.0)
    loaders = _nodes_of(built["graph"], "LoraLoader")
    assert len(loaders) == 1
    assert loaders[0]["inputs"]["lora_name"] == LORA2
    assert built["meta"]["lora_tag"] == "lB1p0"


def test_lora2_nonzero_requires_path() -> None:
    with pytest.raises(lab.LabWorkflowError, match="lora2"):
        _build("R0_1mp", "S0_control", lora2_strength=0.5)


@pytest.mark.parametrize("bad", ["", "   ", r"Krea2\\style\\x.safetensors", r"..\escape.safetensors", r"Krea2\..\x.safetensors", r"D:\Models\loras\x.safetensors", "/abs/x.safetensors", "Krea2//style/x.safetensors", "Krea2" + chr(0) + "x.safetensors"])
def test_bad_lora2_path_rejected(bad: str) -> None:
    with pytest.raises(lab.LabWorkflowError):
        _build("R0_1mp", "S0_control", lora=LORA1, lora_strength=0.6, lora2=bad, lora2_strength=0.7)


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf, True, False, "0.5"])
def test_bad_lora2_strength_rejected(bad) -> None:
    with pytest.raises(lab.LabWorkflowError):
        _build("R0_1mp", "S0_control", lora2=LORA2, lora2_strength=bad)


@pytest.mark.parametrize("bad", [math.nan, math.inf, True])
def test_bad_lora_strength_rejected(bad) -> None:
    with pytest.raises(lab.LabWorkflowError):
        _build("R0_1mp", "S0_control", lora=LORA1, lora_strength=bad)


def test_filename_prefix_unique_across_dimensions() -> None:
    variants = [
        _build("R0_1mp", "S0_control"),
        _build("R0_1mp", "S0_control", seed=999),
        _build("R0_1mp", "S0_control", anchor="phoenix"),
        _build("R0_1mp", "S0_control", anchor="aspen"),
        _build("R0_1mp", "S0_control", anchor="phoenix", prompt_arm="P1_helpers_headroom"),
        _build("R0_1mp", "S0_control", anchor="phoenix", prompt_arm="P0_control"),
        _build("R0_1mp", "S0_control", unet=r"Krea-2\NSFW\INT\krea2_turbo_int8_convrot.safetensors"),
        _build("R0_1mp", "S0_control", lora=LORA1, lora_strength=1.0),
        _build("R0_1mp", "S0_control", lora=LORA1, lora_strength=0.6, lora2=LORA2, lora2_strength=1.0),
        _build("R1_18mp", "S2_christine_2stage", anchor="christine", prompt_arm="P2_author_prose_sanitized"),
    ]
    prefixes = [_save_prefix(b) for b in variants]
    assert len(prefixes) == len(set(prefixes)), prefixes
    for built, prefix in zip(variants, prefixes):
        assert built["meta"]["filename_prefix"] == prefix
        assert prefix.startswith("rly/lab/")
        assert "\\\\" not in prefix and "//" not in prefix.replace("rly/lab/", "")
    assert variants[0]["meta"]["lora_tag"] == "base"
    assert "base" in prefixes[0]
    assert variants[7]["meta"]["lora_tag"] == "lA1p0"
    # Sanitized host/anchor/prompt tokens are present and filesystem-safe.
    assert "gonzaLomoKrea2_v50_fp8" in prefixes[2]
    assert "phoenix" in prefixes[2]
    assert "P1_helpers_headroom" in prefixes[4]
    assert "krea2_turbo_int8_convrot" in prefixes[6]


def test_filename_prefix_sanitizes_anchor_and_prompt_arm() -> None:
    built = _build("R0_1mp", "S0_control", anchor="phoenix / v2!", prompt_arm="P1 helpers")
    prefix = _save_prefix(built)
    assert "phoenix_v2" in prefix
    assert "P1_helpers" in prefix
    assert " " not in prefix and "/" not in prefix.removeprefix("rly/lab/")


def test_cli_lora2_and_prefix_args(tmp_path: Path) -> None:
    out = tmp_path / "graph.json"
    rc = lab.main([
        "build", "--manifest", str(LIVE_MANIFEST), "--res-arm", "R0_1mp",
        "--sampler-arm", "S2_christine_2stage", "--prompt", PROMPT,
        "--lora", LORA1, "--lora-strength", "0.6",
        "--lora2", LORA2, "--lora2-strength", "1.0",
        "--anchor", "phoenix", "--prompt-arm", "P1_helpers_headroom",
        "--seed", "42", "--out", str(out),
    ])
    assert rc == 0
    graph = json.loads(out.read_text(encoding="utf-8"))
    assert len([n for n in graph.values() if n["class_type"] == "LoraLoader"]) == 2
    assert len([n for n in graph.values() if n["class_type"] == "BetaSamplingScheduler"]) == 2
    prefix = [n["inputs"]["filename_prefix"] for n in graph.values() if n["class_type"] == "SaveImage"][0]
    assert "phoenix" in prefix and "lA0p6_lB1p0" in prefix and "s42" in prefix


def test_s6_assert_no_abs_or_double_sep_rejects_forward_double_slash() -> None:
    graph = {
        "1": {
            "class_type": "UNETLoader",
            "inputs": {"unet_name": "Krea2//style/x.safetensors"},
        }
    }
    with pytest.raises(lab.LabWorkflowError, match="double slash"):
        lab._assert_no_abs_or_double_sep(graph)


def _hash_suffix_ok(body: str) -> bool:
    return re.search(r"_h[0-9a-f]{10}$", body) is not None


def test_s6_filename_prefix_hash_disambiguates_colliding_slugs() -> None:
    lora_v2 = r"Krea2\style\realism\realism_engine_krea2_v2.safetensors"
    lora_v31 = r"Krea2\style\realism\realism_engine_krea2_v3.1.safetensors"
    same_stem_fp8 = r"Krea-2\NSFW\FP8 (native 4070)\shared_host.safetensors"
    same_stem_int = r"Krea-2\NSFW\INT\shared_host.safetensors"
    a = _build("R0_1mp", "S0_control", lora=lora_v2, lora_strength=1.0)
    b = _build("R0_1mp", "S0_control", lora=lora_v31, lora_strength=1.0)
    swapped_ab = _build(
        "R0_1mp", "S0_control",
        lora=LORA1, lora_strength=1.0, lora2=LORA2, lora2_strength=1.0,
    )
    swapped_ba = _build(
        "R0_1mp", "S0_control",
        lora=LORA2, lora_strength=1.0, lora2=LORA1, lora2_strength=1.0,
    )
    join_left = _build("R0_1mp", "S0_control", anchor="a_b", prompt_arm="c")
    join_right = _build("R0_1mp", "S0_control", anchor="a", prompt_arm="b_c")
    fp8 = _build("R0_1mp", "S0_control", unet=same_stem_fp8)
    int8 = _build("R0_1mp", "S0_control", unet=same_stem_int)
    prefixes = [
        _save_prefix(item)
        for item in (a, b, swapped_ab, swapped_ba, join_left, join_right, fp8, int8)
    ]
    assert len(prefixes) == len(set(prefixes)), prefixes
    for prefix in prefixes:
        assert prefix.startswith("rly/lab/")
        body = prefix.removeprefix("rly/lab/")
        assert _hash_suffix_ok(body)
        readable, digest = body.rsplit("_h", 1)
        assert len(digest) == 10
        for token in readable.split("_"):
            assert 1 <= len(token) <= 32
        filename = body
        assert len(filename) <= 255

    payload = [
        "R0_1mp",
        "S0_control",
        a["meta"]["unet"],
        None,
        None,
        lora_v2,
        1.0,
        None,
        0.0,
        a["meta"]["seed"],
    ]
    expected = hashlib.sha256(
        json.dumps(payload, ensure_ascii=True).encode("utf-8")
    ).hexdigest()[:10]
    assert _save_prefix(a).endswith(f"_h{expected}")


def test_s6_filename_prefix_caps_slug_tokens_at_32() -> None:
    long_anchor = "phoenix_" + ("x" * 80)
    long_prompt = "P" + ("y" * 80)
    built = _build("R0_1mp", "S0_control", anchor=long_anchor, prompt_arm=long_prompt)
    prefix = _save_prefix(built)
    body = prefix.removeprefix("rly/lab/")
    readable = body.rsplit("_h", 1)[0]
    capped_anchor = lab._sanitize_token(long_anchor, fallback="noanchor")
    capped_prompt = lab._sanitize_token(long_prompt, fallback="nopromptarm")
    assert len(capped_anchor) == 32
    assert len(capped_prompt) == 32
    assert capped_anchor in readable
    assert capped_prompt in readable
    assert len(body) <= 255
    assert long_anchor not in prefix
    assert long_prompt not in prefix


def test_s6_lora_tag_slot_letters_are_unambiguous() -> None:
    lone_a = _build("R0_1mp", "S0_control", lora=LORA1, lora_strength=21.0)
    lone_b = _build("R0_1mp", "S0_control", lora2=LORA2, lora2_strength=0.6)
    both = _build(
        "R0_1mp", "S0_control",
        lora=LORA1, lora_strength=1.0, lora2=LORA2, lora2_strength=0.6,
    )
    assert lone_a["meta"]["lora_tag"] == "lA21p0"
    assert lone_b["meta"]["lora_tag"] == "lB0p6"
    assert both["meta"]["lora_tag"] == "lA1p0_lB0p6"
    tags = {lone_a["meta"]["lora_tag"], lone_b["meta"]["lora_tag"], both["meta"]["lora_tag"]}
    assert tags == {"lA21p0", "lB0p6", "lA1p0_lB0p6"}
    assert "l21p0" not in tags
    assert "l20p6" not in tags


def test_s6_duplicate_active_lora_slots_rejected() -> None:
    with pytest.raises(ValueError, match="same active LoRA"):
        _build(
            "R0_1mp", "S0_control",
            lora=LORA1, lora_strength=0.8,
            lora2=LORA1, lora2_strength=0.6,
        )
    with pytest.raises(ValueError, match="same active LoRA"):
        _build(
            "R0_1mp", "S0_control",
            lora=LORA1, lora_strength=0.8,
            lora2=LORA1.upper(), lora2_strength=0.6,
        )


@pytest.mark.parametrize(
    "bad",
    [
        "Krea2/style/x.safetensors",
        r"Krea2\style:alt\x.safetensors",
        "Krea2\\style\\",
        "Krea2\\style/",
        "Krea2 \\style\\x.safetensors",
        "Krea2.\\style\\x.safetensors",
        "Krea2\\style\\x.safetensors.",
    ],
)
def test_s6_lora_path_guards_reject_slash_colon_trailing(bad: str) -> None:
    with pytest.raises(lab.LabWorkflowError):
        lab.normalize_weight_path(bad, field="lora")
    with pytest.raises(lab.LabWorkflowError):
        _build("R0_1mp", "S0_control", lora=bad, lora_strength=0.7)


def test_s6_unet_path_with_internal_spaces_still_accepted() -> None:
    unet = r"Krea-2\NSFW\FP8 (native 4070)\gonzaLomoKrea2_v50_fp8.safetensors"
    assert lab.normalize_weight_path(unet, field="unet") == unet
    graph = _build("R0_1mp", "S0_control", unet=unet)["graph"]
    assert _nodes_of(graph, "UNETLoader")[0]["inputs"]["unet_name"] == unet


@pytest.mark.parametrize("bad", [-1, 2**64, True, False, 1.5, "104100"])
def test_s6_seed_bounds_rejected_on_explicit_and_manifest(bad) -> None:
    with pytest.raises(lab.LabWorkflowError, match="seed"):
        _build("R0_1mp", "S0_control", seed=bad)
    manifest = lab.load_valid_manifest(LIVE_MANIFEST)
    mutated = dict(manifest)
    mutated["controls"] = dict(manifest["controls"])
    mutated["controls"]["seed"] = bad
    with pytest.raises(lab.LabWorkflowError, match="seed"):
        lab.build_lab_graph(
            mutated,
            res_arm_id="R0_1mp",
            sampler_arm_id="S0_control",
            prompt=PROMPT,
        )


@pytest.mark.parametrize("good", [0, 104100, 2**64 - 1])
def test_s6_seed_bounds_accepted(good: int) -> None:
    built = _build("R0_1mp", "S0_control", seed=good)
    assert built["meta"]["seed"] == good
    manifest = lab.load_valid_manifest(LIVE_MANIFEST)
    mutated = dict(manifest)
    mutated["controls"] = dict(manifest["controls"])
    mutated["controls"]["seed"] = good
    built_manifest = lab.build_lab_graph(
        mutated,
        res_arm_id="R0_1mp",
        sampler_arm_id="S0_control",
        prompt=PROMPT,
    )
    assert built_manifest["meta"]["seed"] == good


def test_s6_cli_seed_bounds(capsys: pytest.CaptureFixture[str]) -> None:
    rc_neg = lab.main(
        [
            "build", "--manifest", str(LIVE_MANIFEST),
            "--res-arm", "R0_1mp", "--sampler-arm", "S0_control",
            "--prompt", PROMPT, "--seed", "-1",
        ]
    )
    assert rc_neg == 2
    rc_hi = lab.main(
        [
            "build", "--manifest", str(LIVE_MANIFEST),
            "--res-arm", "R0_1mp", "--sampler-arm", "S0_control",
            "--prompt", PROMPT, "--seed", str(2**64),
        ]
    )
    assert rc_hi == 2
    rc_ok = lab.main(
        [
            "build", "--manifest", str(LIVE_MANIFEST),
            "--res-arm", "R0_1mp", "--sampler-arm", "S0_control",
            "--prompt", PROMPT, "--seed", str(2**64 - 1),
        ]
    )
    assert rc_ok == 0
    capsys.readouterr()


def test_s6_clip_text_urls_are_not_treated_as_paths() -> None:
    prompt = "adult portrait, reference https://example.com/gallery/still and more"
    built = lab.build_lab_graph(
        lab.load_valid_manifest(LIVE_MANIFEST),
        res_arm_id="R0_1mp",
        sampler_arm_id="S0_control",
        prompt=prompt,
    )
    texts = [n["inputs"]["text"] for n in _nodes_of(built["graph"], "CLIPTextEncode")]
    assert texts == [prompt]
    graph = {
        "1": {
            "class_type": "CLIPTextEncode",
            "inputs": {"text": "see https://example.com/x", "clip": ["2", 0]},
        },
        "2": {
            "class_type": "CLIPLoader",
            "inputs": {"clip_name": "qwen3vl_4b_fp8_scaled.safetensors", "type": "krea2"},
        },
    }
    lab._assert_no_abs_or_double_sep(graph)
    graph["2"]["inputs"]["clip_name"] = "https://evil.example/x"
    with pytest.raises(lab.LabWorkflowError, match="double slash"):
        lab._assert_no_abs_or_double_sep(graph)
