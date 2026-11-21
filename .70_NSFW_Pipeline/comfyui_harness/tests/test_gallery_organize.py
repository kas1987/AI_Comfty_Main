"""Tests for exact SHA gallery dedupe / archive + staged pools."""
from __future__ import annotations

import sqlite3
from pathlib import Path

import comfyui_harness.gallery_observations as gallery_obs
import comfyui_harness.gallery_waves as gallery_waves
from comfyui_harness.gallery_organize import (
    STAGE_MULTI,
    STAGE_REJECT,
    STAGE_SOLO_PASS,
    STAGE_WAVE_MULTI,
    STAGE_WAVE_SOLO,
    archive_duplicates,
    migrate_ready_lanes,
    migrate_stages,
    pick_keeper,
    promote_lane,
    promote_ready,
    queue_solo,
    route_solo_classify,
    scan_duplicates,
    stage_status,
)
from comfyui_harness.gallery_waves import waves_for_lane


def _write(p: Path, data: bytes) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return p


def test_pick_keeper_prefers_non_g_prefix(tmp_path: Path) -> None:
    gal = tmp_path / "galleries"
    a = _write(gal / "75353450_006_f576.jpg", b"same-bytes")
    b = _write(gal / "g_0560_001.jpg", b"same-bytes")
    assert pick_keeper([a, b], gal) == a
    assert pick_keeper([b, a], gal) == a


def test_pick_keeper_prefers_shallow_over_imported(tmp_path: Path) -> None:
    gal = tmp_path / "galleries"
    deep = _write(gal / "imported" / "foo.jpg", b"x")
    shallow = _write(gal / "foo.jpg", b"x")
    assert pick_keeper([deep, shallow], gal) == shallow


def test_scan_and_archive_dry_then_apply(tmp_path: Path) -> None:
    root = tmp_path / "atlas"
    slug = "demo_slug"
    gal = root / slug / "galleries"
    payload = b"duplicate-payload-aaa"
    _write(gal / "keep_me.jpg", payload)
    _write(gal / "g_0001_copy.jpg", payload)
    _write(gal / "unique.jpg", b"only-once")

    scan = scan_duplicates(slug, atlas_root=root)
    assert scan.file_count == 3
    assert len(scan.dupe_groups) == 1
    assert scan.extra_copies == 1
    assert scan.dupe_groups[0].keeper == "keep_me.jpg"
    assert scan.dupe_groups[0].archive == ["g_0001_copy.jpg"]

    dry = archive_duplicates(slug, apply=False, atlas_root=root, scan=scan)
    assert dry["apply"] is False
    assert dry["moved"] == 0
    assert dry["planned"] == 1
    assert (gal / "g_0001_copy.jpg").is_file()

    applied = archive_duplicates(slug, apply=True, atlas_root=root)
    assert applied["moved"] == 1
    assert not (gal / "g_0001_copy.jpg").exists()
    assert (gal / "keep_me.jpg").is_file()
    assert (gal / "unique.jpg").is_file()
    arch = root / slug / "_archive" / "gallery_duplicates"
    assert (arch / "MANIFEST.json").is_file()
    assert list(arch.rglob("*.jpg")) == []

    # second apply: no more extras
    again = archive_duplicates(slug, apply=True, atlas_root=root)
    assert again["extra_copies"] == 0
    assert again["moved"] == 0


def test_route_solo_classify() -> None:
    assert (
        route_solo_classify(
            {"person_count": "2plus", "face_visible": "full", "usable_identity": True}
        )
        == STAGE_MULTI
    )
    assert (
        route_solo_classify(
            {"person_count": "1", "face_visible": "none", "usable_identity": True}
        )
        == STAGE_REJECT
    )
    assert (
        route_solo_classify(
            {"person_count": "1", "face_visible": "full", "usable_identity": False}
        )
        == STAGE_REJECT
    )
    assert (
        route_solo_classify(
            {"person_count": "1", "face_visible": "partial", "usable_identity": True}
        )
        == STAGE_SOLO_PASS
    )


def test_lane_wave_contract() -> None:
    gallery_waves.load_waves_contract.cache_clear()
    assert waves_for_lane("solo_char") == ["w1", "w2", "w3", "w4", "w5", "w6"]
    assert waves_for_lane("multi_act") == ["w3", "w4", "w5"]


def test_migrate_queue_promote_and_list_preference(
    tmp_path: Path, monkeypatch
) -> None:
    root = tmp_path / "atlas"
    slug = "stage_demo"
    gal = root / slug / "galleries"
    _write(gal / "a.jpg", b"a")
    _write(gal / "imported" / "b.jpg", b"b")
    _write(gal / "gallery_2" / "c.jpg", b"c")

    mig = migrate_stages(slug, apply=True, atlas_root=root)
    assert mig["moved"] == 3
    assert not (gal / "a.jpg").exists()
    assert (gal / "10_dup_clean" / "a.jpg").is_file()
    assert (gal / "10_dup_clean" / "b.jpg").is_file()
    assert (gal / "10_dup_clean" / "c.jpg").is_file()
    st = stage_status(slug, atlas_root=root)
    assert st["stages"]["10_dup_clean"] == 3
    assert st["legacy_root_files"] == 0
    assert STAGE_WAVE_SOLO in st["stages"]
    assert STAGE_WAVE_MULTI in st["stages"]

    q = queue_solo(slug, limit=1, apply=True, atlas_root=root)
    assert q["moved"] == 1
    assert len(list((gal / "20_solo_queue").glob("*.jpg"))) == 1
    assert len(list((gal / "10_dup_clean").glob("*.jpg"))) == 2

    _write(gal / "21_solo_pass" / "solo.jpg", b"solo")
    pr = promote_ready(slug, apply=True, atlas_root=root)
    assert pr["moved"] == 1
    assert (gal / STAGE_WAVE_SOLO / "solo.jpg").is_file()

    monkeypatch.setattr(gallery_obs, "ATLAS_ROOT", root)
    listed = gallery_obs.list_gallery_images(slug)
    assert [p.name for p in listed] == ["solo.jpg"]
    assert all(p.parent.name == STAGE_WAVE_SOLO for p in listed)

    lane_listed = gallery_obs.list_gallery_images(slug, lane="solo_char")
    assert [p.name for p in lane_listed] == ["solo.jpg"]
    empty_multi = gallery_obs.list_gallery_images(slug, lane="multi_act")
    assert empty_multi == []

    (gal / STAGE_WAVE_SOLO / "solo.jpg").unlink()
    listed2 = gallery_obs.list_gallery_images(slug)
    assert [p.name for p in listed2] == ["b.jpg", "c.jpg"]
    assert all(p.parent.name == "10_dup_clean" for p in listed2)


def test_migrate_ready_lanes_and_promote_multi(tmp_path: Path, monkeypatch) -> None:
    root = tmp_path / "atlas"
    slug = "lane_demo"
    gal = root / slug / "galleries"
    _write(gal / "90_ready_waves" / "old.jpg", b"old")
    _write(gal / "22_multi_hold" / "duo.jpg", b"duo")

    mig = migrate_ready_lanes(slug, apply=True, atlas_root=root)
    assert mig["moved"] == 1
    assert (gal / STAGE_WAVE_SOLO / "old.jpg").is_file()
    assert not (gal / "90_ready_waves" / "old.jpg").exists()

    pr = promote_lane(slug, lane="multi_act", limit=1, apply=True, atlas_root=root)
    assert pr["moved"] == 1
    assert (gal / STAGE_WAVE_MULTI / "duo.jpg").is_file()

    monkeypatch.setattr(gallery_obs, "ATLAS_ROOT", root)
    assert [p.name for p in gallery_obs.list_gallery_images(slug, lane="multi_act")] == [
        "duo.jpg"
    ]
    assert [p.name for p in gallery_obs.list_gallery_images(slug, lane="solo_char")] == [
        "old.jpg"
    ]


def test_export_profile_tags(tmp_path: Path, monkeypatch) -> None:
    root = tmp_path / "atlas"
    slug = "tags_demo"
    hub_db = tmp_path / "hub.db"
    monkeypatch.setattr(gallery_obs, "ATLAS_ROOT", root)

    con = gallery_obs.connect(hub_db)
    run_id = gallery_obs.start_run(
        con,
        slug=slug,
        extractor="test",
        dual_pass=False,
        lane="solo_char",
    )
    img = _write(root / slug / "galleries" / STAGE_WAVE_SOLO / "x.jpg", b"img-bytes")
    image_id = gallery_obs.upsert_image(con, slug, img, atlas_root=root)
    gallery_obs.add_observation(
        con,
        run_id=run_id,
        image_id=image_id,
        observation={
            "waves": {"w1": {"hair_color": "blonde"}, "w3": {"pose": "standing"}},
            "wave_status": {"w1": "ok", "w3": "ok"},
        },
        mapped={
            "subject_tags": ["blonde hair"],
            "act_tags": ["solo"],
            "fluid_tags": [],
            "mapped": {"w1": {"hair_color": "blonde"}, "w3": {"pose": "standing"}},
        },
        status="accepted",
        lane="solo_char",
    )
    con.commit()
    con.close()

    manifest = gallery_obs.export_profile_tags(slug, hub_db=hub_db, atlas_root=root)
    assert manifest["observation_count"] == 1
    assert manifest["image_count"] == 1
    tags_db = Path(manifest["tags_db"])
    assert tags_db.is_file()
    assert (root / slug / "_gallery_tags" / "EXPORT_MANIFEST.json").is_file()
    tcon = sqlite3.connect(str(tags_db))
    assert tcon.execute("SELECT COUNT(*) FROM observation").fetchone()[0] == 1
    assert tcon.execute("SELECT COUNT(*) FROM wave_field").fetchone()[0] >= 2
    assert tcon.execute("SELECT lane FROM observation").fetchone()[0] == "solo_char"
    tcon.close()
