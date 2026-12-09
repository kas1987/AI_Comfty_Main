"""Pull Civitai version metadata for a Krea-2 checkpoint weight."""

from __future__ import annotations

import argparse
from pathlib import Path

try:
    from scripts.sidecar import (
        DEFAULT_FP8_DIR,
        HUB_ROOT,
        META_MIRROR,
        CivitaiProvider,
        write_checkpoint_sidecar,
    )
except ImportError:
    from sidecar import (
        DEFAULT_FP8_DIR,
        HUB_ROOT,
        META_MIRROR,
        CivitaiProvider,
        write_checkpoint_sidecar,
    )

__all__ = ["HUB_ROOT", "DEFAULT_FP8_DIR", "META_MIRROR", "fetch_sidecar", "main"]


def fetch_sidecar(
    model_id: int,
    version_id: int,
    file_id: int,
    local_stem: str,
    dest_dir: Path,
    *,
    mirror_meta: bool = True,
    remote_filename: str = "",
) -> dict[str, Path]:
    """Fetch Civitai checkpoint sidecars via ``CivitaiProvider``."""
    provider = CivitaiProvider(
        model_id,
        version_id,
        file_id,
        remote_filename=remote_filename,
    )
    return write_checkpoint_sidecar(
        provider,
        local_stem,
        dest_dir,
        mirror_dir=META_MIRROR if mirror_meta else None,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-id", type=int, default=573152)
    parser.add_argument("--version-id", type=int, default=3112728)
    parser.add_argument("--file-id", type=int, default=2997637)
    parser.add_argument("--stem", default="lustify-v10-krea-turbo-fp8")
    parser.add_argument("--dest", type=Path, default=DEFAULT_FP8_DIR)
    parser.add_argument("--no-mirror", action="store_true")
    args = parser.parse_args()

    paths = fetch_sidecar(
        args.model_id,
        args.version_id,
        args.file_id,
        args.stem,
        args.dest,
        mirror_meta=not args.no_mirror,
    )
    for label, path in paths.items():
        print(f"{label}: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
