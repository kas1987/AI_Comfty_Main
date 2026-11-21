from __future__ import annotations

import tempfile
from pathlib import Path

import json

from comfyui_harness.gallery_observations import (
    EVAL_DB_NAME,
    add_observation,
    build_consensus,
    connect,
    get_observation,
    matrix_spec_from_accepted,
    meta_conflicts,
    profile_readiness,
    promote_observations,
    save_consensus_draft,
    set_observation_status,
    start_run,
    tag_accepted,
)
from comfyui_harness.tag_map import map_observation
from comfyui_harness.vision_extract import observation_from_dict


def test_consensus_and_meta_conflict():
    obs_list = [
        {"hair_color": "blonde", "eye_color": "hazel", "skin_tone": "fair", "clothing": "clothed"},
        {"hair_color": "blonde", "eye_color": "hazel", "skin_tone": "light", "clothing": "lingerie"},
        {"hair_color": "blonde", "eye_color": "blue", "skin_tone": "fair", "clothing": "clothed"},
    ]
    cons = build_consensus(obs_list)
    assert cons["modes"]["hair_color"] == "blonde"
    assert cons["modes"]["eye_color"] == "hazel"
    conflicts = meta_conflicts(cons, {"hair_color": "brown", "eye_color": "hazel"})
    assert any(c["field"] == "hair_color" for c in conflicts)
    assert not any(c["field"] == "eye_color" for c in conflicts)


def test_db_accept_and_emit_spec():
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "g.db"
        con = connect(db)
        run_id = start_run(con, slug="addison_ivy", extractor="vlm-nsfw", dual_pass=False)
        con.execute(
            "INSERT INTO image_file(slug, relative_path, sha256) VALUES (?,?,?)",
            ("addison_ivy", "x.jpg", "abc"),
        )
        image_id = con.execute("SELECT image_id FROM image_file").fetchone()["image_id"]
        obs = observation_from_dict(
            {
                "hair_color": "blonde",
                "hair_length": "long",
                "eye_color": "hazel",
                "skin_tone": "fair",
                "clothing": "lingerie",
                "setting": "indoor",
                "breast_size_band": "medium",
                "fluid_present": False,
            }
        )
        mapped = map_observation(obs).to_dict()
        obs_id = add_observation(
            con,
            run_id=run_id,
            image_id=image_id,
            observation=obs.to_dict(),
            mapped=mapped,
        )
        save_consensus_draft(
            con,
            run_id=run_id,
            slug="addison_ivy",
            consensus=build_consensus([obs.to_dict()]),
            conflicts=[],
        )
        con.commit()
        set_observation_status(con, obs_id, "accepted")
        con.commit()
        row = get_observation(con, obs_id)
        assert row is not None
        assert row["status"] == "accepted"
        body = matrix_spec_from_accepted(
            row,
            checkpoint=r"Pony\ponyRealism_V23.safetensors",
            family_quality="Stable_Yogis_PDXL_Positives",
        )
        assert body["atlas_slug"] == "addison_ivy"
        assert "Blonde" in body["recipe"]["subject"]
        assert "Lingerie" in body["recipe"]["subject"]
        con.close()


def test_promote_observations_sandbox_to_hub():
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "eval.db"
        dst = Path(tmp) / "hub.db"
        con = connect(src)
        run_id = start_run(
            con, slug="kira_queen", extractor="vlm-nsfw", dual_pass=False, lane="solo_char"
        )
        con.execute(
            "INSERT INTO image_file(slug, relative_path, sha256) VALUES (?,?,?)",
            ("kira_queen", "30_wave_solo_char/keep.jpg", "sha-keep"),
        )
        image_id = con.execute("SELECT image_id FROM image_file").fetchone()["image_id"]
        raw = {
            "waves": {
                "w1": {
                    "face_visible": "full",
                    "gaze": "camera",
                    "hair_color": "black",
                    "hair_length": "long",
                    "eye_color": "blue",
                    "skin_tone": "light",
                },
                "w3": {
                    "multi_person": False,
                    "setting": "indoor",
                    "clothing": "lingerie",
                    "pose": "standing",
                },
                "w4": {
                    "act_visible": False,
                    "acts": [],
                    "partners": "solo",
                    "act_confidence": "low",
                    "fluid_cue": False,
                    "toys_visible": False,
                },
            },
            "wave_status": {"w1": "ok", "w3": "ok", "w4": "ok"},
        }
        obs_id = add_observation(
            con,
            run_id=run_id,
            image_id=image_id,
            observation=raw,
            mapped={"lane": "solo_char"},
            status="provisional",
            lane="solo_char",
        )
        con.commit()
        con.close()

        report = promote_observations(
            src_db=src,
            dst_db=dst,
            slug="kira_queen",
            obs_ids=[obs_id],
            accept=True,
        )
        assert report["promoted"] == 1
        assert report["observations"][0]["status"] == "accepted"
        hub = connect(dst)
        row = get_observation(hub, report["observations"][0]["dst_obs_id"])
        assert row is not None
        assert row["status"] == "accepted"
        assert row["sha256"] == "sha-keep"
        mapped = json.loads(row["mapped_json"])
        assert "quality" in mapped
        hub.close()


def _accepted_pair(con, slug: str, lane: str, relative_path: str, run_id: str) -> int:
    con.execute(
        """
        INSERT INTO observation_run(
          run_id, created_at, slug, extractor, dual_pass, schema_version, status, lane
        ) VALUES (?, ?, ?, 'test', 0, 'test', 'provisional', ?)
        """,
        (run_id, "2026-10-12T00:00:00+00:00", slug, lane),
    )
    con.execute(
        "INSERT INTO image_file(slug, relative_path, sha256) VALUES (?,?,?)",
        (slug, relative_path, f"sha-{Path(relative_path).name}"),
    )
    image_id = con.execute(
        "SELECT image_id FROM image_file WHERE relative_path=?",
        (relative_path,),
    ).fetchone()["image_id"]
    return add_observation(
        con,
        run_id=run_id,
        image_id=image_id,
        observation={},
        mapped={},
        status="accepted",
        lane=lane,
    )


def test_tag_accepted_moves_and_syncs_paths(tmp_path: Path):
    slug = "kira_queen"
    galleries = tmp_path / slug / "galleries"
    solo = galleries / "30_wave_solo_char" / "keep.jpg"
    multi = galleries / "31_wave_multi_act" / "duo.jpg"
    solo.parent.mkdir(parents=True)
    multi.parent.mkdir(parents=True)
    solo.write_bytes(b"solo")
    multi.write_bytes(b"multi")
    db = tmp_path / "hub.db"
    con = connect(db)
    solo_id = _accepted_pair(
        con, slug, "solo_char", "30_wave_solo_char/keep.jpg", "run-solo"
    )
    multi_id = _accepted_pair(
        con, slug, "multi_act", "31_wave_multi_act/duo.jpg", "run-multi"
    )
    con.commit()
    con.close()

    dry = tag_accepted(slug, hub_db=db, apply=False, atlas_root=tmp_path)
    assert dry["planned"] == 2
    assert dry["moved"] == 0
    assert solo.is_file()
    assert multi.is_file()

    applied = tag_accepted(slug, hub_db=db, apply=True, atlas_root=tmp_path)
    assert applied["moved"] == 2
    assert not solo.is_file()
    assert (galleries / "55_User_Reviewed" / "keep.jpg").is_file()
    assert (galleries / "55_User_Reviewed" / "duo.jpg").is_file()
    hub = connect(db)
    solo_row = get_observation(hub, solo_id)
    multi_row = get_observation(hub, multi_id)
    assert solo_row["relative_path"] == "55_User_Reviewed/keep.jpg"
    assert multi_row["relative_path"] == "55_User_Reviewed/duo.jpg"
    hub.close()

    again = tag_accepted(slug, hub_db=db, apply=True, atlas_root=tmp_path)
    assert again["moved"] == 0
    assert again["tally"].get("already") == 2


def test_tag_accepted_refuses_lane_eval_db(tmp_path: Path):
    db = tmp_path / EVAL_DB_NAME
    try:
        tag_accepted("kira_queen", hub_db=db, atlas_root=tmp_path)
    except ValueError as exc:
        assert "lane-eval" in str(exc)
    else:
        raise AssertionError("expected lane-eval refusal")
    assert not db.exists()


def test_profile_readiness_reports_open_aliases_and_acts(tmp_path: Path):
    slug = "sample_slug"
    folder = tmp_path / slug
    folder.mkdir()
    profile = {
        "confidence": "high",
        "source": "models_db",
        "aliases": ["Queen Kira"],
        "provenance": {
            "field_verification": "open",
            "aliases_review": "open",
            "unmatched": ["Queen Kira"],
            "open_conflicts": [
                {"field": "height_cm", "status": "open", "retained": "profile"}
            ],
        },
        "acts": {"acts_list": [], "acts_summary": "[\"anal\"]"},
        "content": {"acts": {"acts_list": ["anal"], "acts_summary": "[\"anal\"]"}},
        "physical": {"height_cm": 172},
    }
    path = folder / "CHARACTER_PROFILE.json"
    path.write_text(json.dumps(profile), encoding="utf-8")
    before = path.read_text(encoding="utf-8")
    db = tmp_path / "hub.db"
    con = connect(db)
    run_id = start_run(con, slug=slug, extractor="test", dual_pass=False)
    con.execute(
        "INSERT INTO image_file(slug, relative_path, sha256) VALUES (?,?,?)",
        (slug, "30_wave_solo_char/a.jpg", "sha"),
    )
    image_id = con.execute("SELECT image_id FROM image_file").fetchone()["image_id"]
    add_observation(
        con,
        run_id=run_id,
        image_id=image_id,
        observation={},
        mapped={},
        status="provisional",
    )
    con.commit()
    con.close()

    report = profile_readiness(slug, hub_db=db, atlas_root=tmp_path)
    assert path.read_text(encoding="utf-8") == before
    assert report["field_verification"] == "open"
    assert report["open_conflicts"][0]["field"] == "height_cm"
    assert report["acts_list_mismatch"] is True
    assert report["acts_summary_json_string"] is True
    assert report["hub_observations"]["provisional"] == 1
    assert any("not cleared" in w for w in report["warnings"])
    assert any("prefers this file" in w for w in report["warnings"])
