#!/usr/bin/env python3
"""Matrix Seeding Hub — retired 2026-11-30.

The browser cockpit on :8791 is archived under
``archive/retired_2026-11-30_matrix-seeding-hub/``. Use pipeline CLIs instead.
See ``docs/retired/2026-11-30_matrix-seeding-hub.md``.
"""
from __future__ import annotations

import argparse
import sys

RETIRED_DOC = "docs/retired/2026-11-30_matrix-seeding-hub.md"
REPLACEMENTS = """
Matrix Seeding Hub (:8791) was retired.

Use instead:
  ComfyUI-Art     .00_Starter_BATs\\Start_ComfyUI_Art.bat  or  ensure_comfyui_art.py
  Matrix queue    .70_NSFW_Pipeline\\scripts\\run_focus_matrix.py
  Exercises       .70_NSFW_Pipeline\\scripts\\exercise_board.py  (create / expand / propose)
  Run sync        .70_NSFW_Pipeline\\scripts\\reconcile_miga_runs.py
  Atlas review    http://127.0.0.1:8000
  LoRA catalog    ComfyUI-Art/library/loras.json + lora_library.py

Archive: archive/retired_2026-11-30_matrix-seeding-hub/
Doc:      {doc}
"""


def cmd_serve(_args: argparse.Namespace) -> int:
    print(REPLACEMENTS.format(doc=RETIRED_DOC), file=sys.stderr)
    return 2


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Matrix Seeding Hub (retired — prints replacements and exits)"
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve", help="Retired; prints CLI replacements")
    s.add_argument("--port", type=int, default=8791)
    s.add_argument("--no-open", action="store_true")
    s.add_argument("--pane")
    s.add_argument("--exercise")
    s.set_defaults(func=cmd_serve)
    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())