# Weekly hub maintenance — `D:\.000_CUI` (compat `D:\.000_AI`)

**Policy:** [`FOLDER_HUB_AUDIT.md`](FOLDER_HUB_AUDIT.md) · **HF ban:** [`HF_CACHE.md`](HF_CACHE.md)

Automated hygiene only — **no weight deletes**, no `Models/` lane changes.

## What runs

| Step | Script / command |
|------|------------------|
| Size snapshot | `scripts/measure_hub_folders.ps1` |
| Junk + backup retention | `scripts/prune_hub_caches.ps1` → `prune_backups.ps1` |
| HF ban probe | Fail log line if `HuggingFace/models--krea--Krea-2-Raw` exists |
| Governance gate | `python scripts/check_knowledge.py` |
| HF inventory | `hf cache scan` (when `hf` on PATH) |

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

- **Weekly:** run or verify the scheduled task ran; read the log tail if `check_knowledge` failed.
- **Session end** (DB writes): still use `backup_db.ps1` — not part of the weekly job unless you add it.
- **Before `hf download`:** read `HF_CACHE.md`; never fetch `krea/Krea-2-Raw`.

## Not in scope

- ComfyUI `input/` cleanup (requires Art stopped — do ad hoc).
- `Models/` shelf reviews (`refresh_model_index.py`, lane manifests).
- Git push (human or session close in [`AGENTS.md`](../AGENTS.md)).