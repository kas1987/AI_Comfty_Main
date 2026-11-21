# Body-shape averages vs Aurora / Natural Hang rarity

**Date:** 2026-10-05  
**Mission:** E (`D:\.000_AI\.75_Manual_Analysis\characters/MISSIONS.md`)  
**Atlas warehouse:** `D:\.000_AI\.75_Manual_Analysis\matrices/body_calib/ATLAS_AURORA_ROLLUP.md`

## Question

How rare is our preferred Character band (Q1 · Elite Natural WHR · Soft Size `large` · Natural Hang) relative to (1) U.S. population anthropometry and (2) our own Atlas library — and which contrast body types should we build next?

## Findings (primary sources)

### 1. Population WHR is far above Aurora “Elite Natural”

NHANES 2015–2018 women 19+ (N=2501): mean waist–hip ratio **0.89**; ages 19–30 mean **0.86** (P5≈0.74, P25≈0.80, P50≈0.85).  
Source: National Academies / DRI Energy appendix L, Table L-4 — [NCBI Bookshelf NBK591032](https://www.ncbi.nlm.nih.gov/books/NBK591032/), [NAP chapter](https://www.nationalacademies.org/read/26818/chapter/23).

WHO commonly cites female WHR **≥0.85** as the abdominal-obesity / elevated metabolic-risk band (population cutoffs vary by ethnicity).  
Source: WHO waist circumference & WHR report summaries; clinical topic reviews citing WHO ≥0.85 women.

**Aurora Elite Natural = WHR 0.65–0.73.** That sits at or below the *low* end of U.S. young-adult distributions (NHANES 19–30 P5≈0.74). It is a fashion / fitness / curated-media silhouette, not a population mean.

| Band | WHR | Role |
|---|---|---|
| Aurora Elite Natural | 0.65–0.73 | Our Character default |
| Aurora Standard Natural | 0.74–0.79 | Still lean vs U.S. mean |
| Aurora Athletic | ≥0.80 | Closer to NHANES central mass |
| WHO risk (women, common cite) | ≥0.85 | Public-health cutoff |
| NHANES women 19+ mean | ~0.89 | Population center |

### 2. Soft Size / cup — weak SoT, but center is not DD+

- Self-report genetics cohort (n≈16k European-ancestry women): mean self-reported cup **just under C** (coded mean 4.99 on AAA…DDD scale); mean band ~36.2 in.  
  Source: Eriksson et al., BMC Med Genet 2012 — [PMC / BMC](https://bmcmedgenet.biomedcentral.com/articles/10.1186/1471-2350-13-53).
- U.S. census-balanced aesthetics survey: women’s *reported* mean cup ≈ **C**; preferences often B–C (not a sizing census).  
  Source: Aesthetic Plast Surg “Ideal Female Breast” U.S. census study (secondary writeups; treat as preference, not NHANES).
- Retailer claims (e.g. “34DD average”) are **not** CDC anthropometry — do not use as warehouse SoT.

**Soft Size Ladder map for research:** population center ≈ Soft Size `medium` (C-ish). Our Natural Hang default Soft Size `large` (D/DD natural) is already above that center; `very_large` is specialist.

### 3. Hang / ptosis — clinical language we can grade against

Regnault ptosis (nipple vs inframammary fold):

| Grade | Clinical | Natural Hang grade analogue |
|---|---|---|
| Pseudoptosis / glandular | Nipple at/above IMF; lower pole hangs | Mild upright hang / soft lower pole |
| I mild | Nipple at IMF | Mild–moderate upright |
| II moderate | Nipple below IMF, not lowest point | Moderate lean hang (our keeper target) |
| III severe | Nipple at lowest contour | Deep / “a little much” reject zone |

Source: Regnault 1976; StatPearls Breast Ptosis (NCBI Bookshelf NBK567792).

Hang remains **pose-owned** in our pipeline; Regnault is a *grade vocabulary*, not a POS token list.

### 4. Atlas (our library) already skews — but not the same way as Characters

From warehouse (2535 with BWH):

| Slice | Count | vs Characters |
|---|---|---|
| Q3 slim_natural | 1595 | Majority of Atlas — underused as a type |
| Q1 bust_dominant | 196 | Rare in Atlas; over-represented in Characters |
| Elite Natural WHR | 1336 | Common *in Atlas* (curated library) |
| Q1 · elite · soft large | 53 | Natural Hang tight core |

Atlas ≠ NHANES. Atlas is already leaner/curvier-performer than the U.S. mean. Characters then take the *rare corner of Atlas* (Q1 + large + elite).

## Map onto Aurora + Soft Size + hang

| Intent | Aurora Q | WHR tier | Soft Size | Hang |
|---|---|---|---|---|
| **Natural Hang (current)** | Q1 (opt Q2) | elite_natural | large | lean proof · Regnault ~I–II |
| Slim natural contrast | Q3 | elite or standard | medium | none / unweighted natural |
| Hip-dominant contrast | Q4 | elite or standard | large | mild only (hips own the frame) |
| Athletic / “real mean” contrast | Q2 or Q3 | athletic (≥0.80) | medium–large | mild |
| Population-adjacent (optional later) | Q3/Q4 | athletic / near 0.85 | medium | mild |

## Proposed contrast types (build after this note — separate missions)

1. **`slim_natural_medium`** — Q3 · soft `medium` · no pendulous weights · upright OK as truth. Stress-tests Soft Size ladder vs hang recipe.
2. **`hip_dominant_curvy`** — Q4 · soft `large` · silhouette POS pear/hip tags · hang not the claim.
3. **`athletic_balanced`** — WHR athletic · Q2 or Q3 · soft `medium`/`large` · closer to NHANES central mass without leaving Aurora schema.

Do **not** claim population coverage until at least one contrast type has a Triad board graded the same way as Natural Hang.

## Confidence implication

Natural Hang Triad confidence stays **high for that recipe**. Comparative confidence that we “understand female body diversity in Aurora space” stays **low** until contrast types exist. External averages explain *why* our Characters feel rare: Elite WHR is sub-P5 vs U.S. young women; Soft Size large sits above mean cup; Q1 is rare even inside Atlas.

## Reproduce

```text
python scripts/atlas_aurora_warehouse.py --write
# Excel path:
python scripts/atlas_aurora_export.py
```

Review guide: `D:\.000_AI\.75_Manual_Analysis\matrices/body_calib/EXCEL_REVIEW.md`
