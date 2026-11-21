"""HTTP transport for the local Matrix Seeding Hub."""
from __future__ import annotations

import json
import mimetypes
import os
import subprocess
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

_PIPELINE = Path(__file__).resolve().parents[1]
_SCRIPTS = _PIPELINE / "scripts"
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from comfyui_harness.evidence_edge import (  # noqa: E402
    accept_edge,
    needs_more_n,
    propose_edge,
    reject_edge,
)
from comfyui_harness.comfy_runtime import ensure_running, probe  # noqa: E402
from comfyui_harness.hub_catalog import (  # noqa: E402
    catalog_bundle,
    findings_index,
    get_stack,
    list_contracts,
    load_lora_stacks,
    loras_summary,
    parse_glossary,
    progress_snapshot,
    read_contract,
    stack_to_locked_loras,
    walkthrough_stages,
)
from comfyui_harness.hub_notes import (  # noqa: E402
    create_note,
    delete_note,
    list_notes,
    update_note,
)
from comfyui_harness.hub_indexes import index_run_safe  # noqa: E402
from comfyui_harness.hub_runs import (  # noqa: E402
    attach_subject_context,
    compose_matrix_runs,
    list_runs,
    materialize_and_queue,
    sessions_summary,
    spec_from_body,
)
from comfyui_harness.manual_analysis import run_paths  # noqa: E402
from comfyui_harness.matrix_facets import build_facet_index, load_or_build_index  # noqa: E402
from comfyui_harness.media_resolve import resolve_media_file  # noqa: E402
from comfyui_harness.paths import ARCHIVE_OUT, MATRIX_SEEDS_OUT, PIPELINE_ROOT  # noqa: E402
from comfyui_harness.prompt_exercise import (  # noqa: E402
    PromptExercise,
    board_payload,
    expand_runs,
    get_exercise,
    list_exercises,
    new_exercise_id,
    save_exercise,
)
from comfyui_harness.run_record import get_run  # noqa: E402
from comfyui_harness.score_evidence import list_evidence, record_atlas_target_fit  # noqa: E402
from comfyui_harness.prompt_recipe import PromptRecipe  # noqa: E402
from scripts.db_paths import EXERCISES_DB, HUB_NOTES_DB, MIGA_DB  # noqa: E402

HUB_HTML = _SCRIPTS / "matrix_seed_hub.html"
BOARD_HTML = _SCRIPTS / "exercise_board.html"
REVIEWER_DIST = _PIPELINE.parent / "tools" / "matrix-reviewer" / "dist"
REVIEWER_DEV = "http://127.0.0.1:5179"
DEFAULT_PORT = 8791


def _json_body(handler: SimpleHTTPRequestHandler) -> dict:
    length = int(handler.headers.get("Content-Length") or 0)
    raw = handler.rfile.read(length) if length else b"{}"
    if not raw:
        return {}
    return json.loads(raw.decode("utf-8"))


class MatrixHubRequestHandler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(_SCRIPTS), **k)

    def log_message(self, fmt, *a):
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % a))

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        qs = parse_qs(parsed.query)

        if path in ("/", "/hub", "/matrix_seed_hub.html"):
            return self._send_file(HUB_HTML, "text/html; charset=utf-8")
        if path in ("/board", "/exercise_board.html"):
            return self._send_file(BOARD_HTML, "text/html; charset=utf-8")

        if path == "/api/catalog":
            return self._json(
                catalog_bundle(miga_db=MIGA_DB, exercises_db=EXERCISES_DB)
            )
        if path == "/api/glossary":
            return self._json([t.to_dict() for t in parse_glossary()])
        if path == "/api/walkthrough":
            return self._json([s.to_dict() for s in walkthrough_stages()])
        if path == "/api/progress":
            return self._json(
                progress_snapshot(miga_db=MIGA_DB, exercises_db=EXERCISES_DB)
            )
        if path == "/api/contracts":
            return self._json(list_contracts())
        if path.startswith("/api/contracts/"):
            name = path[len("/api/contracts/") :]
            try:
                return self._json(read_contract(name))
            except FileNotFoundError:
                return self._json({"error": "not found"}, 404)
        if path == "/api/findings":
            return self._json(findings_index())
        if path == "/api/comfy/status":
            return self._json(probe())
        if path == "/api/runs":
            seed_raw = (qs.get("seed") or [None])[0]
            has_out = (qs.get("has_output") or [None])[0]
            return self._json(
                {
                    "runs": list_runs(
                        miga_db=MIGA_DB,
                        session=(qs.get("session") or [None])[0],
                        status=(qs.get("status") or [None])[0],
                        exercise_id=(qs.get("exercise_id") or [None])[0],
                        seed=int(seed_raw) if seed_raw not in (None, "") else None,
                        checkpoint=(qs.get("checkpoint") or [None])[0],
                        has_output=(
                            True
                            if has_out == "1"
                            else False
                            if has_out == "0"
                            else None
                        ),
                        q=(qs.get("q") or [None])[0],
                        limit=int((qs.get("limit") or ["80"])[0]),
                    ),
                    "sessions": sessions_summary(miga_db=MIGA_DB),
                }
            )
        if path.startswith("/api/runs/") and path.endswith("/paths"):
            rid_s = path[len("/api/runs/") : -len("/paths")]
            try:
                rid = int(rid_s)
            except ValueError:
                return self._json({"error": "bad run id"}, 400)
            try:
                return self._json(run_paths(rid, miga_db=MIGA_DB))
            except KeyError:
                return self._json({"error": "unknown run"}, 404)
        if path.startswith("/api/runs/") and path.endswith("/scores"):
            rid_s = path[len("/api/runs/") : -len("/scores")]
            try:
                rid = int(rid_s)
            except ValueError:
                return self._json({"error": "bad run id"}, 400)
            if get_run(rid, db_path=MIGA_DB) is None:
                return self._json({"error": "unknown run"}, 404)
            return self._json(list_evidence(MIGA_DB, rid))
        if path == "/api/loras":
            return self._json(
                loras_summary(
                    category=(qs.get("category") or [None])[0],
                    stack_role=(qs.get("stack_role") or [None])[0],
                    family=(qs.get("family") or [None])[0],
                    source=(qs.get("source") or [None])[0],
                    q=(qs.get("q") or [None])[0],
                )
            )
        if path == "/api/lora-stacks":
            return self._json(load_lora_stacks())
        if path.startswith("/api/lora-stacks/"):
            sid = path[len("/api/lora-stacks/") :]
            stack = get_stack(sid)
            if stack is None:
                return self._json({"error": "unknown stack"}, 404)
            return self._json(
                {
                    "stack": stack,
                    "locked_loras": stack_to_locked_loras(stack),
                }
            )
        if path == "/api/notes":
            scope = (qs.get("scope") or [None])[0]
            return self._json([n.to_dict() for n in list_notes(scope=scope)])
        if path == "/api/exercises":
            data = [
                {
                    "id": e.id,
                    "hypothesis": e.hypothesis,
                    "status": e.status,
                    "axis_name": e.axis_name,
                    "seed": e.seed,
                }
                for e in list_exercises()
            ]
            return self._json(data)
        if path == "/api/board":
            eid = (qs.get("id") or [None])[0]
            if not eid:
                return self._json({"error": "missing id"}, 400)
            try:
                payload = board_payload(
                    eid, exercises_db=EXERCISES_DB, miga_db=MIGA_DB
                )
            except KeyError:
                return self._json({"error": "unknown exercise"}, 404)
            return self._json(payload)
        if path.startswith("/media/"):
            rel = unquote(path[len("/media/") :])
            target = resolve_media_file(rel)
            if target is None:
                self.send_error(404)
                return
            ctype = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
            return self._send_file(target, ctype)
        if path == "/api/matrix/index":
            rebuild = (qs.get("rebuild") or ["0"])[0] == "1"
            if rebuild:
                return self._json(build_facet_index(miga_db=MIGA_DB, write_cache=True))
            return self._json(load_or_build_index(miga_db=MIGA_DB))
        if path.startswith("/reviewer"):
            return self._serve_reviewer(path)
        return super().do_GET()

    def do_POST(self):
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        try:
            body = _json_body(self)
        except json.JSONDecodeError:
            return self._json({"error": "invalid json"}, 400)

        if path == "/api/comfy/ensure":
            return self._json(
                ensure_running(
                    timeout_seconds=float(body.get("timeout_seconds") or 120),
                    spawn=body.get("spawn", True),
                )
            )

        if path == "/api/reveal":
            return self._reveal(body)

        if path == "/api/matrix":
            return self._matrix(body)

        if path.startswith("/api/runs/") and path.endswith("/target-fit"):
            rid_s = path[len("/api/runs/") : -len("/target-fit")]
            try:
                rid = int(rid_s)
                score_id = record_atlas_target_fit(
                    MIGA_DB,
                    rid,
                    body.get("scores") or {},
                    notes=body.get("notes") or "",
                )
                index_run_safe(rid)
            except ValueError as e:
                return self._json({"error": str(e)}, 400)
            except KeyError as e:
                return self._json({"error": str(e)}, 404)
            return self._json({"score_id": score_id, "evidence": list_evidence(MIGA_DB, rid)}, 201)

        if path == "/api/notes":
            try:
                note = create_note(
                    scope=body.get("scope") or "",
                    title=body.get("title") or "",
                    body_md=body.get("body_md") or "",
                )
            except ValueError as e:
                return self._json({"error": str(e)}, 400)
            return self._json(note.to_dict(), 201)

        if path == "/api/exercises":
            return self._create_exercise(body)

        if path.startswith("/api/exercises/") and path.endswith("/expand"):
            eid = path[len("/api/exercises/") : -len("/expand")]
            return self._expand_exercise(eid, body)

        if path == "/api/edges":
            try:
                edge = propose_edge(
                    exercise_id=body.get("exercise_id") or "",
                    from_node=body.get("from_node") or "",
                    to_node=body.get("to_node") or "",
                    direction=body.get("direction") or "",
                    delta=body.get("delta"),
                    n=int(body.get("n") or 0),
                    sources=body.get("sources") or ["human"],
                    notes=body.get("notes") or "",
                )
            except (ValueError, KeyError) as e:
                return self._json({"error": str(e)}, 400)
            return self._json(edge.to_dict(), 201)

        if path.startswith("/api/edges/") and path.endswith("/status"):
            eid = path[len("/api/edges/") : -len("/status")]
            action = body.get("action") or ""
            try:
                if action == "accept":
                    edge = accept_edge(eid)
                elif action == "reject":
                    edge = reject_edge(eid, notes=body.get("notes") or "")
                elif action == "needs_more_n":
                    edge = needs_more_n(eid)
                else:
                    return self._json({"error": "bad action"}, 400)
            except KeyError:
                return self._json({"error": "unknown edge"}, 404)
            return self._json(edge.to_dict())

        if path.startswith("/api/notes/"):
            return self._json({"error": "use PATCH/DELETE"}, 405)

        self.send_error(404)

    def do_PATCH(self):
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        if not path.startswith("/api/notes/"):
            self.send_error(404)
            return
        note_id = path[len("/api/notes/") :]
        try:
            body = _json_body(self)
            note = update_note(
                note_id,
                title=body.get("title"),
                body_md=body.get("body_md"),
                scope=body.get("scope"),
            )
        except KeyError:
            return self._json({"error": "not found"}, 404)
        except (json.JSONDecodeError, ValueError) as e:
            return self._json({"error": str(e)}, 400)
        return self._json(note.to_dict())

    def do_DELETE(self):
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        if not path.startswith("/api/notes/"):
            self.send_error(404)
            return
        note_id = path[len("/api/notes/") :]
        ok = delete_note(note_id)
        if not ok:
            return self._json({"error": "not found"}, 404)
        return self._json({"ok": True})

    def _create_exercise(self, body: dict):
        hypothesis = (body.get("hypothesis") or "").strip()
        checkpoint = (body.get("checkpoint") or "").strip()
        values = body.get("values") or []
        if not hypothesis or not checkpoint or not values:
            return self._json(
                {"error": "hypothesis, checkpoint, values required"}, 400
            )
        if body.get("recipe"):
            parts = body["recipe"]
        else:
            parts = PromptRecipe(
                quality=body.get("quality") or "",
                subject=body.get("subject") or "",
                act=body.get("act") or "",
                camera=body.get("camera") or "",
                negatives=list(body.get("negatives") or []),
            ).parts_dict()
        loras = list(body.get("loras") or [])
        stack_id = (body.get("stack_id") or "").strip()
        if stack_id and not loras:
            stack = get_stack(stack_id)
            if stack is None:
                return self._json({"error": f"unknown stack: {stack_id}"}, 400)
            loras = stack_to_locked_loras(stack)
        ex = PromptExercise(
            id=new_exercise_id(hypothesis),
            hypothesis=hypothesis,
            locked_checkpoint=checkpoint,
            locked_loras=loras,
            locked_recipe_parts=parts,
            axis_name=body.get("axis") or "act",
            axis_values=list(values),
            seed=int(body.get("seed") or 42042),
            notes=body.get("notes") or "",
            atlas_slug=(body.get("atlas_slug") or "").strip(),
        )
        if stack_id:
            ex.notes = (ex.notes + f"\nstack:{stack_id}").strip()
        save_exercise(ex)
        return self._json(
            {
                "id": ex.id,
                "status": ex.status,
                "stack_id": stack_id or None,
                "loras": loras,
            },
            201,
        )

    def _expand_exercise(self, eid: str, body: dict):
        ex = get_exercise(eid)
        if ex is None:
            return self._json({"error": "unknown exercise"}, 404)
        runs = expand_runs(
            ex,
            steps=int(body.get("steps") or 10),
            cfg=float(body.get("cfg") or 5.5),
            sampler=body.get("sampler") or "euler_ancestral",
            scheduler=body.get("scheduler") or "normal",
            width=int(body.get("width") or 832),
            height=int(body.get("height") or 1216),
        )
        runs = attach_subject_context(runs, ex.atlas_slug)
        queue = bool(body.get("queue"))
        if queue:
            ensured = ensure_running(timeout_seconds=float(body.get("timeout_seconds") or 120))
            if not ensured.get("ready"):
                return self._json({"error": "comfy not ready", "comfy": ensured}, 503)
        result = materialize_and_queue(
            runs,
            out_dir=MATRIX_SEEDS_OUT / "exercises" / ex.id,
            queue=queue,
            wait=bool(body.get("wait")),
            exercise_id=ex.id,
        )
        return self._json(result)

    def _matrix(self, body: dict):
        try:
            spec = spec_from_body(body)
            runs, exercise_id = compose_matrix_runs(spec)
        except ValueError as e:
            return self._json({"error": str(e)}, 400)
        queue = bool(body.get("queue"))
        if queue:
            ensured = ensure_running(timeout_seconds=float(body.get("timeout_seconds") or 120))
            if not ensured.get("ready"):
                return self._json({"error": "comfy not ready", "comfy": ensured}, 503)
        if exercise_id:
            out_dir = MATRIX_SEEDS_OUT / "exercises" / exercise_id
        else:
            out_dir = MATRIX_SEEDS_OUT / "matrix" / (spec.session_name or "adhoc")
        result = materialize_and_queue(
            runs,
            out_dir=out_dir,
            queue=queue,
            wait=bool(body.get("wait")),
            exercise_id=exercise_id,
        )
        result["session_name"] = spec.session_name or (runs[0].session_name if runs else "")
        result["comfy"] = probe()
        return self._json(result)

    def _reveal(self, body: dict):
        """Open a local path in the OS file manager (Windows Explorer)."""
        raw = (body.get("path") or "").strip()
        if not raw:
            return self._json({"error": "path required"}, 400)
        target = Path(raw).resolve()
        allowed_roots = (
            MATRIX_SEEDS_OUT.resolve(),
            ARCHIVE_OUT.resolve(),
            (PIPELINE_ROOT / "manual_analysis").resolve(),
            (PIPELINE_ROOT / "db").resolve(),
        )
        ok = False
        for root in allowed_roots:
            try:
                target.relative_to(root)
                ok = True
                break
            except ValueError:
                continue
        if not ok or (not target.exists()):
            return self._json({"error": "path not allowed or missing"}, 403)
        if os.name == "nt":
            if target.is_file():
                subprocess.Popen(["explorer", "/select,", str(target)])
            else:
                subprocess.Popen(["explorer", str(target)])
        else:
            subprocess.Popen(["xdg-open", str(target if target.is_dir() else target.parent)])
        return self._json({"ok": True, "path": str(target)})

    def _serve_reviewer(self, path: str):
        """Serve built matrix-reviewer from dist, or redirect to Vite dev."""
        if path in ("/reviewer", "/reviewer/"):
            index = REVIEWER_DIST / "index.html"
            if index.is_file():
                return self._send_file(index, "text/html; charset=utf-8")
            self.send_response(302)
            self.send_header("Location", REVIEWER_DEV + "/")
            self.end_headers()
            return
        rel = path[len("/reviewer/") :] if path.startswith("/reviewer/") else ""
        if not rel or ".." in rel:
            self.send_error(404)
            return
        target = (REVIEWER_DIST / rel).resolve()
        try:
            target.relative_to(REVIEWER_DIST.resolve())
        except ValueError:
            self.send_error(403)
            return
        if target.is_file():
            ctype = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
            return self._send_file(target, ctype)
        # SPA fallback
        index = REVIEWER_DIST / "index.html"
        if index.is_file():
            return self._send_file(index, "text/html; charset=utf-8")
        self.send_error(404)

    def _send_file(self, path: Path, ctype: str):
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _json(self, obj, code=200):
        data = json.dumps(obj, default=str).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)



def create_server(port: int = DEFAULT_PORT) -> ThreadingHTTPServer:
    """Create the loopback HTTP server used by the Hub and its handler tests."""
    return ThreadingHTTPServer(("127.0.0.1", port), MatrixHubRequestHandler)
