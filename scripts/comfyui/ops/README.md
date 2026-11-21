# ComfyUI operations — canonical entrypoint

This repository has one ComfyUI code checkout: D:\.000_AI\ComfyUI-Art.

- Images: D:\.000_AI\.00_Starter_BATs\Start_ComfyUI_Art.bat (port 8188, image whitelist, output D:\.000_AI_Studio_Lib\media\.01_StudioShoot). Opens a browser.
- Headless images: D:\.000_AI\.00_Starter_BATs\Start_ComfyUI_Art_Headless.bat (same bat argv, no browser). From WSL use the Art venv Python on D:\.000_AI\.00_Starter_BATs\ensure_comfyui_art.py. It probes first and does not start a second server.
- Voice, music, and lipsync: D:\.000_AI\.00_Starter_BATs\Start_ComfyUI_Audio.bat (port 8187, audio whitelist, output D:\.000_AI_Studio_Lib\media\.02_Audio).
- Studio from the starter folder: D:\.000_AI\.00_Starter_BATs\Start_ComfyUI_Studio.bat calls the Studio launcher below.
- Studio capture profile: D:\.000_AI_Studio_Lib\launchers\Start_ComfyUI_Studio.bat (port 8190; same checkout; output D:\.000_AI_Studio_Lib\media\.02_StudioOutbox).
- Retired PowerShell operations scripts were moved to D:\.000_AI\archive\legacy_ComfyUI_salvage\ops-scripts\ because they target the removed C:\.00_SynergyHub tree.

Do not use the archived scripts to install nodes, start services, or manage this runtime.
