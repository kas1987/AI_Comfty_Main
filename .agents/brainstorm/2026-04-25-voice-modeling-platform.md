---
id: brainstorm-2026-04-25-voice-modeling-platform
type: brainstorm
date: 2026-04-25
---

# Brainstorm: Voice Modeling Platform — Emotional Cadence & Expressive TTS

## Problem Statement

We need a unified, locally-running voice modeling platform that goes beyond basic TTS to produce audio
with real emotional cadence: mid-sentence affect changes, breath, pause, pitch variation, and per-utterance
performance control. The platform should be a **separate but connected repo** that integrates with the
existing Prism/Image-Prism pipeline and can be iterated on independently.

All core engines are **already installed or downloadable** — the gap is the governance, routing, and
emotional-preprocessing layer that turns raw engines into a directed performance pipeline.

**Engine philosophy: best-of-breed via empirical benchmarking.** No single engine is locked in.
The platform's job is to evaluate every candidate on our actual scripts and emotional targets,
then route each utterance to the engine that wins on quality + latency for that specific use.
Treat the engine slate below as candidates, not commitments — the governance layer chooses.

---

## Engine Selection Criteria (Best-of-Breed)

Each utterance has different optimal engines depending on:

| Dimension | What we need | How to score |
|-----------|--------------|--------------|
| **Emotional range** | Joy, anger, breath, mid-line shifts, whisper, cry | Listening test on 10-line emotional script |
| **Voice cloning fidelity** | 3–10s reference → faithful timbre | DNSMOS + speaker-verification cosine similarity |
| **Multilingual** | EN primary, ES/RU/JA optional | Language coverage list + native-speaker checks |
| **Latency** | <2s for short, streaming for long | Real-time-factor measurement |
| **GPU footprint** | Co-resident with Ollama on RTX hardware | VRAM peak under inference |
| **Instruct/SSML control** | Pause, breath, rate, pitch as inputs | Spec compliance test |
| **Stability** | No artifacts, dropouts, hallucinations | Whisper round-trip WER |

A `benchmark_engines.py` script runs the same 20-utterance test pack through every candidate
and writes results to a `voice_benchmark` table. The router consults this table per utterance.

---

## Engine Candidate Slate (Installed in TTS-Audio-Suite)

| Engine | Path | Strengths |
|--------|------|-----------|
| **CosyVoice3** (Fun-CosyVoice3-0.5B) | `...\engines\cosyvoice\` | Instruct mode (emotion/speed/dialect tags), 9-language zero-shot clone, 18+ Chinese dialects. Superset of CosyVoice2. Weights download on first use. |
| **Chatterbox** | `...\engines\chatterbox\` | Production-grade processors: `adaptive_processor`, `gpu_aware_processor`, `streaming_model_manager`, `batch_processor`. Voice conversion (VC) + TTS. |
| **Chatterbox 23-Lang** | `...\engines\chatterbox_official_23lang\` | Official multi-language release. |
| **F5-TTS** | `...\engines\f5_tts\` | Zero-shot voice cloning, multilingual, fast inference. |
| **HiGGs Audio** | `...\engines\higgs_audio\` | Expressive voice library pre-loaded (belinda, vex, chadwick, mabel, en_man, en_woman). |
| **IndexTTS** | `...\engines\index_tts\` | Industrial-grade Chinese/English TTS. |
| **Qwen3-TTS** | `...\engines\qwen3_tts\` | Streaming, 12Hz codec, 0.6B and 1.7B variants already on disk. |
| **VibeVoice** | `...\engines\vibevoice_engine\` | Stylized expressive voice. |
| **Step Audio EditX** | `...\engines\step_audio_editx\` | Audio editing — fix takes, swap segments. |
| **RVC** | `...\engines\rvc\` | Voice conversion / fine-tune existing voice models. |
| **XTTS-v2** (Coqui) | TTS-Qwen `[xtts]` extra | 17-language zero-shot clone, proven in AuroraVoice plan. |

### Models Downloaded
| Model | Location | Size |
|-------|----------|------|
| Qwen3-TTS-12Hz-1.7B-Base | `D:\.000_AI\Models\qwen_tts\` | ~1.7B params |
| Qwen3-TTS-12Hz-1.7B-CustomVoice | `D:\.000_AI\Models\qwen_tts\` | voice clone |
| Qwen3-TTS-12Hz-0.6B-Base | `E:\AI\HuggingFace\hub\` | ~0.6B params |
| Qwen3-TTS-12Hz-0.6B-CustomVoice | `E:\AI\HuggingFace\hub\` | |
| Qwen3-TTS-Tokenizer-12Hz | `E:\AI\HuggingFace\hub\` | |

### Existing Repos / Plans
| Repo | Path | Status |
|------|------|--------|
| **TTS-Qwen** | `D:\.04_Prism\TTS-Qwen\` | Active — REST server, Qwen+XTTS backends, storyboard narration, Docker |
| **AuroraVoice XTTS Plan** | `D:\.000_AI\TTS\AuroraVoice_XTTS_Plan\` | Design doc — bilingual clause segmentation, performance JSON schema, stitching tools |
| **XTTS Workspace** | `D:\.000_AI\TTS\XTTS_Workspace\` | Speaker management, speaker: bilingual_female_01 |
| **voice-studio** | `D:\.04_Prism\Image-Prism\apps\voice-studio\` | React/Vite UI (exists, needs wiring) |
| **voice-agent** | `D:\.07_Job\projects\voice-agent\` | Separate job project |

### Voice Datasets
| Dataset | Path | Notes |
|---------|------|-------|
| Performer voice models | `E:\scraped_models\` | Hundreds of named folders |
| Voice training data | `E:\.2_Center_Mass\Center_Mass\voice_training\voice_data\` | |
| Speech accent archive | `E:\AI\HuggingFace\hub\datasets--*-speechaccentarchive*` | Accent diversity dataset |
| HiGGs voice examples | `TTS-Audio-Suite\voices_examples\higgs_audio\` | belinda, chadwick, vex, mabel, en_man, en_woman |

### Prior Art (Key Patterns Already Established)
- **Performance plan JSON schema** — `AuroraVoice_XTTS_Plan/performance_plans/schema_performance_plan.json`
  - Per-segment: language, emotion, rate, pitch, text, speaker_wav
- **Clause segmenter** — `AuroraVoice_XTTS_Plan/tools/segmenter.py`
- **Stitch + loudness match** — `AuroraVoice_XTTS_Plan/tools/stitch_audio.py`
- **LLM provider router** — `TTS-Qwen/src/tts_qwen/providers.py` (Ollama/OpenAI/Anthropic)
- **Storyboard narration server** — `TTS-Qwen/src/tts_qwen/storyboard_server.py`

---

## Approaches Considered

### Approach A: AuroraVoice Evolution — Extend the XTTS Plan into a Full Performance Layer
**How it works:** Formalize the existing AuroraVoice plan into a proper Python package. The LLM
(Ollama locally) takes raw script text and annotates it with a performance plan JSON (emotion, rate,
breath markers, clause boundaries). Each clause is routed to the best engine, rendered independently,
then stitched with crossfade + loudness normalization. Works today with XTTS; engine-swap ready.

**Pros:** Builds directly on proven AuroraVoice architecture, low new infrastructure, production path
already tested in storyboard pipeline, stitching and loudness tools exist.

**Cons:** Clause-level stitching creates audible boundaries on fast speech; no continuous latent
representation (fundamental limit of segment-then-stitch). Emotional coherence is approximate.

**Effort:** Medium — formalize existing scripts, add LLM annotation layer, wire Chatterbox/CosyVoice3.

---

### Approach B: CosyVoice3 Instruct Mode + Chatterbox VC Pipeline
**How it works:** CosyVoice3 instruct mode is the emotional spine — it accepts natural-language
emotion instructions (`<laughter>`, `[breath]`, speed/pitch tags) natively without segmentation.
Chatterbox handles voice conversion and style consistency. A light LLM preprocessor converts raw
script into CosyVoice3 instruct format. Chatterbox's `adaptive_processor` handles GPU scheduling
and streaming output.

**Pros:** No segmentation seams — instruct mode renders whole utterances with embedded emotion.
CosyVoice3 already has zero-shot 3-second voice clone and 9-language support. Chatterbox VC
applies performer voice fingerprint as post-process.

**Cons:** CosyVoice3 instruct mode quality on English (vs. Chinese) needs testing; emotion
vocabulary is bounded by what the model was fine-tuned on. Chatterbox VC adds latency.

**Effort:** Medium — write instruct-format LLM prompt, test CosyVoice3 on target scripts, wire VC.

---

### Approach C: Multi-Engine Governance Layer (Mirror the Tagging Pipeline)
**How it works:** A `voice_governance.py` analogous to `tag_governance.py`. The pipeline defines
a routing table: `fast_draft` → Qwen3-TTS-0.6B, `quality` → CosyVoice3, `voice_match` → Chatterbox
VC, `expressive` → F5-TTS zero-shot. LLM preprocessor outputs a performance manifest (extending
AuroraVoice schema). Each utterance is scored post-render via Whisper STT round-trip (transcript
accuracy) + DNSMOS (acoustic quality). Failures are re-routed to next engine. Governance table
tracks engine efficacy per voice/script type.

**Pros:** Matches the proven tagging governance architecture. Engine-agnostic. Auto-heals failures.
Accumulates quality metrics so you know which engine wins for each use case. Scales to batch
narration without manual intervention.

**Cons:** Most complex to build. Whisper round-trip adds latency. Requires initial calibration data.

**Effort:** Large — 3-4 weeks to full governance layer, but modular stages can ship independently.

---

### Phase 3b: Adversarial Critique

**Approach A — What breaks first?** Clause boundary seams in fast emotional speech (e.g.,
"I *love*—" then pause then "you"). Hidden cost: every new emotion type requires hand-crafting
the performance plan. Wrong assumption: that stitching is transparent; listeners hear cuts.

**Approach B — What breaks first?** CosyVoice3 English expressive quality may lag Chinese.
Hidden cost: instruct mode vocabulary is fixed — "speak angrily" maps to the model's learned
representation, not your custom intent. Wrong assumption: instruct tags are compositional.

**Approach C — What breaks first?** Whisper round-trip creates a dependency loop — bad audio
→ bad transcript → misleading quality signal. Wrong assumption: STT accuracy correlates with
perceptual quality for expressive/emotional speech.

**Hybrid:** Start with Approach B (CosyVoice3 instruct as spine), add Approach A stitching as
fallback for long-form narration, instrument with Approach C governance metrics from day one
(even if engine routing stays simple at first). Governance grows into full routing as data accumulates.

---

## Selected Approach

**Best-of-Breed Routing + Governance Layer (Approach C, Hybrid Phasing)**

The platform is engine-agnostic. Empirical benchmarks decide which engine renders which utterance.
Build the governance/routing scaffolding first, then plug engines in and let data choose winners.

### Phase 1 — Foundation (Week 1)
1. **Repo scaffold** at `D:\.04_Prism\Voice-Prism\` (separate git, connects to Image-Prism via shared `.agents\` state)
2. **Performance manifest schema** — extend AuroraVoice JSON: per-clause emotion, rate, pitch, breath, language
3. **LLM annotator** — Ollama (qwen2.5 or llama3.2) reads raw script → emits performance manifest
4. **Speaker registry** — index `E:\scraped_models\` + `E:\.2_Center_Mass\voice_training\` into `voice_registry.db`
5. **Engine adapter interface** — uniform `render(text, voice_id, emotion, rate, pitch) -> wav` contract

### Phase 2 — Engine Onboarding + Benchmarking (Week 2)
6. **Wrap top candidates** as adapters: CosyVoice3, Chatterbox, F5-TTS, XTTS-v2, Qwen3-TTS
7. **Build `benchmark_engines.py`** — 20-utterance test pack covers: neutral, joyful, angry, whisper,
   breath, mid-line shift, fast, slow, multilingual. Score each engine: DNSMOS, Whisper WER,
   speaker-verify cosine, VRAM peak, RTF.
8. **Write benchmark results** to `voice_benchmark` table — winners per dimension

### Phase 3 — Governance + Routing (Week 3)
9. **`voice_governance.py`** — mirrors `tag_governance.py`:
   - `--audit` quality of rendered batch (DNSMOS + WER round-trip)
   - `--inject` re-route failed utterances to next-best engine
   - `--report` engine efficacy by voice/emotion/length
10. **Router** — given a manifest segment, picks the engine that wins on the relevant axes
11. **Stitcher** — port AuroraVoice `stitch_audio.py` for multi-clause assembly

### Phase 4 — Production Wiring (Week 4)
12. **FastAPI server** — extends TTS-Qwen `serve.py` with the manifest pipeline
13. **voice-studio UI** (`D:\.04_Prism\Image-Prism\apps\voice-studio\`) — wire to new server
14. **Storyboard integration** — TTS-Qwen `storyboard_server.py` calls Voice-Prism for narration

**Key principle:** No engine is the "primary spine." The benchmark table is the source of truth.
When a new engine ships (e.g., a future CosyVoice4), add an adapter, run the benchmark, the router
adopts it automatically if it wins.

---

## Open Questions

1. **Manifest schema as universal IR** — what emotion/prosody vocabulary should the LLM annotator
   emit so that every engine adapter can consume it? Options: SSML, custom JSON, CosyVoice instruct
   tags. Recommendation: a neutral schema (emotion enum + numeric rate/pitch + breath markers) with
   per-engine translators.

2. **Benchmark quality signal trustworthiness** — DNSMOS + Whisper WER are objective but may not
   correlate with perceived emotional authenticity. Plan: include a small human-graded eval set
   (10 clips, 1–5 ratings) to calibrate automated metrics.

3. **Voice dataset curation** — `E:\scraped_models\` has hundreds of performer folders. Need a
   `voice_curate.py` (mirrors `frame_curate.py`): silence/noise check, length/rate normalize,
   transcript via Whisper, speaker-verify deduplication, quality-score, write to `voice_registry.db`.

4. **Connection topology** — Voice-Prism *extends* TTS-Qwen rather than replacing it. TTS-Qwen
   storyboard server stays the narration entrypoint; Voice-Prism inserts the manifest annotator +
   router upstream of TTS-Qwen's render call.

5. **GPU co-residence with Ollama + ComfyUI** — Ollama, image gen, and TTS may compete for VRAM.
   Need a resource gate (the existing GPU/Ollama gate pattern from feedback memory) before each
   engine invocation.

6. **Long-form coherence** — current plan stitches clauses. Investigate whether CosyVoice3 instruct
   mode or F5-TTS can render >30s utterances coherently to skip stitching entirely on long takes.

7. **Cumulative evaluation** — the benchmark must re-run when engines update; design the bench
   as repeatable nightly with diff reports against prior winners.

---

## Repo Design: `Voice-Prism`

```
D:\.04_Prism\Voice-Prism\
├── src\voice_prism\
│   ├── annotator.py          # LLM preprocessor → performance manifest
│   ├── router.py             # engine routing table + selection logic
│   ├── engines\
│   │   ├── cosyvoice3.py     # thin wrapper over TTS-Audio-Suite engine
│   │   ├── chatterbox.py     # VC + TTS wrapper
│   │   ├── f5_tts.py         # zero-shot fallback
│   │   └── qwen3_tts.py      # fast draft
│   ├── stitcher.py           # port of AuroraVoice stitch_audio.py
│   ├── governance.py         # voice_governance.py — session tracking + scoring
│   ├── speaker_registry.py   # index voice_data + scraped_models → SQLite
│   └── serve.py              # FastAPI server (extends TTS-Qwen serve.py)
├── scripts\
│   ├── voice_curate.py       # reference audio quality scoring + indexing
│   ├── test_engines.py       # smoke test all engines on standard script
│   └── benchmark_emotional.py # emotional rendering quality comparison
├── speakers\                 # symlink or copy of XTTS_Workspace\speakers\
├── voices\                   # indexed reference wavs from scraped_models
├── .agents\
│   ├── brainstorm\           # this file
│   └── plans\
├── pyproject.toml
├── Dockerfile
└── README.md
```

**Connection to Image-Prism / existing pipeline:**
- Shared `.agents/` state directory (symlink or common path)
- voice_governance DB can live in `scene_taxonomy.db` as additional tables, OR separate
  `voice_registry.db` (recommended: separate — different access patterns)
- TTS-Qwen storyboard server remains the narration endpoint; Voice-Prism provides the
  performance preprocessing layer above it

---

## Next Step: /plan

```
/plan "scaffold Voice-Prism: best-of-breed TTS routing + LLM annotator + voice governance + benchmark"
```

Key constraints for the plan:
- **Engine-agnostic by design** — no specific engine is the primary spine; benchmark decides routing.
- Repo at `D:\.04_Prism\Voice-Prism\`, separate git, connected to Image-Prism via shared `.agents\` state.
- Wrap candidate engines as uniform adapters: CosyVoice3, Chatterbox, F5-TTS, XTTS-v2, Qwen3-TTS,
  HiGGs Audio (all already installed in `D:\.000_AI\ComfyUI\custom_nodes\TTS-Audio-Suite\engines\`).
- LLM annotator emits a **neutral performance manifest schema** extending AuroraVoice JSON
  (`D:\.000_AI\TTS\AuroraVoice_XTTS_Plan\performance_plans\schema_performance_plan.json`).
- Build `benchmark_engines.py` with 20-utterance test pack covering emotional/multilingual/length
  axes; score with DNSMOS, Whisper WER, speaker-verify cosine, RTF, VRAM peak.
- Build `voice_curate.py` mirroring `frame_curate.py` to index `E:\scraped_models\` +
  `E:\.2_Center_Mass\voice_training\` into `voice_registry.db`.
- Build `voice_governance.py` mirroring `tag_governance.py` (`--audit / --inject / --report`).
- GPU/Ollama resource gate before each engine invocation (per existing feedback memory).
- Extend (not replace) TTS-Qwen `serve.py` and `storyboard_server.py`.
- Wire `D:\.04_Prism\Image-Prism\apps\voice-studio\` UI to the new server.

### Concrete first-week deliverables
1. Repo scaffold + pyproject.toml
2. Manifest JSON schema + Pydantic model
3. Engine adapter ABC + Qwen3-TTS reference adapter (lowest-risk, weights already on disk)
4. `voice_curate.py` v0 (silence/length/rate + Whisper transcript)
5. `benchmark_engines.py` skeleton with 5 utterances + DNSMOS scoring

---

## NSFW Layer (Phase 5+ — Gated Behind Solid Baseline)

**Principle: baseline strength first.** Do not start NSFW work until Phases 1–4 ship and the
benchmark/governance loop is producing reliable signal on neutral content. NSFW failure modes
(model refusal, artifact clusters, censoring, character break) only become diagnosable when the
clean-content baseline is stable. Same lesson the VLM tagging pipeline learned: tag governance
on neutral content before forcing abliterated models on hard cases.

### NSFW Voice Realism Requirements

| Category | Specific demands | Why it's hard |
|----------|------------------|---------------|
| **Vocalization beyond words** | moans, gasps, sighs, breath catches, whimpers, climax build/release, post-climax breathing | Most TTS engines normalize these out as "noise"; instruct mode often refuses; non-lexical |
| **Dirty talk delivery** | whispered, breathy, urgent, commanding, submissive registers within a single utterance | Requires mid-utterance prosody shift; SSML `<prosody>` is too coarse |
| **Mid-act vocal shifts** | speech → moan → speech, voice cracking, breath-broken phrasing | Stitching seams audible at exactly the worst moments |
| **Authentic timing** | rhythmic moans matched to scene pace, breath gaps between thrusts, gasps on impact | Needs scene-timing awareness, not just text annotation |
| **Character voice persistence** | performer voice fingerprint preserved through extreme emotional/breath states | Voice clones drift under stress; RVC stabilizes timbre but loses naturalness |
| **Refusal handling** | abliterated/uncensored engine variants required for explicit dialogue | Many TTS models refuse or substitute neutral words silently |

### Engine Suitability Matrix (NSFW)

| Engine | NSFW outlook | Notes |
|--------|--------------|-------|
| **CosyVoice3 instruct** | UNKNOWN — needs test | Instruct mode might handle moan/breath tags; might refuse |
| **Chatterbox** | LIKELY GOOD | No alignment fine-tuning observed; treats all input as audio targets |
| **F5-TTS** | LIKELY GOOD | Pure flow-matching, no instruction-tuned refusal layer |
| **XTTS-v2** | GOOD | Open weights, no refusal observed in AuroraVoice tests |
| **RVC** | EXCELLENT for VC | Pure voice conversion — input audio (real moans) → target voice; preserves natural NSFW vocalization |
| **HiGGs Audio** | UNKNOWN | Test on whispered/breathy content first |
| **Qwen3-TTS** | LIKELY REFUSES | Aligned model; expect substitution or refusal on explicit text |
| **VibeVoice** | UNKNOWN | Test on emotional registers |

**Key strategic insight:** RVC + a real-voice "performance reference" (recorded or scraped vocal track)
is likely the **most reliable path** for authentic NSFW vocalization. TTS generates the dialogue,
RVC converts a real moan/gasp track to the target performer voice, stitching merges them on the
performance manifest's beat grid.

### NSFW-Specific Pipeline Additions (Phase 5)

```
Phase 5a — NSFW manifest schema extension
  - Add fields: vocalization_type (moan/gasp/sigh/breath/whimper/climax),
    intensity (0-10), breath_pattern, scene_beat (sync to action timing)
  - Add: non_lexical_track (path to reference audio for non-word sounds)

Phase 5b — NSFW reference dataset
  - Curate explicit vocalization library from existing audio sources
    (E:\scraped_models\, paired audio from frame extraction sources)
  - voice_curate_nsfw.py: classify (moan, gasp, dirty-talk register, climax)
  - Index into voice_registry.db with category tags
  - Per-performer NSFW vocalization profile (preserves personality)

Phase 5c — Hybrid render path
  - LLM annotator splits manifest: lexical segments → TTS, vocalization segments → reference clips
  - RVC converts vocalization clips to target performer voice
  - Stitcher merges on performance manifest beat grid
  - Preserves authentic non-lexical realism that pure TTS can't fake

Phase 5d — NSFW benchmark pack
  - 30-utterance test pack: progressive intensity, breath patterns, dirty talk registers,
    character break, climax build/release
  - Human-graded only initially (no reliable automatic metric for "this sounds real")
  - Engine matrix re-scored on NSFW axis

Phase 5e — NSFW governance
  - voice_governance --nsfw flag: extra checks for refusal, substitution, censoring
  - Refusal detection: Whisper transcript diff vs. input text — if engine silently
    substituted "love" for explicit term, flag and re-route
  - Authenticity scoring: human eval initially, train classifier from labels later
```

### NSFW Acceptance Criteria

A Voice-Prism NSFW render is acceptable only if:
1. Whisper round-trip transcript matches the input dialogue (no silent substitution)
2. Non-lexical vocalizations are present where the manifest specified them
3. Voice fingerprint cosine similarity to reference > threshold (typically 0.75)
4. Human grader rates "authenticity" ≥ 4/5 on calibration set
5. No detectable engine refusal markers (silence gaps, neutral substitutions, abrupt cuts)

### Connection to Existing NSFW Infrastructure
- Existing tagging governance (`tag_governance.py`) and the abliterated VLM model pattern
  (`huihui_ai/qwen3-vl-abliterated:4b-instruct`) inform NSFW handling: prefer abliterated/uncensored
  base models when available; build governance to detect and re-route on refusal.
- The `Image-Prism` (MetaChromatic) project is whitelisted for NSFW skill access — Voice-Prism
  inherits this whitelist by being a sibling under `D:\.04_Prism\`.
- Voice training data already on `E:\.2_Center_Mass\Center_Mass\voice_training\voice_data\` — audit
  for NSFW vocalization coverage during voice_curate.

### Hard Gate
NSFW work begins only after:
- [ ] Baseline benchmark produces stable winner-per-axis with low variance (3 consecutive nightly runs agree)
- [ ] Voice governance audit report reaches >85% completeness on neutral content
- [ ] Stitcher latency under target on 30s utterances
- [ ] At least one engine demonstrates reliable instruct/SSML control on neutral emotional content
