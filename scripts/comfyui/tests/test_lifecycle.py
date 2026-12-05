from contextlib import nullcontext
from dataclasses import replace
from pathlib import Path
import json
import subprocess

import pytest
from scripts.comfyui import lifecycle as life
from scripts.comfyui import admission as admission_module
from scripts.comfyui.profiles import ART, ReadinessReport

READY = ReadinessReport('art', True, (), (), queue_running=0, queue_pending=0)
DOWN = ReadinessReport('art', False, ('/system_stats unavailable: offline',), ())
INCOMPLETE = ReadinessReport('art', False, ('missing required nodes',), ())

class FakeLease:
    def process_started(self): pass
    def process_settled(self): pass

@pytest.fixture
def fixtures(monkeypatch):
    monkeypatch.setattr(life, 'start_lock', lambda timeout: nullcontext())
    monkeypatch.setattr(life, 'check', lambda profile: DOWN)
    monkeypatch.setattr(life, 'port_available', lambda profile: True)
    monkeypatch.setattr(life, 'startup_lease', lambda: nullcontext(FakeLease()))
    monkeypatch.setattr(life, 'owns_spawned_listener', lambda profile, proc: True)
    class Process:
        pid = 42
        def poll(self): return None
    monkeypatch.setattr(life.subprocess, 'Popen', lambda *a, **k: Process())
    return monkeypatch

def test_ensure_existing_ready_never_starts(fixtures):
    fixtures.setattr(life, 'check', lambda profile: READY)
    fixtures.setattr(life, 'startup_lease', lambda: pytest.fail('admission for existing process'))
    code, result, proc = life.ensure(ART)
    assert code == 0 and result['detail'] == 'already running' and proc is None

def test_ensure_incomplete_or_unknown_port_never_starts(fixtures):
    fixtures.setattr(life, 'check', lambda profile: INCOMPLETE)
    fixtures.setattr(life, 'port_available', lambda profile: False)
    fixtures.setattr(life.subprocess, 'Popen', lambda *a, **k: pytest.fail('spawned'))
    code, result, _ = life.ensure(ART)
    assert code == 2 and not result['spawned']

def test_ensure_refuses_unsafe_admission(fixtures):
    fixtures.setattr(life, 'startup_lease', lambda: (_ for _ in ()).throw(admission_module.AdmissionError('unsafe')))
    fixtures.setattr(life.subprocess, 'Popen', lambda *a, **k: pytest.fail('spawned'))
    code, result, _ = life.ensure(ART)
    assert code == 1 and 'unsafe' in result['detail']

def test_ensure_rechecks_port_after_admission(fixtures):
    count = 0
    def available(profile):
        nonlocal count
        if profile.name == 'art':
            count += 1
            return count < 3
        return True
    fixtures.setattr(life, 'port_available', available)
    fixtures.setattr(life.subprocess, 'Popen', lambda *a, **k: pytest.fail('spawned'))
    code, result, _ = life.ensure(ART)
    assert code == 2 and 'became occupied' in result['detail']

def test_ensure_starts_once_and_waits_for_ready(fixtures, tmp_path):
    profile = replace(ART, output_directory=tmp_path)
    responses = iter([DOWN, DOWN, READY])
    fixtures.setattr(life, 'check', lambda profile: next(responses))
    code, result, proc = life.ensure(profile, interactive=True)
    assert code == 0 and result['spawned'] and proc.pid == 42

def test_admission_disabled_does_not_call_router(monkeypatch):
    def boom(url):
        raise AssertionError(f"router called: {url}")

    monkeypatch.setenv("CHROMATIC_ROUTER_DISABLED", "1")
    monkeypatch.setattr(admission_module, "_check_control", boom)
    with admission_module.startup_lease() as lease:
        lease.process_started()
        lease.process_settled()
    assert lease.releasable is False

def test_admission_rejects_missing_or_refused_lease(monkeypatch):
    monkeypatch.setattr(admission_module, '_check_control', lambda url: None)
    monkeypatch.setattr(admission_module, '_post', lambda *a: {'allowed': True})
    with pytest.raises(admission_module.AdmissionError):
        with admission_module.startup_lease(): pass
    monkeypatch.setattr(admission_module, '_post', lambda *a: {'allowed': False})
    with pytest.raises(admission_module.AdmissionError):
        with admission_module.startup_lease(): pass

def test_admission_releases_only_when_process_is_settled(monkeypatch):
    monkeypatch.setattr(admission_module, '_check_control', lambda url: None)
    calls = []
    def post(url, payload):
        calls.append((url, payload))
        return {'allowed': True, 'lease': 'secret'}
    monkeypatch.setattr(admission_module, '_post', post)
    with admission_module.startup_lease() as lease:
        lease.process_started()
        lease.process_settled()
    assert [url.rsplit('/', 1)[-1] for url, _ in calls] == ['startup', 'hold']
    calls.clear()
    with admission_module.startup_lease() as lease:
        lease.process_started()
    assert len(calls) == 1

def test_stop_refuses_busy_or_unknown_queue(fixtures):
    class Process:
        pid = 12
        def create_time(self): return 10
        def terminate(self): pytest.fail('terminated busy process')
    fixtures.setattr(life, 'listener', lambda profile: Process())
    fixtures.setattr(life, '_get_json', lambda *a: {'queue_running': [1], 'queue_pending': []})
    assert life.stop(ART)[0] == 1
    fixtures.setattr(life, '_get_json', lambda *a: {})
    assert life.stop(ART)[0] == 1

def test_stop_rechecks_identity_and_requests_termination(fixtures):
    class Process:
        pid = 12
        terminated = False
        def create_time(self): return 10
        def terminate(self): self.terminated = True
    proc = Process()
    fixtures.setattr(life, 'listener', lambda profile: proc)
    fixtures.setattr(life, '_get_json', lambda *a: {'queue_running': [], 'queue_pending': []})
    code, result = life.stop(ART)
    assert code == 0 and proc.terminated and 'queue could change' in result['detail']

def test_stop_refuses_changed_listener(fixtures):
    class Process:
        def __init__(self, pid): self.pid = pid
        def create_time(self): return 10
        def terminate(self): pytest.fail('terminated changed listener')
    processes = iter([Process(12), Process(13)])
    fixtures.setattr(life, 'listener', lambda profile: next(processes))
    fixtures.setattr(life, '_get_json', lambda *a: {'queue_running': [], 'queue_pending': []})
    assert life.stop(ART)[0] == 1

def test_listener_refuses_unrelated_process(monkeypatch):
    import psutil
    from types import SimpleNamespace
    fake = SimpleNamespace(status=psutil.CONN_LISTEN, laddr=SimpleNamespace(port=ART.port, ip='127.0.0.1'), pid=99)
    monkeypatch.setattr(psutil, 'net_connections', lambda kind: [fake])
    monkeypatch.setattr(psutil, 'Process', lambda pid: SimpleNamespace(name=lambda: 'python.exe', cmdline=lambda: ['python.exe', 'other.py', '--port', str(ART.port)]))
    with pytest.raises(RuntimeError, match='not the shared ComfyUI'):
        life.listener(ART)

def test_start_lock_serializes_independent_processes(monkeypatch, tmp_path):
    import sys
    if sys.platform != 'win32':
        pytest.skip('Windows file locking')
    lock_path = tmp_path / 'start.lock'
    monkeypatch.setattr(life, 'LOCK_PATH', lock_path)
    code = "from pathlib import Path; from scripts.comfyui import lifecycle as m; m.LOCK_PATH=Path(%r);\ntry:\n with m.start_lock(.4): print('unexpected')\nexcept TimeoutError: print('blocked')" % str(lock_path)
    with life.start_lock(1):
        child = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, timeout=5)
    assert child.returncode == 0 and child.stdout.strip() == 'blocked'
    with life.start_lock(1):
        pass

def test_headless_adapter_preserves_exit_codes_and_status(monkeypatch, capsys):
    import importlib.util
    helper_path = Path(__file__).resolve().parents[3] / '.00_Starter_BATs' / 'ensure_comfyui_art.py'
    spec = importlib.util.spec_from_file_location('art_helper', helper_path)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    seen = []
    def fake(profile, **kwargs):
        seen.append(kwargs)
        return 2, {'detail': 'port occupied', 'ready': False, 'spawned': False}, None
    monkeypatch.setattr(helper, 'ensure', fake)
    monkeypatch.delenv("CHROMATIC_ROUTER_DISABLED", raising=False)
    assert helper.main(['--status', '--timeout', '12']) == 2
    assert seen == [{'timeout': 12, 'status_only': True}]
    assert json.loads(capsys.readouterr().out)['url'] == ART.url

def test_isolated_real_process_start_and_guarded_stop(monkeypatch, tmp_path):
    """Exercise actual Windows process/listener/HTTP wiring with a CPU-only fake."""
    import socket
    import sys
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    main = tmp_path / 'main.py'
    main.write_text('''import argparse, json\nfrom http.server import BaseHTTPRequestHandler, HTTPServer\np=argparse.ArgumentParser(); p.add_argument("--port", type=int); p.add_argument("--output-directory"); a=p.parse_args()\nclass Handler(BaseHTTPRequestHandler):\n def do_GET(self):\n  values={"/system_stats":{"system":{"comfyui_version":"fixture"}},"/queue":{"queue_running":[],"queue_pending":[]},"/object_info":{},"/extensions":[]}\n  data=json.dumps(values.get(self.path, {})).encode(); self.send_response(200); self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)\n def log_message(self,*args): pass\nHTTPServer(("127.0.0.1",a.port),Handler).serve_forever()\n''', encoding='utf-8')
    profile = replace(ART, name='fixture', port=port, output_directory=tmp_path,
                      whitelist=(), expected_nodes=(), expected_node_modules=(),
                      expected_extensions=(), withheld_packs=())
    monkeypatch.setattr(life, 'ART_ROOT', tmp_path)
    monkeypatch.setattr(life, 'LOCK_PATH', tmp_path / 'start.lock')
    monkeypatch.setattr(life, 'PROFILES', {'fixture': profile})
    monkeypatch.setattr(life, 'startup_lease', lambda: nullcontext(FakeLease()))
    monkeypatch.setattr(life, 'build_argv', lambda p, interactive: [sys.executable, str(main), '--port', str(p.port), '--output-directory', str(p.output_directory)])
    proc = None
    try:
        code, result, proc = life.ensure(profile, interactive=True, timeout=15)
        assert code == 0 and result['spawned'] and result['ready']
        code, result = life.stop(profile)
        assert code == 0, result
        proc.wait(timeout=10)
        assert life.port_available(profile)
    finally:
        if proc is not None and proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=10)

def test_uncertain_started_listener_keeps_lease(fixtures, tmp_path):
    from contextlib import contextmanager
    events = []
    class Lease:
        def process_started(self): events.append('started')
        def process_settled(self): events.append('settled')
    @contextmanager
    def acquire():
        yield Lease()
        events.append('exited')
    fixtures.setattr(life, 'startup_lease', acquire)
    fixtures.setattr(life, 'owns_spawned_listener', lambda *args: False)
    responses = iter([DOWN, DOWN, READY])
    fixtures.setattr(life, 'check', lambda profile: next(responses))
    code, result, _ = life.ensure(replace(ART, output_directory=tmp_path), interactive=True)
    assert code == 2 and 'hold retained' in result['detail']
    assert events == ['started', 'exited']

def test_admission_protocol_over_isolated_http(monkeypatch):
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    import threading
    calls = []
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args): pass
        def do_GET(self):
            body = {'service': 'chromatic-router', 'workload': 'control'}
            self.respond(body)
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            calls.append((self.path, body))
            self.respond({'allowed': True, 'lease': 'fixture-token'})
        def respond(self, obj):
            data = json.dumps(obj).encode()
            self.send_response(200)
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    monkeypatch.delenv("CHROMATIC_ROUTER_DISABLED", raising=False)
    monkeypatch.setenv('CHROMATIC_ROUTER_URL', f'http://127.0.0.1:{server.server_port}')
    try:
        with admission_module.startup_lease() as lease:
            lease.process_started()
            lease.process_settled()
        assert [path for path, _ in calls] == ['/startup', '/hold']
        assert calls[1][1]['lease'] == 'fixture-token'
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
