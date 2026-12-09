"""Pull Hugging Face model-card + file metadata for a Krea-2 DiT weight."""

from __future__ import annotations

import argparse
from pathlib import Path

try:
    from scripts.sidecar import (
        DEFAULT_FP8_DIR,
        HUB_ROOT,
        META_MIRROR,
        HuggingFaceProvider,
        write_checkpoint_sidecar,
    )
except ImportError:
    from sidecar import (
        DEFAULT_FP8_DIR,
        HUB_ROOT,
        META_MIRROR,
        HuggingFaceProvider,
        write_checkpoint_sidecar,
    )

__all__ = ["HUB_ROOT", "DEFAULT_FP8_DIR", "META_MIRROR", "fetch_sidecar", "main"]


def fetch_sidecar(
    repo_id: str,
    remote_file: str,
    local_stem: str,
    dest_dir: Path,
    *,
    mirror_meta: bool = True,
    download_readme_images: bool = False,
) -> dict[str, Path]:
    """Fetch Hugging Face checkpoint sidecars via ``HuggingFaceProvider``."""
    provider = HuggingFaceProvider(
        repo_id,
        remote_file,
        download_readme_images=download_readme_images,
    )
    return write_checkpoint_sidecar(
        provider,
        local_stem,
        dest_dir,
        mirror_dir=META_MIRROR if mirror_meta else None,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo_id", help="e.g. Raxephion/Krea2-Ronin-V1")
    parser.add_argument("remote_file", help="e.g. Ronin-V1-Fp8-UNET.safetensors")
    parser.add_argument("local_stem", help="e.g. Krea2-Ronin-V1-fp8")
    parser.add_argument(
        "--dest",
        type=Path,
        default=DEFAULT_FP8_DIR,
        help="Folder beside the .safetensors weight",
    )
    parser.add_argument("--images", action="store_true", help="Copy README sample images")
    parser.add_argument("--no-mirror", action="store_true", help="Skip NVFP/Meta mirror")
    args = parser.parse_args()

    try:
        paths = fetch_sidecar(
            args.repo_id,
            args.remote_file,
            args.local_stem,
            args.dest,
            mirror_meta=not args.no_mirror,
            download_readme_images=args.images,
        )
    except Exception as e:
        from huggingface_hub.utils import RepositoryNotFoundError

        if isinstance(e, RepositoryNotFoundError):
            print(f"ERROR: {e}")
            return 1
        raise

    for label, path in paths.items():
        print(f"{label}: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
