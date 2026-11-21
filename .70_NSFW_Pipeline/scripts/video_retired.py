"""Wan video generation was retired 2026-10-28. See Models/VIDEO.md."""
import sys

NOTE = r"D:\.000_AI\Models\VIDEO.md"


def refuse_video() -> None:
    sys.exit(
        "Video generation is retired on this machine. "
        f"Still-image work continues. See {NOTE}"
    )
