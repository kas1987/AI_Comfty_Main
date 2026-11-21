"""Local ledger API. It does not load a speech model."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

from voice_vault import db
from voice_vault.extract import ingest_file
from voice_vault.paths import drop_root, resolve_stored

HOST = "127.0.0.1"
PORT = 8794
SLUG_RE = re.compile(r"^[a-z0-9_]{1,64}$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
REGISTER_RE = re.compile(r"^[a-z0-9_:-]{1,80}$")
AUDIO_TYPES = {".wav": "audio/wav", ".flac": "audio/flac", ".ogg": "audio/ogg"}

app = FastAPI(title="Voice Vault")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5180", "http://localhost:5180"],
    allow_methods=["GET", "POST", "PUT"],
    allow_headers=["*"],
)


class RegisterEdit(BaseModel):
    label: str | None = None
    f0_min_hz: float | None = None
    f0_max_hz: float | None = None
    lufs_min: float | None = None
    lufs_max: float | None = None


class RegisterAssign(BaseModel):
    register_id: str | None = None


class PathIntake(BaseModel):
    slug: str
    path: str
    transcript: str = ""
    register_id: str | None = None


def _slug(value: str) -> str:
    if not SLUG_RE.fullmatch(value):
        raise HTTPException(status_code=400, detail="slug must be lowercase letters, digits, and underscores")
    return value


def _sha(value: str) -> str:
    if not SHA_RE.fullmatch(value):
        raise HTTPException(status_code=404, detail="clip not found")
    return value


def _register_id(value: str | None) -> str | None:
    if value is None or value == "":
        return None
    if not REGISTER_RE.fullmatch(value):
        raise HTTPException(status_code=400, detail="register_id is not valid")
    return value


@app.get("/health")
def health() -> dict:
    return {"ok": True, "service": "voice-vault"}


@app.get("/api/characters")
def characters() -> list[dict]:
    conn = db.connect()
    try:
        return db.list_characters(conn)
    finally:
        conn.close()


@app.get("/api/registers")
def registers(slug: str | None = None) -> list[dict]:
    if slug is not None:
        _slug(slug)
    conn = db.connect()
    try:
        return db.list_registers(conn, slug)
    finally:
        conn.close()


@app.put("/api/registers/{register_id}")
def edit_register(register_id: str, body: RegisterEdit) -> dict:
    _register_id(register_id)
    fields = body.model_dump(exclude_unset=True)
    conn = db.connect()
    try:
        try:
            return db.update_register(conn, register_id, fields)
        except KeyError:
            raise HTTPException(status_code=404, detail="register not found") from None
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None
    finally:
        conn.close()


@app.get("/api/clips")
def clips(slug: str | None = None, register: str | None = None) -> list[dict]:
    if slug is not None:
        _slug(slug)
    if register is not None:
        _register_id(register)
    conn = db.connect()
    try:
        return db.list_clips(conn, slug, register)
    finally:
        conn.close()


@app.get("/api/clips/{sha256}")
def clip_detail(sha256: str) -> dict:
    _sha(sha256)
    conn = db.connect()
    try:
        row = db.get_clip(conn, sha256, include_vectors=True)
    finally:
        conn.close()
    if row is None:
        raise HTTPException(status_code=404, detail="clip not found")
    return row


@app.get("/api/clips/{sha256}/audio")
def clip_audio(sha256: str):
    _sha(sha256)
    conn = db.connect()
    try:
        row = db.get_clip(conn, sha256, include_vectors=False)
    finally:
        conn.close()
    if row is None:
        raise HTTPException(status_code=404, detail="clip not found")
    try:
        path = resolve_stored(row["root_key"], row["relative_path"])
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None
    if not path.is_file():
        raise HTTPException(status_code=404, detail="audio file is missing")
    media = AUDIO_TYPES.get(path.suffix.lower(), "application/octet-stream")
    return FileResponse(path, media_type=media, filename=path.name)


@app.post("/api/clips/{sha256}/register")
def set_clip_register(sha256: str, body: RegisterAssign) -> dict:
    _sha(sha256)
    register_id = _register_id(body.register_id)
    conn = db.connect()
    try:
        try:
            return db.assign_register(conn, sha256, register_id)
        except KeyError:
            raise HTTPException(status_code=404, detail="clip not found") from None
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None
    finally:
        conn.close()


def _store_upload(slug: str, filename: str, payload: bytes) -> Path:
    folder = drop_root() / slug
    folder.mkdir(parents=True, exist_ok=True)
    safe = Path(filename).name
    if not safe or safe.startswith("."):
        raise ValueError("filename is required")
    dest = folder / safe
    if dest.exists():
        digest = hashlib.sha256(payload).hexdigest()[:8]
        dest = folder / f"{dest.stem}-{digest}{dest.suffix}"
    dest.write_bytes(payload)
    return dest


@app.post("/api/intake")
async def intake(request: Request) -> dict:
    content_type = request.headers.get("content-type", "")
    if content_type.startswith("application/json"):
        body = PathIntake.model_validate(await request.json())
        slug = _slug(body.slug)
        register_id = _register_id(body.register_id)
        path = Path(body.path)
        try:
            return ingest_file(path, slug, body.transcript, register_id)
        except FileNotFoundError:
            raise HTTPException(status_code=404, detail="audio file is missing") from None
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None
    form = await request.form()
    slug = _slug(str(form.get("slug") or ""))
    register_id = _register_id(form.get("register_id") or None)
    upload = form.get("file")
    if upload is None or not hasattr(upload, "read"):
        raise HTTPException(status_code=400, detail="file is required")
    payload = await upload.read()
    filename = getattr(upload, "filename", "") or "clip.wav"
    transcript = str(form.get("transcript") or "")
    try:
        dest = _store_upload(slug, filename, payload)
        return ingest_file(dest, slug, transcript, register_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None


def main() -> None:
    import uvicorn

    uvicorn.run(app, host=HOST, port=PORT, log_level="info")


if __name__ == "__main__":
    main()
