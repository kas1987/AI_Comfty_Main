"""Fluid Act subject index.

Unknown women stay on their own row until someone names them.
Per-frame scores stay in the JSON next to the frames.

  python scripts/fluid_acts_db.py init
  python scripts/fluid_acts_db.py show
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path
from training_paths import TRAINING_ROOT

_SCRIPTS = Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from db_paths import FLUID_ACTS_DB

SCHEMA = """
CREATE TABLE IF NOT EXISTS fluid_subject (
    subject_id TEXT PRIMARY KEY,
    label TEXT NOT NULL,
    identity_status TEXT NOT NULL,
    atlas_slug TEXT,
    watermark TEXT,
    notes TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS fluid_act (
    act_id TEXT PRIMARY KEY,
    subject_id TEXT NOT NULL REFERENCES fluid_subject(subject_id),
    act TEXT NOT NULL,
    video_path TEXT NOT NULL,
    window_clock TEXT NOT NULL,
    count_from TEXT NOT NULL,
    hand_penis_count INTEGER,
    vlm_spray_runs INTEGER,
    thick_rope_count INTEGER,
    coverage_pct_peak INTEGER,
    coverage_pct_end INTEGER,
    notes TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS fluid_evidence (
    evidence_id TEXT PRIMARY KEY,
    act_id TEXT NOT NULL REFERENCES fluid_act(act_id),
    kind TEXT NOT NULL,
    path TEXT NOT NULL,
    clock TEXT,
    note TEXT NOT NULL
);
"""

SUBJECT = (
    "unknown_hardx_blowbang_v01",
    "Unknown woman — HardX blowbang compilation, 1:40–4:35 window",
    "unknown",
    None,
    "HardX",
    "Not Kira Queen. Do not assign an Atlas slug until she is identified. "
    "The April pack Ashley Adams tag belongs to a different video (z0EjPKEN29S), not this clip.",
)

ACT = (
    "unknown_hardx_blowbang_v01__facial_0140_0435",
    "unknown_hardx_blowbang_v01",
    "facial",
    str(TRAINING_ROOT / r"blowbang_bukkake\videos\EPORNER.COM - [DtqXn5SIAfA] Bukkake  Blowbang Comp v01 (1080).mp4"),
    "01:40–04:35",
    "f_0008.jpg (01:47)",
    5,
    10,
    16,
    100,
    100,
    "Hand count is five penises from f_0008, not from 01:40. "
    "The VLM spray-run count is 10 because a run splits after two idle seconds. "
    "Thick-rope rule kept 16 medium stretches of at least 1 second; none were marked thick. "
    "Expressions on 169 scored frames: excited 110, happy 35, neutral 24.",
)

EVIDENCE = [
    (
        "cuts_34",
        "unknown_hardx_blowbang_v01__facial_0140_0435",
        "cut_list",
        str(TRAINING_ROOT / r"blowbang_bukkake\FLUID_SHOTS.json"),
        None,
        "34 hard-cut shot starts on the full compilation. Scene threshold 0.28. The 42:18–43:03 cluster is the same couch shot as 42:09.",
    ),
    (
        "strip_1s",
        "unknown_hardx_blowbang_v01__facial_0140_0435",
        "second_strip",
        str(TRAINING_ROOT / r"blowbang_bukkake\fluid\t00100_t00275"),
        "01:40–04:35",
        "176 frames, start_sec 100, step 1. Count begins at f_0008. Tally: FLUID_VLM.json.",
    ),
    (
        "strip_half",
        "unknown_hardx_blowbang_v01__facial_0140_0435",
        "half_strip",
        str(TRAINING_ROOT / r"blowbang_bukkake\fluid\t00100_t00275\half_0036_0050"),
        "02:15–02:29",
        "29 frames, start_sec 135, step 0.5. f_0004 is 02:16.5, rope already on the nose.",
    ),
    (
        "strip_flight",
        "unknown_hardx_blowbang_v01__facial_0140_0435",
        "flight_strip",
        str(TRAINING_ROOT / r"blowbang_bukkake\fluid\t00100_t00275\half_0036_0050\flight_0003_0004"),
        "02:16.0–02:16.6",
        "7 frames, start_sec 136.0, step 0.1. Mid-flight pass: FLIGHT_VLM.json.",
    ),
    (
        "mid_0216_3",
        "unknown_hardx_blowbang_v01__facial_0140_0435",
        "mid_flight",
        str(TRAINING_ROOT / r"blowbang_bukkake\fluid\t00100_t00275\half_0036_0050\flight_0003_0004\mid_flight\f_0004.jpg"),
        "02:16.3",
        "Thin strand still in the air. This is the frame the half-second grid missed.",
    ),
    (
        "mid_0216_4",
        "unknown_hardx_blowbang_v01__facial_0140_0435",
        "mid_flight",
        str(TRAINING_ROOT / r"blowbang_bukkake\fluid\t00100_t00275\half_0036_0050\flight_0003_0004\mid_flight\f_0005.jpg"),
        "02:16.4",
        "Strand still bridging tip and face.",
    ),
    (
        "mid_0216_5",
        "unknown_hardx_blowbang_v01__facial_0140_0435",
        "mid_flight",
        str(TRAINING_ROOT / r"blowbang_bukkake\fluid\t00100_t00275\half_0036_0050\flight_0003_0004\mid_flight\f_0006.jpg"),
        "02:16.5",
        "Same string, rope now on the nose. This is half-strip f_0004.",
    ),
    (
        "redcouch_strip",
        "unknown_hardx_redcouch_t01500__facial",
        "second_strip",
        str(TRAINING_ROOT / r"blowbang_bukkake\fluid\t01500_t01525"),
        "25:00–25:25",
        "26 frames, start_sec 1500, step 1. 0 VLM errors. One spray run 25:00–25:23. One medium-rope stretch 25:09–25:13.",
    ),
    (
        "whitetile_strip",
        "unknown_hardx_whitetile_t01550__facial",
        "second_strip",
        str(TRAINING_ROOT / r"blowbang_bukkake\fluid\t01550_t01650"),
        "25:26–27:30",
        "125 frames, start_sec 1526, step 1. 0 VLM errors. Spray runs 25:26–27:09 and 27:14–27:25. Fifteen medium-rope stretches.",
    ),
]

EXTRA_SUBJECTS = [
    (
        "unknown_hardx_redcouch_t01500",
        "Unknown woman — HardX blowbang compilation, red chair, 25:00–25:25",
        "unknown",
        None,
        "HardX",
        "Not the wood-floor woman (unknown_hardx_blowbang_v01) and not the white-tile woman who starts at the 25:25 cut. Brown hair, red chair, beige tile. No Atlas slug.",
    ),
    (
        "unknown_hardx_whitetile_t01550",
        "Unknown woman — HardX blowbang compilation, white tile, 25:26–27:30",
        "unknown",
        None,
        "HardX",
        "Not the red-chair woman and not the wood-floor woman. Darker hair, white tile. Window starts just after the 25:25 cut and ends at t01650, before the 27:37 cut. No Atlas slug.",
    ),
]

EXTRA_ACTS = [
    (
        "unknown_hardx_redcouch_t01500__facial",
        "unknown_hardx_redcouch_t01500",
        "facial",
        str(TRAINING_ROOT / r"blowbang_bukkake\videos\EPORNER.COM - [DtqXn5SIAfA] Bukkake  Blowbang Comp v01 (1080).mp4"),
        "25:00–25:25",
        "f_0001.jpg (25:00)",
        None,
        1,
        1,
        100,
        100,
        "Not hand-counted. VLM: 26 frames, 0 errors, 1 spray run, sides left/right/above with no stable mark. "
        "Expressions: excited 10, happy 7, overwhelmed 6, neutral 3. "
        "mid_shot_count 20 is spraying frames, not the air-gap mid-flight pass.",
    ),
    (
        "unknown_hardx_whitetile_t01550__facial",
        "unknown_hardx_whitetile_t01550",
        "facial",
        str(TRAINING_ROOT / r"blowbang_bukkake\videos\EPORNER.COM - [DtqXn5SIAfA] Bukkake  Blowbang Comp v01 (1080).mp4"),
        "25:26–27:30",
        "f_0001.jpg (25:26)",
        None,
        2,
        15,
        100,
        100,
        "Not hand-counted. VLM: 125 frames, 0 errors, 2 spray runs. "
        "Sides grouped as right/black_sock, above/white_sock, left/white_sock; marks are not identity. "
        "Expressions: overwhelmed 70, excited 40, neutral 13, happy 2. "
        "mid_shot_count 102 is spraying frames, not the air-gap mid-flight pass.",
    ),
]


def connect() -> sqlite3.Connection:
    FLUID_ACTS_DB.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(FLUID_ACTS_DB)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return db


def init() -> None:
    with connect() as db:
        db.executemany(
            """
            INSERT INTO fluid_subject (
                subject_id, label, identity_status, atlas_slug, watermark, notes
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(subject_id) DO UPDATE SET
                label = excluded.label,
                identity_status = excluded.identity_status,
                atlas_slug = excluded.atlas_slug,
                watermark = excluded.watermark,
                notes = excluded.notes
            """,
            [SUBJECT, *EXTRA_SUBJECTS],
        )
        db.executemany(
            """
            INSERT INTO fluid_act (
                act_id, subject_id, act, video_path, window_clock, count_from,
                hand_penis_count, vlm_spray_runs, thick_rope_count,
                coverage_pct_peak, coverage_pct_end, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(act_id) DO UPDATE SET
                subject_id = excluded.subject_id,
                act = excluded.act,
                video_path = excluded.video_path,
                window_clock = excluded.window_clock,
                count_from = excluded.count_from,
                hand_penis_count = excluded.hand_penis_count,
                vlm_spray_runs = excluded.vlm_spray_runs,
                thick_rope_count = excluded.thick_rope_count,
                coverage_pct_peak = excluded.coverage_pct_peak,
                coverage_pct_end = excluded.coverage_pct_end,
                notes = excluded.notes
            """,
            [ACT, *EXTRA_ACTS],
        )
        db.executemany(
            """
            INSERT INTO fluid_evidence (evidence_id, act_id, kind, path, clock, note)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(evidence_id) DO UPDATE SET
                act_id = excluded.act_id,
                kind = excluded.kind,
                path = excluded.path,
                clock = excluded.clock,
                note = excluded.note
            """,
            EVIDENCE,
        )
    print(FLUID_ACTS_DB)


def show() -> None:
    with connect() as db:
        rows = db.execute(
            """
            SELECT s.subject_id, s.identity_status, s.atlas_slug, s.label,
                   a.act_id, a.window_clock, a.hand_penis_count, a.vlm_spray_runs
            FROM fluid_subject s
            LEFT JOIN fluid_act a ON a.subject_id = s.subject_id
            ORDER BY s.subject_id
            """
        ).fetchall()
    for row in rows:
        slug = row["atlas_slug"] or "—"
        print(
            f"{row['subject_id']}  status={row['identity_status']}  atlas={slug}\n"
            f"  {row['label']}\n"
            f"  act {row['act_id']}  {row['window_clock']}  "
            f"hand={row['hand_penis_count']}  spray_runs={row['vlm_spray_runs']}"
        )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("command", choices=("init", "show"))
    args = ap.parse_args()
    if args.command == "init":
        init()
    else:
        show()


if __name__ == "__main__":
    main()
