"""Single source for the live ComfyUI runtime profiles.

Profile readiness is observational: it checks the selected profile's required
node types and frontend extensions without queueing work or loading weights.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
DRIVE_ROOT = Path(ROOT.anchor)
ART_ROOT = ROOT / "ComfyUI-Art"
ART_PYTHON = ART_ROOT / ".venv" / "Scripts" / "python.exe"
MEDIA_ROOT = DRIVE_ROOT / ".121_Studio_Media"
STUDIO_ROOT = DRIVE_ROOT / ".122_Studio_Lib"


@dataclass(frozen=True)
class RuntimeProfile:
    """Launch facts and readiness expectations for one ComfyUI profile."""

    name: str
    port: int
    output_directory: Path
    whitelist: tuple[str, ...]
    expected_nodes: tuple[str, ...]
    expected_node_modules: tuple[str, ...]
    expected_extensions: tuple[str, ...]
    user_directory: Path | None = None
    environment: tuple[tuple[str, str], ...] = ()
    enable_manager: bool = False
    auto_launch: bool = True
    withheld_packs: tuple[str, ...] = ()
    optional_packs: tuple[str, ...] = ()

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}"


ART = RuntimeProfile(
    name="art",
    port=8188,
    output_directory=MEDIA_ROOT / ".01_StudioShoot",
    whitelist=(
        "websocket_image_save.py",
        "ComfyUI-GGUF",
        "ComfyUI-Pixaroma",
        "ComfyUI_PromptManager",
        "comfyui-image-browser",
        "ComfyUI_essentials",
        "ComfyUI-Impact-Pack",
        "ComfyUI-Impact-Subpack",
        "ComfyUI_UltimateSDUpscale",
        "comfyui-reactor-node",
        "Atlas",
        "SesquiLSR",
        "Chromatic_Nodes",
        "Chromatic_Photo_Studio",
        "RedNight_Studio",
        "QuietRig-RLY",
        "comfyui-krea2edit",
        "comfyui-krea2-controlnet",
        "ComfyUI-LivePortraitKJ",
        "moss_image_charref",
        "comfyui_controlnet_aux",
    ),
    expected_nodes=(
        "UnetLoaderGGUF",
        "FaceLockHold",
        "BustLockScore",
        "CumPlate",
        "ComprehensiveBiometricAuditorNode",
        "IdentityCoherenceScorerNode",
        "FaceDetailer",
        "UltimateSDUpscale",
        "ReActorFaceSwap",
        "SesquiLatentUpscale",
        "Chromatic_PromptSlot",
        "PerfectLabStudio",
        "RedNightStudio",
        "MossCharRefLayout",
        "DWPreprocessor",
        "DepthAnythingV2Preprocessor",
    ),
    expected_node_modules=(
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
    ),
    expected_extensions=(
        "Atlas",
        "Chromatic_Nodes",
        "Chromatic_Photo_Studio",
        "ComfyUI_PromptManager",
        "comfyui-image-browser",
        "RedNight_Studio",
    ),
    enable_manager=False,
    # Installed under ComfyUI-Art/custom_nodes but not sanctioned for Art launch.
    # 2026-12-23 scan of 86 workflow JSONs (84 UI graphs): none of these packs'
    # node classes appear. cnr_id/node_versions leftovers are not runtime use.
    withheld_packs=(
        "chromatic_guard",
        "cg-use-everywhere",  # unused: 0/84 UI graphs use Use Everywhere nodes
        "comfyui-easy-use",  # unused: 0/84 UI graphs use easy* nodes
        "comfyui-gguf-loader",  # redundant with sanctioned ComfyUI-GGUF; leftover cnr_id on core UNETLoader only
        "comfyui-kjnodes",  # unused: 0/84 UI graphs; LivePortraitKJ is a separate allowlisted pack
        "comfyui-starnodes-modelconverter",  # unused converter/lab pack; not a production Art dependency
        "lds_krea_sampler",  # LoRA Dataset Studio helper; 0 Art workflow graphs reference LDSKrea2PresetSampler
        "rgthree-comfy",  # unused: 0 rgthree node types; slider graphs only retain node_versions metadata
    ),
)

AUDIO = RuntimeProfile(
    name="audio",
    port=8187,
    output_directory=MEDIA_ROOT / ".02_Audio",
    whitelist=(
        "ComfyUI-Pixaroma",
        "ComfyUI-Qwen-TTS",
        "ComfyUI-PixaromaAudioShims",
        "ComfyUI-LatentSyncWrapper",
        "ComfyUI-DeepExtract",
    ),
    expected_nodes=(
        "PixaromaAudioStudio",
        "FB_Qwen3TTSVoiceClone",
        "LatentSyncNode",
        "VideoLengthAdjuster",
    ),
    expected_node_modules=(
        "custom_nodes.ComfyUI-Pixaroma",
        "custom_nodes.ComfyUI-Qwen-TTS",
        "custom_nodes.ComfyUI-PixaromaAudioShims",
        "custom_nodes.ComfyUI-LatentSyncWrapper",
        "custom_nodes.ComfyUI-DeepExtract",
    ),
    expected_extensions=("ComfyUI-Pixaroma",),
    enable_manager=False,
)

STUDIO = RuntimeProfile(
    name="studio",
    port=8190,
    output_directory=MEDIA_ROOT / ".02_StudioOutbox",
    whitelist=(
        "StudioShoot",
        "ComfyUI-GGUF",
        "ComfyUI-Lora-Manager",
        "lora-manager-ui-dev",
    ),
    expected_nodes=("StudioShoot", "UnetLoaderGGUF"),
    expected_node_modules=("custom_nodes.StudioShoot", "custom_nodes.ComfyUI-GGUF"),
    expected_extensions=("ComfyUI-Lora-Manager",),
    user_directory=STUDIO_ROOT / "runtime" / "user",
    environment=(("LORA_MANAGER_UI_MODE", "dev"),),
    auto_launch=False,
)

PROFILES = {profile.name: profile for profile in (ART, AUDIO, STUDIO)}


@dataclass(frozen=True)
class ReadinessReport:
    profile: str
    ready: bool
    issues: tuple[str, ...]
    warnings: tuple[str, ...]
    comfyui_version: str | None = None
    queue_running: int | None = None
    queue_pending: int | None = None


def get_profile(name: str) -> RuntimeProfile:
    """Return a named live profile, with a useful error for retired/unknown names."""
    try:
        return PROFILES[name]
    except KeyError as exc:
        choices = ", ".join(sorted(PROFILES))
        raise ValueError(f"unknown ComfyUI profile {name!r}; choose from: {choices}") from exc


def build_argv(
    profile: RuntimeProfile,
    *,
    all_custom_nodes: bool = False,
    headless: bool = False,
    enable_manager: bool = False,
) -> list[str]:
    """Build the main.py command used by windowed or headless launchers."""
    args = [
        str(ART_PYTHON),
        str(ART_ROOT / "main.py"),
        "--listen",
        "127.0.0.1",
        "--port",
        str(profile.port),
    ]
    if profile.user_directory is not None:
        args.extend(("--user-directory", str(profile.user_directory)))
    if profile.auto_launch and not headless:
        args.append("--auto-launch")
    if profile.enable_manager or enable_manager:
        args.append("--enable-manager")
    args.extend(("--output-directory", str(profile.output_directory)))
    if not all_custom_nodes:
        args.append("--disable-all-custom-nodes")
        args.append("--whitelist-custom-nodes")
        args.extend(profile.whitelist)
    return args


def build_environment(base: dict[str, str] | None = None, profile: RuntimeProfile | None = None) -> dict[str, str]:
    """Build the deterministic environment needed by a profile launch."""
    env = dict(base or {})
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    # Tailscale Serve may present loopback Host while the browser Origin is the tailnet DNS name.
    # Trust the desktop Self DNS only; suffix remains for older launch env compatibility.
    env.setdefault("COMFYUI_TRUST_TAILNET_SUFFIX", ".tail88a74b.ts.net")
    env.setdefault("COMFYUI_TRUST_TAILNET_HOSTS", "kspc.tail88a74b.ts.net")
    if profile is not None:
        env.update(dict(profile.environment))
    return env


def _is_pack_installed(custom_nodes: Path, pack: str) -> bool:
    path = custom_nodes / pack
    return path.is_dir() if not pack.endswith(".py") else path.is_file()


def missing_installed_packs(
    profile: RuntimeProfile, custom_nodes: Path | None = None
) -> tuple[str, ...]:
    """Report whitelisted pack names that do not match an installed top-level entry."""
    root = custom_nodes or (ART_ROOT / "custom_nodes")
    return tuple(pack for pack in profile.whitelist if not _is_pack_installed(root, pack))


def _count_queue(queue: dict[str, Any], key: str) -> int | None:
    value = queue.get(key)
    return len(value) if isinstance(value, list) else None


def assess_readiness(
    profile: RuntimeProfile,
    *,
    system_stats: Any,
    queue: Any,
    object_info: Any,
    extensions: Any,
    installed_packs: tuple[str, ...] = (),
    optional_missing_packs: tuple[str, ...] = (),
) -> ReadinessReport:
    """Compare read-only ComfyUI evidence with one profile's declared expectations."""
    issues: list[str] = []
    warnings = [f"withheld by policy: {pack}" for pack in profile.withheld_packs]
    warnings.extend(f"optional pack unavailable: {pack}" for pack in optional_missing_packs)
    version: str | None = None
    running: int | None = None
    pending: int | None = None

    if not isinstance(system_stats, dict):
        issues.append("/system_stats did not return a JSON object")
    else:
        system = system_stats.get("system")
        if not isinstance(system, dict):
            issues.append("/system_stats omitted the system object")
        else:
            value = system.get("comfyui_version")
            version = value if isinstance(value, str) else None

    if not isinstance(queue, dict):
        issues.append("/queue did not return a JSON object")
    else:
        running = _count_queue(queue, "queue_running")
        pending = _count_queue(queue, "queue_pending")
        if running is None or pending is None:
            issues.append("/queue omitted queue_running or queue_pending lists")

    if not isinstance(object_info, dict):
        issues.append("/object_info did not return a JSON object")
    else:
        missing_nodes = sorted(set(profile.expected_nodes) - object_info.keys())
        if missing_nodes:
            issues.append("missing required node types: " + ", ".join(missing_nodes))
        loaded_modules = {
            node.get("python_module")
            for node in object_info.values()
            if isinstance(node, dict) and isinstance(node.get("python_module"), str)
        }
        missing_modules = sorted(set(profile.expected_node_modules) - loaded_modules)
        if missing_modules:
            issues.append("missing required node packs: " + ", ".join(missing_modules))

    if not isinstance(extensions, list) or not all(isinstance(item, str) for item in extensions):
        issues.append("/extensions did not return a list of paths")
    else:
        available = set(extensions)
        missing_extensions = [
            name
            for name in profile.expected_extensions
            if not any(path.startswith(f"/extensions/{name}/") for path in available)
        ]
        if missing_extensions:
            issues.append("missing required frontend extensions: " + ", ".join(missing_extensions))

    if installed_packs:
        issues.append("missing required installed packs: " + ", ".join(installed_packs))

    return ReadinessReport(
        profile=profile.name,
        ready=not issues,
        issues=tuple(issues),
        warnings=tuple(warnings),
        comfyui_version=version,
        queue_running=running,
        queue_pending=pending,
    )


def _get_json(url: str, timeout: float) -> Any:
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        if response.status != 200:
            raise urllib.error.HTTPError(url, response.status, "not ready", response.headers, None)
        return json.loads(response.read().decode("utf-8"))


def probe_profile(profile: RuntimeProfile, *, timeout: float = 10.0) -> ReadinessReport:
    """Read health, queue, node, and frontend evidence from a running profile."""
    warnings = tuple(f"withheld by policy: {pack}" for pack in profile.withheld_packs)
    try:
        system_stats = _get_json(f"{profile.url}/system_stats", timeout)
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        return ReadinessReport(
            profile=profile.name,
            ready=False,
            issues=(f"/system_stats unavailable: {getattr(exc, 'reason', exc)}",),
            warnings=warnings,
        )

    responses: dict[str, Any] = {"system_stats": system_stats}
    errors: list[str] = []
    for name in ("queue", "object_info", "extensions"):
        try:
            responses[name] = _get_json(f"{profile.url}/{name}", timeout)
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            errors.append(f"/{name} unavailable: {getattr(exc, 'reason', exc)}")
    missing_packs = missing_installed_packs(profile)
    optional_missing = tuple(pack for pack in missing_packs if pack in profile.optional_packs)
    required_missing = tuple(pack for pack in missing_packs if pack not in profile.optional_packs)
    report = assess_readiness(
        profile,
        system_stats=system_stats,
        queue=responses.get("queue"),
        object_info=responses.get("object_info"),
        extensions=responses.get("extensions"),
        installed_packs=required_missing,
        optional_missing_packs=optional_missing,
    )
    if errors:
        return ReadinessReport(
            profile=report.profile,
            ready=False,
            issues=tuple(errors) + report.issues,
            warnings=report.warnings,
            comfyui_version=report.comfyui_version,
            queue_running=report.queue_running,
            queue_pending=report.queue_pending,
        )
    return report
