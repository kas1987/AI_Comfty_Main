# AntiGravity Best Practices Alignment Plan

This document outlines the best practices and architectural patterns that AntiGravity must follow to stay aligned with the current Global and Project Orchestration Layer (OL) and existing Claude configurations.

> [!IMPORTANT]
> **Always use PLAN**: A structured implementation plan must be created or updated before any complex task execution. This ensures alignment with the 6-phase orchestration model and prevents architectural drift.
> **Automatic Execution**: Proceed with plan execution automatically after drafting, unless the task involves high-risk or destructive actions requiring explicit confirmation.

## 1. Global Orchestration Layer (OL)
The Global OL focuses on knowledge persistence and agent performance metrics.

- **Knowledge Flywheel**: Follow the `Learnings -> Patterns -> Citations` loop.
  - Extract learnings from sessions into `.agents/learnings/`.
  - Reference existing learnings (citations) to improve velocity and reduce decay.
  - Target positive `dK/dt` by reinforcing and reusing knowledge.
- **AO (Agent Orchestration) Metrics**: Monitor velocity, loop closure ratio, and citation density.
- **VEIL Compliance**: Adhere to rendering and safety standards established in the workspace.

## 2. Project Orchestration Layer (ML Pipeline)
The Project OL defines the execution model for the Image-Prism ML pipeline.

- **Phase-Based Execution**: Work is structured into 6 distinct phases:
  1. **Validation**: Integrity check of `models.db` and filesystem.
  2. **Discovery**: Identifying new models/galleries to scrape.
  3. **Priority Fill**: Downloading high-priority assets.
  4. **Secondary Fill**: Filling gaps in existing models.
  5. **Overnight Batch**: Long-running generation/processing tasks.
  6. **Candidates**: Final review and asset promotion.
- **Agent Orchestration**: Utilize the `AgentManager` and specific agents (Validator, Discovery, etc.) defined in `ml-pipeline`.
- **Authoritative Data Model**:
  - `D:\.000_AI\models.db` is the single source of truth for the database.
  - `<slug>_normalized.json` is the canonical metadata file per model.
  - `<slug>_<image>.txt` sidecars are the authoritative tags.
- **Ownership Matrix**: Respect the script-to-field ownership defined in `DATA_MODEL.md`.

## 3. Claude Alignment & Core Rules
Maintain parity with `CLAUDE.md` and `AGENTS.md` established patterns.

- **Checkpoint Routing**:
  - **PR23 (`ponyRealism_V23`)** is the DEFAULT.
  - **BSY XL** for F/G+ cup content only.
  - **CRP** for ethnicity-specific or LoRA work.
  - **PMP** for MENA/Latin archetypes.
- **Path Portability**:
  - Always use `Path(__file__).resolve().parent` for local paths.
  - Use `.anchor` to reconstruct cross-project paths from drive root.
  - **Single Backslash** for ComfyUI checkpoint names (e.g., `.01_Best\Model.safetensors`).
- **Versioning**: `grep VERSION` before setting version constants to avoid accidental seed rotation.
- **NSFW Rendering**: Follow `NSFW_LIQUID_RENDERING_BEST_PRACTICES.md` for prompt trajectory, landing zones, and physics weights.

## 4. Next Steps for AntiGravity
- [ ] Audit `ml-pipeline` scripts for path portability issues identified in `orchestration-audit-2026-04-24.md`.
- [ ] Ensure any new scripts follow the `Path(__file__)` pattern.
- [ ] Reference existing learnings in `.agents/learnings/` when performing related tasks.
- [ ] Maintain the `models.db` integrity by following the prescribed execution order.
