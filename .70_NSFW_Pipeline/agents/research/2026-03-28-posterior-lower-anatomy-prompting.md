---
id: research-2026-03-28-posterior-lower-anatomy-prompting
type: research
date: 2026-03-28
---

# Research: Posterior Lower Anatomy Prompting (NSFW)

**Backend:** inline
**Scope:** Ass/glutes/cheeks/crack/anus vocabulary, checkpoint behavior, pose requirements, shape constraints, anal act integration

---

## Summary

Comprehensive prior art exists across 6 documents validated on CRP V16 (2026-03-07) and PR23 (2026-03-28). The posterior anatomy skill can be built from confirmed findings. The single largest gap: all lower body tests used CRP — PR23 posterior behavior is **predicted** from PR23 full-body tests, not explicitly calibrated for rear-focused shots.

---

## Key Files

| File | Purpose |
|------|---------|
| `.agents/learnings/2026-03-07-lower-body-test-findings.md` | CRP glute shape/projection test results |
| `.agents/learnings/2026-03-07-upper-lower-sync-findings.md` | Pose lock, hip extremes, banned tags |
| `.agents/patterns/comfyui-lower-body-prompting.md` | Canonical lower body pattern (CRP) |
| `.agents/patterns/aurora-upper-lower-sync-prompting.md` | Hip width vocabulary, workflow split |
| `.agents/learnings/2026-03-28-pr23-refined-batch-findings.md` | PR23 outdoor prior on rear poses |
| `skills/nsfw-acts/SKILL.md` | Doggy/anal act tokens, depth vocabulary |
| `Image-Prism/mcp/mcp_nsfw_knowledge.py:811` | get_lower_body_tags() — hip width encoded |
| `skills/nsfw-vulva/SKILL.md` | Anterior anatomy skill — format template |

---

## Findings

### 1. Shape Vocabulary — Critical Limitation (CRP, confirmed)

**From `.agents/learnings/2026-03-07-lower-body-test-findings.md:32-39`:**
> ALL glute shapes render as round regardless of prompt. Prompts tested: flat, square, heart, bubble, teardrop — ALL rendered round.
> Glute projection needs 10× extreme contrast language, even then unreliable.

**Implication:** Posterior SHAPE prompting is almost entirely non-functional on CRP. Only hip WIDTH has training signal. Use hip vocabulary as the proxy for posterior size.

**PR23 status:** UNTESTED — must calibrate separately. Possible different behavior since PR23 has different Booru tag distribution. Assume same limitation until proven otherwise.

### 2. Banned Tokens

| Token | Reason | Source |
|---|---|---|
| `heart` (shape) | Emoji hallucination | `.agents/patterns/comfyui-lower-body-prompting.md:22` |
| `anterior pelvic tilt` | Crouching/all-fours pose trigger | `.agents/learnings/2026-03-07-upper-lower-sync-findings.md:22` |
| `front view` + rear vocabulary | Broken anatomy (pelvis disconnect) | `.agents/learnings/2026-03-07-lower-body-test-findings.md:43-47` |

### 3. Posterior Vocabulary — Danbooru Tier Analysis

High-signal Pony XL (Danbooru) tags for posterior anatomy:

**Shot type / display:**
- `ass` — primary Booru tag for buttocks display
- `ass focus` — dedicated ass-centered shot
- `from behind` — camera angle for rear shots
- `buttocks` — anatomical alternate
- `ass visible through thighs` — specific framing tag
- `looking back` — character action in rear shots

**Anatomy explicit:**
- `butt crack` — inter-gluteal cleft visible
- `anus` — explicit anus anatomy
- `spread ass` — spread anatomy view
- `ass spread` — variant spread tag

**Hip/shape proxy (only reliable):**
- `big ass, round ass` (wide/curvy tier)
- `enormous bubble butt, massive thighs, thicc` (very wide tier)
- `narrow hips, completely flat ass` (athletic tier)

### 4. Posterior Compositions (Locked)

**From nsfw-acts/SKILL.md:29-33 and reference library:**

```python
REAR_POSE = (
    "from behind, rear view, standing, back to viewer, "
    "ass visible, nude"
)

ASS_UP_POSE = (
    "bent over, ass up, from behind, ass focus, "
    "spread legs, buttocks prominently displayed"
)

DOGGY_POSE = (
    "doggy style, from behind, on hands and knees, "
    "three quarter view, back arch"
)

ANAL_POSE = (
    "anal sex, doggy style, from behind, on hands and knees, "
    "rear view, cock inside asshole, rear entry anal only"
)
```

### 5. PR23 Outdoor Prior — Critical for Rear Shots

**From `.agents/learnings/2026-03-28-pr23-refined-batch-findings.md:36-38`:**
> PR23 has a very strong outdoor prior for full-body poses. Studio tokens alone insufficient.
> REAR_POSE and SIDE_POSE break to outdoor even with studio tokens.

**Fix (confirmed v2):** Add to NEG: `(outdoor:1.5), (nature:1.5), (trees:1.5), (grass:1.4), (forest:1.5), (sky:1.4), (sunlight:1.3), (meadow:1.4)`

**PR23 DOGGY_POSE:** Same outdoor prior expected. Must include outdoor NEG for any full-body rear/bent-over shots.

### 6. Anal Act Vocabulary (from nsfw-acts/SKILL.md:41)

```
# Core anchor (prevents vaginal routing):
cock inside asshole, rear entry anal only

# Depth tiers:
Shallow: tip insertion, shallow anal, at entrance
Medium:  anal penetration, fully inserted, penetrating
Deep:    deep anal penetration, fully inside, maximum depth

# NEG (prevent vaginal/squirt confusion):
facesitting, squirting
```

### 7. Sex Act Contamination on Posterior Shots

Solo explicit ass shots (anus visible) risk male partner/sex act generation — same mechanism as vulva skill. Mandatory NEG for solo shots:
```
sex act, anal sex, 1boy, male, penis, cock, man, penetration, vaginal sex
```

Exception: intentional act prompts — no NEG needed.

### 8. Rimjob Vocabulary

Not validated — no prior test data found. Predicted from Booru tag training:
- `rimjob` — direct Booru tag
- `ass licking` — alternate
- `cunnilingus from behind` — may fire for rimming position
- Position: `face buried in ass, licking ass, tongue on anus`

### 9. Workflow Routing

| Shot | Workflow | Reason |
|---|---|---|
| Solo standing rear | Skeleton (no FaceDetailer) | Face not in frame |
| Doggy/anal act | Skeleton or standard 2-stage | Face partially visible — FaceDetailer optional |
| Close-up ass shot | Standard 2-stage | No face |

### 10. What's Not Yet Known

- PR23 posterior shape behavior (not tested — assume CRP behavior until calibration)
- Anus visibility vocabulary weight strategy on PR23
- Whether `spread ass` works better than `butt crack` for visibility
- Rimjob vocabulary validation
- Optimal CFG for PR23 posterior shots (CRP: 7.0 was confirmed)

---

## Recommendations

1. Create `nsfw-posterior/SKILL.md` — mirrors nsfw-vulva structure for the posterior region
2. Document vocabulary tiers by Danbooru signal strength
3. Lock REAR_POSE, ASS_UP_POSE, DOGGY_POSE, ANAL_POSE as canonical compositions
4. Add PR23 outdoor NEG as mandatory rule for all full-body rear shots
5. Mark calibration status: CRP largely confirmed, PR23 pending
6. Cross-reference `nsfw-vulva` (anterior), `nsfw-acts` (act vocabulary), `nsfw-pubic-hair` (hair interaction)
7. Add `nsfw-posterior` to audit SKILL_FILES + RAG SKILL_FILES + re-sync
