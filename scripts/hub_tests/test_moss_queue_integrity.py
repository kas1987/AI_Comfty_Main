from pathlib import Path
import hashlib
import scripts.download_moss_eval_queue as queue
from scripts.weights_fetch import FetchResult, WeightTarget, _load_sibling_module


def test_load_actual_dataclass_sidecar():
    assert _load_sibling_module('sidecar').UpstreamModelInfo


def test_invalid_download_preserves_existing_and_skips_sidecar(tmp_path, monkeypatch):
    target = WeightTarget(kind='hf', repo='r', remote_name='x', local_name='x', min_gb=0, max_gb=1)
    item = queue.MossItem(1, 'x', tmp_path, target, hashlib.sha256(b'good').hexdigest())
    (tmp_path / 'x').write_bytes(b'old')
    calls = []
    def fetch(targets, dest, **kwargs):
        (dest / 'x').write_bytes(b'bad')
        return [FetchResult('x', 'downloaded', dest / 'x', 3, 'ok')]
    monkeypatch.setattr(queue, 'fetch_weights', fetch)
    monkeypatch.setattr(queue, 'sidecar_hook', lambda *a: calls.append(a))
    result = queue.run_queue([item], pause_seconds=0, sidecar=True)[0]
    assert result.status == 'failed'
    assert (tmp_path / 'x').read_bytes() == b'old'
    assert calls == []


def test_missing_token_is_failure(tmp_path, monkeypatch):
    target = WeightTarget(kind='civitai', local_name='x', min_gb=0, max_gb=1)
    item = queue.MossItem(1, 'x', tmp_path, target, hashlib.sha256(b'good').hexdigest())
    monkeypatch.setattr(queue, 'resolve_token', lambda _: None)
    assert queue.run_queue([item], pause_seconds=0, sidecar=False)[0].status == 'failed'


def test_verified_download_promotes_before_sidecar(tmp_path, monkeypatch):
    target = WeightTarget(kind='hf', repo='r', remote_name='x', local_name='x', min_gb=0, max_gb=1)
    item = queue.MossItem(1, 'x', tmp_path, target, hashlib.sha256(b'good').hexdigest())
    calls = []
    def fetch(targets, dest, **kwargs):
        (dest / 'x').write_bytes(b'good')
        return [FetchResult('x', 'downloaded', dest / 'x', 4, 'ok')]
    def sidecar(target, dest):
        calls.append((dest / 'x').read_bytes())
    monkeypatch.setattr(queue, 'fetch_weights', fetch)
    monkeypatch.setattr(queue, 'sidecar_hook', sidecar)
    result = queue.run_queue([item], pause_seconds=0, sidecar=True)[0]
    assert result.status == 'downloaded'
    assert (tmp_path / 'x').read_bytes() == b'good'
    assert calls == [b'good']


def test_moss_sidecar_disables_krea_mirror_and_sets_lora_type(monkeypatch):
    calls = []
    class Sidecar:
        def fetch_sidecar_for_target(self, target, dest, **kwargs):
            calls.append((dest, kwargs))
    monkeypatch.setattr(queue, '_load_sibling_module', lambda _: Sidecar())
    queue.sidecar_hook(object(), queue.LORA_DIR)
    queue.sidecar_hook(object(), queue.CHECKPOINT_DIR)
    assert calls == [(queue.LORA_DIR, {'mirror_dir': None, 'sub_type': 'lora'}), (queue.CHECKPOINT_DIR, {'mirror_dir': None, 'sub_type': 'checkpoint'})]
