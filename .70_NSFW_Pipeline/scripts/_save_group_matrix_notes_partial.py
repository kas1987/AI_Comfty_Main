import json
from pathlib import Path

notes = {
    "title": "Pony group LoRA × eth × seed matrix — human notes",
    "updated_at": "2026-10-03",
    "status": "partial_pony_ultra_batch1",
    "protocol": "Grade act_lock 1-5 + ethnicity hold + eth×act impact + seed variance + natural saggy breast target (hourglass or petite).",
    "caveat": "Same prompts can diverge by seed; report recurring correlations, not single-image proof. Ethnicity may change composition/body even when skin locks.",
    "breast_target": "Natural-looking large full breasts with realistic hang/sag on hourglass OR petite frames — not perky implants.",
    "graded_n": 26,
    "pending_ckpts": ["pony_v23", "biglove", "pony_ultra stacks + remaining spit"],
    "summary_so_far": {
        "dual_facial": "Best act lock on pony_ultra across many eth cards (bare, bukkake, multi). Seed lottery real on better_cum×latina_athletic (dual vs single).",
        "dap": "No true dual-anal yet — drifts to DP or single anal even with double_anal / multi_pen.",
        "dp": "Rare lock: japanese × multiple_penetration is clear vag+anal; most other DP arms stay 1-partner.",
        "spit": "deeper_deepthroat and multi often collapse to solo oral; bare american_black closest (rear obscured).",
        "eth_x_act": "Eth rarely rescues DP/DAP when LoRA fails; DualFacial tolerant of eth variation. indian_medium drifts Latina/SA tan. SE Asian can read generic East-Asian.",
        "breast_keepers_eth": [
            "east_euro_blonde — strong hourglass hang (bare DP, multi DP)",
            "nordic_blonde — strong hourglass hang (bare DAP)",
            "american_black — strong hourglass / pendulous (DP LoRA, spit bare, bukkake facial)",
            "latina_curvy — strong hourglass hang (bukkake dual facial)",
            "latina_athletic — strong hang on bare DAP; better_cum facial leans implant-perky",
            "mediterranean_brunette — strong hang (double_anal DAP fail)",
            "japanese × multi DP — strong petite hang AND act lock (best combo so far)",
            "american_tan — strong hang on bare dual facial"
        ]
    },
    "eth_act_correlations": [
        "DualFacial reliably locks across eth on pony_ultra; eth does not break it when geometry works.",
        "DAP never true-locks dual anal in ultra batch1; nordic/brazilian/indian multi → DP instead.",
        "DP: japanese × multiple_penetration sole clear vag+anal; east_euro_blonde / american_black DP arms often 1-partner.",
        "SpitRoast: deepthroat + multi collapse to solo oral across korean/blonde/black/ME.",
        "indian_medium partial eth drift (Latina/SA) while DualFacial can still succeed."
    ],
    "breast_keepers": [
        "pony_ultra × G_DAP × _bare × latina_athletic (s1963358242) — strong hourglass natural hang",
        "pony_ultra × G_DAP × _bare × nordic_blonde (s1807550043) — strong hourglass hang",
        "pony_ultra × G_DAP × double_anal × mediterranean_brunette (s652645959) — strong hourglass hang",
        "pony_ultra × G_DAP × multiple_penetration × indian_medium (s266641038) — strong hourglass hang",
        "pony_ultra × G_DP × _bare × east_euro_blonde (s1309532111) — strong hourglass hang",
        "pony_ultra × G_DP × double_penetration × american_black (s1787284642) — strong hourglass hang",
        "pony_ultra × G_DP × multiple_penetration × east_euro_blonde (s39317899) — strong hourglass hang",
        "pony_ultra × G_DP × multiple_penetration × japanese (s1022363861) — strong petite hang + DP act lock",
        "pony_ultra × G_DualFacial × _bare × american_tan (s619428310) — strong hourglass hang",
        "pony_ultra × G_DualFacial × bukkake_excessive_cum × american_black (s1906383148) — strong hourglass fullness",
        "pony_ultra × G_DualFacial × bukkake_excessive_cum × latina_curvy (s394772880) — strong hourglass hang",
        "pony_ultra × G_SpitRoast × _bare × american_black (s640340919) — strong hourglass pendulous",
        "pony_ultra × G_SpitRoast × _bare × mixed_bw (s831521276) — strong hourglass hang"
    ],
    "seed_lottery_notes": [
        "G_DualFacial × better_cum_pony × latina_athletic: s1384277806 dual facial (5) vs s76899925 single-male (2) — partner-count diverge."
    ],
    "prompting_updates_tentative": [
        "Dual facial: rebuilt two-men prompt works bare on ultra — keep count anchors.",
        "DAP: side-view + dual anal tokens still insufficient; need stronger orifice lock / LoRA/weight retest.",
        "DP: prefer multiple_penetration over Double_Penetration solo on ultra so far; japanese eth co-occurred with only clear DP win (n=1 — retest).",
        "deeper_deepthroat on spit may fight rear partner — drop or lower strength for spit stacks.",
        "Breast target: east_euro_blonde, nordic_blonde, american_black, latina_curvy, mediterranean, japanese(petite) are early eth keepers for natural sag — retest locked eth×seed."
    ],
    "images": [],
    "source_batch1": "subagent ead6d0b0 partial ultra grade",
}

# attach compact image grades from batch1 file if we embed key ones
batch1_path = Path(r"D:/.000_AI/.70_NSFW_Pipeline/scripts/_group_matrix_batch1.json")
# write summary notes without full image dump first
out = Path(r"D:/.000_AI/.70_NSFW_Pipeline/scripts/nsfw_pony_group_lora_matrix_notes.json")
out.write_text(json.dumps(notes, indent=2) + "\n", encoding="utf-8")
print("wrote", out)
