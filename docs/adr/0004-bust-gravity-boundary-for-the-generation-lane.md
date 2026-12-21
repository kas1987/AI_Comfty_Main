# ADR 0004: Bust-gravity boundary: render inputs here, math in .101, ledger in .102

- **Status:** Accepted
- **Implementation:** Done (`scripts/audit_generation_boundary.py`, `scripts/calibration_run_spec.py`)
- **Verified by:** `python scripts/audit_generation_boundary.py --strict`, `python scripts/audit_adrs.py --strict`, `python scripts/check_knowledge.py`
- **Date:** 2026-12-19
- **Decision owners:** User + Agent (Gemini Math review, 2026-12-19; accepted 2026-12-21)
- **Supersedes:** None

## Context

The 2026-12-19 Gemini Math review touches three repositories at once. The
sibling ADR sets already drew two sides of the line:

- `D:\.101_Persona_Metadata_Atlas\docs\adr\0034-bust-gravity-scope-boundary-and-excluded-lanes.md`:
  `.101` owns the measurement math (ADR-0028–0033); audio/voice, ComfyUI graphs
  and the render spine, and browser dashboards are excluded from `.101`, and "a
  genuine need becomes an ADR in the owning repository".
- `D:\.102_Chromatic_Tele\.70_NSFW_Pipeline\docs\adr\0001-calibration-ledger-boundary.md`
  and `0006-bust-geometry-is-bucketed-by-pose.md`: `.102` owns the calibration
  ledger writer (`cui_realism_calibration.py` + `cui_realism_calibration.sql`),
  keeps calibration stills out of persona galleries, and buckets bust geometry
  by pose.

The owner of the render spine — ComfyUI-Art, the Krea-2 hosts, the saved graphs,
the seed and sampler recipe — is this repository, and it had no written
decision about any of it. The raw review notes sit untracked in `_per_Gemini/`
(seven extensionless files, 2026-12-19); they are source material, not a
contract.

As of 2026-12-21 the bust-gravity ADR-0034 file lives on Atlas branch
`feat/adr-0027-0034-implementation` and the T3 Atlas worktrees. See ADR 0002
for the colliding 0028–0034 numbers on `feat/ref-library-slug-link`.

## Decision

1. **This repository owns the render inputs.** Which checkpoint, LoRA stack,
   sampler, seed, framing, and cell render a calibration still (ADR 0002,
   ADR 0003), the saved graphs that do it, and the host table
   ([`MODEL_HOSTS.md`](../../MODEL_HOSTS.md)). It owns no measurement math and no
   calibration schema.
2. **No measurement or calibration tables, metrics, or thresholds are added
   here.** `.101` policy values are referenced by version, never copied; a
   `scripts/` file in this hub does not compute a bust metric.
3. **The store keeps one writer and one reader.** Writer: `.102`
   `.70_NSFW_Pipeline`. Reader: `.101`. This hub supplies runs. A new column is
   an ADR in `.102`; a moved threshold is an ADR in `.101` with a sweep row
   (`.101` ADR-0031).
4. **Generated stills never enter a persona gallery or a profile.** No character
   profile, no `image_file` row (`.102` ADR-0001); this hub does not prompt a
   calibration still from scraped persona measurements to match a real person.
5. **Excluded lanes, recorded so they are not re-litigated here.** Audio and
   voice (`.102` `.74_Voice_Vault`), browser dashboards, the Matrix CLI pipeline
   (`D:\.102_Chromatic_Tele\.70_NSFW_Pipeline\scripts\run_focus_matrix.py`), and
   Atlas Viewer (`.101`) are out of scope for this ADR set.
6. **The untracked `_per_Gemini/` notes are not a policy home.** A decision that
   comes from them lands as an ADR in the owning repository. Moving or deleting
   `_per_Gemini/` is the user's housekeeping call, not a decision of this ADR.

## Consequences

- Reading order for a bust-gravity change: `.101` ADR-0028–0034 (what is
  measured), `.102` `.70_NSFW_Pipeline` ADR-0001/0006/0008 (how the ledger stores
  it), then this hub's ADR 0002/0003 (how the still was rendered).
- A PR here that adds a metric, a threshold, or a table is redirected to `.101`
  or `.102` rather than absorbed.
- The hub's existing gates (`check_knowledge.py`, `check_pytest.py`,
  `check_hygiene.py`) stay in force. ADR 0004 adds
  `scripts/audit_generation_boundary.py` so a hub script that names a bust
  metric or copies a sibling threshold fails the generation-boundary check.

## Validation

- `python scripts/audit_adrs.py --strict`; `python scripts/check_knowledge.py`;
  `python scripts/check_pytest.py`;
  `python scripts/audit_generation_boundary.py --strict`.
- A review of any new PR touching this scope asks one question: does it change a
  render input, or a measurement? The second belongs in a sibling repository.
