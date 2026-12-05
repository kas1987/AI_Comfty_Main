# ComfyUI operations — canonical entrypoint

This repository has one ComfyUI code checkout: D:\.000_CUI\ComfyUI-Art.

- Art: `D:\.000_CUI\.00_Starter_BATs\Start_ComfyUI_Art.bat` (port 8188, opens a browser).
- Headless Art: `D:\.000_CUI\.00_Starter_BATs\Start_ComfyUI_Art_Headless.bat` (port 8188, profile-aware readiness; no browser).
- Audio: `D:\.000_CUI\.00_Starter_BATs\Start_ComfyUI_Audio.bat` (port 8187).
- Studio: `D:\.117_Studio_Lib\launchers\Start_ComfyUI_Studio.bat` (port 8190).
- Profile source and read-only check: `D:\.000_CUI\scripts\comfyui\profiles.py`; run `python D:\.000_CUI\scripts\comfyui\launch.py art --check` (use `audio` or `studio` for those profiles).
- Headless start: `launch.py <profile> --ensure`. Starts are serialized and require a Router startup lease. Uncertain process state leaves the hold in place for recovery; Router status alone does not reserve the GPU.
- Guarded stop: `launch.py <profile> --stop`. A matching listener and empty readable queue are required; a new job can still arrive between the queue check and termination. Tailnet publishing is configured separately.
- Retired PowerShell operations scripts (17 files targeting the removed C:\.00_SynergyHub tree) were deleted 2026-11-22 along with `archive/legacy_ComfyUI_salvage/`. Inventory: D:\.000_CUI\archive\retired_2026-11-22\LEGACY_COMFYUI_SALVAGE_2026-11-22.csv.

Nothing in this repository targets C:\.00_SynergyHub any more. Manage this runtime only through the launchers above.
