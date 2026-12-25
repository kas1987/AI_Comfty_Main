"""Hermetic tests for scripts/rly_studio_catalog.py. No GPU, no live Ref_Media."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
import sys

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import rly_studio_catalog as catalog  # noqa: E402


@pytest.fixture(autouse=True)
def _isolate_author_media(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    media = tmp_path / "_empty_media"
    (media / "author").mkdir(parents=True)
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))
    monkeypatch.delenv("VEIL_RLY_ROOT", raising=False)


def _write_alignments(root: Path) -> None:
    path = root / "docs" / "rly" / "prompt_alignments.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "characters": [
                    {
                        "slug": "aspen",
                        "name": "Aspen",
                        "trigger": "rlyaspen",
                        "helper_words": ["blonde"],
                        "lora_relpath": (
                            "Krea2\\characters\\RLY_Thot\\Aspen\\"
                            "RLY-thot_shot-KREA2-aspen-v11-trigger-rlyaspen.safetensors"
                        ),
                        "lock_status": "ready",
                        "run_status": "studio_ran",
                        "age_years": 23,
                        "age_gate": "adult",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    lora = (
        root
        / "Models"
        / "loras"
        / "Krea2"
        / "characters"
        / "RLY_Thot"
        / "Aspen"
        / "RLY-thot_shot-KREA2-aspen-v11-trigger-rlyaspen.safetensors"
    )
    lora.parent.mkdir(parents=True, exist_ok=True)
    lora.write_bytes(b"stub")
    author = lora.parent / "author"
    author.mkdir()
    (author / "01.txt").write_text("prompt", encoding="utf-8")


def _write_workflows(root: Path) -> None:
    base = root / "ComfyUI-Art" / "user" / "default" / "workflows"
    (base / "Studio" / "Chromatic_Studio").mkdir(parents=True)
    (base / "Bench" / "RLY").mkdir(parents=True)
    (base / "Studio" / "Chromatic_Studio" / "01_RefLib_Control_Studio.json").write_text(
        "{}", encoding="utf-8"
    )
    (base / "Bench" / "RLY" / "RLY_Character_Still.json").write_text("{}", encoding="utf-8")
    (base / ".index.json").write_text("{}", encoding="utf-8")


def _write_media(media: Path) -> None:
    media.mkdir(parents=True)
    db = media / "reference_library.db"
    con = sqlite3.connect(db)
    con.execute(
        """
        CREATE TABLE plates (
            id TEXT, canonical_slug TEXT, act_group TEXT, visual_act TEXT,
            body_view TEXT, framing TEXT, expression TEXT, setting TEXT,
            styling TEXT, plate_file TEXT, pose_file TEXT, depth_file TEXT,
            sha256 TEXT, source_profile TEXT, prompt_fragment TEXT
        )
        """
    )
    con.execute("CREATE TABLE shoots (album_id INTEGER)")
    con.execute("CREATE TABLE shoot_plates (id TEXT)")
    con.execute("CREATE TABLE plate_depth_tags (plate_id TEXT)")
    rows = [
        (
            "body_only__clothed__portrait__925812f0",
            "body_only",
            "clothed",
            "portrait",
            "melissa_moore",
            "melissa moore, 1girl, close-up, looking at viewer, lingerie",
        ),
        (
            "body_only__clothed__full_body__827d5a4d",
            "body_only",
            "clothed",
            "full_body",
            "eliza_ibarra",
            "eliza ibarra, 1girl, 1boy, full body, looking at viewer, lingerie, bed",
        ),
        (
            "oral__x",
            "oral",
            "nude",
            "portrait",
            "marry_queen",
            "marry queen, 1girl, oral",
        ),
    ]
    for plate_id, act, body, framing, profile, prompt in rows:
        pose = f"maps/pose/{act}/{plate_id}.png"
        depth = f"maps/depth/{act}/{plate_id}.png"
        (media / pose).parent.mkdir(parents=True, exist_ok=True)
        (media / depth).parent.mkdir(parents=True, exist_ok=True)
        (media / pose).write_bytes(b"pose")
        (media / depth).write_bytes(b"depth")
        con.execute(
            """
            INSERT INTO plates VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                plate_id,
                plate_id,
                act,
                act,
                body,
                framing,
                "direct_gaze",
                "",
                "lingerie",
                f"catalog/{plate_id}.jpg",
                pose,
                depth,
                "abc",
                profile,
                prompt,
            ),
        )
    con.commit()
    con.close()


@pytest.fixture
def studio(tmp_path: Path) -> tuple[Path, Path]:
    root = tmp_path / "cui"
    media = tmp_path / "ref"
    root.mkdir()
    _write_alignments(root)
    _write_workflows(root)
    _write_media(media)
    return root, media


def test_census_joins_three_surfaces(studio: tuple[Path, Path]) -> None:
    root, media = studio
    report = catalog.census(root, media)
    assert report["workflows"]["count"] == 2
    assert report["workflows"]["reflib"] == 1
    assert report["workflows"]["rly"] == 1
    assert report["characters"]["count"] == 1
    assert report["characters"]["lora_on_disk"] == 1
    assert report["characters"]["author_txt"] == 1
    assert report["ref_media"]["available"] is True
    assert report["ref_media"]["counts"]["plates"] == 3
    assert report["ref_media"]["fenced_plates"] == 1


def test_challenges_hide_fenced_and_partner_by_default(studio: tuple[Path, Path]) -> None:
    _, media = studio
    plates = catalog.load_catalog_plates(media)
    rows = catalog.filter_challenges(plates, act="body_only", body_view="clothed")
    assert [row["id"] for row in rows] == ["body_only__clothed__portrait__925812f0"]


def test_rewrite_strips_source_performer_and_keeps_challenge(studio: tuple[Path, Path]) -> None:
    root, media = studio
    character = catalog.character_by_slug("aspen", root)
    plates = {row["id"]: row for row in catalog.load_catalog_plates(media)}
    plate = plates["body_only__clothed__portrait__925812f0"]
    prompt = catalog.rewrite_challenge_prompt(character, plate)
    assert "rlyaspen" in prompt
    assert "blonde" in prompt
    assert "melissa" not in prompt.lower()
    assert "1girl" not in prompt
    assert "looking at viewer" in prompt
    assert "The challenge is" in prompt
    assert "headroom" in prompt.lower()
    assert "teardrop" not in prompt.lower()


def test_emit_plan_writes_lab_cells(studio: tuple[Path, Path], tmp_path: Path) -> None:
    root, media = studio
    plan = catalog.emit_plan(
        slug="aspen",
        challenge_ids=["body_only__clothed__portrait__925812f0"],
        root=root,
        media_root=media,
        realism=False,
    )
    assert plan["schema"] == "rly.lab_bench_plan.v1"
    cell = plan["cells"][0]
    assert cell["slug"] == "aspen"
    assert cell["lora_strength"] == 1.0
    assert "lora2" not in cell
    out = tmp_path / "plan.json"
    rc = catalog.main(
        [
            "--root",
            str(root),
            "--media-root",
            str(media),
            "emit-plan",
            "--slug",
            "aspen",
            "--challenge",
            "body_only__clothed__portrait__925812f0",
            "--out",
            str(out),
            "--no-realism",
        ]
    )
    assert rc == 0
    written = json.loads(out.read_text(encoding="utf-8"))
    assert written["cells"][0]["prompt_arm"] == "ref01"


def test_rewrite_strips_source_performer_mid_sentence(studio: tuple[Path, Path]) -> None:
    root, _media = studio
    character = catalog.character_by_slug("aspen", root)
    prompt = catalog.rewrite_challenge_prompt(
        character,
        {
            "prompt_fragment": "1girl, close-up of Melissa Moore looking at viewer, lingerie",
            "source_profile": "melissa_moore",
            "framing": "portrait",
        },
    )
    assert "melissa" not in prompt.lower()
    assert "moore" not in prompt.lower()
    assert "looking at viewer" in prompt
    assert "lingerie" in prompt


def test_emit_plan_excludes_partner_plates_by_default(
    studio: tuple[Path, Path], tmp_path: Path
) -> None:
    root, media = studio
    db = media / "reference_library.db"
    partner_id = "body_only__clothed__portrait__partner01"
    con = sqlite3.connect(db)
    try:
        con.execute(
            """
            INSERT INTO plates VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                partner_id,
                partner_id,
                "body_only",
                "body_only",
                "clothed",
                "portrait",
                "direct_gaze",
                "",
                "lingerie",
                f"catalog/{partner_id}.jpg",
                None,
                None,
                "abc",
                "marry_queen",
                "marry queen, 1girl, 1boy, close-up, looking at viewer",
            ),
        )
        con.commit()
    finally:
        con.close()

    with pytest.raises(catalog.CatalogError, match="partner"):
        catalog.emit_plan(
            slug="aspen",
            challenge_ids=[partner_id],
            root=root,
            media_root=media,
        )

    plan = catalog.emit_plan(
        slug="aspen",
        challenge_ids=[partner_id],
        root=root,
        media_root=media,
        include_partner=True,
        realism=False,
    )
    assert plan["cells"][0]["slug"] == "aspen"
    assert "marry" not in plan["cells"][0]["prompt"].lower()

    out = tmp_path / "partner_plan.json"
    rc = catalog.main(
        [
            "--root",
            str(root),
            "--media-root",
            str(media),
            "emit-plan",
            "--slug",
            "aspen",
            "--challenge",
            partner_id,
            "--out",
            str(out),
            "--no-realism",
        ]
    )
    assert rc == 1
    rc_ok = catalog.main(
        [
            "--root",
            str(root),
            "--media-root",
            str(media),
            "emit-plan",
            "--slug",
            "aspen",
            "--challenge",
            partner_id,
            "--include-partner",
            "--out",
            str(out),
            "--no-realism",
        ]
    )
    assert rc_ok == 0


def test_emit_plan_refuses_fenced_challenge(studio: tuple[Path, Path]) -> None:
    root, media = studio
    with pytest.raises(catalog.CatalogError, match="fenced"):
        catalog.emit_plan(
            slug="aspen",
            challenge_ids=["body_only__clothed__full_body__827d5a4d"],
            root=root,
            media_root=media,
        )


def test_missing_media_census_is_unavailable(tmp_path: Path) -> None:
    report = catalog.media_census(tmp_path / "missing")
    assert report["available"] is False


def test_author_txt_counts_media_vault_without_merging_shelf(
    studio: tuple[Path, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, _media = studio
    media = tmp_path / "cast_media"
    vault = media / "author" / "aspen"
    vault.mkdir(parents=True)
    (vault / "vault.txt").write_text("vault", encoding="utf-8")
    (vault / "extra.txt").write_text("extra", encoding="utf-8")
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))
    rows = catalog.adult_characters(root)
    assert rows[0]["author_txt"] == 2


def test_author_txt_falls_back_to_shelf_when_media_dir_missing(
    studio: tuple[Path, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, _media = studio
    media = tmp_path / "cast_media"
    (media / "author").mkdir(parents=True)
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))
    rows = catalog.adult_characters(root)
    assert rows[0]["author_txt"] == 1


def test_escaping_vault_dir_raises_cast_path_error(
    studio: tuple[Path, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, _media = studio
    media = tmp_path / "cast_media"
    author_root = media / "author"
    author_root.mkdir(parents=True)
    outside = tmp_path / "outside_txt"
    outside.mkdir()
    (outside / "leak.txt").write_text("leak", encoding="utf-8")
    try:
        (author_root / "aspen").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("directory symlinks are not available")
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))
    with pytest.raises(catalog.cast_paths.CastPathError, match="escapes|containment"):
        catalog.adult_characters(root)


def test_empty_vault_slug_dir_does_not_fall_back_to_shelf(
    studio: tuple[Path, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, _media = studio
    media = tmp_path / "cast_media"
    vault = media / "author" / "aspen"
    vault.mkdir(parents=True)
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))
    rows = catalog.adult_characters(root)
    assert rows[0]["author_txt"] == 0


def test_cli_blank_media_root_fails_closed(
    studio: tuple[Path, Path],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root, media = studio
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", "   ")
    rc = catalog.main(["--root", str(root), "--media-root", str(media), "census"])
    captured = capsys.readouterr()
    assert rc != 0
    assert "Traceback" not in captured.err
    assert "Traceback" not in captured.out
    assert "REJECT:" in captured.err
    assert "VEIL_RLY_MEDIA_ROOT" in captured.err


def test_cli_missing_media_root_fails_closed(
    studio: tuple[Path, Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root, media = studio
    missing = tmp_path / "missing_media_root"
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(missing))
    rc = catalog.main(["--root", str(root), "--media-root", str(media), "census"])
    captured = capsys.readouterr()
    assert rc != 0
    assert "Traceback" not in captured.err
    assert "Traceback" not in captured.out
    assert "REJECT:" in captured.err
    assert "VEIL_RLY_MEDIA_ROOT" in captured.err


def test_cli_escaping_vault_dir_fails_closed(
    studio: tuple[Path, Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root, media = studio
    vault_media = tmp_path / "cast_media"
    author_root = vault_media / "author"
    author_root.mkdir(parents=True)
    outside = tmp_path / "outside_txt"
    outside.mkdir()
    (outside / "leak.txt").write_text("leak", encoding="utf-8")
    try:
        (author_root / "aspen").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("directory symlinks are not available")
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(vault_media))
    rc = catalog.main(["--root", str(root), "--media-root", str(media), "census"])
    captured = capsys.readouterr()
    assert rc != 0
    assert "Traceback" not in captured.err
    assert "Traceback" not in captured.out
    assert "REJECT:" in captured.err
    assert "author_txt" not in captured.out
