import json
from collections import Counter
from pathlib import Path

notes_path = Path(r"D:/.000_AI/.70_NSFW_Pipeline/scripts/nsfw_pony_look_lora_catalog_notes.json")
lanes_path = Path(r"D:/.000_AI/.70_NSFW_Pipeline/scripts/nsfw_lora_family_lanes.json")
cat_path = Path(r"D:/.000_AI/.70_NSFW_Pipeline/scripts/nsfw_pony_look_lora_catalog.json")

notes = json.loads(notes_path.read_text(encoding="utf-8"))

skin_style = [
    {
        "id": "skin_skin_texture_photorealistic_v4.5",
        "category": "skin",
        "intention": "photoreal skin microtexture",
        "lift": "none",
        "impact_any": False,
        "act_ok": "holds",
        "face": "indistinguishable from bare",
        "body": "no pore/grain/tone delta",
        "effect": "Facial+SpitRoast pixel-identical to bare; Cowgirl near-identical. Inert at catalog settings.",
        "keep_for": "skip",
        "prompt_retest_later": True,
        "graded_by": "skin_style_subagent_f4042f40",
        "by_ckpt": {
            "pony_v23": {"lift": "none", "effect": "no visible look change vs bare"},
            "pony_ultra": {"lift": "none", "effect": "same inert pattern as v23"},
        },
    },
    {
        "id": "skin_skin_texture_style_base",
        "category": "skin",
        "intention": "base skin texture polish",
        "lift": "weak",
        "impact_any": True,
        "act_ok": "holds",
        "face": "slightly cleaner/softer; expression still bare-like",
        "body": "mild satin polish; spit-roast sometimes adds tan lines",
        "effect": "Visible seed/composition drift with only weak skin-grain gain over already-good bare.",
        "keep_for": "detail_only",
        "prompt_retest_later": True,
        "graded_by": "skin_style_subagent_f4042f40",
        "by_ckpt": {
            "pony_v23": {"lift": "weak", "effect": "subtle polish; spit-roast more rearranged than textured"},
            "pony_ultra": {"lift": "weak", "effect": "similar weak polish vs ultra bare"},
        },
    },
    {
        "id": "skin_skin_texture_style_v4",
        "category": "skin",
        "intention": "v4 skin texture / natural photo skin",
        "lift": "moderate",
        "impact_any": True,
        "act_ok": "holds",
        "face": "clearer pores/matte realism on facial",
        "body": "matte body skin; frequent tan-line cue",
        "effect": "Clearest intentional skin lift in the texture set — photographic grain/matte vs bare without wrecking acts.",
        "keep_for": "skin",
        "prompt_retest_later": False,
        "graded_by": "skin_style_subagent_f4042f40",
        "by_ckpt": {
            "pony_v23": {"lift": "moderate", "effect": "consistent matte+texture lift; tan lines appear"},
            "pony_ultra": {"lift": "moderate", "effect": "same useful texture lift; moles/tan lines vs bare"},
        },
    },
    {
        "id": "skin_skin_texture_style_zib_v1.1",
        "category": "skin",
        "intention": "ZIB pore/skin grain",
        "lift": "none",
        "impact_any": False,
        "act_ok": "holds",
        "face": "same as bare",
        "body": "same as bare",
        "effect": "Tracks photorealistic_v4.5: Facial/SpitRoast identical; Cowgirl near-identical. No usable ZIB grain.",
        "keep_for": "skip",
        "prompt_retest_later": True,
        "graded_by": "skin_style_subagent_f4042f40",
        "by_ckpt": {
            "pony_v23": {"lift": "none", "effect": "inert vs bare"},
            "pony_ultra": {"lift": "none", "effect": "inert vs bare"},
        },
    },
    {
        "id": "skin_skin_tone_style_pony_v1",
        "category": "skin",
        "intention": "Pony skin-tone / even tone finish",
        "lift": "moderate",
        "impact_any": True,
        "act_ok": "holds",
        "face": "cleaner perfected face; facial gains sheen/pores + sharper eyes",
        "body": "even satin tone; spit-roast often more polished trio lighting",
        "effect": "Real look impact via tone/finish — more beauty-polish than raw texture.",
        "keep_for": "skin",
        "prompt_retest_later": True,
        "graded_by": "skin_style_subagent_f4042f40",
        "by_ckpt": {
            "pony_v23": {"lift": "moderate", "effect": "strong rearrange + smoother tone finish"},
            "pony_ultra": {"lift": "moderate", "effect": "tone + freckle/sheen lift; spit-roast sharp tan lines"},
        },
    },
    {
        "id": "skin_skin_tone_style_v4",
        "category": "skin",
        "intention": "v4 skin tone / tan realism",
        "lift": "moderate",
        "impact_any": True,
        "act_ok": "holds",
        "face": "natural face; eyes clear on facial",
        "body": "tan-line bias (cowgirl/facial); warmer tone mapping",
        "effect": "Useful tone/tan cueing; less pore-forward than texture_v4.",
        "keep_for": "skin",
        "prompt_retest_later": False,
        "graded_by": "skin_style_subagent_f4042f40",
        "by_ckpt": {
            "pony_v23": {"lift": "moderate", "effect": "tan lines + tone shift; spit-roast milder"},
            "pony_ultra": {"lift": "weak", "effect": "smaller delta than v23; still tone/tan nudges"},
        },
    },
    {
        "id": "skin_super_skin_detailer_by_stable_yogi_pd0_v1",
        "category": "skin",
        "intention": "Yogi micro skin detailer",
        "lift": "weak",
        "impact_any": True,
        "act_ok": "holds",
        "face": "facial: subtle pores/moles; cowgirl near bare",
        "body": "slight satin detail; spit-roast small rearrange",
        "effect": "Marginal detailer over strong bare baseline — visible but not pipeline-changing.",
        "keep_for": "detail_only",
        "prompt_retest_later": True,
        "graded_by": "skin_style_subagent_f4042f40",
        "by_ckpt": {
            "pony_v23": {"lift": "weak", "effect": "small delta; facial most readable"},
            "pony_ultra": {"lift": "weak", "effect": "similar weak detailer; facial tan/mole cues"},
        },
    },
    {
        "id": "skin_zy_skin_enhancer_v1",
        "category": "skin",
        "intention": "ZY skin enhancer",
        "lift": "strong",
        "impact_any": True,
        "act_ok": "mixed",
        "face": "often more airbrushed/beauty; expression drifts",
        "body": "stronger smoothness + composition rewrite; v23 spit-roast adds clothing",
        "effect": "Largest rewrite in skin set, but polish/drift more than useful texture — clothed spit-roast risk + over-smooth.",
        "keep_for": "skip",
        "prompt_retest_later": True,
        "cross_act_note": "Strong impact_any but wrong kind of lift for nude act baselines.",
        "graded_by": "skin_style_subagent_f4042f40",
        "by_ckpt": {
            "pony_v23": {
                "lift": "strong",
                "effect": "heavy rewrite; spit-roast clothed (tank + panties)",
            },
            "pony_ultra": {
                "lift": "strong",
                "effect": "strong rearrange toward pristine/smooth enhancer look",
            },
        },
    },
    {
        "id": "style_cinematic_expression_style_pony_v1.1",
        "category": "style",
        "intention": "cinematic facial expression",
        "lift": "moderate",
        "impact_any": True,
        "act_ok": "holds",
        "face": "more emotive lids/mouth; facial can heavily reframe",
        "body": "secondary; sometimes tan lines / sheen",
        "effect": "Real expression lift on cowgirl; facial can over-rewrite scene while keeping act readable.",
        "keep_for": "style",
        "prompt_retest_later": False,
        "graded_by": "skin_style_subagent_f4042f40",
        "by_ckpt": {
            "pony_v23": {"lift": "moderate", "effect": "expression polish; facial reframe high"},
            "pony_ultra": {"lift": "moderate", "effect": "cowgirl expression lift; facial very strong rearrange"},
        },
    },
    {
        "id": "style_detailed",
        "category": "style",
        "intention": "general detail boost",
        "lift": "moderate",
        "impact_any": True,
        "act_ok": "holds",
        "face": "sharper features; facial pores clearer",
        "body": "wet/sheen + occasional tan lines",
        "effect": "Broad detail/sheen lift; useful but overlaps skin_texture_v4. Ultra spit rear contact can weaken.",
        "keep_for": "style",
        "prompt_retest_later": True,
        "graded_by": "skin_style_subagent_f4042f40",
        "by_ckpt": {
            "pony_v23": {"lift": "moderate", "effect": "sheen/detail + spit-roast rearrange"},
            "pony_ultra": {
                "lift": "moderate",
                "effect": "natural photo detail; spit-roast can reduce rear contact clarity",
            },
        },
    },
    {
        "id": "style_facial_expression_style_v3",
        "category": "style",
        "intention": "facial expression control",
        "lift": "weak",
        "impact_any": True,
        "act_ok": "holds",
        "face": "mild expression/pose nudges; facial can add tan lines",
        "body": "mostly unchanged polish",
        "effect": "Smaller than cinematic_expression; readable but not a must-keep.",
        "keep_for": "style",
        "prompt_retest_later": True,
        "graded_by": "skin_style_subagent_f4042f40",
        "by_ckpt": {
            "pony_v23": {"lift": "weak", "effect": "subtle expression deltas"},
            "pony_ultra": {"lift": "weak", "effect": "mild expression polish"},
        },
    },
    {
        "id": "style_noiseoffset_v2_by_stable_yogi",
        "category": "style",
        "intention": "noise offset / contrast grain",
        "lift": "none",
        "impact_any": False,
        "act_ok": "holds",
        "face": "visually same as bare",
        "body": "at most micro grain; spit-roast may keep ghost-limb risk",
        "effect": "No meaningful look LoRA effect at catalog weight.",
        "keep_for": "skip",
        "prompt_retest_later": True,
        "graded_by": "skin_style_subagent_f4042f40",
        "by_ckpt": {
            "pony_v23": {"lift": "none", "effect": "near-bare all acts"},
            "pony_ultra": {"lift": "none", "effect": "near-bare; spit-roast still ghost-limb tendency"},
        },
    },
    {
        "id": "style_perfect_sclera_eye_style_v2",
        "category": "style",
        "intention": "clean sclera / eye whites",
        "lift": "weak",
        "impact_any": True,
        "act_ok": "holds",
        "face": "facial/cowgirl: clearer sclera/iris; spit-roast eyes often closed/limited",
        "body": "secondary rearrange more than body look",
        "effect": "Eye-forward acts show modest sclera cleanliness; ultra facial stronger.",
        "keep_for": "eyes",
        "prompt_retest_later": True,
        "graded_by": "skin_style_subagent_f4042f40",
        "by_ckpt": {
            "pony_v23": {"lift": "weak", "effect": "modest eye polish where eyes open"},
            "pony_ultra": {"lift": "moderate", "effect": "facial especially strong eye/skin micro detail"},
        },
    },
    {
        "id": "style_perfection_style",
        "category": "style",
        "intention": "beauty/perfection finish",
        "lift": "moderate",
        "impact_any": True,
        "act_ok": "holds",
        "face": "smoother perfected face",
        "body": "tan-line beauty look common",
        "effect": "Consistent perfected-photo style shift — useful if you want polish, not grit.",
        "keep_for": "style",
        "prompt_retest_later": False,
        "graded_by": "skin_style_subagent_f4042f40",
        "by_ckpt": {
            "pony_v23": {"lift": "moderate", "effect": "beauty polish + tan lines; spit-roast clean trio"},
            "pony_ultra": {"lift": "moderate", "effect": "same perfection bias; facial sharp tan lines"},
        },
    },
    {
        "id": "style_super_eye_detailer_by_stable_yogi_sdpd0",
        "category": "style",
        "intention": "Yogi eye detailer",
        "lift": "weak",
        "impact_any": True,
        "act_ok": "holds",
        "face": "mild iris/catchlight clarity on open-eye acts",
        "body": "minor rearrange; spit-roast sometimes adds tan lines",
        "effect": "Noticeable but mild eye lift; less decisive than perfect_sclera on ultra facial.",
        "keep_for": "eyes",
        "prompt_retest_later": True,
        "graded_by": "skin_style_subagent_f4042f40",
        "by_ckpt": {
            "pony_v23": {"lift": "weak", "effect": "small eye/face polish"},
            "pony_ultra": {"lift": "weak", "effect": "modest eye polish; spit-roast eyes closed so limited"},
        },
    },
]

by = {n["id"]: i for i, n in enumerate(notes["notes"])}
for r in skin_style:
    if r["id"] in by:
        notes["notes"][by[r["id"]]] = r
    else:
        notes["notes"].append(r)

# refresh summary keepers (union realism + skin/style + archetype)
notes["summary"]["primary_keepers_this_pass"] = [
    "realism_detailed_pony_style_v1 — consistent photo detail, acts hold",
    "realism_realism_lora_by_stable_yogi_v3_lite — realism without ultra spit collapse",
    "realism_amateurstyle_v3_pony_realism — amateur/wardrobe restyle",
    "skin_skin_texture_style_v4 — clearest intentional skin texture lift",
    "skin_skin_tone_style_pony_v1 / skin_skin_tone_style_v4 — tone/tan finish",
    "style_cinematic_expression_style_pony_v1.1 — expression lift",
    "style_perfection_style — beauty polish lane",
    "archetype_igbaddie_pn — clothes/hair without triggers; watch spit-roast tax",
]
notes["summary"]["weak_or_near_bare_default_probe"] = [
    "skin_skin_texture_photorealistic_v4.5 / skin_skin_texture_style_zib_v1.1 / style_noiseoffset — inert or near-identical to bare",
    "Most archetype_* (biker/goth/punk/tattoo) — natural brunette ≈ bare without triggers",
    "skin_super_skin_detailer / style_facial_expression_v3 / style_super_eye_detailer — weak incremental",
    "zy_detailed_backgrounds — bg intention mostly misses",
]
notes["summary"]["act_risks"] = [
    "yogi pony v2 + zy realism enhancer: pony_ultra spit-roast collapses to 2p oral",
    "skin_zy_skin_enhancer_v1: strong rewrite, clothed spit-roast on v23, over-smooth — skip for nude baselines",
    "archetype_igbaddie_pn / style_detailed: can tax spit-roast rear clarity",
    "Heavy realism/skin punch LoRAs can rearrange T3 even when T2 looks great",
]
notes["summary"]["intention_misses"] = [
    "skin photorealistic_v4.5 + zib — no texture at default weight",
    "style noiseoffset — no grain effect at catalog weight",
    "zy_skin_enhancer — impact is beauty/clothes drift, not useful skin grain",
]
notes["grading_status"]["skin_style"] = (
    "merged from dedicated visual pass (f4042f40) across both ckpts x 3 acts; catalog complete"
)
notes["grading_status"]["pony_ultra"] = "complete (look matrix 186/186)"
notes["grading_status"]["notes_pass"] = "archetype + realism + skin/style graded"
notes["updated_at"] = "2026-10-03"
notes_path.write_text(json.dumps(notes, indent=2) + "\n", encoding="utf-8")

lanes = json.loads(lanes_path.read_text(encoding="utf-8"))
lanes["pony_look_catalog"]["primary_keepers"] = [
    "realism/detailed_pony_style_v1",
    "realism/Realism_Lora_By_Stable_Yogi_V3_Lite",
    "realism/AmateurStyle_v3_PONY_REALISM",
    "skin/skin_texture_style_v4",
    "skin/skin_tone_style_pony_v1",
    "skin/skin_tone_style_v4",
    "style/cinematic_expression_style_pony_v1.1",
    "style/perfection_style",
    "archetype/igbaddie-PN",
]
lanes["pony_look_catalog"]["skip_or_inert_default"] = [
    "skin/skin_texture_photorealistic_v4.5",
    "skin/skin_texture_style_zib_v1.1",
    "style/NOISEOFFSET_V2_BY_STABLE_YOGI",
    "skin/zy_Skin_Enhancer_v1",
]
lanes["pony_look_catalog"]["matrix_note"] = (
    "Default probe = fixed strengths + act-only prompts. Archetype misses are weight/prompt-bound. "
    "Skin: texture_v4 + tone pony/v4 useful; photorealistic_v4.5/zib/noiseoffset inert; zy_skin_enhancer drifts. "
    "Style: cinematic_expression + perfection keep; eye LoRAs weak unless open-eye probe."
)
lanes["pony_look_catalog"]["graded_at"] = "2026-10-03"
lanes_path.write_text(json.dumps(lanes, indent=2) + "\n", encoding="utf-8")

cat = json.loads(cat_path.read_text(encoding="utf-8"))
nby = {n["id"]: n for n in notes["notes"]}
for L in cat["loras"]:
    n = nby.get(L["id"])
    if not n:
        continue
    L["grade_lift"] = n.get("lift")
    L["impact_any"] = n.get("impact_any")
    if n.get("keep_for") == "skip" and n.get("lift") == "strong":
        L["status"] = "skip_drift"
    elif n.get("act_ok") == "mixed" and n.get("lift") in ("moderate", "strong"):
        L["status"] = "keep_with_act_risk"
    elif n.get("keep_for") in ("realism", "style", "skin", "body", "eyes") and n.get("lift") in (
        "moderate",
        "strong",
    ):
        L["status"] = "keep"
    elif n.get("keep_for") == "skip" or (
        n.get("lift") == "none" and not n.get("impact_any")
    ):
        L["status"] = "inert_or_skip"
    elif n.get("keep_for") == "inventory_retest" or (
        n.get("prompt_retest_later") and n.get("lift") in ("none", "weak")
    ):
        L["status"] = "deferred_retest"
    elif n.get("keep_for") == "detail_only":
        L["status"] = "weak_default_probe"
    else:
        L["status"] = "graded"
cat["grading_complete"] = True
cat_path.write_text(json.dumps(cat, indent=2) + "\n", encoding="utf-8")
print(Counter(L["status"] for L in cat["loras"]))
print("merged skin/style")
