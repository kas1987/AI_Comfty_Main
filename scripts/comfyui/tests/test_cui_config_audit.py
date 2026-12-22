"""Workstation config regression guards from the 2026-12-21 CUI deep audit.

Skips cleanly in bare clones where ``ComfyUI-Art/`` is git-ignored.
"""

from __future__ import annotations

import configparser
import json
import os
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
ART_ROOT = REPO_ROOT / "ComfyUI-Art"


def _require_art_file(rel: str) -> Path:
    path = ART_ROOT / rel
    if not path.is_file():
        pytest.skip(f"{rel} not present (bare clone)")
    return path


def test_comfy_ui_settings_keep_classic_nodes_and_reconnect_toast() -> None:
    path = _require_art_file("user/default/comfy.settings.json")
    settings = json.loads(path.read_text(encoding="utf-8"))
    assert settings.get("Comfy.VueNodes.Enabled") is False
    assert settings.get("Comfy.Toast.DisableReconnectingToast") is False


def test_comfy_manager_is_offline_to_avoid_startup_stall() -> None:
    path = _require_art_file("user/__manager/config.ini")
    cfg = configparser.ConfigParser()
    cfg.read(path, encoding="utf-8")
    assert cfg.get("default", "network_mode") == "offline"


def test_prompt_manager_does_not_recursively_watch_studioshoot() -> None:
    path = _require_art_file("user/__promptmanager/config.json")
    cfg = json.loads(path.read_text(encoding="utf-8"))
    assert cfg["gallery"]["monitoring"]["enabled"] is False


def test_lora_manager_uses_single_library_without_overlapping_roots() -> None:
    path = _require_art_file("custom_nodes/ComfyUI-Lora-Manager/settings.json")
    cfg = json.loads(path.read_text(encoding="utf-8"))
    libs = cfg.get("libraries") or {}
    assert len(libs) == 1, f"expected 1 consolidated library, found {sorted(libs)}"
    assert cfg.get("active_library") in libs
    seen: dict[str, str] = {}
    for name, body in libs.items():
        for root in (body.get("folder_paths") or {}).get("loras", []):
            norm = os.path.normcase(os.path.normpath(root))
            assert norm not in seen or seen[norm] == name
            seen[norm] = name
