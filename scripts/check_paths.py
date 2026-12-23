#!/usr/bin/env python3
"""Check that live ComfyUI resource directories exist.

Paths are resolved from this file via ``Path(__file__).resolve().parents[1]``.
The 2026-12-23 rewrite dropped retired workflow locations that no longer exist
on disk and are not part of the live Art runtime:

* ``D:\\.04_Prism\\Image-Prism\\apps\\metachromatic\\comfy\\workflows``
* ``D:\\.04_Prism\\Image-Prism\\docs\\workflows``
* ``D:\\.04_Prism\\TTS-Qwen\\workflows``
* ``D:\\.01_Downloads\\.01_ComftyUI_Outputs\\Workflows``
* ``D:\\Fusion Core\\resources\\workflows``
* ``D:\\.000_CUI\\workflows``

Live workflow graphs live under ``ComfyUI-Art/user/default/workflows``.
``Models/checkpoints``, ``Models/clip``, and ``Models/controlnet`` remain
declared because the directories exist even when a shelf is empty by design.

Default behaviour: print a report and **exit 0** even when some declared paths
are missing, so a casual run stays informational. ``--strict`` exits 1 when any
declared path is missing.

Usage:
    python scripts/check_paths.py
    python scripts/check_paths.py --strict
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

MODEL_SHELVES = (
    "checkpoints",
    "loras",
    "vae",
    "clip",
    "text_encoders",
    "controlnet",
    "upscale_models",
    "ipadapter",
    "facerestore_models",
    "insightface",
    "diffusion_models",
    "embeddings",
    "sams",
)


def declared_paths(repo_root: Path | None = None) -> dict[str, dict[str, Path] | list[Path]]:
    """Return the live directories this hub expects to exist."""
    root = repo_root or REPO_ROOT
    models = root / "Models"
    return {
        "models": {name: models / name for name in MODEL_SHELVES},
        "runtime": {
            "art_root": root / "ComfyUI-Art",
            "art_input": root / "ComfyUI-Art" / "input",
            "art_workflows": root / "ComfyUI-Art" / "user" / "default" / "workflows",
        },
    }


def iter_declared(config: dict[str, dict[str, Path] | list[Path]]) -> list[tuple[str, Path]]:
    rows: list[tuple[str, Path]] = []
    for category, paths in config.items():
        if isinstance(paths, dict):
            for name, path in paths.items():
                rows.append((f"{category}/{name}", path))
        else:
            for path in paths:
                rows.append((category, path))
    return rows


def check_paths(
    config: dict[str, dict[str, Path] | list[Path]] | None = None,
) -> tuple[list[tuple[str, Path]], list[tuple[str, Path]]]:
    """Return (accessible, missing) declared path rows."""
    accessible: list[tuple[str, Path]] = []
    missing: list[tuple[str, Path]] = []
    for label, path in iter_declared(config or declared_paths()):
        if path.exists():
            accessible.append((label, path))
        else:
            missing.append((label, path))
    return accessible, missing


def format_report(
    accessible: list[tuple[str, Path]], missing: list[tuple[str, Path]]
) -> str:
    lines = ["CHECKING COMFYUI RESOURCE PATHS", ""]
    for label, path in accessible:
        lines.append(f"OK {label}: {path}")
    for label, path in missing:
        lines.append(f"MISSING {label}: {path}")
    lines.append("")
    lines.append(f"Accessible: {len(accessible)}")
    lines.append(f"Missing: {len(missing)}")
    if missing:
        lines.append("")
        lines.append("Missing paths:")
        for _label, path in missing:
            lines.append(f"  - {path}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--strict",
        action="store_true",
        help="exit 1 if any declared path is missing (default: report only, exit 0)",
    )
    parser.add_argument(
        "--repo-root",
        default=str(REPO_ROOT),
        help=argparse.SUPPRESS,
    )
    args = parser.parse_args(argv)
    accessible, missing = check_paths(declared_paths(Path(args.repo_root)))
    print(format_report(accessible, missing))
    if args.strict and missing:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
