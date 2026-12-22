# Weekly hub maintenance — `D:\.000_CUI`

**Policy:** [`FOLDER_HUB_AUDIT.md`](FOLDER_HUB_AUDIT.md) · **HF ban:** [`HF_CACHE.md`](HF_CACHE.md)

Automated hygiene only — **no weight deletes**, no `Models/` lane changes.

## What runs

| Step | Script / command |
|------|------------------|
| Size snapshot | `scripts/measure_hub_folders.ps1` |
| Junk + backup retention | `scripts/prune_hub_caches.ps1` → `prune_backups.ps1` |
| HF ban probe | Fail log line if `HuggingFace/models--krea--Krea-2-Raw` exists |
| Governance gate | `python scripts/check_knowledge.py` |
| ADR hygiene (read-only) | `python scripts/audit_adrs.py --strict` — log output; WARN on nonzero. Proposed warnings are not a hard fail unless the script exits nonzero |
| Workflow audit (read-only) | Probe `http://127.0.0.1:8188/object_info`; live `python scripts/audit_workflows.py --production --only-broken` and `--templates`, else `--offline` (log cache age). A live audit may refresh the gitignored `scripts/artifacts/comfy_object_info.json` cache. Missing `LoadImage` demo plates are informational, not weekly failures |
| Allowlist drift (read-only) | `python scripts/audit_comfy_allowlist.py --json` — logs pack classification; does not move or archive packs |
| HF inventory | `hf cache list` (when `hf` on PATH) |

**Log:** `logs/weekly_hub_maintenance.log` (git-ignored via `logs/`).

## Run manually

```bat
.00_Starter_BATs\Run_Weekly_Hub_Maintenance.bat
```

```powershell
pwsh -File scripts/weekly_hub_maintenance.ps1
```

## Schedule (Windows)

Default: **Sunday 03:00** local.

```powershell
powershell -ExecutionPolicy Bypass -File .00_Starter_BATs\Install_Weekly_Hub_Maintenance.ps1
# Optional: -Day Monday -At "02:30"
```

Task name: `000_AI_WeeklyHubMaintenance`  
Remove: `Unregister-ScheduledTask -TaskName 000_AI_WeeklyHubMaintenance -Confirm:$false`

## Agents

- **Weekly:** run or verify the scheduled task ran; read the log tail if `check_knowledge` failed or an ADR/workflow/allowlist audit logged `WARN`. Missing `LoadImage` demo plates are `INFO`, not a weekly failure.
- **Session end** (DB writes): still use `backup_db.ps1` — not part of the weekly job unless you add it.
- **Before `hf download`:** read `HF_CACHE.md`; never fetch `krea/Krea-2-Raw`.

## Not in scope

- ComfyUI `input/` cleanup (requires Art stopped — do ad hoc).
- `Models/` shelf reviews (`refresh_model_index.py`, lane manifests).
- Git push (human or session close in [`AGENTS.md`](../AGENTS.md)).