"""Profile lifecycle: read-only checks, admission-gated starts, and guarded stops."""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import asdict
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

from .profiles import ART_ROOT, ROOT, PROFILES, build_argv, build_environment, probe_profile, _get_json
from .admission import AdmissionError, startup_lease

LOCK_PATH = ROOT / 'ComfyUI-Art' / 'user' / 'runtime-profile-start.lock'

@contextmanager
def start_lock(timeout=180.0):
    """A machine-wide file lock shared by all profile launch adapters."""
    import msvcrt
    LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    with LOCK_PATH.open('a+b') as lock:
        lock.seek(0, 2)
        if lock.tell() == 0:
            lock.write(b'0')
            lock.flush()
        deadline = time.monotonic() + timeout
        while True:
            try:
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except OSError:
                if time.monotonic() >= deadline:
                    raise TimeoutError('another profile start holds the lock')
                time.sleep(.2)
        try:
            yield
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)

def port_available(profile):
    """Conservative bind probe: any error means the port is not proven free."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            if sys.platform == 'win32':
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            sock.bind(('127.0.0.1', profile.port))
        return True
    except OSError:
        return False

def ensure(profile, *, timeout=180.0, status_only=False, all_custom_nodes=False, headless=False):
    """Start one profile (windowed or headless daemon). Return (exit code, report, process)."""
    report = probe_profile(profile)
    if report.ready:
        return 0, {'detail': 'already running', 'spawned': False, **asdict(report)}, None
    if not port_available(profile):
        return 2, {'detail': 'port occupied or unavailable; server incomplete or unknown', 'spawned': False, **asdict(report)}, None
    if status_only:
        return 1, {'detail': 'not running', 'spawned': False, **asdict(report)}, None
    proc = None
    try:
        with start_lock(timeout):
            report = probe_profile(profile)
            if report.ready:
                return 0, {'detail': 'already running', 'spawned': False, **asdict(report)}, None
            if not port_available(profile):
                return 2, {'detail': 'port occupied or unavailable; server incomplete or unknown', 'spawned': False, **asdict(report)}, None
            occupied = [p.name for p in PROFILES.values() if p.name != profile.name and not port_available(p)]
            if occupied:
                return 1, {'detail': 'other profile ports occupied or unavailable: ' + ', '.join(occupied), 'spawned': False, **asdict(report)}, None
            with startup_lease() as lease:
                if not port_available(profile):
                    return 2, {'detail': 'port became occupied before start', 'spawned': False, **asdict(report)}, None
                if any(not port_available(p) for p in PROFILES.values() if p.name != profile.name):
                    return 1, {'detail': 'another profile port became occupied before start', 'spawned': False, **asdict(report)}, None
                profile.output_directory.mkdir(parents=True, exist_ok=True)
                if profile.user_directory:
                    profile.user_directory.mkdir(parents=True, exist_ok=True)
                argv = build_argv(profile, all_custom_nodes=all_custom_nodes, headless=headless)
                popen_kwargs: dict[str, object] = {
                    'cwd': ART_ROOT,
                    'env': build_environment(dict(os.environ), profile),
                }
                log_handle = None
                if headless:
                    log_dir = ART_ROOT / 'user' / 'logs'
                    log_dir.mkdir(parents=True, exist_ok=True)
                    log_path = log_dir / f'{profile.name}_daemon.log'
                    log_handle = log_path.open('ab')
                    popen_kwargs['stdout'] = log_handle
                    popen_kwargs['stderr'] = subprocess.STDOUT
                    popen_kwargs['stdin'] = subprocess.DEVNULL
                    if sys.platform == 'win32':
                        popen_kwargs['creationflags'] = getattr(subprocess, 'CREATE_NO_WINDOW', 0x08000000)
                try:
                    proc = subprocess.Popen(argv, **popen_kwargs)
                finally:
                    if log_handle is not None:
                        log_handle.close()
                lease.process_started()
                deadline = time.monotonic() + timeout
                while time.monotonic() < deadline:
                    report = probe_profile(profile)
                    if report.ready:
                        if not owns_spawned_listener(profile, proc):
                            return 2, {'detail': 'ready listener ownership is uncertain; startup hold retained', 'spawned': True, 'pid': proc.pid, **asdict(report)}, proc
                        lease.process_settled()
                        return 0, {'detail': 'started', 'spawned': True, 'pid': proc.pid, **asdict(report)}, proc
                    if proc.poll() is not None:
                        lease.process_settled()
                        return 1, {'detail': 'process exited before readiness', 'spawned': True, 'pid': proc.pid, **asdict(report)}, proc
                    time.sleep(2)
                code = 2 if not port_available(profile) else 1
                return code, {'detail': 'start timed out; process and startup hold left in place', 'spawned': True, 'pid': proc.pid, **asdict(report)}, proc
    except (OSError, TimeoutError, AdmissionError) as exc:
        result = {'detail': f'start failed: {exc}', 'spawned': proc is not None, **asdict(report)}
        if proc is not None:
            result['pid'] = proc.pid
        return 1, result, proc

def listener(profile):
    import psutil
    matches = [c for c in psutil.net_connections(kind='tcp') if c.status == psutil.CONN_LISTEN
               and c.laddr.port == profile.port and c.laddr.ip in ('127.0.0.1', '0.0.0.0', '::', '::1')]
    if len(matches) != 1 or not matches[0].pid:
        raise RuntimeError('listener ownership is absent or ambiguous')
    proc = psutil.Process(matches[0].pid)
    if proc.name().lower() not in ('python.exe', 'pythonw.exe'):
        raise RuntimeError('listener is not a Python process')
    args = proc.cmdline()
    main = os.path.normcase(os.path.abspath(str(ART_ROOT / 'main.py')))
    if not any(os.path.normcase(os.path.abspath(a)) == main for a in args[1:]):
        raise RuntimeError('listener is not the shared ComfyUI main.py')
    if '--port' not in args or args.index('--port') + 1 >= len(args) or args[args.index('--port') + 1] != str(profile.port):
        raise RuntimeError('listener command does not match profile port')
    for flag, expected in (('--output-directory', profile.output_directory), ('--user-directory', profile.user_directory)):
        if expected is not None:
            if flag not in args or args.index(flag) + 1 >= len(args):
                raise RuntimeError(f'listener command lacks {flag}')
            actual = args[args.index(flag) + 1]
            if os.path.normcase(os.path.realpath(actual)) != os.path.normcase(os.path.realpath(expected)):
                raise RuntimeError(f'listener command has different {flag}')
    return proc

def owns_spawned_listener(profile, child):
    """Match the listener to the spawned process or its Windows venv child."""
    try:
        import psutil
        if child.poll() is not None:
            return False
        actual = listener(profile)
        parent = psutil.Process(child.pid)
        owned = {parent.pid, *(p.pid for p in parent.children(recursive=True))}
        return child.poll() is None and actual.pid in owned
    except Exception:
        return False

def stop(profile):
    """Refuse uncertain ownership or queue state; queue can change after observation."""
    try:
        proc = listener(profile)
        created = proc.create_time()
        queue = _get_json(f'{profile.url}/queue', 3.0)
        if not isinstance(queue, dict) or not all(isinstance(queue.get(k), list) for k in ('queue_running', 'queue_pending')):
            raise RuntimeError('queue state is unavailable or malformed')
        if queue['queue_running'] or queue['queue_pending']:
            raise RuntimeError('queue has running or pending work')
        current = listener(profile)
        if current.pid != proc.pid or current.create_time() != created:
            raise RuntimeError('listener changed during stop check')
        current.terminate()
        return 0, {'detail': 'stop requested; queue could change after observation', 'pid': proc.pid}
    except Exception as exc:
        return 1, {'detail': f'stop refused: {exc}'}
