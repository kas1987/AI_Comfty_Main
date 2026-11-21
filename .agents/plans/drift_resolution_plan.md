# Implementation Plan: Orchestration Drift Resolution

This plan addresses the remaining items from the `orchestration-audit-2026-04-24.md` to ensure system-wide consistency in the ML pipeline.

## Objectives
1.  **Path Portability**: Remove stale `D:\.04_Prism` references and replace them with relative paths or current workspace anchors.
2.  **Phase Canonicalization**: Align legacy scripts (`execute_phase.py`) and documentation with the 6-phase orchestration model.
3.  **Shared Helpers**: Extract duplicated agent logic into a reusable module.

## Proposed Changes

### Phase 1: Shared Helpers Refactor
- [ ] Create `D:\.000_AI\_git\Image-Prism\ml-pipeline\agent_utils.py`.
- [ ] Extract `resolve_models_db()` and `AGENT_IDS` / `PHASE_NAMES` into this module.
- [ ] Update `execute_phase_bridge.py`, `agent_dashboard.py`, and `phase_agents.py` to import from `agent_utils`.

### Phase 2: Phase Canonicalization
- [ ] Update `execute_phase.py` help text and internal phase mapping to support 6 phases.
- [ ] Update `agent_orchestrator.py` enums if any drift remains (e.g., `AgentPhase.PHASE_5` vs `6`).
- [ ] Align `AGENT_QUICKSTART.md` descriptions with the 6 phases.

### Phase 3: Path Portability (Documentation)
- [ ] Update `D:\.000_AI\_git\Image-Prism\CLAUDE.md`.
- [ ] Update `D:\.000_AI\_git\Image-Prism\AGENT_QUICKSTART.md`.
- [ ] Update `D:\.000_AI\_git\Image-Prism\AGENT_FILES_REFERENCE.md`.

## Verification Plan
1.  **Compilation Check**: Run `python -m py_compile` on all modified python scripts.
2.  **CLI Help Check**: Verify `python execute_phase.py --help` shows 6 phases.
3.  **Dry Run**: Execute `python execute_phase_bridge.py --list` to verify shared logic works.
