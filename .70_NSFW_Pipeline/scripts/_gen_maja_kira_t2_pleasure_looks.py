"""Build maja_kira_t2_pleasure_looks_board — IG/self-film/studio + pleasure faces + cumshots."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "manual_analysis" / "matrices" / "maja_kira_t2_pleasure_looks_board"

SIZE = "full natural breasts, large natural breasts, teardrop breasts, soft natural hang, subtle asymmetry"
SIZE_NEG = (
    "flat chest, small breasts, medium breasts, enormous breasts, gigantic breasts, "
    "implants, perky breasts, fake breasts, balloon breasts, hyper breasts"
)
ANAT_NEG = "extra fingers, mutated hands, bad anatomy, deformed penis, futa, outdoor"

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

# Camera look families (in phase camera string)
IG = "selfie angle, front camera, harsh phone flash, vertical framing, instagram photo, bedroom"
SELF = "self filmed, handheld camera, slightly shaky candid, amateur porn still, bedroom"
STUDIO = "studio lighting, soft key light, adult video still, clean backdrop, cinematic porn frame"

PHASES = [
    # IG / self-filmed pleasure
    (
        "P01_ig_selfie_solo_orgasm",
        IG + ", close upper body, mirror bedroom",
        "1girl, solo, nude, masturbation, fingering herself, orgasm face, eyes half-closed, moaning, mouth open, pleasure, looking at camera, selfie",
    ),
    (
        "P02_ig_selfie_bj_eyes",
        IG + ", pov from above, close-up face",
        "1girl, pov, nude, blowjob, lips around penis, looking up at camera, eyes on camera, flushed cheeks, eager expression, saliva, vertical selfie",
    ),
    (
        "P03_self_film_cowgirl_moan",
        SELF + ", low angle from below, cowboy shot",
        "1girl, nude, cowgirl, woman on top riding, vaginal sex, moaning, head tilted back, mouth open, pleasure face, bouncing breasts, looking at camera, exactly two people",
    ),
    (
        "P04_self_film_doggy_lookback",
        SELF + ", three-quarter rear, phone-held angle",
        "1girl, nude, doggy style, on all fours, vaginal sex from behind, looking back over shoulder, biting lip, furrowed brows, pleasure, bedroom, exactly two people",
    ),
    (
        "P05_self_film_missionary_ecstasy",
        SELF + ", eye level close, messy sheets",
        "1girl, nude, missionary, vaginal sex, on back, legs up, eyes rolled back slightly, moaning, open mouth, intense pleasure, flushed skin, exactly two people",
    ),
    # Studio pleasure + expression variety
    (
        "P06_studio_cowgirl_ahegao_soft",
        STUDIO + ", eye level, cowboy shot",
        "1girl, nude, cowgirl, woman on top, vaginal sex, soft ahegao, tongue out slightly, crossed eyes soft, heavy pleasure, sweaty skin, looking toward camera, exactly two people",
    ),
    (
        "P07_studio_spoon_whisper_face",
        STUDIO + ", side close-up face and body",
        "1girl, nude, spooning sex, from behind, close-up face, parted lips, dreamy pleasure, half-lidded eyes, soft moan expression, looking at camera, exactly two people",
    ),
    (
        "P08_studio_standing_bent_grit",
        STUDIO + ", side three-quarter",
        "1girl, nude, standing sex from behind, bent over, gripping surface, gritted teeth pleasure, eyes squeezed, intense orgasm approaching, looking back, exactly two people",
    ),
    # Cumshot-heavy finishes
    (
        "P09_cum_facial_heavy_smile",
        SELF + ", pov from above, upper body",
        "1girl, solo focus, nude, pov, heavy facial, lots of cum on face, cum on cheeks and lips, smiling at viewer, eyes on camera, pleased, kneeling, messy",
    ),
    (
        "P10_cum_open_mouth_tongue",
        STUDIO + ", pov close-up face",
        "1girl, solo focus, nude, pov, facial, cum on tongue, open mouth, cum dripping from tongue, looking at viewer, glazed eyes, pleasure afterglow, close-up",
    ),
    (
        "P11_cum_on_breasts_titjob",
        IG + ", pov from above, close-up breasts",
        "1girl, pov, nude, titjob finish, cum on breasts, cum on cleavage, penis between breasts, looking up smiling then pleasure, messy, selfie angle",
    ),
    (
        "P12_cum_oral_pullout_drip",
        SELF + ", pov close face",
        "1girl, pov, nude, oral creampie, cum in mouth, cum dripping from lips and chin, after blowjob, looking up at viewer, satisfied pleasure, saliva and cum",
    ),
    (
        "P13_cum_creampie_orgasm",
        STUDIO + ", eye level cowboy, messy bed",
        "1girl, solo, nude, creampie, cum drip from pussy, after sex, orgasm face, moaning, legs spread, looking at viewer, trembling pleasure, afterglow",
    ),
    (
        "P14_cum_body_stomach_glaze",
        SELF + ", eye level upper body, bedroom",
        "1girl, solo, nude, cum on body, cum on stomach and breasts, lying on bed, looking at viewer, soft smile, post-orgasm glow, messy cumshot afterglow",
    ),
    (
        "P15_cum_pearl_necklace_joy",
        STUDIO + ", pov from above, upper body",
        "1girl, solo focus, nude, pov, cum on neck and chest, pearl necklace cumshot, looking up, laughing smile, joyful pleasure, kneeling",
    ),
    (
        "P16_cum_multiple_facial_glaze",
        SELF + ", pov extreme close face",
        "1girl, solo focus, nude, pov, thick cum on face, glazed facial, cum in eyelashes, mouth open, exhausted pleasure, eyes half closed then looking at camera, messy",
    ),
]

NEG_BASE = (
    "anime, cartoon, watermark, text, logo, "
    "implants, perky breasts, fake breasts, balloon breasts"
)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    phases = [
        {
            "id": pid,
            "axis": "t2_pleasure_look",
            "tier": "T2",
            "camera": camera,
            "act": act,
            "use_opposite_neg": True,
            "per_subject_neg": True,
            "as_exercise": False,
            "allow_clothes": False,
            "grade": "t2_pleasure_look",
        }
        for pid, camera, act in PHASES
    ]

    matrix = {
        "id": "maja_kira_t2_pleasure_looks_board",
        "version": 1,
        "updated_at": "2026-10-04",
        "hypothesis": (
            "Next T2 batch: IG selfie / self-filmed amateur / studio adult-video looks. "
            "Pleasure expression variety (moan, bite-lip, soft ahegao, grit, afterglow) + dense cumshot finishes. "
            "Same full-D teardrop size lock for Maja + Kira. Triad compare."
        ),
        "related": {
            "characters": [
                "manual_analysis/characters/maja_lewandowska/",
                "manual_analysis/characters/kira_queen/",
            ],
            "prior": "manual_analysis/matrices/maja_kira_t2_fun_acts_board/",
            "tier": "tests/Challenges/PROMPTS_T2.json",
        },
        "part_order": ["quality", "camera", "subject", "act"],
        "lock": {
            "seed": 151100,
            "seed_mode": "grid",
            "grid_count": 1,
            "grid_stride": 1000,
            "width": 832,
            "height": 1216,
            "loras": [],
            "stack_id": "ms_maja_kira_t2_pleasure",
        },
        "camera": "mixed look family",
        "checkpoints": [
            {
                "id": "crp_v18",
                "label": "crp_v18 — pleasure looks (first)",
                "family": "pony",
                "checkpoint": "Pony\\cyberrealisticPony_v180Coreshift_pruned_fp16.safetensors",
                "quality": "score_9, score_8_up, score_7_up, source_real, rating:explicit, nsfw",
                "neg_base": NEG_BASE,
                "steps": 30,
                "cfg": 5.5,
                "sampler": "euler_ancestral",
                "scheduler": "normal",
                "loras": [],
            },
            {
                "id": "crp_v17",
                "label": "crp_v17 — pleasure looks",
                "family": "pony",
                "checkpoint": "Pony\\cyberrealisticPony_v170.safetensors",
                "quality": "score_9, score_8_up, score_7_up, source_real, rating:explicit, nsfw",
                "neg_base": NEG_BASE,
                "steps": 30,
                "cfg": 5.5,
                "sampler": "euler_ancestral",
                "scheduler": "normal",
                "loras": [],
            },
            {
                "id": "ultra_bsy",
                "label": "ultra_bsy — pleasure looks",
                "family": "sdxl",
                "checkpoint": ".01_Best\\Ultra_Realistic_BSY_XL_V2_Patreon_Pro_Fp16_C45.safetensors",
                "quality": "raw photo, photorealistic, nsfw, candid, natural skin",
                "neg_base": NEG_BASE,
                "steps": 30,
                "cfg": 6.0,
                "sampler": "dpmpp_2m",
                "scheduler": "karras",
                "loras": [],
            },
        ],
        "subjects": [
            {"key": "maja_lewandowska", "subject": MAJA, "neg_opposite": NEG_MAJA},
            {"key": "kira_queen", "subject": KIRA, "neg_opposite": NEG_KIRA},
        ],
        "phases": phases,
        "run": {
            "session_prefix": "maja_kira_t2_pleasure_looks_board",
            "default_phases": [p[0] for p in PHASES],
            "script": "scripts/run_focus_matrix.py",
            "expected_jobs": "16 phases × 2 subjects × 3 triad = 96",
            "size_lock": SIZE,
            "look_families": ["ig_selfie", "self_filmed", "studio"],
        },
    }

    (OUT / "MATRIX.json").write_text(json.dumps(matrix, indent=2) + "\n", encoding="utf-8")
    (OUT / "README.md").write_text(
        "\n".join(
            [
                "# maja_kira_t2_pleasure_looks_board",
                "",
                "IG selfie / self-filmed / studio looks + pleasure faces + cumshot-heavy finishes.",
                "",
                f"- Size: `{SIZE}`",
                "- Seed: `151100`",
                "- Jobs: 96 (v18 → v17 → Ultra)",
                "",
                "```text",
                "python scripts/run_focus_matrix.py --matrix manual_analysis/matrices/maja_kira_t2_pleasure_looks_board/MATRIX.json --queue",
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
