# ADR 0038: Weekly hub maintenance adds read-only ADR, workflow, and allowlist audits

- **Status:** Proposed
- **Implementation:** In progress (`scripts/audit_comfy_allowlist.py` in flight; `scripts/weekly_hub_maintenance.ps1` not yet edited)
- **Verified by:** `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-21
- **Decision owners:** Not recorded (proposed during overnight orchestration 2026-12-21/22)
- **Supersedes:** None

## Context

`scripts/weekly_hub_maintenance.ps1` checks folder sizes, cache prune, HF
ban probe, `check_knowledge.py`, and `hf cache list`, but does not yet run:

- `scripts/audit_adrs.py --strict`
- `scripts/audit_workflows.py` (live if `:8188` responds, else `--offline`)
- a read-only diff of `ComfyUI-Art/custom_nodes/` against the Art, Audio,
  and Studio allowlists in `scripts/comfyui/profiles.py`.

## Decision

1. **Read-only audit hooks only.** Weekly maintenance logs verdict counts
   for ADRs, workflows (`--production --only-broken` and `--templates`), and
   custom-node allowlist drift without moving packs, copying plates, or
   deleting weights.
2. **Non-failing plate warnings.** Missing `LoadImage` demo plates on bench
   graphs are logged as informational counts, not weekly task failures.
3. **Live-when-up fallback.** Probe `http://127.0.0.1:8188/object_info`;
   fall back to `--offline` if ComfyUI-Art is stopped and record cache age.

## Consequences

- Surfaces governance and allowlist drift every Sunday at 03:00 with zero
  risk of unattended mutations.
- Keeps custom-node archival a human-approved step.

## Validation

- `python scripts/audit_adrs.py --strict`
- `python scripts/audit_workflows.py --offline`
- Planned: `python scripts/audit_comfy_allowlist.py --json` and its pytest.
