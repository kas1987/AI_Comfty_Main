"""
face_shape_classifier.py — Classify face_shape from face.raw_geometry features.

Reads labeled CHARACTER_PROFILE.json files, trains a classifier on the 15 geometric
ratios, then applies it to folders where face.face_shape is missing/"unknown".

Usage:
    python face_shape_classifier.py --train                    # train + print metrics
    python face_shape_classifier.py --apply --dry-run          # preview what would be written
    python face_shape_classifier.py --apply                    # write predictions to profiles

Outputs:
    Trained model → D:/.000_AI/scripts/artifacts/face_shape_classifier_v1.joblib
    Metrics + confusion matrix → D:/.000_AI/logs/face_shape_classifier_report.json
    When --apply: updates CHARACTER_PROFILE.json["face"]["face_shape"],
                  face_shape_confidence, face_shape_source="classifier_v1"
"""
from __future__ import annotations

import argparse
import json
import logging
import os
from pathlib import Path
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
import joblib

SCRAPED_ROOT = Path(os.environ.get("SCRAPED_MODELS_ROOT", r"E:\scraped_models"))
ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"
LOGS_DIR = Path(r"D:\.000_AI\logs")
MODEL_PATH = ARTIFACTS_DIR / "face_shape_classifier_v1.joblib"
REPORT_PATH = LOGS_DIR / "face_shape_classifier_report.json"

# 15 raw_geometry features in a stable order
FEATURES: list[str] = [
    "jaw_ratio", "fore_ratio", "aspect", "jaw_angle_deg", "cheek_vs_avg",
    "upper", "middle", "lower",
    "nose_w_ratio", "nose_l_ratio", "lip_fullness",
    "eye_aspect", "eye_spacing_ratio", "canthal_tilt", "brow_height",
]
CLASSES: list[str] = ["angular", "heart", "oval", "round", "square"]

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)


def extract_dataset() -> tuple[pd.DataFrame, list[tuple[Path, dict]]]:
    """
    Walk SCRAPED_ROOT, return (labeled_df, unlabeled_records).
    - labeled_df: rows with face_shape in CLASSES — for training
    - unlabeled_records: [(profile_path, raw_geometry_dict)] for inference
    """
    labeled_rows: list[dict] = []
    unlabeled: list[tuple[Path, dict, str]] = []  # (path, raw_geometry, current_value)

    for folder in SCRAPED_ROOT.iterdir():
        if not folder.is_dir() or folder.name.startswith((".", "_")):
            continue
        cp_path = folder / "CHARACTER_PROFILE.json"
        if not cp_path.exists():
            continue
        try:
            data = json.loads(cp_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue

        face = data.get("face") if isinstance(data.get("face"), dict) else None
        if not face:
            continue
        rg = face.get("raw_geometry")
        if not isinstance(rg, dict) or not all(f in rg for f in FEATURES):
            continue

        shape = face.get("face_shape")
        rg_row = {f: float(rg[f]) for f in FEATURES}

        if isinstance(shape, str) and shape.lower().strip() in CLASSES:
            rg_row["face_shape"] = shape.lower().strip()
            rg_row["slug"] = folder.name
            labeled_rows.append(rg_row)
        else:
            unlabeled.append((cp_path, rg_row, shape))

    df = pd.DataFrame(labeled_rows)
    log.info("Loaded %d labeled rows, %d unlabeled candidates", len(df), len(unlabeled))
    return df, unlabeled


def train(df: pd.DataFrame) -> dict:
    """Train classifier and return metrics + save model."""
    X = df[FEATURES].values
    y = df["face_shape"].values

    # Stratified 80/20 split
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, stratify=y, random_state=42,
    )

    # Best practice for 5-class, ~1600 samples, mixed-scale ratios: Random Forest.
    # class_weight="balanced" handles the angular(507) vs square(83) imbalance.
    clf = RandomForestClassifier(
        n_estimators=300,
        max_depth=None,
        min_samples_leaf=3,
        class_weight="balanced",
        random_state=42,
        n_jobs=-1,
    )

    # 5-fold CV for a stable accuracy estimate before reporting on holdout
    cv_scores = cross_val_score(
        clf, X_train, y_train,
        cv=StratifiedKFold(n_splits=5, shuffle=True, random_state=42),
        scoring="accuracy", n_jobs=-1,
    )
    log.info("5-fold CV accuracy on train split: %.3f ± %.3f",
             cv_scores.mean(), cv_scores.std())

    clf.fit(X_train, y_train)
    y_pred = clf.predict(X_test)

    report = classification_report(y_test, y_pred, output_dict=True, zero_division=0)
    cm = confusion_matrix(y_test, y_pred, labels=CLASSES).tolist()
    fi = dict(zip(FEATURES, clf.feature_importances_.tolist()))

    metrics = {
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "n_labeled": int(len(df)),
        "n_train": int(len(X_train)),
        "n_test": int(len(X_test)),
        "cv_accuracy_mean": float(cv_scores.mean()),
        "cv_accuracy_std": float(cv_scores.std()),
        "holdout_accuracy": float(report["accuracy"]),
        "per_class": {c: report[c] for c in CLASSES if c in report},
        "confusion_matrix": {
            "labels": CLASSES,
            "matrix": cm,
        },
        "feature_importances": dict(sorted(fi.items(), key=lambda kv: -kv[1])),
    }

    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(clf, MODEL_PATH)
    REPORT_PATH.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    log.info("Model saved: %s", MODEL_PATH)
    log.info("Metrics saved: %s", REPORT_PATH)
    log.info("Holdout accuracy: %.3f", metrics["holdout_accuracy"])
    return metrics


def apply_predictions(unlabeled: list[tuple[Path, dict, str]], dry_run: bool) -> dict:
    """Load saved model, predict face_shape for each unlabeled record, optionally write."""
    if not MODEL_PATH.exists():
        raise SystemExit(f"Model not found: {MODEL_PATH}. Run --train first.")
    clf: RandomForestClassifier = joblib.load(MODEL_PATH)
    if not unlabeled:
        log.info("No unlabeled folders found.")
        return {"written": 0, "previewed": 0}

    X = np.array([[r[f] for f in FEATURES] for (_, r, _) in unlabeled])
    probs = clf.predict_proba(X)
    preds = [CLASSES[i] if CLASSES == list(clf.classes_) else clf.classes_[i]
             for i in probs.argmax(axis=1)]
    confs = probs.max(axis=1)

    # Per-class tallies for reporting
    tally: dict[str, int] = {c: 0 for c in CLASSES}
    low_conf = 0  # < 0.50
    written = 0

    for (cp_path, rg, _), pred, conf in zip(unlabeled, preds, confs):
        tally[pred] = tally.get(pred, 0) + 1
        if conf < 0.50:
            low_conf += 1

        if dry_run:
            continue

        try:
            data = json.loads(cp_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        face = data.setdefault("face", {})
        face["face_shape"] = pred
        face["face_shape_confidence"] = round(float(conf), 3)
        face["face_shape_source"] = "classifier_v1"
        cp_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        written += 1

    result = {
        "mode": "dry_run" if dry_run else "apply",
        "total_candidates": len(unlabeled),
        "written": written,
        "low_confidence_count": low_conf,
        "prediction_tally": tally,
    }
    log.info("Predictions: %s", json.dumps(tally))
    log.info("Low-confidence (<0.50): %d / %d", low_conf, len(unlabeled))
    if dry_run:
        log.info("[DRY RUN] would write %d profiles", len(unlabeled))
    else:
        log.info("Wrote %d profiles", written)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Face shape classifier")
    parser.add_argument("--train", action="store_true", help="Train + save classifier")
    parser.add_argument("--apply", action="store_true", help="Apply saved classifier to unlabeled folders")
    parser.add_argument("--dry-run", action="store_true", help="With --apply: preview only, no writes")
    args = parser.parse_args()

    if not args.train and not args.apply:
        parser.error("Specify --train and/or --apply")

    df, unlabeled = extract_dataset()

    if args.train:
        if len(df) < 100:
            raise SystemExit(f"Too few labeled rows ({len(df)}) to train.")
        train(df)

    if args.apply:
        result = apply_predictions(unlabeled, dry_run=args.dry_run)
        log.info("Result: %s", json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
