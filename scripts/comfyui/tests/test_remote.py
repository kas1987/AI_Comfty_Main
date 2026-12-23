import json
import subprocess

import pytest

from scripts.comfyui.remote import (
    RemoteProbeResult,
    TailscaleError,
    TailscaleNotRunningError,
    TailscalePublishResult,
    main,
    probe_remote_comfy,
    publish_tailscale,
    resolve_peer_comfy_url,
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


def test_resolve_peer_comfy_url_from_self():
    status = {
        "Self": {"HostName": "kspc", "DNSName": "kspc.tail88a74b.ts.net."},
        "Peer": {},
    }
    assert resolve_peer_comfy_url(status, "kspc") == "https://kspc.tail88a74b.ts.net/"


def test_resolve_peer_comfy_url_from_peer_map():
    status = {
        "Self": {"HostName": "ks-lap", "DNSName": "ks-lap.tail88a74b.ts.net."},
        "Peer": {
            "1": {"HostName": "kspc", "DNSName": "kspc.tail88a74b.ts.net."},
        },
    }
    assert resolve_peer_comfy_url(status, "KSPC") == "https://kspc.tail88a74b.ts.net/"


def test_probe_remote_comfy_http(monkeypatch):
    stats = {"system": {"comfyui_version": "0.46.2"}}

    def fake_fetch(url, *, timeout):
        assert "kspc.tail88a74b.ts.net" in url
        return stats

    def fail_if_called(*args, **kwargs):
        raise AssertionError("loopback CSRF probe must not run by default (laptop-safe)")

    monkeypatch.setattr("scripts.comfyui.remote._fetch_system_stats", fake_fetch)
    monkeypatch.setattr("scripts.comfyui.remote.probe_loopback_csrf_for_tailnet", fail_if_called)
    monkeypatch.setattr("scripts.comfyui.remote.asyncio.run", lambda coro: None)
    result = probe_remote_comfy("https://kspc.tail88a74b.ts.net/", check_websocket=False)
    assert isinstance(result, RemoteProbeResult)
    assert result.ok is True
    assert result.http_ok is True
    assert result.comfyui_version == "0.46.2"


def test_probe_remote_comfy_loopback_csrf_opt_in(monkeypatch):
    stats = {"system": {"comfyui_version": "0.46.2"}}
    monkeypatch.setattr("scripts.comfyui.remote._fetch_system_stats", lambda url, timeout: stats)
    monkeypatch.setattr("scripts.comfyui.remote.probe_loopback_csrf_for_tailnet", lambda host, timeout: False)

    result = probe_remote_comfy(
        "https://kspc.tail88a74b.ts.net/",
        check_websocket=False,
        check_loopback_csrf=True,
    )
    assert result.ok is False
    assert result.http_ok is False
    assert any("Loopback CSRF" in issue for issue in result.issues)


def test_probe_remote_comfy_loopback_csrf_passes_when_accepted(monkeypatch):
    stats = {"system": {"comfyui_version": "0.46.2"}}
    seen = []
    monkeypatch.setattr("scripts.comfyui.remote._fetch_system_stats", lambda url, timeout: stats)
    monkeypatch.setattr(
        "scripts.comfyui.remote.probe_loopback_csrf_for_tailnet",
        lambda host, timeout: (seen.append(host), True)[1],
    )

    result = probe_remote_comfy(
        "https://kspc.tail88a74b.ts.net/",
        check_websocket=False,
        check_loopback_csrf=True,
    )
    assert result.ok is True
    assert result.http_ok is True
    assert seen == ["kspc.tail88a74b.ts.net"]


def test_probe_loopback_csrf_responses(monkeypatch):
    import urllib.error
    from scripts.comfyui.remote import probe_loopback_csrf_for_tailnet

    class OkResp:
        status = 200
        def __enter__(self): return self
        def __exit__(self, *a): return False

    monkeypatch.setattr("urllib.request.urlopen", lambda req, timeout: OkResp())
    assert probe_loopback_csrf_for_tailnet("kspc.tail88a74b.ts.net") is True

    def raise_403(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", None, None)

    monkeypatch.setattr("urllib.request.urlopen", raise_403)
    assert probe_loopback_csrf_for_tailnet("kspc.tail88a74b.ts.net") is False

    def raise_500(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 500, "Internal Server Error", None, None)

    monkeypatch.setattr("urllib.request.urlopen", raise_500)
    assert probe_loopback_csrf_for_tailnet("kspc.tail88a74b.ts.net") is False

    def raise_404(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 404, "Not Found", None, None)

    monkeypatch.setattr("urllib.request.urlopen", raise_404)
    assert probe_loopback_csrf_for_tailnet("kspc.tail88a74b.ts.net") is False

    def raise_offline(req, timeout):
        raise urllib.error.URLError("refused")

    monkeypatch.setattr("urllib.request.urlopen", raise_offline)
    assert probe_loopback_csrf_for_tailnet("kspc.tail88a74b.ts.net") is False


def test_resolve_peer_edge_cases():
    status = {
        "Self": {"HostName": "ks-lap", "DNSName": "ks-lap.tail88a74b.ts.net."},
        "Peer": {"1": {"HostName": "kspc", "DNSName": ""}},
    }
    with pytest.raises(TailscaleError, match="no DNSName"):
        resolve_peer_comfy_url(status, "kspc")
    with pytest.raises(TailscaleError, match="not found"):
        resolve_peer_comfy_url(status, "nonexistent")
    assert resolve_peer_comfy_url(status, "ks-lap.tail88a74b.ts.net") == "https://ks-lap.tail88a74b.ts.net/"


def test_normalize_comfy_url_edge_cases():
    from scripts.comfyui.remote import _normalize_comfy_url

    assert _normalize_comfy_url("kspc.tail88a74b.ts.net") == "https://kspc.tail88a74b.ts.net/"
    assert _normalize_comfy_url("https://kspc.tail88a74b.ts.net/") == "https://kspc.tail88a74b.ts.net/"
    with pytest.raises(ValueError, match="empty"):
        _normalize_comfy_url("   ")


def test_remote_cli_check_url_passes_csrf_flag(monkeypatch, capsys):
    seen = {}

    def fake_probe(url, *, timeout, check_websocket, check_loopback_csrf):
        seen.update(url=url, ws=check_websocket, csrf=check_loopback_csrf)
        return RemoteProbeResult(url, True, True, None, "0.46.2", ())

    monkeypatch.setattr("scripts.comfyui.remote.probe_remote_comfy", fake_probe)
    assert main(["--check-url", "https://kspc.tail88a74b.ts.net/", "--no-websocket"]) == 0
    assert seen == {"url": "https://kspc.tail88a74b.ts.net/", "ws": False, "csrf": False}
    capsys.readouterr()

    assert main(["--check-url", "https://kspc.tail88a74b.ts.net/", "--check-loopback-csrf"]) == 0
    assert seen == {"url": "https://kspc.tail88a74b.ts.net/", "ws": True, "csrf": True}
    capsys.readouterr()


def test_remote_cli_resolve_peer(monkeypatch, capsys):
    status = {
        "Self": {"HostName": "kspc", "DNSName": "kspc.tail88a74b.ts.net."},
        "Peer": {},
    }
    monkeypatch.setattr("scripts.comfyui.remote.load_tailscale_status", lambda: status)
    assert main(["--resolve-peer", "kspc"]) == 0
    assert capsys.readouterr().out.strip() == "https://kspc.tail88a74b.ts.net/"

    assert main(["--resolve-peer", "missing-peer"]) == 1
    assert "not found" in capsys.readouterr().err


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
