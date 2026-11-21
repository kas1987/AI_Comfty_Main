from __future__ import annotations

import importlib.util
from pathlib import Path

_PROBE = Path(__file__).resolve().parents[2] / "scripts" / "atlas_source_probe.py"
_spec = importlib.util.spec_from_file_location("atlas_source_probe", _PROBE)
assert _spec and _spec.loader
probe = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(probe)


def test_write_intake_omits_teaching_case_table(tmp_path: Path) -> None:
    payload = {
        "captured_at": "2026-10-12T00:00:00+00:00",
        "performer_class": "studio_credited",
        "sources": {
            "boobpedia": {
                "http_status": 200,
                "url": "https://www.boobpedia.com/boobs/Example",
                "normalized": {
                    "height_cm": 173.0,
                    "aliases": ["Elena Rae", "Ada M."],
                },
                "raw_fields": {"height": "5 ft 8 in"},
            }
        },
        "conflicts": [
            {
                "field": "height_cm",
                "stability": "stable",
                "values": {"PROFILE": 172, "boobpedia": 173.0},
            }
        ],
        "cup_size_class_candidates": {"PROFILE": "F cup natural"},
    }
    _json_path, md_path = probe.write_intake("example_slug", payload, tmp_path)
    text = md_path.read_text(encoding="utf-8")
    assert "expected teaching case" not in text.lower()
    assert "| Height | 165 |" not in text
    assert "34DDD" not in text
    assert "F enhanced" not in text
    assert "peta_jensen" in text
    assert "Elena Rae" in text
    assert "not cleared for record merge" in text
    assert _json_path.is_file()
