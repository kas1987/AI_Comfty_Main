"""One-shot: add matrix framing + cross-act notes to pony LoRA catalog grades."""
import json
from pathlib import Path

p = Path(__file__).with_name("nsfw_pony_lora_catalog_notes.json")
data = json.loads(p.read_text(encoding="utf-8"))

data["updated_at"] = "2026-10-03"
data["protocol"] = (
    "Solo LoRA + category probe vs matching _bare/{probe_id} on same ckpt. "
    "Score lift + cross-ckpt consistency. Awareness grading — not act ladder 1–5. "
    "This pass is one cell in a larger matrix: family × LoRA × prompt-goal. "
    "Weak/skip on the default probe does not mean useless elsewhere; keepers may help acts beyond their probe."
)

data["matrix_framing"] = {
    "goal": (
        "Build a generalization map per checkpoint family: which relative LoRAs help "
        "depending on prompt and need — not a single keep/kill list from one probe each."
    ),
    "this_pass": (
        "Fixed category probes only (one prompt recipe per LoRA). Grades are relative to that recipe "
        "and the family bare baseline on ultra/v23/biglove."
    ),
    "later": (
        "Retest weak/skip LoRAs under alternate prompts (trigger words, pose tags, partner counts, "
        "POV wording, act-specific negatives). Also stack keepers onto other act goals "
        "(e.g. fluids on oral, deep-pen on mating press, multi-pen on spit-roast)."
    ),
    "prompt_caveat": (
        "Weak or intention-miss results may be prompt-bound, not LoRA-dead. Catalog as deferred_retest, "
        "not discarded inventory."
    ),
}

cross = {
    "multiple_penetration": {
        "observed_probe": "P_multi_pen",
        "also_helps": ["spit_roast", "gangbang", "DP_leaning_group", "oral_plus_rear"],
        "note": "Often spit-roast/gangbang geometry more than clean dual-orifice DP — still the T3 multi-body unlock.",
    },
    "mating_press_v1": {
        "observed_probe": "P_mating",
        "also_helps": ["folded_missionary", "legs_up_press", "deep_missionary_contact"],
        "note": "Pose LoRA; may stabilize any folded-legs missionary / press prompt even when act tags differ.",
    },
    "mating_press_v02": {
        "observed_probe": "P_mating",
        "also_helps": ["folded_missionary", "legs_up_press"],
        "note": "Alt of v1; same cross-act pose class.",
    },
    "deep_penetration_slider": {
        "observed_probe": "P_doggy",
        "also_helps": ["anal_depth", "mating_press_depth", "cowgirl_depth", "DAP_stacks"],
        "note": "Stack candidate whenever insert depth is the failure mode — not doggy-only.",
    },
    "deeper_deepthroat": {
        "observed_probe": "P_oral",
        "also_helps": ["spit_roast_oral_end", "irrumatio", "ahegao_oral", "throat_bulge_prompts"],
        "note": "Oral-depth specialist; useful on multi-pen oral end if stacked carefully.",
    },
    "subtle_deepthroat": {
        "observed_probe": "P_oral",
        "also_helps": ["milder_oral_depth", "spit_roast_oral_end"],
        "note": "Softer alt to deeper_deepthroat for stacks that already stress geometry.",
    },
    "better_cum_pony": {
        "observed_probe": "P_fluid",
        "also_helps": ["creampie", "facial", "bukkake_light", "after_sex_mess", "any_ejaculation_act"],
        "note": "Fluid always-on / stack — not tied to fluid probe only.",
    },
    "bukkake_excessive_cum": {
        "observed_probe": "P_fluid",
        "also_helps": ["bukkake", "group_facial", "excessive_cumshot"],
        "note": "Volume extreme; pair with multi-pen / facial goals.",
    },
    "pornmaster_cum_v2": {
        "observed_probe": "P_fluid",
        "also_helps": ["creampie", "cum_on_body", "facial"],
        "note": "General cum texture; prefer v3 when choosing one.",
    },
    "pornmaster_cum_v3": {
        "observed_probe": "P_fluid",
        "also_helps": ["creampie", "cum_on_body", "facial", "after_sex_mess"],
        "note": "Preferred PM cum for cross-act fluid stacks.",
    },
    "subtle_cum": {
        "observed_probe": "P_fluid",
        "also_helps": ["light_creampie", "subtle_mess"],
        "note": "Low-intensity fluid when heavy cum LoRAs overcook.",
    },
    "tigolbitties": {
        "observed_probe": "P_anatomy",
        "also_helps": ["any_act_breast_presence", "cowgirl", "missionary", "standing"],
        "note": "Anatomy always-on across acts; not an act LoRA.",
    },
    "large_breasts_yogi": {
        "observed_probe": "P_anatomy",
        "also_helps": ["any_act_breast_presence"],
        "note": "Alt breast form; tan-line side effect may show on any act.",
    },
    "real_nipples_areola": {
        "observed_probe": "P_anatomy",
        "also_helps": ["closeup_breasts", "topless_any_act"],
        "note": "Detail LoRA; stacks under any prompt with exposed chest.",
    },
    "cinematic_photography_pony": {
        "observed_probe": "P_realism",
        "also_helps": ["any_act_photo_polish"],
        "note": "Style lane — orthogonal to act geometry.",
    },
    "explicit_photography_pony": {
        "observed_probe": "P_realism",
        "also_helps": ["any_act_photo_polish", "porn_still_look"],
        "note": "Style lane — orthogonal to act geometry.",
    },
    "buttplug": {
        "observed_probe": "P_anal_toy",
        "also_helps": ["anal_toy", "double_toy", "plugged_during_sex"],
        "note": "Toy presence; orifice (anal vs vaginal) still prompt-sensitive — retest with stricter anal tags.",
        "prompt_retest": True,
    },
    "subtle_analgape": {
        "observed_probe": "P_anal",
        "also_helps": ["solo_gape_detail", "aftercare_spread", "anal_closeup_detail"],
        "note": "Kills partner on partnered anal probe — may still help solo/detail or as late-stack detail after pose locked.",
        "prompt_retest": True,
    },
    "subtle_analsex": {
        "observed_probe": "P_anal",
        "also_helps": ["solo_anal_detail", "anal_orifice_detail"],
        "note": "Same partner-strip class as subtle_analgape; retest with stronger couple / insertion wording.",
        "prompt_retest": True,
    },
    "doggystyle_face_down": {
        "observed_probe": "P_doggy",
        "also_helps": ["prone_bone", "face_down_ass_up", "sleeping_doggy"],
        "note": "Weak on looking-back doggy probe; may still lock prone-bone / face-down if prompt forbids looking-back.",
        "prompt_retest": True,
    },
    "penetration_depth_slider": {
        "observed_probe": "P_doggy",
        "also_helps": ["mild_depth_any_insert"],
        "note": "Weaker than deep_penetration_slider on doggy; keep as soft depth alt if deep_* overcooks other acts.",
        "prompt_retest": True,
    },
    "cowgirl_nonpov": {
        "observed_probe": "P_cowgirl",
        "also_helps": ["girl_on_top_side_view", "non_pov_cowgirl_when_bare_drifts_pov"],
        "note": "Redundant where bare cowgirl is already strong; retest on ckpts/prompts that collapse to POV or reverse.",
        "prompt_retest": True,
    },
    "reverse_upright_straddle": {
        "observed_probe": "P_straddle",
        "also_helps": ["reverse_cowgirl_upright", "back_view_girl_on_top"],
        "note": "Bare already matched intention; may matter when reverse upright fails under crowded prompts.",
        "prompt_retest": True,
    },
    "pov_sex_looking_down": {
        "observed_probe": "P_pov_sex",
        "also_helps": ["male_pov_missionary", "looking_down_insert"],
        "note": "Bare already strong; candidate when POV camera collapses under multi tags.",
        "prompt_retest": True,
    },
    "pov_facesitting": {
        "observed_probe": "P_facesit",
        "also_helps": ["facesitting", "queening", "smother"],
        "note": "Intention miss under current facesit probe (cowgirl drift). Likely prompt/trigger issue — deferred retest with facesit-specific tags, not discard.",
        "prompt_retest": True,
    },
    "footjob": {
        "observed_probe": "P_footjob",
        "also_helps": ["footjob", "soles_on_penis", "toejob"],
        "note": "Bare already good; LoRA may help when feet vanish under complex scenes, or hurt (biglove digits). Prompt/strength retest later.",
        "prompt_retest": True,
    },
    "subtle_fisting": {
        "observed_probe": "P_fisting",
        "also_helps": ["fisting", "hand_insert"],
        "note": "Rendered spread/creampie fingers — may need trigger/weight/prompt change; do not treat as proven dead.",
        "prompt_retest": True,
    },
    "subtle_spreadpussy": {
        "observed_probe": "P_spread",
        "also_helps": ["spread_detail", "presentation"],
        "note": "Redundant vs strong bare spread; may help under clothed→nude or distant framing.",
        "prompt_retest": True,
    },
    "pointy_breasts_pd3": {
        "observed_probe": "P_anatomy",
        "also_helps": ["pointy_breast_shape"],
        "note": "Little lock on standing anatomy probe; may need shape-specific tags / different pose.",
        "prompt_retest": True,
    },
    "pointy_breasts_sd0": {
        "observed_probe": "P_anatomy",
        "also_helps": ["pointy_breast_shape"],
        "note": "Same class as pd3 — prompt-shape retest later.",
        "prompt_retest": True,
    },
}

deferred = [
    {
        "ids": ["pov_facesitting", "subtle_fisting", "subtle_analgape", "subtle_analsex"],
        "why": "Intention miss or partner-strip on default probe — likely prompt/trigger/weight, not inventory discard.",
        "test": "Alternate trigger words, stronger act tags, partner-count positives, anti-cowgirl / anti-solo negatives.",
    },
    {
        "ids": [
            "cowgirl_nonpov",
            "reverse_upright_straddle",
            "pov_sex_looking_down",
            "footjob",
            "subtle_spreadpussy",
            "doggystyle_face_down",
        ],
        "why": "Weak vs already-strong bare on matching probe — may still help when bare fails under harder goals.",
        "test": "Re-run on crowded T3/T4 prompts, alternate camera tags, or ckpts where bare pose collapses.",
    },
    {
        "ids": ["penetration_depth_slider", "pointy_breasts_pd3", "pointy_breasts_sd0"],
        "why": "Marginal vs stronger sibling LoRAs on same probe.",
        "test": "Soft-stack or shape-specific prompts; compare against deep_penetration_slider / breast keepers.",
    },
    {
        "ids": [
            "multiple_penetration",
            "mating_press_v1",
            "deep_penetration_slider",
            "deeper_deepthroat",
            "better_cum_pony",
            "tigolbitties",
        ],
        "why": "Keepers — probe pass only; need cross-act stack matrix.",
        "test": "Apply onto other act goals (multi-pen+oral, fluids on creampie/facial, depth on mating press, breasts under any act).",
    },
]

for n in data["notes"]:
    cid = n["id"]
    info = cross.get(cid)
    if info:
        n["also_helps_acts"] = info.get("also_helps", [])
        n["cross_act_note"] = info.get("note", "")
        if info.get("prompt_retest"):
            n["prompt_retest_later"] = True
    elif n.get("keep_for") in ("skip", "detail_only") or n.get("lift") in ("none", "weak"):
        n.setdefault("prompt_retest_later", True)
        n.setdefault(
            "cross_act_note",
            "Weak/miss on default probe only — may still help other acts or under alternate prompts; deferred matrix cell.",
        )
        n.setdefault("also_helps_acts", [])

data["summary"]["matrix_goal"] = data["matrix_framing"]["goal"]
data["summary"]["prompt_caveat"] = data["matrix_framing"]["prompt_caveat"]
data["summary"]["cross_act_highlights"] = [
    "Keepers are not probe-locked: multi-pen→spit-roast/gangbang; mating_press→folded missionary; deep_pen→any insert depth; DT→spit-roast oral end; fluids/breasts/photo→any act stack.",
    "Weak/skip may still unlock other acts or harder prompts (facesit, fisting, face-down doggy, redundant poses when bare later fails).",
    "Partner-strip subtles (analgape/analsex) kept as detail_only for solo/closeup — retest for partnered use later.",
]
data["cross_act_utility"] = cross
data["deferred_prompt_retests"] = deferred

p.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(f"wrote {p.name}: notes={len(data['notes'])} cross={len(cross)} deferred={len(deferred)}")
