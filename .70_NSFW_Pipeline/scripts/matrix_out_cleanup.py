"""Retain Matrix Seeds Out: copy keeper exemplars, delete superseded matrix sessions.

The retired `_OUT` PNGs were deleted on 2026-10-28. `keepers/` was never populated.
A later `--execute` finds nothing to copy. Policy: manual_analysis/RETENTION.md

Usage:
  python scripts/matrix_out_cleanup.py              # dry-run
  python scripts/matrix_out_cleanup.py --execute    # copy + delete
"""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from db_paths import HUB_ROOT, MATRIX_SEEDS_OUT, PIPELINE_ROOT

LIVE_MATRIX = MATRIX_SEEDS_OUT / "matrix"
KEEPERS = HUB_ROOT / ".20_Matrix_Seeds" / "keepers"

# Live sessions to keep under _OUT/matrix/
KEEP_PREFIXES = (
    "type_coverage_board_",
    "maja_kira_hang_teardrop_1p3_board_",
    "lived_in_30_triad_v2_board_",
)

# Explicit REFS from maja_lewandowska/REFS.md (relative to LIVE_MATRIX)
MAJA_REFS = [
    ("lived_in/v1_clothed_fabric_hang_ultra.png", "lived_in_30_triad_board_ultra_bsy_L004/00_00_sz_tear_pend_s120100_00001_.png"),
    ("lived_in/v1_nude_soft_hang_v17.png", "lived_in_30_triad_board_crp_v17_L001/00_00_sz_nat_pend_s120100_00001_.png"),
    ("lived_in/v1_pool_wet_hang_v17.png", "lived_in_30_triad_board_crp_v17_L055/00_00_sz_tear_pend_s120100_00001_.png"),
    ("lived_in/v1_bath_softer_hang_v18.png", "lived_in_30_triad_board_crp_v18_L002/00_00_sz_nat_full_s120100_00001_.png"),
    ("lived_in/v2_balcony_sweater_ultra.png", "lived_in_30_triad_v2_board_ultra_bsy_L010/00_00_sz_nat_s121100_00001_.png"),
    ("lived_in/v2_picnic_ultra.png", "lived_in_30_triad_v2_board_ultra_bsy_L030/00_00_sz_nat_s121100_00001_.png"),
    ("lived_in/v2_picnic_v18.png", "lived_in_30_triad_v2_board_crp_v18_L030/00_00_sz_nat_s121100_00001_.png"),
    ("lived_in/v2_farmers_market_v17.png", "lived_in_30_triad_v2_board_crp_v17_L023/00_00_sz_full_nat_s121100_00001_.png"),
]

# Hang 1.3 proof exemplars (first PNG in session if present)
HANG_EXEMPLARS = [
    ("natural_hang_1p3/H01_lean_maja_v17.png", "maja_kira_hang_teardrop_1p3_board_crp_v17_H01_lean_forward_kneel"),
    ("natural_hang_1p3/H01_lean_kira_v17.png", "maja_kira_hang_teardrop_1p3_board_crp_v17_H01_lean_forward_kneel"),
    ("natural_hang_1p3/H02_allfours_maja_v17.png", "maja_kira_hang_teardrop_1p3_board_crp_v17_H02_all_fours_side"),
    ("natural_hang_1p3/H02_allfours_kira_v17.png", "maja_kira_hang_teardrop_1p3_board_crp_v17_H02_all_fours_side"),
]


def _first_png(session_dir: Path, key_substr: str | None = None) -> Path | None:
    if not session_dir.is_dir():
        return None
    pngs = sorted(session_dir.rglob("*.png"))
    if key_substr:
        hit = [p for p in pngs if key_substr in p.name]
        if hit:
            return hit[0]
    return pngs[0] if pngs else None


def copy_keepers(execute: bool) -> list[str]:
    log: list[str] = []
    for dest_rel, src_rel in MAJA_REFS:
        src = LIVE_MATRIX / src_rel
        dest = KEEPERS / dest_rel
        if not src.is_file():
            log.append(f"MISSING ref {src_rel}")
            continue
        log.append(f"KEEP {src_rel} -> keepers/{dest_rel}")
        if execute:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)

    # Hang: maja = *maja*, kira = *kira*
    hang_map = [
        (HANG_EXEMPLARS[0][0], HANG_EXEMPLARS[0][1], "maja"),
        (HANG_EXEMPLARS[1][0], HANG_EXEMPLARS[1][1], "kira"),
        (HANG_EXEMPLARS[2][0], HANG_EXEMPLARS[2][1], "maja"),
        (HANG_EXEMPLARS[3][0], HANG_EXEMPLARS[3][1], "kira"),
    ]
    for dest_rel, session, key in hang_map:
        src = _first_png(LIVE_MATRIX / session, key)
        if src is None:
            log.append(f"MISSING hang {session} ({key})")
            continue
        log.append(f"KEEP {src.relative_to(LIVE_MATRIX)} -> keepers/{dest_rel}")
        if execute:
            dest = KEEPERS / dest_rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)

    # Kira act prefs — up to 4 PNGs
    prefs = sorted(LIVE_MATRIX.glob("kira_queen_act_prefs_board_*"))
    n = 0
    for d in prefs:
        for png in sorted(d.rglob("*.png"))[:1]:
            dest_rel = f"kira_act_prefs/{d.name[:40]}_{png.name}"
            log.append(f"KEEP {png.relative_to(LIVE_MATRIX)} -> keepers/{dest_rel}")
            if execute:
                dest = KEEPERS / dest_rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(png, dest)
            n += 1
            if n >= 4:
                break
        if n >= 4:
            break
    return log


def sessions_to_delete() -> list[Path]:
    if not LIVE_MATRIX.is_dir():
        return []
    out: list[Path] = []
    for d in sorted(LIVE_MATRIX.iterdir()):
        if not d.is_dir():
            continue
        if any(d.name.startswith(p) for p in KEEP_PREFIXES):
            continue
        out.append(d)
    return out


def dir_bytes(path: Path) -> int:
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file())


def update_maja_refs(execute: bool) -> None:
    path = PIPELINE_ROOT / "manual_analysis" / "characters" / "maja_lewandowska" / "REFS.md"
    text = """# Maja — keeper reference paths

Exemplars on the **keepers shelf** (live Matrix sessions may be deleted after grade).

Base: `D:\\.000_AI\\.20_Matrix_Seeds\\keepers\\`

| Why | Ckpt | Path |
|---|---|---|
| Clothed fabric hang (v1) | ultra_bsy | `lived_in/v1_clothed_fabric_hang_ultra.png` |
| Nude soft hang bed (v1) | crp_v17 | `lived_in/v1_nude_soft_hang_v17.png` |
| Pool wet hang (v1) | crp_v17 | `lived_in/v1_pool_wet_hang_v17.png` |
| Bath softer hang (v1) | crp_v18 | `lived_in/v1_bath_softer_hang_v18.png` |
| Balcony sweater clothed (v2) | ultra_bsy | `lived_in/v2_balcony_sweater_ultra.png` |
| Picnic clothed soft (v2) | ultra_bsy | `lived_in/v2_picnic_ultra.png` |
| Picnic clothed (v2) | crp_v18 | `lived_in/v2_picnic_v18.png` |
| Farmers market walk (v2) | crp_v17 | `lived_in/v2_farmers_market_v17.png` |

Live v2 board (still retained under `_OUT/matrix/`): `lived_in_30_triad_v2_board_*`  
Hang proof shelf: `keepers/natural_hang_1p3/`  
Policy: [`../../RETENTION.md`](../../RETENTION.md)  
Grades: [`../matrices/lived_in_30_triad_board/GRADES.md`](../matrices/lived_in_30_triad_board/GRADES.md) · [`../matrices/lived_in_30_triad_v2_board/GRADES.md`](../matrices/lived_in_30_triad_v2_board/GRADES.md)
"""
    if execute:
        path.write_text(text, encoding="utf-8")


def update_kira_refs(execute: bool) -> None:
    path = PIPELINE_ROOT / "manual_analysis" / "characters" / "kira_queen" / "REFS.md"
    text = path.read_text(encoding="utf-8")
    needle = "## Best gens so far (act prefs board)\n\n`D:\\.000_AI\\.20_Matrix_Seeds\\_OUT\\matrix\\kira_queen_act_prefs_board_*`"
    repl = (
        "## Best gens so far (act prefs board)\n\n"
        "Exemplars: `D:\\.000_AI\\.20_Matrix_Seeds\\keepers\\kira_act_prefs\\` "
        "(full sessions deleted per RETENTION.md). "
        "Grades still at"
    )
    # simpler rewrite of that section
    new = """# Kira Queen — refs

Atlas profile: `D:\\.101_Persona_Metadata_Atlas\\.01_Active_Atlas_Profiles\\kira_queen\\metadata\\profile\\CHARACTER_PROFILE.json`
Galleries: `D:\\.101_Persona_Metadata_Atlas\\.01_Active_Atlas_Profiles\\kira_queen\\media\\images` (358 images)

## How to use images

| Use | Now? | Why |
|---|---|---|
| Human / VLM likeness grade | **yes** | side-by-side vs gens |
| Char LoRA dataset shortlist | later | curated face/body picks |
| IP-Adapter / InstantID | **not yet** | not on ComfyUI-Art whitelist |
| Plain img2img | usually **no** | locks pose/scene more than face identity |

IP-Adapter / InstantID not on ComfyUI-Art whitelist today (see agents/research/2026-10-03-character-consistency-local.md). Until then: prompt_lock + gallery grade; Char LoRA later.

## Best gens so far (act prefs board)

Exemplars on keepers shelf: `D:\\.000_AI\\.20_Matrix_Seeds\\keepers\\kira_act_prefs\\`  
Grades: `../matrices/kira_queen_act_prefs_board/GRADES.md` · Policy: [`../../RETENTION.md`](../../RETENTION.md)

## Sample gallery paths

- `D:\\.101_Persona_Metadata_Atlas\\.01_Active_Atlas_Profiles\\kira_queen\\media\\images\\sources\\19567987_004_c4d1.jpg`
- `D:\\.101_Persona_Metadata_Atlas\\.01_Active_Atlas_Profiles\\kira_queen\\media\\images\\sources\\19567987_008_d23e.jpg`
- `D:\\.101_Persona_Metadata_Atlas\\.01_Active_Atlas_Profiles\\kira_queen\\media\\images\\sources\\19567987_009_da0a.jpg`
- `D:\\.101_Persona_Metadata_Atlas\\.01_Active_Atlas_Profiles\\kira_queen\\media\\images\\sources\\19567987_015_0370.jpg`
- `D:\\.101_Persona_Metadata_Atlas\\.01_Active_Atlas_Profiles\\kira_queen\\media\\images\\sources\\19567987_020_478b.jpg`
- `D:\\.101_Persona_Metadata_Atlas\\.01_Active_Atlas_Profiles\\kira_queen\\media\\images\\sources\\19567987_021_0a13.jpg`
"""
    if execute:
        path.write_text(new, encoding="utf-8")
    _ = needle, repl, text


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--execute", action="store_true", help="Copy keepers and delete D-tier sessions")
    args = ap.parse_args()
    execute = args.execute

    print("=== Keeper copies ===")
    for line in copy_keepers(execute):
        print(line)

    doomed = sessions_to_delete()
    bytes_ = sum(dir_bytes(d) for d in doomed)
    keep_dirs = [
        d for d in LIVE_MATRIX.iterdir() if d.is_dir() and any(d.name.startswith(p) for p in KEEP_PREFIXES)
    ]
    keep_b = sum(dir_bytes(d) for d in keep_dirs)
    print("=== Delete plan ===")
    print(f"delete_sessions {len(doomed)}  MB {bytes_ / 1e6:.1f}")
    print(f"keep_sessions   {len(keep_dirs)}  MB {keep_b / 1e6:.1f}")
    # show family prefixes of doomed (top)
    from collections import Counter

    fams: Counter[str] = Counter()
    for d in doomed:
        fam = d.name
        for tok in ("_crp_v17", "_crp_v18", "_ultra_bsy", "_pony_v23"):
            if tok in fam:
                fam = fam.split(tok)[0]
                break
        fams[fam] += 1
    for fam, n in fams.most_common(20):
        print(f"  {n:3d}  {fam}")

    if not execute:
        print("DRY-RUN only. Re-run with --execute to apply.")
        return 0

    print("=== Executing deletes ===")
    for d in doomed:
        shutil.rmtree(d)
    update_maja_refs(True)
    update_kira_refs(True)
    (KEEPERS / "README.md").write_text(
        "# Keepers shelf\n\nExemplar PNGs only. Policy: "
        "`D:/.000_AI/.70_NSFW_Pipeline/manual_analysis/RETENTION.md`\n"
        "Re-queue boards from `manual_analysis/matrices/*/MATRIX.json` when needed.\n",
        encoding="utf-8",
    )
    print("done. keepers ->", KEEPERS)
    print("live matrix remaining:", len(list(LIVE_MATRIX.iterdir())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
