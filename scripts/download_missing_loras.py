"""Download missing LoRAs: AmateurStyle_v3_PONY_REALISM and Super_Skin_Detailer_By_Stable_Yogi_PD0_V1."""

import os, sys, urllib.request, urllib.error
from pathlib import Path

API_TOKEN = os.environ.get("CIVITAI_API_TOKEN", "")
if not API_TOKEN:
    print("ERROR: Set CIVITAI_API_TOKEN environment variable first.")
    print("  1. Go to https://civitai.com/user/account")
    print("  2. Create an API key under 'API Keys'")
    print("  3. Run:  $env:CIVITAI_API_TOKEN='your_key_here'  (PowerShell)")
    print("  4. Re-run this script")
    sys.exit(1)

DOWNLOADS = [
    {
        "name": "AmateurStyle_v3_PONY_REALISM.safetensors",
        "url": "https://civitai.com/api/download/models/1359711",
        "dest": Path(
            "D:/.000_CUI/Models/loras/Pony/realism/AmateurStyle_v3_PONY_REALISM.safetensors"
        ),
        "size_mb": 325,
    },
    {
        "name": "Super_Skin_Detailer_By_Stable_Yogi_PD0_V1.safetensors",
        "url": "https://civitai.com/api/download/models/1089573",
        "dest": Path(
            "D:/.000_CUI/Models/loras/Pony/skin/Super_Skin_Detailer_By_Stable_Yogi_PD0_V1.safetensors"
        ),
        "size_mb": 435,
    },
]


def download(item):
    dest = item["dest"]
    if dest.exists():
        print(f"  SKIP (already exists): {dest.name}")
        return True
    dest.parent.mkdir(parents=True, exist_ok=True)
    url = f"{item['url']}?token={API_TOKEN}"
    print(f"  Downloading {item['name']} (~{item['size_mb']}MB)...")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=300) as resp, open(dest, "wb") as f:
            total = int(resp.headers.get("Content-Length", 0))
            downloaded = 0
            block = 1024 * 256
            while True:
                chunk = resp.read(block)
                if not chunk:
                    break
                f.write(chunk)
                downloaded += len(chunk)
                if total:
                    pct = 100 * downloaded // total
                    print(
                        f"\r    {pct}% ({downloaded / 1e6:.1f}MB / {total / 1e6:.1f}MB)",
                        end="",
                        flush=True,
                    )
        print(f"\n  DONE: {dest}")
        return True
    except urllib.error.HTTPError as e:
        print(f"\n  ERROR {e.code}: {e.reason}")
        if e.code == 401:
            print("  -> Token invalid or missing NSFW permission")
        elif e.code == 404:
            print("  -> Model not found (may require Patreon access)")
        if dest.exists():
            dest.unlink()
        return False
    except Exception as e:
        print(f"\n  ERROR: {e}")
        if dest.exists():
            dest.unlink()
        return False


print("Downloading missing LoRAs...\n")
ok = 0
for item in DOWNLOADS:
    print(f"[{item['name']}]")
    if download(item):
        ok += 1
    print()

print(f"Done: {ok}/{len(DOWNLOADS)} downloaded")
if ok == len(DOWNLOADS):
    print("\nAll LoRAs restored. Restart ComfyUI to pick them up.")
