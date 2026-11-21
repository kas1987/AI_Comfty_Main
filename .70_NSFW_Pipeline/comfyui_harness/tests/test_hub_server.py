from __future__ import annotations

import json
import sqlite3
import threading
import urllib.error
import urllib.request

import pytest

import comfyui_harness.hub_server as hub_server
from comfyui_harness.generation_run import SCHEMA as RUN_SCHEMA
from comfyui_harness.hub_server import create_server


@pytest.fixture
def server():
    instance = create_server(port=0)
    thread = threading.Thread(target=instance.serve_forever, daemon=True)
    thread.start()
    try:
        yield instance
    finally:
        instance.shutdown()
        instance.server_close()
        thread.join(timeout=2)


def _request(server, path: str, *, method: str = "GET", body: bytes | None = None):
    url = f"http://127.0.0.1:{server.server_port}{path}"
    request = urllib.request.Request(url, data=body, method=method)
    try:
        response = urllib.request.urlopen(request, timeout=2)
    except urllib.error.HTTPError as error:
        response = error
    return response.status, response.headers, response.read()


def test_board_missing_id_keeps_json_error_response(server):
    status, headers, body = _request(server, "/api/board")
    assert status == 400
    assert headers.get_content_type() == "application/json"
    assert json.loads(body) == {"error": "missing id"}


def test_invalid_json_keeps_bad_request_response(server):
    status, headers, body = _request(
        server, "/api/notes", method="POST", body=b"{invalid"
    )
    assert status == 400
    assert headers.get_content_type() == "application/json"
    assert json.loads(body) == {"error": "invalid json"}


def test_board_route_serves_the_existing_page(server):
    status, headers, body = _request(server, "/board")
    assert status == 200
    assert headers.get_content_type() == "text/html"
    assert b"<title>Exercise board</title>" in body


def test_reviewer_route_serves_the_built_application(server):
    status, headers, body = _request(server, "/reviewer/")
    assert status == 200
    assert headers.get_content_type() == "text/html"
    assert b"<div id=\"root\"" in body


def test_unknown_api_route_keeps_not_found_response(server):
    status, _headers, _body = _request(server, "/api/not-a-hub-route")
    assert status == 404


def test_target_fit_route_uses_the_pinned_run_context(tmp_path, monkeypatch, server):
    db = tmp_path / "miga.db"
    conn = sqlite3.connect(str(db))
    conn.executescript(RUN_SCHEMA)
    conn.execute(
        """INSERT INTO generation_runs
           (run_name, positive_prompt, seed, status, output_path, metadata)
           VALUES ('target-fit','pos',1,'completed','NSFW/target.png',?)""",
        (json.dumps({
            "atlas_slug": "sample_persona",
            "atlas_context": {
                "snapshot_sha256": "pinned-hash",
                "aurora": {"metrics": {"quadrant": "Q3", "soft_size": "medium"}},
            },
        }),),
    )
    conn.commit()
    conn.close()
    monkeypatch.setattr(hub_server, "MIGA_DB", db)
    monkeypatch.setattr(hub_server, "index_run_safe", lambda _run_id: None)

    body = json.dumps({
        "scores": {
            "aurora_quadrant_fit": 8,
            "soft_size_fit": 8,
            "checkpoint_prompt_fit": 9,
            "technical_quality": 7,
        },
        "notes": "Rendered result is consistent with the pinned target.",
    }).encode()
    status, _headers, payload = _request(
        server, "/api/runs/1/target-fit", method="POST", body=body
    )
    assert status == 201
    response = json.loads(payload)
    assert response["evidence"][0]["artifacts"]["context_snapshot"] == "pinned-hash"

    status, _headers, payload = _request(server, "/api/runs/1/scores")
    assert status == 200
    assert json.loads(payload)[0]["source"] == "human"


def test_hub_page_loads_owned_static_assets(server):
    status, headers, body = _request(server, "/")
    assert status == 200
    assert headers.get_content_type() == "text/html"
    assert b'<link rel="stylesheet" href="/hub_ui/matrix_seed_hub.css"' in body
    assert b'<script type="module" src="/hub_ui/app.js"></script>' in body

    for path, content_type in (
        ("/hub_ui/matrix_seed_hub.css", "text/css"),
        ("/hub_ui/app.js", "javascript"),
        ("/hub_ui/shared.js", "javascript"),
        ("/hub_ui/read_panes.js", "javascript"),
        ("/hub_ui/notes.js", "javascript"),
        ("/hub_ui/loras.js", "javascript"),
        ("/hub_ui/exercises.js", "javascript"),
        ("/hub_ui/runs.js", "javascript"),
    ):
        asset_status, asset_headers, _asset_body = _request(server, path)
        assert asset_status == 200
        actual_type = asset_headers.get_content_type()
        assert actual_type == content_type or (
            content_type == "javascript"
            and actual_type in {"text/javascript", "application/javascript"}
        )


def test_exercise_board_uses_its_static_assets(server):
    status, headers, body = _request(server, "/board")
    assert status == 200
    assert headers.get_content_type() == "text/html"
    assert b'<link rel="stylesheet" href="/hub_ui/exercise_board.css"' in body
    assert b'<script type="module" src="/hub_ui/exercise_board.js"></script>' in body
    for path in ("/hub_ui/exercise_board.css", "/hub_ui/exercise_board.js"):
        asset_status, _asset_headers, _asset_body = _request(server, path)
        assert asset_status == 200
