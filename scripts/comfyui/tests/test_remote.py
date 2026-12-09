import json
import subprocess

import pytest

from scripts.comfyui.remote import (
    TailscaleError,
    TailscaleNotRunningError,
    TailscalePublishResult,
    main,
    publish_tailscale,
)


def _completed(cmd, *, returncode=0, stdout="", stderr=""):
    return subprocess.CompletedProcess(cmd, returncode, stdout=stdout, stderr=stderr)


def test_publish_tailscale_happy_path_without_atlas():
    calls = []

    def fake_runner(cmd):
        calls.append(cmd)
        if cmd[1:3] == ["status", "--json"]:
            payload = {"BackendState": "Running", "Self": {"DNSName": "desktop.tailnet.ts.net."}}
            return _completed(cmd, stdout=json.dumps(payload))
        return _completed(cmd)

    result = publish_tailscale(8188, runner=fake_runner)
    assert isinstance(result, TailscalePublishResult)
    assert result.dns_name == "desktop.tailnet.ts.net"
    assert result.backend_state == "Running"
    assert result.comfy_url == "https://desktop.tailnet.ts.net/"
    assert result.atlas_url is None
    assert len(calls) == 2
    assert calls[0][1:] == ["status", "--json"]
    assert calls[1][1:] == ["serve", "--bg", "--yes", "http://127.0.0.1:8188"]


def test_publish_tailscale_happy_path_with_atlas():
    calls = []

    def fake_runner(cmd):
        calls.append(cmd)
        if cmd[1:3] == ["status", "--json"]:
            payload = {"BackendState": "Running", "Self": {"DNSName": "desktop.tailnet.ts.net."}}
            return _completed(cmd, stdout=json.dumps(payload))
        return _completed(cmd)

    result = publish_tailscale(8188, atlas_port=8000, runner=fake_runner)
    assert result.comfy_url == "https://desktop.tailnet.ts.net/"
    assert result.atlas_url == "http://desktop.tailnet.ts.net:8000/"
    assert len(calls) == 3
    assert calls[1][1:] == ["serve", "--bg", "--yes", "http://127.0.0.1:8188"]
    assert calls[2][1:] == ["serve", "--bg", "--yes", "--tcp", "8000", "tcp://127.0.0.1:8000"]


def test_publish_tailscale_stopped_raises_not_running():
    calls = []

    def fake_runner(cmd):
        calls.append(cmd)
        payload = {"BackendState": "Stopped", "Self": {"DNSName": "desktop.tailnet.ts.net."}}
        return _completed(cmd, stdout=json.dumps(payload))

    with pytest.raises(TailscaleNotRunningError, match="Stopped"):
        publish_tailscale(8188, runner=fake_runner)
    assert len(calls) == 1


def test_publish_tailscale_missing_dns_name_raises():
    calls = []

    def fake_runner(cmd):
        calls.append(cmd)
        payload = {"BackendState": "Running", "Self": {"DNSName": ""}}
        return _completed(cmd, stdout=json.dumps(payload))

    with pytest.raises(TailscaleError, match="DNSName"):
        publish_tailscale(8188, runner=fake_runner)
    assert len(calls) == 1


def test_remote_cli_outputs_json_and_handles_not_running(monkeypatch, capsys):
    expected = TailscalePublishResult(
        port=8188,
        atlas_port=8000,
        dns_name="desktop.tailnet.ts.net",
        backend_state="Running",
        comfy_url="https://desktop.tailnet.ts.net/",
        atlas_url="http://desktop.tailnet.ts.net:8000/",
    )
    monkeypatch.setattr("scripts.comfyui.remote.publish_tailscale", lambda port, atlas_port=None: expected)
    code = main(["--port", "8188", "--atlas-port", "8000"])
    assert code == 0
    out = json.loads(capsys.readouterr().out)
    assert out["comfy_url"] == "https://desktop.tailnet.ts.net/"
    assert out["atlas_url"] == "http://desktop.tailnet.ts.net:8000/"

    def raise_not_running(port, atlas_port=None):
        raise TailscaleNotRunningError("Tailscale is not running (BackendState=NeedsLogin).")

    monkeypatch.setattr("scripts.comfyui.remote.publish_tailscale", raise_not_running)
    code = main(["--port", "8188"])
    assert code == 2
