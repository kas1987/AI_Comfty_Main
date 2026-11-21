"""Queue BSY official world cast boards in continent order."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MATRICES = [
    ROOT / "manual_analysis/matrices/bsy_pro_cast_na_official/MATRIX.json",
    ROOT / "manual_analysis/matrices/bsy_pro_cast_sa_official/MATRIX.json",
    ROOT / "manual_analysis/matrices/bsy_pro_cast_eu_official/MATRIX.json",
    ROOT / "manual_analysis/matrices/bsy_pro_cast_as_official/MATRIX.json",
    ROOT / "manual_analysis/matrices/bsy_pro_cast_af_official/MATRIX.json",
    ROOT / "manual_analysis/matrices/bsy_pro_cast_oc_official/MATRIX.json",
]


def main() -> int:
    skip_na = "--skip-na" in sys.argv
    rows = MATRICES[1:] if skip_na else MATRICES
    for matrix in rows:
        if not matrix.is_file():
            print(f"MISSING {matrix}", file=sys.stderr)
            return 1
        print(f"=== queue {matrix.parent.name} ===", flush=True)
        cmd = [
            sys.executable,
            str(ROOT / "scripts/run_focus_matrix.py"),
            "--matrix",
            str(matrix),
            "--queue",
            "--wait-ckpt",
        ]
        r = subprocess.run(cmd, cwd=str(ROOT))
        if r.returncode != 0:
            print(f"FAILED {matrix} rc={r.returncode}", file=sys.stderr)
            return r.returncode
    print("=== world cast drain complete ===", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
