# Remote workstation access

This desktop is the private workstation host. Keep remote access on the Tailscale tailnet; do not expose SSH or ComfyUI through router port forwarding or Tailscale Funnel.

## Current host configuration

Configuration recorded 2026-10-29; host-side recheck 2026-11-29:

- KSPC is online at `100.127.67.65`; `sshd` is listening on that address at port 22.
- Tailscale Serve still maps the HTTPS root to `127.0.0.1:8188` (ComfyUI). Serve may also report TCP listeners on 8000 (Atlas); Matrix Hub `:8791` was retired 2026-11-30 — remove stale `tailscale serve` routes if still published.
- `KS-Lap` appeared online in desktop status, but `tailscale ping KS-Lap` timed out. The laptop's direct path and end-to-end SSH/ComfyUI access are therefore not currently verified.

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

- Start ComfyUI on the desktop with `D:\.000_CUI\.00_Starter_BATs\Start_ComfyUI_Art.bat`.
- Open `https://kspc.tail88a74b.ts.net` from the laptop while Tailscale is connected.
- The desktop's `ComfyUI` shortcut points to this maintained launcher.
- ComfyUI is available remotely only while its local process is running. Its output and model paths remain on the desktop.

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
