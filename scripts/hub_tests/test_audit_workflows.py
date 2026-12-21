"""Tests for scripts/audit_workflows.py lane and retired-family helpers."""

from __future__ import annotations

import json
import sys
import urllib.error
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import audit_workflows  # noqa: E402
from audit_workflows import (  # noqa: E402
    apply_fixes,
    fetch_object_info,
    is_museum_rel,
    is_production_lane,
    is_template_lane,
    iter_graphs,
    retired_hits,
)


def test_retired_hits_ignores_krea_in_name() -> None:
    assert retired_hits("cyberrealisticXL_v10.safetensors")
    assert not retired_hits("CyberRealistic_Krea2_foo.safetensors")


def test_retired_hits_flags_krea_mixed_with_sdxl_or_pony() -> None:
    assert retired_hits("krea_sdxl_merge.safetensors")
    assert retired_hits("pony_krea_test.safetensors")
    assert retired_hits("foo_sdxl_bar.safetensors")


def test_retired_hits_does_not_warn_moss_juggernaut_filename() -> None:
    assert not retired_hits("juggernaut_moss_v1_int8_convrot.safetensors")


def test_retired_hits_flags_sdxl_juggernaut() -> None:
    assert retired_hits("juggernautXL_v9.safetensors")


def test_is_museum_rel() -> None:
    assert is_museum_rel("_archive/MOSS/foo.json")
    assert is_museum_rel("Reference/retired-catalogs/x.json")
    assert not is_museum_rel("Studio/StudioShoot/a.json")


def test_is_production_lane() -> None:
    assert is_production_lane("Studio/StudioShoot/x.json")
    assert is_production_lane("MOSS/01.json")
    assert is_production_lane("Bench/Sliders/01.json")
    assert not is_production_lane("Bench/foo.json")
    assert not is_production_lane("Studio/Templates/Template_Krea2_L1.json")


def test_is_template_lane() -> None:
    assert is_template_lane("Studio/Templates/Template_Krea2_L1.json")
    assert not is_template_lane("Studio/StudioShoot/a.json")


def test_iter_graphs_skips_museum_by_default(tmp_path: Path) -> None:
    root = tmp_path / "workflows"
    (root / "Studio" / "StudioShoot").mkdir(parents=True)
    (root / "_archive" / "MOSS").mkdir(parents=True)
    (root / "Studio" / "StudioShoot" / "ok.json").write_text("{}", encoding="utf-8")
    (root / "_archive" / "MOSS" / "dead.json").write_text("{}", encoding="utf-8")
    paths = iter_graphs(root)
    names = {p.name for p in paths}
    assert names == {"ok.json"}


def test_iter_graphs_production_only(tmp_path: Path) -> None:
    root = tmp_path / "workflows"
    (root / "Studio" / "StudioShoot").mkdir(parents=True)
    (root / "Studio" / "Templates").mkdir(parents=True)
    (root / "Bench").mkdir(parents=True)
    (root / "Studio" / "StudioShoot" / "shoot.json").write_text("{}", encoding="utf-8")
    (root / "Studio" / "Templates" / "tpl.json").write_text("{}", encoding="utf-8")
    (root / "Bench" / "bench.json").write_text("{}", encoding="utf-8")
    names = {p.name for p in iter_graphs(root, production_only=True)}
    assert names == {"shoot.json"}


def test_iter_graphs_templates_only(tmp_path: Path) -> None:
    root = tmp_path / "workflows"
    (root / "Studio" / "StudioShoot").mkdir(parents=True)
    (root / "Studio" / "Templates").mkdir(parents=True)
    (root / "Studio" / "StudioShoot" / "shoot.json").write_text("{}", encoding="utf-8")
    (root / "Studio" / "Templates" / "tpl.json").write_text("{}", encoding="utf-8")
    names = {p.name for p in iter_graphs(root, templates_only=True)}
    assert names == {"tpl.json"}


def test_apply_fixes_updates_positional_and_named_and_creates_backup(tmp_path: Path) -> None:
    root = tmp_path / "workflows"
    backup_root = tmp_path / "backup"
    graph_path = root / "Studio" / "sample.json"
    graph_path.parent.mkdir(parents=True)
    old = r"old_shelf\my_lora.safetensors"
    new = r"new_shelf\my_lora.safetensors"
    original = json.dumps(
        {
            "nodes": [
                {
                    "id": 1,
                    "type": "LoraLoader",
                    "widgets_values": [old, 0.8],
                    "widgets_values_named": {"lora_name": old, "strength_model": 0.8},
                }
            ]
        },
        indent=2,
    )
    graph_path.write_text(original, encoding="utf-8")

    applied = apply_fixes(graph_path, {old: new}, backup_root, root)

    assert applied == [(old, new)]
    updated = json.loads(graph_path.read_text(encoding="utf-8"))
    node = updated["nodes"][0]
    assert node["widgets_values"][0] == new
    assert node["widgets_values_named"]["lora_name"] == new
    backup_path = backup_root / "Studio" / "sample.json"
    assert backup_path.exists()
    assert backup_path.read_text(encoding="utf-8") == original


def test_apply_fixes_syncs_mismatched_slashes_across_stores(tmp_path: Path) -> None:
    root = tmp_path / "workflows"
    backup_root = tmp_path / "backup"
    graph_path = root / "mixed.json"
    graph_path.parent.mkdir(parents=True)
    old_backslash = r"old_shelf\sub\model.safetensors"
    old_slash = "old_shelf/sub/model.safetensors"
    new = r"new_shelf\sub\model.safetensors"
    original = json.dumps(
        {
            "nodes": [
                {
                    "id": 2,
                    "type": "UNETLoader",
                    "widgets_values": [old_slash, "default"],
                    "widgets_values_named": {"unet_name": old_backslash, "weight_dtype": "default"},
                }
            ]
        },
        indent=2,
    )
    graph_path.write_text(original, encoding="utf-8")

    applied = apply_fixes(graph_path, {old_backslash: new}, backup_root, root)

    assert (old_backslash, new) in applied
    assert (old_slash, new) in applied
    updated = json.loads(graph_path.read_text(encoding="utf-8"))
    node = updated["nodes"][0]
    assert node["widgets_values"][0] == new
    assert node["widgets_values_named"]["unet_name"] == new
    assert (backup_root / "mixed.json").read_text(encoding="utf-8") == original


def test_apply_fixes_handles_non_ascii_escaping_mismatch(tmp_path: Path) -> None:
    root = tmp_path / "workflows"
    backup_root = tmp_path / "backup"
    graph_path = root / "utf8.json"
    graph_path.parent.mkdir(parents=True)
    old = "old\\café.safetensors"
    new = "new\\café.safetensors"
    original = (
        '{"nodes": [{"id": 3, "type": "LoraLoader", '
        '"widgets_values": ["old\\\\caf\\u00e9.safetensors"], '
        '"widgets_values_named": {"lora_name": "old\\\\café.safetensors"}}]}'
    )
    graph_path.write_text(original, encoding="utf-8")

    applied = apply_fixes(graph_path, {old: new}, backup_root, root)

    assert applied == [(old, new)]
    updated = json.loads(graph_path.read_text(encoding="utf-8"))
    node = updated["nodes"][0]
    assert node["widgets_values"][0] == new
    assert node["widgets_values_named"]["lora_name"] == new
    assert (backup_root / "utf8.json").read_text(encoding="utf-8") == original


def test_fetch_object_info_offline_missing_cache_exits_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    missing_cache = tmp_path / "missing_object_info.json"
    monkeypatch.setattr(audit_workflows, "CACHE_PATH", missing_cache)

    with pytest.raises(SystemExit) as exc_info:
        fetch_object_info(offline=True)

    assert exc_info.value.code == 2
    assert "no cached /object_info" in capsys.readouterr().err


def test_fetch_object_info_unreachable_missing_cache_exits_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    missing_cache = tmp_path / "missing_object_info.json"
    monkeypatch.setattr(audit_workflows, "CACHE_PATH", missing_cache)

    def fail_urlopen(*_args: object, **_kwargs: object) -> None:
        raise urllib.error.URLError("connection refused")

    monkeypatch.setattr(audit_workflows.urllib.request, "urlopen", fail_urlopen)

    with pytest.raises(SystemExit) as exc_info:
        fetch_object_info(offline=False)

    assert exc_info.value.code == 2
    assert "no cache exists" in capsys.readouterr().err