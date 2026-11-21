#!/usr/bin/env python3
"""
face_taxonomy_analyzer.py — Per-model facial feature taxonomy from real images.

Uses MediaPipe (478 landmarks → geometry) + DeepFace (age/ethnicity attributes)
to build FACE_TAXONOMY.json per model, with ready-to-use ComfyUI generation tags
mapped to the nsfw-face-dynamics vocabulary.

Usage:
    python face_taxonomy_analyzer.py                     # all models, skip existing
    python face_taxonomy_analyzer.py --limit 10          # sample run
    python face_taxonomy_analyzer.py --models mia_khalifa,aletta_ocean
    python face_taxonomy_analyzer.py --force             # overwrite existing
    python face_taxonomy_analyzer.py --source pornpics   # images from pornpics/ only
    python face_taxonomy_analyzer.py --no-deepface       # geometry only (faster)

Output per model:
    {model_dir}/FACE_TAXONOMY.json
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import warnings
from datetime import date
from pathlib import Path
from typing import Optional

warnings.filterwarnings("ignore")

SCRAPED_DIR = Path(r"D:\.000_AI\scraped_models")
ATLAS_DIR = Path(r"D:\.101_Persona_Metadata_Atlas")
ACTIVE_PROFILES_DIR = ATLAS_DIR / ".01_Active_Atlas_Profiles"
FACE_MODEL = Path(r"D:\.000_AI\Models\face_landmarker.task")
INSIGHTFACE_ROOT = Path(r"D:\.000_AI\Models\insightface")
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}
MAX_IMAGES = 5       # with InsightFace crop, full-body galleries become usable
MAX_DIM = 640        # MediaPipe crop size (after face crop)
FACE_CROP_PAD = 0.40 # pad around InsightFace bbox before MediaPipe
_INSIGHTFACE_APP = None

# ── MediaPipe landmark indices (468-point face mesh) ──────────────────────────
# Reference: https://github.com/google/mediapipe/blob/master/mediapipe/modules/face_geometry/data/canonical_face_model_uv_visualization.png

# Face width anchors (lateral measurements)
LM_JAW_L       = 172   # left jaw angle
LM_JAW_R       = 397   # right jaw angle
LM_CHEEK_L     = 234   # left cheekbone prominence
LM_CHEEK_R     = 454   # right cheekbone prominence
LM_FORE_L      = 103   # left forehead
LM_FORE_R      = 332   # right forehead

# Vertical landmarks
LM_CHIN        = 152   # chin bottom
LM_NOSE_TIP    = 4     # nose tip
LM_NOSE_BASE   = 2     # nose base (between nostrils)
LM_BROW_L      = 105   # left brow inner
LM_BROW_R      = 334   # right brow inner
LM_BROW_TOP_L  = 52    # left brow peak
LM_BROW_TOP_R  = 282   # right brow peak
LM_FOREHEAD    = 10    # top of face/forehead

# Nose
LM_NOSE_L      = 64    # left alar base
LM_NOSE_R      = 294   # right alar base
LM_NOSE_BRIDGE = 6     # nose bridge

# Lips
LM_LIP_TOP     = 13    # upper lip center
LM_LIP_BOT     = 14    # lower lip center
LM_LIP_L       = 61    # left lip corner
LM_LIP_R       = 291   # right lip corner
LM_LIP_TOP_MID = 0     # top lip outer edge
LM_LIP_BOT_MID = 17    # bottom lip outer edge

# Eyes
LM_EYE_L_IN   = 133   # left eye inner corner
LM_EYE_L_OUT  = 33    # left eye outer corner
LM_EYE_L_TOP  = 159   # left eye top
LM_EYE_L_BOT  = 145   # left eye bottom
LM_EYE_R_IN   = 362   # right eye inner corner
LM_EYE_R_OUT  = 263   # right eye outer corner
LM_EYE_R_TOP  = 386   # right eye top
LM_EYE_R_BOT  = 374   # right eye bottom

# Jaw angle landmarks
LM_JAW_FRONT_L = 58   # left jaw front
LM_JAW_FRONT_R = 288  # right jaw front


# ── Helpers ───────────────────────────────────────────────────────────────────

def dist(a, b) -> float:
    return math.sqrt((a.x - b.x)**2 + (a.y - b.y)**2)


def load_image(path: Path, *, max_dim: int | None = MAX_DIM):
    """Load BGR image; optionally shrink so max side <= max_dim."""
    import cv2
    img = cv2.imread(str(path))
    if img is None:
        return None
    if max_dim is None:
        return img
    h, w = img.shape[:2]
    if max(h, w) > max_dim:
        scale = max_dim / max(h, w)
        img = cv2.resize(img, (int(w * scale), int(h * scale)))
    return img


def get_insightface_app():
    """Lazy FaceAnalysis (buffalo_l). Prefer ComfyUI-Art .venv if system insightface is broken."""
    global _INSIGHTFACE_APP
    if _INSIGHTFACE_APP is not None:
        return _INSIGHTFACE_APP
    from insightface.app import FaceAnalysis

    root = str(INSIGHTFACE_ROOT)
    # Prefer CUDA; CPU always available. ctx_id=-1 forces CPU when only CPU EP loads.
    try:
        app = FaceAnalysis(
            name="buffalo_l",
            root=root,
            providers=["CUDAExecutionProvider", "CPUExecutionProvider"],
        )
        app.prepare(ctx_id=0, det_size=(640, 640))
    except Exception:
        app = FaceAnalysis(
            name="buffalo_l",
            root=root,
            providers=["CPUExecutionProvider"],
        )
        app.prepare(ctx_id=-1, det_size=(640, 640))
    _INSIGHTFACE_APP = app
    return app


def crop_face_bgr(img, app=None, *, pad: float = FACE_CROP_PAD):
    """
    InsightFace detect → padded square-ish face crop (BGR).
    Returns (crop_bgr, meta) or (None, reason).
    """
    import cv2

    if img is None or img.size == 0:
        return None, "empty_image"
    app = app or get_insightface_app()
    faces = app.get(img)
    if not faces:
        return None, "no_face"

    # Largest face by bbox area
    face = max(faces, key=lambda f: float((f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1])))
    x1, y1, x2, y2 = [float(v) for v in face.bbox]
    bw, bh = x2 - x1, y2 - y1
    if bw < 8 or bh < 8:
        return None, "tiny_bbox"

    cx, cy = (x1 + x2) / 2.0, (y1 + y2) / 2.0
    side = max(bw, bh) * (1.0 + 2.0 * pad)
    hx, hy = side / 2.0, side / 2.0
    h, w = img.shape[:2]
    xa = max(0, int(cx - hx))
    ya = max(0, int(cy - hy))
    xb = min(w, int(cx + hx))
    yb = min(h, int(cy + hy))
    crop = img[ya:yb, xa:xb]
    if crop.size == 0:
        return None, "empty_crop"

    # Normalize crop to MAX_DIM for MediaPipe
    ch, cw = crop.shape[:2]
    if max(ch, cw) > MAX_DIM:
        scale = MAX_DIM / max(ch, cw)
        crop = cv2.resize(crop, (int(cw * scale), int(ch * scale)))

    meta = {
        "bbox": [round(x1, 1), round(y1, 1), round(x2, 1), round(y2, 1)],
        "det_score": round(float(getattr(face, "det_score", 0.0) or 0.0), 3),
        "crop_wh": [int(crop.shape[1]), int(crop.shape[0])],
    }
    return crop, meta


# ── MediaPipe geometry ────────────────────────────────────────────────────────

def get_mediapipe_detector():
    """Init MediaPipe FaceLandmarker (new task-based API, mediapipe 0.10+)."""
    from mediapipe.tasks import python as mp_python
    from mediapipe.tasks.python import vision as mp_vision
    base_opts = mp_python.BaseOptions(model_asset_path=str(FACE_MODEL))
    opts = mp_vision.FaceLandmarkerOptions(
        base_options=base_opts,
        num_faces=1,
        min_face_detection_confidence=0.35,
    )
    return mp_vision.FaceLandmarker.create_from_options(opts)


def extract_geometry(img, detector) -> Optional[dict]:
    """Run MediaPipe on one image, return raw geometry dict or None."""
    import mediapipe as mp
    import cv2
    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
    results = detector.detect(mp_img)
    if not results.face_landmarks:
        return None
    lm = results.face_landmarks[0]

    # --- Width ratios (normalised to face height) ---
    face_h = dist(lm[LM_FOREHEAD], lm[LM_CHIN])
    if face_h < 0.01:
        return None

    jaw_w   = dist(lm[LM_JAW_L],   lm[LM_JAW_R])
    cheek_w = dist(lm[LM_CHEEK_L], lm[LM_CHEEK_R])
    fore_w  = dist(lm[LM_FORE_L],  lm[LM_FORE_R])

    # Normalise widths to cheekbone width (most stable reference)
    jaw_ratio  = jaw_w  / cheek_w if cheek_w > 0 else 0
    fore_ratio = fore_w / cheek_w if cheek_w > 0 else 0
    aspect     = cheek_w / face_h if face_h > 0 else 0   # width/height

    # --- Facial thirds ---
    brow_y  = (lm[LM_BROW_L].y + lm[LM_BROW_R].y) / 2
    nose_y  = lm[LM_NOSE_TIP].y
    chin_y  = lm[LM_CHIN].y
    top_y   = lm[LM_FOREHEAD].y
    total_y = chin_y - top_y
    upper  = (brow_y - top_y)  / total_y if total_y > 0 else 0.33
    middle = (nose_y - brow_y) / total_y if total_y > 0 else 0.33
    lower  = (chin_y - nose_y) / total_y if total_y > 0 else 0.34

    # --- Jaw angle ---
    # Approximate jaw angle from jaw_angle → jaw_front → chin
    jaw_angle_deg = None
    try:
        jl = lm[LM_JAW_L];  jfl = lm[LM_JAW_FRONT_L]; ch = lm[LM_CHIN]
        v1x = jfl.x - jl.x; v1y = jfl.y - jl.y
        v2x = ch.x  - jfl.x; v2y = ch.y  - jfl.y
        cos_ = (v1x*v2x + v1y*v2y) / (math.sqrt(v1x**2+v1y**2) * math.sqrt(v2x**2+v2y**2) + 1e-9)
        jaw_angle_deg = round(math.degrees(math.acos(max(-1, min(1, cos_)))), 1)
    except Exception:
        pass

    # --- Cheekbone prominence ---
    # How much wider the cheekbones are vs the average of jaw+forehead
    cheek_vs_avg = cheek_w / ((jaw_w + fore_w) / 2) if (jaw_w + fore_w) > 0 else 1.0

    # --- Nose ---
    nose_w = dist(lm[LM_NOSE_L], lm[LM_NOSE_R])
    nose_l = dist(lm[LM_NOSE_BRIDGE], lm[LM_NOSE_BASE])
    nose_w_ratio = nose_w / cheek_w if cheek_w > 0 else 0
    nose_l_ratio = nose_l / face_h  if face_h  > 0 else 0

    # --- Lips (outer landmarks: 0=top-center, 17=bottom-center) ---
    lip_w = dist(lm[LM_LIP_L], lm[LM_LIP_R])
    lip_h = dist(lm[LM_LIP_TOP_MID], lm[LM_LIP_BOT_MID])  # outer edge top→bottom
    lip_fullness = lip_h / lip_w if lip_w > 0 else 0

    # --- Eyes ---
    eye_l_w = dist(lm[LM_EYE_L_IN],  lm[LM_EYE_L_OUT])
    eye_r_w = dist(lm[LM_EYE_R_IN],  lm[LM_EYE_R_OUT])
    eye_w   = (eye_l_w + eye_r_w) / 2
    eye_l_h = dist(lm[LM_EYE_L_TOP], lm[LM_EYE_L_BOT])
    eye_r_h = dist(lm[LM_EYE_R_TOP], lm[LM_EYE_R_BOT])
    eye_h   = (eye_l_h + eye_r_h) / 2
    eye_aspect = eye_h / eye_w if eye_w > 0 else 0
    # Inter-eye distance (inner corner to inner corner)
    inter_eye = dist(lm[LM_EYE_L_IN], lm[LM_EYE_R_IN])
    eye_spacing_ratio = inter_eye / (eye_l_w + eye_r_w) if (eye_l_w + eye_r_w) > 0 else 0.5
    # Canthal tilt: outer vs inner corner vertical
    l_tilt = lm[LM_EYE_L_IN].y - lm[LM_EYE_L_OUT].y
    r_tilt = lm[LM_EYE_R_OUT].y - lm[LM_EYE_R_IN].y
    canthal_tilt = ((l_tilt + r_tilt) / 2) / face_h if face_h > 0 else 0

    # --- Brow ---
    brow_arch = (lm[LM_BROW_TOP_L].y + lm[LM_BROW_TOP_R].y) / 2
    brow_height = (brow_arch - top_y) / total_y if total_y > 0 else 0.25

    return {
        "jaw_ratio":        round(jaw_ratio, 4),
        "fore_ratio":       round(fore_ratio, 4),
        "aspect":           round(aspect, 4),
        "jaw_angle_deg":    jaw_angle_deg,
        "cheek_vs_avg":     round(cheek_vs_avg, 4),
        "upper":            round(upper, 4),
        "middle":           round(middle, 4),
        "lower":            round(lower, 4),
        "nose_w_ratio":     round(nose_w_ratio, 4),
        "nose_l_ratio":     round(nose_l_ratio, 4),
        "lip_fullness":     round(lip_fullness, 4),
        "eye_aspect":       round(eye_aspect, 4),
        "eye_spacing_ratio":round(eye_spacing_ratio, 4),
        "canthal_tilt":     round(canthal_tilt, 5),
        "brow_height":      round(brow_height, 4),
    }


# ── Collection-calibrated thresholds (percentile-based, n=1529, 2026-03-27) ──
# All values derived from actual geometry distribution of scraped model faces.
# Fixed absolute thresholds failed because the population is extremely tight
# (jaw_ratio spans only 0.765–0.815; cheek_vs_avg only 1.300–1.354).
# These are p25/p33/p67/p75 splits giving meaningful ~25–33% per bucket.

JAW_NARROW  = 0.781   # < p33  → narrow jaw
JAW_STRONG  = 0.802   # > p75  → strong jaw  (p33–p75 = medium)
CHEEK_HIGH  = 1.339   # > p75  → high cheekbones
CHEEK_FLAT  = 1.314   # < p25  → flat cheeks (p25–p75 = medium)
LIP_FULL    = 0.449   # > p67  → full lips
LIP_THIN    = 0.326   # < p20  → thin lips   (p20–p67 = medium)
NOSE_WIDE   = 0.274   # > p75  → wide nose
NOSE_NARROW = 0.253   # < p25  → narrow nose (p25–p75 = medium)
BROW_HIGH   = 0.208   # > p67  → high brows
BROW_LOW    = 0.192   # < p33  → low brows   (p33–p67 = medium)
EYE_WIDE    = 0.633   # > p75  → wide-set eyes
EYE_CLOSE   = 0.582   # < p25  → close-set   (p25–p75 = medium)
ASPECT_LONG = 1.058   # > p67  → elongated/long face
ASPECT_SHORT= 0.943   # < p33  → wide/short face

# Eye shape calibration (percentile-based, n=1529, 2026-03-27)
# eye_aspect = eye_h/eye_w  range: 0.027–0.733, p50=0.287
# canthal_tilt = outer-corner vertical offset / face_h
EYE_ROUND   = 0.3286  # > p75  → round/open eyes   (~25% of collection)
EYE_HOODED  = 0.2606  # < p33  → hooded/heavy-lid   (~33% of collection)
TILT_CAT    = 0.01870 # > p75  → upturned/cat eyes  (~25% of non-hooded/round)
TILT_DOWN   = -0.02160# < p25  → downturned eyes    (~25% of non-hooded/round)


# ── Classification rules ──────────────────────────────────────────────────────

def classify_face_shape(g: dict) -> tuple[str, float]:
    """
    Returns (shape_label, confidence) using collection-calibrated percentile thresholds.

    NOTE: thresholds are relative to this collection (top-model heavy, skews angular).
    "Angular" = top-quartile cheekbone prominence relative to other models in collection,
    not population average. All classifications are within-collection comparisons.
    """
    jaw   = g["jaw_ratio"]    # jaw_w / cheek_w
    fore  = g["fore_ratio"]   # fore_w / cheek_w
    asp   = g["aspect"]       # cheek_w / face_h
    cv    = g["cheek_vs_avg"] # cheekbone prominence
    ang   = g.get("jaw_angle_deg")

    scores = {}

    # Angular/Diamond: top-quartile cheekbones + narrow jaw (most common model face)
    angular_score = 0.0
    if cv > CHEEK_HIGH:               angular_score += 0.40   # p75+ cheekbones
    if jaw < JAW_NARROW:              angular_score += 0.35   # p33- jaw
    if asp < ASPECT_SHORT:            angular_score += 0.15   # longer face
    if ang and ang < 115:             angular_score += 0.10   # sharper jaw angle
    scores["angular"] = angular_score

    # Oval: elongated face, balanced proportions (mid-range everything)
    oval_score = 0.0
    if ASPECT_SHORT < asp < ASPECT_LONG:    oval_score += 0.35
    if JAW_NARROW < jaw < JAW_STRONG:       oval_score += 0.35
    if CHEEK_FLAT < cv < CHEEK_HIGH:        oval_score += 0.20
    if 0.85 < fore < 1.00:                  oval_score += 0.10
    scores["oval"] = oval_score

    # Heart: wider forehead, narrow jaw (fore > jaw is the key signal)
    heart_score = 0.0
    if jaw < JAW_NARROW:              heart_score += 0.40
    if fore > 0.95:                   heart_score += 0.30
    if fore > jaw + 0.08:             heart_score += 0.30
    scores["heart"] = heart_score

    # Square: strong jaw, jaw ≈ forehead width, wider jaw angle
    sq_score = 0.0
    if jaw > JAW_STRONG:              sq_score += 0.40
    if fore > 0.88:                   sq_score += 0.25
    if abs(jaw - fore) < 0.05:        sq_score += 0.20
    if ang and ang > 120:             sq_score += 0.15
    scores["square"] = sq_score

    # Round: wide/short aspect, soft cheeks, full jaw
    round_score = 0.0
    if asp > ASPECT_LONG:             round_score += 0.40   # wide face (p67+)
    if cv < CHEEK_FLAT:               round_score += 0.30   # soft cheeks (p25-)
    if jaw > JAW_STRONG:              round_score += 0.30   # full jaw
    scores["round"] = round_score

    best = max(scores, key=scores.get)
    conf = round(scores[best], 2)
    return best, conf


def classify_jaw(g: dict) -> str:
    # Collection-relative: JAW_NARROW=p33, JAW_STRONG=p75 (n=1529)
    # NOTE: collection skews top-model heavy → narrow/angular jaws over-represented
    if g["jaw_ratio"] < JAW_NARROW:  return "narrow"
    if g["jaw_ratio"] > JAW_STRONG:  return "strong"
    return "medium"


def classify_cheekbones(g: dict) -> str:
    # Collection-relative: CHEEK_HIGH=p75, CHEEK_FLAT=p25 (n=1529)
    if g["cheek_vs_avg"] > CHEEK_HIGH: return "high"
    if g["cheek_vs_avg"] < CHEEK_FLAT: return "flat"
    return "medium"


def classify_nose(g: dict) -> str:
    # Nose width spans wider than jaw/cheek — p25/p75 splits used
    w = g["nose_w_ratio"]
    if w < NOSE_NARROW: return "narrow"
    if w > NOSE_WIDE:   return "wide"
    return "medium"


def classify_lips(g: dict) -> str:
    # Collection-relative: LIP_FULL=p67, LIP_THIN=p20 (n=1529)
    f = g["lip_fullness"]
    if f > LIP_FULL: return "full"
    if f < LIP_THIN: return "thin"
    return "medium"


def classify_eyes(g: dict) -> tuple[str, str]:
    """Returns (shape, spacing).
    Eye shape: percentile-calibrated thresholds (n=1529).
      EYE_ROUND=p75 (~25% round), EYE_HOODED=p33 (~33% hooded),
      TILT_CAT=p75 / TILT_DOWN=p25 for remaining ~42% (almond/cat/downturned).
    Eye spacing: EYE_WIDE=p75, EYE_CLOSE=p25.
    """
    asp  = g["eye_aspect"]
    tilt = g["canthal_tilt"]

    if asp > EYE_ROUND:    shape = "round"
    elif asp < EYE_HOODED: shape = "hooded"
    elif tilt > TILT_CAT:  shape = "cat"
    elif tilt < TILT_DOWN: shape = "downturned"
    else:                  shape = "almond"

    spacing = "medium"
    s = g["eye_spacing_ratio"]
    if s < EYE_CLOSE:  spacing = "close-set"
    elif s > EYE_WIDE: spacing = "wide-set"

    return shape, spacing


def classify_brows(g: dict) -> str:
    # Collection-relative: BROW_LOW=p33, BROW_HIGH=p67 (n=1529)
    h = g["brow_height"]
    if h < BROW_LOW:  return "low"
    if h > BROW_HIGH: return "high"
    return "medium"


# ── Generation tag mapping (nsfw-face-dynamics vocabulary) ────────────────────

FACE_SHAPE_TAGS = {
    "oval":    "oval face shape, balanced oval face, gently curved jawline, soft face contour",
    "round":   "round face, soft full cheeks, curved chin, wide cheeks",
    "square":  "square face shape, defined angular jaw, prominent jawline, strong jaw",
    "heart":   "heart-shaped face, wide forehead, narrow pointed chin, wide cheekbones, tapered chin",
    "angular": "angular face, sharp facial features, defined cheekbones, sharp jaw, sculpted face, high cheekbones",
}

JAW_TAGS = {
    "narrow": "narrow jaw, delicate jaw, soft chin, pointed chin, feminine jaw",
    "medium": "balanced jaw, defined chin",
    "strong": "strong jaw, defined jaw, angular jawline, prominent chin, sculpted jaw",
}

CHEEK_TAGS = {
    "high":   "high cheekbones, prominent cheekbones, high defined cheekbones, sculpted mid-face",
    "medium": "balanced cheekbones",
    "flat":   "soft cheeks, full cheeks, rounded mid-face",
}

NOSE_TAGS = {
    "narrow": "small nose, button nose, petite nose, delicate nose",
    "medium": "balanced nose, straight nose",
    "wide":   "broad nose, wide nose, prominent nose",
}

LIP_TAGS = {
    "full":   "full lips, plump lips, pouty lips, pillowy lips, full sensual lips",
    "medium": "natural lips, balanced lips",
    "thin":   "thin lips, subtle lips, narrow mouth",
}

EYE_SHAPE_TAGS = {
    "almond":    "almond eyes, almond-shaped eyes",
    "round":     "round eyes, wide eyes, doe eyes",
    "hooded":    "hooded eyes, deep-set eyes",
    "cat":       "cat eyes, upturned eyes, fox eyes",
    "downturned":"downturned eyes, soft eyes",
}

EYE_SPACING_TAGS = {
    "wide-set":  "wide-set eyes, large eye spacing",
    "medium":    "",
    "close-set": "close-set eyes",
}


def build_generation_tags(shape, jaw, cheeks, nose, lips, eye_shape, eye_spacing) -> dict:
    tags = {
        "face_shape":  FACE_SHAPE_TAGS.get(shape, ""),
        "jaw":         JAW_TAGS.get(jaw, ""),
        "cheekbones":  CHEEK_TAGS.get(cheeks, ""),
        "nose":        NOSE_TAGS.get(nose, ""),
        "lips":        LIP_TAGS.get(lips, ""),
        "eyes":        ", ".join(filter(None, [
            EYE_SHAPE_TAGS.get(eye_shape, ""),
            EYE_SPACING_TAGS.get(eye_spacing, ""),
        ])),
    }
    return {k: v for k, v in tags.items() if v}


# ── DeepFace analysis ─────────────────────────────────────────────────────────

def run_deepface(img_path: Path) -> Optional[dict]:
    """Run DeepFace on a single image, return simplified attrs."""
    try:
        from deepface import DeepFace
        import cv2
        img = cv2.imread(str(img_path))
        if img is None:
            return None
        result = DeepFace.analyze(
            img,
            actions=["age", "race"],
            enforce_detection=False,
            silent=True,
        )
        if isinstance(result, list):
            result = result[0]
        return {
            "age_estimate": int(result.get("age", 0)),
            "ethnicity_scores": {
                k: round(v / 100, 3)
                for k, v in result.get("race", {}).items()
            },
            "dominant_ethnicity": result.get("dominant_race", ""),
        }
    except Exception:
        return None


# ── Consensus across images ───────────────────────────────────────────────────

def mean_geometry(geos: list[dict]) -> dict:
    """Average all numeric fields across multiple geometry dicts."""
    if not geos:
        return {}
    keys = geos[0].keys()
    out = {}
    for k in keys:
        vals = [g[k] for g in geos if g.get(k) is not None]
        if vals and isinstance(vals[0], (int, float)):
            out[k] = round(sum(vals) / len(vals), 4)
        else:
            out[k] = vals[0] if vals else None
    return out


def pick_images(model_dir: Path, source: str, max_n: int) -> list[Path]:
    """Select up to max_n images from the model dir."""
    candidates: list[Path] = []
    face_lock = model_dir / "Face Lock"
    if source in ("all", "face_lock") and face_lock.is_dir():
        locked = sorted(
            [path for path in face_lock.iterdir() if path.is_file() and path.suffix.lower() in IMAGE_EXT],
            key=lambda path: path.stat().st_size,
            reverse=True,
        )
        if locked:
            return locked[:max_n]

    if source in ("all", "pornpics"):
        pp = model_dir / "pornpics"
        if pp.exists():
            imgs = sorted(
                [f for f in pp.iterdir() if f.suffix.lower() in IMAGE_EXT],
                key=lambda f: f.stat().st_size, reverse=True
            )
            candidates.extend(imgs[:max_n])

    if source in ("all", "user_uploads") and len(candidates) < max_n:
        up = model_dir / "media" / "images" / "sources" / "user_uploads"
        if not up.is_dir():
            up = model_dir / "user_uploads"
        if up.exists():
            imgs = sorted(
                [f for f in up.iterdir() if f.suffix.lower() in IMAGE_EXT],
                key=lambda f: f.stat().st_size, reverse=True
            )
            candidates.extend(imgs[:max_n - len(candidates)])

    if source in ("all", "galleries") and len(candidates) < max_n:
        gal = model_dir / "media" / "images"
        if not gal.is_dir():
            gal = model_dir / "galleries"
        if gal.exists():
            imgs = sorted(
                [f for f in gal.rglob("*") if f.is_file() and f.suffix.lower() in IMAGE_EXT
                 and not {"archive", "duplicates"}.intersection(part.lower() for part in f.relative_to(gal).parts)],
                key=lambda f: f.stat().st_size,
                reverse=True,
            )
            candidates.extend(imgs[: max_n - len(candidates)])

    return candidates[:max_n]


# ── Per-model processor ───────────────────────────────────────────────────────

def analyze_model(
    model_dir: Path,
    detector,
    source: str,
    no_deepface: bool,
    *,
    use_insightface: bool = True,
) -> Optional[dict]:
    images = pick_images(model_dir, source, MAX_IMAGES)
    if not images:
        return None

    ifa = None
    if use_insightface:
        try:
            ifa = get_insightface_app()
        except Exception as e:
            print(f"  InsightFace unavailable ({e}); falling back to full-frame MediaPipe")
            use_insightface = False

    geos = []
    crop_meta = []
    for img_path in images:
        # Full-res for detector; InsightFace needs enough pixels on distant faces
        img = load_image(img_path, max_dim=1600 if use_insightface else MAX_DIM)
        if img is None:
            continue
        mp_img = img
        meta = {"path": img_path.name, "crop": False}
        if use_insightface and ifa is not None:
            crop, cmeta = crop_face_bgr(img, ifa)
            if crop is None:
                crop_meta.append({**meta, "error": cmeta})
                continue
            mp_img = crop
            meta.update({"crop": True, **(cmeta if isinstance(cmeta, dict) else {})})
        g = extract_geometry(mp_img, detector)
        if g is not None:
            geos.append(g)
            crop_meta.append({**meta, "ok": True})
        else:
            crop_meta.append({**meta, "ok": False, "error": "mediapipe_miss"})

    if not geos:
        return None

    geo = mean_geometry(geos)

    # Classify
    shape, shape_conf = classify_face_shape(geo)
    jaw = classify_jaw(geo)
    cheeks = classify_cheekbones(geo)
    nose = classify_nose(geo)
    lips = classify_lips(geo)
    eye_shp, eye_spc = classify_eyes(geo)
    brows = classify_brows(geo)

    gen_tags = build_generation_tags(shape, jaw, cheeks, nose, lips, eye_shp, eye_spc)

    # DeepFace on largest image (full frame; DeepFace has its own detector)
    df_attrs = None
    if not no_deepface:
        best_img = max(images, key=lambda f: f.stat().st_size)
        df_attrs = run_deepface(best_img)

    result = {
        "model_slug": model_dir.name,
        "analyzed_at": date.today().isoformat(),
        "images_analyzed": len(geos),
        "images_attempted": len(images),
        "detector_front": "insightface_buffalo_l" if use_insightface else "mediapipe_fullframe",
        "crop_trace": crop_meta,
        "face_shape": shape,
        "face_shape_confidence": shape_conf,
        "jaw": jaw,
        "cheekbones": cheeks,
        "nose": nose,
        "lips": lips,
        "eyes": {
            "shape": eye_shp,
            "spacing": eye_spc,
        },
        "brows": brows,
        "facial_thirds": {
            "upper": round(geo.get("upper", 0.33), 3),
            "middle": round(geo.get("middle", 0.33), 3),
            "lower": round(geo.get("lower", 0.34), 3),
        },
        "raw_geometry": geo,
        "generation_tags": gen_tags,
    }

    if df_attrs:
        result["age_estimate"] = df_attrs["age_estimate"]
        result["ethnicity_scores"] = df_attrs["ethnicity_scores"]
        result["dominant_ethnicity"] = df_attrs["dominant_ethnicity"]

    return result


def inject_face_into_profile(model_dir: Path, taxonomy: dict) -> bool:
    """Write face block + generation tags into CHARACTER_PROFILE.json when present."""
    cp_path = model_dir / "metadata" / "profile" / "CHARACTER_PROFILE.json"
    if not cp_path.is_file():
        cp_path = model_dir / "CHARACTER_PROFILE.json"
    if not cp_path.is_file():
        return False
    cp = json.loads(cp_path.read_text(encoding="utf-8"))
    gen = taxonomy.get("generation_tags") or {}
    tags: list[str] = []
    if isinstance(gen, dict):
        for v in gen.values():
            if isinstance(v, str) and v.strip():
                tags.extend(t.strip() for t in v.split(",") if t.strip())
    cp["face"] = {
        "face_shape": taxonomy.get("face_shape"),
        "face_shape_confidence": taxonomy.get("face_shape_confidence"),
        "jaw": taxonomy.get("jaw"),
        "cheekbones": taxonomy.get("cheekbones"),
        "nose": taxonomy.get("nose"),
        "lips": taxonomy.get("lips"),
        "eyes": taxonomy.get("eyes"),
        "brows": taxonomy.get("brows"),
        "facial_thirds": taxonomy.get("facial_thirds"),
        "raw_geometry": taxonomy.get("raw_geometry"),
        "source": "face_taxonomy_analyzer",
        "detector_front": taxonomy.get("detector_front"),
    }
    if tags:
        cp["face_generation_tags"] = tags
    cp_path.write_text(json.dumps(cp, indent=2) + "\n", encoding="utf-8")
    return True


# ── Main ──────────────────────────────────────────────────────────────────────

def taxonomy_from_face_dir(face_dir: Path, slug: str) -> dict:
    """Build one FACE_TAXONOMY from every still in a Face folder. A missed crop is skipped."""
    import cv2

    app = get_insightface_app()
    detector = get_mediapipe_detector()
    images = sorted(
        path
        for root in (face_dir, face_dir / "Gold", face_dir / "Silver")
        if root.is_dir()
        for path in root.glob("*")
        if path.suffix.lower() in IMAGE_EXT
    )
    geos: list[dict] = []
    readings: list[dict] = []
    skipped: list[dict] = []
    try:
        for image in images:
            img = cv2.imread(str(image))
            if img is None:
                skipped.append({"file": image.name, "error": "read_fail"})
                continue
            height, width = img.shape[:2]
            long_side = max(height, width)
            if long_side > 1600:
                scale = 1600 / long_side
                img = cv2.resize(img, (int(width * scale), int(height * scale)))
            crop, meta = crop_face_bgr(img, app)
            if crop is None:
                skipped.append({"file": image.name, "error": meta})
                continue
            geometry = extract_geometry(crop, detector)
            if not geometry:
                skipped.append({"file": image.name, "error": "mediapipe_miss"})
                continue
            geos.append(geometry)
            readings.append({"file": image.name, "geometry": geometry})
    finally:
        detector.close()
    if not geos:
        raise SystemExit(f"no geometry in {face_dir}")
    geo = mean_geometry(geos)
    shape, shape_conf = classify_face_shape(geo)
    jaw = classify_jaw(geo)
    cheeks = classify_cheekbones(geo)
    nose = classify_nose(geo)
    lips = classify_lips(geo)
    eye_shape, eye_spacing = classify_eyes(geo)
    brows = classify_brows(geo)
    return {
        "model_slug": slug,
        "analyzed_at": date.today().isoformat(),
        "images_analyzed": len(geos),
        "images_attempted": len(images),
        "detector_front": "insightface_buffalo_l",
        "source": str(face_dir),
        "skipped": skipped,
        "readings": readings,
        "face_shape": shape,
        "face_shape_confidence": shape_conf,
        "jaw": jaw,
        "cheekbones": cheeks,
        "nose": nose,
        "lips": lips,
        "eyes": {"shape": eye_shape, "spacing": eye_spacing},
        "brows": brows,
        "facial_thirds": {
            "upper": round(geo.get("upper", 0.33), 3),
            "middle": round(geo.get("middle", 0.33), 3),
            "lower": round(geo.get("lower", 0.34), 3),
        },
        "raw_geometry": geo,
        "generation_tags": build_generation_tags(shape, jaw, cheeks, nose, lips, eye_shape, eye_spacing),
    }


def main():
    p = argparse.ArgumentParser(description="Face taxonomy analyzer — per-model FACE_TAXONOMY.json")
    p.add_argument("--limit", type=int, default=0, help="Process only N models (0 = all)")
    p.add_argument("--models", type=str, default=None, help="Comma-separated slugs")
    p.add_argument(
        "--root",
        type=Path,
        default=None,
        help="Models root (default: scraped_models; pass Atlas path for persona folders)",
    )
    p.add_argument("--source", type=str, default="all", help="Image source: all|pornpics|user_uploads|galleries")
    p.add_argument("--force", action="store_true", help="Overwrite existing FACE_TAXONOMY.json")
    p.add_argument("--no-deepface", action="store_true", help="Skip DeepFace (geometry only, much faster)")
    p.add_argument(
        "--no-insightface",
        action="store_true",
        help="Skip InsightFace crop front-end (full-frame MediaPipe only)",
    )
    p.add_argument(
        "--inject-profile",
        action="store_true",
        help="Also write face block into CHARACTER_PROFILE.json",
    )
    p.add_argument("--face-dir", type=Path, help="Measure this Face folder and write one FACE_TAXONOMY.json")
    p.add_argument("--slug", default=None)
    p.add_argument("--dry-run", action="store_true", help="Count eligible models, no analysis")
    args = p.parse_args()

    if args.face_dir is not None:
        slug = args.slug or args.face_dir.parents[3].name
        result = taxonomy_from_face_dir(args.face_dir, slug)
        out_path = ACTIVE_PROFILES_DIR / slug / "metadata" / "face" / "FACE_TAXONOMY.json"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps({
            "path": str(out_path),
            "images_analyzed": result["images_analyzed"],
            "skipped": result["skipped"],
            "face_shape": result["face_shape"],
            "jaw": result["jaw"],
            "cheekbones": result["cheekbones"],
            "nose": result["nose"],
            "lips": result["lips"],
            "eyes": result["eyes"],
            "brows": result["brows"],
            "facial_thirds": result["facial_thirds"],
        }, indent=2))
        return

    root = Path(args.root) if args.root else SCRAPED_DIR
    if root.resolve() == ATLAS_DIR.resolve() and ACTIVE_PROFILES_DIR.is_dir():
        root = ACTIVE_PROFILES_DIR

    print("=" * 72)
    print("FACE TAXONOMY ANALYZER")
    print("=" * 72)
    print(f"  Root          : {root}")
    print(f"  Source        : {args.source}")
    print(f"  Max images/model: {MAX_IMAGES}")
    print(f"  InsightFace   : {'disabled' if args.no_insightface else 'buffalo_l crop'}")
    print(f"  DeepFace      : {'disabled' if args.no_deepface else 'enabled'}")
    print(f"  Force rerun   : {args.force}")
    print()

    # Discover models
    if args.models:
        slugs = [s.strip() for s in args.models.split(",") if s.strip()]
        model_dirs = [root / s for s in slugs if (root / s).is_dir()]
    else:
        model_dirs = sorted(
            [
                d
                for d in root.iterdir()
                if d.is_dir() and not d.name.startswith("_") and not d.name.startswith(".")
            ],
            key=lambda d: d.name.lower(),
        )
        if not args.force:
            model_dirs = [d for d in model_dirs if not (d / "metadata" / "face" / "FACE_TAXONOMY.json").exists() and not (d / "metadata" / "face" / "legacy" / "FACE_TAXONOMY.json").exists() and not (d / "FACE_TAXONOMY.json").exists()]

    if args.limit:
        model_dirs = model_dirs[: args.limit]

    print(f"  Models to process: {len(model_dirs):,}")

    if args.dry_run:
        # Count how many have images
        has_imgs = sum(1 for d in model_dirs if pick_images(d, args.source, 1))
        print(f"  Models with images: {has_imgs:,}")
        print(f"  Models without images (will skip): {len(model_dirs) - has_imgs:,}")
        return

    # Init MediaPipe (+ InsightFace warm on first crop)
    print("  Initialising MediaPipe...")
    detector = get_mediapipe_detector()
    if not args.no_insightface:
        print("  Initialising InsightFace buffalo_l...")
        try:
            get_insightface_app()
            print("  InsightFace ready.")
        except Exception as e:
            print(f"  InsightFace FAILED ({e}) — will try per-model fallback")
    print("  Ready.\n")

    counts = {"done": 0, "no_images": 0, "no_face": 0, "error": 0}

    for i, model_dir in enumerate(model_dirs, 1):
        slug = model_dir.name
        try:
            result = analyze_model(
                model_dir,
                detector,
                args.source,
                args.no_deepface,
                use_insightface=not args.no_insightface,
            )

            if result is None:
                images = pick_images(model_dir, args.source, 1)
                if not images:
                    counts["no_images"] += 1
                else:
                    counts["no_face"] += 1
                    if i <= 20 or i % 100 == 0:
                        print(f"  [{i:>5}] {slug}: no face detected", flush=True)
                continue

            out_path = model_dir / "metadata" / "face" / "FACE_TAXONOMY.json"
            if (model_dir / "metadata").is_dir():
                out_path.parent.mkdir(parents=True, exist_ok=True)
            else:
                out_path = model_dir / "FACE_TAXONOMY.json"
            out_path.write_text(
                json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
            )
            if args.inject_profile:
                inject_face_into_profile(model_dir, result)
            counts["done"] += 1

            if i <= 20 or i % 100 == 0:
                df_str = (
                    f"  age~{result.get('age_estimate', '?')}"
                    if not args.no_deepface and result.get("age_estimate")
                    else ""
                )
                print(
                    f"  [{i:>5}] {slug}: {result['face_shape']} | "
                    f"jaw={result['jaw']} cheeks={result['cheekbones']} "
                    f"lips={result['lips']} eyes={result['eyes']['shape']}"
                    f" via={result.get('detector_front')}"
                    f"{df_str}",
                    flush=True,
                )

        except Exception as e:
            counts["error"] += 1
            print(f"  [{i:>5}] ERROR {slug}: {e}", file=sys.stderr, flush=True)

    print()
    print("=" * 72)
    print("COMPLETE")
    print(f"  Profiles written  : {counts['done']:,}")
    print(f"  No images         : {counts['no_images']:,}")
    print(f"  Face not detected : {counts['no_face']:,}")
    print(f"  Errors            : {counts['error']:,}")
    print("=" * 72)

    detector.close()


if __name__ == "__main__":
    main()
