from __future__ import annotations

import json
import sys
from pathlib import Path

_PIPELINE = Path(__file__).resolve().parents[2]
_SCRIPTS = _PIPELINE / "scripts"
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from run_focus_matrix import build_spec, load_matrix, phase_by_id  # noqa: E402

MATRIX = _PIPELINE / "manual_analysis" / "matrices" / "eth_strip_focus" / "MATRIX.json"


def test_matrix_loads_and_builds_l0():
    m = load_matrix(MATRIX)
    assert m["id"] == "eth_strip_focus"
    phase = phase_by_id(m, "L0_eth")
    spec = build_spec(m, phase)
    assert spec.axis_name == "subject"
    assert len(spec.axis_values) == 6
    assert "pendulous" not in phase["act"]
    assert spec.seed == 42100
    assert "swedish woman" in spec.axis_values[0]


def test_l1_adds_breast_token():
    m = load_matrix(MATRIX)
    phase = phase_by_id(m, "L1_pendulous")
    assert "pendulous breasts" in phase["act"]
    spec = build_spec(m, phase)
    assert spec.as_exercise is True
