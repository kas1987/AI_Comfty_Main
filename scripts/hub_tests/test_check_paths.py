"""Tests for scripts/check_paths.py."""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from check_paths import check_paths, declared_paths, main  # noqa: E402


def _seed_live_tree(root: Path) -> None:
    for name in declared_paths(root)["models"]:
        (root / "Models" / name).mkdir(parents=True, exist_ok=True)
    (root / "ComfyUI-Art" / "input").mkdir(parents=True, exist_ok=True)
    (root / "ComfyUI-Art" / "user" / "default" / "workflows").mkdir(parents=True, exist_ok=True)


def test_declared_paths_are_repo_relative(tmp_path: Path) -> None:
    config = declared_paths(tmp_path)
    workflows = config["runtime"]["art_workflows"]
    assert workflows == tmp_path / "ComfyUI-Art" / "user" / "default" / "workflows"
    assert config["models"]["loras"] == tmp_path / "Models" / "loras"
    rendered = " ".join(str(path) for _label, path in ((k, p) for group in config.values() for k, p in group.items()))
    assert r"D:\.04_Prism" not in rendered
    assert r"D:\Fusion Core" not in rendered
    assert r"D:\.01_Downloads" not in rendered


def test_check_paths_separates_accessible_and_missing(tmp_path: Path) -> None:
    _seed_live_tree(tmp_path)
    accessible, missing = check_paths(declared_paths(tmp_path))
    assert missing == []
    assert accessible

    missing_root = tmp_path / "empty"
    missing_root.mkdir()
    _accessible, missing_rows = check_paths(declared_paths(missing_root))
    assert missing_rows
    assert all(not path.exists() for _label, path in missing_rows)


def test_default_cli_exits_zero_when_paths_missing(tmp_path: Path, capsys) -> None:
    code = main(["--repo-root", str(tmp_path)])
    captured = capsys.readouterr()
    assert code == 0
    assert "Missing:" in captured.out
    assert "art_workflows" in captured.out


def test_strict_cli_exits_one_when_paths_missing(tmp_path: Path) -> None:
    assert main(["--repo-root", str(tmp_path), "--strict"]) == 1


def test_strict_cli_exits_zero_when_declared_paths_exist(tmp_path: Path) -> None:
    _seed_live_tree(tmp_path)
    assert main(["--repo-root", str(tmp_path), "--strict"]) == 0

