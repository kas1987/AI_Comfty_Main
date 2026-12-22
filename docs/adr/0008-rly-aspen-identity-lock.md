# ADR 0008: RLY Aspen identity lock lives on the hub as a tracked recipe

- **Status:** Accepted
- **Implementation:** Done (`scripts/rly_identity_lock.py`, `docs/rly/aspen_identity_lock.json`)
- **Verified by:** `python scripts/rly_identity_lock.py validate`, `pytest scripts/hub_tests/test_rly_identity_lock.py`, `python scripts/audit_adrs.py --strict`. On a workstation the default validate also compares the live card, LoRA SHA-256, and `eye_metrics.json` trusted frames.
- **Date:** 2026-12-21
- **Decision owners:** User (auto-accept recommended) + Agent
- **Supersedes:** None

## Context

Setting up RLY Aspen means getting the same generated identity every time. The
runtime card already exists on the LoRA shelf at
`Models\loras\Krea2\characters\RLY_Thot\Aspen\character.json` (`rly.character.v2`,
trigger `rlyaspen`, LoRA SHA-256
`b82e79f299e69fa5f93391f14d73aefd36dbef8fc16f87be9a19439315b7b042`). That tree is
git-ignored, so a tracked hub contract cannot live there.

Measured 2026-12-21 from the live card and author folder:

- 10 author stills; trusted frontal frames `01.jpg`, `05.jpg`, `10.jpg`
  (palpebral symmetry ≥ 0.85, |yaw| ≤ 15°).
- Author-frame VLM consensus, still `unreviewed`: blonde long hair, green eyes,
  oval face, small natural teardrop bust.
- Veil LoRA bounds 0.6–0.85. Civitai card says Turbo strength 1.0.
- Photoshoot board `D:\.122_Studio_Lib\seeds\photoshoot\boards\aspen.json` asks
  for light blue eyes, reddish-blonde hair, and a large full bust.
- The 12-host Aspen sweep at
  `D:\.121_Studio_Media\.01_StudioShoot\nsfw\sweeps\2026-12\krea2_aspen_lock\`
  finished 16 of 24 stills, then stopped on a global Comfy interrupt during
  FinePorn V6 INT8. Host and strength are not graded.

ADR 0004 already places render inputs on this hub. ADR 0002–0003 pin calibration
renderers; they do not pin a character identity. Persona Metadata Atlas owns
real-performer profiles. Aspen is a generated RLY identity and has no `.101`
slug.

The SWOT for this scope: the author plates and card are a usable ground truth;
the missing piece is a tracked lock that consumers can validate without reading
git-ignored cards or inventing hair, eyes, or bust.

## Decision

1. **This hub owns the RLY Aspen identity lock.** The tracked record is
   `docs/rly/aspen_identity_lock.json`, schema
   `docs/rly/aspen_identity_lock.schema.json`, validator
   `scripts/rly_identity_lock.py`.
2. **Author plates are the face and body ground truth.** Trusted frames are the
   face lock. Hair, eyes, and bust come from the author-card consensus until a
   human review writes a new lock revision.
3. **Competing recipes stay listed as conflicts.** The photoshoot board (eyes,
   hair, bust, face, and 0.8 strength), veil strength bounds, Civitai 1.0, and
   the Aurora hang sentence do not silently override the lock.
4. **Host and LoRA strength stay unlocked** until the remaining host stills are
   graded. A missing pin is an unlocked field, not a default of 1.0.
5. **Aspen is not an Atlas Model Slug.** `.101` stays the real-performer
   catalog. Calibration hang sentences stay in the bust-gravity lane (ADR 0002)
   and do not rewrite Aspen's body lock.
6. **The live LoRA-shelf card remains a runtime sidecar.** On a workstation the
   default validator compares that card, the LoRA SHA-256, and trusted frames
   from `eye_metrics.json` when those files exist. CI validates the tracked lock
   and fixtures only (`--no-workstation` or a bare clone). This loop does not
   rewrite `character.json` or queue GPU stills.

## Grilling Decisions (Auto-Accepted)

- **Decision owners:** User (auto-accept recommended) + Agent
- **Q1 — Tracked home:** Keep the lock in this hub under `docs/rly/`. *Rationale:* ADR 0004 already owns render inputs here, and `Models/` is git-ignored. *Rejected:* Store the only copy on the LoRA shelf or in `.101`.
- **Q2 — Ground truth:** Author plates and trusted frames win. *Rationale:* They are the only local stills tied to the trained LoRA. *Rejected:* Photoshoot-board hair, eyes, or bust.
- **Q3 — Body lock:** Author-card small natural teardrop until human review. *Rationale:* Generated stills and the hang sentence already drifted large. *Rejected:* Import the Aurora hang sentence into the identity lock.
- **Q4 — Host and strength:** Leave both unlocked until the host sweep is graded. *Rationale:* 8 of 24 host stills are missing, and Civitai 1.0 disagrees with veil 0.6–0.85. *Rejected:* Pin GonzaLomo v50 or strength 1.0 from habit.
- **Q5 — Atlas boundary:** Aspen stays off `.101` Active Atlas. *Rationale:* Atlas Model Slugs are real performers. *Rejected:* Create an `aspen` Character Profile.
- **Q6 — Remaining GPU stills:** Do not queue them in this loop. *Rationale:* GPU spend is a hard stop for auto-accept. *Rejected:* Resume the interrupted sweep as part of ADR implementation.

## Consequences

- Boards and graphs that currently carry their own Aspen hair, eye, or bust
  clauses become consumers of the lock; they are not rewritten in this record.
- Completing the interrupted host sweep is a later GPU step, outside this
  decision's implementation.
- ADR 0009 extends the same lock schema to the rest of the lock-ready roster.
  ADR 0010 adds character profiles beside the lock.

## Validation

- `python scripts/rly_identity_lock.py validate`
- `python scripts/rly_identity_lock.py validate --no-workstation` (CI / bare clone)
- `pytest scripts/hub_tests/test_rly_identity_lock.py`
- `python scripts/audit_adrs.py --strict`

## Waves

- **Wave 1:** schema, tracked lock JSON, validator, hermetic tests.
- **Wave 2 (merge owner):** `docs/adr/README.md`,
  `docs/comfyui/GLOSSARY.md`, `AGENTS.md` pointer.
