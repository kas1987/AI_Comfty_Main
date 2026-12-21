# D:\.000_CUI — agent spine (Cline optional)

**Primary harness today:** Cursor or T3 Code on `D:\.000_CUI`. Cline is optional; when used, follow the **same** spine — do not maintain a second playbook here.

## Read order

1. [`COMFYUI_HUB.md`](../COMFYUI_HUB.md) — ports, launchers  
2. [`docs/AGENT_SURFACE.md`](../docs/AGENT_SURFACE.md) — mutex, Art HTTP, printed CLIs  
3. [`AGENTS.md`](../AGENTS.md) — checkpoints, gotchas  
4. Task skills: [`.agents/skills/`](../.agents/skills/) (e.g. `repo-scaffold-dependency-evals`; gallery/lab skills moved to `D:\.102_Chromatic_Tele`)

## Stack facts

- Comfy **Art** `:8188` only (not Freefield unless named).  
- Matrix queue: **CLI** `D:\.102_Chromatic_Tele\.70_NSFW_Pipeline\scripts\run_focus_matrix.py` — Hub `:8791` **retired**; metadata lab split to `D:\.102_Chromatic_Tele`.  
- GPU: `python -m chromatic_router status` before Comfy vs VLM.  
- Atlas review: Viewer `:8000`.
- Decisions: `docs/adr/README.md` (hub ADRs; sibling `.101` measurement math and `.102` calibration ledger outrank on their subjects); gate: `python scripts/audit_adrs.py --strict`.

## Skills

Load the canonical `SKILL.md` under `.agents/skills/<name>/`. Ignore duplicated task rules in old Cline notes; the skill is SoT.