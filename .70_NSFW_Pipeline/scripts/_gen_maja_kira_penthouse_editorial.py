"""Build maja_kira_penthouse_editorial_board — Penthouse-style glam editorial + breast LoRA."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "manual_analysis" / "matrices" / "maja_kira_penthouse_editorial_board"

SIZE = "full natural breasts, large natural breasts, teardrop breasts, soft natural hang, subtle asymmetry"
SIZE_NEG = (
    "flat chest, small breasts, medium breasts, enormous breasts, gigantic breasts, "
    "implants, perky breasts, fake breasts, balloon breasts, hyper breasts"
)
ANAT_NEG = (
    "extra fingers, mutated hands, bad anatomy, phone, smartphone, cellphone, holding phone, "
    "camera in hand, selfie stick, outdoor street, watermark, text, logo"
)

MAJA = (
    "1girl, 24, fair skin, polish woman, long blonde hair, blue eyes, "
    f"{SIZE}"
)
KIRA = (
    "1girl, 26, fair skin, russian woman, long black hair, blue eyes, "
    "angular face, high cheekbones, full lips, narrow jaw, slim waist, "
    f"narrow hips, cinched waist, bust-dominant silhouette, {SIZE}"
)
NEG_MAJA = f"{SIZE_NEG}, wide hips, thick thighs, pear shaped, hip-dominant, {ANAT_NEG}"
NEG_KIRA = f"{SIZE_NEG}, wide hips, thick thighs, pear shaped, hip-dominant, {ANAT_NEG}"

LORA_PONY = [
    {
        "name": "Pony\\anatomy\\LargeBreasts_By_Stable_Yogi_PD_V1.safetensors",
        "weight_model": 0.6,
        "weight_clip": 0.6,
    }
]
LORA_SDXL = [
    {
        "name": "SDXL\\LargeBreasts_By_Stable_Yogi_SD_V1.safetensors",
        "weight_model": 0.6,
        "weight_clip": 0.6,
    }
]

# Shared editorial camera glue
PH = (
    "penthouse magazine photoshoot, editorial glamour, soft beauty lighting, "
    "shallow depth of field, film still, luxury penthouse interior"
)

PHASES = [
    (
        "E01_cover_lingerie_window",
        PH + ", eye level, three-quarter, floor-to-ceiling night city window",
        "1girl, wearing sheer black lace lingerie, standing by penthouse window, city lights bokeh, "
        "looking at viewer, soft smile, glamorous, cover pose, clothed",
    ),
    (
        "E02_silk_sheet_reclining",
        PH + ", high angle, upper body, white silk sheets",
        "1girl, nude, reclining on silk sheets, arched back slightly, looking at viewer, "
        "seductive gaze, parted lips, luxury bedroom, soft glam",
    ),
    (
        "E03_over_shoulder_nude",
        PH + ", three-quarter from behind, soft key light",
        "1girl, nude, looking back over shoulder, sitting on edge of bed, "
        "elegant pose, soft smile, penthouse bedroom, editorial nude",
    ),
    (
        "E04_leather_chair_straddle",
        PH + ", eye level, cowboy shot, leather armchair",
        "1girl, nude, sitting in black leather armchair, legs draped, "
        "looking at viewer, confident expression, luxury living room, editorial",
    ),
    (
        "E05_marble_bath_steam",
        PH + ", eye level, upper body, marble bathroom steam",
        "1girl, nude, in luxury marble bathtub, water and steam, wet skin, "
        "looking at viewer, soft pleasure expression, glamorous, editorial",
    ),
    (
        "E06_terrace_night_robe",
        PH + ", eye level, cowboy shot, private terrace night",
        "1girl, wearing open silk robe, topless under robe, city skyline night, "
        "wind in hair, looking at viewer, mysterious smile, clothed open robe",
    ),
    (
        "E07_kneeling_bed_hands",
        PH + ", eye level, cowboy shot, silk bed",
        "1girl, nude, kneeling on bed, hands on thighs, upright posture, "
        "looking at viewer, calm seductive expression, penthouse suite",
    ),
    (
        "E08_arch_back_side",
        PH + ", side profile three-quarter, soft rim light",
        "1girl, nude, lying on side on silk sheets, arched back, "
        "looking toward camera, soft smile, teardrop silhouette emphasized, editorial nude",
    ),
    (
        "E09_mirror_vanity_glam",
        PH + ", three-quarter, vanity mirror soft bulbs",
        "1girl, nude, sitting at vanity, soft glam makeup, looking at viewer via pose not phone, "
        "elegant, penthouse dressing room, editorial (no phone in hands)",
    ),
    (
        "E10_couch_lounge_nude",
        PH + ", eye level, full body lean, designer couch",
        "1girl, nude, lounging on modern designer sofa, one knee up, "
        "looking at viewer, relaxed sensual expression, luxury living room",
    ),
    (
        "E11_close_portrait_glam",
        PH + ", 85mm close-up portrait, soft beauty dish light",
        "1girl, nude shoulders, close-up face and cleavage, looking at viewer, "
        "smoldering expression, glamorous skin, magazine cover crop",
    ),
    (
        "E12_standing_sheer_curtain",
        PH + ", full body, sheer curtain backlight",
        "1girl, nude, standing behind sheer curtain, silhouette and soft reveal, "
        "looking at viewer, ethereal glam, penthouse bedroom morning light",
    ),
    (
        "E13_on_knees_reach",
        PH + ", from above slight, upper body, silk bed",
        "1girl, nude, on knees leaning forward toward camera, "
        "looking up at viewer, inviting expression, soft mouth open, editorial intimate",
    ),
    (
        "E14_afterglow_editorial",
        PH + ", eye level, cowboy shot, rumpled silk, warm practicals",
        "1girl, nude, sitting up in bed afterglow, sheet at hips, "
        "looking at viewer, soft satisfied smile, elegant not messy, penthouse suite",
    ),
]

NEG_BASE = (
    "anime, cartoon, watermark, text, logo, phone, smartphone, cellphone, holding phone, "
    "selfie, camera in hand, amateur flash, harsh phone flash, "
    "implants, perky breasts, fake breasts, balloon breasts"
)


def _ckpt(cid: str, label: str, family: str, checkpoint: str, quality: str, sampler: str, scheduler: str, cfg: float, loras: list) -> dict:
    return {
        "id": cid,
        "label": label,
        "family": family,
        "checkpoint": checkpoint,
        "quality": quality,
        "neg_base": NEG_BASE,
        "steps": 30,
        "cfg": cfg,
        "sampler": sampler,
        "scheduler": scheduler,
        "loras": loras,
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    phases = [
        {
            "id": pid,
            "axis": "penthouse_editorial",
            "tier": "T1_editorial",
            "camera": camera,
            "act": act,
            "use_opposite_neg": True,
            "per_subject_neg": True,
            "as_exercise": False,
            "allow_clothes": "lingerie" in act or "robe" in act or "clothed" in act,
            "grade": "penthouse_editorial",
        }
        for pid, camera, act in PHASES
    ]

    # Clothes lock extras on lingerie/robe phases
    for ph, (_, _, act) in zip(phases, PHASES):
        if ph.get("allow_clothes"):
            ph["subjects"] = [
                {
                    "key": "maja_lewandowska",
                    "subject": MAJA,
                    "neg_opposite": NEG_MAJA + ", nude, topless, naked",
                },
                {
                    "key": "kira_queen",
                    "subject": KIRA,
                    "neg_opposite": NEG_KIRA + ", nude, topless, naked",
                },
            ]
            # robe phase allows topless under open robe — drop nude neg for E06
            if ph["id"] == "E06_terrace_night_robe":
                for s in ph["subjects"]:
                    s["neg_opposite"] = NEG_MAJA if s["key"] == "maja_lewandowska" else NEG_KIRA
                    s["neg_opposite"] += ", phone, smartphone"

    matrix = {
        "id": "maja_kira_penthouse_editorial_board",
        "version": 1,
        "updated_at": "2026-10-04",
        "hypothesis": (
            "Penthouse-magazine editorial photoshoot × Maja + Kira × Screening Triad. "
            "Glamour lighting, luxury penthouse sets, lingerie→nude. "
            "LargeBreasts Yogi on every arm (PD@0.6 CRP / SD@0.6 Ultra). "
            "Same full-D teardrop soft-size lock. No phone/selfie props."
        ),
        "related": {
            "characters": [
                "manual_analysis/characters/maja_lewandowska/",
                "manual_analysis/characters/kira_queen/",
            ],
            "lora": "manual_analysis/cookbooks/detail/LORA_BASIS.md",
            "prior_grades": [
                "manual_analysis/matrices/maja_kira_t2_fun_acts_board/GRADES.md",
                "manual_analysis/matrices/maja_kira_t2_pleasure_looks_board/GRADES.md",
            ],
        },
        "part_order": ["quality", "camera", "subject", "act"],
        "lock": {
            "seed": 160100,
            "seed_mode": "grid",
            "grid_count": 1,
            "grid_stride": 1000,
            "width": 832,
            "height": 1216,
            "loras": [],
            "stack_id": "ms_maja_kira_penthouse",
        },
        "camera": PH,
        "checkpoints": [
            _ckpt(
                "crp_v18",
                "crp_v18 + LargeBreasts Yogi PD@0.6",
                "pony",
                "Pony\\cyberrealisticPony_v180Coreshift_pruned_fp16.safetensors",
                "score_9, score_8_up, score_7_up, source_real, rating:explicit, nsfw",
                "euler_ancestral",
                "normal",
                5.5,
                LORA_PONY,
            ),
            _ckpt(
                "crp_v17",
                "crp_v17 + LargeBreasts Yogi PD@0.6",
                "pony",
                "Pony\\cyberrealisticPony_v170.safetensors",
                "score_9, score_8_up, score_7_up, source_real, rating:explicit, nsfw",
                "euler_ancestral",
                "normal",
                5.5,
                LORA_PONY,
            ),
            _ckpt(
                "ultra_bsy",
                "ultra_bsy + LargeBreasts Yogi SD@0.6",
                "sdxl",
                ".01_Best\\Ultra_Realistic_BSY_XL_V2_Patreon_Pro_Fp16_C45.safetensors",
                "raw photo, photorealistic, nsfw, editorial glamour, natural skin",
                "dpmpp_2m",
                "karras",
                6.0,
                LORA_SDXL,
            ),
        ],
        "subjects": [
            {"key": "maja_lewandowska", "subject": MAJA, "neg_opposite": NEG_MAJA},
            {"key": "kira_queen", "subject": KIRA, "neg_opposite": NEG_KIRA},
        ],
        "phases": phases,
        "run": {
            "session_prefix": "maja_kira_penthouse_editorial_board",
            "default_phases": [p[0] for p in PHASES],
            "script": "scripts/run_focus_matrix.py",
            "expected_jobs": "14 poses × 2 subjects × 3 triad = 84",
            "size_lock": SIZE,
            "breast_lora": {
                "pony": LORA_PONY[0],
                "sdxl": LORA_SDXL[0],
            },
        },
    }

    (OUT / "MATRIX.json").write_text(json.dumps(matrix, indent=2) + "\n", encoding="utf-8")
    (OUT / "README.md").write_text(
        "\n".join(
            [
                "# maja_kira_penthouse_editorial_board",
                "",
                "Penthouse-style editorial photoshoot — Maja + Kira × Screening Triad.",
                "",
                f"- Size: `{SIZE}`",
                "- Breast LoRA: LargeBreasts Yogi PD@0.6 (CRP) / SD@0.6 (Ultra)",
                "- Seed: `160100`",
                "- Jobs: 84",
                "",
                "```text",
                "python scripts/run_focus_matrix.py --matrix manual_analysis/matrices/maja_kira_penthouse_editorial_board/MATRIX.json --queue",
                "```",
                "",
            ]
        ),
        encoding="utf-8",
    )
    print(f"wrote {OUT}")
    print(f"phases {len(phases)} jobs {len(phases) * 2 * 3}")


if __name__ == "__main__":
    main()
