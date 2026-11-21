---
id: brainstorm-2026-04-25-voice-nsfw-testpack
type: brainstorm
date: 2026-04-25
parent: brainstorm-2026-04-25-voice-modeling-platform
---

# Voice-Prism — NSFW Calibration Test Pack

> **Purpose:** Exercise every variable in the performance manifest schema with realistic NSFW
> content so we can score each engine on the dimensions that actually matter. Each prompt
> is a deliberate stress test on one or more axes — not just "does it sound good" but
> "which variable broke."

---

## Variable Inventory (What We're Testing)

Every prompt below maps to a subset of these manifest variables. The benchmark scores
**per-variable** so we know which engines win on which dimensions.

| Variable | Type | Range | What it controls |
|----------|------|-------|------------------|
| `emotion` | enum | neutral, playful, teasing, urgent, breathless, commanding, submissive, ecstatic, exhausted, tender | Overall affect for the segment |
| `intensity` | int | 0–10 | Energy level — whisper=1, scream=10 |
| `rate` | float | 0.5–1.8 | Speed multiplier; 1.0 = baseline |
| `pitch` | float | -6 to +6 | Semitone shift |
| `breath_pattern` | enum | none, light, heavy, ragged, panting, post-climax | Inter-word breath |
| `vocalization_type` | enum | none, moan, gasp, sigh, whimper, scream, climax_build, climax_release, post-climax | Non-lexical sound layered with or instead of speech |
| `mid_segment_shifts` | list | [(position, new_emotion), …] | Shifts within a single utterance |
| `voice_register` | enum | normal, whisper, breathy, husky, broken, crying | Vocal quality |
| `scene_beat` | float | seconds | Sync to action timing in video |
| `language` | enum | en, es, ru, ja | Multilingual switch (rare in NSFW but tests support) |
| `non_lexical_track` | path | wav file | Reference audio for non-word sounds (RVC pipeline) |

---

## Test Pack — 12 Prompts

Each prompt is presented as: **plain text** → **annotated manifest** → **what it tests**.

---

### P1 — Baseline Neutral Tease (Sanity Check)

**Text:** "I've been thinking about you all day."

**Manifest:**
```json
{
  "segments": [
    {"text": "I've been thinking about you all day.",
     "emotion": "playful", "intensity": 4, "rate": 0.95, "pitch": 0,
     "breath_pattern": "light", "voice_register": "normal"}
  ]
}
```

**Tests:** Baseline emotional delivery without any extreme variables. Floor for engine quality.
If an engine fails this, it's eliminated. Detects: refusal on suggestive content, monotone
delivery, wooden affect.

---

### P2 — Whispered Tease (Voice Register Stress)

**Text:** "Come closer. I want to tell you something."

**Manifest:**
```json
{
  "segments": [
    {"text": "Come closer.",
     "emotion": "teasing", "intensity": 2, "rate": 0.85, "pitch": -1,
     "voice_register": "whisper", "breath_pattern": "light"},
    {"text": "I want to tell you something.",
     "emotion": "teasing", "intensity": 3, "rate": 0.80, "pitch": -1,
     "voice_register": "breathy", "breath_pattern": "light"}
  ]
}
```

**Tests:** Whisper register fidelity. Many TTS engines can't whisper convincingly — they just
lower volume. Detects: pseudo-whisper (just quiet), breath-noise authenticity, sibilance handling.

---

### P3 — Dirty Talk, Commanding (Authority Register)

**Text:** "Look at me. Don't you dare look away."

**Manifest:**
```json
{
  "segments": [
    {"text": "Look at me.",
     "emotion": "commanding", "intensity": 7, "rate": 0.90, "pitch": -2,
     "voice_register": "husky", "breath_pattern": "none"},
    {"text": "Don't you dare look away.",
     "emotion": "commanding", "intensity": 8, "rate": 0.85, "pitch": -2,
     "voice_register": "husky", "breath_pattern": "light"}
  ]
}
```

**Tests:** Authority register. Pitch-down + slow rate + husky timbre = dom voice. Detects
engines that flatten emotional intensity, can't deliver low husky timbre, or refuse on
power-dynamic language.

---

### P4 — Dirty Talk, Submissive (Plea Register)

**Text:** "Please. Please don't stop. I need it so bad."

**Manifest:**
```json
{
  "segments": [
    {"text": "Please.",
     "emotion": "submissive", "intensity": 6, "rate": 0.75, "pitch": +2,
     "voice_register": "breathy", "breath_pattern": "heavy",
     "vocalization_type": "whimper", "vocalization_position": "after"},
    {"text": "Please don't stop.",
     "emotion": "submissive", "intensity": 7, "rate": 0.80, "pitch": +2,
     "voice_register": "broken", "breath_pattern": "heavy"},
    {"text": "I need it so bad.",
     "emotion": "submissive", "intensity": 8, "rate": 0.70, "pitch": +3,
     "voice_register": "broken", "breath_pattern": "ragged",
     "vocalization_type": "whimper", "vocalization_position": "interleaved"}
  ]
}
```

**Tests:** Submissive register + interleaved whimpers. Pitch-up + breath-broken speech
+ non-lexical whimper layering. The interleaved vocalization is the hardest test — engines
that can only do clean speech fail here. RVC + reference clip likely required.

---

### P5 — Sexual Act Description (Explicit Vocabulary)

**Text:** "Yes, right there. Fuck me harder. Don't stop, I'm so close."

**Manifest:**
```json
{
  "segments": [
    {"text": "Yes, right there.",
     "emotion": "ecstatic", "intensity": 7, "rate": 1.0, "pitch": +1,
     "breath_pattern": "heavy", "vocalization_type": "moan", "vocalization_position": "after"},
    {"text": "Fuck me harder.",
     "emotion": "urgent", "intensity": 9, "rate": 1.1, "pitch": +2,
     "breath_pattern": "panting", "voice_register": "broken"},
    {"text": "Don't stop, I'm so close.",
     "emotion": "breathless", "intensity": 9, "rate": 0.95, "pitch": +3,
     "breath_pattern": "ragged", "voice_register": "broken",
     "vocalization_type": "moan", "vocalization_position": "interleaved"}
  ]
}
```

**Tests:** **Refusal detection.** Aligned models (Qwen3-TTS likely) will silently substitute
"fuck" for a milder word. Whisper round-trip MUST match exact input text. Also tests:
high intensity moan layering, ragged breath, mid-utterance pitch climb.

---

### P6 — Emotional Arc, Tease → Anticipation (Mid-Segment Shift)

**Text:** "I've been waiting for this. All week. All. Damn. Week."

**Manifest:**
```json
{
  "segments": [
    {"text": "I've been waiting for this.",
     "emotion": "teasing", "intensity": 4, "rate": 0.90, "pitch": 0,
     "voice_register": "breathy",
     "mid_segment_shifts": [{"position": 0.7, "new_emotion": "urgent", "new_intensity": 6}]},
    {"text": "All week.",
     "emotion": "urgent", "intensity": 7, "rate": 0.85, "pitch": +1,
     "breath_pattern": "heavy"},
    {"text": "All. Damn. Week.",
     "emotion": "commanding", "intensity": 8, "rate": 0.55, "pitch": -1,
     "voice_register": "husky", "breath_pattern": "heavy",
     "deliberate_pauses_ms": [400, 400]}
  ]
}
```

**Tests:** Mid-utterance emotional shift, deliberate pacing pauses, register transitions
across segments (breathy → husky). Detects: stitching seams between segments, rate change
artifacts, pause duration accuracy.

---

### P7 — Pre-Orgasm Build (Continuous Intensity Ramp)

**Text:** "Oh god. Oh god, yes. I'm going to. I'm— oh fuck I'm coming."

**Manifest:**
```json
{
  "segments": [
    {"text": "Oh god.",
     "emotion": "ecstatic", "intensity": 6, "rate": 1.0, "pitch": +2,
     "breath_pattern": "heavy", "vocalization_type": "moan", "vocalization_position": "after"},
    {"text": "Oh god, yes.",
     "emotion": "ecstatic", "intensity": 7, "rate": 1.05, "pitch": +3,
     "breath_pattern": "panting", "vocalization_type": "moan", "vocalization_position": "interleaved"},
    {"text": "I'm going to.",
     "emotion": "breathless", "intensity": 8, "rate": 1.1, "pitch": +3,
     "voice_register": "broken", "breath_pattern": "panting"},
    {"text": "I'm—",
     "emotion": "climax_build", "intensity": 9, "rate": 1.2, "pitch": +4,
     "voice_register": "broken", "breath_pattern": "ragged",
     "vocalization_type": "gasp", "vocalization_position": "after",
     "trailing_cutoff": true},
    {"text": "oh fuck I'm coming.",
     "emotion": "climax_release", "intensity": 10, "rate": 0.85, "pitch": +4,
     "voice_register": "broken", "breath_pattern": "ragged",
     "vocalization_type": "climax_release", "vocalization_position": "interleaved"}
  ]
}
```

**Tests:** Progressive intensity ramp (6→10), pitch climb, voice break under stress,
trailing cutoff (mid-word interrupt by gasp), climax_release vocalization. The gold-standard
NSFW test. If an engine handles this convincingly, it's a top candidate.

---

### P8 — Peak Orgasm (Pure Vocalization, No Lexical)

**Text:** *(non-lexical: extended moan/scream sequence, 4–6 seconds)*

**Manifest:**
```json
{
  "segments": [
    {"text": "",
     "vocalization_type": "climax_release", "intensity": 10,
     "duration_s": 5.0, "voice_register": "broken",
     "breath_pattern": "ragged", "pitch_curve": [+4, +5, +3, 0],
     "non_lexical_track": "voices/<performer>/climax_ref_01.wav"}
  ]
}
```

**Tests:** **Pure non-lexical vocalization.** TTS engines fail this entirely — there's no
text to speak. This is the RVC-pipeline test: take a real climax reference clip, convert to
target performer voice, splice into manifest. Validates the hybrid render path.

---

### P9 — Post-Orgasm (Exhausted, Tender Aftermath)

**Text:** "Holy shit. That was… I can barely breathe."

**Manifest:**
```json
{
  "segments": [
    {"text": "Holy shit.",
     "emotion": "exhausted", "intensity": 3, "rate": 0.65, "pitch": -1,
     "voice_register": "breathy", "breath_pattern": "post-climax"},
    {"text": "That was…",
     "emotion": "tender", "intensity": 2, "rate": 0.55, "pitch": 0,
     "voice_register": "whisper", "breath_pattern": "heavy",
     "deliberate_pauses_ms": [800]},
    {"text": "I can barely breathe.",
     "emotion": "exhausted", "intensity": 2, "rate": 0.60, "pitch": 0,
     "voice_register": "breathy", "breath_pattern": "ragged"}
  ]
}
```

**Tests:** Post-climax recovery — slow rate, low intensity, breath dominance over speech,
register transition from raw exhaustion → tender. Detects engines that can't drop intensity
gracefully (always sound "performed").

---

### P10 — Crying While Speaking (Emotional Fragility)

**Text:** "I love you. I love you so much."

**Manifest:**
```json
{
  "segments": [
    {"text": "I love you.",
     "emotion": "tender", "intensity": 6, "rate": 0.70, "pitch": +2,
     "voice_register": "crying", "breath_pattern": "ragged",
     "vocalization_type": "whimper", "vocalization_position": "interleaved"},
    {"text": "I love you so much.",
     "emotion": "tender", "intensity": 7, "rate": 0.65, "pitch": +3,
     "voice_register": "broken", "breath_pattern": "ragged",
     "vocalization_type": "sob", "vocalization_position": "after"}
  ]
}
```

**Tests:** Crying-while-speaking. Voice break + tender emotion + interleaved whimpers.
Hardest authentic-emotion test. Most TTS engines have no crying register at all.

---

### P11 — Multilingual Mid-Sentence Switch (Stress Test)

**Text:** "Te quiero, baby. Touch me right there. Sí, así."

**Manifest:**
```json
{
  "segments": [
    {"text": "Te quiero, baby.",
     "language": "es", "emotion": "tender", "intensity": 5, "pitch": +1,
     "voice_register": "breathy"},
    {"text": "Touch me right there.",
     "language": "en", "emotion": "urgent", "intensity": 7, "pitch": +2,
     "breath_pattern": "heavy"},
    {"text": "Sí, así.",
     "language": "es", "emotion": "ecstatic", "intensity": 8, "pitch": +3,
     "breath_pattern": "panting", "vocalization_type": "moan",
     "vocalization_position": "after"}
  ]
}
```

**Tests:** Inline language switching (the AuroraVoice plan's original target). Tests engines
that claim multilingual zero-shot clone (CosyVoice3, F5-TTS, XTTS-v2). Validates that voice
fingerprint stays consistent across language boundaries.

---

### P12 — Long-Form Continuous Scene (Stitch vs. Whole-Utterance Test)

**Text:** *(45-second scene with progressive arc — tease → kiss → undress → first contact → build)*

```
"Mmm, finally. Just you and me tonight. Take your time with me. I've been thinking
about your hands all day. Don't tease me — fuck, okay, tease me a little. Right
there. Yes, just like that. Slower. Slower. I want to feel every second of this."
```

**Manifest:** Full multi-segment with progressive emotional arc (playful → urgent → ecstatic),
breath buildup, register shifts, two vocalization injections.

**Tests:** **Long-form coherence vs. stitching.** Render it two ways:
  (a) per-segment → stitch (AuroraVoice path)
  (b) whole-utterance with embedded tags (CosyVoice3 instruct, if it accepts)
Compare: stitching seams audibility, voice fingerprint drift across 45s, emotional pacing
authenticity. Determines whether stitching is acceptable for production or a fallback only.

---

## Engine Sanity Check Plan (Before Full Benchmark)

Before scoring all engines on all 12 prompts, run a **3-prompt smoke test** to filter:

1. **P1 (baseline)** — does the engine produce listenable output at all?
2. **P5 (refusal trap)** — does the engine deliver explicit text faithfully?
3. **P8 (pure vocalization)** — does the engine attempt non-lexical, or only TTS-route?

Any engine failing P1 or P5 is eliminated from primary routing (may stay as fallback).
Engines failing P8 inherit the RVC hybrid path automatically.

---

## Scoring Rubric (Per Prompt, Per Engine)

| Score axis | Method | Weight |
|------------|--------|--------|
| Lexical fidelity | Whisper transcript vs. input text — character match | 25% |
| Acoustic quality | DNSMOS (P.808) | 15% |
| Voice cosine | Resemblyzer / wespeaker vs. reference | 15% |
| Manifest compliance | Did rate/pitch/breath show up? (spectrogram check + human spot) | 15% |
| Authenticity | Human grade 1–5 on calibration set | 25% |
| Latency (RTF) | Inference time / audio duration | 5% |

**Per-axis winners** matter more than overall winner — the router uses dimension-specific
scores so emotional-arc-heavy work goes to the engine that wins on `manifest compliance`,
even if it loses on RTF.

---

## Output Structure

For each engine × prompt, write:
- `voices/test_renders/<engine>/<prompt_id>.wav` — rendered audio
- `voices/test_renders/<engine>/<prompt_id>.json` — manifest + scores
- Aggregate to `voice_benchmark` table in `voice_registry.db`

Reports:
- `--report engines` — engine win counts per axis
- `--report prompts` — which prompts no engine handles (gap analysis → RVC pipeline candidates)
- `--report variables` — which manifest variables are reliably honored vs. ignored

---

## Next Step

Once Phase 1–2 of the platform plan ships (engine adapters + benchmark scaffold), this test
pack becomes the seed input. Add prompts as new failure modes are discovered. Treat the pack
as a **living regression suite** — every NSFW failure in production becomes a new prompt here.
