from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict, dataclass, field
import uuid
from pathlib import Path
from typing import Protocol

import requests

from comfyui_harness.db import MIGA_DB
from comfyui_harness.paths import MATRIX_SEEDS_OUT
from comfyui_harness.poller import poll

COMFY_URL = "http://127.0.0.1:8188"
COMFY_OUTPUT_DIR = MATRIX_SEEDS_OUT

SCHEMA = """
CREATE TABLE IF NOT EXISTS generation_runs (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    run_name          TEXT,
    checkpoint_id     INTEGER,
    lora_stack        TEXT,
    workflow_id       INTEGER,
    positive_prompt   TEXT NOT NULL,
    negative_prompt   TEXT NOT NULL DEFAULT '',
    seed              INTEGER NOT NULL DEFAULT 0,
    cfg_scale         REAL NOT NULL DEFAULT 7.0,
    steps             INTEGER NOT NULL DEFAULT 25,
    sampler           TEXT NOT NULL DEFAULT 'euler',
    started_at        TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
    completed_at      TEXT,
    comfyui_prompt_id TEXT,
    output_path       TEXT,
    status            TEXT NOT NULL DEFAULT 'pending'
                      CHECK(status IN ('pending','running','completed','failed')),
    session_name      TEXT,
    metadata          TEXT
)
"""


@dataclass
class GenerationRun:
    """One image request. loras: [{name, weight_model, weight_clip}], in chain order."""

    run_name: str
    checkpoint_path: str
    positive_prompt: str
    negative_prompt: str
    seed: int
    steps: int
    cfg: float
    sampler: str
    scheduler: str
    width: int
    height: int
    output_prefix: str
    loras: list[dict] = field(default_factory=list)
    session_name: str = ""
    metadata: dict = field(default_factory=dict)
    # Comfy CLIPSetLastLayer stop_at_clip_layer (e.g. -2 = clip skip 2). None = omit node.
    clip_skip: int | None = None


@dataclass
class RunHandle:
    run_id: int
    prompt_id: str | None


@dataclass
class RunResult:
    ok: bool
    output_path: str | None = None
    error: str | None = None
    output_paths: list[str] = field(default_factory=list)
    completed_at: str | None = None


class QueueError(Exception):
    """The run could not be handed to ComfyUI."""


class QueueUncertain(Exception):
    """Delivery may have succeeded; reconcile history rather than resubmitting."""


class ComfyClient(Protocol):
    def queue(self, graph: dict) -> str:
        """Return the prompt_id. Raise QueueError if ComfyUI did not accept the graph."""
        ...

    def wait(self, prompt_id: str) -> RunResult:
        """Block until the prompt finishes. Raise TimeoutError if it never does."""
        ...


def queue_graph(graph: dict, client_id: str = "") -> str:
    """POST an API-format graph to ComfyUI /prompt. Returns prompt_id. Raises on HTTP error."""
    payload: dict = {"prompt": graph}
    if client_id:
        payload["client_id"] = client_id
    resp = requests.post(f"{COMFY_URL}/prompt", json=payload, timeout=30)
    resp.raise_for_status()
    return str(resp.json()["prompt_id"])


class HttpComfyClient:
    def __init__(self, timeout_seconds: int = 600, interval_seconds: float = 3.0,
                 base_url: str = COMFY_URL, output_dir: Path = COMFY_OUTPUT_DIR):
        self._timeout = timeout_seconds
        self._interval = interval_seconds
        self.base_url = base_url.rstrip('/')
        self.output_dir = Path(output_dir)
        self.run_token = ''

    def queue(self, graph: dict) -> str:
        try:
            response = requests.post(f'{self.base_url}/prompt',
                                     json={'prompt': graph, 'extra_data': {'run_token': self.run_token}}, timeout=30)
            response.raise_for_status()
            return str(response.json()['prompt_id'])
        except (requests.Timeout, requests.ConnectionError) as exc:
            raise QueueUncertain(str(exc)) from exc
        except requests.HTTPError as exc:
            if exc.response is not None and exc.response.status_code >= 500:
                raise QueueUncertain(str(exc)) from exc
            raise QueueError(str(exc)) from exc
        except (requests.RequestException, KeyError) as exc:
            raise QueueError(str(exc)) from exc

    def wait(self, prompt_id: str) -> RunResult:
        res = poll(prompt_id, timeout_seconds=self._timeout, interval_seconds=self._interval,
                   base_url=self.base_url, output_dir=self.output_dir)
        if not res.success:
            return RunResult(False, error=res.error, completed_at=res.completed_at)
        if not res.output_paths:
            return RunResult(False, error="completed with no images", completed_at=res.completed_at)
        paths = [p.relative_to(self.output_dir).as_posix() for p in res.output_paths]
        return RunResult(True, paths[0], output_paths=paths, completed_at=res.completed_at)


def build_graph(run: GenerationRun, *, control_after_generate: bool = True) -> dict:
    """API-format graph: checkpoint, LoRA chain, prompts, latent, KSampler, decode, save."""
    nodes: dict = {"1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": run.checkpoint_path}}}
    node_id = 2
    model, clip, vae = ["1", 0], ["1", 1], ["1", 2]

    for lora in run.loras:
        nodes[str(node_id)] = {
            "class_type": "LoraLoader",
            "inputs": {
                "lora_name": lora["name"],
                "strength_model": lora["weight_model"],
                "strength_clip": lora["weight_clip"],
                "model": model,
                "clip": clip,
            },
        }
        model, clip = [str(node_id), 0], [str(node_id), 1]
        node_id += 1

    if run.clip_skip is not None:
        nodes[str(node_id)] = {
            "class_type": "CLIPSetLastLayer",
            "inputs": {"stop_at_clip_layer": int(run.clip_skip), "clip": clip},
        }
        clip = [str(node_id), 0]
        node_id += 1

    pos_id, neg_id, latent_id, sampler_id, decode_id, save_id = (str(node_id + i) for i in range(6))
    nodes[pos_id] = {"class_type": "CLIPTextEncode", "inputs": {"text": run.positive_prompt, "clip": clip}}
    nodes[neg_id] = {"class_type": "CLIPTextEncode", "inputs": {"text": run.negative_prompt, "clip": clip}}
    nodes[latent_id] = {
        "class_type": "EmptyLatentImage",
        "inputs": {"width": run.width, "height": run.height, "batch_size": 1},
    }
    nodes[sampler_id] = {
        "class_type": "KSampler",
        "inputs": {
            "seed": run.seed,
            "control_after_generate": "fixed",
            "steps": run.steps,
            "cfg": run.cfg,
            "sampler_name": run.sampler,
            "scheduler": run.scheduler,
            "denoise": 1.0,
            "model": model,
            "positive": [pos_id, 0],
            "negative": [neg_id, 0],
            "latent_image": [latent_id, 0],
        },
    }
    nodes[decode_id] = {"class_type": "VAEDecode", "inputs": {"samples": [sampler_id, 0], "vae": vae}}
    nodes[save_id] = {
        "class_type": "SaveImage",
        "inputs": {"filename_prefix": run.output_prefix, "images": [decode_id, 0]},
    }
    if not control_after_generate:
        del nodes[sampler_id]['inputs']['control_after_generate']
    return nodes


class GenerationRuns:
    """Queues Generation Runs and records each one in miga.db."""

    def __init__(self, client: ComfyClient, db_path: Path = MIGA_DB):
        self._client = client
        self._conn = sqlite3.connect(str(db_path))
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute(SCHEMA)
        self._conn.commit()

    def __enter__(self) -> GenerationRuns:
        return self

    def __exit__(self, *_args: object) -> None:
        self._conn.close()

    def find(self, session_name: str, run_name: str) -> RunHandle | None:
        rows = self._conn.execute('SELECT id, comfyui_prompt_id FROM generation_runs WHERE session_name=? AND run_name=?',
                                  (session_name, run_name)).fetchall()
        if len(rows) > 1:
            raise ValueError('Ambiguous Generation Run identity')
        return RunHandle(rows[0][0], rows[0][1]) if rows else None

    def record(self, run_id: int) -> dict:
        row = self._conn.execute('SELECT * FROM generation_runs WHERE id=?', (run_id,)).fetchone()
        if row is None:
            raise ValueError(f'Unknown Generation Run: {run_id}')
        return {**dict(row), 'metadata': json.loads(row['metadata'] or '{}')}

    def submit(self, run: GenerationRun) -> RunHandle:
        """Record a pending row, then queue. A rejected queue marks the row failed."""
        graph = build_graph(run, control_after_generate=run.metadata.get('graph_profile') != 'art')
        token = uuid.uuid4().hex
        metadata = {**run.metadata, 'checkpoint': run.checkpoint_path, 'scheduler': run.scheduler,
                    'width': run.width, 'height': run.height, 'spec': asdict(run), 'graph': graph,
                    'run_token': token}
        if isinstance(self._client, HttpComfyClient):
            metadata.update(base_url=self._client.base_url, output_dir=str(self._client.output_dir))
        cur = self._conn.execute(
            """INSERT INTO generation_runs
               (run_name, lora_stack, positive_prompt, negative_prompt, seed, cfg_scale,
                steps, sampler, session_name, metadata, status)
               VALUES (?,?,?,?,?,?,?,?,?,?,'pending')""",
            (
                run.run_name,
                json.dumps(run.loras),
                run.positive_prompt,
                run.negative_prompt,
                run.seed,
                run.cfg,
                run.steps,
                run.sampler,
                run.session_name,
                json.dumps(metadata),
            ),
        )
        self._conn.commit()
        run_id = cur.lastrowid
        assert run_id is not None
        # Index as soon as miga has the row (covers wait-ckpt stack without per-image wait).
        from comfyui_harness.hub_indexes import index_run_safe

        index_run_safe(run_id)
        if isinstance(self._client, HttpComfyClient):
            self._client.run_token = token
        try:
            prompt_id = self._client.queue(graph)
        except QueueUncertain as exc:
            metadata['acceptance_unknown'] = str(exc)
            self._conn.execute('UPDATE generation_runs SET metadata=? WHERE id=?', (json.dumps(metadata), run_id))
            self._conn.commit()
            return RunHandle(run_id, None)
        except QueueError:
            self._finish(run_id, ok=False, output_path=None)
            return RunHandle(run_id, None)
        self._conn.execute(
            "UPDATE generation_runs SET comfyui_prompt_id=?, status='running' WHERE id=?",
            (prompt_id, run_id),
        )
        self._conn.commit()
        # The Run Index is a projection of Miga; keep its live status aligned
        # as soon as Comfy accepts the prompt.
        from comfyui_harness.hub_indexes import index_run_safe

        index_run_safe(run_id)
        return RunHandle(run_id, prompt_id)

    def wait(self, handle: RunHandle) -> RunResult:
        if handle.prompt_id is None:
            return RunResult(False, error="not queued")
        try:
            result = self._client.wait(handle.prompt_id)
        except TimeoutError as exc:
            result = RunResult(False, error=str(exc))
        row = self._conn.execute('SELECT metadata FROM generation_runs WHERE id=?', (handle.run_id,)).fetchone()
        metadata = json.loads(row[0])
        metadata.update(output_paths=result.output_paths or ([result.output_path] if result.output_path else []),
                        error=result.error, completed_at=result.completed_at)
        self._conn.execute('UPDATE generation_runs SET metadata=? WHERE id=?', (json.dumps(metadata), handle.run_id))
        self._finish(handle.run_id, result.ok, result.output_path, result.completed_at)
        return result

    def resume(self, run_id: int, *, wait: bool = True) -> RunResult:
        """Reconcile an existing request without creating or requeueing a Generation Run."""
        row = self._conn.execute('SELECT * FROM generation_runs WHERE id=?', (run_id,)).fetchone()
        if row is None:
            raise ValueError(f'Unknown Generation Run: {run_id}')
        if row['status'] == 'completed':
            if not row['output_path']:
                return RunResult(False, error='completed record has no output identity')
            metadata = json.loads(row['metadata'])
            return RunResult(True, row['output_path'], output_paths=metadata.get('output_paths') or
                             ([row['output_path']] if row['output_path'] else []),
                             completed_at=row['completed_at'])
        prompt_id = row['comfyui_prompt_id']
        if not prompt_id and isinstance(self._client, HttpComfyClient):
            response = requests.get(f'{self._client.base_url}/history', timeout=30)
            response.raise_for_status()
            token = json.loads(row['metadata']).get('run_token')
            if not token:
                return RunResult(False, error='legacy record has no delivery token; manual reconciliation required')
            matches = [pid for pid, value in response.json().items()
                       if len(value.get('prompt', [])) > 3 and
                       value['prompt'][3].get('run_token') == token]
            if len(matches) != 1:
                return RunResult(False, error='unresolved delivery; no automatic resubmission')
            prompt_id = matches[0]
            self._conn.execute("UPDATE generation_runs SET comfyui_prompt_id=?, status='running' WHERE id=?",
                               (prompt_id, run_id))
            self._conn.commit()
        if prompt_id and not wait and isinstance(self._client, HttpComfyClient):
            response = requests.get(f'{self._client.base_url}/history/{prompt_id}', timeout=10)
            response.raise_for_status()
            status = response.json().get(prompt_id, {}).get('status', {})
            if not status.get('completed') and status.get('status_str') != 'error':
                return RunResult(False, error='pending')
        return self.wait(RunHandle(run_id, prompt_id))

    def _finish(
        self,
        run_id: int,
        ok: bool,
        output_path: str | None,
        completed_at: str | None = None,
    ) -> None:
        self._conn.execute(
            """UPDATE generation_runs
               SET status=?, output_path=?,
                   completed_at=COALESCE(?,strftime('%Y-%m-%dT%H:%M:%SZ','now'))
               WHERE id=?""",
            ("completed" if ok else "failed", output_path, completed_at, run_id),
        )
        self._conn.commit()
        # Keep Seed Library + Run Index current for both successful and failed
        # terminal outcomes (miga is SoT; PNG is recovery only).
        from comfyui_harness.hub_indexes import index_run_safe

        index_run_safe(run_id)
