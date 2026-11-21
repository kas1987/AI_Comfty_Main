#!/usr/bin/env python3
"""Download Civitai Red T3/T4 shortlist LoRAs into family folders."""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

PIPE = Path(r"D:\.000_AI\.70_NSFW_Pipeline")
LORA_ROOT = PIPE / "models" / "loras"


def auth_headers() -> dict:
    h = {"User-Agent": "Mozilla/5.0 (compatible; NSFW-pipeline-scout/1.0)"}
    token = os.environ.get("CIVITAI_API_TOKEN") or os.environ.get("CIVITAI_API_KEY")
    if not token:
        mcp = Path.home() / ".cursor" / "mcp.json"
        if mcp.is_file():
            try:
                cfg = json.loads(mcp.read_text(encoding="utf-8"))
                auth = (
                    (cfg.get("mcpServers") or {})
                    .get("civitai", {})
                    .get("headers", {})
                    .get("Authorization", "")
                )
                if auth.lower().startswith("bearer "):
                    token = auth.split(" ", 1)[1].strip()
            except Exception:
                pass
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


UA = auth_headers()

# model_id -> list of (preferred_base_models, dest_subdir under loras/)
# Prefer exact family match; fall back through list.
TARGETS = [
    # Pony + dual packs
    (482827, ["Pony", "Illustrious"], "dual_dp"),  # special: save both
    (938371, ["Pony", "Illustrious"], "dual_mp"),
    (482233, ["Pony", "Illustrious"], "dual_gang"),
    (941143, ["Pony", "Illustrious"], "dual_dap"),
    (609055, ["Pony"], "Pony/acts"),
    (764808, ["Pony"], "Pony/acts"),
    (649869, ["Pony"], "Pony/acts"),
    (575593, ["Pony", "Illustrious"], "dual_hentai_gang"),
    (538203, ["Pony"], "Pony/acts"),
    (471630, ["Pony", "Illustrious"], "dual_dp_below"),
    (89125, ["Pony"], "Pony/acts"),
    (1609499, ["Pony"], "Pony/acts"),
    (768956, ["Pony"], "Pony/acts"),
    (849473, ["Pony"], "Pony/fluid"),
    # Illustrious-focused
    (1442763, ["Illustrious"], "Illustrious/acts"),
    (1383577, ["Illustrious"], "Illustrious/acts"),
    (1185033, ["Illustrious", "Pony"], "dual_nm_dap"),
    (1348933, ["Illustrious"], "Illustrious/acts"),
    (1452056, ["Illustrious"], "Illustrious/acts"),
    (2033429, ["Illustrious"], "Illustrious/acts"),
    (2028227, ["Illustrious"], "Illustrious/acts"),
    # SDXL
    (2213910, ["SDXL 1.0", "Illustrious"], "dual_nelson_dp"),
    (361752, ["SDXL 1.0"], "SDXL"),
    (1523721, ["SDXL 1.0"], "SDXL"),
]

FAMILY_DIR = {
    "Pony": "Pony/acts",
    "Illustrious": "Illustrious/acts",
    "SDXL 1.0": "SDXL",
    "Anima": "Illustrious/acts",
}


def get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())


def safe_name(s: str) -> str:
    s = re.sub(r"[^\w.\-]+", "_", s.strip())
    return s.strip("_")[:120] or "lora"


def pick_versions(model: dict, bases: list[str]) -> list[tuple[str, dict]]:
    """Return [(base, version), ...] for requested bases (latest matching each)."""
    vers = model.get("modelVersions") or []
    out: list[tuple[str, dict]] = []
    for want in bases:
        match = next((v for v in vers if v.get("baseModel") == want), None)
        if match:
            out.append((want, match))
    if not out and vers:
        # fallback latest
        out.append((vers[0].get("baseModel") or "Other", vers[0]))
    return out


def dest_for(base: str, hint: str) -> Path:
    if hint.startswith("dual_"):
        return LORA_ROOT / FAMILY_DIR.get(base, "Other")
    if hint.startswith("Pony/") or hint.startswith("Illustrious/") or hint.startswith("SDXL"):
        # hint may be family default; for dual we override
        if base in FAMILY_DIR:
            # keep acts vs fluid from hint when pony
            if hint.endswith("/fluid") and base == "Pony":
                return LORA_ROOT / "Pony" / "fluid"
            return LORA_ROOT / FAMILY_DIR[base] if "acts" in hint or hint == "SDXL" else LORA_ROOT / hint
        return LORA_ROOT / hint
    return LORA_ROOT / FAMILY_DIR.get(base, "Other")


def download_version(model_id: int, model_name: str, base: str, version: dict, dest_dir: Path) -> dict:
    vid = version["id"]
    files = version.get("files") or []
    primary = next((f for f in files if f.get("primary")), None) or (files[0] if files else None)
    if not primary:
        return {"ok": False, "error": "no files", "model_id": model_id, "version_id": vid}

    fname = primary.get("name") or f"{safe_name(model_name)}_{vid}.safetensors"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / fname
    if dest.exists() and dest.stat().st_size > 10_000:
        return {
            "ok": True,
            "skipped": True,
            "path": str(dest),
            "model_id": model_id,
            "version_id": vid,
            "base": base,
            "bytes": dest.stat().st_size,
        }

    url = f"https://civitai.com/api/download/models/{vid}"
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            # Content-Disposition may rename
            cd = r.headers.get("Content-Disposition") or ""
            m = re.search(r'filename="?([^";]+)"?', cd)
            if m:
                dest = dest_dir / m.group(1)
            data = r.read()
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")[:300]
        return {
            "ok": False,
            "error": f"HTTP {e.code}: {body}",
            "model_id": model_id,
            "version_id": vid,
            "base": base,
            "url": url,
        }

    if len(data) < 10_000:
        return {
            "ok": False,
            "error": f"file too small ({len(data)} bytes) — may need API token for Red",
            "model_id": model_id,
            "version_id": vid,
            "base": base,
        }

    dest.write_bytes(data)
    return {
        "ok": True,
        "skipped": False,
        "path": str(dest),
        "model_id": model_id,
        "version_id": vid,
        "base": base,
        "bytes": len(data),
        "name": model_name,
    }


def main() -> int:
    results = []
    for model_id, bases, hint in TARGETS:
        print(f"\n=== model {model_id} bases={bases}")
        try:
            model = get_json(f"https://civitai.com/api/v1/models/{model_id}")
        except Exception as e:
            print("  FAIL fetch", e)
            results.append({"ok": False, "model_id": model_id, "error": str(e)})
            continue
        name = model.get("name") or str(model_id)
        for base, ver in pick_versions(model, bases):
            dest_dir = dest_for(base, hint)
            # normalize dual hint destinations
            if hint.startswith("dual_"):
                dest_dir = LORA_ROOT / FAMILY_DIR.get(base, "Other")
                if base == "Pony" and "fluid" in name.lower():
                    dest_dir = LORA_ROOT / "Pony" / "fluid"
                elif base == "Pony":
                    dest_dir = LORA_ROOT / "Pony" / "acts"
                elif base == "Illustrious":
                    dest_dir = LORA_ROOT / "Illustrious" / "acts"
                elif base == "SDXL 1.0":
                    dest_dir = LORA_ROOT / "SDXL"
            print(f"  -> {base} ver={ver.get('id')} {ver.get('name')} => {dest_dir}")
            row = download_version(model_id, name, base, ver, dest_dir)
            results.append(row)
            if row.get("ok"):
                mb = row["bytes"] / (1024 * 1024)
                flag = "skip" if row.get("skipped") else "ok"
                print(f"     [{flag}] {row['path']} ({mb:.1f} MB)")
            else:
                print(f"     FAIL {row.get('error')}")

    out = PIPE / "scripts" / "nsfw_t34_civitai_download_log.json"
    ok = sum(1 for r in results if r.get("ok"))
    fail = [r for r in results if not r.get("ok")]
    out.write_text(
        json.dumps(
            {
                "ok_count": ok,
                "fail_count": len(fail),
                "results": results,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"\nDone: {ok} ok, {len(fail)} fail -> {out}")
    return 1 if fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
