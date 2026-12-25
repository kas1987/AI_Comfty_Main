"""Unit tests for scripts/rly_lab_bench.py. No GPU, no network, no real daemon."""

from __future__ import annotations

import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from urllib.parse import unquote

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "scripts"
LAB_REL = Path("docs") / "rly" / "lab_krea2_author_ab"
STAYING_LAB_INPUTS = (
    LAB_REL / "lab_manifest.json",
    LAB_REL / "prompts_v1.json",
)
ALIGNMENTS_REL = Path("docs") / "rly" / "prompt_alignments.json"
ROSTER_REL = Path("docs") / "rly" / "archive" / "under_21" / "roster.json"
FIXTURE_ALIGNMENTS = {
    "characters": [
        {
            "slug": "phoenix",
            "name": "Phoenix",
            "trigger": "rlyphoenix",
            "age_years": 23,
            "age_gate": "adult",
        },
        {
            "slug": "aspen",
            "name": "Aspen",
            "trigger": "rlyaspen",
            "age_years": 24,
            "age_gate": "adult",
        },
    ]
}
FIXTURE_ROSTER = {
    "schema": "rly.archive.under_21.v1",
    "slugs": ["georgia", "ione", "taliya", "winnie"],
}

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import rly_cast_paths as cast_paths  # noqa: E402
import rly_lab_bench as bench  # noqa: E402
import rly_lab_workflow as workflow  # noqa: E402

HOST = "Krea-2\\NSFW\\FP8 (native 4070)\\gonzaLomoKrea2_v50_fp8.safetensors"
LORA = (
    "Krea2\\characters\\RLY_Thot\\Phoenix\\"
    "RLY-thot_shot-KREA2-phoenix-v1-trigger-rlyphoenix.safetensors"
)
REALISM = "Krea2\\style\\realism\\realism_engine_krea2_v3.1.safetensors"


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    def refuse(url, payload=None, *, timeout=30.0):
        raise AssertionError(f"unexpected network call: {url}")

    monkeypatch.setattr(bench, "_http_json", refuse)
    monkeypatch.delenv("VEIL_RLY_ROOT", raising=False)
    monkeypatch.delenv("VEIL_RLY_MEDIA_ROOT", raising=False)


@pytest.fixture(autouse=True)
def _isolate_author_media(monkeypatch, tmp_path):
    media = tmp_path / "_empty_media"
    (media / "author").mkdir(parents=True)
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))


def _touch(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"stub")


@pytest.fixture
def root(tmp_path) -> Path:
    """A small repo root: staying lab JSON, hermetic roster fixtures, stub weights."""
    base = tmp_path / "hub"
    for relative in STAYING_LAB_INPUTS:
        (base / relative).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO_ROOT / relative, base / relative)
    align_path = base / ALIGNMENTS_REL
    align_path.parent.mkdir(parents=True, exist_ok=True)
    align_path.write_text(json.dumps(FIXTURE_ALIGNMENTS), encoding="utf-8")
    roster_path = base / ROSTER_REL
    roster_path.parent.mkdir(parents=True, exist_ok=True)
    roster_path.write_text(json.dumps(FIXTURE_ROSTER), encoding="utf-8")
    models = base / "Models"
    _touch(models / "text_encoders" / "qwen3vl_4b_fp8_scaled.safetensors")
    _touch(models / "vae" / "qwen_image_vae.safetensors")
    _touch(models / "diffusion_models" / Path(*HOST.split("\\")))
    for lora in (LORA, REALISM):
        _touch(models / "loras" / Path(*lora.split("\\")))
    for name in ("Phoenix", "Aspen"):
        (base / bench.SHELF_REL / name / "author").mkdir(parents=True, exist_ok=True)
    comfy = base / "ComfyUI-Art"
    nodes = []
    for name, keys in workflow.NODE_REQUIRED_INPUTS.items():
        keys = keys + workflow.NODE_OPTIONAL_INPUTS.get(name, ())
        nodes.append(f"class {name}:\n    KEYS = [{', '.join(json.dumps(key) for key in keys)}]\n")
    (comfy / "comfy").mkdir(parents=True)
    (comfy / "nodes.py").write_text("\n".join(nodes), encoding="utf-8")
    (comfy / "comfy" / "samplers.py").write_text(
        'KSAMPLER_NAMES = ["euler", "dpmpp_sde", "er_sde", "exp_heun_2_x0"]\n'
        'SCHEDULER_HANDLERS = {\n    "simple": 1,\n    "beta": 2,\n    "sgm_uniform": 3,\n}\n',
        encoding="utf-8",
    )
    return base


def _cell(cell_id: str = "phx_base", **overrides) -> dict:
    cell = {
        "id": cell_id,
        "slug": "phoenix",
        "host": HOST,
        "res_arm": "R0_1mp",
        "sampler_arm": "S0_control",
        "prompt_arm": "P2_author_prose_sanitized",
        "lora": LORA,
        "lora_strength": 0.0,
        "seed": 104100,
    }
    cell.update(overrides)
    return {key: value for key, value in cell.items() if value is not ...}


def _plan(tmp_path: Path, *cells: dict, **overrides) -> Path:
    # Frozen prompts_v1.json still contains teardrop / windblown / flyaway.
    # Unit fixtures opt in so existing dry-run coverage stays on the live library.
    payload = {
        "schema": bench.PLAN_SCHEMA,
        "title": "Unit bench",
        "cells": list(cells),
        "allow_legacy_v1": True,
        **overrides,
    }
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


CLEAN_CUSTOM = (
    "Candid studio portrait of a young woman (rlyphoenix), platinum blonde hair, "
    "generous empty headroom above the crown of her head, complete head and shoulders visible."
)


# ---------------------------------------------------------------------------
# Plan validation and dry-run
# ---------------------------------------------------------------------------


@pytest.mark.skipif(
    not (REPO_ROOT / "Models").is_dir()
    or not (REPO_ROOT / "ComfyUI-Art").is_dir()
    or not cast_paths.prompt_alignments_path().is_file(),
    reason="needs git-ignored weights, ComfyUI-Art, and a resolvable Veil roster",
)
def test_dry_run_against_the_live_repo(tmp_path, capsys):
    plan = _plan(
        tmp_path,
        _cell("base"),
        _cell("lora", lora_strength=1.0),
        _cell("stack", lora_strength=1.0, lora2=REALISM, lora2_strength=0.6),
        _cell("s2", lora_strength=1.0, sampler_arm="S2_christine_2stage"),
    )
    out = tmp_path / "out"
    assert bench.main(["--plan", str(plan), "--out-dir", str(out), "--dry-run"]) == 0
    assert json.loads(capsys.readouterr().out)["cells"] == 4
    assert [path.name for path in out.iterdir()] == ["plan_validated.json"]
    report = json.loads((out / "plan_validated.json").read_text(encoding="utf-8"))
    library = json.loads((REPO_ROOT / LAB_REL / "prompts_v1.json").read_text(encoding="utf-8"))
    prompt = library["anchors"]["phoenix"]["P2_author_prose_sanitized"]
    assert {cell["prompt"] for cell in report["cells"]} == {prompt}
    assert len({cell["filename_prefix"] for cell in report["cells"]}) == 4
    assert all(cell["prompt_lint"]["ok"] is False for cell in report["cells"])
    assert all(
        "forbid:windblown" in cell["prompt_lint"]["issues"]
        or "forbid:teardrop" in cell["prompt_lint"]["issues"]
        for cell in report["cells"]
    )


def test_dry_run_records_every_cell(root, tmp_path):
    plan = _plan(
        tmp_path,
        _cell("base"),
        _cell("lora", lora_strength=1),
        _cell("s1", sampler_arm="S1_lds_ab2"),
    )
    out = tmp_path / "out"
    summary = bench.run_bench(plan, out, repo_root=root)
    assert summary["dry_run"] is True
    report = json.loads((out / "plan_validated.json").read_text(encoding="utf-8"))
    base, lora, s1 = report["cells"]
    assert base["lora"] is None and "LoraLoader" not in base["class_types"]
    assert lora["lora"] == LORA and lora["lora_strength"] == 1.0
    assert "LoraLoader" in lora["class_types"]
    assert "LDSKrea2PresetSampler" in s1["class_types"]
    assert "LDSKrea2PresetSampler" in report["required_classes"]
    assert base["host"] == "gonzaLomoKrea2_v50_fp8" and base["unet"] == HOST
    assert (base["width"], base["height"]) == (832, 1216)


@pytest.mark.parametrize(
    "text",
    [
        '{"schema": "rly.lab_bench_plan.v1", "cells": [{"id": "a", "lora_strength": NaN}]}',
        '{"schema": "rly.lab_bench_plan.v1", "cells": [{"id": "a", "lora_strength": -Infinity}]}',
        '{"schema": "rly.lab_bench_plan.v1", "cells": [{"id": "a", "lora_strength": 1e999}]}',
        '{"schema": "rly.lab_bench_plan.v1", "cells": [{"id": "a", "id": "b"}]}',
    ],
)
def test_non_strict_plan_json_is_rejected(root, tmp_path, text):
    path = tmp_path / "plan.json"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match="not strict JSON"):
        bench.load_bench_plan(path, repo_root=root)


@pytest.mark.parametrize(
    "slug", ["winnie", "georgia", "eliza_ibarra", "georgia_metart", "ines_cudna"]
)
def test_excluded_or_under_21_slug_is_rejected(root, tmp_path, slug):
    plan = _plan(tmp_path, _cell(slug=slug, prompt="portrait", prompt_arm=...))
    with pytest.raises(bench.LabBenchError, match="excluded or archived under-21"):
        bench.run_bench(plan, tmp_path / "out", repo_root=root)
    assert not (tmp_path / "out").exists()


def test_slug_must_be_on_the_adult_roster(root, tmp_path):
    with pytest.raises(bench.LabBenchError, match="not on the active 21\\+ roster"):
        bench.load_bench_plan(_plan(tmp_path, _cell(slug="nobody")), repo_root=root)
    roster_path = root / bench.ADULT_ROSTER_REL
    roster = json.loads(roster_path.read_text(encoding="utf-8"))
    next(row for row in roster["characters"] if row["slug"] == "phoenix")["age_years"] = 20
    roster_path.write_text(json.dumps(roster), encoding="utf-8")
    with pytest.raises(bench.LabBenchError, match="not on the active 21\\+ roster"):
        bench.load_bench_plan(_plan(tmp_path, _cell()), repo_root=root)


def test_missing_archive_roster_fails_closed(root, tmp_path):
    (root / ROSTER_REL).unlink()
    with pytest.raises(bench.LabBenchError, match="archive roster is missing"):
        bench.load_bench_plan(_plan(tmp_path, _cell()), repo_root=root)


def test_live_blocked_slugs_honors_excluded_registry_without_roster(
    tmp_path, monkeypatch
):
    veil = tmp_path / "clean_clone"
    excluded = veil / "cast" / "registries" / "excluded_under_21.json"
    excluded.parent.mkdir(parents=True)
    excluded.write_text(json.dumps({"slugs": ["registryonly"]}), encoding="utf-8")
    roster = veil / "cast" / "archive" / "under_21" / "roster.json"
    assert not roster.exists()
    monkeypatch.setenv("VEIL_RLY_ROOT", str(veil))
    blocked = bench._blocked_slugs(bench.REPO_ROOT)
    assert "registryonly" in blocked
    assert {"georgia", "ione", "taliya", "winnie"} <= blocked

    excluded.write_text(json.dumps({"slugs": []}), encoding="utf-8")
    with pytest.raises(bench.LabBenchError, match="missing or invalid"):
        bench._blocked_slugs(bench.REPO_ROOT)


def test_archived_character_cannot_enter_by_lora_or_trigger(root, tmp_path):
    lora = "Krea2\\characters\\_archive_rly_under_21\\Winnie\\w.safetensors"
    _touch(root / "Models" / "loras" / Path(*lora.split("\\")))
    with pytest.raises(bench.LabBenchError, match="excluded or archived character"):
        bench.load_bench_plan(_plan(tmp_path, _cell(lora=lora)), repo_root=root)
    cell = _cell(prompt="portrait of rlywinnie", prompt_arm=...)
    with pytest.raises(bench.LabBenchError, match="rlywinnie"):
        bench.load_bench_plan(_plan(tmp_path, cell), repo_root=root)


def test_duplicate_cell_id_is_rejected(root, tmp_path):
    plan = _plan(tmp_path, _cell("same"), _cell("SAME", seed=104101))
    with pytest.raises(bench.LabBenchError, match="duplicate cell id"):
        bench.load_bench_plan(plan, repo_root=root)


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ({}, {}),
        ({}, {"lora": ..., "lora_strength": ...}),
        ({}, {"lora_strength": -0.0}),
        (
            {"prompt": CLEAN_CUSTOM + " Left.", "prompt_arm": "x"},
            {"prompt": CLEAN_CUSTOM + " Right.", "prompt_arm": "x"},
        ),
    ],
)
def test_duplicate_prefix_is_rejected(root, tmp_path, first, second):
    plan = _plan(tmp_path, _cell("a", **first), _cell("b", **second))
    with pytest.raises(bench.LabBenchError, match="same filename prefix as cell a"):
        bench.load_bench_plan(plan, repo_root=root)


@pytest.mark.parametrize(
    ("overrides", "match"),
    [
        ({"seed": -1}, "seed"),
        ({"seed": 2**64}, "seed"),
        ({"seed": True}, "seed"),
        ({"seed": "104100"}, "seed"),
        ({"seed": ...}, "missing keys"),
        ({"lora_strength": True}, "finite number"),
        ({"lora_strength": "1.0"}, "finite number"),
        ({"lora_strength": 4.5}, "within"),
        ({"lora_strength": ...}, "lora_strength is required"),
        ({"lora": ..., "lora_strength": 1.0}, "requires --lora"),
        ({"lora_strenght": 1.0}, "unknown keys"),
        ({"lora": "..\\x.safetensors"}, r"\.\."),
        ({"lora": "Krea2\\missing.safetensors"}, "not found"),
        ({"lora_strength": 1.0, "lora2": LORA, "lora2_strength": 0.5}, "same active LoRA"),
        ({"host": HOST.replace("\\", "\\\\")}, "single backslashes"),
        ({"host": HOST.replace("\\", "/")}, "backslash separators"),
        ({"host": "D:\\x.safetensors"}, "relative path"),
        ({"host": HOST.replace("gonza", "Gonza")}, "exact case"),
        ({"host": "Krea-2\\NSFW\\GGUF\\x.gguf"}, r"\.safetensors"),
        ({"res_arm": "R9"}, "unknown resolution arm"),
        ({"sampler_arm": "S9"}, "unknown sampler arm"),
        ({"prompt_arm": "P9"}, "no library text"),
        ({"prompt_arm": "trigger"}, "no library text"),
        ({"prompt_arm": ...}, "needs prompt_arm or prompt"),
        ({"prompt": "something else"}, "differs from the library text"),
        ({"id": "bad id"}, "id must match"),
    ],
)
def test_bad_cells_are_rejected(root, tmp_path, overrides, match):
    with pytest.raises(ValueError, match=match):
        bench.load_bench_plan(_plan(tmp_path, _cell(**overrides)), repo_root=root)


def test_custom_windblown_prompt_fails_dry_run(root, tmp_path):
    cell = _cell(prompt=CLEAN_CUSTOM + " Soft windblown strands.", prompt_arm="dry_custom")
    with pytest.raises(bench.LabBenchError, match="forbid:windblown"):
        bench.load_bench_plan(_plan(tmp_path, cell, allow_legacy_v1=False), repo_root=root)


def test_custom_wet_prompt_fails_dry_run(root, tmp_path):
    cell = _cell(prompt=CLEAN_CUSTOM + " Wet skin.", prompt_arm="wet_custom")
    with pytest.raises(bench.LabBenchError, match="forbid:wet"):
        bench.load_bench_plan(_plan(tmp_path, cell), repo_root=root)


def test_sanitized_custom_prompt_passes_and_records_lint(root, tmp_path):
    cell = _cell(prompt=CLEAN_CUSTOM, prompt_arm="dry_custom")
    plan = bench.load_bench_plan(_plan(tmp_path, cell, allow_legacy_v1=False), repo_root=root)
    lint = plan["cells"][0]["prompt_lint"]
    assert lint["ok"] is True, lint
    assert lint["issues"] == []
    out = tmp_path / "out"
    bench.run_bench(_plan(tmp_path, cell, allow_legacy_v1=False), out, repo_root=root)
    report = json.loads((out / "plan_validated.json").read_text(encoding="utf-8"))
    assert report["cells"][0]["prompt_lint"]["ok"] is True


def test_live_library_without_legacy_flag_fails_dry_run(root, tmp_path):
    with pytest.raises(bench.LabBenchError, match="allow_legacy_v1"):
        bench.load_bench_plan(_plan(tmp_path, _cell(), allow_legacy_v1=False), repo_root=root)


def test_live_library_legacy_flag_records_prompt_lint(root, tmp_path):
    plan = bench.load_bench_plan(_plan(tmp_path, _cell()), repo_root=root)
    lint = plan["cells"][0]["prompt_lint"]
    assert lint["ok"] is False
    assert lint["legacy_library"] is True
    assert lint.get("legacy_allowed") is True
    assert "forbid:windblown" in lint["issues"] or "forbid:teardrop" in lint["issues"]


def test_missing_runtime_fails_the_plan(root, tmp_path):
    samplers = root / "ComfyUI-Art" / "comfy" / "samplers.py"
    samplers.write_text(samplers.read_text("utf-8").replace('"euler", ', ""), encoding="utf-8")
    with pytest.raises(bench.LabBenchError, match="missing sampler euler"):
        bench.load_bench_plan(_plan(tmp_path, _cell()), repo_root=root)


# ---------------------------------------------------------------------------
# Loopback guard and live-node preflight
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "url",
    [
        "http://192.168.1.5:8188",
        "http://0.0.0.0:8188",
        "https://127.0.0.1:8188",
        "http://127.0.0.1.evil.test:8188",
        "http://127.0.0.1@evil.test:8188",
        "http://user@127.0.0.1:8188",
        "http://127.0.0.1:8188/api",
        "http://127.0.0.1:99999",
        "file:///C:/x",
        "127.0.0.1:8188",
    ],
)
@pytest.mark.parametrize("dry_run", [True, False])
def test_non_loopback_url_is_rejected(root, tmp_path, url, dry_run):
    plan = _plan(tmp_path, _cell())
    with pytest.raises(bench.LabBenchError, match="comfy-url"):
        bench.run_bench(plan, tmp_path / "out", dry_run=dry_run, comfy_url=url, repo_root=root)
    assert not (tmp_path / "out").exists()


def test_cli_rejects_non_loopback_url(tmp_path, capsys):
    argv = ["--plan", str(tmp_path / "p.json"), "--out-dir", str(tmp_path / "out"),
            "--comfy-url", "http://10.0.0.2:8188"]
    assert bench.main(argv) == 2
    assert "loopback" in json.loads(capsys.readouterr().out)["errors"][0]


def test_loopback_url_is_normalized():
    assert bench._loopback_base_url("http://localhost:9000/") == "http://localhost:9000"
    assert bench._loopback_base_url("http://127.0.0.1") == "http://127.0.0.1:8188"


def test_preflight_names_the_withheld_node(monkeypatch):
    calls = []

    def fake(url, payload=None, *, timeout=30.0):
        calls.append(url)
        name = url.rsplit("/", 1)[-1]
        return {} if name == "LDSKrea2PresetSampler" else {name: {}}

    monkeypatch.setattr(bench, "_http_json", fake)
    url = "http://127.0.0.1:8188"
    assert bench.check_comfy_live_nodes(url, ["VAEDecode", "KSampler"]) == {
        "ok": True, "checked": ["KSampler", "VAEDecode"],
    }
    with pytest.raises(bench.LabBenchError, match="LDSKrea2PresetSampler.*nothing was queued"):
        bench.check_comfy_live_nodes(url, ["KSampler", "LDSKrea2PresetSampler"])
    assert calls[-1] == f"{url}/object_info/LDSKrea2PresetSampler"
    with pytest.raises(bench.LabBenchError, match="loopback"):
        bench.check_comfy_live_nodes("http://example.test:8188", ["KSampler"])


# ---------------------------------------------------------------------------
# RESULTS.md
# ---------------------------------------------------------------------------


def _pair(cell_id, *, strength, seed, cos, lap=200.0, spec=0.0, noise=4.0, **overrides):
    path = f"D:\\stills\\{cell_id}.png"
    manifest = {
        "id": cell_id, "slug": "phoenix", "host": "Lomo_v5", "res_arm": "R0_1mp",
        "sampler_arm": "S0_control", "prompt_arm": "P0_control",
        "lora": "Krea2\\phx.safetensors" if strength else None, "lora_strength": strength,
        "lora2": None, "lora2_strength": 0.0, "seed": seed, "still_path": path,
        "elapsed_s": 25.0, **overrides,
    }
    scores = {
        "still_path": path, "cos_auth": cos, "cos_auth_max": cos, "lap1024": lap,
        "spec_clip_pct": spec, "noise_proxy": noise,
    }
    return scores, manifest


def _render(*pairs, **kwargs):
    evals, manifest = zip(*pairs)
    return bench.render_bench_markdown(evals, manifest, title="T", **kwargs)


def test_markdown_exact_table_delta_and_flags():
    text = _render(
        _pair("base_a", strength=0.0, seed=104100, cos=0.4565, lap=208.3, spec=1.0725, noise=3.82),
        _pair("lora_a", strength=1.0, seed=104100, cos=0.6698, lap=243.7, spec=0.2, noise=4.25),
        _pair("lora_b", strength=1.0, seed=104101, cos=0.6637, lap=287.5, spec=0.0002, noise=4.59),
    )
    common = "phoenix | Lomo_v5 | R0_1mp | S0_control | P0_control"
    assert (
        f"| base_a | {common} | base | **FAIL** | 104100 | 25.00 | 0.4565 | 0.4565 | 208.3 "
        "| 1.0725 | 3.82 |"
    ) in text
    # Exactly at the gate passes.
    assert (
        f"| lora_a | {common} | phx @ 1 | PASS | 104100 | 25.00 | 0.6698 | 0.6698 | 243.7 "
        "| 0.2000 | 4.25 |"
    ) in text
    assert f"| {common} | phx @ 1 | 2 | 2 | 0.6667 | 0.0061 | 265.6 | 0.1001 | 4.42 | 25.00 |" in text
    assert (
        "| lora_a | base_a | lora | above ε | 104100 | 0.4565 | 0.6698 | +0.2133 | +35.4 "
        "| -0.8725 | +0.43 |"
    ) in text
    assert "2 PASS, 1 FAIL (base_a)" in text
    assert "ε = max(0.0300, 0.0061) = **0.0300**" in text
    assert "1.0 cells without a matched 0.0 base: lora_b." in text
    assert "Multi-seed scope: 1 of 2 configurations" in text
    assert "`LANCZOS` + Gaussian" in text and "`INTER_AREA`" in text
    assert "human eye read" in text


def test_noise_floor_widens_to_the_seed_spread():
    pairs = [
        _pair("base_a", strength=0.0, seed=1, cos=0.50),
        _pair("lora_a", strength=1.0, seed=1, cos=0.55),
        _pair("lora_b", strength=1.0, seed=2, cos=0.62),
    ]
    text = _render(*pairs)
    assert "ε = max(0.0300, 0.0700) = **0.0700**" in text
    assert "| lora_a | base_a | lora | within ε |" in text
    # The same +0.05 clears the fixed floor once the second seed is gone.
    single = _render(*pairs[:2])
    assert "ε = **0.0300**" in single
    assert "| lora_a | base_a | lora | above ε |" in single
    assert "Single-seed scope" in single


def test_delta_equal_to_the_floor_is_within_noise():
    text = _render(
        _pair("base", strength=0.0, seed=1, cos=0.50), _pair("lora", strength=1.0, seed=1, cos=0.53)
    )
    assert "| lora | base | lora | within ε |" in text


def test_second_slot_pairs_only_with_a_matching_first_slot():
    stack = {"lora": "re.safetensors", "lora2": "phx.safetensors", "lora2_strength": 1.0}
    text = _render(
        _pair("bare", strength=0.0, seed=1, cos=0.40),
        _pair("realism", strength=0.6, seed=1, cos=0.50, lora="re.safetensors"),
        _pair("stack", strength=0.6, seed=1, cos=0.75, **stack),
    )
    assert "| stack | realism | lora2 | above ε | 1 | 0.5000 | 0.7500 | +0.2500 |" in text
    assert "| stack | bare |" not in text


def test_unscored_still_is_reported_not_averaged():
    text = _render(
        _pair("base", strength=0.0, seed=1, cos=0.4),
        _pair("lora_a", strength=1.0, seed=1, cos=None),
        _pair("lora_b", strength=1.0, seed=2, cos=0.7),
    )
    assert "| phx @ 1 | 2 | 1 | 0.7000 | n/a |" in text
    assert "| lora_a | base | lora | n/a |" in text
    assert "No ArcFace score for: lora_a." in text


def test_unscored_still_lists_identity_status_and_fail_reason():
    text = _render(
        _pair("base", strength=0.0, seed=1, cos=0.4),
        _pair(
            "lora_a",
            strength=1.0,
            seed=1,
            cos=None,
            identity_status="unscored_no_face",
            fail_reason="no_face",
        ),
    )
    assert "No ArcFace score for: lora_a (unscored_no_face, no_face)." in text


def test_white_wall_and_glam_clip_are_advisory_not_fail():
    text = _render(
        _pair(
            "wall",
            strength=0.0,
            seed=1,
            cos=0.5,
            spec=0.6988,
            scene_class="editorial_clothed_white_wall",
        ),
        _pair(
            "glam",
            strength=0.0,
            seed=2,
            cos=0.5,
            spec=0.31,
            scene_class="glam_chrome_neon",
        ),
        _pair(
            "hang",
            strength=0.0,
            seed=3,
            cos=0.5,
            spec=0.31,
            scene_class="hang_sheet_bare",
        ),
        _pair("studio", strength=0.0, seed=4, cos=0.5, spec=0.31),
    )
    assert "| wall |" in text and "ADVISORY" in text
    assert "| glam |" in text
    assert "| hang |" in text and "**FAIL**" in text
    assert "2 FAIL" in text
    assert "2 ADVISORY" in text
    hang_line = next(line for line in text.splitlines() if line.startswith("| hang |"))
    studio_line = next(line for line in text.splitlines() if line.startswith("| studio |"))
    wall_line = next(line for line in text.splitlines() if line.startswith("| wall |"))
    glam_line = next(line for line in text.splitlines() if line.startswith("| glam |"))
    assert "**FAIL**" in hang_line
    assert "**FAIL**" in studio_line
    assert "ADVISORY" in wall_line
    assert "ADVISORY" in glam_line
    assert "**FAIL**" not in wall_line
    assert "**FAIL**" not in glam_line


def test_markdown_is_deterministic_and_strict_about_its_join():
    pairs = [
        _pair("a", strength=0.0, seed=1, cos=0.4), _pair("b", strength=1.0, seed=1, cos=0.6)
    ]
    evals, manifest = zip(*pairs)
    first = bench.render_bench_markdown(evals, manifest, title="T")
    assert first == bench.render_bench_markdown(evals[::-1], manifest, title="T")
    with pytest.raises(bench.LabBenchError, match="no unique eval row"):
        bench.render_bench_markdown(evals[:1], manifest, title="T")
    with pytest.raises(bench.LabBenchError, match="missing from the manifest"):
        bench.render_bench_markdown(evals, manifest[:1], title="T")
    with pytest.raises(ValueError, match="lap1024"):
        _render(_pair("a", strength=0.0, seed=1, cos=0.4, lap=float("nan")))


# ---------------------------------------------------------------------------
# Mocked live run
# ---------------------------------------------------------------------------


class FakeComfy:
    """Answers the few ComfyUI routes the runner uses, one job at a time."""

    def __init__(self, output: Path) -> None:
        self.output = output
        self.withheld: set[str] = set()
        self.busy = False
        self.fail_at: int | None = None
        self.error = {"exception_type": "RuntimeError", "exception_message": "boom"}
        self.never_finish = False
        self.graphs: list[dict] = []
        self.history: dict[str, dict] = {}
        self.unread: set[str] = set()

    def __call__(self, url, payload=None, *, timeout=30.0):
        assert url.startswith("http://127.0.0.1:8188/")
        route, _, tail = url.removeprefix("http://127.0.0.1:8188/").partition("/")
        if route == "queue":
            return {"queue_running": [["other"]] if self.busy else [], "queue_pending": []}
        if route == "object_info":
            name = unquote(tail)
            return {} if name in self.withheld else {name: {}}
        if route == "history":
            self.unread.discard(tail)
            return {} if self.never_finish else {tail: self.history[tail]}
        assert route == "prompt" and not self.unread, "submitted before the last job was read"
        return self._submit(payload["prompt"])

    def _submit(self, graph: dict) -> dict:
        from PIL import Image

        self.graphs.append(graph)
        prompt_id = f"job-{len(self.graphs)}"
        self.unread.add(prompt_id)
        if self.fail_at == len(self.graphs):
            self.history[prompt_id] = {
                "outputs": {},
                "status": {
                    "status_str": "error", "completed": False,
                    "messages": [["execution_error", {"node_type": "KSampler", **self.error}]],
                },
            }
            return {"prompt_id": prompt_id, "node_errors": {}}
        by_class = {node["class_type"]: node["inputs"] for node in graph.values()}
        size = (by_class["EmptySD3LatentImage"]["width"], by_class["EmptySD3LatentImage"]["height"])
        relative = Path(by_class["SaveImage"]["filename_prefix"] + "_00001_.png")
        target = self.output / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", size, (40 * len(self.graphs), 90, 120)).save(target)
        image = {"filename": relative.name, "subfolder": str(relative.parent), "type": "output"}
        self.history[prompt_id] = {
            "outputs": {"9": {"images": [image]}},
            "status": {"status_str": "success", "completed": True, "messages": []},
        }
        return {"prompt_id": prompt_id, "node_errors": {}}


@pytest.fixture
def comfy(root, tmp_path, monkeypatch) -> FakeComfy:
    pytest.importorskip("cv2")
    from PIL import Image
    import rly_bust_render_kernel as kernel
    import rly_identity_eval as identity

    for index, name in enumerate(("Phoenix", "Aspen")):
        plate = root / bench.SHELF_REL / name / "author" / "01.png"
        Image.new("RGB", (32, 32), (90, 40 * index, 60)).save(plate)
    fake = FakeComfy(tmp_path / "media")
    monkeypatch.setattr(bench, "_http_json", fake)
    monkeypatch.setattr(bench, "POLL_INTERVAL_S", 0.0)
    monkeypatch.setattr(bench, "LIVE_MODULES", ("numpy", "PIL", "cv2"))
    monkeypatch.setattr(kernel, "_MEDIA_ROOT", fake.output)
    monkeypatch.setattr(
        kernel, "_run_router_status",
        lambda: subprocess.CompletedProcess([], 0, stdout='{"holder": "idle"}', stderr=""),
    )
    monkeypatch.setattr(
        identity, "make_insightface_embedder", lambda **kwargs: lambda path: [1.0, 0.5, 0.25]
    )
    return fake


def _live(root, tmp_path, *cells, **kwargs):
    kwargs.setdefault("skip_review_lane", True)
    return bench.run_bench(
        _plan(tmp_path, *cells), tmp_path / "out", dry_run=False, repo_root=root, **kwargs
    )


def test_sequential_run_writes_all_evidence(root, tmp_path, comfy):
    summary = _live(
        root, tmp_path,
        _cell("base"),
        _cell("lora", lora_strength=1.0),
        _cell("asp", slug="aspen"),
        cache_dir=tmp_path / "cache",
    )
    out = tmp_path / "out"
    assert summary["ok"] is True and summary["review_lane"] is None
    assert len(comfy.graphs) == 3
    stills = json.loads((out / "stills_manifest.json").read_text(encoding="utf-8"))
    assert stills["schema"] == "rly.lab_stills.v1" and stills["status"] == "complete"
    assert [row["id"] for row in stills["stills"]] == ["base", "lora", "asp"]
    assert all(Path(row["still_path"]).is_file() for row in stills["stills"])
    assert [row["prompt_id"] for row in stills["stills"]] == ["job-1", "job-2", "job-3"]
    evals = [json.loads(line) for line in (out / "lab_eval.jsonl").read_text("utf-8").splitlines()]
    assert len(evals) == 3 and evals[0]["cos_auth"] == pytest.approx(1.0)
    for slug in ("phoenix", "aspen"):
        assert json.loads((out / f"arcface_{slug}.json").read_text("utf-8"))["character_key"] == slug
    assert len(list((tmp_path / "cache").glob("*.centroid.json"))) == 2
    results = (out / "RESULTS.md").read_text(encoding="utf-8")
    assert results.startswith("# Unit bench\n")
    assert "| lora | base | lora | within ε |" in results
    matrix = (out / "matrix.html").read_text(encoding="utf-8")
    assert '"id":"lora","label":"LoRA"' in matrix


def test_existing_run_is_never_overwritten(root, tmp_path, comfy):
    _live(root, tmp_path, _cell())
    before = (tmp_path / "out" / "stills_manifest.json").read_bytes()
    with pytest.raises(bench.LabBenchError, match="already holds a bench run"):
        _live(root, tmp_path, _cell(seed=7))
    assert (tmp_path / "out" / "stills_manifest.json").read_bytes() == before
    assert len(comfy.graphs) == 1


def test_withheld_node_stops_the_run_before_the_first_render(root, tmp_path, comfy):
    comfy.withheld = {"LDSKrea2PresetSampler"}
    with pytest.raises(bench.LabBenchError, match="LDSKrea2PresetSampler"):
        _live(root, tmp_path, _cell("ok"), _cell("s1", sampler_arm="S1_lds_ab2"))
    assert comfy.graphs == []
    assert not (tmp_path / "out" / "stills_manifest.json").exists()


def test_busy_queue_stops_the_run(root, tmp_path, comfy):
    comfy.busy = True
    with pytest.raises(RuntimeError, match="busy"):
        _live(root, tmp_path, _cell())
    assert comfy.graphs == []


def test_gpu_held_by_another_tool_stops_the_run(root, tmp_path, comfy, monkeypatch):
    import rly_bust_render_kernel as kernel

    held = subprocess.CompletedProcess([], 0, stdout='{"holder": "lmstudio"}', stderr="")
    monkeypatch.setattr(kernel, "_run_router_status", lambda: held)
    with pytest.raises(RuntimeError, match="lmstudio"):
        _live(root, tmp_path, _cell())
    assert comfy.graphs == []


def test_oom_aborts_and_keeps_finished_stills(root, tmp_path, comfy):
    comfy.fail_at = 2
    comfy.error = {
        "exception_type": "torch.OutOfMemoryError", "exception_message": "Allocation on device",
    }
    with pytest.raises(bench.LabBenchError, match="aborted at cell b .*GPU out of memory"):
        _live(root, tmp_path, _cell("a"), _cell("b", seed=2), _cell("c", seed=3))
    assert len(comfy.graphs) == 2
    stills = json.loads((tmp_path / "out" / "stills_manifest.json").read_text(encoding="utf-8"))
    assert stills["status"] == "aborted" and stills["planned"] == 3
    assert [row["id"] for row in stills["stills"]] == ["a"]
    assert not (tmp_path / "out" / "RESULTS.md").exists()


def test_timeout_aborts(root, tmp_path, comfy):
    comfy.never_finish = True
    with pytest.raises(bench.LabBenchError, match="timed out after 0.05s; prompt job-1"):
        _live(root, tmp_path, _cell(), timeout_s=0.05)


def test_dead_daemon_aborts_after_repeated_poll_failures(monkeypatch):
    calls = []

    def dead(url, payload=None, *, timeout=30.0):
        calls.append(url)
        raise bench.LabBenchError("connection refused")

    monkeypatch.setattr(bench, "_http_json", dead)
    monkeypatch.setattr(bench, "POLL_INTERVAL_S", 0.0)
    with pytest.raises(bench.LabBenchError, match="connection refused"):
        bench._wait_for_prompt("http://127.0.0.1:8188", "job", 30.0)
    assert len(calls) == bench.MAX_POLL_FAILURES


def test_review_lane_runs_unless_skipped(root, tmp_path, comfy, monkeypatch):
    with pytest.raises(bench.LabBenchError, match="--skip-review-lane"):
        _live(root, tmp_path, _cell(), skip_review_lane=False)
    assert comfy.graphs == []

    _touch(bench._review_lane_script(root))
    commands = []

    def fake_run(command, **kwargs):
        commands.append(command)
        output = Path(command[command.index("--output-dir") + 1])
        output.mkdir()
        (output / "review_summary.json").write_text("{}", encoding="utf-8")
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")

    monkeypatch.setattr(bench.subprocess, "run", fake_run)
    summary = _live(root, tmp_path, _cell(), skip_review_lane=False)
    assert summary["review_lane"] == str((tmp_path / "out" / "review_out").resolve())
    assert len(commands) == 1
    assert commands[0][1].endswith("review_lane_cpu.py")
    assert commands[0][commands[0].index("--source") + 1] == "rly_manifest"


# ---------------------------------------------------------------------------
# Import guard
# ---------------------------------------------------------------------------


def test_import_and_dry_run_stay_stdlib_only(root, tmp_path):
    plan = _plan(tmp_path, _cell())
    code = (
        "import sys; sys.path.insert(0, sys.argv[1]);"
        "import rly_lab_bench as b;"
        "b.run_bench(sys.argv[2], sys.argv[3], repo_root=sys.argv[4]);"
        "bad = [m for m in ('numpy', 'cv2', 'torch', 'PIL', 'insightface') if m in sys.modules];"
        "print(bad); sys.exit(1 if bad else 0)"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code, str(SCRIPTS_DIR), str(plan), str(tmp_path / "out"), str(root)],
        capture_output=True, text=True, check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout.strip() == "[]"


def test_author_dir_prefers_media_vault_over_shelf(root, tmp_path, monkeypatch):
    media = tmp_path / "media_vault"
    vault = media / "author" / "phoenix"
    vault.mkdir(parents=True)
    (vault / "vault.png").write_bytes(b"vault")
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))
    chosen = bench._author_dir(root, "phoenix")
    assert chosen == vault.resolve()
    assert not (chosen / "01.png").exists() or chosen != (
        root / bench.SHELF_REL / "Phoenix" / "author"
    ).resolve()


def test_author_dir_falls_back_to_shelf_when_media_missing(root, tmp_path, monkeypatch, capsys):
    media = tmp_path / "media_vault"
    (media / "author").mkdir(parents=True)
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))
    chosen = bench._author_dir(root, "phoenix")
    assert chosen == (root / bench.SHELF_REL / "Phoenix" / "author").resolve()
    assert "falling back" in capsys.readouterr().err


def test_author_dir_uses_media_when_shelf_folder_missing(tmp_path, monkeypatch):
    hub = tmp_path / "hub_no_shelf"
    media = tmp_path / "media_vault"
    vault = media / "author" / "phoenix"
    vault.mkdir(parents=True)
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))
    chosen = bench._author_dir(hub, "phoenix")
    assert chosen == vault.resolve()


def test_author_dir_rejects_escaping_media_symlink(root, tmp_path, monkeypatch):
    media = tmp_path / "media_vault"
    author_root = media / "author"
    author_root.mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "leak.png").write_bytes(b"leak")
    shelf_plate = root / bench.SHELF_REL / "Phoenix" / "author" / "01.png"
    shelf_plate.write_bytes(b"shelf")
    try:
        (author_root / "phoenix").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("directory symlinks are not available")
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))
    with pytest.raises(cast_paths.CastPathError, match="escapes|containment"):
        bench._author_dir(root, "phoenix")


def test_empty_vault_slug_dir_does_not_fall_back_to_shelf(root, tmp_path, monkeypatch):
    media = tmp_path / "media_vault"
    vault = media / "author" / "phoenix"
    vault.mkdir(parents=True)
    shelf_plate = root / bench.SHELF_REL / "Phoenix" / "author" / "01.png"
    shelf_plate.write_bytes(b"shelf")
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))
    chosen = bench._author_dir(root, "phoenix")
    assert chosen == vault.resolve()
    assert list(chosen.iterdir()) == []
    assert not (chosen / "01.png").exists()


def test_author_dir_missing_fails_closed(tmp_path, monkeypatch):
    hub = tmp_path / "hub_empty"
    media = tmp_path / "media_vault"
    (media / "author").mkdir(parents=True)
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))
    with pytest.raises(bench.LabBenchError, match="no author plates"):
        bench._author_dir(hub, "phoenix")


def _cli_with_fixture_root(monkeypatch, root: Path):
    original = bench.run_bench

    def wrapped(plan_path, out_dir, **kwargs):
        kwargs.setdefault("repo_root", root)
        return original(plan_path, out_dir, **kwargs)

    monkeypatch.setattr(bench, "run_bench", wrapped)


def _assert_cli_cast_path_error(capsys, match: str) -> None:
    captured = capsys.readouterr()
    assert "Traceback" not in captured.out
    assert "Traceback" not in captured.err
    payload = json.loads(captured.out)
    assert payload["ok"] is False
    assert payload["errors"]
    assert re.search(match, payload["errors"][0])


@pytest.mark.parametrize("media_root", ["", "   "])
def test_cli_blank_media_root_fails_closed_without_traceback(
    root, tmp_path, monkeypatch, capsys, media_root
):
    _cli_with_fixture_root(monkeypatch, root)
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", media_root)
    plan = _plan(tmp_path, _cell())
    rc = bench.main(["--plan", str(plan), "--out-dir", str(tmp_path / "out"), "--dry-run"])
    assert rc != 0
    _assert_cli_cast_path_error(capsys, r"VEIL_RLY_MEDIA_ROOT is set but empty")


def test_cli_missing_media_root_fails_closed_without_traceback(
    root, tmp_path, monkeypatch, capsys
):
    _cli_with_fixture_root(monkeypatch, root)
    missing = tmp_path / "missing_media_vault"
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(missing))
    plan = _plan(tmp_path, _cell())
    rc = bench.main(["--plan", str(plan), "--out-dir", str(tmp_path / "out"), "--dry-run"])
    assert rc != 0
    _assert_cli_cast_path_error(capsys, r"VEIL_RLY_MEDIA_ROOT is not a directory")


def test_cli_rejected_vault_dir_fails_closed_without_traceback(
    root, tmp_path, monkeypatch, capsys
):
    media = tmp_path / "media_vault"
    author_root = media / "author"
    author_root.mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    try:
        (author_root / "phoenix").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("directory symlinks are not available")
    _cli_with_fixture_root(monkeypatch, root)
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))
    plan = _plan(tmp_path, _cell())
    rc = bench.main(["--plan", str(plan), "--out-dir", str(tmp_path / "out"), "--dry-run"])
    assert rc != 0
    _assert_cli_cast_path_error(capsys, r"escapes|containment")
