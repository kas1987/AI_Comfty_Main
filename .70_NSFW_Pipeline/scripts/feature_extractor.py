"""feature_extractor.py — Parse generation params into atomic (type, value) feature tuples."""

from __future__ import annotations

import json
import re
from typing import Any

QUALITY_TAGS = {
    "score_9",
    "score_8_up",
    "score_7_up",
    "source_real",
    "nsfw",
    "rating:explicit",
    "score_1-6",
    "worst_quality",
    "low_quality",
    "bad_anatomy",
    "extra_limbs",
    "watermark",
    "logo",
}
CFG_BUCKETS = [
    (0, 4, "0-4"),
    (4, 5, "4-5"),
    (5, 6, "5.0-6.0"),
    (6, 7, "6.0-7.0"),
    (7, 8, "7.0-8.0"),
    (8, 20, "8+"),
]
STEP_BUCKETS = [
    (0, 8, "1-8"),
    (8, 15, "8-12"),
    (15, 25, "15-25"),
    (25, 40, "25-35"),
    (40, 999, "40+"),
]
WEIGHT_BUCKETS = [
    (0, 0.3, "0.0-0.3"),
    (0.3, 0.5, "0.3-0.5"),
    (0.5, 0.65, "0.5-0.65"),
    (0.65, 0.8, "0.65-0.8"),
    (0.8, 2.0, "0.8+"),
]


def bucket_cfg(v: float) -> str:
    for lo, hi, label in CFG_BUCKETS:
        if lo <= v < hi:
            return label
    return "8+"


def bucket_steps(v: int) -> str:
    for lo, hi, label in STEP_BUCKETS:
        if lo <= v < hi:
            return label
    return "40+"


def bucket_weight(w: float) -> str:
    for lo, hi, label in WEIGHT_BUCKETS:
        if lo <= w < hi:
            return label
    return "0.8+"


def parse_tags(prompt: str) -> list[str]:
    """Extract meaningful tags from prompt, stripping weight syntax like (tag:1.3)."""
    tags = []
    for part in prompt.split(","):
        part = part.strip()
        # strip outer parens and :weight suffix
        part = re.sub(r"^\(+", "", part)
        part = re.sub(r":[0-9.]+\)+$", "", part)
        part = re.sub(r"\)+$", "", part).strip().lower()
        if (
            len(part) >= 3
            and part not in QUALITY_TAGS
            and not part.startswith("score_")
        ):
            tags.append(part)
    return tags


def extract_features(run: dict[str, Any]) -> list[tuple[str, str]]:
    """Return list of (feature_type, feature_value) for a generation run dict."""
    features: list[tuple[str, str]] = []

    if run.get("checkpoint"):
        from pathlib import Path

        features.append(("checkpoint", Path(run["checkpoint"]).name))

    lora_stack = run.get("lora_stack") or []
    if isinstance(lora_stack, str):
        try:
            lora_stack = json.loads(lora_stack)
        except Exception:
            lora_stack = []

    for entry in lora_stack:
        if isinstance(entry, str):
            features.append(("lora", entry))
        elif isinstance(entry, dict):
            name = entry.get("name", "")
            if name:
                features.append(("lora", name))
            w = entry.get("weight_model") or entry.get("strength_model")
            if w is not None and name:
                features.append(("lora_weight", f"{name}:{bucket_weight(float(w))}"))

    if run.get("act"):
        features.append(("act", run["act"]))

    if run.get("cfg_scale") is not None:
        features.append(("cfg_bucket", bucket_cfg(float(run["cfg_scale"]))))

    if run.get("sampler"):
        features.append(("sampler", run["sampler"]))

    if run.get("steps") is not None:
        features.append(("steps_bucket", bucket_steps(int(run["steps"]))))

    for tag in parse_tags(run.get("positive_prompt") or ""):
        features.append(("tag", tag))

    return features
