import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from face_folder_label import apply_face_gate, caption_line, parse_label


def test_face_lock_drops_when_the_face_is_small():
    label = {
        "folder": "face_lock",
        "shot": "full body",
        "view": "looking at viewer",
        "pose": "standing",
        "clothing": "nude",
        "setting": "indoors",
        "eyes_open": True,
        "partner": False,
        "penis_visible": False,
    }
    gated = apply_face_gate(label, {"faces": 1, "area": 0.02, "det": 0.9})
    assert gated["folder"] == "solo_body"


def test_face_lock_keeps_a_single_large_face():
    label = {
        "folder": "face_lock",
        "shot": "close-up",
        "view": "looking at viewer",
        "pose": "",
        "clothing": "nude",
        "setting": "indoors",
        "eyes_open": True,
        "partner": False,
        "penis_visible": False,
    }
    gated = apply_face_gate(label, {"faces": 1, "area": 0.12, "det": 0.9})
    assert gated["folder"] == "face_lock"
    line = caption_line("kira queen", gated)
    assert line.startswith("kira queen, 1girl, close-up, looking at viewer")
    assert "1boy" not in line


def test_partner_act_adds_partner_tokens():
    text = """```json
{"folder":"act","shot":"upper body","view":"looking at viewer","pose":"oral","clothing":"nude","setting":"indoors","eyes_open":true,"partner":true,"penis_visible":true}
```"""
    label = parse_label(text)
    assert label["folder"] == "act"
    line = caption_line("kira queen", label)
    assert "1boy, penis" in line
