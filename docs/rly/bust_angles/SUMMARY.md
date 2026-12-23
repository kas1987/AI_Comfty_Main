# RLY Correlated Multi-Angle Bust Pass (`all_fours_side3q` + `standing_3q`)

- **Measured:** 2026-12-21/22 (`gonzaLomoKrea2_v50_fp8`, seed `104100`, `euler / simple / 12 steps / CFG 1.0`, `832x1216`, tools `0.0`, sanitized author `appearance_clause` + house bust sentence)
- **Runner:** `scripts/rly_bust_angles.py`
- **Media:** `D:\.121_Studio_Media\.01_StudioShoot\rly_bust_angles\`
- **Cohort:** `priority20` (**19 unique cards** = all 15 cross-team disagreement cards + 4 remaining anchor cards: `alessia`, `amelia`, `aspen`, `bea`, `bristol`, `carla`, `christine`, `esme`, `finlay`, `fiona`, `freya`, `irena`, `jada`, `marin`, `nairne`, `qingyi`, `sienna`, `taryn`, `yelena`)
- **Integrity:** `38/38` rendered (`19/19` `all_fours_side3q`, `19/19` `standing_3q`), **`38/38` valid PNGs** (`PIL.Image.verify()`).
- **Status:** **all `review_status: unreviewed`** pending morning human sign-off. Zero canon/profile/author-card mutations. Does not edit the `2026-12-21T2311` still-pass analysis.

> **2026-12-23 portrait-interim note:** The 19 existing `all_fours_side3q` PNGs on disk are portrait `832x1216`. ADR [`0042`](../../adr/0042-rly-bust-kernel-manifest-hardening-and-side-framing.md) updated `scripts/rly_bust_angles.py` so the next render targets landscape `expected_size=(1216, 832)` for `all_fours_side3q`; `standing_3q` stays `832x1216`. The new runner skips those 19 portrait stills until a Phase 2 landscape re-render. Treat the portrait `all_fours_side3q` series as interim evidence, separate from the landscape ADR 0042 lane.

## 3-Angle Gravity Correlation Matrix

Combined with Round 1/2 `lean:front`, every card in this cohort now has a **3-point gravity series** on the same host and seed:

| Angle | Gravity Load | Primary Visual Signal |
|---|---|---|
| `standing_3q` | `~0°` upright neutral | Unloaded baseline: ribcage/band proportion, upper-pole slope, waist, IMF crease |
| `lean:front` *(Round 1/2)* | `~45°` forward | Front symmetry, lower-curve fullness, identity hold |
| `all_fours_side3q` | `~90°` perpendicular to chest wall | Maximum gravity authority: downward teardrop elongation, lower-pole drape, ribcage separation |

## Eye-Verified Spot-Checks (`8/8` stills: `aspen`, `christine`, `qingyi`, `jada`)

- **Cross-view identity:** held cleanly across `standing_3q` and `all_fours_side3q` on all 4 checked cards (`aspen` blonde/green/freckles, `christine` blonde/brown eyes, `qingyi` black hair/East Asian features, `jada` black hair/freckles/dark eyes).
- **Physical gravity response:** upright `standing_3q` shows clean neutral slope + IMF; horizontal `all_fours_side3q` pulls natural downward hang with zero high-round frozen chest.
- **Minor prompt notes for any future `all78` / CBA-grade pass:**
  - Near-arm placement can slightly graze the lateral breast edge on `all_fours_side3q`; for pure Atlas CBA lateral silhouettes, shift to a strict side camera with arms tucked straight beneath shoulders.
  - Occasional faint bikini tan lines appeared on `standing_3q` / `all_fours_side3q`.
  - Phone/softness note: `832x1216` + `"soft window light"` is intentionally lower-resolution/diffuse than `1024x1536` crisp-daylight keeper passes.

## Expand to Full Roster Later

```text
python scripts/rly_bust_angles.py render --angle both --cohort all78
```

Resumable: automatically skips the 19 cards already rendered here.
