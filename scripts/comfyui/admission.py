"""Acquire and release a Router startup reservation, failing closed on uncertainty.

Launchers set ``CHROMATIC_ROUTER_DISABLED=1`` so a stopped Router does not block
ComfyUI. Direct callers keep the fail-closed lease.
"""
from contextlib import contextmanager
import json
import os
import urllib.error
import urllib.request

class AdmissionError(RuntimeError):
    pass

def router_disabled() -> bool:
    return os.environ.get("CHROMATIC_ROUTER_DISABLED", "").strip().lower() in {"1", "true", "yes"}

class DisabledLease:
    """No Router call. process_started/settled stay so lifecycle code is unchanged."""

    releasable = False

    def process_started(self):
        return None

    def process_settled(self):
        return None

    def release(self):
        return None

class Reservation:
    def __init__(self, url, token):
        self.url, self._token = url, token
        self.releasable = True

    def process_started(self):
        self.releasable = False

    def process_settled(self):
        self.releasable = True

    def release(self):
        result = _post(self.url + '/hold', {'action': 'release', 'workload': 'comfy', 'lease': self._token})
        if result.get('allowed') is not True:
            raise AdmissionError('Router did not confirm release of the startup lease')
        self._token = ''

def _post(url, payload):
    request = urllib.request.Request(url, data=json.dumps(payload).encode('utf-8'),
                                     headers={'Content-Type': 'application/json'}, method='POST')
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            result = json.loads(response.read().decode('utf-8'))
            if response.status != 200 or not isinstance(result, dict):
                raise AdmissionError('Router returned an invalid admission response')
            return result
    except (OSError, ValueError, urllib.error.URLError) as exc:
        raise AdmissionError(f'Router admission unavailable: {exc}') from exc

def _check_control(url):
    try:
        with urllib.request.urlopen(url + '/chromatic/health', timeout=3) as response:
            result = json.loads(response.read().decode('utf-8'))
            if (response.status != 200 or not isinstance(result, dict)
                    or result.get('service') != 'chromatic-router'
                    or result.get('workload') != 'control'):
                raise AdmissionError('Router control identity could not be verified')
    except (OSError, ValueError, urllib.error.URLError) as exc:
        raise AdmissionError(f'Router control unavailable: {exc}') from exc

@contextmanager
def startup_lease():
    if router_disabled():
        yield DisabledLease()
        return
    url = os.environ.get('CHROMATIC_ROUTER_URL', 'http://127.0.0.1:8795').rstrip('/')
    _check_control(url)
    result = _post(url + '/startup', {})
    token = result.get('lease')
    if result.get('allowed') is not True or not isinstance(token, str) or not token:
        raise AdmissionError('Router did not grant a startup lease')
    lease = Reservation(url, token)
    try:
        yield lease
    finally:
        if lease.releasable:
            lease.release()
