from __future__ import annotations

from comfyui_harness import comfy_runtime as cr


def test_art_launch_argv_matches_bat_contract():
    argv = cr.art_launch_argv()
    assert "--listen" in argv
    assert "127.0.0.1" in argv
    assert "--port" in argv
    assert "8188" in argv
    assert "--output-directory" in argv
    output_dir = argv[argv.index("--output-directory") + 1]
    assert output_dir.replace("/", "\\").endswith(r"media\.01_StudioShoot")
    assert ".20_Matrix_Seeds" not in output_dir
    assert "--disable-all-custom-nodes" in argv
    assert "--whitelist-custom-nodes" in argv
    assert "ComfyUI-GGUF" in argv
    assert "ComfyUI-Pixaroma" in argv
    assert "ComfyUI-KJNodes" in argv
    assert "StudioShoot" in argv
    assert argv.index("ComfyUI-GGUF") < argv.index("ComfyUI-Pixaroma") < argv.index("ComfyUI-KJNodes") < argv.index("StudioShoot")
    assert "rgthree-comfy" in argv
    assert "comfyui-reactor-node" in argv
    assert "ComfyUI-FaceLock" in argv
    assert "SesquiLSR" in argv
    assert "ComfyUI-Qwen-TTS" not in argv
    assert "ComfyUI-PixaromaAudioShims" not in argv
    assert "ComfyUI-LatentSyncWrapper" not in argv
    assert "ComfyUI-DeepExtract" not in argv
    assert "--auto-launch" not in argv  # hub spawn skips browser steal


def test_probe_down_url():
    status = cr.probe("http://127.0.0.1:9", timeout=0.3)
    assert status["ready"] is False
    assert "url" in status


def test_ensure_no_spawn_when_down():
    status = cr.ensure_running(base_url="http://127.0.0.1:9", spawn=False, timeout_seconds=1)
    assert status["ready"] is False
    assert status["spawned"] is False
