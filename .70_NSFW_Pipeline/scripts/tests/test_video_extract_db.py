import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from video_extract_db import connect, format_show, height_label, scan_atlas, write_scan


def test_height_label_reads_the_filename():
    assert height_label("clip (2160).mp4") == "2160"
    assert height_label("lg_prime_cups_12_4k.mp4") == "2160"
    assert height_label("clip (1080).mp4") == "1080"
    assert height_label("clip.mp4") == "unknown"


def test_scan_records_open_steps(tmp_path: Path):
    atlas = tmp_path / "atlas"
    slug = atlas / "ada"
    source = slug / "Video" / "source"
    source.mkdir(parents=True)
    (source / "scene (2160).mp4").write_bytes(b"video")
    (source / "other (1080).mp4").write_bytes(b"video")
    extract = slug / "Video" / "extract" / "scene"
    extract.mkdir(parents=True)
    (extract / "FRAMES.json").write_text(json.dumps({
        "source": "scene (2160).mp4",
        "method": "sample",
        "frame_count": 2,
        "frames": [],
    }), encoding="utf-8")
    fluid = slug / "Video" / "extract" / "scene_fluid"
    fluid.mkdir()
    (fluid / "f_0001.jpg").write_bytes(b"jpg")
    parse = slug / "Video" / "parse" / "scene"
    parse.mkdir(parents=True)
    (parse / "PARSE.json").write_text(json.dumps({
        "video": "scene (2160).mp4",
        "frame_count": 2,
        "frames": [
            {"vlm": {"bucket": "face"}},
            {"vlm": {"bucket": "act"}},
        ],
    }), encoding="utf-8")

    scanned = scan_atlas(atlas)
    assert scanned["profiles"][0]["slug"] == "ada"
    assert scanned["profiles"][0]["parsed_count"] == 1
    assert scanned["profiles"][0]["next_step"] == "1 source file(s) not extracted"
    by_name = {row["source_name"]: row for row in scanned["sources"]}
    assert by_name["scene (2160).mp4"]["stage"] == "parsed"
    assert by_name["scene (2160).mp4"]["vlm_face"] == 1
    assert by_name["other (1080).mp4"]["stage"] == "source"
    assert scanned["piles"][0]["kind"] == "fluid"

    conn = connect(tmp_path / "video_extract.db")
    write_scan(conn, atlas, scanned)
    text = format_show(conn, "ada")
    assert "[parsed]" in text
    assert "[source]" in text
    assert "pile:fluid" in text
