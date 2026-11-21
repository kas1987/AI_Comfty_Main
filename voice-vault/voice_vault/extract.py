"""CPU measurements for one clip. Heavy libraries load only when a clip is measured."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from voice_vault import db
from voice_vault.paths import classify, drop_root

AUDIO_SUFFIXES = {".wav", ".flac", ".ogg"}
CONTOUR_POINTS = 200

SMILE_FIELDS = {
    "hnr_db": ("HNRdBACF_sma3nz_amean",),
    "jitter_local": ("jitterLocal_sma3nz_amean",),
    "shimmer_local_db": ("shimmerLocaldB_sma3nz_amean",),
    "f1_hz": ("F1frequency_sma3nz_amean",),
    "f2_hz": ("F2frequency_sma3nz_amean",),
    "f3_hz": ("F3frequency_sma3nz_amean",),
    "spectral_slope": ("slopeV0-500_sma3nz_amean",),
}


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _num(value) -> float | None:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(number) or math.isinf(number):
        return None
    return number


def _dbfs(amplitude: float) -> float | None:
    if amplitude <= 1e-12:
        return None
    return 20.0 * math.log10(amplitude)


def _mono(data: np.ndarray) -> np.ndarray:
    audio = np.asarray(data, dtype=np.float64)
    if audio.ndim == 2:
        audio = audio.mean(axis=1)
    return audio


def _level_metrics(audio: np.ndarray, rate: int) -> dict:
    import librosa

    peak = _dbfs(float(np.max(np.abs(audio))) if audio.size else 0.0)
    frames = librosa.feature.rms(y=audio, frame_length=2048, hop_length=512)[0]
    frame_db = np.array([_dbfs(float(value)) for value in frames], dtype=np.float64)
    finite = frame_db[np.isfinite(frame_db)]
    noise = float(np.percentile(finite, 10)) if finite.size else None
    if noise is None:
        active = None
        snr = None
    else:
        chosen = finite[finite >= noise + 6.0]
        if chosen.size == 0:
            chosen = finite
        active = float(np.median(chosen))
        snr = active - noise
    centroid = librosa.feature.spectral_centroid(y=audio, sr=rate)
    centroid_mean = _num(np.mean(centroid)) if centroid.size else None
    lufs = None
    try:
        import pyloudnorm as pyln

        meter = pyln.Meter(rate)
        lufs = _num(meter.integrated_loudness(audio.astype(np.float64)))
    except Exception:
        lufs = None
    return {
        "peak_dbfs": _num(peak),
        "active_rms_dbfs": _num(active),
        "noise_floor_dbfs": _num(noise),
        "snr_db": _num(snr),
        "lufs": lufs,
        "spectral_centroid": centroid_mean,
    }


def _pitch_metrics(audio: np.ndarray, rate: int) -> dict:
    import librosa

    f0, voiced_flag, _probs = librosa.pyin(
        audio.astype(np.float32),
        fmin=50,
        fmax=500,
        sr=rate,
    )
    times = librosa.times_like(f0, sr=rate, hop_length=512)
    voiced = np.isfinite(f0) & np.asarray(voiced_flag, dtype=bool)
    clean = np.asarray(f0)[voiced]
    if clean.size == 0:
        return {"f0_hz": None, "f0_std_hz": None, "f0_contour_json": None}
    stride = max(1, int(math.ceil(clean.size / CONTOUR_POINTS)))
    voiced_times = np.asarray(times)[voiced]
    contour = [
        {"t": round(float(voiced_times[index]), 4), "f0": round(float(clean[index]), 2)}
        for index in range(0, clean.size, stride)
    ]
    return {
        "f0_hz": float(np.median(clean)),
        "f0_std_hz": float(np.std(clean)),
        "f0_contour_json": json.dumps(contour),
    }


def _lookup_series(row, names: tuple[str, ...]) -> float | None:
    index = {str(name).lower(): name for name in row.index}
    for name in names:
        key = index.get(name.lower())
        if key is not None:
            return _num(row[key])
    return None


def opensmile_metrics(path: Path) -> dict:
    try:
        import opensmile
    except Exception:
        return {}
    try:
        smile = opensmile.Smile(
            feature_set=opensmile.FeatureSet.eGeMAPSv02,
            feature_level=opensmile.FeatureLevel.Functionals,
        )
        frame = smile.process_file(str(path))
    except Exception:
        return {}
    if frame.empty:
        return {}
    row = frame.iloc[0]
    found = {key: _lookup_series(row, names) for key, names in SMILE_FIELDS.items()}
    vector = {}
    for name, value in row.to_dict().items():
        number = _num(value)
        if number is not None:
            vector[str(name)] = number
    if not vector and all(value is None for value in found.values()):
        return {}
    found["egemaps_json"] = json.dumps(vector) if vector else None
    return found


def dataspeech_metrics(audio: np.ndarray, rate: int, transcript: str) -> dict:
    """Optional dataspeech enrichments.

    snr_apply and squim_apply move weights onto the first CUDA device when one
    is present. This ledger stays off the 4070, so those two run only when CUDA
    is absent. Speaking rate is CPU-only and still runs when a transcript exists.
    """
    try:
        from dataspeech import rate_apply, snr_apply, squim_apply
    except Exception:
        return {}
    sample = {"array": np.asarray(audio, dtype=np.float32), "sampling_rate": int(rate)}
    found: dict = {}
    cuda = False
    try:
        import torch

        cuda = bool(torch.cuda.is_available())
    except Exception:
        cuda = False
    speech_duration = None
    if not cuda:
        try:
            snr_batch = snr_apply({"audio": [sample]}, audio_column_name="audio")
            found["c50"] = _num(_first(snr_batch.get("c50")))
            speech_duration = _first(snr_batch.get("speech_duration"))
        except Exception:
            speech_duration = None
        try:
            squim_batch = squim_apply({"audio": [sample]}, audio_column_name="audio")
            found["si_sdr"] = _num(_first(squim_batch.get("sdr")))
            found["pesq"] = _num(_first(squim_batch.get("pesq")))
            found["stoi"] = _num(_first(squim_batch.get("stoi")))
        except Exception:
            pass
    text = transcript.strip()
    if text:
        try:
            rate_batch = {"audio": [sample], "text": [text]}
            if speech_duration is not None:
                rate_batch["speech_duration"] = [speech_duration]
            rated = rate_apply(rate_batch, audio_column_name="audio", text_column_name="text")
            found["speaking_rate"] = _num(_first(rated.get("speaking_rate")))
        except Exception:
            pass
    return {key: value for key, value in found.items() if value is not None}


def _first(value):
    if isinstance(value, list):
        return value[0] if value else None
    return value


def measure_file(path: Path, transcript: str = "") -> dict:
    import soundfile as sf

    data, rate = sf.read(path, always_2d=False)
    audio = _mono(data)
    metrics = {}
    metrics.update(_level_metrics(audio, int(rate)))
    metrics.update(_pitch_metrics(audio, int(rate)))
    smile = opensmile_metrics(path)
    speech = dataspeech_metrics(audio, int(rate), transcript)
    metrics.update(smile)
    metrics.update(speech)
    parts = ["librosa"]
    if smile:
        parts.append("opensmile")
    if speech:
        parts.append("dataspeech")
    metrics["extractor"] = "+".join(parts)
    metrics["duration_s"] = float(len(audio) / int(rate)) if rate else 0.0
    metrics["sample_rate"] = int(rate)
    return metrics


def _sidecar_transcript(path: Path) -> str:
    text_path = path.with_suffix(".txt")
    if text_path.is_file():
        return text_path.read_text(encoding="utf-8").strip()
    return ""


def ingest_file(
    path: Path,
    slug: str,
    transcript: str = "",
    register_id: str | None = None,
    force: bool = False,
) -> dict:
    if not path.is_file():
        raise FileNotFoundError(path)
    if path.suffix.lower() not in AUDIO_SUFFIXES:
        raise ValueError("clip must be wav, flac, or ogg")
    root_key, relative = classify(path)
    if root_key == "drop":
        folder = relative.split("/", 1)[0]
        if folder != slug:
            raise ValueError("drop clips must live in audio_candidates/<slug>/")
    digest = file_sha256(path)
    text = transcript.strip() or _sidecar_transcript(path)
    conn = db.connect()
    try:
        if db.clip_exists(conn, digest) and not force:
            return db.get_clip(conn, digest) or {}
        if register_id is None:
            existing = conn.execute(
                "SELECT register_id FROM clip WHERE sha256 = ?",
                (digest,),
            ).fetchone()
            if existing is not None:
                register_id = existing["register_id"]
        metrics = measure_file(path, text)
        db.save_clip(
            conn,
            sha256=digest,
            slug=slug,
            register_id=register_id,
            root_key=root_key,
            relative_path=relative,
            transcript=text,
            duration_s=metrics.pop("duration_s"),
            sample_rate=metrics.pop("sample_rate"),
            metrics=metrics,
        )
        stored = db.get_clip(conn, digest)
    finally:
        conn.close()
    if stored is None:
        raise RuntimeError("clip disappeared after save")
    return stored


def scan_slug(slug: str, force: bool = False) -> int:
    folder = drop_root() / slug
    if not folder.is_dir():
        return 0
    measured = 0
    for path in sorted(folder.iterdir()):
        if not path.is_file() or path.suffix.lower() not in AUDIO_SUFFIXES:
            continue
        digest = file_sha256(path)
        conn = db.connect()
        try:
            already = db.clip_exists(conn, digest)
        finally:
            conn.close()
        if already and not force:
            continue
        ingest_file(path, slug, force=force)
        measured += 1
    return measured


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Measure dropped clips for one character slug")
    parser.add_argument("--slug", required=True)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)
    count = scan_slug(args.slug, force=args.force)
    print(f"{count} clips measured")


if __name__ == "__main__":
    main()
