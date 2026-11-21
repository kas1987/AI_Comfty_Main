"""
scorer.py — LMStudio → Ollama vision → metadata fallback scorer chain.
"""

from __future__ import annotations

import base64
import json
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

# Act baselines for metadata fallback (overall score 0-10)
ACT_BASELINES: dict[str, float] = {
    "dap": 7.5,
    "dap_side": 7.5,
    "anal": 7.0,
    "doggy": 7.0,
    "missionary": 6.5,
    "cowgirl": 6.5,
    "blowjob": 6.5,
    "titjob": 6.0,
    "creampie": 6.0,
    "facial": 7.0,
}

SCORING_PROMPT = (
    "Rate this AI-generated explicit image on these dimensions. "
    "Respond ONLY with valid JSON, no markdown:\n"
    '{"act_clarity": <0-10>, "anatomy": <0-10>, '
    '"prompt_adherence": <0-10>, "overall": <0-10>, "notes": "<one line>"}'
)


@dataclass
class ScoreResult:
    scorer_type: str  # "lmstudio" | "ollama" | "metadata"
    score_value: float  # 0-10
    confidence: str  # "high" | "medium" | "low"
    rationale: str
    dimensions: dict = field(default_factory=dict)
    model_used: str = ""

    @property
    def letter_grade(self) -> str:
        v = self.score_value
        if v >= 9:
            return "S+"
        if v >= 8:
            return "S"
        if v >= 7:
            return "B+"
        if v >= 6:
            return "B"
        return "F"


def _http_get(url: str, timeout: int = 3) -> dict | None:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return json.loads(r.read())
    except Exception:
        return None


def _http_post(url: str, payload: dict, timeout: int = 120) -> dict | None:
    data = json.dumps(payload).encode()
    req = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())
    except Exception:
        return None


def _detect_lmstudio(url: str) -> str | None:
    """Prefer vlm-instruct / Qwen3-VL abliterated if LM Studio is running."""
    data = _http_get(f"{url}/v1/models")
    if not data:
        return None
    models = [m["id"] for m in data.get("data", [])]
    prefer = (
        "vlm-instruct",
        "vlm-caption",
        "qwen3-vl-8b-instruct-abliterated-v2",
        "qwen3-vl-8b-abliterated-caption-it",
    )
    for p in prefer:
        for m in models:
            if m == p or p in m.lower():
                return m
    return models[0] if models else None


def _detect_ollama_vision(url: str) -> str | None:
    """Return first vision model name from Ollama, or None."""
    data = _http_get(f"{url}/api/tags")
    if not data:
        return None
    vision_keywords = ("llava", "bakllava", "vision", "vl")
    for m in data.get("models", []):
        name = m.get("name", "").lower()
        if any(k in name for k in vision_keywords):
            return m["name"]
    return None


def pick_scorer(lmstudio_url: str, ollama_url: str, priority: list[str]) -> str:
    """Return the first available scorer name from priority list."""
    for s in priority:
        if s == "lmstudio" and _detect_lmstudio(lmstudio_url):
            return "lmstudio"
        if s == "ollama" and _detect_ollama_vision(ollama_url):
            return "ollama"
        if s == "metadata":
            return "metadata"
    return "metadata"


def _encode_image(path: Path) -> str:
    return base64.b64encode(path.read_bytes()).decode()


def _parse_score_json(raw: str) -> dict:
    """Extract JSON from response, stripping markdown fences if present."""
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    return json.loads(raw.strip())


def score_with_lmstudio(img_path: Path, url: str, model: str) -> ScoreResult:
    payload = {
        "model": model,
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/png;base64,{_encode_image(img_path)}"
                        },
                    },
                    {"type": "text", "text": SCORING_PROMPT},
                ],
            }
        ],
        "temperature": 0.1,
    }
    resp = _http_post(f"{url}/v1/chat/completions", payload)
    if not resp:
        raise RuntimeError("LMStudio request failed")
    content = resp["choices"][0]["message"]["content"]
    dims = _parse_score_json(content)
    return ScoreResult(
        scorer_type="lmstudio",
        model_used=model,
        score_value=float(dims.get("overall", 5.0)),
        confidence="high",
        rationale=dims.get("notes", ""),
        dimensions=dims,
    )


def score_with_ollama(img_path: Path, url: str, model: str) -> ScoreResult:
    payload = {
        "model": model,
        "prompt": SCORING_PROMPT,
        "images": [_encode_image(img_path)],
        "stream": False,
    }
    resp = _http_post(f"{url}/api/generate", payload)
    if not resp:
        raise RuntimeError("Ollama request failed")
    dims = _parse_score_json(resp.get("response", "{}"))
    return ScoreResult(
        scorer_type="ollama",
        model_used=model,
        score_value=float(dims.get("overall", 5.0)),
        confidence="medium",
        rationale=dims.get("notes", ""),
        dimensions=dims,
    )


def score_metadata(img_path: Path) -> ScoreResult:
    """CPU-only score from filename pattern + act baselines."""
    stem = img_path.stem.lower()
    act = stem.split("_s")[0] if "_s" in stem else stem.split("_")[0]
    score = ACT_BASELINES.get(act, 5.0)
    return ScoreResult(
        scorer_type="metadata",
        score_value=score,
        confidence="low",
        rationale=f"act_baseline:{act}={score}",
        dimensions={"act": act},
    )


def score_image(
    img_path: Path, scorer: str, lmstudio_url: str, ollama_url: str
) -> ScoreResult:
    """Score one image with the given scorer. Falls back to metadata on error."""
    try:
        if scorer == "lmstudio":
            model = _detect_lmstudio(lmstudio_url) or ""
            return score_with_lmstudio(img_path, lmstudio_url, model)
        if scorer == "ollama":
            model = _detect_ollama_vision(ollama_url) or ""
            return score_with_ollama(img_path, ollama_url, model)
    except Exception as e:
        print(f"  [{scorer}] error on {img_path.name}: {e} — falling back to metadata")
    return score_metadata(img_path)
