"""Hermetic tests for ComfyUI-Art's tailnet CSRF origin middleware.

Extracts ``is_loopback`` and ``create_origin_only_middleware`` from
``ComfyUI-Art/server.py`` via AST so tests run without importing torch or
starting ComfyUI. Skips cleanly in bare clones where ``ComfyUI-Art/`` is absent.
"""

from __future__ import annotations

import ast
import asyncio
import ipaddress
import logging
import os
from pathlib import Path
import socket
import urllib.parse

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
SERVER_PY = REPO_ROOT / "ComfyUI-Art" / "server.py"


class _FakeResponse:
    def __init__(self, status: int = 200) -> None:
        self.status = status
        self.headers: dict[str, str] = {}


class _FakeWeb:
    Response = _FakeResponse

    @staticmethod
    def middleware(fn):
        return fn


class _FakeRequest:
    def __init__(self, headers: dict[str, str], method: str = "GET") -> None:
        self.headers = headers
        self.method = method


def _load_origin_middleware():
    if not SERVER_PY.is_file():
        pytest.skip("ComfyUI-Art/server.py not present (bare clone)")
    source = SERVER_PY.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(SERVER_PY))
    wanted = {
        "is_loopback",
        "_normalize_origin_host",
        "trusted_tailnet_origin_hosts",
        "create_origin_only_middleware",
    }
    nodes = [
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name in wanted
    ]
    assert {n.name for n in nodes} == wanted, "expected CSRF functions missing from server.py"
    module = ast.Module(body=nodes, type_ignores=[])
    ns = {
        "os": os,
        "ipaddress": ipaddress,
        "logging": logging,
        "socket": socket,
        "urllib": urllib,
        "web": _FakeWeb,
    }
    exec(compile(module, str(SERVER_PY), "exec"), ns)
    return ns["create_origin_only_middleware"]()


def _call(middleware, headers: dict[str, str], method: str = "GET") -> int:
    async def ok_handler(_req):
        return _FakeResponse(200)

    req = _FakeRequest(headers, method=method)
    resp = asyncio.run(middleware(req, ok_handler))
    return resp.status


@pytest.mark.parametrize(
    ("suffix", "host", "origin", "expected"),
    [
        (".tail88a74b.ts.net", "127.0.0.1:8188", "http://127.0.0.1:8188", 200),
        (".tail88a74b.ts.net", "127.0.0.1:8188", "https://kspc.tail88a74b.ts.net", 200),
        (".tail88a74b.ts.net", "127.0.0.1:8188", "https://kspc.tail88a74b.ts.net:443", 200),
        (".tail88a74b.ts.net", "127.0.0.1:8188", "https://KSPC.TAIL88A74B.TS.NET", 200),
        (".tail88a74b.ts.net", "127.0.0.1:8188", "https://ks-lap.tail88a74b.ts.net", 403),
        (".tail88a74b.ts.net", "127.0.0.1:8188", "https://evil.ts.net", 403),
        ("tail88a74b.ts.net", "127.0.0.1:8188", "https://eviltail88a74b.ts.net", 403),
        ("", "127.0.0.1:8188", "https://kspc.tail88a74b.ts.net", 403),
        (".tail88a74b.ts.net", "127.0.0.1:8188", "https://example.com", 403),
    ],
)
def test_tailnet_origin_csrf_matrix(
    monkeypatch: pytest.MonkeyPatch,
    suffix: str,
    host: str,
    origin: str,
    expected: int,
) -> None:
    monkeypatch.delenv("COMFYUI_TRUST_TAILNET_HOSTS", raising=False)
    if suffix:
        monkeypatch.setenv("COMFYUI_TRUST_TAILNET_SUFFIX", suffix)
    else:
        monkeypatch.delenv("COMFYUI_TRUST_TAILNET_SUFFIX", raising=False)
    middleware = _load_origin_middleware()
    assert _call(middleware, {"Host": host, "Origin": origin}) == expected


def test_tailnet_origin_csrf_exact_hosts_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("COMFYUI_TRUST_TAILNET_HOSTS", "kspc.tail88a74b.ts.net")
    monkeypatch.setenv("COMFYUI_TRUST_TAILNET_SUFFIX", ".tail88a74b.ts.net")
    middleware = _load_origin_middleware()
    assert _call(middleware, {"Host": "127.0.0.1:8188", "Origin": "https://kspc.tail88a74b.ts.net"}) == 200
    assert _call(middleware, {"Host": "127.0.0.1:8188", "Origin": "https://ks-lap.tail88a74b.ts.net"}) == 403
    assert _call(middleware, {"Host": "127.0.0.1:8188", "Origin": "https://evil.ts.net"}) == 403


def test_cross_site_sec_fetch_site_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("COMFYUI_TRUST_TAILNET_HOSTS", raising=False)
    monkeypatch.setenv("COMFYUI_TRUST_TAILNET_SUFFIX", ".tail88a74b.ts.net")
    middleware = _load_origin_middleware()
    assert _call(middleware, {"Sec-Fetch-Site": "cross-site"}) == 403
