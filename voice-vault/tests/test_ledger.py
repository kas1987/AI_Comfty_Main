"""Ledger gates on a synthetic tone. No speech model and no openSMILE binary."""

from __future__ import annotations

import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient

from voice_vault import db
from voice_vault.extract import ingest_file, scan_slug
from voice_vault.paths import classify, resolve_stored


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("VOICE_VAULT_DB", str(tmp_path / "voice.db"))
    monkeypatch.setenv("VOICE_VAULT_DROP", str(tmp_path / "drop"))
    return tmp_path


def _tone(path, frequency=220.0, seconds=2.0, rate=22050, amplitude=0.1):
    path.parent.mkdir(parents=True, exist_ok=True)
    samples = int(rate * seconds)
    time = np.linspace(0, seconds, samples, endpoint=False)
    audio = (amplitude * np.sin(2 * np.pi * frequency * time)).astype(np.float32)
    sf.write(path, audio, rate)
    return path


def test_seed_registers():
    conn = db.connect()
    try:
        registers = db.list_registers(conn, "kira")
    finally:
        conn.close()
    bright = next(row for row in registers if row["register_id"] == "kira:interview_bright")
    intimate = next(row for row in registers if row["register_id"] == "kira:whisper_intimate")
    assert bright["f0_min_hz"] == 230
    assert bright["f0_max_hz"] == 290
    assert intimate["f0_min_hz"] == 180
    assert intimate["f0_max_hz"] == 220


def test_path_sandbox(isolated):
    outside = isolated / "outside.wav"
    outside.write_bytes(b"nope")
    with pytest.raises(ValueError):
        classify(outside)
    with pytest.raises(ValueError):
        resolve_stored("drop", "../secret.wav")


def test_sine_f0_and_drift(isolated):
    path = _tone(isolated / "drop" / "kira" / "tone.wav")
    clip = ingest_file(path, "kira")
    assert clip["status"] == "candidate"
    assert clip["drift"] is False
    assert clip["f0_hz"] == pytest.approx(220, abs=8)
    assert clip["peak_dbfs"] == pytest.approx(-20, abs=1.5)
    assert scan_slug("kira") == 0

    from voice_vault.api import app

    client = TestClient(app)
    bright = client.post(
        f"/api/clips/{clip['sha256']}/register",
        json={"register_id": "kira:interview_bright"},
    )
    assert bright.status_code == 200
    assert bright.json()["status"] == "drift"
    assert bright.json()["drift"] is True

    conn = db.connect()
    try:
        conn.execute(
            """
            INSERT INTO register (register_id, slug, label, f0_min_hz, f0_max_hz, lufs_min, lufs_max)
            VALUES ('kira:around', 'kira', 'around', 200, 250, NULL, NULL)
            """
        )
        conn.commit()
    finally:
        conn.close()
    held = client.post(
        f"/api/clips/{clip['sha256']}/register",
        json={"register_id": "kira:around"},
    )
    assert held.status_code == 200
    assert held.json()["status"] == "in_register"
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["ok"] is True
    assert "cuda" not in health.json()
