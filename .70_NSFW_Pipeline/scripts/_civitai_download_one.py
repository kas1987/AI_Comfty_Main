#!/usr/bin/env python3
"""Download one Civitai model version using MCP Authorization from ~/.cursor/mcp.json.

Usage:
  python _civitai_download_one.py --version-id 2884631 --dir DIR --out NAME.safetensors
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, build_opener, HTTPRedirectHandler


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001
        return None


def load_token() -> str:
    p = Path.home() / ".cursor" / "mcp.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    auth = d["mcpServers"]["civitai"]["headers"]["Authorization"]
    if auth.lower().startswith("bearer "):
        return auth.split(" ", 1)[1].strip()
    return auth.strip()


def signed_url(version_id: int, token: str) -> str:
    api = f"https://civitai.com/api/download/models/{version_id}"
    req = Request(
        api,
        headers={
            "Authorization": f"Bearer {token}",
            "User-Agent": "Mozilla/5.0 (compatible; local-downloader/1.0)",
        },
    )
    opener = build_opener(NoRedirect)
    try:
        opener.open(req, timeout=60)
    except HTTPError as e:
        if e.code in (301, 302, 303, 307, 308):
            loc = e.headers.get("Location")
            if not loc:
                raise RuntimeError(f"redirect {e.code} without Location") from e
            return loc
        body = e.read()[:300]
        raise RuntimeError(f"HTTP {e.code}: {body!r}") from e
    raise RuntimeError("expected redirect to signed download URL")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--version-id", type=int, required=True)
    ap.add_argument("--dir", type=Path, required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    args.dir.mkdir(parents=True, exist_ok=True)
    token = load_token()
    print(f"resolving version {args.version_id} ...", flush=True)
    url = signed_url(args.version_id, token)
    print(f"downloading -> {args.dir / args.out}", flush=True)
    cmd = [
        "aria2c",
        "--allow-overwrite=true",
        "--auto-file-renaming=false",
        "--continue=true",
        "--max-connection-per-server=8",
        "--split=8",
        "--min-split-size=8M",
        f"--dir={args.dir}",
        f"--out={args.out}",
        "--user-agent=Mozilla/5.0",
        url,
    ]
    r = subprocess.run(cmd)
    fp = args.dir / args.out
    if r.returncode != 0 or not fp.is_file() or fp.stat().st_size < 1_000_000:
        print("FAILED", r.returncode, "size", fp.stat().st_size if fp.exists() else None, file=sys.stderr)
        return 1
    print(f"OK {fp} ({fp.stat().st_size / 1e9:.2f} GB)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
