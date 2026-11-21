"""Repair body_calib MATRIX.json after bad write; add L1b + fix Yogi lora paths."""
from __future__ import annotations

import json
from pathlib import Path

P = Path(__file__).resolve().parents[1] / "manual_analysis" / "matrices" / "body_calib" / "MATRIX.json"


def main() -> int:
    raw = P.read_text(encoding="utf-8")
    # strip accidental trailing \n literal from prior broken write
    if raw.rstrip().endswith("\\n"):
        raw = raw.rstrip()[:-2].rstrip() + "\n"
    # if still broken, take first JSON object only
    try:
        m = json.loads(raw)
    except json.JSONDecodeError as e:
        end = e.pos
        m = json.loads(raw[:end])
        print(f"trimmed extra data after pos {end}")

    for c in m["checkpoints"]:
        if c["id"] == "ultra_bsy_yogi":
            c["loras"] = [
                {
                    "name": "SDXL\\LargeBreasts_By_Stable_Yogi_SD_V1.safetensors",
                    "weight_model": 0.6,
                    "weight_clip": 0.6,
                }
            ]
            c["skip_queue_default"] = True
        if c["id"] == "crp_v17_yogi":
            c["loras"] = [
                {
                    "name": "Pony\\anatomy\\LargeBreasts_By_Stable_Yogi_PD_V1.safetensors",
                    "weight_model": 0.6,
                    "weight_clip": 0.6,
                }
            ]
            c["skip_queue_default"] = True

    subj = (
        "1girl, 24, (fair skin:1.2), eastern european woman, polish woman, "
        "long blonde hair, blue eyes, high cheekbones, slim waist, "
        "very large natural breasts, huge breasts, heavy breasts"
    )
    neg = (
        "flat chest, small breasts, tiny breasts, medium breasts, "
        "enormous breasts, gigantic breasts, hyper breasts"
    )
    ids = {ph["id"] for ph in m["phases"]}
    if "L1b_huge_lean" not in ids:
        idx = next(i for i, ph in enumerate(m["phases"]) if ph["id"] == "L1_tank") + 1
        new_phases = [
            (
                "L1b_huge_kneel",
                "1girl, solo, nude, kneeling, hands on thighs, looking at viewer, full body",
                "simple studio, soft key light, 50mm",
            ),
            (
                "L1b_huge_lean",
                "1girl, solo, nude, leaning forward, hands on knees, looking at viewer, full body, breasts hanging",
                "simple studio, soft key light, 50mm",
            ),
            (
                "L1b_huge_stand3q",
                "1girl, solo, nude, standing, three-quarter view, looking at viewer, full body, side light, natural breast hang",
                "simple studio, soft key light, 50mm, three-quarter view",
            ),
        ]
        for pid, act, cam in new_phases:
            m["phases"].insert(
                idx,
                {
                    "id": pid,
                    "axis": "pose",
                    "camera": cam,
                    "act": act,
                    "use_opposite_neg": True,
                    "per_subject_neg": True,
                    "as_exercise": False,
                    "grade": "pose_hang_huge",
                    "notes": "Post-L0b: huge synonym locked with very large.",
                    "subjects": [
                        {
                            "key": "huge_" + pid.split("_")[-1],
                            "subject": subj,
                            "neg_opposite": neg,
                        }
                    ],
                },
            )
            idx += 1

    P.write_text(json.dumps(m, indent=2) + "\n", encoding="utf-8")
    print("phases:", [ph["id"] for ph in m["phases"]])
    for c in m["checkpoints"]:
        if "yogi" in c["id"]:
            print(c["id"], c["loras"][0]["name"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
