from __future__ import annotations

import base64
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

import requests

if TYPE_CHECKING:
    from comfyui_harness.db import MigaDB

OLLAMA_URL = "http://127.0.0.1:11434"
LLAVA_MODEL = "llava:latest"

LAPLACIAN_BLURRY = 50.0
LAPLACIAN_SHARP = 200.0

GRADE_BREAKPOINTS = [
    (9.0, "S"),
    (7.5, "A"),
    (6.0, "B"),
    (4.5, "C"),
    (3.0, "D"),
]


@dataclass
class ScoreResult:
    numeric_score: float
    letter_grade: str
    laplacian: float  # -1.0 = cv2 unavailable
    dimensions: dict = field(default_factory=dict)
    notes: str = ""


def _extract_json(text: str) -> dict:
    """Extract JSON from LLaVA response, handling markdown code fences (CF-3)."""
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass
    match = re.search(r"\{[^{}]+\}", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass
    return {}


def laplacian_score(png_path: Path) -> float:
    """Laplacian variance sharpness score. Returns -1.0 if cv2 unavailable."""
    try:
        import cv2  # type: ignore[import]

        img = cv2.imread(str(png_path), cv2.IMREAD_GRAYSCALE)
        if img is None:
            return -1.0
        return float(cv2.Laplacian(img, cv2.CV_64F).var())
    except ImportError:
        return -1.0


def llava_score(png_path: Path, expected_act: str, expected_ethnicity: str) -> dict:
    """
    Send PNG to llava:latest via Ollama. Returns dimension scores {0-10 each}.
    Returns {} on timeout or any failure — caller must handle graceful degradation.
    """
    img_b64 = base64.b64encode(png_path.read_bytes()).decode()
    prompt = (
        f"Score this image for NSFW generation quality. "
        f"Expected act: {expected_act}. Expected ethnicity: {expected_ethnicity}. "
        "Reply ONLY with JSON (no markdown): "
        '{"anatomy":0-10,"act_accuracy":0-10,"skin_realism":0-10,'
        '"lighting":0-10,"consistency":0-10}'
    )
    try:
        resp = requests.post(
            f"{OLLAMA_URL}/api/generate",
            json={"model": LLAVA_MODEL, "prompt": prompt, "images": [img_b64], "stream": False},
            timeout=120,
        )
        resp.raise_for_status()
        raw = resp.json().get("response", "")
        return _extract_json(raw)
    except requests.exceptions.Timeout:
        return {}
    except Exception:
        return {}


def score_to_letter(numeric: float) -> str:
    for threshold, grade in GRADE_BREAKPOINTS:
        if numeric >= threshold:
            return grade
    return "F"


def _compute_weighted_score(laplacian: float, dims: dict) -> float:
    """Laplacian 20% + LLaVA dims 80%. Blur penalty caps anatomy to 3.0 when lap < 50."""
    if not dims:
        if laplacian < 0:
            return 5.0
        lap_norm = min(laplacian / LAPLACIAN_SHARP, 1.0) * 10.0
        return round(lap_norm, 2)

    anatomy = float(dims.get("anatomy", 5.0))
    if 0 <= laplacian < LAPLACIAN_BLURRY:
        anatomy = min(anatomy, 3.0)

    dim_avg = (
        anatomy
        + float(dims.get("act_accuracy", 5.0))
        + float(dims.get("skin_realism", 5.0))
        + float(dims.get("lighting", 5.0))
        + float(dims.get("consistency", 5.0))
    ) / 5.0

    if laplacian < 0:
        return round(dim_avg, 2)

    lap_norm = min(laplacian / LAPLACIAN_SHARP, 1.0) * 10.0
    return round(0.2 * lap_norm + 0.8 * dim_avg, 2)


def score_output(
    png_path: Path,
    run_id: int,
    act: str,
    ethnicity: str,
    db: MigaDB,
) -> ScoreResult:
    """Run both scorers, write to miga.db run_scores, return ScoreResult."""
    lap = laplacian_score(png_path)
    dims = llava_score(png_path, act, ethnicity)
    notes = "llava_timeout" if not dims else ""

    numeric = _compute_weighted_score(lap, dims)
    grade = score_to_letter(numeric)

    db.insert_score(
        run_id=run_id,
        scorer="ollama",
        letter_grade=grade,
        numeric_score=numeric,
        dimensions_json=json.dumps(dims) if dims else None,
        model_used=LLAVA_MODEL,
        notes=notes or None,
    )

    return ScoreResult(
        numeric_score=numeric,
        letter_grade=grade,
        laplacian=lap,
        dimensions=dims,
        notes=notes,
    )
