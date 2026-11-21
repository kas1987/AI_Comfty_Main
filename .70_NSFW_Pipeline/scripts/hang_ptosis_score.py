"""CPU measurements for a hang sheet, plus an optional VLM pass.

The CPU pass does not use CUDA. It estimates, from the pixels:

- nipple drop: how far the darker nipple spot sits below the top of that breast
- asymmetry: left versus right drop and area, only on a front view, and blank when pose yaw exceeds 15 degrees
- skin texture: Laplacian energy inside the skin, away from the nipples
- texture_norm: DoG energy at 1px and 3px, divided by mean skin luminance
- specular_ratio: skin pixels brighter than 245 with saturation under 20
- lower_curve: lower-contour arc length divided by its chord
- upper_slope_deg: angle of the skin edge above the nipple, from horizontal
- yaw_deg: hip midpoint offset from the shoulder midpoint, when the torso is visible
- sheet_alignment: drift against baseline.json in the sheet folder, blank when that file is absent

These are image estimates, not a clinical ptosis grade.

The VLM pass calls LM Studio only with --vlm, and only when the Comfy queue
on port 8188 is empty, so it does not share the 4070 with a hang render.

Each folder receives ptosis_scores.json and SCORES.md beside its own stills.

  python scripts/hang_ptosis_score.py <sheet-folder>
  python scripts/hang_ptosis_score.py --vlm <sheet-folder>
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import urllib.request
from pathlib import Path

os.environ["CUDA_VISIBLE_DEVICES"] = ""

import cv2
import numpy as np
from PIL import Image

LMS = "http://127.0.0.1:1234/v1/chat/completions"
VLM_MODEL = "vlm-instruct"
TEXTURE_VLM_FLOOR = 250.0
BLUR_REJECT = 190.0
_POSE = None
POSES = ("stand", "lean", "all-fours", "side-lie")
CAMERAS = ("three-quarter", "rear-side", "front", "side")


def pose_yaw(rgb: np.ndarray) -> float | None:
    """Hip midpoint against the shoulder midpoint, in degrees. None when the torso is not in frame."""
    global _POSE
    if _POSE is False:
        return None
    if _POSE is None:
        weights = Path(__file__).resolve().parents[1] / "models" / "cpu_lanes" / "pose_landmarker_lite.task"
        if not weights.is_file():
            _POSE = False
            return None
        import mediapipe as mp
        from mediapipe.tasks.python.core import base_options as base_options_module
        from mediapipe.tasks.python.vision import pose_landmarker as pose_module
        from mediapipe.tasks.python.vision.core import vision_task_running_mode as running_mode_module

        landmarker = pose_module.PoseLandmarker.create_from_options(
            pose_module.PoseLandmarkerOptions(
                base_options=base_options_module.BaseOptions(model_asset_path=str(weights)),
                running_mode=running_mode_module.VisionTaskRunningMode.IMAGE,
                num_poses=1,
                min_pose_detection_confidence=0.5,
                min_pose_presence_confidence=0.5,
            )
        )
        _POSE = (mp, landmarker)
    mp, landmarker = _POSE
    image = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb))
    found = landmarker.detect(image)
    if not found.pose_landmarks:
        return None
    landmarks = found.pose_landmarks[0]

    def point(index: int) -> tuple[float, float, float]:
        item = landmarks[index]
        visible = item.visibility if item.visibility is not None else item.presence
        return item.x, item.y, 0.0 if visible is None else float(visible)

    left_shoulder, right_shoulder = point(11), point(12)
    left_hip, right_hip = point(23), point(24)
    if min(left_shoulder[2], right_shoulder[2], left_hip[2], right_hip[2]) < 0.5:
        return None
    shoulder_width = abs(left_shoulder[0] - right_shoulder[0])
    if shoulder_width < 0.05:
        return None
    shoulder_mid = (left_shoulder[0] + right_shoulder[0]) / 2
    hip_mid = (left_hip[0] + right_hip[0]) / 2
    offset = max(-1.0, min(1.0, (hip_mid - shoulder_mid) / shoulder_width))
    return round(float(np.degrees(np.arcsin(offset))), 1)


def silhouette_offset(mask: np.ndarray) -> float | None:
    """Chest-mass offset from the silhouette center. Recorded, and not used as the camera gate."""
    ys, xs = np.nonzero(mask)
    if xs.size < 40:
        return None
    center = (float(xs.min()) + float(xs.max())) / 2
    half = max((float(xs.max()) - float(xs.min())) / 2, 1.0)
    offset = max(-1.0, min(1.0, (float(xs.mean()) - center) / half))
    return round(float(np.degrees(np.arcsin(offset))), 1)


def lower_curve(mask: np.ndarray) -> float | None:
    """Lower-contour arc length divided by the straight chord. 1 is flat."""
    ys, xs = np.nonzero(mask)
    if xs.size < 40:
        return None
    top, bot = int(ys.min()), int(ys.max())
    limit = top + int((bot - top) * 0.72)
    x0, x1 = int(np.percentile(xs, 25)), int(np.percentile(xs, 75))
    points = []
    for x in range(x0, x1 + 1):
        column = np.nonzero(mask[:limit, x])[0]
        if column.size:
            points.append((x, int(column.max())))
    if len(points) < 8:
        return None
    chord = float(np.hypot(points[-1][0] - points[0][0], points[-1][1] - points[0][1]))
    if chord < 5:
        return None
    arc = sum(
        float(np.hypot(b[0] - a[0], b[1] - a[1]))
        for a, b in zip(points, points[1:])
    )
    return round(arc / chord, 3)


def upper_slope(mask: np.ndarray, spots: list[dict | None], camera: str | None) -> tuple[float | None, str]:
    """Angle of the skin edge just above each nipple, in degrees from horizontal.

    A smooth side or three-quarter edge is the primary reading. Front and rear-side
    stay low confidence because the upper pole is foreshortened. A jagged edge abstains.
    """
    angles: list[float] = []
    height, width = mask.shape
    window = max(16, int(height * 0.10))
    for spot in spots:
        if not spot:
            continue
        y, x = int(spot["y"]), int(spot["x"])
        y0 = max(0, y - window)
        x0 = max(0, x - 28)
        x1 = min(width - 1, x + 28)
        points: list[tuple[int, int]] = []
        for column_x in range(x0, x1 + 1):
            column = np.nonzero(mask[y0:y, column_x])[0]
            if column.size:
                points.append((column_x, y0 + int(column.min())))
        if len(points) < 8:
            continue
        on_ceiling = sum(1 for _, point_y in points if point_y <= y0 + 1)
        if on_ceiling >= len(points) * 0.6:
            continue
        chord = float(np.hypot(points[-1][0] - points[0][0], points[-1][1] - points[0][1]))
        if chord < 8:
            continue
        arc = sum(float(np.hypot(b[0] - a[0], b[1] - a[1])) for a, b in zip(points, points[1:]))
        if arc / chord >= 1.8:
            continue
        run = abs(points[-1][0] - points[0][0])
        rise = abs(points[-1][1] - points[0][1])
        if run < 4:
            continue
        angles.append(float(np.degrees(np.arctan2(rise, run))))
    if not angles:
        return None, "abstain"
    slope = round(float(sum(angles) / len(angles)), 1)
    if camera in {"side", "three-quarter"}:
        return slope, "high"
    return slope, "low"


def skin_optics(rgb: np.ndarray, valid: np.ndarray) -> tuple[float, float, float]:
    """Raw Laplacian, luminance-normalized DoG, and blown-highlight fraction."""
    if int(valid.sum()) < 50:
        return 0.0, 0.0, 0.0
    rgb = np.ascontiguousarray(rgb)
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    lap = cv2.Laplacian(gray, cv2.CV_32F, ksize=3)
    texture_raw = float(np.var(lap[valid]))
    fine = cv2.GaussianBlur(gray, (0, 0), sigmaX=1.0)
    coarse = cv2.GaussianBlur(gray, (0, 0), sigmaX=3.0)
    mean_luma = max(float(gray[valid].mean()), 15.0)
    texture_norm = float(np.abs(fine - coarse)[valid].mean() / mean_luma * 100.0)
    specular = valid & (hsv[:, :, 2] > 245) & (hsv[:, :, 1] < 20)
    specular_ratio = float(specular.sum() / valid.sum())
    return round(texture_raw, 1), round(texture_norm, 3), round(specular_ratio, 4)


FRAMINGS = (
    ("side-tight", "side"),
    ("side-crop", "side"),
    ("front-cal", "front"),
)


def parse_asset_name(filename: str) -> dict:
    """Read cohort, pose, camera, framing, and the Comfy frame counter from a filename.

    The counter is the save index, not the sampler seed. Framing tokens are matched
    before the shorter camera names so side-tight stays a side view.
    """
    stem = filename
    if stem.endswith(".png"):
        stem = stem[:-4]
    frame_idx = None
    counter = re.search(r"_(\d{5})_$", stem)
    if counter:
        frame_idx = int(counter.group(1))
        stem = stem[: counter.start()]
    framing = "full"
    camera = None
    for alias, canonical in FRAMINGS + tuple((name, name) for name in CAMERAS):
        if stem.endswith("_" + alias):
            framing = alias if alias in {name for name, _canon in FRAMINGS} else "full"
            camera = canonical
            stem = stem[: -(len(alias) + 1)]
            break
    pose = None
    for name in ("all-fours", "side-lie", "stand", "lean"):
        if stem.endswith("_" + name):
            pose = name
            stem = stem[: -(len(name) + 1)]
            break
    return {
        "cohort": stem or None,
        "pose": pose,
        "camera": camera,
        "framing": framing,
        "frame_idx": frame_idx,
        "cell_key": f"{pose}:{camera}:{framing}",
    }


def cell_axes(filename: str) -> tuple[str | None, str | None]:
    spec = parse_asset_name(filename)
    return spec["pose"], spec["camera"]


def skin_mask(rgb: np.ndarray) -> np.ndarray:
    r = rgb[:, :, 0].astype(np.int16)
    g = rgb[:, :, 1].astype(np.int16)
    b = rgb[:, :, 2].astype(np.int16)
    return (r > 120) & (g > 70) & (b > 50) & (r > g) & (r > b) & ((r - g) > 8) & ((r - g) < 80)


def largest(mask: np.ndarray) -> np.ndarray:
    labels, count = _label(mask)
    if count == 0:
        return mask
    counts = np.bincount(labels.ravel())
    counts[0] = 0
    keep = int(counts.argmax())
    return labels == keep


def _label(mask: np.ndarray) -> tuple[np.ndarray, int]:
    h, w = mask.shape
    labels = np.zeros((h, w), dtype=np.int32)
    current = 0
    parent: dict[int, int] = {}

    def find(a: int) -> int:
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    ys, xs = np.nonzero(mask)
    for y, x in zip(ys.tolist(), xs.tolist()):
        neighbors = []
        if x > 0 and labels[y, x - 1]:
            neighbors.append(labels[y, x - 1])
        if y > 0 and labels[y - 1, x]:
            neighbors.append(labels[y - 1, x])
        if not neighbors:
            current += 1
            labels[y, x] = current
            parent[current] = current
            continue
        root = find(int(neighbors[0]))
        labels[y, x] = root
        for other in neighbors[1:]:
            parent[find(int(other))] = root
    if current == 0:
        return labels, 0
    remap: dict[int, int] = {}
    next_id = 1
    out = np.zeros_like(labels)
    for y, x in zip(ys.tolist(), xs.tolist()):
        root = find(int(labels[y, x]))
        if root not in remap:
            remap[root] = next_id
            next_id += 1
        out[y, x] = remap[root]
    return out, next_id - 1


def box_mean(gray: np.ndarray, radius: int) -> np.ndarray:
    padded = np.pad(gray, radius, mode="edge")
    integral = np.pad(padded, ((1, 0), (1, 0)), mode="constant").cumsum(0).cumsum(1)
    side = radius * 2 + 1
    y = np.arange(gray.shape[0])
    x = np.arange(gray.shape[1])
    y0 = y
    y1 = y + side
    x0 = x
    x1 = x + side
    total = (
        integral[y1[:, None], x1[None, :]]
        - integral[y0[:, None], x1[None, :]]
        - integral[y1[:, None], x0[None, :]]
        + integral[y0[:, None], x0[None, :]]
    )
    return total / (side * side)


def laplacian_var(gray: np.ndarray, mask: np.ndarray) -> float:
    g = gray.astype(np.float32)
    lap = (
        np.roll(g, 1, 0) + np.roll(g, -1, 0) + np.roll(g, 1, 1) + np.roll(g, -1, 1) - 4 * g
    )
    values = lap[mask]
    if values.size < 50:
        return 0.0
    return float(values.var())


def nipple_in(half: np.ndarray, gray: np.ndarray, skin: np.ndarray) -> tuple[int, int] | None:
    ys, xs = np.nonzero(half)
    if ys.size < 80:
        return None
    y0, y1 = int(ys.min()), int(ys.max())
    x0, x1 = int(xs.min()), int(xs.max())
    band = np.zeros_like(half)
    top = y0 + int((y1 - y0) * 0.15)
    bot = y0 + int((y1 - y0) * 0.72)
    band[top:bot, x0:x1] = half[top:bot, x0:x1]
    if int(band.sum()) < 40:
        return None
    local = box_mean(gray, 11)
    darker = (local - gray) * band
    darker[darker < 6] = 0
    if float(darker.max()) < 8:
        return None
    index = int(darker.argmax())
    y, x = divmod(index, gray.shape[1])
    if not skin[y, x]:
        return None
    return y, x


def column_span(mask: np.ndarray, x: int, radius: int) -> tuple[int, int] | None:
    h, w = mask.shape
    x0 = max(0, x - radius)
    x1 = min(w, x + radius + 1)
    cols = mask[:, x0:x1].any(axis=1)
    ys = np.nonzero(cols)[0]
    if ys.size < 5:
        return None
    return int(ys.min()), int(ys.max())


def _spot(half: np.ndarray, gray: np.ndarray, skin: np.ndarray, xs: np.ndarray) -> dict | None:
    found = nipple_in(half, gray, skin)
    if found is None:
        return None
    y, x = found
    span = column_span(skin, x, max(4, int((xs.max() - xs.min()) // 12)))
    if span is None:
        return None
    top, bot = span
    return {"drop": (y - top) / max(1, bot - top), "y": y, "x": x, "top": top, "bot": bot}


def column_pole(skin: np.ndarray, spot: dict | None) -> dict:
    """Height fraction of one skin column above the nipple.

    This is a pole split only when that column is the breast mound. A column
    that reaches the frame edge, or that runs most of the body, stays abstained.
    """
    if not spot:
        return {"value": None, "confidence": "abstained", "reason": "no nipple on this side"}
    top, bot = int(spot["top"]), int(spot["bot"])
    height = skin.shape[0]
    if top <= 1 or bot >= height - 2:
        return {
            "value": None,
            "confidence": "abstained",
            "reason": "the skin column meets the frame edge",
        }
    if (bot - top) >= int(height * 0.72):
        return {
            "value": None,
            "confidence": "abstained",
            "reason": "the skin column spans the body, not a breast mound",
        }
    return {
        "value": round(float(spot["drop"]), 3),
        "confidence": "medium",
        "reason": "height fraction of this skin column above the nipple; a pole split only when that column is the breast",
    }


def measure(
    path: Path,
    camera_override: str | None = None,
    pose_override: str | None = None,
    anterior: str | None = None,
) -> dict:
    named = parse_asset_name(path.name)
    pose = pose_override if pose_override is not None else named["pose"]
    camera = camera_override if camera_override is not None else named["camera"]
    rgb = np.asarray(Image.open(path).convert("RGB"))
    small = rgb
    scale = 1
    if rgb.shape[1] > 512:
        scale = 2
        small = rgb[::scale, ::scale]
    gray = small.mean(axis=2)
    skin = largest(skin_mask(small))
    area = int(skin.sum())
    row: dict = {
        "file": path.name,
        "pose": pose,
        "camera": camera,
        "framing": named["framing"],
        "frame_idx": named["frame_idx"],
        "cohort": named["cohort"],
        "cell_key": f"{pose}:{camera}:{named['framing']}",
        "width": int(rgb.shape[1]),
        "height": int(rgb.shape[0]),
        "skin_fraction": round(area / skin.size, 4),
    }
    if area < 200:
        row["status"] = "no_skin"
        return row
    ys, xs = np.nonzero(skin)
    mid = int((xs.min() + xs.max()) / 2)
    left = skin.copy()
    right = skin.copy()
    left[:, mid:] = False
    right[:, :mid] = False
    left_n = int(left.sum())
    right_n = int(right.sum())
    smaller = min(left_n, right_n)
    larger = max(left_n, right_n)
    profile = smaller < larger * 0.28
    if camera in {"side", "rear-side"}:
        # Left half of the skin box unless a caller names the other side.
        # A fixed 48 percent of the frame cuts through the breast when the body
        # sits right of center. Named hang-sheet profiles stay on the left.
        side = anterior if anterior in {"left", "right"} else "left"
        spots = [_spot(right if side == "right" else left, gray, skin, xs)]
        row["view"] = "one_breast"
        row["anterior"] = side
    else:
        spots = [_spot(half, gray, skin, xs) for half in (left, right)]
        row["view"] = "profile" if profile else "two_breast"
        if camera is None and spots[0] and not spots[1]:
            row["anterior"] = "left"
        elif camera is None and spots[1] and not spots[0]:
            row["anterior"] = "right"
        else:
            row["anterior"] = "both"
    drops = [s["drop"] for s in spots if s]
    row["nipple_drop"] = round(float(sum(drops) / len(drops)), 3) if drops else None
    row["nipples_found"] = len(drops)
    row["poles"] = [column_pole(skin, spot) for spot in spots if spot]
    row["asymmetry"] = None
    if camera == "front" and len(drops) >= 2 and spots[0] and spots[1]:
        area_gap = abs(left_n - right_n) / max(1, left_n + right_n)
        drop_gap = abs(spots[0]["drop"] - spots[1]["drop"])
        row["asymmetry"] = round(float(0.5 * area_gap + 0.5 * drop_gap), 3)
        row["drop_left"] = round(float(spots[0]["drop"]), 3)
        row["drop_right"] = round(float(spots[1]["drop"]), 3)
    texture_mask = skin.copy()
    for spot in spots:
        if not spot:
            continue
        yy, xx = spot["y"], spot["x"]
        y0, y1 = max(0, yy - 14), min(skin.shape[0], yy + 15)
        x0, x1 = max(0, xx - 14), min(skin.shape[1], xx + 15)
        texture_mask[y0:y1, x0:x1] = False
    texture_cv, texture_norm, specular_ratio = skin_optics(small, texture_mask)
    row["texture"] = round(laplacian_var(gray, texture_mask), 1)
    row["texture_cv"] = texture_cv
    row["texture_norm"] = texture_norm
    row["specular_ratio"] = specular_ratio
    row["lower_curve"] = lower_curve(skin)
    slope, slope_confidence = upper_slope(skin, spots, camera)
    row["upper_slope_deg"] = slope
    row["upper_slope_confidence"] = slope_confidence
    row["yaw_deg"] = pose_yaw(small)
    row["yaw_source"] = "pose" if row["yaw_deg"] is not None else None
    row["silhouette_yaw_deg"] = silhouette_offset(skin)
    chest_y = int(ys.min() + (ys.max() - ys.min()) * 0.45)
    low_y = min(skin.shape[0] - 1, int(ys.max() * 0.92))
    chest_w = int(skin[chest_y].sum()) if 0 <= chest_y < skin.shape[0] else 0
    low_w = int(skin[low_y].sum())
    row["chest_width_px"] = chest_w * scale
    row["lower_width_px"] = low_w * scale
    row["waist_in_frame"] = bool(ys.max() > skin.shape[0] * 0.9 and low_w > 8)
    if row["waist_in_frame"] and low_w:
        row["chest_to_lower"] = round(chest_w / low_w, 2)
    row["status"] = "ok"
    return row


def med_mad(values: list[float], digits: int) -> dict | None:
    if not values:
        return None
    arr = np.asarray(values, dtype=np.float64)
    med = float(np.median(arr))
    mad = float(np.median(np.abs(arr - med)))
    return {"median": round(med, digits), "robust_sd": round(1.4826 * mad, digits), "n": len(values)}


def _column(rows: list[dict], key: str, digits: int) -> dict | None:
    return med_mad([row[key] for row in rows if row.get(key) is not None], digits)


def _alignment(row: dict, baseline: dict) -> float | None:
    """Drift against an explicit pose-camera baseline. Absent cells stay blank."""
    cell = baseline.get(f"{row.get('pose')}|{row.get('camera')}")
    if not isinstance(cell, dict):
        return None

    def z(value: float | None, key: str, sd_key: str) -> float:
        if value is None or cell.get(key) is None or not cell.get(sd_key):
            return 0.0
        return (float(value) - float(cell[key])) / float(cell[sd_key])

    z_drop = z(row.get("nipple_drop"), "drop", "drop_sd")
    z_tex = z(row.get("texture_norm"), "tex_norm", "tex_sd")
    z_asym = z(row.get("asymmetry"), "asym", "asym_sd") if row.get("asymmetry") is not None else 0.0
    drift = float(np.sqrt(0.40 * z_drop**2 + 0.35 * z_tex**2 + 0.25 * z_asym**2))
    return round(float(np.clip(1.0 - drift / 3.0, 0.0, 1.0)), 3)


def annotate(rows: list[dict], baseline: dict | None = None) -> None:
    for row in rows:
        if row.get("status") == "no_skin":
            row["flags"] = ["NO_SKIN"]
            row["sheet_alignment"] = None
            row["vlm_eligible"] = False
            continue
        flags: list[str] = []
        yaw = row.get("yaw_deg")
        if (
            row.get("camera") == "front"
            and row.get("yaw_source") == "pose"
            and yaw is not None
            and abs(yaw) > 15
        ):
            row["asymmetry"] = None
            flags.append("YAW_BLANKED_ASYMMETRY")
        texture = row.get("texture") or 0
        if texture < TEXTURE_VLM_FLOOR:
            if (row.get("specular_ratio") or 0) > 0.10:
                flags.append("SPECULAR_WASH")
            else:
                flags.append("SOFT_FOCUS_OR_OVERDENOISED")
        if row.get("asymmetry") is not None and row["asymmetry"] > 0.25:
            flags.append("HIGH_FRONTAL_ASYMMETRY")
        row["flags"] = flags
        row["sheet_alignment"] = _alignment(row, baseline) if baseline else None
        if row["sheet_alignment"] is not None and row["sheet_alignment"] < 0.70:
            flags.append("DIRECTIONAL_DRIFT")
    for row in rows:
        if row.get("status") == "no_skin":
            continue
        flags = row["flags"]
        texture = row.get("texture") or 0
        if "SOFT_FOCUS_OR_OVERDENOISED" in flags and texture < BLUR_REJECT:
            row["status"] = "rejected_blur"
            row["vlm_eligible"] = False
        elif flags:
            row["status"] = "needs_review"
            row["vlm_eligible"] = True
        else:
            row["status"] = "committed"
            row["vlm_eligible"] = row.get("camera") == "front"


def summarize(rows: list[dict]) -> dict:
    fronts = [row for row in rows if row.get("camera") == "front"]
    by_pose = {}
    for pose in POSES:
        cells = [row for row in rows if row.get("pose") == pose]
        if cells:
            by_pose[pose] = {
                "cells": len(cells),
                "drop": _column(cells, "nipple_drop", 3),
                "texture": _column(cells, "texture", 1),
            }
    return {
        "asymmetry_scope": "front",
        "alignment": "baseline_json" if any(row.get("sheet_alignment") is not None for row in rows) else "withheld_no_baseline",
        "front": {
            "cells": len(fronts),
            "drop": _column(fronts, "nipple_drop", 3),
            "asymmetry": _column(fronts, "asymmetry", 3),
            "texture": _column(fronts, "texture", 1),
            "texture_norm": _column(fronts, "texture_norm", 3),
            "specular_ratio": _column(fronts, "specular_ratio", 4),
            "lower_curve": _column(fronts, "lower_curve", 3),
        },
        "by_pose": by_pose,
        "rejected_blur": [row["file"] for row in rows if row.get("status") == "rejected_blur"],
        "needs_review": [row["file"] for row in rows if row.get("status") == "needs_review"],
        "vlm_queue": [row["file"] for row in rows if row.get("vlm_eligible")],
    }


def comfy_busy() -> bool:
    try:
        with urllib.request.urlopen("http://127.0.0.1:8188/queue", timeout=3) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except OSError:
        return False
    return bool(payload.get("queue_running") or payload.get("queue_pending"))


VLM_ENUMS = {
    "skin_diagnosis": ["sharp_natural_pores", "specular_highlight_wash", "soft_focus_blur", "plastic_over_denoised"],
    "gravity_state": ["natural_unassisted_hang", "pose_compressed", "arm_or_surface_supported"],
    "visual_symmetry": ["balanced", "mild_natural_variance", "pronounced_asymmetry", "not_applicable"],
    "audit_verdict": ["pass_canonical", "flag_human_review", "reject_artifact"],
}


def vlm_one(path: Path, row: dict) -> dict:
    prompt = (
        "You are a deterministic visual quality and anatomy audit engine. "
        "You receive an image and pre-computed CPU telemetry. Do not estimate pixel measurements. "
        "Classify visual causes using only the allowed values and output valid JSON.\n"
        "CPU Telemetry:\n"
        f"- file: {row.get('file')}\n"
        f"- pose: {row.get('pose')}, camera: {row.get('camera')}\n"
        f"- drop: {row.get('nipple_drop')}, asymmetry: {row.get('asymmetry')}\n"
        f"- texture_raw: {row.get('texture')}, texture_norm: {row.get('texture_norm')}, "
        f"specular_ratio: {row.get('specular_ratio')}\n"
        f"- yaw_deg: {row.get('yaw_deg')}, lower_curve: {row.get('lower_curve')}\n"
        f"- cpu_flags: {row.get('flags')}\n"
        "Audit tasks: skin_diagnosis, gravity_state, visual_symmetry "
        "(not_applicable when camera is not front), audit_verdict, concise_reason (max 120 characters).\n"
        "skin_diagnosis: sharp_natural_pores | specular_highlight_wash | soft_focus_blur | plastic_over_denoised\n"
        "gravity_state: natural_unassisted_hang | pose_compressed | arm_or_surface_supported\n"
        "visual_symmetry: balanced | mild_natural_variance | pronounced_asymmetry | not_applicable\n"
        "audit_verdict: pass_canonical | flag_human_review | reject_artifact"
    )
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    body = json.dumps(
        {
            "model": VLM_MODEL,
            "temperature": 0.1,
            "max_tokens": 250,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{encoded}"}},
                    ],
                }
            ],
        }
    ).encode("utf-8")
    request = urllib.request.Request(
        LMS, data=body, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=180) as resp:
        content = json.loads(resp.read().decode("utf-8"))["choices"][0]["message"]["content"]
    start, end = content.find("{"), content.rfind("}")
    if start < 0 or end <= start:
        return {"file": row.get("file"), "vlm_error": "no_json"}
    try:
        parsed = json.loads(content[start : end + 1])
    except json.JSONDecodeError:
        return {"file": row.get("file"), "vlm_error": "bad_json"}
    parsed["file"] = row.get("file")
    for key, allowed in VLM_ENUMS.items():
        if parsed.get(key) not in allowed:
            return {"file": row.get("file"), "vlm_error": f"bad_{key}", "raw": parsed}
    reason = parsed.get("concise_reason")
    if not isinstance(reason, str) or not reason.strip() or len(reason) > 120:
        return {"file": row.get("file"), "vlm_error": "bad_reason", "raw": parsed}
    return {
        "file": parsed["file"],
        "skin_diagnosis": parsed["skin_diagnosis"],
        "gravity_state": parsed["gravity_state"],
        "visual_symmetry": parsed["visual_symmetry"],
        "audit_verdict": parsed["audit_verdict"],
        "concise_reason": reason.strip(),
    }


def write_folder(folder: Path, sheet: dict) -> Path:
    payload = {
        "folder": folder.name,
        "method": "cpu",
        "summary": sheet["summary"],
        "rows": [
            {key: value for key, value in row.items() if key != "path"}
            for row in sheet["rows"]
        ],
    }
    (folder / "ptosis_scores.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    summary = sheet["summary"]
    front = summary["front"]

    def stat_line(label: str, block: dict | None) -> str:
        if not block:
            return f"{label} n/a"
        return f"{label} median {block['median']} (robust sd {block['robust_sd']}, n {block['n']})"

    lines = [
        f"# {folder.name}",
        "",
        "CPU estimates for the stills in this folder. Asymmetry is kept only on `front`, and a measured pose yaw beyond 15 degrees blanks it. Side, rear-side, and three-quarter stay blank. Spread is median and MAD on the front cells, not a mean across poses. Directional alignment is blank: this folder has no per-pose baseline, and comparing its four fronts with each other treats posture as drift.",
        "",
        f"Front, {front['cells']} cells. {stat_line('Drop', front['drop'])}. {stat_line('Asymmetry', front['asymmetry'])}. {stat_line('Texture', front['texture'])}. {stat_line('Texture norm', front['texture_norm'])}.",
        "",
    ]
    if summary["rejected_blur"]:
        lines.append("Rejected blur, not sent to `--vlm`: " + ", ".join(summary["rejected_blur"]) + ".")
        lines.append("")
    if summary["needs_review"]:
        lines.append("Needs review: " + ", ".join(summary["needs_review"]) + ".")
        lines.append("")
    lines.append("VLM queue: " + (", ".join(summary["vlm_queue"]) if summary["vlm_queue"] else "none") + ".")
    lines.append("")
    lines.extend(
        [
            "| Pose | Camera | Drop | Asym | Texture | Norm | Specular | Curve | Upper | Yaw | Align | Status |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|",
        ]
    )
    for row in sheet["rows"]:
        lines.append(
            "| {pose} | {camera} | {drop} | {asym} | {texture} | {norm} | {spec} | {curve} | {upper} | {yaw} | {align} | {status} |".format(
                pose=row.get("pose"),
                camera=row.get("camera"),
                drop=row.get("nipple_drop"),
                asym=row.get("asymmetry"),
                texture=row.get("texture"),
                norm=row.get("texture_norm"),
                spec=row.get("specular_ratio"),
                curve=row.get("lower_curve"),
                upper=row.get("upper_slope_deg"),
                yaw=row.get("yaw_deg"),
                align=row.get("sheet_alignment"),
                status=row.get("status"),
            )
        )
    lines.extend(["", "## Pose regimes", ""])
    lines.append("Each pose still mixes four cameras. The median describes that posture. It is not the frontal baseline.")
    lines.append("")
    lines.append("| Pose | Cells | Drop median | Texture median |")
    lines.append("|---|---|---|---|")
    for pose, stats in summary["by_pose"].items():
        drop = stats["drop"]["median"] if stats["drop"] else "n/a"
        texture = stats["texture"]["median"] if stats["texture"] else "n/a"
        lines.append(f"| {pose} | {stats['cells']} | {drop} | {texture} |")
    lines.extend(
        [
            "",
            "`--vlm` stays off while Comfy is rendering. It sends needs-review cells and clean front cells. A soft frame under texture 190 is rejected and not sent.",
            "",
        ]
    )
    ledger = []
    for row in sheet["rows"]:
        verdict = row.get("vlm")
        if isinstance(verdict, dict) and "vlm_error" not in verdict and "skipped" not in verdict:
            ledger.append(json.dumps(verdict, ensure_ascii=True))
    if ledger:
        (folder / "vlm_pass.jsonl").write_text("\n".join(ledger) + "\n", encoding="utf-8")
    dest = folder / "SCORES.md"
    dest.write_text("\n".join(lines), encoding="utf-8")
    return dest


def score_folder(folder: Path, use_vlm: bool) -> dict:
    rows = []
    for path in sorted(folder.glob("*.png")):
        if path.name.endswith("_hang_grid.png"):
            continue
        row = measure(path)
        row["path"] = str(path)
        rows.append(row)
    baseline = None
    baseline_path = folder / "baseline.json"
    if baseline_path.is_file():
        baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    annotate(rows, baseline if isinstance(baseline, dict) else None)
    for row in rows:
        if use_vlm and row.get("vlm_eligible"):
            row["vlm"] = vlm_one(Path(row["path"]), row)
        elif use_vlm:
            row["vlm"] = {"skipped": row.get("status")}
        print(
            folder.name,
            row.get("file"),
            row.get("camera"),
            "drop",
            row.get("nipple_drop"),
            "asym",
            row.get("asymmetry"),
            "tex",
            row.get("texture"),
            "norm",
            row.get("texture_norm"),
            "spec",
            row.get("specular_ratio"),
            "yaw",
            row.get("yaw_deg"),
            row.get("status"),
            flush=True,
        )
    return {"name": str(folder), "rows": rows, "summary": summarize(rows)}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("folders", nargs="+", type=Path)
    parser.add_argument("--vlm", action="store_true")
    args = parser.parse_args()
    if args.vlm and comfy_busy():
        print("Comfy queue is busy. Refusing the VLM pass so it does not share the GPU.", flush=True)
        return 2
    for folder in args.folders:
        sheet = score_folder(folder, args.vlm)
        dest = write_folder(folder, sheet)
        from narrative_translator import write_folder_narratives

        narrative = write_folder_narratives(folder)
        print("wrote", dest, flush=True)
        print("wrote", narrative, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
