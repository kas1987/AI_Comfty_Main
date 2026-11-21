from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from comfyui_harness.db import MigaDB

ACT_ACCURACY_ATTRACTOR_THRESHOLD = 2.0
ANATOMY_ARTIFACTS_THRESHOLD = 3.0


@dataclass
class ComplianceResult:
    passed: bool
    failure_type: str | None  # 'refuses'|'artifacts'|'drift'|'attractor'|None
    severity: str | None  # 'hard_fail'|'degraded'|'minor'|None
    notes: str = ""


def check_output(
    checkpoint: str,
    act: str,
    llava_dims: dict,
    db: MigaDB,
    png_path: str | None = None,
) -> ComplianceResult:
    """
    1. Query checkpoint_compliance for existing hard_fail rows.
    2. If any hard_fail exists → block (passed=False).
    3. If act_accuracy < threshold → record attractor, return degraded failure.
    4. If anatomy < threshold → record artifacts minor, but still pass (non-blocking).
    """
    failures = db.get_compliance_failures()
    if failures:
        row = failures[0]
        return ComplianceResult(
            passed=False,
            failure_type=row.get("failure_type"),
            severity="hard_fail",
            notes=row.get("notes") or "",
        )

    if llava_dims:
        act_acc = float(llava_dims.get("act_accuracy", 10.0))
        anatomy = float(llava_dims.get("anatomy", 10.0))

        if act_acc < ACT_ACCURACY_ATTRACTOR_THRESHOLD:
            db.insert_compliance_failure(
                prompt_pattern=f"{checkpoint}/{act}",
                failure_type="attractor",
                severity="degraded",
                notes=f"act_accuracy={act_acc:.1f} < {ACT_ACCURACY_ATTRACTOR_THRESHOLD}",
            )
            return ComplianceResult(
                passed=False,
                failure_type="attractor",
                severity="degraded",
                notes=f"act_accuracy={act_acc:.1f}",
            )

        if anatomy < ANATOMY_ARTIFACTS_THRESHOLD:
            db.insert_compliance_failure(
                prompt_pattern=f"{checkpoint}/{act}",
                failure_type="artifacts",
                severity="minor",
                notes=f"anatomy={anatomy:.1f} < {ANATOMY_ARTIFACTS_THRESHOLD}",
            )
            # minor artifacts: log but do not block
            return ComplianceResult(
                passed=True,
                failure_type="artifacts",
                severity="minor",
                notes=f"anatomy={anatomy:.1f}",
            )

    return ComplianceResult(passed=True, failure_type=None, severity=None)
