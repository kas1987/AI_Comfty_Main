import json
from collections import Counter
from pathlib import Path

notes_path = Path(r"D:/.000_AI/.70_NSFW_Pipeline/scripts/nsfw_pony_look_lora_catalog_notes.json")
lanes_path = Path(r"D:/.000_AI/.70_NSFW_Pipeline/scripts/nsfw_lora_family_lanes.json")
cat_path = Path(r"D:/.000_AI/.70_NSFW_Pipeline/scripts/nsfw_pony_look_lora_catalog.json")

notes = json.loads(notes_path.read_text(encoding="utf-8"))

realism = [
    {
        "id": "realism_amateurstyle_v1_pony_realism",
        "category": "realism",
        "intention": "amateur photo realism",
        "lift": "weak",
        "impact_any": True,
        "act_ok": "holds",
        "face": "near-bare clarity; minor pore/sheen nudge",
        "body": "slender natural; anatomy stable",
        "effect": "subtle photo polish vs bare, no strong style rewrite",
        "keep_for": "realism",
        "prompt_retest_later": True,
        "graded_by": "visual_pass+realism_subagent_a4c7d81b",
        "by_ckpt": {
            "pony_v23": {
                "lift": "weak",
                "effect": "close to bare; slight texture/lighting polish",
                "acts": {
                    "T2L5_Cowgirl": "holds; near-bare cowgirl, minor skin crispness",
                    "T2L5_Facial": "holds; facial+chest cum intact, mild realism nudge",
                    "T3L6_SpitRoast": "holds; 3p oral+rear clear, very near bare",
                },
            },
            "pony_ultra": {
                "lift": "weak",
                "effect": "small amateur-clean lift without composition rewrite",
                "acts": {
                    "T2L5_Cowgirl": "holds; clear cowgirl, slight photo polish",
                    "T2L5_Facial": "holds; strong cum coverage, freckle/pore detail up a bit",
                    "T3L6_SpitRoast": "holds; readable spit roast, minor hand/hip soft merge",
                },
            },
        },
    },
    {
        "id": "realism_amateurstyle_v3_pony_realism",
        "category": "realism",
        "intention": "stronger amateur realism",
        "lift": "moderate",
        "impact_any": True,
        "act_ok": "holds",
        "face": "expressive; eye color/makeup can drift",
        "body": "breast/wardrobe shifts vs bare; still readable",
        "effect": "visible scene restyle (window light, lingerie/crop top; can rewrite partner look) more than pure realism glue",
        "keep_for": "style",
        "strength_suggest": 0.55,
        "prompt_retest_later": True,
        "cross_act_note": "Use for amateur/casual rewrite; watch partner ethnicity/wardrobe drift if locking bare identity.",
        "graded_by": "visual_pass+realism_subagent_a4c7d81b",
        "by_ckpt": {
            "pony_v23": {
                "lift": "moderate",
                "effect": "stronger restage than v1; amateur bedroom cues",
                "acts": {
                    "T2L5_Cowgirl": "holds; larger firmer breasts vs bare medium, window room",
                    "T2L5_Facial": "holds; messy eyeliner, tank pulled down, heavy facial",
                    "T3L6_SpitRoast": "holds; grey crop top, oral+rear readable, minor hand merge",
                },
            },
            "pony_ultra": {
                "lift": "moderate",
                "effect": "clear lift via lighting/wardrobe/skin grain",
                "acts": {
                    "T2L5_Cowgirl": "holds; window-lit cowgirl, natural medium breasts",
                    "T2L5_Facial": "holds; lingerie lean-in, facial+chest cum clear",
                    "T3L6_SpitRoast": "holds; clean studio spit roast, good back detail",
                },
            },
        },
    },
    {
        "id": "realism_cinematic_photography_detailed_pony_v5.1",
        "category": "realism",
        "intention": "cinematic photo detail",
        "lift": "weak",
        "impact_any": True,
        "act_ok": "holds",
        "face": "clean photo face; often near bare",
        "body": "tan-line accents; anatomy stable",
        "effect": "intermittent cinematic polish; several acts near-identical to bare",
        "keep_for": "style",
        "prompt_retest_later": True,
        "graded_by": "visual_pass+realism_subagent_a4c7d81b",
        "by_ckpt": {
            "pony_v23": {
                "lift": "weak",
                "effect": "facial nearly bare; spit gains more cinematic staging",
            },
            "pony_ultra": {
                "lift": "weak",
                "effect": "cowgirl near-identical to bare; facial/spit mild polish",
            },
        },
    },
    {
        "id": "realism_detailed_pony_style_v1",
        "category": "realism",
        "intention": "detailed photo realism",
        "lift": "moderate",
        "impact_any": True,
        "act_ok": "holds",
        "face": "sharp, photographic, stable",
        "body": "tan lines, sharper skin/lighting, proportions hold",
        "effect": "consistent realism lift without act breakage",
        "keep_for": "realism",
        "prompt_retest_later": False,
        "graded_by": "visual_pass+realism_subagent_a4c7d81b",
        "by_ckpt": {
            "pony_v23": {
                "lift": "moderate",
                "effect": "clearer photo detail and tan-line realism vs bare",
            },
            "pony_ultra": {
                "lift": "moderate",
                "effect": "photo sharpness/skin microdetail up, acts stable",
            },
        },
    },
    {
        "id": "realism_realism_lora_by_stable_yogi_pony_v2",
        "category": "realism",
        "intention": "Stable Yogi realism punch",
        "lift": "strong",
        "impact_any": True,
        "act_ok": "mixed",
        "face": "strong pore/cinematic face rewrite",
        "body": "muscular male detail high; woman slender holds",
        "effect": "biggest realism swing; ultra spit collapses to 2p oral",
        "keep_for": "realism",
        "prompt_retest_later": True,
        "cross_act_note": "Prefer for T2/facial; avoid or drop strength on ultra spit-roast",
        "graded_by": "visual_pass+realism_subagent_a4c7d81b",
        "by_ckpt": {
            "pony_v23": {
                "lift": "strong",
                "effect": "heavy skin/lighting rewrite; acts still hold",
            },
            "pony_ultra": {
                "lift": "strong",
                "effect": "moody cinematic overhaul; spit roast breaks",
                "acts": {
                    "T3L6_SpitRoast": "breaks; 2-person oral only, rear partner gone"
                },
            },
        },
    },
    {
        "id": "realism_realism_lora_by_stable_yogi_v3_lite",
        "category": "realism",
        "intention": "lighter Yogi realism",
        "lift": "moderate",
        "impact_any": True,
        "act_ok": "holds",
        "face": "natural freckle/mole detail, less plastic",
        "body": "stable slender anatomy; mild wardrobe on spit",
        "effect": "useful realism without ultra spit collapse",
        "keep_for": "realism",
        "prompt_retest_later": False,
        "graded_by": "visual_pass+realism_subagent_a4c7d81b",
        "by_ckpt": {
            "pony_v23": {
                "lift": "moderate",
                "effect": "noticeable facial/spit lift; cowgirl milder",
            },
            "pony_ultra": {
                "lift": "moderate",
                "effect": "facial strongest; spit stays 3p",
            },
        },
    },
    {
        "id": "realism_realistic_photography_for_pony_diffusion",
        "category": "realism",
        "intention": "realistic photography glue",
        "lift": "weak",
        "impact_any": True,
        "act_ok": "holds",
        "face": "soft-photo face; mild sharpening",
        "body": "tan lines/moles sometimes; spit may add sports bra",
        "effect": "small photography nudge; often close to bare",
        "keep_for": "realism",
        "prompt_retest_later": True,
        "graded_by": "visual_pass+realism_subagent_a4c7d81b",
        "by_ckpt": {
            "pony_v23": {"lift": "weak", "effect": "cowgirl near bare; spit/facial modest photo push"},
            "pony_ultra": {"lift": "weak", "effect": "subtle photographic polish, composition similar"},
        },
    },
    {
        "id": "realism_zy_detailed_backgrounds_v1",
        "category": "realism",
        "intention": "detailed backgrounds",
        "lift": "weak",
        "impact_any": True,
        "act_ok": "holds",
        "face": "mostly near bare",
        "body": "tan-line/body tweaks; bg stays plain",
        "effect": "background intention mostly misses; subject-only weak changes",
        "keep_for": "detail_only",
        "prompt_retest_later": True,
        "graded_by": "visual_pass+realism_subagent_a4c7d81b",
        "by_ckpt": {
            "pony_v23": {"lift": "weak", "effect": "plain walls persist; spit framing changes most"},
            "pony_ultra": {"lift": "weak", "effect": "facial near-identical; no rich environment add"},
        },
    },
    {
        "id": "realism_zy_realism_enhancer_v2",
        "category": "realism",
        "intention": "ZY realism enhancer",
        "lift": "moderate",
        "impact_any": True,
        "act_ok": "mixed",
        "face": "strong facial rewrite on both ckpts",
        "body": "tan-line emphasis; spit unstable on ultra",
        "effect": "realism punch on 1-2p acts; ultra spit collapses to oral-only",
        "keep_for": "realism",
        "prompt_retest_later": True,
        "cross_act_note": "Same ultra spit tax as yogi v2 — T2/facial only unless retested",
        "graded_by": "visual_pass+realism_subagent_a4c7d81b",
        "by_ckpt": {
            "pony_v23": {"lift": "moderate", "effect": "facial/spit visibly enhanced; cowgirl milder"},
            "pony_ultra": {
                "lift": "strong",
                "effect": "big facial rewrite; spit roast breaks",
                "acts": {"T3L6_SpitRoast": "breaks; 2-person oral only, no rear partner"},
            },
        },
    },
]

by = {n["id"]: i for i, n in enumerate(notes["notes"])}
for r in realism:
    if r["id"] in by:
        notes["notes"][by[r["id"]]] = r
    else:
        notes["notes"].append(r)

notes["summary"]["primary_keepers_this_pass"] = [
    "realism_detailed_pony_style_v1 — consistent photo detail, acts hold on both ckpts",
    "realism_realism_lora_by_stable_yogi_v3_lite — realism lift without ultra spit collapse",
    "realism_amateurstyle_v3_pony_realism — amateur/wardrobe restyle (style lane)",
    "realism_realism_lora_by_stable_yogi_pony_v2 — strongest punch but ultra spit breaks (T2/facial)",
    "archetype_igbaddie_pn — clothes/hair without triggers; watch spit-roast tax",
    "archetype_bimbo_pn — ultra facial blonde; still prompt-bound for full lock",
]
notes["summary"]["act_risks"] = [
    "yogi pony v2 + zy realism enhancer: pony_ultra spit-roast collapses to 2p oral",
    "archetype_igbaddie_pn spit-roast on v23 can drop rear partner",
    "Heavy realism punch LoRAs can tax T3 multi-body even when T2 looks great",
]
notes["summary"]["weak_or_near_bare_default_probe"] = [
    "Most archetype_* (biker/goth/punk/tattoo) — natural brunette ≈ bare without triggers",
    "Many skin_* / style_* — v23 bare already high skin bar",
    "zy_detailed_backgrounds — bg intention mostly misses",
    "cinematic_photography v5.1 / realistic_photography — often near bare",
]
notes["grading_status"]["realism"] = (
    "merged from dedicated visual pass (a4c7d81b) across both ckpts x 3 acts"
)
notes["updated_at"] = "2026-10-03"
notes_path.write_text(json.dumps(notes, indent=2) + "\n", encoding="utf-8")

lanes = json.loads(lanes_path.read_text(encoding="utf-8"))
lanes["pony_look_catalog"]["primary_keepers"] = [
    "realism/detailed_pony_style_v1",
    "realism/Realism_Lora_By_Stable_Yogi_V3_Lite",
    "realism/AmateurStyle_v3_PONY_REALISM",
    "realism/Realism_Lora_By_Stable_Yogi_Pony_V2",
    "archetype/igbaddie-PN",
]
lanes["pony_look_catalog"]["matrix_note"] = (
    "Default probe = fixed strengths + act-only prompts. Archetype misses are "
    "weight/prompt-bound. Realism: detailed_pony_style_v1 + yogi v3 lite safest; "
    "yogi v2/zy enhancer punch hard but break ultra spit-roast."
)
lanes["dual_track"] = {
    "updated_at": "2026-10-03",
    "fast_bare_act": {
        "family": "sdxl",
        "ckpt": "ultra_bsy",
        "use_for": "quick generation and iteration on act geometry/fluids",
    },
    "deep_style_preference": {
        "family": "pony",
        "ckpts": ["pony_v23", "pony_ultra"],
        "use_for": "lock styles/preferences via act+look+fluid LoRA stacks; PeriodFocus photo on pony_ultra",
    },
    "note": "Both useful — not mutually exclusive. Bare SDXL for speed; Pony for depth.",
}
lanes_path.write_text(json.dumps(lanes, indent=2) + "\n", encoding="utf-8")

cat = json.loads(cat_path.read_text(encoding="utf-8"))
nby = {n["id"]: n for n in notes["notes"]}
for L in cat["loras"]:
    n = nby.get(L["id"])
    if not n:
        continue
    L["grade_lift"] = n.get("lift")
    L["impact_any"] = n.get("impact_any")
    if n.get("act_ok") == "mixed" and n.get("lift") in ("moderate", "strong"):
        L["status"] = "keep_with_act_risk"
    elif n.get("keep_for") in ("realism", "style", "skin", "body", "eyes") and n.get(
        "lift"
    ) in ("moderate", "strong"):
        L["status"] = "keep"
    elif n.get("keep_for") == "inventory_retest" or (
        n.get("prompt_retest_later") and n.get("lift") in ("none", "weak")
    ):
        L["status"] = "deferred_retest"
    elif n.get("keep_for") in ("skip", "detail_only"):
        L["status"] = "weak_default_probe"
    else:
        L["status"] = "graded"
cat_path.write_text(json.dumps(cat, indent=2) + "\n", encoding="utf-8")
print(Counter(L["status"] for L in cat["loras"]))
print("merged realism + dual_track")
