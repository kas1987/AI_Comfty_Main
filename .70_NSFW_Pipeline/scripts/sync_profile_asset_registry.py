"""Reconcile one Atlas profile's durable asset manifest with gallery DB projection."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PIPELINE_ROOT = Path(__file__).resolve().parents[1]
if str(PIPELINE_ROOT) not in sys.path:
    sys.path.insert(0, str(PIPELINE_ROOT))

from comfyui_harness.gallery_observations import DEFAULT_DB, sync_asset_registry


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--slug", required=True)
    parser.add_argument("--atlas-root", type=Path, default=Path(r"D:\.101_Persona_Metadata_Atlas"))
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--apply", action="store_true", help="write the rebuildable SQLite projection; default is read-only")
    args = parser.parse_args(argv)
    try:
        report = sync_asset_registry(
            args.slug, db_path=args.db, atlas_root=args.atlas_root, apply=args.apply
        )
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    report.pop("actions", None)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
