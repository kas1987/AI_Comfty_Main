"""Score a clip the way a clone reference is accepted.

Dry, close, one speaker, about 6-20 seconds, PCM. A podcast can fail this
even when the words are hers.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import soundfile as sf


def load(path: Path) -> tuple[np.ndarray, int]:
    audio, sr = sf.read(path, dtype="float32", always_2d=False)
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    return audio, int(sr)


def measure(path: Path) -> dict:
    audio, sr = load(path)
    peak = float(np.max(np.abs(audio))) if len(audio) else 0.0
    rms = float(np.sqrt(np.mean(audio**2))) if len(audio) else 0.0
    win = max(1, int(0.03 * sr))
    hop = win
    frames = []
    for i in range(0, max(1, len(audio) - win), hop):
        frames.append(float(np.sqrt(np.mean(audio[i : i + win] ** 2))))
    frames = np.asarray(frames, dtype=np.float32)
    noise = float(np.percentile(frames, 10)) if len(frames) else 0.0
    speech = frames[frames > np.median(frames)] if len(frames) else frames
    speech_rms = float(np.sqrt(np.mean(speech**2))) if len(speech) else 0.0
    # Energy 120-250 ms after a loud frame, against the frame itself.
    late_n = int(0.13 * sr)
    gap = int(0.12 * sr)
    loud = np.where(frames > np.percentile(frames, 80))[0] if len(frames) else []
    ratios = []
    for index in loud[::4]:
        a = index * hop
        b = a + win
        c = b + gap
        d = c + late_n
        if d > len(audio):
            continue
        now = float(np.sqrt(np.mean(audio[a:b] ** 2)))
        late = float(np.sqrt(np.mean(audio[c:d] ** 2)))
        if now > 1e-4:
            ratios.append(late / now)
    late = float(np.median(ratios)) if ratios else 0.0
    return {
        "path": str(path),
        "seconds": len(audio) / sr,
        "sr": sr,
        "channels_note": "mono-measured",
        "peak_db": 20 * np.log10(peak + 1e-9),
        "rms_db": 20 * np.log10(rms + 1e-9),
        "noise_db": 20 * np.log10(noise + 1e-9),
        "speech_db": 20 * np.log10(speech_rms + 1e-9),
        "snr_db": 20 * np.log10((speech_rms + 1e-9) / (noise + 1e-9)),
        "late_ratio": late,
    }


def verdict(row: dict) -> list[str]:
    """Library prompts are ~5 s, 24 kHz, and about 60 dB over the floor."""
    notes = []
    if row["sr"] < 24000:
        notes.append(f"{row['sr']} Hz is below the 24 kHz floor")
    if not 4.0 <= row["seconds"] <= 20.0:
        notes.append(f"length {row['seconds']:.1f}s, want 4-20s")
    if row["peak_db"] > -1.0:
        notes.append("peak is slammed")
    if row["rms_db"] < -32 or row["rms_db"] > -12:
        notes.append(f"level {row['rms_db']:.1f} dB, want about -26 to -16")
    if row["snr_db"] < 20:
        notes.append(f"speech sits only {row['snr_db']:.1f} dB over the floor")
    elif row["snr_db"] < 35:
        notes.append(f"snr {row['snr_db']:.1f} dB, usable, library prompts are nearer 60")
    return notes


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("paths", nargs="+")
    args = parser.parse_args()
    failed = 0
    for raw in args.paths:
        path = Path(raw)
        row = measure(path)
        notes = verdict(row)
        flag = "KEEP" if not notes else "HOLD"
        if notes:
            failed += 1
        print(
            f"{flag}  {row['seconds']:5.1f}s  {row['sr']:5d} Hz  "
            f"rms {row['rms_db']:6.1f}  snr {row['snr_db']:5.1f}  "
            f"tail {row['late_ratio']:.2f}  {path.name}"
        )
        for note in notes:
            print(f"      {note}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
