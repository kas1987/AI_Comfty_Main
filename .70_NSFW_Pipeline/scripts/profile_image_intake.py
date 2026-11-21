"""Log the dup-clean parent set, mark copies, and tag which analyses can use it.

SHA256 catches the same bytes. A 64-bit difference hash catches the same
picture saved under another name. Two images join one visual group when that
hash differs by at most DHASH_MAX_DISTANCE bits.

A photo may qualify for more than one analysis. Face and frame are yes or no
from a CPU face box and a CPU pose. Ptosis is candidate or no from that same
pose: candidate means the skeleton is a hang pose, and it does not prove the
chest is bare. Vaginal stays unmeasured. Act is partner when two faces are
present, and unmeasured when a sex act could still be in a one-face frame.
The same pass records quality metadata from the file header: pixel width, pixel
height, file size, and the closest IJG JPEG quality for the luminance table.
Sharpness is the variance of a Laplacian on the same 640-pixel view used for
the lane tags. It is comparable only inside this measurement. -1 means that
value was not measured. MirrorMetrics and InsightFace are later measurements.
They are not this step.

The scan is stages/10_dup_clean only. That folder is the parent set: one
keeper each, after exact copies are already out of the way. Video frames,
archive copies, and collection folders stay on disk and stay out of this
database. Paths are relative to media/images, so a row is
stages/10_dup_clean/<name>. The face index gate joins that path onto
media/images.

Writes metadata/derived/databases/galleries/current.db. Does not delete files
and does not write the Character Profile.

    python scripts/profile_image_intake.py --slug whitney_westgate
    python scripts/profile_image_intake.py --slug whitney_westgate --quality-backfill
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

_PIPELINE = Path(__file__).resolve().parents[1]
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))

from comfyui_harness.gallery_organize import (  # noqa: E402
    file_sha256,
    gallery_dir,
    iter_gallery_images,
    pick_keeper,
)
from comfyui_harness.atlas_profile_paths import metadata_root  # noqa: E402

# Same picture under a new name. A different pose stays outside this distance.
DHASH_MAX_DISTANCE = 5
# Largest face must cover this fraction of the frame. Same floor as the face-folder gate.
FACE_MIN_AREA = 0.06
POSE_VISIBLE = 0.5
# Shoulder-to-hip span, as a fraction of image height, before the body frame is usable.
FRAME_TORSO_MIN = 0.28
UPRIGHT_TORSO_MIN = 0.20
LEAN_TORSO_MIN = 0.08
# IJG standard luminance table at quality 50. Used only to name the closest quality.
_IJG_LUMA_Q50 = (
    16, 11, 10, 16, 24, 40, 51, 61,
    12, 12, 14, 19, 26, 58, 60, 55,
    14, 13, 16, 24, 40, 57, 69, 56,
    14, 17, 22, 29, 51, 87, 80, 62,
    18, 22, 37, 56, 68, 109, 103, 77,
    24, 35, 55, 64, 81, 104, 113, 92,
    49, 64, 78, 87, 103, 121, 120, 101,
    72, 92, 95, 98, 112, 100, 103, 99,
)
QUALITY_COLUMNS = (
    ("width", "INTEGER NOT NULL DEFAULT 0"),
    ("height", "INTEGER NOT NULL DEFAULT 0"),
    ("file_bytes", "INTEGER NOT NULL DEFAULT 0"),
    ("jpeg_quality", "INTEGER NOT NULL DEFAULT -1"),
    ("sharpness", "REAL NOT NULL DEFAULT -1"),
)

SCHEMA = """
CREATE TABLE image (
  relative_path TEXT PRIMARY KEY,
  sha256 TEXT NOT NULL,
  filename TEXT NOT NULL,
  folder TEXT NOT NULL,
  tags TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  role TEXT NOT NULL,
  keeper_path TEXT NOT NULL,
  dhash TEXT NOT NULL,
  visual_distance INTEGER NOT NULL,
  visual_keeper_path TEXT NOT NULL,
  use_face TEXT NOT NULL,
  use_frame TEXT NOT NULL,
  use_ptosis TEXT NOT NULL,
  use_vaginal TEXT NOT NULL,
  use_act TEXT NOT NULL,
  analysis_reason TEXT NOT NULL,
  width INTEGER NOT NULL DEFAULT 0,
  height INTEGER NOT NULL DEFAULT 0,
  file_bytes INTEGER NOT NULL DEFAULT 0,
  jpeg_quality INTEGER NOT NULL DEFAULT -1,
  sharpness REAL NOT NULL DEFAULT -1
);
"""


def db_path(slug: str) -> Path:
    path = metadata_root(slug) / "derived" / "databases" / "galleries" / "current.db"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _prior_tags(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    con = sqlite3.connect(path)
    try:
        tables = {row[0] for row in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "image" not in tables:
            return {}
        columns = {row[1] for row in con.execute("PRAGMA table_info(image)")}
        if "sha256" not in columns or "tags" not in columns:
            return {}
        return {
            digest: tags
            for digest, tags in con.execute("SELECT sha256, tags FROM image")
            if tags
        }
    finally:
        con.close()


def _ijg_scale(quality: int) -> int:
    if quality < 50:
        return 5000 // quality
    return 200 - quality * 2


def estimate_jpeg_quality(table: tuple[int, ...] | list[int]) -> int | None:
    """Closest IJG quality 1–100 for one luminance quantization table."""
    if len(table) != 64:
        return None
    best_quality = 1
    best_error: int | None = None
    for quality in range(1, 101):
        scale = _ijg_scale(quality)
        error = 0
        for base, actual in zip(_IJG_LUMA_Q50, table):
            predicted = (base * scale + 50) // 100
            if predicted < 1:
                predicted = 1
            elif predicted > 255:
                predicted = 255
            error += abs(predicted - int(actual))
        if best_error is None or error < best_error:
            best_error = error
            best_quality = quality
    return best_quality


def _dhash_bits(image: Image.Image) -> int:
    gray = image.convert("L").resize((9, 8), Image.Resampling.BOX)
    pixels = list(getattr(gray, "get_flattened_data", gray.getdata)())
    bits = 0
    for y in range(8):
        row = y * 9
        for x in range(8):
            bits = (bits << 1) | (1 if pixels[row + x] > pixels[row + x + 1] else 0)
    return bits


def header_quality(path: Path) -> dict[str, int]:
    """Pixel size, file size, and JPEG-table quality. Does not score sharpness."""
    file_bytes = path.stat().st_size
    width = 0
    height = 0
    jpeg_quality = -1
    try:
        with Image.open(path) as image:
            width, height = image.size
            tables = getattr(image, "quantization", None) or {}
            table = tables.get(0)
            if table:
                estimated = estimate_jpeg_quality(tuple(table))
                if estimated is not None:
                    jpeg_quality = estimated
    except (OSError, ValueError):
        pass
    return {
        "width": width,
        "height": height,
        "file_bytes": file_bytes,
        "jpeg_quality": jpeg_quality,
    }


def image_facts(path: Path) -> dict[str, int | None]:
    """Header quality plus the 64-bit difference hash from one open."""
    facts: dict[str, int | None] = {
        "width": 0,
        "height": 0,
        "file_bytes": path.stat().st_size,
        "jpeg_quality": -1,
        "dhash": None,
    }
    try:
        with Image.open(path) as image:
            facts["width"], facts["height"] = image.size
            tables = getattr(image, "quantization", None) or {}
            table = tables.get(0)
            if table:
                estimated = estimate_jpeg_quality(tuple(table))
                if estimated is not None:
                    facts["jpeg_quality"] = estimated
            facts["dhash"] = _dhash_bits(image)
    except (OSError, ValueError):
        return facts
    return facts


def difference_hash(path: Path) -> int | None:
    """64-bit difference hash. None when the file cannot be opened as an image."""
    try:
        with Image.open(path) as image:
            return _dhash_bits(image)
    except (OSError, ValueError):
        return None


def _hamming(left: int, right: int) -> int:
    return (left ^ right).bit_count()


def _visual_keepers(
    items: list[tuple[Path, int | None]],
    galleries: Path,
) -> dict[Path, tuple[str, int]]:
    """Map each file to its visual keeper path and the bit distance to that keeper."""
    parent = list(range(len(items)))

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    hashed = [(index, digest) for index, (_, digest) in enumerate(items) if digest is not None]
    for left in range(len(hashed)):
        left_index, left_hash = hashed[left]
        for right in range(left + 1, len(hashed)):
            right_index, right_hash = hashed[right]
            if _hamming(left_hash, right_hash) <= DHASH_MAX_DISTANCE:
                parent[find(right_index)] = find(left_index)

    groups: dict[int, list[int]] = defaultdict(list)
    for index in range(len(items)):
        groups[find(index)].append(index)

    assigned: dict[Path, tuple[str, int]] = {}
    for indexes in groups.values():
        paths = [items[index][0] for index in indexes]
        keeper = pick_keeper(paths, galleries)
        keeper_rel = keeper.relative_to(galleries).as_posix()
        keeper_hash = next(digest for path, digest in items if path == keeper)
        for index in indexes:
            path, digest = items[index]
            distance = 0 if digest is None or keeper_hash is None else _hamming(digest, keeper_hash)
            assigned[path] = (keeper_rel, distance)
    return assigned


def _rgb_small(path: Path):
    """RGB view with long side <= 640, and Laplacian variance of that view."""
    import cv2

    bgr = cv2.imread(str(path))
    if bgr is None:
        return None
    height, width = bgr.shape[:2]
    long_side = max(height, width)
    if long_side > 640:
        scale = 640 / long_side
        bgr = cv2.resize(
            bgr,
            (max(1, int(width * scale)), max(1, int(height * scale))),
            interpolation=cv2.INTER_AREA,
        )
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    sharpness = round(float(cv2.Laplacian(gray, cv2.CV_64F).var()), 2)
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), sharpness


def _point(landmarks, index: int) -> tuple[float, float, float]:
    point = landmarks[index]
    visible = point.visibility if point.visibility is not None else point.presence
    return point.x, point.y, 0.0 if visible is None else visible


class LaneTagger:
    """CPU eligibility. One photo can receive several tags."""

    def __init__(self) -> None:
        if "mediapipe" not in sys.modules:
            os.environ.setdefault("CUDA_VISIBLE_DEVICES", "-1")
            os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
        import mediapipe as mp
        from mediapipe.tasks.python.core import base_options as base_options_module
        from mediapipe.tasks.python.vision import face_detector as face_detector_module
        from mediapipe.tasks.python.vision import pose_landmarker as pose_landmarker_module
        from mediapipe.tasks.python.vision.core import vision_task_running_mode as running_mode_module

        weights = Path(__file__).resolve().parents[1] / "models" / "cpu_lanes"
        options = base_options_module.BaseOptions
        mode = running_mode_module.VisionTaskRunningMode.IMAGE
        self._mp = mp
        self._face = face_detector_module.FaceDetector.create_from_options(
            face_detector_module.FaceDetectorOptions(
                base_options=options(model_asset_path=str(weights / "blaze_face_short_range.tflite")),
                running_mode=mode,
                min_detection_confidence=0.5,
            )
        )
        self._pose = pose_landmarker_module.PoseLandmarker.create_from_options(
            pose_landmarker_module.PoseLandmarkerOptions(
                base_options=options(model_asset_path=str(weights / "pose_landmarker_lite.task")),
                running_mode=mode,
                num_poses=1,
                min_pose_detection_confidence=0.5,
                min_pose_presence_confidence=0.5,
                min_tracking_confidence=0.5,
            )
        )

    def close(self) -> None:
        self._face.close()
        self._pose.close()

    def tag(self, path: Path) -> dict[str, str | float]:
        loaded = _rgb_small(path)
        if loaded is None:
            return {
                "use_face": "no",
                "use_frame": "no",
                "use_ptosis": "no",
                "use_vaginal": "unmeasured",
                "use_act": "unmeasured",
                "analysis_reason": "unreadable",
                "sharpness": -1.0,
            }
        rgb, sharpness = loaded
        face_use, face_count, face_area = self._face_lane(rgb)
        frame_use, ptosis_use, frame_reason, ptosis_reason = self._pose_lanes(rgb)
        act_use = "partner" if face_count >= 2 else "unmeasured"
        reason = "|".join(
            (
                f"face:{face_use}:{face_count}:{face_area:.2f}",
                frame_reason,
                ptosis_reason,
                "vaginal:unmeasured",
                f"act:{act_use}",
            )
        )
        return {
            "use_face": face_use,
            "use_frame": frame_use,
            "use_ptosis": ptosis_use,
            "use_vaginal": "unmeasured",
            "use_act": act_use,
            "analysis_reason": reason,
            "sharpness": sharpness,
        }

    def _image(self, rgb):
        return self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=rgb)

    def _face_lane(self, rgb) -> tuple[str, int, float]:
        found = self._face.detect(self._image(rgb))
        height, width = rgb.shape[:2]
        frame = float(height * width)
        areas: list[float] = []
        for detection in found.detections or []:
            score = float(detection.categories[0].score) if detection.categories else 0.0
            if score < 0.5:
                continue
            box = detection.bounding_box
            areas.append(max(0.0, box.width) * max(0.0, box.height) / frame)
        largest = max(areas) if areas else 0.0
        use = "yes" if largest >= FACE_MIN_AREA else "no"
        return use, len(areas), largest

    def _pose_lanes(self, rgb) -> tuple[str, str, str, str]:
        found = self._pose.detect(self._image(rgb))
        landmarks = found.pose_landmarks[0] if found.pose_landmarks else None
        if landmarks is None:
            return "no", "no", "frame:no:no_pose", "ptosis:no:no_pose"
        left_shoulder, right_shoulder = _point(landmarks, 11), _point(landmarks, 12)
        left_hip, right_hip = _point(landmarks, 23), _point(landmarks, 24)
        left_wrist, right_wrist = _point(landmarks, 15), _point(landmarks, 16)
        shoulders = left_shoulder[2] >= POSE_VISIBLE and right_shoulder[2] >= POSE_VISIBLE
        hips = left_hip[2] >= POSE_VISIBLE and right_hip[2] >= POSE_VISIBLE
        if not shoulders:
            return "no", "no", "frame:no:shoulders", "ptosis:no:shoulders"
        shoulder_y = (left_shoulder[1] + right_shoulder[1]) / 2
        shoulder_x = (left_shoulder[0] + right_shoulder[0]) / 2
        shoulder_width = abs(left_shoulder[0] - right_shoulder[0])
        wrists_up = (
            left_wrist[2] >= 0.4
            and right_wrist[2] >= 0.4
            and left_wrist[1] < shoulder_y - 0.02
            and right_wrist[1] < shoulder_y - 0.02
        )
        if not hips:
            ptosis = "no" if wrists_up else "candidate"
            ptosis_reason = "ptosis:no:arms_up" if wrists_up else "ptosis:candidate:chest_crop"
            return "no", ptosis, "frame:no:hips", ptosis_reason
        hip_y = (left_hip[1] + right_hip[1]) / 2
        hip_x = (left_hip[0] + right_hip[0]) / 2
        torso = hip_y - shoulder_y
        frame = "yes" if torso >= FRAME_TORSO_MIN else "no"
        frame_reason = f"frame:{frame}:{torso:.2f}"
        if wrists_up:
            return frame, "no", frame_reason, "ptosis:no:arms_up"
        if torso < LEAN_TORSO_MIN and abs(shoulder_x - hip_x) > 0.12:
            return frame, "no", frame_reason, "ptosis:no:torso_horizontal"
        if torso >= UPRIGHT_TORSO_MIN:
            return frame, "candidate", frame_reason, "ptosis:candidate:upright"
        if torso >= LEAN_TORSO_MIN and shoulder_width >= 0.15:
            return frame, "candidate", frame_reason, "ptosis:candidate:lean"
        return frame, "no", frame_reason, "ptosis:no:torso_short"


def _folder(relative: str) -> str:
    parts = relative.split("/")
    if len(parts) >= 2 and parts[0] == "stages":
        return parts[1]
    return parts[-2] if len(parts) > 1 else ""


def intake(slug: str) -> dict:
    galleries = gallery_dir(slug)
    parent = galleries / "stages" / "10_dup_clean"
    if not parent.is_dir():
        raise FileNotFoundError(parent)
    images = iter_gallery_images(parent)
    by_sha: dict[str, list[Path]] = defaultdict(list)
    visual_input: list[tuple[Path, int | None]] = []
    dhash_of: dict[Path, int | None] = {}
    facts_of: dict[Path, dict[str, int | None]] = {}
    lanes: dict[Path, dict[str, str | float]] = {}
    tagger = LaneTagger()
    try:
        for image in images:
            digest = file_sha256(image)
            facts = image_facts(image)
            bits = facts["dhash"]
            by_sha[digest].append(image)
            visual_input.append((image, bits))
            dhash_of[image] = bits
            facts_of[image] = facts
            lanes[image] = tagger.tag(image)
    finally:
        tagger.close()
    visual = _visual_keepers(visual_input, galleries)

    path = db_path(slug)
    kept_tags = _prior_tags(path)
    now = datetime.now(timezone.utc).isoformat()
    rows = []
    extra = 0
    visual_extra = 0
    for digest, paths in sorted(by_sha.items()):
        keeper = pick_keeper(paths, galleries)
        keeper_rel = keeper.relative_to(galleries).as_posix()
        for image in sorted(paths, key=lambda item: item.relative_to(galleries).as_posix().lower()):
            relative = image.relative_to(galleries).as_posix()
            role = "keeper" if image == keeper else "duplicate"
            if role == "duplicate":
                extra += 1
            visual_keeper, visual_distance = visual[image]
            if visual_keeper != relative:
                visual_extra += 1
            dhash_bits = dhash_of[image]
            lane = lanes[image]
            facts = facts_of[image]
            rows.append(
                (
                    relative,
                    digest,
                    image.name,
                    _folder(relative),
                    kept_tags.get(digest, ""),
                    now,
                    role,
                    keeper_rel,
                    "" if dhash_bits is None else f"{dhash_bits:016x}",
                    visual_distance,
                    visual_keeper,
                    lane["use_face"],
                    lane["use_frame"],
                    lane["use_ptosis"],
                    lane["use_vaginal"],
                    lane["use_act"],
                    lane["analysis_reason"],
                    int(facts["width"] or 0),
                    int(facts["height"] or 0),
                    int(facts["file_bytes"] or 0),
                    int(facts["jpeg_quality"] if facts["jpeg_quality"] is not None else -1),
                    float(lane["sharpness"]),
                )
            )

    con = sqlite3.connect(path)
    con.execute("DROP TABLE IF EXISTS image")
    con.executescript(SCHEMA)
    con.executemany(
        """
        INSERT INTO image (
          relative_path, sha256, filename, folder, tags, updated_at, role, keeper_path,
          dhash, visual_distance, visual_keeper_path,
          use_face, use_frame, use_ptosis, use_vaginal, use_act, analysis_reason,
          width, height, file_bytes, jpeg_quality, sharpness
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )
    con.commit()
    con.close()
    return {
        "db": str(path),
        "images": len(rows),
        "unique_sha": len(by_sha),
        "duplicate_copies": extra,
        "visual_copies": visual_extra,
        "dhash_max_distance": DHASH_MAX_DISTANCE,
        "use_face_yes": sum(row[11] == "yes" for row in rows),
        "use_frame_yes": sum(row[12] == "yes" for row in rows),
        "use_ptosis_candidate": sum(row[13] == "candidate" for row in rows),
        "use_act_partner": sum(row[15] == "partner" for row in rows),
        "use_vaginal": "unmeasured",
        "median_long_side": _median([max(row[17], row[18]) for row in rows if row[17] and row[18]]),
        "median_jpeg_quality": _median([row[20] for row in rows if row[20] >= 0]),
        "median_sharpness": _median([row[21] for row in rows if row[21] >= 0]),
        "method": "sha256+dhash+cpu_lanes+header_quality",
    }


def _median(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2


def _ensure_quality_columns(con: sqlite3.Connection) -> None:
    present = {row[1] for row in con.execute("PRAGMA table_info(image)")}
    for name, declaration in QUALITY_COLUMNS:
        if name not in present:
            con.execute(f"ALTER TABLE image ADD COLUMN {name} {declaration}")


def backfill_quality(slug: str) -> dict:
    """Write header quality onto existing intake rows. Leaves lane tags in place.

    Sharpness stays -1. A full intake fills it from the lane-tag decode.
    """
    galleries = gallery_dir(slug)
    path = db_path(slug)
    con = sqlite3.connect(path)
    try:
        tables = {row[0] for row in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "image" not in tables:
            raise FileNotFoundError(path)
        _ensure_quality_columns(con)
        relatives = [row[0] for row in con.execute("SELECT relative_path FROM image ORDER BY relative_path")]
        updated = 0
        missing = 0
        for relative in relatives:
            image = galleries / Path(relative)
            if not image.is_file():
                missing += 1
                continue
            facts = header_quality(image)
            con.execute(
                """
                UPDATE image
                SET width=?, height=?, file_bytes=?, jpeg_quality=?
                WHERE relative_path=?
                """,
                (facts["width"], facts["height"], facts["file_bytes"], facts["jpeg_quality"], relative),
            )
            updated += 1
            if updated % 500 == 0:
                con.commit()
                print(f"quality {updated}/{len(relatives)}", flush=True)
        con.commit()
        measured = con.execute("SELECT width, height, jpeg_quality FROM image WHERE width > 0 AND height > 0").fetchall()
    finally:
        con.close()
    return {
        "db": str(path),
        "rows": len(relatives),
        "updated": updated,
        "missing": missing,
        "median_long_side": _median([max(row[0], row[1]) for row in measured]),
        "median_jpeg_quality": _median([row[2] for row in measured if row[2] >= 0]),
        "sharpness": "left_unmeasured",
        "method": "header_quality",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--slug", required=True)
    parser.add_argument(
        "--quality-backfill",
        action="store_true",
        help="Add width, height, file size, and JPEG quality to an existing intake table.",
    )
    args = parser.parse_args()
    result = backfill_quality(args.slug) if args.quality_backfill else intake(args.slug)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
