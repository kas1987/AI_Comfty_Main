from __future__ import annotations

from dataclasses import replace
import importlib.util
from pathlib import Path
from urllib.error import URLError

from scripts.comfyui.profiles import (
    ART,
    AUDIO,
    PROFILES,
    ART_ROOT,
    ART_PYTHON,
    MEDIA_ROOT,
    STUDIO_ROOT,
    STUDIO,
    assess_readiness,
    build_argv,
    build_environment,
    missing_installed_packs,
    probe_profile,
)


def test_all_live_profiles_have_distinct_ports_and_outputs() -> None:
    assert set(PROFILES) == {"art", "audio", "studio"}
    assert len({profile.port for profile in PROFILES.values()}) == 3
    assert len({profile.output_directory for profile in PROFILES.values()}) == 3


def test_launch_plan_uses_profile_data() -> None:
    art_args = build_argv(ART)
    audio_args = build_argv(AUDIO)
    studio_args = build_argv(STUDIO)
    python = str(ART_PYTHON)
    main = str(ART_ROOT / 'main.py')
    common = [python, main, "--listen", "127.0.0.1"]
    art_common = [
        "--output-directory", str(MEDIA_ROOT / ".01_StudioShoot"),
        "--disable-all-custom-nodes", "--whitelist-custom-nodes", *ART.whitelist,
    ]
    assert art_args == common + ["--port", "8188", "--auto-launch"] + art_common
    assert audio_args == common + [
        "--port",
        "8187",
        "--auto-launch",
        "--output-directory",
        str(MEDIA_ROOT / ".02_Audio"),
        "--disable-all-custom-nodes",
        "--whitelist-custom-nodes",
        *AUDIO.whitelist,
    ]
    assert studio_args == common + [
        "--port",
        "8190",
        "--user-directory",
        str(STUDIO_ROOT / "runtime" / "user"),
        "--output-directory",
        str(MEDIA_ROOT / ".02_StudioOutbox"),
        "--disable-all-custom-nodes",
        "--whitelist-custom-nodes",
        *STUDIO.whitelist,
    ]


def test_launch_plan_all_custom_nodes_omits_whitelist() -> None:
    args = build_argv(ART, all_custom_nodes=True)
    assert "--disable-all-custom-nodes" not in args
    assert "--whitelist-custom-nodes" not in args
    assert "--port" in args and "8188" in args


def test_launch_plan_opt_in_enable_manager() -> None:
    assert "--enable-manager" not in build_argv(ART)
    assert "--enable-manager" not in build_argv(AUDIO)
    assert "--enable-manager" in build_argv(ART, enable_manager=True)


def test_launch_plan_headless_omits_auto_launch() -> None:
    args = build_argv(ART, headless=True)
    assert "--auto-launch" not in args
    assert "--port" in args and "8188" in args
    assert "--whitelist-custom-nodes" in args


def test_studio_environment_is_profile_scoped() -> None:
    base = {"PATH": "unchanged"}
    env = build_environment(base, STUDIO)

    assert env["PATH"] == "unchanged"
    assert env["LORA_MANAGER_UI_MODE"] == "dev"
    assert build_environment(base, ART).get("LORA_MANAGER_UI_MODE") is None


def test_build_environment_sets_narrowed_tailnet_suffix_and_respects_override() -> None:
    env = build_environment({})
    assert env["COMFYUI_TRUST_TAILNET_SUFFIX"] == ".tail88a74b.ts.net"
    assert env["COMFYUI_TRUST_TAILNET_HOSTS"] == "kspc.tail88a74b.ts.net"

    override = build_environment(
        {
            "COMFYUI_TRUST_TAILNET_SUFFIX": ".custom.ts.net",
            "COMFYUI_TRUST_TAILNET_HOSTS": "desktop.custom.ts.net",
        }
    )
    assert override["COMFYUI_TRUST_TAILNET_SUFFIX"] == ".custom.ts.net"
    assert override["COMFYUI_TRUST_TAILNET_HOSTS"] == "desktop.custom.ts.net"


def test_art_expected_node_modules_cover_whitelist_python_packs() -> None:
    required = {
        "custom_nodes.websocket_image_save",
        "custom_nodes.ComfyUI-GGUF",
        "custom_nodes.ComfyUI-Pixaroma",
        "custom_nodes.ComfyUI_PromptManager",
        "custom_nodes.ComfyUI_essentials",
        "custom_nodes.ComfyUI-Impact-Pack",
        "custom_nodes.ComfyUI-Impact-Subpack",
        "custom_nodes.ComfyUI_UltimateSDUpscale",
        "custom_nodes.comfyui-reactor-node",
        "custom_nodes.Atlas",
        "custom_nodes.SesquiLSR",
        "custom_nodes.Chromatic_Nodes",
        "custom_nodes.Chromatic_Photo_Studio",
        "custom_nodes.RedNight_Studio",
        "custom_nodes.QuietRig-RLY",
        "custom_nodes.comfyui-krea2edit",
        "custom_nodes.comfyui-krea2-controlnet",
        "custom_nodes.ComfyUI-LivePortraitKJ",
        "custom_nodes.moss_image_charref",
        "custom_nodes.comfyui_controlnet_aux",
    }
    assert required <= set(ART.expected_node_modules)
    assert "custom_nodes.comfyui-image-browser" not in ART.expected_node_modules


def test_missing_installed_whitelist_entries_are_reported(tmp_path: Path) -> None:
    custom_nodes = tmp_path / "custom_nodes"
    (custom_nodes / "present-pack").mkdir(parents=True)
    (custom_nodes / "present-node.py").touch()
    profile = replace(ART, whitelist=("present-pack", "present-node.py", "missing-pack"))

    assert missing_installed_packs(profile, custom_nodes) == ("missing-pack",)


def test_readiness_names_missing_nodes_and_frontend_extensions() -> None:
    profile = replace(
        ART,
        expected_nodes=("FaceLockHold",),
        expected_node_modules=(),
        expected_extensions=("Atlas",),
        withheld_packs=(),
    )
    report = assess_readiness(
        profile,
        system_stats={"system": {"comfyui_version": "test"}},
        queue={"queue_running": [], "queue_pending": []},
        object_info={},
        extensions=[],
    )

    assert not report.ready
    assert any("FaceLockHold" in issue for issue in report.issues)
    assert any("Atlas" in issue for issue in report.issues)


def test_readiness_detects_missing_module_even_when_node_id_exists() -> None:
    profile = replace(
        ART,
        expected_nodes=("FaceLockHold",),
        expected_node_modules=("custom_nodes.Atlas",),
        expected_extensions=(),
        withheld_packs=(),
    )
    report = assess_readiness(
        profile,
        system_stats={"system": {"comfyui_version": "test"}},
        queue={"queue_running": [], "queue_pending": []},
        object_info={"FaceLockHold": {"python_module": "custom_nodes.other"}},
        extensions=[],
    )

    assert not report.ready
    assert any("custom_nodes.Atlas" in issue for issue in report.issues)


def test_readiness_requires_valid_health_payloads() -> None:
    profile = replace(
        ART,
        expected_nodes=(),
        expected_node_modules=(),
        expected_extensions=(),
        withheld_packs=(),
    )
    report = assess_readiness(
        profile,
        system_stats={"unexpected": True},
        queue={"queue_running": []},
        object_info={},
        extensions=[],
    )

    assert not report.ready
    assert any("system object" in issue for issue in report.issues)
    assert any("queue_pending" in issue for issue in report.issues)


def test_nonempty_queue_does_not_mean_profile_is_unready() -> None:
    profile = replace(
        ART,
        expected_nodes=(),
        expected_node_modules=(),
        expected_extensions=(),
        withheld_packs=(),
    )
    report = assess_readiness(
        profile,
        system_stats={"system": {"comfyui_version": "test"}},
        queue={"queue_running": ["active-job"], "queue_pending": ["queued-job"]},
        object_info={},
        extensions=[],
    )

    assert report.ready
    assert report.queue_running == 1
    assert report.queue_pending == 1


def test_art_reports_chromatic_guard_as_withheld() -> None:
    report = assess_readiness(
        ART,
        system_stats={"system": {"comfyui_version": "test"}},
        queue={"queue_running": [], "queue_pending": []},
        object_info={name: {} for name in ART.expected_nodes},
        extensions=[f"/extensions/{name}/index.js" for name in ART.expected_extensions],
    )

    assert "chromatic_guard" not in ART.whitelist
    assert report.warnings == tuple(f"withheld by policy: {pack}" for pack in ART.withheld_packs)
    assert "withheld by policy: chromatic_guard" in report.warnings


def test_optional_pack_absence_warns_without_failing_readiness() -> None:
    profile = replace(
        ART,
        expected_nodes=(),
        expected_node_modules=(),
        expected_extensions=(),
        withheld_packs=(),
    )
    report = assess_readiness(
        profile,
        system_stats={"system": {"comfyui_version": "test"}},
        queue={"queue_running": [], "queue_pending": []},
        object_info={},
        extensions=[],
        optional_missing_packs=("lora-manager-ui-dev",),
    )

    assert report.ready
    assert report.warnings == ("optional pack unavailable: lora-manager-ui-dev",)


def test_probe_keeps_required_pack_failure_and_optional_pack_warning(monkeypatch) -> None:
    profile = replace(
        ART,
        whitelist=("required-pack", "optional-pack"),
        expected_nodes=("NeededNode",),
        expected_node_modules=("custom_nodes.required-pack",),
        expected_extensions=("NeededFrontend",),
        withheld_packs=(),
        optional_packs=("optional-pack",),
    )
    payloads = {
        "/system_stats": {"system": {"comfyui_version": "test"}},
        "/queue": {"queue_running": [], "queue_pending": []},
        "/object_info": {
            "NeededNode": {"python_module": "custom_nodes.required-pack"}
        },
        "/extensions": ["/extensions/NeededFrontend/index.js"],
    }
    calls: list[str] = []

    def fixture_get(url: str, timeout: float):
        calls.append(url)
        return payloads[url.removeprefix(profile.url)]

    monkeypatch.setattr("scripts.comfyui.profiles._get_json", fixture_get)
    monkeypatch.setattr(
        "scripts.comfyui.profiles.missing_installed_packs",
        lambda selected: ("required-pack", "optional-pack"),
    )
    report = probe_profile(profile)

    assert calls == [
        f"{profile.url}/system_stats",
        f"{profile.url}/queue",
        f"{profile.url}/object_info",
        f"{profile.url}/extensions",
    ]
    assert not any("prompt" in url for url in calls)
    assert not report.ready
    assert any("required-pack" in issue for issue in report.issues)
    assert report.warnings == ("optional pack unavailable: optional-pack",)


def test_probe_reports_complete_profile_without_mutating_server(monkeypatch) -> None:
    profile = replace(
        ART,
        whitelist=("required-pack",),
        expected_nodes=("NeededNode",),
        expected_node_modules=("custom_nodes.required-pack",),
        expected_extensions=("NeededFrontend",),
        withheld_packs=(),
    )
    payloads = {
        "/system_stats": {"system": {"comfyui_version": "test"}},
        "/queue": {"queue_running": [], "queue_pending": []},
        "/object_info": {"NeededNode": {"python_module": "custom_nodes.required-pack"}},
        "/extensions": ["/extensions/NeededFrontend/index.js"],
    }
    calls: list[str] = []

    def fixture_get(url: str, timeout: float):
        calls.append(url)
        return payloads[url.removeprefix(profile.url)]

    monkeypatch.setattr("scripts.comfyui.profiles._get_json", fixture_get)
    monkeypatch.setattr("scripts.comfyui.profiles.missing_installed_packs", lambda selected: ())
    report = probe_profile(profile)

    assert report.ready
    assert report.comfyui_version == "test"
    assert report.queue_running == report.queue_pending == 0
    assert calls == [
        f"{profile.url}/system_stats",
        f"{profile.url}/queue",
        f"{profile.url}/object_info",
        f"{profile.url}/extensions",
    ]
    assert not any("prompt" in url for url in calls)


def test_probe_stops_when_health_endpoint_is_unreachable(monkeypatch) -> None:
    calls: list[str] = []

    def unavailable(url: str, timeout: float):
        calls.append(url)
        raise URLError("offline")

    monkeypatch.setattr("scripts.comfyui.profiles._get_json", unavailable)
    report = probe_profile(ART, timeout=0.01)

    assert not report.ready
    assert calls == [f"{ART.url}/system_stats"]


