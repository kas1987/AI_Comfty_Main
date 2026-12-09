"""Thin CLI wrapper over scripts.hub_secrets (no stdout beyond the requested token)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_HUB_ROOT = Path(__file__).resolve().parent.parent
if str(_HUB_ROOT) not in sys.path:
    sys.path.insert(0, str(_HUB_ROOT))

from scripts.hub_secrets import DEFAULT_SURF_PATH, KINDS, resolve_token


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=KINDS)
    parser.add_argument(
        "--surf-path",
        type=Path,
        default=None,
        help=f"Path to Surf.xlsx (defaults to SURF_XLSX env var or {DEFAULT_SURF_PATH})",
    )
    args = parser.parse_args(argv)

    token = resolve_token(args.kind, surf_path=args.surf_path)
    if not token:
        return 1
    print(token)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
