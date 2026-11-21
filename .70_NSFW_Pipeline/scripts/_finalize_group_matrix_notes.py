import json
from pathlib import Path

ROOT = Path(r"D:/.000_AI/.70_NSFW_Pipeline/scripts")
LIB = Path(r"D:/.000_AI/.70_NSFW_Pipeline/library")

# Compact final notes from ultra batch1 + subagent 5ee81dd5
notes = {
    "title": "Pony group LoRA × eth × seed matrix — human notes",
    "updated_at": "2026-10-03",
    "status": "graded_complete_minus_cancelled_biglove_tail",
    "protocol": "act_lock 1-5 + ethnicity hold + eth×act + seed variance + natural sag breast (hourglass|petite).",
    "caveat": "Seed lottery real; report correlations. biglove specialist/stack arms user-rejected mid-run — remaining biglove cancelled; do not expand top-5.",
    "user_reject": {
        "ckpt": "biglove",
        "note": "Last ~15 images (biglove) off/incorrect look. Cancelled remaining. Eth breast sweep = pony_v23 + pony_ultra only.",
    },
    "graded_sources": [
        "ultra batch1 (~26)",
        "subagent 5ee81dd5 (~54 new: ultra stacks + v23 + partial biglove)",
    ],
    "summary": {
        "dual_facial": "Most reliable act across eth on ultra + v23 (bare/multi/better_cum/bukkake when 2 pensises visible).",
        "dap": "Never true dual-anal — collapses to DP or single. Treat DAP arms as accidental DP path for now.",
        "dp": "v23 clearer than ultra: east_euro_brunette×multi_pen and indian_medium×stack_multi_dp lock vag+anal. Ultra japanese×multi/stack also DP. Double_Penetration solo weak.",
        "spit": "multi_pen helps v23 latina_curvy/brazilian; deeper_deepthroat often kills rear — drop for spit.",
        "biglove": "DualFacial/breast sometimes OK; DP/DAP systematically drift (spit/titjob). Dropped from act-critical + eth breast lane.",
        "top2": "pony_v23 + pony_ultra",
    },
    "eth_act_correlations": [
        "DualFacial rarely broken by eth when two pensises frame face.",
        "DAP→DP recurrent (nordic/japanese/korean/SEA stacks).",
        "DP: prefer multiple_penetration or stack_multi_dp on v23; avoid double_penetration solo.",
        "indian_medium / middle_eastern / mixed_bw eth drift continues (SA↔ME↔Latina; mixed→Caucasian).",
        "ultra korean×cum stack can eth-drift Caucasian; v23 korean DualFacial holds better.",
        "Eth rarely rescues DP/DAP when LoRA arm fails.",
    ],
    "breast_keepers_eth_priority": [
        "nordic_blonde",
        "east_euro_blonde",
        "east_euro_brunette",
        "american_black",
        "latina_curvy",
        "mediterranean_brunette",
        "japanese (petite)",
        "korean",
        "brazilian_bronze",
        "american_tan",
        "indian_medium",
    ],
    "breast_keepers": [
        "pony_v23 × G_DAP × _bare × nordic_blonde — strong hang + clear DP geo",
        "pony_v23 × G_DP × multiple_penetration × east_euro_brunette — hang + DP lock",
        "pony_v23 × G_DP × stack_multi_dp × indian_medium — pendulous + DP",
        "pony_v23 × G_DualFacial × multi/better_cum × korean/ME — strong hang",
        "pony_v23 × G_SpitRoast × multi × latina_curvy / brazilian — hang + spit",
        "pony_ultra × japanese multi/stack DP — petite hang + DP",
        "pony_ultra bare/bukkake DualFacial — east_euro/nordic/american_black/latina/american_tan (prior batch)",
    ],
    "lora_confirmations": [
        "multiple_penetration: best multi unlock on v23 (DP/spit); not true DAP.",
        "double_penetration solo: weak.",
        "double_anal / DAP stacks: DP generators, not dual anal.",
        "better_cum: DualFacial help; can overshoot partner count.",
        "deeper_deepthroat: fights spit rear — avoid on spit stacks.",
        "ultra stack_multi_dp: little gain vs bare.",
    ],
    "seed_lottery_notes": [
        "ultra better_cum×latina_athletic: dual vs single facial.",
        "v23 spit latina_curvy: bare solo oral vs multi clear spit.",
        "biglove DP×multi×american_tan: facial/tit vs spit across seeds.",
    ],
    "prompting_updates": [
        "DP: multiple_penetration or stack_multi_dp on v23; rebuilt orifice+count anchors.",
        "DAP: still ceiling — try All_Holes/NM_DAP later; don't trust DAP-named alone.",
        "Spit: bare or multi_pen; drop/lower deeper_deepthroat.",
        "DualFacial: keep two-men count anchors.",
        "Breast eth sweep: sag>mass tags; strip eth-card large/heavy breasts; v23+ultra only.",
    ],
    "next": {
        "eth_breast_sweep": "scripts/nsfw_pony_eth_breast_sweep.json — 84 jobs re-queued after sag/mass retune",
        "ckpts": ["pony_v23", "pony_ultra"],
    },
}

path = ROOT / "nsfw_pony_group_lora_matrix_notes.json"
path.write_text(json.dumps(notes, indent=2) + "\n", encoding="utf-8")
print("wrote", path)

# findings
findings = LIB / "findings.jsonl"
entry = {
    "ts": "2026-10-03T03:20:00Z",
    "type": "pony_group_lora_matrix_graded",
    "text": "Pony group matrix graded: DualFacial reliable; DAP never true dual-anal (→DP); DP clearer on pony_v23 (multi_pen/stack) than ultra. biglove DP/DAP drift — user-rejected, dropped. Top-2 for eth breast: v23+ultra. deeper_deepthroat fights spit.",
    "source": "scripts/nsfw_pony_group_lora_matrix_notes.json",
}
with findings.open("a", encoding="utf-8") as f:
    f.write(json.dumps(entry) + "\n")
print("appended findings")

# lane pointer
lanes_path = ROOT / "nsfw_lora_family_lanes.json"
lanes = json.loads(lanes_path.read_text(encoding="utf-8"))
g = lanes.get("pony_group_lora_matrix") or {}
g["graded_at"] = "2026-10-03"
g["notes"] = "scripts/nsfw_pony_group_lora_matrix_notes.json"
g["result"] = (
    "DualFacial OK; DAP ceiling; DP prefer v23+multi_pen; biglove dropped; top2=v23+ultra"
)
lanes["pony_group_lora_matrix"] = g
lanes_path.write_text(json.dumps(lanes, indent=2) + "\n", encoding="utf-8")
print("updated family lanes")
