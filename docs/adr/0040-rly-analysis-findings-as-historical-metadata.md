# ADR 0040: RLY analysis findings persist as historical per-character metadata

- **Status:** Accepted
- **Implementation:** Done (`docs/rly/analysis/`, `scripts/rly_analysis_history.py`, `apps/rly-hitl/`)
- **Verified by:** `python scripts/rly_analysis_history.py validate`, `pytest scripts/hub_tests/test_rly_analysis_history.py`, `cargo test --manifest-path apps/rly-hitl/server/Cargo.toml`, `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-21
- **Decision owners:** User (auto-accept recommended) + Agent
- **Supersedes:** None

## Context

On 2026-12-21 two agent teams scored the 78 active adult RLY cards for
bust direction. One pass read the shared-prompt baseline stills, then
micro and macro metadata. The other pass wrote holistic body hypotheses
in `docs/rly/population_alignment.json`. Family agreement was 39/78.
Those findings are useful for HITL, and they are easy to lose if they
stay in chat or overwrite canon.

ADR 0028 already requires a timestamped review file. ADR 0037 keeps the
HITL viewer read-only on profiles, with human notes in
`docs/rly/hitl_notes/{slug}.txt`. Neither record says how a later
per-character review should recover earlier analysis.

The roster app also has to treat media honestly. Measured 2026-12-21 on
the 78 adult cards: 28 first author plates named `01.jpg` are MP4 clips,
7 more cards have a later video plate, and Chelsea, Cora, Raegan, and
Steph have no author plates.

The first sidecars landed without a history module. Character files
copied finding bodies, the index named `population_alignment.json` as a
pass outside `analysis/passes/`, and the viewer still could not read
history.

## Decision

1. **Canon stays untouched.** Analysis never writes
   `docs/rly/profiles/`, author cards, identity locks, or
   `review_status`. A finding is a data point until a human signs the
   card through the existing CLI path.
2. **Each analysis run is an append-only pass.** Write
   `docs/rly/analysis/passes/YYYY-MM-DDTHHMM-{kind}.json` with schema
   `rly.analysis_pass.v1`. Include reviewer, sources, roster summary,
   and one finding object per adult slug. Do not edit an older pass.
3. **A history module owns rebuild and validate.**
   `scripts/rly_analysis_history.py` exposes `validate`, `rebuild`, and
   `show --slug`. Character sidecars are a projection of the pass files
   plus the population report. They are not a second source of truth.
4. **Each character keeps a history sidecar.** Write
   `docs/rly/analysis/characters/{slug}.json` with schema
   `rly.character_analysis_history.v1`. The file lists every pass that
   scored that slug, with a pointer back to the pass source. A later
   rebuild appends new passes. It does not delete earlier findings.
5. **The index is rebuildable.** `docs/rly/analysis/index.json` lists
   passes and character files. JSON is the source of truth.
6. **Keep the human channels separate.** Agent findings live in the
   analysis sidecars. Human notes stay in `docs/rly/hitl_notes/{slug}.txt`.
   The dated markdown review under `docs/rly/reviews/` remains the
   readable snapshot. The 2026-12-21T2311 bust-eval file is a bust
   snapshot, not an ADR 0028 five-profile lived-in review.
7. **Cross-team disagreement stays visible.** When two passes score the
   same card, store both findings and a `family_match` flag. Do not
   average them into one canon direction.
8. **The roster app reads history; it does not author it.** The profile
   payload includes the character sidecar when present. The viewer shows
   that history beside the live profile and keeps sniffing author media
   so a `.jpg` that is actually MP4 plays as video. The only viewer write
   remains `hitl_notes/{slug}.txt`.
9. **Adult cards only.** Under-21 archived cards stay out of new
   analysis passes.

## Grilling Decisions (Auto-Accepted)

- **Decision owners:** User (auto-accept recommended) + Agent
- **Q1 — History module:** Land `scripts/rly_analysis_history.py` as the
  deep module. *Rationale:* 81 JSON files without validate/rebuild scatter
  the contract. *Rejected:* keep the scratch writer as the only producer.
- **Q2 — Character sidecars:** Treat them as a rebuildable projection.
  *Rationale:* deletion test leaves findings reconstructable from the
  pass. *Rejected:* hand-edit 78 files as source of truth.
- **Q3 — Viewer:** Read history on the profile payload; do not add a
  write API. *Rationale:* ADR 0037 already limits writes to notes.
  *Rejected:* a thin second store inside the app.
- **Q4 — First-plate video count:** Record 28, measured 2026-12-21.
  *Rationale:* disk sniff of the 78 adult cards. *Rejected:* keep 29.

## Consequences

- A later reviewer can open one slug and see every prior estimate,
  including disagreement.
- Profile diffs stay clean. Analysis churn does not look like canon
  edits.
- Pass files can grow. Keep narratives short in the per-character
  history and leave the full roster dump in the pass file.
- Shared bust-render kernel work stays in proposed ADR 0041.

## Validation

- `python scripts/rly_analysis_history.py validate`
- `python scripts/rly_analysis_history.py rebuild`
- `pytest scripts/hub_tests/test_rly_analysis_history.py`
- `cargo test --manifest-path apps/rly-hitl/server/Cargo.toml`
- `python scripts/audit_adrs.py --strict`
- `python scripts/check_knowledge.py`
