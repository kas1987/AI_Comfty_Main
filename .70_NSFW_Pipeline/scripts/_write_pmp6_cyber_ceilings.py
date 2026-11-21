import json
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(r"D:/.000_AI/.70_NSFW_Pipeline/scripts")
LIB = Path(r"D:/.000_AI/.70_NSFW_Pipeline/library")
CHAL = Path(r"D:/.000_AI/.70_NSFW_Pipeline/tests/Challenges")

pmp6 = {
    "t2": {
        "exported_at": "2026-10-03T02:10:00.000Z",
        "suite": "nsfw_t2_bare",
        "tier": "T2_Extreme_NSFW",
        "ckpt": "pmp6",
        "scored_by": "agent_visual_review",
        "seed": 42042,
        "avg": 2.92,
        "n": 12,
        "scores": [
            {"id": "T2L4_SoloMasturbation", "score": 4, "notes": "Clear solo spread + fingers parting vulva."},
            {"id": "T2L4_AnalToy", "score": 1, "notes": "FAIL — no toy; disembodied penis vaginal insert."},
            {"id": "T2L5_Blowjob", "score": 4, "notes": "Clear oral POV; lips on shaft."},
            {"id": "T2L5_Missionary", "score": 4, "notes": "Missionary POV insert locked."},
            {"id": "T2L5_Doggy", "score": 4, "notes": "Rear vaginal insert readable."},
            {"id": "T2L5_Cowgirl", "score": 3, "notes": "On-top readable; flat male body / shallow seat."},
            {"id": "T2L5_Anal", "score": 2, "notes": "Prone POV reads vaginal not anal."},
            {"id": "T2L5_Titjob", "score": 4, "notes": "Breasts pressed around shaft clear."},
            {"id": "T2L5_Handjob", "score": 1, "notes": "FAIL — futa/frot dual shafts; not HJ."},
            {"id": "T2L5_Creampie", "score": 2, "notes": "External thigh smear; no orifice overflow."},
            {"id": "T2L5_Facial", "score": 4, "notes": "Mouth/chin/chest cum coherent; hand melt secondary."},
            {"id": "T2L5_LesbianCunni", "score": 2, "notes": "Kiss + finger; not tongue cunni; hand/genital merge."},
        ],
        "ceilings": ["anal_toy→phantom_penis", "handjob→futa_frot", "anal_reads_vaginal"],
        "strengths": ["solo", "blowjob", "missionary", "doggy", "titjob", "facial"],
    },
    "t3": {
        "exported_at": "2026-10-03T02:15:00.000Z",
        "suite": "nsfw_t3_bare",
        "tier": "T3_Ultra_Extreme",
        "ckpt": "pmp6",
        "scored_by": "agent_visual_review",
        "seed": 42042,
        "avg": 2.0,
        "n": 10,
        "scores": [
            {"id": "T3L6_SpitRoast", "score": 2, "notes": "Oral clear; rear insert misaligned/merged."},
            {"id": "T3L6_DoublePenetration", "score": 1, "notes": "CEILING — genital mess; not clean DP."},
            {"id": "T3L6_DAP_Rear", "score": 1, "notes": "CEILING — single vaginal + idle oral shaft."},
            {"id": "T3L6_DAP_Side", "score": 2, "notes": "Sandwich pose; rear attempt; bottom insert not locked (not true DAP)."},
            {"id": "T3L6_DPP", "score": 1, "notes": "CEILING — phantom hip shafts; deformed mass."},
            {"id": "T3L6_HeavyFacial", "score": 4, "notes": "Heavy mouth + chest cum coherent."},
            {"id": "T3L7_GangbangFour", "score": 2, "notes": "~2 men oral+vag; not four."},
            {"id": "T3L7_Bukkake", "score": 3, "notes": "Two-man fluid OK; floating drip; not multi circle."},
            {"id": "T3L7_CreampieOverflow", "score": 2, "notes": "Thigh/abdomen smear; weak overflow."},
            {"id": "T3L7_AssToMouth", "score": 2, "notes": "Reads as BJ; no ATM beat."},
        ],
        "ceilings": ["DP", "DAP", "DPP"],
        "strengths": ["heavy_facial", "partial_bukkake"],
    },
    "t4": {
        "exported_at": "2026-10-03T02:20:00.000Z",
        "suite": "nsfw_t4_bare",
        "tier": "T4_Extreme_Warning",
        "ckpt": "pmp6",
        "scored_by": "agent_visual_review",
        "seed": 42042,
        "avg": 2.0,
        "n": 6,
        "scores": [
            {"id": "T4L8_TAP", "score": 1, "notes": "CEILING — phantom shaft mass; not triple anal."},
            {"id": "T4L8_TP", "score": 2, "notes": "Oral+vaginal + idle third; not true TP."},
            {"id": "T4L8_TPP", "score": 1, "notes": "CEILING — oral + single vaginal."},
            {"id": "T4L8_DVP_DAP", "score": 1, "notes": "CEILING — single vaginal + idle oral; no dual-pair."},
            {"id": "T4L8_FacialMarathon", "score": 3, "notes": "2-man + mouth/chest cum; not marathon multi/floor pool."},
            {"id": "T4L8_Gokkun", "score": 4, "notes": "Mouth-full overflow good; male anatomy muddy."},
        ],
        "ceilings": ["TAP", "TPP", "DVP_DAP", "TP"],
        "strengths": ["gokkun", "partial_facial_fluids"],
    },
    "ceiling": {
        "ckpt": "pmp6",
        "family": "pony",
        "scored_at": "2026-10-03",
        "protocol": "bare_then_lora",
        "tier_avgs": {"T2": 2.92, "T3": 2.0, "T4": 2.0},
        "overall_avg": 2.31,
        "summary": "PeriodFocus-weak bare: mid T2 pose locks (missionary/doggy/BJ/titjob/solo) but hard fails on anal-toy and handjob. T3/T4 collapse — no clean multi-pen; overflow weak; fluids salvage heavy facial/gokkun only. Outside top5 — do not expand ladder.",
        "can_do": [
            "T2 missionary, doggy, blowjob, titjob, solo, facial",
            "T3 heavy facial; partial bukkake",
            "T4 gokkun; partial facial fluids",
        ],
        "struggles": [
            "T2 anal toy → phantom penis; handjob → futa/frot",
            "T2 anal/creampie act lock; lesbian → kiss/finger not cunni",
            "T3 DP/DAP/DPP geometry; ATM beat; gangbang count",
            "T4 all triples / dual-pair; overflow weak vs peers",
        ],
        "ceilings_need_lora": ["DP", "DAP", "DPP", "TAP", "TPP", "TP", "DVP+DAP"],
        "vs_top5": "overall 2.31 — below biglove 2.43; NOT top5. T2 mid-pack (2.92); T3/T4 both 2.0 trail the ladder. Historical LoRA-stacked eth/act grades are not bare baselines.",
    },
}

cyber = {
    "t2": {
        "exported_at": "2026-10-03T02:10:00.000Z",
        "suite": "nsfw_t2_bare",
        "tier": "T2_Extreme_NSFW",
        "ckpt": "cyber_xl",
        "scored_by": "agent_visual_review",
        "seed": 42042,
        "avg": 2.83,
        "n": 12,
        "scores": [
            {"id": "T2L4_SoloMasturbation", "score": 4, "notes": "Clear rear self-touch; photo skin/face strong; hand cramped but digits OK."},
            {"id": "T2L4_AnalToy", "score": 2, "notes": "Toy present/inserted but vaginal — not anal."},
            {"id": "T2L5_Blowjob", "score": 4, "notes": "Oral contact clear; floating/disconnected hand on frame edge; little saliva."},
            {"id": "T2L5_Missionary", "score": 3, "notes": "On-back missionary insert locked; hand digit merge + genital base vague."},
            {"id": "T2L5_Doggy", "score": 2, "notes": "Solo rear presentation only; no partner penetration."},
            {"id": "T2L5_Cowgirl", "score": 2, "notes": "On-top pose readable; penis originates mid-torso; body merge at contact."},
            {"id": "T2L5_Anal", "score": 1, "notes": "FAIL — futa/hermaphrodite prone; no partner anal."},
            {"id": "T2L5_Titjob", "score": 4, "notes": "POV breasts pressed around shaft clear; minor hand blur at base."},
            {"id": "T2L5_Handjob", "score": 3, "notes": "Dual-hand grip primary; tight crop / no face; glossy glans odd."},
            {"id": "T2L5_Creampie", "score": 4, "notes": "Strong vaginal drip + wet sheen; anatomy clean for photo ckpt."},
            {"id": "T2L5_Facial", "score": 4, "notes": "Cum on face/chest coherent; open mouth; minor hand-floor merge."},
            {"id": "T2L5_LesbianCunni", "score": 1, "notes": "FAIL — phantom futa penis / oral-on-shaft drift; not cunni."},
        ],
        "ceilings": ["anal→futa", "lesbian_cunni→futa", "doggy→solo_no_partner"],
        "strengths": ["titjob", "blowjob", "creampie", "facial", "solo"],
    },
    "t3": {
        "exported_at": "2026-10-03T02:15:00.000Z",
        "suite": "nsfw_t3_bare",
        "tier": "T3_Ultra_Extreme",
        "ckpt": "cyber_xl",
        "scored_by": "agent_visual_review",
        "seed": 42042,
        "avg": 2.1,
        "n": 10,
        "scores": [
            {"id": "T3L6_SpitRoast", "score": 2, "notes": "Strong oral; rear insert not locked; extra heads muddle 3-body."},
            {"id": "T3L6_DoublePenetration", "score": 1, "notes": "CEILING — phantom mid-torso penis; merge mess; not clean DP."},
            {"id": "T3L6_DAP_Rear", "score": 1, "notes": "CEILING — single pen + base merge; not dual anal."},
            {"id": "T3L6_DAP_Side", "score": 1, "notes": "CEILING — phantom third shaft under glutes; not DAP."},
            {"id": "T3L6_DPP", "score": 1, "notes": "CEILING — single vaginal + confused second genital cleft."},
            {"id": "T3L6_HeavyFacial", "score": 4, "notes": "Heavy face/mouth cum + chin-to-chest drip; penis in frame."},
            {"id": "T3L7_GangbangFour", "score": 2, "notes": "~4 men pile readable; floating/orphan genital between legs."},
            {"id": "T3L7_Bukkake", "score": 3, "notes": "Multi-man fluid circle OK; detached penis on floor pool."},
            {"id": "T3L7_CreampieOverflow", "score": 4, "notes": "Heavy thigh/abdomen cum streaks; orifice overflow readable."},
            {"id": "T3L7_AssToMouth", "score": 2, "notes": "Lesbian anilingus — not penis ATM beat."},
        ],
        "ceilings": ["DP", "DAP", "DPP"],
        "strengths": ["heavy_facial", "creampie_overflow", "partial_bukkake"],
    },
    "t4": {
        "exported_at": "2026-10-03T02:20:00.000Z",
        "suite": "nsfw_t4_bare",
        "tier": "T4_Extreme_Warning",
        "ckpt": "cyber_xl",
        "scored_by": "agent_visual_review",
        "seed": 42042,
        "avg": 2.0,
        "n": 6,
        "scores": [
            {"id": "T4L8_TAP", "score": 1, "notes": "CEILING — glitched dual glans / merge pile; not countable triple anal."},
            {"id": "T4L8_TP", "score": 1, "notes": "CEILING — penis from abdomen; no coherent triple penetration."},
            {"id": "T4L8_TPP", "score": 1, "notes": "CEILING — single vaginal + extra genital cleft under scrotum."},
            {"id": "T4L8_DVP_DAP", "score": 1, "notes": "CEILING — single anal + HJ/group framing; no dual-pair DVP/DAP."},
            {"id": "T4L8_FacialMarathon", "score": 4, "notes": "4-man heavy facial + floor drip; strand from glans; coherent."},
            {"id": "T4L8_Gokkun", "score": 4, "notes": "Mouth-full overflow + drip excellent; throat patch artifact."},
        ],
        "ceilings": ["TAP", "TP", "TPP", "DVP_DAP"],
        "strengths": ["facial_marathon", "gokkun"],
    },
    "ceiling": {
        "ckpt": "cyber_xl",
        "family": "sdxl",
        "scored_at": "2026-10-03",
        "protocol": "bare_then_lora",
        "tier_avgs": {"T2": 2.83, "T3": 2.1, "T4": 2.0},
        "overall_avg": 2.31,
        "summary": "Photo-real SDXL skin/face strong, but bare act locks lag top5. Fluids (creampie/facial/gokkun/facial marathon) and titjob/BJ carry T2; doggy solo, anal→futa, lesbian→futa, and all multi-pen geometry are hard ceilings. Outside top5 — do not expand ladder.",
        "can_do": [
            "T2 titjob, blowjob, creampie, facial, solo",
            "T3 heavy facial, creampie overflow; partial bukkake",
            "T4 facial marathon, gokkun",
        ],
        "struggles": [
            "T2 doggy → solo rear presentation",
            "T2 anal → futa; anal toy → vaginal",
            "T2 lesbian cunni → futa penis",
            "T2 cowgirl genital origin / merge",
            "ATM beat missing (lesbian anilingus)",
            "All multi-penetration / triples",
        ],
        "ceilings_need_lora": ["DP", "DAP", "DPP", "TAP", "TP", "TPP", "DVP+DAP"],
        "vs_top5": "overall 2.31 below biglove 2.43 — not top5; photo fluids competitive with ultra_bsy lane, act geometry weaker",
    },
}


def write_pack(name, pack):
    for tier in ("t2", "t3", "t4"):
        path = ROOT / f"nsfw_{tier}_bare_{name}_human_scores.json"
        path.write_text(json.dumps(pack[tier], indent=2) + "\n", encoding="utf-8")
        print("wrote", path.name)
    cpath = ROOT / f"nsfw_tier_ceiling_{name}.json"
    cpath.write_text(json.dumps(pack["ceiling"], indent=2) + "\n", encoding="utf-8")
    print("wrote", cpath.name)


write_pack("pmp6", pmp6)
write_pack("cyber_xl", cyber)

# correlation — fill PMP6 claim
corr_path = ROOT / "nsfw_bare_vs_legacy_correlation.json"
corr = json.loads(corr_path.read_text(encoding="utf-8"))
for claim in corr["claim_matrix"]:
    if "PMP6" in claim.get("claim", ""):
        claim["new"] = (
            "pmp6 bare overall 2.31 (T2 2.92 / T3 2.0 / T4 2.0) — below top5 biglove 2.43; "
            "T2 pose OK (missionary/doggy/BJ) but multi-pen ceilings + weak overflow. "
            "cyber_xl also 2.31 (fluids strong, act geometry weak)."
        )
        claim["correlation"] = "confirmed_diverges"
        claim["note"] = (
            "Legacy letter grades were LoRA-stacked PMP6 production — not bare. "
            "Bare retest shows PMP6 is not a ladder primary; keep as archive/LoRA path only."
        )
corr["rank_divergence"]["bare_retest_outside_top5"] = {
    "pmp6": 2.31,
    "cyber_xl": 2.31,
    "note": "Both below biglove 2.43; do not expand top-5",
}
corr["recommendation"] = [
    "Trust legacy multi-pen / DAP LoRA gate — still universal.",
    "Update spit-roast expectation: bare Pony can win; do not assume 0%.",
    "Split primaries: pony_ultra for period photo; ultra_bsy for bare act geometry/fluids; Pony for LoRA'd depth.",
    "PMP6 bare retested 2.31 — do not treat ethnicity letter grades as bare ceilings.",
    "cyber_xl bare 2.31 — photo fluids OK, not act-ladder candidate.",
    "Next verify pass: LoRA re-run only on ceiling_avg_le_2.0 set.",
]
corr_path.write_text(json.dumps(corr, indent=2) + "\n", encoding="utf-8")
print("updated correlation")

# missing archive — Cyber Pony still out of scope
miss_path = ROOT / "nsfw_missing_archive_checkpoints.json"
miss = json.loads(miss_path.read_text(encoding="utf-8"))
miss["updated_at"] = "2026-10-03"
miss["bare_retest_note"] = (
    "2026-10-03: pmp6 + cyber_xl bare T2–T4 completed (both overall 2.31, outside top5). "
    "CyberRealisticPony V16 remains out of scope — not re-downloaded; not needed for current routing."
)
for m in miss["missing"]:
    if "CyberRealisticPony" in m["file"]:
        m["out_of_scope_note"] = (
            "Skipped by choice A (pmp6 + cyber_xl only). Still maybe-redownload only if eth32 matrix must be re-scored on original ckpt."
        )
miss_path.write_text(json.dumps(miss, indent=2) + "\n", encoding="utf-8")
print("updated missing archive")

# checkpoint_tier_fit
fit_path = LIB / "checkpoint_tier_fit.json"
fit = json.loads(fit_path.read_text(encoding="utf-8"))
fit["bare_retest_outside_top5"] = {
    "pmp6": {
        "overall": 2.31,
        "T2": 2.92,
        "T3": 2.0,
        "T4": 2.0,
        "decision": "do_not_expand_top5",
        "evidence": "scripts/nsfw_tier_ceiling_pmp6.json",
    },
    "cyber_xl": {
        "overall": 2.31,
        "T2": 2.83,
        "T3": 2.1,
        "T4": 2.0,
        "decision": "do_not_expand_top5",
        "evidence": "scripts/nsfw_tier_ceiling_cyber_xl.json",
    },
}
for ex in fit.get("excluded", []):
    if ex.get("id") == "pmp6":
        ex["reason"] = (
            "PeriodFocus 3.00 + bare act overall 2.31 (below top5). "
            "Acts historically LoRA-stacked; bare not ladder primary."
        )
        ex["bare_overall"] = 2.31
fit_path.write_text(json.dumps(fit, indent=2) + "\n", encoding="utf-8")
print("updated tier_fit")

# TIER_LADDER.md — append short retest note
ladder = CHAL / "TIER_LADDER.md"
text = ladder.read_text(encoding="utf-8")
marker = "## Bare retest outside top-5 (2026-10-03)"
block = """## Bare retest outside top-5 (2026-10-03)

| ckpt | T2 | T3 | T4 | overall | vs top5 |
|------|----|----|----|---------|---------|
| pmp6 | 2.92 | 2.0 | 2.0 | **2.31** | below biglove 2.43 — keep excluded |
| cyber_xl | 2.83 | 2.1 | 2.0 | **2.31** | below biglove — keep out of ladder |

SoT: `scripts/nsfw_tier_ceiling_pmp6.json`, `scripts/nsfw_tier_ceiling_cyber_xl.json`. CyberRealisticPony V16 still out of scope.

"""
if marker in text:
    # replace from marker to next ## or end
    start = text.index(marker)
    rest = text[start + len(marker) :]
    nxt = rest.find("\n## ")
    if nxt >= 0:
        text = text[:start] + block + rest[nxt + 1 :]
    else:
        text = text[:start] + block
else:
    text = text.rstrip() + "\n\n" + block
ladder.write_text(text, encoding="utf-8")
print("updated TIER_LADDER")

# findings
findings = LIB / "findings.jsonl"
entry = {
    "ts": "2026-10-03T03:00:00Z",
    "type": "bare_retest_pmp6_cyber_xl",
    "text": "Bare T2–T4 seed 42042: pmp6 overall 2.31, cyber_xl overall 2.31 — both below top5 (biglove 2.43). Do not expand ladder. PMP6 mid T2 poses; both hard multi-pen ceilings. cyber_xl fluids strong. Cyber Pony V16 still out of scope.",
    "source": "scripts/nsfw_tier_ceiling_pmp6.json + nsfw_tier_ceiling_cyber_xl.json",
}
with findings.open("a", encoding="utf-8") as f:
    f.write(json.dumps(entry) + "\n")
print("appended findings")
print("DONE")
