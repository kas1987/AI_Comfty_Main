# RLY bust Round 2 — Identity Recovery & Side-Pole Sweep Summary

- **Measured:** 2026-12-21/22 (overnight GPU run on warm ComfyUI-Art `:8188`, `gonzaLomoKrea2_v50_fp8`, seed `104100`, `euler / simple / 12 steps / CFG 1`, `832x1216`, tools `0.0`)
- **Runner:** `scripts/rly_bust_round2.py`
- **Media:** `D:\.121_Studio_Media\.01_StudioShoot\rly_bust_round2\`
- **Status:** `71/71` rendered (`41/41` identity recovery, `30/30` side-pole sweep); **all `review_status: unreviewed`** pending morning human sign-off.
- **Boundary:** Round 1 (`docs/rly/bust_baseline/`) kept immutable. Zero author-card, profile, or Atlas-math mutations (ADR 0004).

## 1. Identity Recovery (`41/41` rendered — ADR 0034 test)

Hypothesis: restoring the **sanitized author-card `appearance_clause`** (hair, eyes, skin, ethnicity/marks — bust/body terms stripped) while keeping the exact same seed, host, pose, and house bust sentence recovers the 41 Round 1 `no` (22) + `partial` (19) cards.

### Eye-verified hotspot spot-check (hardest Round 1 drift buckets)

| Slug | Round 1 Drift Class | Round 1 | Round 2 Spot-Check |
|---|---|---|---|
| `amara` | dark skin / black hair | `no` (light skin, brown hair) | **Recovered** — dark skin, black hair, brown eyes, natural heavy hang, visible IMF |
| `nevaeh` | dark skin / black hair | `no` (0% R1 dark-skin hold rate) | **Recovered** — dark skin, black wavy hair, dark brown eyes, natural heavy hang |
| `xara` | red hair / green eyes | `no` (0% R1 red-hair hold rate) | **Recovered** — copper-red hair, green eyes, natural heavy hang |
| `soleil` | blonde / green eyes | `no` (14% R1 green-eye hold rate) | **Recovered** — blonde hair, green eyes, natural heavy hang |
| `melanie` | blonde / green eyes | `no` | **Recovered** — blonde hair, green eyes, natural heavy hang |

**Remaining unverified in morning queue:** full 41-card human eye pass (especially the **3 of 4 roster trigger-only cards** `chelsea`, `cora`, `raegan` marked `is_trigger_only: true` with no fabricated descriptors). `steph` is the fourth trigger-only card on the 78-card adult roster and is **not** in this drifted 41.

## 2. Lean-Side Anchor Sweep (`30/30` rendered — ADR 0035 test)

Five recipes (`house`, `c_plain`, `c_hang`, `d_plain`, `d_hang`) × six diverse `identity: yes` anchors (`aspen`, `alessia`, `amelia`, `esme`, `fiona`, `sienna`).

### Eye-verified findings (`aspen` side-by-side comparison)

1. **Cup-wording differentiation works cleanly on the same seed (`104100`):**
   - `c_hang` produces a visibly **smaller, proportionate full-C** volume — viable recipe for the holistic review's `slightly_smaller` cohort (27 cards).
   - `d_plain` sits slightly tighter/higher than `d_hang`.
   - `d_hang` and `house` both deliver fuller lower-curve weight and a clearer IMF crease with **no waist/ribcage inflation**.
2. **Real prompt defect caught by dual-view testing:** `"Side profile leaning forward"` caused Krea-2 to invert Aspen's torso into a **backward lean/arch**, partially lifting tissue instead of showing forward gravity drape. Next pass should explicitly anchor limb/torso direction (e.g., `"bent forward at the waist, chest facing slightly downward, hands braced forward on the bed"`).

## 3. Next Morning Actions

1. Human eye-score all 41 `identity_recovery` pairs (`rly_bust_baseline/` vs `rly_bust_round2/identity_recovery/`).
2. Human inspect all 6 anchors × 5 recipes in `rly_bust_round2/side_pole_sweep/` and lock the corrected forward-lean `lean:side` prompt phrase.
3. Run `python scripts/rly_atlas_bust_refs.py stage` and compare selected keepers against declared natural `32/34/36 x C/D` Atlas starter plates (`Bench/RLY/RLY_Bust_Ref_Compare.json`) — visual only.
4. Decide whether to promote ADRs `0034` and `0035` from `Proposed` to `Accepted`.
