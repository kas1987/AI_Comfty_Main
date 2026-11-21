from __future__ import annotations

from pathlib import Path

from comfyui_harness.media_resolve import normalize_rel_path, resolve_media_file


def test_normalize_rel_path_slashes():
    assert normalize_rel_path(r"act_sweep\facial.png") == "act_sweep/facial.png"


def test_resolve_prefers_live_then_archive(tmp_path: Path):
    live = tmp_path / "live"
    archive = tmp_path / "archive"
    (archive / "act_sweep").mkdir(parents=True)
    (live).mkdir()
    target = archive / "act_sweep" / "a.png"
    target.write_bytes(b"png")
    found = resolve_media_file("act_sweep/a.png", live_root=live, archive_root=archive)
    assert found == target.resolve()
    # live wins
    live_hit = live / "act_sweep"
    live_hit.mkdir()
    live_file = live_hit / "a.png"
    live_file.write_bytes(b"live")
    found2 = resolve_media_file("act_sweep/a.png", live_root=live, archive_root=archive)
    assert found2 == live_file.resolve()
