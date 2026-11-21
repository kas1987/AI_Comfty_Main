# Orchestration Audit - 2026-04-24

Scope:
- `D:\.000_AI\CLAUDE.md`
- `D:\.000_AI\AGENTS.md`
- `D:\.000_AI\.claude\settings.local.json`
- `D:\.000_AI\_git\Image-Prism\CLAUDE.md`
- `D:\.000_AI\_git\Image-Prism\AGENTS.md`
- `D:\.000_AI\_git\Image-Prism\AGENT_QUICKSTART.md`
- `D:\.000_AI\_git\Image-Prism\AGENT_FILES_REFERENCE.md`
- `D:\.000_AI\_git\Image-Prism\ml-pipeline\agent_*.py`
- `D:\.000_AI\_git\Image-Prism\ml-pipeline\phase_agents.py`
- `D:\.000_AI\_git\Image-Prism\ml-pipeline\execute_phase*.py`

## Summary

The instruction layer is split into two different systems:

1. Root `D:\.000_AI` instructions describe the ComfyUI/model asset pipeline.
2. `_git\Image-Prism` instructions describe the MetaChromatic monorepo and Director MCP preflight.

The root `CLAUDE.md` and `AGENTS.md` are identical, which is acceptable for cross-tool compatibility, but there is no orchestration-specific entry point at the root. The Image-Prism multi-agent docs are useful but drifted from the current code and current path layout.

## Orchestration Level Map

| Level | Current artifact | Status | Notes |
|---|---|---|---|
| L0 workspace instructions | `D:\.000_AI\CLAUDE.md`, `AGENTS.md` | Partial | Correct for asset pipeline rules, but no orchestration command map. |
| L1 repo instructions | `_git\Image-Prism\CLAUDE.md`, `AGENTS.md` | Partial | Clear monorepo rules, but hardcoded stale root path. |
| L2 operator docs | `AGENT_QUICKSTART.md`, `AGENT_FILES_REFERENCE.md` | Drifted | Phase counts, durations, worker counts, and paths disagree with code. |
| L3 CLI bridge | `execute_phase_bridge.py`, `execute_phase.py` | Degraded | Bridge supports 6 phases; legacy help still says 1-5. DB path defaults are unsafe. |
| L4 dashboard | `agent_dashboard.py` | Degraded | Interactive UI blocks during phase execution, so status/pause are not truly live. |
| L5 agent implementations | `phase_agents.py` | Degraded | Dependency messages do not line up with registered queue names. |
| L6 support infra | `agent_support.py` | Partial | Compiles, but retry decorator references `asyncio` without module-level import. |
| L7 validation/scorecard | `execute_phase_bridge.py --scorecard` | Broken | Initializes an empty `AgentManager`, so the scorecard reports zero agents. |

## Findings

### P1 - Relative `models.db` opens the wrong database

Evidence:
- `ml-pipeline\agent_dashboard.py:31` defaults to `db_path="models.db"`.
- `ml-pipeline\agent_orchestrator.py:289` defaults to `db_path="models.db"`.
- `ml-pipeline\execute_phase_bridge.py:134` calls `create_phase_agents("models.db", support)`.

Observed smoke test:
- `python execute_phase_bridge.py --phase 1 --workers 1` created `D:\.000_AI\_git\Image-Prism\ml-pipeline\models.db` as an empty 0-byte SQLite file.
- The test artifact was removed.

Impact:
- Phase validation can pass against an empty local DB while ignoring the real pipeline DB at `D:\.000_AI\models.db`.

Recommended fix:
- Resolve DB paths from `Path(__file__).resolve()` and/or accept an explicit `--db-path`.
- For this workspace, default should be `Path(__file__).resolve().parents[2] / "models.db"` when running from `_git\Image-Prism\ml-pipeline`.

### P1 - Phase dependency messaging cannot work as documented

Evidence:
- `agent_dashboard.py:47-50` and `execute_phase_bridge.py:128-130` register queues named `phase1`, `phase2`, `phase3a`, etc.
- `phase_agents.py:599-609` creates agents named `phase1_validator`, `phase2_discovery`, `phase3a_priority`, etc.
- `phase_agents.py:278` looks up `self.agent_id`, so `phase3a_priority` has no registered queue.
- `phase_agents.py:214` sends discovery completion to `phase3a_agent`, which is also not registered.
- `phase_agents.py:211` defines `notify_discovery_complete()`, but `Phase2DiscoveryAgent.execute()` never calls it.

Impact:
- Phase 3a waits for a message that is never delivered to the right queue.
- Sequential phase execution can stall or skip dependent phases.

Recommended fix:
- Register queues using actual agent IDs.
- Send `discovery_complete` to `phase3a_priority`.
- Call `await self.notify_discovery_complete()` at the end of Phase 2 success.
- Add a small unit test for Phase 2 -> Phase 3a dependency delivery.

### P1 - Dashboard is not actually interactive while work runs

Evidence:
- `agent_dashboard.py:59-78` awaits `agent.execute()` inside `start_phase()`.
- CLI command handling also awaits `orchestrator.start_phase(target)`.

Impact:
- During long-running phases, the prompt is blocked. The operator cannot issue `status`, `pause`, `resume`, or `stop` until the phase returns.

Recommended fix:
- Store running tasks in `self.tasks[phase_name] = asyncio.create_task(agent.execute())`.
- Make `status`, `pause`, and `stop` inspect/control the task and agent state without awaiting completion.

### P2 - Scorecard reports zero agents

Evidence:
- `execute_phase_bridge.py --scorecard` imports `AgentManager`, constructs it, calls `initialize_all()`, and prints metrics without registering agents.

Observed smoke test:
- Output: `"total_agents": 0`, empty agents object, all totals zero.

Impact:
- The reliability scorecard is currently a false positive no-op.

Recommended fix:
- Either remove this path or register the same phase agents used by the bridge before calling `get_metrics_summary()`.

### P2 - Phase numbering is inconsistent

Evidence:
- `execute_phase_bridge.py` exposes phases 1-6.
- `execute_phase.py --help` still says `--phase` is `(1-5)`.
- `agent_orchestrator.py` has `AgentPhase.PHASE_5 = 6`, which names phase 6 as phase 5.
- Quickstart docs describe "Phase 5: Candidates" while the bridge lists "Phase 6: Candidates".

Impact:
- Operators can run the wrong phase or misunderstand capacity planning.

Recommended fix:
- Canonicalize to 6 visible phases:
  1. Validation
  2. Discovery
  3. Priority Fill
  4. Secondary Fill
  5. Overnight Batch
  6. Candidates
- Update enum names, help text, quickstart, and reference docs together.

### P2 - Retry decorator can fail when imported

Evidence:
- `agent_support.py:208` references `asyncio.iscoroutinefunction()`.
- `agent_support.py:175` references `asyncio.sleep()`.
- `asyncio` is only imported inside the `if __name__ == "__main__"` block.

Impact:
- Any imported use of `ErrorRecovery.with_retry()` can raise `NameError`.

Recommended fix:
- Add `import asyncio` at module top.
- Add a small async retry test.

### P2 - Image-Prism path docs are stale for this workspace

Evidence:
- `_git\Image-Prism\CLAUDE.md:3` says root is `D:\.04_Prism\Image-Prism`.
- `AGENT_QUICKSTART.md` and `AGENT_FILES_REFERENCE.md` repeat `d:\.04_Prism\Image-Prism`.
- Current audited path is `D:\.000_AI\_git\Image-Prism`.

Impact:
- Copy-pasted commands run in the wrong tree.

Recommended fix:
- Use relative paths in repo docs where possible.
- When absolute paths are required, mention both known workspace locations or document the current one.

## Verification Run

Commands run:

```powershell
python -m py_compile agent_orchestrator.py agent_support.py phase_agents.py agent_dashboard.py execute_phase_bridge.py execute_phase.py
python execute_phase_bridge.py --list
python execute_phase_bridge.py --phase 1 --workers 1
python execute_phase_bridge.py --scorecard
```

Results:
- Python compile passed.
- `--list` showed 6 phases.
- Phase 1 smoke test returned success but targeted an empty local DB due to the relative path issue.
- Scorecard returned zero agents.

## Next Fix Order

1. [x] Fix DB path resolution and add `--db-path`.
2. [x] Align queue registration and dependency message names.
3. [x] Make dashboard starts non-blocking with task tracking.
4. [x] Fix scorecard agent registration.
5. [ ] Canonicalize phase numbering across code and docs.
6. [x] Add module-level `import asyncio` in `agent_support.py`.
7. [ ] Update stale absolute paths in Image-Prism docs.

## Fix Pass - 2026-04-24 11:14

Files changed:
- `D:\.000_AI\_git\Image-Prism\ml-pipeline\agent_dashboard.py`
- `D:\.000_AI\_git\Image-Prism\ml-pipeline\agent_support.py`
- `D:\.000_AI\_git\Image-Prism\ml-pipeline\execute_phase.py`
- `D:\.000_AI\_git\Image-Prism\ml-pipeline\execute_phase_bridge.py`
- `D:\.000_AI\_git\Image-Prism\ml-pipeline\phase_agents.py`

Resolved:
- Phase bridge and dashboard now resolve the central DB as `D:\.000_AI\models.db` by default.
- `execute_phase_bridge.py` accepts `--db-path` for explicit overrides.
- Support queues now register the real agent IDs.
- Phase 2 now sends `discovery_complete` to `phase3a_priority`, and Phase 3a receives it.
- Scorecard now reports the six phase agents instead of an empty `AgentManager`.
- `agent_support.py` imports `asyncio` at module level.
- Phase 1 validation now supports `model_slug` as the slug column and reports real counts.
- Dashboard `start <phase>` now schedules background tasks so status remains usable during a run.
- Legacy `execute_phase.py` help now uses `--all` instead of the invalid `--phase all` example.

Verification:

```powershell
python -m py_compile agent_orchestrator.py agent_support.py phase_agents.py agent_dashboard.py execute_phase_bridge.py execute_phase.py
python execute_phase_bridge.py --phase 1 --workers 1
python execute_phase_bridge.py --scorecard
```

Observed:
- Compile passed.
- Phase 1 targeted `D:\.000_AI\models.db`.
- Phase 1 returned `3632` total slugs, `3632` valid slugs, `0` duplicates, `0` errors.
- No local `ml-pipeline\models.db` was created.
- Scorecard returned `total_agents: 6`.
- Dashboard task smoke test showed immediate `running` status and final `completed` status.
- Phase 2 -> Phase 3a message smoke test returned `phase3a_ready: True`.

Remaining next steps:
- Canonicalize the phase model across docs/code. The bridge has six phases; legacy `execute_phase.py` still has five scraper phases, and older docs call Candidates "Phase 5."
- Update stale absolute Image-Prism paths from `D:\.04_Prism\Image-Prism` to relative/current-path wording.
- Consider moving duplicated `AGENT_IDS` and `resolve_models_db()` into a shared helper module before this grows further.
