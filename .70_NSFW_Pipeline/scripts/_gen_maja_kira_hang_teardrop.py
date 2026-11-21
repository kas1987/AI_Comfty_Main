"""Build maja_kira_hang_teardrop_board — deep teardrop/pendulous sag proof poses."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "manual_analysis" / "matrices" / "maja_kira_hang_teardrop_1p3_board"

# Hang-first Soft Size. Weighted pendulous for deliberate sag (not lived-in default).
# Yogi omitted / light — @0.6 firms hang (CONTEXT Breast Hang Shape).
# 1.2 graded: some hang on lean, still firm-round → bump to 1.3 (user 2026-10-04).
SIZE = (
    "large natural breasts, heavy breasts, "
    "(pendulous:1.3) teardrop breasts, sagging breasts, soft natural hang, subtle asymmetry, "
    "natural sag, gravity on breasts"
)
SIZE_NEG = (
    "flat chest, small breasts, medium breasts, "
    "perky breasts, firm breasts, round breasts, lifted breasts, "
    "implants, fake breasts, balloon breasts, "
    "enormous breasts, gigantic breasts, hyper breasts"
)
ANAT_NEG = (
    "extra fingers, mutated hands, bad anatomy, phone, smartphone, cellphone, "
    "holding phone, outdoor street, watermark, text, logo"
)

MAJA = f"1girl, 24, fair skin, polish woman, long blonde hair, blue eyes, {SIZE}"
KIRA = (
    "1girl, 26, fair skin, russian woman, long black hair, blue eyes, "
    "angular face, high cheekbones, full lips, narrow jaw, slim waist, "
    f"narrow hips, cinched waist, bust-dominant silhouette, {SIZE}"
)
NEG_MAJA = f"{SIZE_NEG}, wide hips, thick thighs, pear shaped, hip-dominant, {ANAT_NEG}"
NEG_KIRA = f"{SIZE_NEG}, wide hips, thick thighs, pear shaped, hip-dominant, {ANAT_NEG}"

# Light Yogi only on Ultra (Soft Size weak bare); CRP hang-better without firming LoRA.
LORA_ULTRA_LIGHT = [
    {
        "name": "SDXL\\LargeBreasts_By_Stable_Yogi_SD_V1.safetensors",
        "weight_model": 0.35,
        "weight_clip": 0.35,
    }
]

CAM = "candid soft light, bedroom, shallow depth of field"

# Hang proof = lean / side / all-fours — not supine front or upright stand-front.
PHASES = [
    (
        "H01_lean_forward_kneel",
        CAM + ", three-quarter from side-front, eye level",
        "1girl, solo, nude, kneeling on bed, leaning forward, breasts hanging down with gravity, "
        "looking at viewer, soft smile, hang proof pose",
    ),
    (
        "H02_all_fours_side",
        CAM + ", true side three-quarter, cowboy shot",
        "1girl, solo, nude, on all fours on bed, side view, breasts hanging pendulous teardrop, "
        "looking at viewer, soft expression, hang silhouette clear",
    ),
    (
        "H03_bent_over_profile",
        CAM + ", side profile, soft window light",
        "1girl, solo, nude, standing bent over hands on bed, side profile, "
        "heavy teardrop breasts hanging down, looking back at viewer, soft smile",
    ),
    (
        "H04_seated_lean_elbows",
        CAM + ", eye level three-quarter, silk sheets",
        "1girl, solo, nude, sitting on bed leaning forward on elbows, "
        "breasts hanging soft and heavy, looking up at viewer, parted lips",
    ),
    (
        "H05_standing_34_arms_up",
        CAM + ", true three-quarter view, full upper body",
        "1girl, solo, nude, standing three-quarter turn, arms raised loosely, "
        "soft heavy teardrop hang visible from angle, looking at viewer, calm expression",
    ),
    (
        "H06_hands_knees_look_up",
        CAM + ", from slightly above, upper body",
        "1girl, solo, nude, on hands and knees, looking up at viewer, "
        "breasts hanging freely downward, natural sag, eager soft eyes",
    ),
    (
        "H07_thin_tank_lean",
        CAM + ", eye level cowboy, soft lamp",
        "1girl, solo, wearing thin white tank top no bra, leaning forward, "
        "heavy soft hang under thin fabric, clothed, looking at viewer, soft smile",
    ),
    (
        "H08_side_lying_stack",
        CAM + ", side view close upper body",
        "1girl, solo, nude, lying on side, breasts stacking with soft hang, "
        "teardrop shape clear, looking at viewer, intimate editorial",
    ),
    (
        "H09_editorial_lean_window",
        "penthouse soft beauty light, three-quarter lean, night city window bokeh",
        "1girl, solo, nude, leaning toward window railing, torso angled, "
        "heavy natural teardrop hang, looking at viewer, glamorous soft expression",
    ),
    (
        "H10_cowgirl_lean_hang",
        CAM + ", eye level from below slight, cowboy shot",
        "1girl, nude, cowgirl, woman on top leaning forward toward viewer, "
        "breasts hanging down with gravity while riding, vaginal sex, "
        "looking at viewer, pleasure expression, exactly two people",
    ),
    (
        "H11_doggy_side_hang",
        CAM + ", side three-quarter rear-side",
        "1girl, nude, doggy style, on all fours, side angle so hanging breasts visible, "
        "vaginal sex from behind, looking back, soft moan, bedroom, exactly two people",
    ),
    (
        "H12_bj_lean_hang_pov",
        "pov from above, soft bedroom light, close upper body",
        "1girl, pov, nude, kneeling leaning forward, blowjob, "
        "breasts hanging soft heavy teardrop below, looking up at viewer, "
        "eyes on camera, saliva, hang visible in frame",
    ),
]


def _ckpt(cid, label, family, checkpoint, quality, sampler, scheduler, cfg, loras):
    return {
        "id": cid,
        "label": label,
        "family": family,
        "checkpoint": checkpoint,
        "quality": quality,
        "neg_base": (
            "anime, cartoon, watermark, text, logo, phone, smartphone, cellphone, "
            "holding phone, implants, perky breasts, fake breasts, balloon breasts, "
            "firm breasts, round breasts, lifted breasts"
        ),
        "steps": 30,
        "cfg": cfg,
        "sampler": sampler,
        "scheduler": scheduler,
        "loras": loras,
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    phases = []
    for pid, camera, act in PHASES:
        ph = {
            "id": pid,
            "axis": "hang_teardrop",
            "tier": "hang_proof",
            "camera": camera,
            "act": act,
            "use_opposite_neg": True,
            "per_subject_neg": True,
            "as_exercise": False,
            "allow_clothes": "tank" in act or "clothed" in act,
            "grade": "hang_teardrop",
        }
        if ph["allow_clothes"]:
            ph["subjects"] = [
                {
                    "key": "maja_lewandowska",
                    "subject": MAJA + ", wearing thin white tank top, no bra",
                    "neg_opposite": NEG_MAJA + ", nude, topless, naked",
                },
                {
                    "key": "kira_queen",
                    "subject": KIRA + ", wearing thin white tank top, no bra",
                    "neg_opposite": NEG_KIRA + ", nude, topless, naked",
                },
            ]
        phases.append(ph)

    # v17 first — best nude soft hang per CONTEXT
    matrix = {
        "id": "maja_kira_hang_teardrop_1p3_board",
        "version": 2,
        "updated_at": "2026-10-04",
        "hypothesis": (
            "Deep teardrop / pendulous sag for Maja + Kira — weight bump. "
            "1.2 board: lean hang OK but still firm-round. "
            "(pendulous:1.3) + sagging breasts. Pose-first. CRP bare; Ultra Yogi SD@0.35."
        ),
        "related": {
            "characters": [
                "manual_analysis/characters/maja_lewandowska/",
                "manual_analysis/characters/kira_queen/",
            ],
            "evidence": "CONTEXT.md Breast Hang Shape · lived_in_size_mix · body RECIPE",
            "prior": "maja_kira_hang_teardrop_board @1.2 (partial v17 grades)",
        },
        "part_order": ["quality", "camera", "subject", "act"],
        "lock": {
            "seed": 162100,
            "seed_mode": "grid",
            "grid_count": 1,
            "grid_stride": 1000,
            "width": 832,
            "height": 1216,
            "loras": [],
            "stack_id": "ms_maja_kira_hang",
        },
        "camera": CAM,
        "checkpoints": [
            _ckpt(
                "crp_v17",
                "crp_v17 hang (no breast LoRA)",
                "pony",
                "Pony\\cyberrealisticPony_v170.safetensors",
                "score_9, score_8_up, score_7_up, source_real, rating:explicit, nsfw",
                "euler_ancestral",
                "normal",
                5.5,
                [],
            ),
            _ckpt(
                "crp_v18",
                "crp_v18 hang (no breast LoRA)",
                "pony",
                "Pony\\cyberrealisticPony_v180Coreshift_pruned_fp16.safetensors",
                "score_9, score_8_up, score_7_up, source_real, rating:explicit, nsfw",
                "euler_ancestral",
                "normal",
                5.5,
                [],
            ),
            _ckpt(
                "ultra_bsy",
                "ultra_bsy hang + Yogi SD@0.35",
                "sdxl",
                ".01_Best\\Ultra_Realistic_BSY_XL_V2_Patreon_Pro_Fp16_C45.safetensors",
                "raw photo, photorealistic, nsfw, candid, natural skin",
                "dpmpp_2m",
                "karras",
                6.0,
                LORA_ULTRA_LIGHT,
            ),
        ],
        "subjects": [
            {"key": "maja_lewandowska", "subject": MAJA, "neg_opposite": NEG_MAJA},
            {"key": "kira_queen", "subject": KIRA, "neg_opposite": NEG_KIRA},
        ],
        "phases": phases,
        "run": {
            "session_prefix": "maja_kira_hang_teardrop_1p3_board",
            "default_phases": [p[0] for p in PHASES],
            "script": "scripts/run_focus_matrix.py",
            "expected_jobs": "12 × 2 × 3 = 72",
            "size_lock": SIZE,
            "breast_lora": "none on CRP; Ultra SD@0.35",
            "pendulous_weight": 1.3,
        },
    }

    (OUT / "MATRIX.json").write_text(json.dumps(matrix, indent=2) + "\n", encoding="utf-8")
    (OUT / "README.md").write_text(
        "\n".join(
            [
                "# maja_kira_hang_teardrop_1p3_board",
                "",
                "Deep teardrop / pendulous sag @ **(pendulous:1.3)** — after 1.2 still too firm.",
                "",
                f"- Size: `{SIZE}`",
                "- CRP: **no** LargeBreasts Yogi",
                "- Ultra: Yogi SD @**0.35**",
                "- Queue: v17 → v18 → Ultra",
                "- Seed: `162100`",
                "",
                "```text",
                "python scripts/run_focus_matrix.py --matrix manual_analysis/matrices/maja_kira_hang_teardrop_1p3_board/MATRIX.json --queue",
                "```",
                "",
            ]
        ),
        encoding="utf-8",
    )
    print(f"wrote {OUT}")
    print(f"phases {len(phases)} jobs {len(phases)*2*3}")


if __name__ == "__main__":
    main()
