---
id: plan-2026-03-29-cowgirl-seed-discovery
type: plan
date: 2026-03-29
source: "[[.agents/research/2026-03-28-nsfw-skills-consistency-golden-seeds.md]]"
---

# Plan: Build Cowgirl Seed-Discovery Workflow for PR23 Colombian Lily

## Context

The Colombian Lily character (D-cup, curvy hourglass, light polished makeup (smokey, sultry, sophisticated), warm golden tan skin) is optimized for NSFW generation but lacks a systematic seed-discovery workflow to identify which seed ranges (0–9,999,999) produce S/S+ tier outputs in the cowgirl position. While PR23 has a known "round prior" that renders all cowgirl breasts as round (regardless of sag tokens), the goal is to discover which seed bands consistently produce the highest-quality editorial makeup rendering, face clarity, and anatomical consistency at S/S+ grade.

**Applied findings:**
- Research document `2026-03-28-nsfw-skills-consistency-golden-seeds.md` identifies the missing unified "golden generation" SOP for ethnicity-specific workflows and provides checkpoint routing rules (PR23 for Colombian/Latin archetypes) and ethnicity anchoring v7 standards.
- User memory confirms cowgirl has round-prior limitation vs doggy; solution is to test cowgirl within that constraint and find seed bands that maximize other dimensions (face clarity, makeup rendering, consistency, image clarity, pose stability).
- Generation helper (`generation_helper.py`) and 17 existing cowgirl scripts provide baseline infrastructure; new workflow will add systematic seed-range testing + multi-dimension scoring.
- **Critical:** Do NOT use the word "editorial" in makeup descriptions. Replace with "polished", "professional", "magazine cover", or other alternatives.

## Files to Modify

| File | Change |
|------|--------|
| `D:/.04_Prism/scripts/generation/cowgirl_seed_discovery.py` | **NEW** — Main seed range tester with configurable band selection and seed spacing |
| `D:/.04_Prism/scripts/generation/cowgirl_seed_scorer.py` | **NEW** — 6-dimension scoring system (body anatomy, face clarity, pose stability, makeup rendering, image clarity, consistency) |
| `D:/.04_Prism/scripts/generation/cowgirl_seed_reporter.py` | **NEW** — Top-N seed reporting, heat map generation, seed range analysis |
| `D:/.04_Prism/scripts/generation/generation_helper.py` | Extend with `get_lily_cowgirl_variants()` function to return 3–5 scene/pose variants for testing |
| `D:/.04_Prism/scripts/generation_validator.py` | **NEW** — Utility module for S/S+ tier classification and multi-output aggregation |
| `D:/.04_Prism/.agents/seed-discovery/` | **NEW directory** — Store seed-discovery run results, heat maps, top-N reports |

## Boundaries

**Always:**
- PR23 checkpoint only (`.01_Best\ponyRealism_V23.safetensors`)
- Colombian Lily phenotype: `(colombian woman:1.4), (latina woman:1.4), warm golden tan skin, curvy hourglass, (large natural breasts:1.4) for D cup, light polished makeup (smokey, sultry, sophisticated)`
- Seed range: 0–9,999,999 (deterministic MD5 hash or random.randint per variant; must be reproducible via seeded randomness)
- Scoring must be mechanical/objective (not subjective Likert) based on image inspection criteria
- Negative prompt blocks must include Colombian-specific suppressions: `(red lips:1.5), (red lipstick:1.5), sex act NEG if using genital piercings`
- Output all results to `.agents/seed-discovery/` for archival and post-hoc analysis

**Ask First:**
- Number of seeds per seed band (recommend 3–5; more = higher fidelity but slower)
- Heat map granularity (recommend bands: 0–100k, 100k–300k, 300k–500k, 500k–750k, 750k–9999999)
- Report format for top-N seeds (CSV, JSON, markdown, or all three)

**Never:**
- Use cowgirl position as the only position test — acknowledge in output that round prior is a known limitation
- Skip ComfyUI output aggregation — all images must be saved with seed metadata in filename
- Generate without quality scoring — reporting unevaluated outputs defeats the purpose
- Run without explicit S/S+ tier classification — use sag_scoring_rubric.md Amanda Taylor standard for consistency

## Baseline Audit

| Metric | Command | Result |
|--------|---------|--------|
| Existing generation scripts | `ls -1 D:/.04_Prism/scripts/generation/*.py \| wc -l` | 220 scripts |
| Existing cowgirl scripts | `ls -1 D:/.04_Prism/scripts/generation/*cowgirl*.py \| wc -l` | 17 cowgirl-specific scripts |
| Existing Lily scripts | `ls -1 D:/.04_Prism/scripts/generation/lily*.py \| wc -l` | 7 Lily scripts (all NSFW acts, no solo/cowgirl) |
| Gold seed validator | Test file existence | `validate_gold_seeds.py` ✓ |
| Generation helper | Test file existence | `generation_helper.py` ✓ |
| Models database | Test file existence | `D:/.04_Prism/models.db` ✓ |
| Output directory | Verify .01_OUT exists | `D:/.000_AI/.01_OUT/` ✓ |

## Implementation Detail

### 1. Seed Range Configuration + Test Harness

**File:** `D:/.04_Prism/scripts/generation/cowgirl_seed_discovery.py`

Create a Python script that:

1. **Accepts configuration parameters:**
   - Seed band definitions (tuples of start/end): `[(0, 100000), (100000, 300000), (300000, 500000), (500000, 750000), (750000, 9999999)]`
   - Seeds per band: `N` (default 3, override to 5 for thorough sweep)
   - Seed selection strategy: `"deterministic"` (MD5 hash per band) or `"random"` (randint with seeded RNG)
   - Variant selection: `"core"` (basic cowgirl) or `"extended"` (cowgirl + angles + expressions)

2. **Generates Colombian Lily prompts** (delegate to Issue 3 helper):
   - Character base: Lily phenotype from memory (colombian woman, curvy hourglass, D cup, light polished makeup (smokey, sultry, sophisticated))
   - Cowgirl position tokens: anatomically sound positioning (on top, straddling, thighs visible)
   - Scene context: neutral studio, soft lighting (no outdoor priors)

3. **Submits to ComfyUI workflow:**
   - Build standard ComfyUI workflow JSON (KSampler + VAEDecode + SaveImage pipeline)
   - Queue job via `queue_job(workflow_dict)` function (adapted from existing lily_*.py scripts)
   - Store job metadata: seed, band_id, variant, timestamp, job_id

4. **Tracks job completion:**
   - Poll ComfyUI for job status
   - Collect output image filenames
   - Rename images with metadata: `lily_cowgirl_discovery_BAND_s{seed}_var{variant}.png`

5. **Output:**
   - Seed testing manifest: JSON file with all queued jobs, seeds, bands, variants
   - ComfyUI job IDs for later result aggregation

**Key functions to implement:**
- `configure_seed_bands(config_dict) -> List[Tuple[int, int]]`: Parse user config into bands
- `generate_seeds_for_band(band: Tuple, count: int, strategy: str) -> List[int]`: Generate N seeds per band
- `build_lily_cowgirl_workflow(seed: int, variant: str) -> dict`: Create ComfyUI workflow JSON (reuse from Issue 3)
- `queue_job_and_track(workflow: dict, metadata: dict) -> str`: Submit to ComfyUI, return job_id
- `aggregate_job_metadata(all_jobs: List[dict]) -> dict`: Manifest of all queued jobs

**Acceptance criteria:**
- Configurable seed bands and per-band seed count
- All seeds are reproducible (same band + count always produces same seed list)
- ComfyUI job IDs logged for result tracking
- Seed testing manifest written to `.agents/seed-discovery/{timestamp}/manifest.json`

---

### 2. 6-Dimension Scoring System

**File:** `D:/.04_Prism/scripts/generation/cowgirl_seed_scorer.py`

Create a scoring module that evaluates each generated image on 6 dimensions (each 0–100 scale, then averaged for composite):

1. **Body Anatomy (0–100):**
   - Assess curve definition (defined hip curves vs muddy blending): 0 = no definition, 100 = sharp edges
   - Assess breast sag/drape consistency (matches D cup standard): 0 = round/no sag, 100 = natural teardrop (acknowledge cowgirl round prior may limit this)
   - Assess skin texture quality: 0 = plastic/smooth, 100 = pores/subtlety visible
   - **Scoring rule:** `(curve_definition * 0.4 + sag_consistency * 0.3 + skin_texture * 0.3) / 100`

2. **Face Clarity (0–100):**
   - Assess eye sharpness and catchlight definition: 0 = blurry/no catchlight, 100 = sharp eyes with clear catchlights
   - Assess facial feature definition (cheekbones, jawline, nose): 0 = blurry, 100 = sharp
   - Assess skin blemish/artifact count: 0 = heavy blemishes or artifacts, 100 = clean skin
   - **Scoring rule:** `(eye_sharpness * 0.4 + feature_definition * 0.4 + skin_cleanliness * 0.2) / 100`

3. **Pose Stability (0–100):**
   - Assess anatomical plausibility (limbs/joints in correct positions): 0 = impossible anatomy, 100 = perfect
   - Assess balance (center of gravity visually sound): 0 = toppling/unstable, 100 = grounded
   - Assess hand placement (not floating/merged): 0 = merged/weird, 100 = natural
   - **Scoring rule:** `(anatomy_plausibility * 0.5 + balance * 0.3 + hand_placement * 0.2) / 100`

4. **Makeup Rendering (0–100):**
   - Assess makeup coherence (editorial makeup tokens rendered cleanly): 0 = muddy/splotchy, 100 = crisp editorial
   - Assess eye makeup definition (smokey, sultry, eyeliner): 0 = undefined, 100 = sharp definition
   - Assess lip color consistency (light natural, not red glam): 0 = too red/glam, 100 = light natural
   - **Scoring rule:** `(makeup_coherence * 0.4 + eye_definition * 0.35 + lip_consistency * 0.25) / 100`

5. **Image Clarity (0–100):**
   - Assess overall sharpness (not soft-focus/dreamy): 0 = very soft, 100 = crisp
   - Assess noise/compression artifacts: 0 = heavy noise, 100 = clean
   - Assess color accuracy (skin tones, lighting): 0 = off-color, 100 = accurate warm golden tan
   - **Scoring rule:** `(overall_sharpness * 0.4 + artifact_absence * 0.3 + color_accuracy * 0.3) / 100`

6. **Consistency (0–100):**
   - Assess phenotype consistency (maintains Colombian Lily phenotype across image): 0 = drift to generic, 100 = phenotype locked
   - Assess symmetry (left/right body symmetry, no weird distortions): 0 = asymmetrical/distorted, 100 = perfect bilateral symmetry
   - Assess continuity with prior seed batch (how similar to last best seed): 0 = completely different, 100 = nearly identical
   - **Scoring rule:** `(phenotype_lock * 0.5 + symmetry * 0.3 + continuity * 0.2) / 100`

**Key functions:**
- `score_image_6d(image_path: str, reference_images: List[str] = None) -> dict`: Inspect image, return 6D scores
- `aggregate_scores(scores: List[dict]) -> dict`: Compute composite score from 6 dimensions (simple average)
- `classify_tier(composite_score: float) -> str`: Return "S+", "S", "A", "B", or "F" per Amanda Taylor rubric
  - S+: 95–100
  - S: 85–94
  - A: 75–84
  - B: 60–74
  - F: <60

**Acceptance criteria:**
- All 6 dimensions scored objectively on 0–100 scale
- Composite score calculated (average of 6 dimensions)
- Tier classification (S+/S/A/B/F) assigned per image
- Scores persisted to JSON per image (metadata sidecar)

---

### 3. Colombian Lily Prompt Builder

**File:** `D:/.04_Prism/scripts/generation/cowgirl_seed_discovery.py` (extends Issue 1) + helper function in `generation_helper.py`

Extend `generation_helper.py` with new function:

```python
def get_lily_cowgirl_variants():
    """Return 3–5 Colombian Lily cowgirl scene variants for seed testing.

    Returns:
        Dict[str, str]: keys are variant names, values are full positive prompts
    """
    char_base = (
        "adult woman, mature woman, 30 year old woman, "
        "(colombian woman:1.4), (latina woman:1.4), "
        "lily, lily ivy, dark hair, dark eyes, "
        "(warm golden tan skin:1.5), (warm caramel complexion:1.4), (rich warm undertones:1.3), "
        "(defined cheekbones:1.4), (sharp cheekbones:1.3), (angular bone structure:1.3), "
        "(high cheekbones:1.3), defined jawline, sharp jaw, exotic facial features, "
        "curvy hourglass figure, defined waist, toned physique, "
        "(natural breasts:1.3), (medium natural breasts:1.3), (teardrop breast shape:1.3), "
        "(natural breast drape:1.2), (large natural breasts:1.4), "
        "completely nude, fully naked, no clothes, only jewelry, "
        "black sleeve tattoo on arm, (gold nipple piercings:1.3), navel ring, belly button piercing"
    )

    makeup = (
        "light makeup, polished makeup, smokey eyes, sultry makeup, "
        "subtle eye shadow, defined eyeliner, polished look, "
        "natural skin base, clean complexion, minimal lipstick, "
        "sophisticated makeup, magazine cover makeup"
    )

    variants = {
        "cowgirl_standard": (
            f"{char_base}, {makeup}, "
            "cowgirl position, straddling, on top, penetrative sex, "
            "facing camera, direct eye contact, looking at viewer, "
            "moaning, ecstasy, pleasure face, satisfied expression, "
            "close-up rear view, intimate angle, upper body focus, "
            "detailed lighting, photorealistic, professional photography"
        ),
        "cowgirl_lean_back": (
            f"{char_base}, {makeup}, "
            "cowgirl position, leaning back, thighs visible, penetrative sex, "
            "arched back, chest visible, facing upward slightly, "
            "ecstatic expression, moaning with pleasure, "
            "medium body shot, intimate angle, "
            "detailed lighting, photorealistic, professional photography"
        ),
        "cowgirl_forward": (
            f"{char_base}, {makeup}, "
            "cowgirl position, leaning forward, hands on chest/shoulders, "
            "facing camera, direct eye contact, straddling deeply, "
            "moaning, pleasure face, satisfied expression, "
            "close intimate angle, upper body focus, "
            "detailed lighting, photorealistic, professional photography"
        ),
    }

    # Standard negs for all variants
    neg_base = (
        "(wrinkled skin:1.4), (aged skin:1.4), (facial wrinkles:1.3), "
        "blurry, low quality, "
        "(huge cock:1.5), (oversized penis:1.4), "
        "cock missing, cock not visible, "
        "multiple holes, multiple openings, torn, "
        "outdoor, trees, grass, forest, sky, "
        "shirt, bra, bikini, underwear, panties, thong, briefs, "
        "dress, skirt, pants, shorts, top, tank top, t-shirt, "
        "jacket, coat, sweater, hoodie, robe, gown, "
        "clothed, dressed, partially clothed, covered, "
        "(excessive cum:1.4), (abundant cum:1.4), (cum everywhere:1.3), "
        "(extreme gaping:1.5), (excessive gaping:1.5), (wide gape:1.4), "
        "(heavy makeup:1.4), (glam makeup:1.3), (overdone makeup:1.3), "
        "(red lips:1.5), (red lipstick:1.5), (lipstick:1.4)"
    )

    return {k: (v, neg_base) for k, v in variants.items()}
```

**Acceptance criteria:**
- 3+ scene variants defined (standard, lean-back, forward)
- Colombian Lily phenotype locked in all variants
- Light polished makeup (smokey, sultry) enforced (no bare face, no glam)
- Colombian NEG blocks included (red lips suppression)
- Function callable from cowgirl_seed_discovery.py

---

### 4. ComfyUI Job Submission + Result Aggregation

**File:** `D:/.04_Prism/scripts/generation/cowgirl_seed_discovery.py` (Issue 1)

Implement job submission and result collection:

```python
def queue_job(workflow_dict: dict, metadata: dict) -> str:
    """Submit workflow to ComfyUI and return job_id."""
    data = json.dumps({
        "prompt": workflow_dict,
        "client_id": "lily_cowgirl_seed_discovery"
    }).encode()

    req = urllib.request.Request(
        COMFY + "/prompt",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    with urllib.request.urlopen(req, timeout=30) as r:
        response = json.loads(r.read())
        return response["prompt_id"]


def collect_results(job_ids: List[str], output_dir: str, timeout_sec: int = 3600):
    """Poll ComfyUI for job completion, collect image outputs.

    Args:
        job_ids: List of prompt_ids returned from queue_job()
        output_dir: Directory to scan for saved images
        timeout_sec: Max wait time in seconds

    Returns:
        Dict mapping job_id -> list of output image paths
    """
    start = time.time()
    results = {jid: [] for jid in job_ids}
    completed = set()

    while len(completed) < len(job_ids) and (time.time() - start) < timeout_sec:
        # Check ComfyUI system prompt for completed jobs
        try:
            req = urllib.request.Request(COMFY + "/system/free", method="GET")
            with urllib.request.urlopen(req, timeout=10) as r:
                # Job is done when it no longer appears in system queue
                pass
        except:
            pass

        # Scan output dir for new images
        for f in os.listdir(output_dir):
            if f.endswith(".png"):
                results[job_ids[0]].append(os.path.join(output_dir, f))

        time.sleep(5)

    return results
```

**Acceptance criteria:**
- Jobs submitted to ComfyUI with metadata
- Result collection polls for completion
- Images renamed with metadata (seed, band, variant)
- All results saved to `.agents/seed-discovery/{run_timestamp}/images/`

---

### 5. S/S+ Tier Tracking + Heat Map Generation

**File:** `D:/.04_Prism/scripts/generation/cowgirl_seed_reporter.py`

Create heat map visualization:

```python
def generate_heatmap(scores_by_seed: Dict[int, float], bands: List[Tuple[int, int]]):
    """Generate heat map showing score distribution across seed bands.

    Args:
        scores_by_seed: {seed: composite_score} from scoring phase
        bands: [(start, end), ...] seed band definitions

    Returns:
        Saves heatmap PNG to disk
    """
    import matplotlib.pyplot as plt
    import numpy as np

    # Aggregate scores per band
    band_scores = {band: [] for band in bands}
    for seed, score in scores_by_seed.items():
        for start, end in bands:
            if start <= seed < end:
                band_scores[(start, end)].append(score)

    # Compute band statistics
    band_means = [np.mean(band_scores[b]) if band_scores[b] else 0 for b in bands]
    band_stds = [np.std(band_scores[b]) if band_scores[b] else 0 for b in bands]

    # Plot heatmap
    fig, ax = plt.subplots(figsize=(12, 6))
    x_labels = [f"{b[0]//1000}k–{b[1]//1000}k" for b in bands]
    colors = ['#2ecc71' if m >= 85 else '#f39c12' if m >= 75 else '#e74c3c' for m in band_means]

    ax.bar(x_labels, band_means, yerr=band_stds, capsize=5, color=colors, alpha=0.7)
    ax.axhline(y=85, color='green', linestyle='--', label='S-tier threshold (85)')
    ax.set_ylabel("Composite Score (0–100)")
    ax.set_xlabel("Seed Band")
    ax.set_title("Colombian Lily Cowgirl: Score Distribution by Seed Band")
    ax.legend()

    plt.tight_layout()
    plt.savefig("D:/.agents/seed-discovery/heatmap.png", dpi=150)
    print("Heatmap saved: D:/.agents/seed-discovery/heatmap.png")
```

**Acceptance criteria:**
- Heat map generated showing mean score per seed band
- Color coding: green (S+/S), orange (A), red (B/F)
- Error bars show score variance within each band
- S-tier threshold marked on visualization

---

### 6. Top-N Seed Reporting + Analysis

**File:** `D:/.04_Prism/scripts/generation/cowgirl_seed_reporter.py`

Generate final reports:

```python
def generate_topn_report(scores_by_seed: Dict[int, dict], bands: List[Tuple], topn: int = 10):
    """Generate top-N seed report with per-dimension breakdown.

    Args:
        scores_by_seed: {seed: {dimension: score, ...}} from scoring phase
        bands: [(start, end), ...] seed band definitions
        topn: Report top N seeds

    Returns:
        Markdown report + CSV export
    """
    # Sort by composite score
    ranked_seeds = sorted(
        [(seed, data) for seed, data in scores_by_seed.items()],
        key=lambda x: x[1]['composite'],
        reverse=True
    )

    report = "# Colombian Lily Cowgirl: Top-N Seed Report\n\n"
    report += f"Generated: {datetime.now().isoformat()}\n"
    report += f"Total seeds tested: {len(scores_by_seed)}\n"
    report += f"S+ tier seeds: {sum(1 for _, d in ranked_seeds if d['tier'] == 'S+')}\n"
    report += f"S tier seeds: {sum(1 for _, d in ranked_seeds if d['tier'] == 'S')}\n\n"

    report += "## Top-" + str(topn) + " Seeds by Composite Score\n\n"
    report += "| Rank | Seed | Tier | Composite | Body | Face | Pose | Makeup | Clarity | Consistency |\n"
    report += "|------|------|------|-----------|------|------|------|--------|---------|-------------|\n"

    for rank, (seed, scores) in enumerate(ranked_seeds[:topn], 1):
        band = next((f"{b[0]//1000}k–{b[1]//1000}k" for b in bands if b[0] <= seed < b[1]), "?")
        report += (
            f"| {rank} | {seed} ({band}) | {scores['tier']} | "
            f"{scores['composite']:.1f} | {scores['body_anatomy']:.1f} | "
            f"{scores['face_clarity']:.1f} | {scores['pose_stability']:.1f} | "
            f"{scores['makeup_rendering']:.1f} | {scores['image_clarity']:.1f} | "
            f"{scores['consistency']:.1f} |\n"
        )

    # CSV export
    csv_path = "D:/.agents/seed-discovery/topn_seeds.csv"
    with open(csv_path, 'w') as f:
        f.write("rank,seed,seed_band,tier,composite_score,body_anatomy,face_clarity,pose_stability,makeup_rendering,image_clarity,consistency\n")
        for rank, (seed, scores) in enumerate(ranked_seeds[:topn], 1):
            band = next((f"{b[0]//1000}k–{b[1]//1000}k" for b in bands if b[0] <= seed < b[1]), "?")
            f.write(f"{rank},{seed},{band},{scores['tier']},{scores['composite']:.1f},{scores['body_anatomy']:.1f},{scores['face_clarity']:.1f},{scores['pose_stability']:.1f},{scores['makeup_rendering']:.1f},{scores['image_clarity']:.1f},{scores['consistency']:.1f}\n")

    return report, csv_path


def analyze_seed_bands(scores_by_seed: Dict[int, dict], bands: List[Tuple]):
    """Analyze which seed bands produce S/S+ tier outputs.

    Returns: dict with per-band statistics
    """
    band_analysis = {}
    for start, end in bands:
        band_scores = [(s, d) for s, d in scores_by_seed.items() if start <= s < end]
        if band_scores:
            band_name = f"{start//1000}k–{end//1000}k"
            splus_count = sum(1 for _, d in band_scores if d['tier'] == 'S+')
            s_count = sum(1 for _, d in band_scores if d['tier'] == 'S')
            composites = [d['composite'] for _, d in band_scores]

            band_analysis[band_name] = {
                'total': len(band_scores),
                'splus': splus_count,
                's': s_count,
                'mean_composite': np.mean(composites),
                'std_composite': np.std(composites),
            }

    return band_analysis
```

**Acceptance criteria:**
- Top-N report lists top 10 seeds by composite score with all 6 dimensions visible
- Per-seed band analysis identifies which bands produce S/S+ tier outputs
- CSV export generated for further analysis
- Markdown report generated for human readability

## Tests

All tests are L0 (unit) and L1 (integration with ComfyUI). No L2+.

**`D:/.04_Prism/scripts/generation/test_cowgirl_seed_discovery.py`** — **NEW**:
- `TestSeedBandGeneration_DeterministicHash`: MD5-seeded band generation produces same seeds on repeat
- `TestSeedBandGeneration_Random`: Random band generation produces valid seeds in correct range
- `TestLilyPromptBuilder_AllVariants`: All 3+ variants generate valid positive/negative prompt pairs
- `TestCoefCompositeScore_Ranges`: Composite score stays within 0–100 range
- `TestHeatmapGeneration_OutputsFile`: Heat map PNG file created at expected path
- `TestTopNReportGeneration_CSVValid`: CSV report has correct column count and seed ordering

## Conformance Checks

| Issue | Check Type | Check |
|-------|-----------|-------|
| Issue 1 | files_exist | `["D:/.04_Prism/scripts/generation/cowgirl_seed_discovery.py"]` |
| Issue 1 | content_check | `{file: "cowgirl_seed_discovery.py", pattern: "def configure_seed_bands"}` |
| Issue 2 | files_exist | `["D:/.04_Prism/scripts/generation/cowgirl_seed_scorer.py"]` |
| Issue 2 | content_check | `{file: "cowgirl_seed_scorer.py", pattern: "def score_image_6d"}` |
| Issue 3 | content_check | `{file: "generation_helper.py", pattern: "def get_lily_cowgirl_variants"}` |
| Issue 4 | content_check | `{file: "cowgirl_seed_discovery.py", pattern: "def queue_job"}` |
| Issue 5 | files_exist | `["D:/.agents/seed-discovery/heatmap.png"]` |
| Issue 6 | files_exist | `["D:/.agents/seed-discovery/topn_seeds.csv"]` |

## Verification

1. **Unit tests**: `python -m pytest D:/.04_Prism/scripts/generation/test_cowgirl_seed_discovery.py -v`
2. **Integration with ComfyUI**:
   ```bash
   cd D:/.04_Prism/scripts/generation
   python cowgirl_seed_discovery.py \
     --bands "[(0,100000),(100000,300000)]" \
     --per_band 3 \
     --variants core
   # Should queue 6 jobs (2 bands × 3 seeds)
   ```
3. **Scoring validation**:
   ```bash
   python cowgirl_seed_scorer.py \
     --image_dir "D:/.000_AI/.01_OUT/pr23r_cowgirl_discovery" \
     --output "scores.json"
   # Should produce JSON with 6 dimensions per image
   ```
4. **Report generation**:
   ```bash
   python cowgirl_seed_reporter.py \
     --scores "scores.json" \
     --topn 10 \
     --output_dir "D:/.agents/seed-discovery"
   # Should generate heatmap.png + topn_seeds.csv
   ```

## Issues

### Issue 1: Build Seed Range Configuration + Test Harness
**Dependencies:** None
**Acceptance:**
- Seed bands configurable (tuples for start/end ranges)
- Seeds per band configurable (default 3)
- Deterministic MD5-hash seeding AND random seeding both supported
- All seeds logged to manifest with metadata
- ComfyUI workflows generated and jobs queued successfully

**Description:**
Create `cowgirl_seed_discovery.py` main script. Implement configurable seed band definitions (default: 0–100k, 100k–300k, 300k–500k, 500k–750k, 750k–9.9M). For each band, generate N seeds (configurable, default 3). Support both deterministic (MD5-hash per band index) and random (seeded randint) seed generation. Build standard ComfyUI workflow JSON for Lily cowgirl generation (leverage Issue 3 prompt builder). Queue jobs to ComfyUI with metadata tracking. Output manifest JSON logging all queued jobs, seeds, bands, variants, ComfyUI job IDs.

Key functions: `configure_seed_bands()`, `generate_seeds_for_band()`, `build_lily_cowgirl_workflow()`, `queue_job_and_track()`, `aggregate_job_metadata()`.

Test deterministic hash stability (same band always produces same seeds) and seed range validity (all seeds within 0–9999999).

---

### Issue 2: Implement 6-Dimension Scoring System
**Dependencies:** None (parallel with Issue 1)
**Acceptance:**
- All 6 dimensions scored 0–100 per image
- Composite score calculated (simple average)
- Tier classification assigned (S+/S/A/B/F per Amanda Taylor rubric)
- Scores persisted to JSON sidecar per image

**Description:**
Create `cowgirl_seed_scorer.py` module. Implement objective (non-subjective) scoring for 6 dimensions: (1) Body Anatomy: curve definition + sag consistency + skin texture, (2) Face Clarity: eye sharpness + feature definition + blemish count, (3) Pose Stability: anatomical plausibility + balance + hand placement, (4) Makeup Rendering: makeup coherence + eye definition + lip consistency, (5) Image Clarity: sharpness + artifact absence + color accuracy, (6) Consistency: phenotype lock + symmetry + continuity with prior batch.

Implement `score_image_6d(image_path)` that inspects image file and returns dict with 6 scores (0–100 each). Implement `aggregate_scores()` to compute composite (average of 6 dims). Implement `classify_tier(composite_score)` returning "S+"/"S"/"A"/"B"/"F" per rubric (S+: 95+, S: 85–94, A: 75–84, B: 60–74, F: <60).

Test that scores remain 0–100 range and tier classification is correct per score ranges.

---

### Issue 3: Build Colombian Lily Cowgirl Prompt Builder
**Dependencies:** Issue 1 (needs cowgirl_seed_discovery.py to call this)
**Acceptance:**
- 3+ scene variants defined (standard, lean-back, forward)
- All variants lock Colombian Lily phenotype
- Light polished makeup enforced in all variants (smokey, sultry, no heavy/glam)
- Colombian NEG blocks included (red lips suppression at 1.5 weight)
- Function callable as `get_lily_cowgirl_variants()` returning Dict[variant_name, (positive_prompt, negative_prompt)]

**Description:**
Extend `generation_helper.py` with `get_lily_cowgirl_variants()` function. Define Colombian Lily base phenotype (colombian woman, curvy hourglass, D cup with (large natural breasts:1.4), light polished makeup (smokey, sultry, sophisticated), warm golden tan skin, defined cheekbones, exotic features). Define 3–5 cowgirl scene variants (standard straddling, lean-back with thighs visible, forward with hands on partner). Include standard negative prompt blocks (clothing, genital artifacts, red lips, excessive cum, outdoor priors). Return dict mapping variant names → (positive_prompt, negative_prompt) tuples.

Test that all variants maintain phenotype consistency and include required NEG blocks (red lips, outdoor priors).

---

### Issue 4: Implement ComfyUI Job Submission + Result Aggregation
**Dependencies:** Issue 1 (queue_job logic), Issue 3 (prompts to submit)
**Acceptance:**
- Jobs submitted to ComfyUI with metadata
- Result collection polls for completion
- Images renamed with metadata (seed, band, variant in filename)
- All results saved to `.agents/seed-discovery/{run_timestamp}/images/`
- Result manifest JSON created with image → seed/band/variant mappings

**Description:**
Implement `queue_job(workflow_dict, metadata)` function in `cowgirl_seed_discovery.py` to POST workflow JSON to ComfyUI `/prompt` endpoint. Parse response for `prompt_id`. Implement `collect_results(job_ids, output_dir, timeout_sec)` function to poll ComfyUI system queue for completion, scan output directory for new images, rename with metadata (lily_cowgirl_discovery_BAND_s{seed}_var{variant}.png). Store result manifest mapping image filenames → seed/band/variant metadata.

Test ComfyUI job submission (mock if needed) and result file naming convention.

---

### Issue 5: Build S/S+ Tier Tracking + Heat Map Generation
**Dependencies:** Issue 2 (scoring scores), Issue 4 (completed images)
**Acceptance:**
- Heat map PNG generated showing mean score per seed band
- Color coding: green (S+/S ≥85), orange (A 75–84), red (B/F <75)
- Error bars show per-band score variance
- S-tier threshold line marked on heat map
- Statistics summary (count of S+, S, A, B, F seeds)

**Description:**
Implement `generate_heatmap(scores_by_seed, bands)` in `cowgirl_seed_reporter.py`. Aggregate scores per seed band (start/end ranges). Compute band means and standard deviations. Use matplotlib to generate bar chart with color-coding and error bars. Mark S-tier (85) threshold with dashed line. Save as PNG to `.agents/seed-discovery/heatmap.png`.

Implement `analyze_seed_bands(scores_by_seed, bands)` returning per-band statistics (total seeds, S+ count, S count, mean/std composite score).

Test heat map file is created and tier color coding is correct.

---

### Issue 6: Create Top-N Seed Reporting + Analysis
**Dependencies:** Issue 5 (aggregate analysis), Issue 4 (all results collected)
**Acceptance:**
- Top-10 report lists seeds by composite score + all 6 dimensions
- Per-band analysis identifies high-performing bands (S+/S percentage)
- CSV export generated with all data (seed, tier, composite, 6 dimensions)
- Markdown report generated for human readability
- Analysis identifies which seed bands are "hot" (produce S/S+ consistently)

**Description:**
Implement `generate_topn_report(scores_by_seed, bands, topn=10)` in `cowgirl_seed_reporter.py`. Sort seeds by composite score, select top N. Generate markdown table with rank, seed, tier, composite score, and all 6 dimension scores. Generate CSV export with same data. Create analysis summary (total seeds tested, S+ count, S count, mean tier distribution).

Implement `analyze_seed_bands(scores_by_seed, bands)` to compute per-band statistics and identify which bands consistently produce S/S+ outputs (>50% S+, or mean composite ≥90). Flag "hot" bands in report.

Test CSV format is valid (correct columns, proper ordering) and markdown table renders correctly.

## Execution Order

**Wave 1** (parallel, no dependencies):
- Issue 1: Seed Range Configuration + Test Harness
- Issue 2: 6-Dimension Scoring System

**Wave 2** (depends on Wave 1):
- Issue 3: Colombian Lily Prompt Builder (needs cowgirl_seed_discovery.py structure from Issue 1)
- Issue 4: ComfyUI Job Submission + Aggregation (needs Issue 1 queue logic + Issue 3 prompts)

**Wave 3** (depends on Wave 2):
- Issue 5: S/S+ Tier Tracking + Heat Map (needs Issue 2 scores + Issue 4 aggregated results)
- Issue 6: Top-N Reporting + Analysis (needs Issue 5 statistics + Issue 4 all results)

## Cross-Wave Shared Files

| File | Wave 1 Issues | Wave 2+ Issues | Mitigation |
|------|---------------|----------------|------------|
| `cowgirl_seed_discovery.py` | Issue 1 | Issue 4 | Issue 4 extends Issue 1 functions; no conflict |
| `generation_helper.py` | Issue 3 | None | Single modification in Wave 2 |
| `cowgirl_seed_reporter.py` | Issue 5, Issue 6 | None | Created in Wave 3, no cross-wave conflict |

---

## Post-Merge Cleanup

After all waves complete:
1. Run full test suite: `python -m pytest D:/.04_Prism/scripts/generation/test_*.py -v`
2. Audit script for TODO/FIXME markers: `grep -rn "TODO\|FIXME" D:/.04_Prism/scripts/generation/cowgirl_seed*.py`
3. Verify all output files exist: `.agents/seed-discovery/{timestamp}/` should contain `manifest.json`, `scores.json`, `heatmap.png`, `topn_seeds.csv`
4. Archive results: copy `.agents/seed-discovery/{timestamp}/` to permanent storage with timestamp label

## Next Steps

- Run `/pre-mortem` to validate plan for failure modes
- Run `/crank` for autonomous implementation (Wave 1 parallel, then Wave 2, then Wave 3)
- Or run `/implement <issue>` for single issue on demand
