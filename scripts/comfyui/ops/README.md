# ComfyUI operations — canonical entrypoint

This repository has one ComfyUI code checkout: D:\.000_CUI\ComfyUI-Art.

- Art: `D:\.000_CUI\.00_Starter_BATs\Start_ComfyUI_Art.bat` (port 8188, opens a browser).
- Art headless: `D:\.000_CUI\.00_Starter_BATs\Start_ComfyUI_Art_Headless.bat` (port 8188, no browser). Installed logon task `000_CUI_ArtHeadlessDaemon` starts this path at sign-in; manage it with `Install_ComfyUI_Art_BootDaemon.ps1`.
- Audio: `D:\.000_CUI\.00_Starter_BATs\Start_ComfyUI_Audio.bat` (port 8187).
- Studio: `D:\.122_Studio_Lib\launchers\Start_ComfyUI_Studio.bat` (port 8190).
- LoRA Manager: Studio `:8190` or standalone `D:\.000_CUI\.00_Starter_BATs\Start_LoraManager_Standalone.bat` (`:8192`). Art `:8188` does not load this pack.
- Profile source and read-only check: `D:\.000_CUI\scripts\comfyui\profiles.py`; run `python D:\.000_CUI\scripts\comfyui\launch.py art --check` (use `audio` or `studio` for those profiles).
- Foreground start: `launch.py <profile>` with no extra flags. It opens a console and, for Art and Audio, a browser. Headless Art is `launch.py art --headless`.
- Guarded stop: `launch.py <profile> --stop`. A matching listener and empty readable queue are required; a new job can still arrive between the queue check and termination. Tailnet publishing is configured separately.
- Retired PowerShell operations scripts (17 files targeting the removed C:\.00_SynergyHub tree) were deleted 2026-11-22 along with `archive/legacy_ComfyUI_salvage/`. Inventory: D:\.000_CUI\archive\retired_2026-11-22\LEGACY_COMFYUI_SALVAGE_2026-11-22.csv.

Nothing in this repository targets C:\.00_SynergyHub any more. Manage this runtime only through the launchers above.
