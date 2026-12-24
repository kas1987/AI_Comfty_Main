"""Tests for scripts/audit_comfy_allowlist.py."""

from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from audit_comfy_allowlist import (  # noqa: E402
    ART,
    AUDIO,
    STUDIO,
    audit_allowlist,
    classify_pack,
    is_ignored_name,
    known_pack_names,
    main,
    probe_live_object_info,
)
from comfyui.profiles import ART as PROFILE_ART  # noqa: E402

REPO_ROOT = SCRIPTS_DIR.parent


def _touch_dir(root: Path, name: str) -> None:
    (root / name).mkdir(parents=True, exist_ok=True)


def test_profiles_source_is_the_live_allowlist() -> None:
    assert ART.whitelist == PROFILE_ART.whitelist
    assert "chromatic_guard" in ART.withheld_packs
    assert "ComfyUI-Pixaroma" in ART.whitelist
    assert "ComfyUI-Pixaroma" in AUDIO.whitelist
    assert "ComfyUI-GGUF" in ART.whitelist
    assert "ComfyUI-GGUF" in STUDIO.whitelist
    assert "websocket_image_save.py" in ART.whitelist


def test_known_list_is_allowlists_plus_withheld() -> None:
    known = known_pack_names()
    assert "Atlas" in known
    assert "ComfyUI-Qwen-TTS" in known
    assert "StudioShoot" in known
    assert "chromatic_guard" in known
    for pack in (
        "comfyui-easy-use",
        "comfyui-gguf-loader",
        "comfyui-starnodes-modelconverter",
        "lds_krea_sampler",
    ):
        assert pack in known
        assert pack in ART.withheld_packs
        assert pack not in ART.whitelist
    for pack in ("cg-use-everywhere", "comfyui-kjnodes", "rgthree-comfy"):
        assert pack in known
        assert pack in ART.whitelist
        assert pack not in ART.withheld_packs


def test_classify_pack_covers_every_bucket() -> None:
    assert classify_pack("Atlas") == "art"
    assert classify_pack("ComfyUI-Qwen-TTS") == "audio"
    assert classify_pack("StudioShoot") == "studio"
    assert classify_pack("ComfyUI-Pixaroma") == "multi_profile"
    assert classify_pack("ComfyUI-GGUF") == "multi_profile"
    assert classify_pack("chromatic_guard") == "withheld_known"
    assert classify_pack("rgthree-comfy") == "art"
    assert classify_pack("cg-use-everywhere") == "art"
    assert classify_pack("comfyui-kjnodes") == "art"
    assert classify_pack("comfyui-gguf-loader") == "withheld_known"
    assert classify_pack("mystery-pack") == "unassigned"


def test_ignored_names_cover_cache_git_and_disabled_prefixes() -> None:
    assert is_ignored_name("__pycache__")
    assert is_ignored_name(".git")
    assert is_ignored_name(".hidden")
    assert is_ignored_name("OldPack.disabled")
    assert is_ignored_name("disabled-pack")
    assert not is_ignored_name("Atlas")


def test_audit_classifies_tmp_custom_nodes(tmp_path: Path) -> None:
    root = tmp_path / "custom_nodes"
    root.mkdir()
    for name in (
        "Atlas",
        "ComfyUI-Qwen-TTS",
        "StudioShoot",
        "ComfyUI-Pixaroma",
        "chromatic_guard",
        "mystery-pack",
        "__pycache__",
        ".git",
        ".secret",
        "retired.disabled",
    ):
        _touch_dir(root, name)
    (root / "websocket_image_save.py").write_text("# art file\n", encoding="utf-8")
    (root / "example_node.py.example").write_text("# example\n", encoding="utf-8")

    report = audit_allowlist(root)
    by_name = {pack["name"]: pack["classification"] for pack in report["packs"]}
    assert by_name["Atlas"] == "art"
    assert by_name["ComfyUI-Qwen-TTS"] == "audio"
    assert by_name["StudioShoot"] == "studio"
    assert by_name["ComfyUI-Pixaroma"] == "multi_profile"
    assert by_name["chromatic_guard"] == "withheld_known"
    assert by_name["mystery-pack"] == "unassigned"
    assert "__pycache__" in report["ignored"]
    assert ".git" in report["ignored"]
    assert ".secret" in report["ignored"]
    assert "retired.disabled" in report["ignored"]
    assert report["unassigned"] == ["mystery-pack"]
    assert report["counts"]["unassigned"] == 1
    assert any(item["name"] == "websocket_image_save.py" for item in report["whitelist_files"])
    assert "example_node.py.example" in report["extra_files"]
    assert not report["ok"]


def test_default_cli_exits_zero_even_with_unassigned(tmp_path: Path, capsys) -> None:
    root = tmp_path / "custom_nodes"
    root.mkdir()
    _touch_dir(root, "mystery-pack")
    code = main(["--custom-nodes", str(root)])
    captured = capsys.readouterr()
    assert code == 0
    assert "unassigned=1" in captured.out
    assert "mystery-pack" in captured.out


def test_json_cli_emits_machine_readable_report(tmp_path: Path, capsys) -> None:
    root = tmp_path / "custom_nodes"
    root.mkdir()
    _touch_dir(root, "Atlas")
    code = main(["--custom-nodes", str(root), "--json"])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert code == 0
    assert payload["counts"]["art"] == 1
    assert payload["packs"][0]["name"] == "Atlas"


def test_write_cli_saves_json_report(tmp_path: Path) -> None:
    root = tmp_path / "custom_nodes"
    root.mkdir()
    _touch_dir(root, "Atlas")
    out = tmp_path / "reports" / "drift.json"
    code = main(["--custom-nodes", str(root), "--write", str(out)])
    assert code == 0
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["counts"]["art"] == 1


def test_strict_exits_one_only_for_unknown_unassigned(tmp_path: Path) -> None:
    root = tmp_path / "custom_nodes"
    root.mkdir()
    _touch_dir(root, "Atlas")
    _touch_dir(root, "chromatic_guard")
    assert main(["--custom-nodes", str(root), "--strict"]) == 0
    _touch_dir(root, "mystery-pack")
    assert main(["--custom-nodes", str(root), "--strict"]) == 1


def test_check_live_never_fails_when_unreachable(tmp_path: Path, capsys) -> None:
    root = tmp_path / "custom_nodes"
    root.mkdir()
    _touch_dir(root, "Atlas")
    code = main(
        [
            "--custom-nodes",
            str(root),
            "--check-live",
            "--live-url",
            "http://127.0.0.1:1/object_info",
            "--live-timeout",
            "0.2",
            "--json",
        ]
    )
    payload = json.loads(capsys.readouterr().out)
    assert code == 0
    assert payload["live"]["reachable"] is False


def test_probe_live_object_info_unreachable() -> None:
    result = probe_live_object_info("http://127.0.0.1:1/object_info", timeout=0.2)
    assert result["reachable"] is False
    assert result["loaded_modules"] == []


def test_repo_root_custom_nodes_scan_is_read_only() -> None:
    custom_nodes = REPO_ROOT / "ComfyUI-Art" / "custom_nodes"
    if not custom_nodes.is_dir():
        return
    before = sorted(path.name for path in custom_nodes.iterdir())
    report = audit_allowlist(custom_nodes)
    after = sorted(path.name for path in custom_nodes.iterdir())
    assert before == after
    assert set(report["counts"]) == {
        "art",
        "audio",
        "studio",
        "multi_profile",
        "withheld_known",
        "unassigned",
    }
