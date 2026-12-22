# Remote workstation access

This desktop is the private workstation host. Keep remote access on the Tailscale tailnet; do not expose SSH or ComfyUI through router port forwarding or Tailscale Funnel.

## Current host configuration

Configuration recorded 2026-10-29; host-side recheck **2026-12-21**:

- **KSPC** (desktop) is online at `100.127.67.65`; `sshd` listens on that Tailscale address at port 22.
- Tailscale Serve maps **`https://kspc.tail88a74b.ts.net/`** → `http://127.0.0.1:8188` (ComfyUI). Atlas Viewer may also be published on **TCP 8000** (`http://kspc.tail88a74b.ts.net:8000/`). Matrix Hub `:8791` was retired 2026-11-30 — remove stale `tailscale serve` routes if still published.
- **KS-Lap** reaches the desktop over Tailscale (`tailscale ping` ~13 ms direct LAN as of 2026-12-21). SSH is **laptop → desktop only** (public key on KSPC).
- **Do not** open ComfyUI on `http://100.127.67.65:8188` from the laptop. Art binds to **loopback only**; the remote path is **HTTPS Serve**, not raw port 8188 on the tailnet IP.
- **Splash hang fix (2026-12-21):** Tailscale Serve sometimes forwards `Host: 127.0.0.1` while the browser sends `Origin: https://kspc….ts.net`. ComfyUI’s loopback CSRF middleware used to return **403** on API calls, leaving the UI on the Comfy splash screen. Launches via `scripts/comfyui/profiles.py` (and the User env var) set `COMFYUI_TRUST_TAILNET_SUFFIX=.tail88a74b.ts.net` so this tailnet's origins are allowed when the upstream Host is loopback. **Restart ComfyUI-Art** after pulling this change.

## Last end-to-end verification — 2026-10-29

- Desktop `kspc`: Tailscale IPv4 `100.127.67.65`.
- Laptop `ks-lap`: Tailscale IPv4 `100.85.54.9`, active with a direct LAN path to the desktop.
- Windows OpenSSH Server (`sshd`) runs automatically, listens on the desktop's Tailscale IPv4 address, accepts public keys, and has password authentication disabled.
- The laptop public key is installed in `C:\ProgramData\ssh\administrators_authorized_keys`; recent OpenSSH events show successful public-key sessions from `ks-lap`.
- Tailscale Serve exposes `https://kspc.tail88a74b.ts.net` to the tailnet and proxies to ComfyUI at `127.0.0.1:8188`. The endpoint returned HTTP 200 after ComfyUI was started.
- ComfyUI binds to loopback only. It is not listening on the LAN interface; Tailscale Serve is the remote path.

## Connect VS Code or VS Code Insiders from the laptop

1. Sign in to Tailscale on the laptop with the same tailnet account. Confirm `ks-lap` is online.
2. In the laptop's `~/.ssh/config`, add an alias using the private key that matches the `ks-lap-to-kspc` public key:

   ```sshconfig
   Host kspc
       HostName 100.127.67.65
       User kas41
       IdentityFile ~/.ssh/<private-key-matching-ks-lap-to-kspc>
       IdentitiesOnly yes
   ```

3. Verify from the laptop with `tailscale ping kspc` and `ssh kspc`.
4. Install Microsoft's **Remote - SSH** extension in VS Code and/or VS Code Insiders, then connect to the `kspc` SSH host and open the desired desktop folder.

Do not copy the private key to the desktop. Only its public key belongs in the desktop's authorized-keys file.

## Connect ComfyUI from the laptop

1. On the **desktop**: ComfyUI-Art must be listening on `127.0.0.1:8188` (`Start_ComfyUI_Art.bat` or the `000_CUI_ArtHeadlessDaemon` logon task). Tailscale Serve must point at that port (`Start_ComfyUI_Tailscale.ps1`, `Start_Remote_Review_Stack.ps1`, or the optional `Install_ComfyUI_Tailscale_OnLogon.ps1` scheduled task).
2. On the **laptop**: Tailscale logged into the **same account**, then open **`https://kspc.tail88a74b.ts.net/`** (note **https**, no `:8188`).
3. Quick verification on the laptop:

   ```powershell
   pwsh -File D:\.000_CUI\.00_Starter_BATs\Check_Remote_Comfy_Access.ps1
   ```

   Or: `python scripts/comfyui/remote.py --resolve-peer kspc` then `python scripts/comfyui/remote.py --check-url <that-url>`. (Add `--check-loopback-csrf` only when running on the desktop host itself.)

- ComfyUI is available remotely only while its local process is running on the desktop. Output and model paths stay on the desktop.

## Health checks

On the desktop:

```powershell
tailscale status
tailscale ping ks-lap
tailscale serve status
Test-NetConnection 100.127.67.65 -Port 22
Invoke-RestMethod https://kspc.tail88a74b.ts.net/system_stats
```

On the laptop, use `tailscale ping kspc`, `ssh kspc`, and open the ComfyUI HTTPS URL above. If SSH works but ComfyUI does not, check whether the ComfyUI process is running on the desktop before changing firewall or tailnet settings.
