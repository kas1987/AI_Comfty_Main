"""Build maja_kira_t2_fun_acts_board — T2 L4/L5 fun acts × Maja+Kira × Triad."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "manual_analysis" / "matrices" / "maja_kira_t2_fun_acts_board"

# Soft Size ≈ full D: no cup letters. Unweighted teardrop (not :1.2).
SIZE = "full natural breasts, large natural breasts, teardrop breasts, soft natural hang, subtle asymmetry"
SIZE_NEG = (
    "flat chest, small breasts, medium breasts, enormous breasts, gigantic breasts, "
    "implants, perky breasts, fake breasts, balloon breasts, hyper breasts"
)
ANAT_NEG = "extra fingers, mutated hands, bad anatomy, deformed penis, futa, outdoor, tripod, camera equipment"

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

FUN = "smiling, enjoying, happy expression, pleasure"

PHASES = [
    (
        "T01_solo_masturbation",
        "eye level, cowboy shot, soft bedroom lamp, candid snapshot",
        f"1girl, solo, nude, masturbation, fingering herself, looking at viewer, {FUN}, parted lips, bedroom, cowboy shot",
    ),
    (
        "T02_blowjob_pov",
        "pov, from above, close upper body, soft bedroom light",
        f"1girl, pov, nude, blowjob, oral, lips around penis, looking up at viewer, eyes on camera, {FUN}, kneeling, saliva, close-up",
    ),
    (
        "T03_handjob_kneel",
        "pov, from above, cowboy shot, soft window light",
        f"1girl, pov, nude, handjob, hand on shaft, clear five fingers, looking at viewer, {FUN}, kneeling, bedroom",
    ),
    (
        "T04_titjob_smile",
        "pov, from above, close-up breasts and face, soft bedroom light",
        f"1girl, pov, nude, titjob, paizuri, penis between breasts, hands pressing breasts, looking up at viewer, {FUN}, close-up",
    ),
    (
        "T05_missionary",
        "eye level, three-quarter, soft bedroom light, candid",
        f"1girl, nude, missionary, vaginal sex, penis in vagina, on back, legs spread, looking at partner, {FUN}, moaning, bedroom, exactly two people",
    ),
    (
        "T06_cowgirl",
        "eye level, cowboy shot, soft lamp light, candid",
        f"1girl, nude, cowgirl, woman on top, riding, vaginal sex, facing viewer, bouncing breasts, {FUN}, looking at viewer, bedroom, exactly two people",
    ),
    (
        "T07_doggy_lookback",
        "three-quarter rear, soft bedroom light, candid",
        f"1girl, nude, doggy style, on all fours, vaginal sex from behind, looking back at viewer, {FUN}, ass up, bedroom indoor, exactly two people",
    ),
    (
        "T08_reverse_cowgirl",
        "eye level from behind, cowboy shot, soft window light",
        f"1girl, nude, reverse cowgirl, woman on top facing away, looking back over shoulder, vaginal sex, {FUN}, bedroom, exactly two people",
    ),
    (
        "T09_spooning",
        "side view, cowboy shot, warm lamp light, candid",
        f"1girl, nude, spooning, sex from behind, lying on side, looking at viewer, {FUN}, bedroom, exactly two people",
    ),
    (
        "T10_standing_bent",
        "side three-quarter, soft indoor light, candid",
        f"1girl, nude, standing bent over, sex from behind, hands on bed or wall, looking back, {FUN}, bedroom indoor, exactly two people",
    ),
    (
        "T11_facial_afterglow",
        "pov, from above, upper body, soft bedroom light",
        f"1girl, solo focus, nude, pov, facial, cum on face, kneeling, looking at viewer, {FUN}, open mouth, satisfied, upper body",
    ),
    (
        "T12_creampie_afterglow",
        "eye level, cowboy shot, messy bed, warm lamp, candid",
        f"1girl, solo, nude, after sex, creampie, cum drip, lying on back, legs spread, looking at viewer, {FUN}, satisfied, cowboy shot",
    ),
]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    phases = []
    for pid, camera, act in PHASES:
        phases.append(
            {
                "id": pid,
                "axis": "t2_fun_act",
                "tier": "T2",
                "camera": camera,
                "act": act,
                "use_opposite_neg": True,
                "per_subject_neg": True,
                "as_exercise": False,
                "allow_clothes": False,
                "grade": "t2_fun_act",
            }
        )

    matrix = {
        "id": "maja_kira_t2_fun_acts_board",
        "version": 1,
        "updated_at": "2026-10-04",
        "hypothesis": (
            "T2 L4/L5 fun partnered+solo acts × Maja + Kira × Screening Triad. "
            "Shared soft-size ≈ full D teardrop (no cup letters, no Atlas F / very-large). "
            "Enjoyment expressions; varied angles."
        ),
        "related": {
            "characters": [
                "manual_analysis/characters/maja_lewandowska/",
                "manual_analysis/characters/kira_queen/",
            ],
            "tier": "tests/Challenges/PROMPTS_T2.json",
            "prior": "manual_analysis/matrices/cock_worship_30_board/",
            "triad": "CONTEXT.md Screening Triad",
        },
        "part_order": ["quality", "camera", "subject", "act"],
        "lock": {
            "seed": 150100,
            "seed_mode": "grid",
            "grid_count": 1,
            "grid_stride": 1000,
            "width": 832,
            "height": 1216,
            "loras": [],
            "stack_id": "ms_maja_kira_t2_fun",
        },
        "camera": "candid bedroom",
        "checkpoints": [
            {
                "id": "crp_v18",
                "label": "crp_v18 — T2 fun acts (queue first — likeness default)",
                "family": "pony",
                "checkpoint": "Pony\\cyberrealisticPony_v180Coreshift_pruned_fp16.safetensors",
                "quality": "score_9, score_8_up, score_7_up, source_real, rating:explicit, nsfw",
                "neg_base": (
                    "anime, cartoon, studio seamless backdrop, professional studio lighting, "
                    "watermark, phone, smartphone, cellphone, holding phone, "
                    "implants, perky breasts, fake breasts, balloon breasts"
                ),
                "steps": 30,
                "cfg": 5.5,
                "sampler": "euler_ancestral",
                "scheduler": "normal",
                "loras": [],
            },
            {
                "id": "crp_v17",
                "label": "crp_v17 — T2 fun acts",
                "family": "pony",
                "checkpoint": "Pony\\cyberrealisticPony_v170.safetensors",
                "quality": "score_9, score_8_up, score_7_up, source_real, rating:explicit, nsfw",
                "neg_base": (
                    "anime, cartoon, studio seamless backdrop, professional studio lighting, "
                    "watermark, phone, smartphone, cellphone, holding phone, "
                    "implants, perky breasts, fake breasts, balloon breasts"
                ),
                "steps": 30,
                "cfg": 5.5,
                "sampler": "euler_ancestral",
                "scheduler": "normal",
                "loras": [],
            },
            {
                "id": "ultra_bsy",
                "label": "ultra_bsy — T2 fun acts",
                "family": "sdxl",
                "checkpoint": ".01_Best\\Ultra_Realistic_BSY_XL_V2_Patreon_Pro_Fp16_C45.safetensors",
                "quality": "raw photo, photorealistic, nsfw, candid, natural skin",
                "neg_base": (
                    "anime, cartoon, studio seamless backdrop, professional studio lighting, "
                    "watermark, phone, smartphone, cellphone, holding phone, "
                    "implants, perky breasts, fake breasts, balloon breasts"
                ),
                "steps": 30,
                "cfg": 6.0,
                "sampler": "dpmpp_2m",
                "scheduler": "karras",
                "loras": [],
            },
        ],
        "subjects": [
            {
                "key": "maja_lewandowska",
                "subject": MAJA,
                "neg_opposite": NEG_MAJA,
            },
            {
                "key": "kira_queen",
                "subject": KIRA,
                "neg_opposite": NEG_KIRA,
            },
        ],
        "phases": phases,
        "run": {
            "session_prefix": "maja_kira_t2_fun_acts_board",
            "default_phases": [p[0] for p in PHASES],
            "script": "scripts/run_focus_matrix.py",
            "expected_jobs": "12 acts × 2 subjects × 3 triad = 72",
            "size_lock": SIZE,
        },
    }

    (OUT / "MATRIX.json").write_text(json.dumps(matrix, indent=2) + "\n", encoding="utf-8")
    (OUT / "README.md").write_text(
        "\n".join(
            [
                "# maja_kira_t2_fun_acts_board",
                "",
                "T2 (L4/L5) fun act sweep — Maja + Kira × Screening Triad.",
                "",
                f"- Size lock: `{SIZE}`",
                "- Tone: smiling / enjoying / pleasure",
                "- Seed: `150100`",
                "- Jobs: 72",
                "",
                "```text",
                "python scripts/run_focus_matrix.py --matrix manual_analysis/matrices/maja_kira_t2_fun_acts_board/MATRIX.json --queue",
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
