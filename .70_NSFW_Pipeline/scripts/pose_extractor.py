"""
Pose Extractor — body skeleton extraction from ref_frames using MediaPipe.
Saves OpenPose-style keypoint images + stores metadata in scene_taxonomy.db.

Usage:
  python pose_extractor.py --extract              # process all unprocessed frames
  python pose_extractor.py --extract --cat doggy  # specific act category
  python pose_extractor.py --stats                # summary table
  python pose_extractor.py --top 10 --cat cowgirl # top frames by pose confidence

Outputs:
  Pose images → D:/.000_AI_Studio_Lib/media/reference-library/pipeline/pose_frames/<frame_stem>_pose.jpg
  ComfyUI copy → D:/.000_AI/ComfyUI/input/pose/<frame_stem>_pose.jpg  (for ControlNet)
  DB table → frame_pose in scene_taxonomy.db
"""
import argparse, sqlite3, json, math
from pathlib import Path
from training_paths import SCENE_TAXONOMY_DB
from reference_media_paths import POSE_FRAMES


import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python as mptasks
from mediapipe.tasks.python import vision as mpvision

DB_PATH         = SCENE_TAXONOMY_DB
POSE_OUT        = POSE_FRAMES
COMFY_POSE      = Path("D:/.000_AI/ComfyUI/input/pose")
POSE_MODEL_PATH = Path("D:/.000_AI/Models/pose_landmarker_full.task")

POSE_OUT.mkdir(parents=True, exist_ok=True)
COMFY_POSE.mkdir(parents=True, exist_ok=True)

# ─────────────────────────────────────────────────────────────────────────────
# DB schema
# ─────────────────────────────────────────────────────────────────────────────
SCHEMA = """
CREATE TABLE IF NOT EXISTS frame_pose (
    pose_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    frame_id      INTEGER NOT NULL,
    pose_image    TEXT,
    comfy_image   TEXT,
    person_count  INTEGER DEFAULT 0,
    spine_angle   REAL,
    hip_height    REAL,
    act_hint      TEXT,
    confidence    REAL,
    keypoints     TEXT DEFAULT '{}',
    extracted_at  TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_fp_frame ON frame_pose(frame_id);
"""

# Landmark indices (same numbering as old API)
_NOSE = 0; _L_SH = 11; _R_SH = 12; _L_EL = 13; _R_EL = 14
_L_WR = 15; _R_WR = 16; _L_HP = 23; _R_HP = 24
_L_KN = 25; _R_KN = 26; _L_AN = 27; _R_AN = 28

SKELETON_CONNECTIONS = [
    (_L_SH, _R_SH, "torso"), (_L_SH, _L_HP, "torso"),
    (_R_SH, _R_HP, "torso"), (_L_HP, _R_HP, "torso"),
    (_L_SH, _L_EL, "arms"),  (_L_EL, _L_WR, "arms"),
    (_R_SH, _R_EL, "arms"),  (_R_EL, _R_WR, "arms"),
    (_L_HP, _L_KN, "legs"),  (_L_KN, _L_AN, "legs"),
    (_R_HP, _R_KN, "legs"),  (_R_KN, _R_AN, "legs"),
    (_NOSE, _L_SH, "head"),  (_NOSE, _R_SH, "head"),
]
LIMB_COLORS = {"torso": (50,200,50), "arms": (50,150,255), "legs": (220,60,60), "head": (200,160,40)}

KEY_INDICES = [_NOSE, _L_SH, _R_SH, _L_EL, _R_EL, _L_WR, _R_WR,
               _L_HP, _R_HP, _L_KN, _R_KN, _L_AN, _R_AN]
KEY_NAMES   = ["nose","left_shoulder","right_shoulder","left_elbow","right_elbow",
               "left_wrist","right_wrist","left_hip","right_hip",
               "left_knee","right_knee","left_ankle","right_ankle"]


def draw_skeleton(img: np.ndarray, lms: list) -> np.ndarray:
    h, w = img.shape[:2]
    canvas = np.zeros((h, w, 3), dtype=np.uint8)
    for a, b, grp in SKELETON_CONNECTIONS:
        try:
            ax, ay = int(lms[a].x * w), int(lms[a].y * h)
            bx, by = int(lms[b].x * w), int(lms[b].y * h)
            cv2.line(canvas, (ax, ay), (bx, by), LIMB_COLORS[grp], 3, cv2.LINE_AA)
        except Exception:
            pass
    for i in KEY_INDICES:
        try:
            x, y = int(lms[i].x * w), int(lms[i].y * h)
            cv2.circle(canvas, (x, y), 5, (255, 255, 255), -1, cv2.LINE_AA)
        except Exception:
            pass
    return canvas


def compute_spine_angle(lms: list) -> float:
    try:
        sh_x = (lms[_L_SH].x + lms[_R_SH].x) / 2
        sh_y = (lms[_L_SH].y + lms[_R_SH].y) / 2
        hp_x = (lms[_L_HP].x + lms[_R_HP].x) / 2
        hp_y = (lms[_L_HP].y + lms[_R_HP].y) / 2
        return round(math.degrees(math.atan2(abs(sh_x - hp_x), abs(sh_y - hp_y))), 1)
    except Exception:
        return -1.0


def compute_hip_height(lms: list) -> float:
    try:
        # Clamp to 0-1; values > 1.0 = hips below visible frame (partial body)
        raw = (lms[_L_HP].y + lms[_R_HP].y) / 2
        return round(min(max(raw, 0.0), 1.0), 3)
    except Exception:
        return -1.0


def infer_act(spine_angle: float, hip_height: float, person_count: int,
              visibility_avg: float = 1.0) -> str:
    """
    Infer act from spine angle + hip position.

    Reality check from stats (April 2026):
    - Most doggy frames are partial/frontal-only → spine reads upright
    - blowbang woman is genuinely upright-kneeling → correct low spine angle
    - cowgirl hips often below frame → hip_height clamps to 1.0

    Spine angle:   0° = fully upright   90° = fully horizontal
    Hip height:    0.0 = top of frame   1.0 = bottom of frame
    """
    if spine_angle < 0:
        return "unknown"
    if person_count >= 2:
        return "blowbang_multi"
    # Low visibility = partial body; don't infer confidently
    if visibility_avg < 0.4:
        return "partial_body"
    if spine_angle < 20:
        # Upright
        if hip_height >= 0.95:
            return "kneeling_upright"    # blowbang / BJ position
        if hip_height < 0.50:
            return "cowgirl"
        return "standing_or_walk"
    if spine_angle < 50:
        # Diagonal
        if hip_height < 0.55:
            return "cowgirl_leaning"
        return "doggy_or_reverse_cowgirl"
    # Mostly horizontal (spine > 50°)
    return "doggy_or_missionary"


# ─────────────────────────────────────────────────────────────────────────────

def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def extract_frames(conn: sqlite3.Connection, act_cat: str = None, limit: int = 0):
    sql = """
        SELECT rf.frame_id, rf.path, rf.act_category
        FROM ref_frame rf
        LEFT JOIN frame_pose fp ON rf.frame_id = fp.frame_id
        WHERE fp.frame_id IS NULL
        {cat_clause}
        ORDER BY rf.file_size_kb DESC
        {limit_clause}
    """.format(
        cat_clause   = f"AND rf.act_category = '{act_cat}'" if act_cat else "",
        limit_clause = f"LIMIT {limit}"                     if limit   else "",
    )
    rows = conn.execute(sql).fetchall()

    if not rows:
        print("  All frames already processed.")
        return

    opts = mpvision.PoseLandmarkerOptions(
        base_options=mptasks.BaseOptions(model_asset_path=str(POSE_MODEL_PATH)),
        running_mode=mpvision.RunningMode.IMAGE,
        num_poses=3,                          # detect up to 3 people (blowbang)
        min_pose_detection_confidence=0.4,
        min_pose_presence_confidence=0.4,
    )
    landmarker = mpvision.PoseLandmarker.create_from_options(opts)

    processed = skipped = failed = 0
    for row in rows:
        src = Path(row["path"])
        if not src.exists():
            skipped += 1
            continue

        img = cv2.imread(str(src))
        if img is None:
            skipped += 1
            continue

        rgb    = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        result = landmarker.detect(mp_img)

        if not result.pose_landmarks:
            conn.execute(
                "INSERT INTO frame_pose (frame_id, person_count, act_hint, confidence) VALUES (?,0,'no_pose',0.0)",
                (row["frame_id"],)
            )
            conn.commit()
            failed += 1
            continue

        lms    = result.pose_landmarks[0]
        conf   = round(sum(l.visibility for l in lms) / len(lms), 3)
        spine  = compute_spine_angle(lms)
        hip_h  = compute_hip_height(lms)
        act_h  = infer_act(spine, hip_h,
                           person_count=len(result.pose_landmarks),
                           visibility_avg=conf)

        skeleton   = draw_skeleton(img, lms)
        pose_path  = POSE_OUT / f"{src.stem}_pose.jpg"
        cv2.imwrite(str(pose_path), skeleton, [cv2.IMWRITE_JPEG_QUALITY, 90])

        comfy_name = f"pose_{src.stem}.jpg"
        comfy_dst  = COMFY_POSE / comfy_name
        if not comfy_dst.exists():
            import shutil
            shutil.copy2(pose_path, comfy_dst)

        kp = {KEY_NAMES[i]: [round(lms[KEY_INDICES[i]].x, 3), round(lms[KEY_INDICES[i]].y, 3)]
              for i in range(len(KEY_NAMES))}

        conn.execute("""
            INSERT INTO frame_pose
                (frame_id, pose_image, comfy_image, person_count,
                 spine_angle, hip_height, act_hint, confidence, keypoints)
            VALUES (?,?,?,?,?,?,?,?,?)
        """, (row["frame_id"], str(pose_path), comfy_name,
              len(result.pose_landmarks), spine, hip_h, act_h, conf, json.dumps(kp)))
        conn.commit()
        processed += 1

        if processed % 50 == 0:
            print(f"    {processed} done, {skipped} skipped, {failed} no-pose...")

    landmarker.close()
    print(f"  Done — {processed} extracted  |  {failed} no-pose  |  {skipped} missing")


def print_stats(conn: sqlite3.Connection):
    rows = conn.execute("""
        SELECT rf.act_category,
               COUNT(*) total,
               SUM(CASE WHEN fp.person_count > 0 THEN 1 ELSE 0 END) detected,
               ROUND(AVG(fp.spine_angle), 1) avg_spine,
               ROUND(AVG(fp.hip_height), 2)  avg_hip,
               GROUP_CONCAT(DISTINCT fp.act_hint) hints
        FROM ref_frame rf
        LEFT JOIN frame_pose fp ON rf.frame_id = fp.frame_id
        GROUP BY rf.act_category
        ORDER BY total DESC
    """).fetchall()

    print(f"\n{'Act Category':22s} {'Total':>6} {'Detected':>9} {'Spine°':>7} {'HipY':>6}  Hints")
    print("-" * 80)
    for r in rows:
        print(f"  {(r[0] or '?'):20s} {r[1]:6d} {(r[2] or 0):9d} "
              f"{(r[3] or '?'):>7}  {(r[4] or '?'):>6}  {r[5] or '—'}")


def print_top(conn: sqlite3.Connection, n: int = 10, act_cat: str = None):
    where = "WHERE fp.confidence > 0" + (f" AND rf.act_category = '{act_cat}'" if act_cat else "")
    rows = conn.execute(f"""
        SELECT rf.path, rf.act_category, fp.spine_angle, fp.hip_height,
               fp.act_hint, fp.confidence, fp.comfy_image
        FROM frame_pose fp
        JOIN ref_frame rf ON fp.frame_id = rf.frame_id
        {where}
        ORDER BY fp.confidence DESC
        LIMIT ?
    """, (n,)).fetchall()

    print(f"\n{'File':35s} {'Act':18s} {'Spine°':>6} {'HipY':>5} {'Hint':20s} {'Conf':>5}")
    print("-" * 95)
    for r in rows:
        fname = Path(r[0]).name[:33]
        print(f"  {fname:33s} {(r[1] or '?'):18s} {(r[2] or '?'):>6}  "
              f"{(r[3] or '?'):>5}  {(r[4] or '?'):20s} {r[5]:>5.2f}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--extract",    action="store_true")
    parser.add_argument("--cat",        metavar="ACT_CATEGORY")
    parser.add_argument("--limit",      type=int, default=0,
                        help="Max frames to process per run (0=all)")
    parser.add_argument("--stats",      action="store_true")
    parser.add_argument("--top",        type=int, metavar="N")
    args = parser.parse_args()

    conn = connect()

    if args.extract:
        total = conn.execute(
            "SELECT COUNT(*) FROM ref_frame" +
            (f" WHERE act_category='{args.cat}'" if args.cat else "")
        ).fetchone()[0]
        done = conn.execute(
            "SELECT COUNT(*) FROM frame_pose"
        ).fetchone()[0]
        print(f"Extracting poses...  {done}/{total} already done")
        extract_frames(conn, act_cat=args.cat, limit=args.limit)

    if args.stats or not any([args.extract, args.top]):
        print_stats(conn)

    if args.top:
        print_top(conn, n=args.top, act_cat=args.cat)

    conn.close()


if __name__ == "__main__":
    main()
