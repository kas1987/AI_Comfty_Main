"""Unit & integration tests for scripts/rly_author_corpus.py (ADR 0044)."""

from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
import sqlite3
import struct
import subprocess
import sys
import zlib

import pytest
from PIL import Image, PngImagePlugin

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "scripts"
SCHEMA_PATH = REPO_ROOT / "docs" / "rly" / "schema" / "rly_author_corpus_v1.sql"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import rly_author_corpus as rac  # noqa: E402
import rly_cast_paths as cast_paths  # noqa: E402


@pytest.fixture(autouse=True)
def _isolate_author_media(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    media = tmp_path / "_empty_media"
    (media / "author").mkdir(parents=True)
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))
    monkeypatch.delenv("VEIL_RLY_ROOT", raising=False)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _save_disguised_png(
    path: Path,
    size: tuple[int, int] = (64, 96),
    text_chunks: dict[str, str] | None = None,
) -> None:
    """Save a genuine PNG image with whatever extension ``path`` uses (e.g. .jpg)."""
    img = Image.new("RGB", size, (120, 140, 160))
    pnginfo = PngImagePlugin.PngInfo()
    for key, value in (text_chunks or {}).items():
        pnginfo.add_text(key, value)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, format="PNG", pnginfo=pnginfo)


def _save_jpeg(path: Path, size: tuple[int, int] = (64, 96), user_comment: str | None = None) -> None:
    img = Image.new("RGB", size, (100, 110, 120))
    path.parent.mkdir(parents=True, exist_ok=True)
    if user_comment is not None:
        exif = Image.Exif()
        exif[37510] = b"UNICODE\x00" + user_comment.encode("utf-16-be")
        img.save(path, format="JPEG", exif=exif.tobytes())
    else:
        img.save(path, format="JPEG")


def _write_fake_ftyp_mp4(path: Path, brand: bytes = b"isom") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    header = struct.pack(">I4s4sI", 20, b"ftyp", brand, 512) + b"\x00" * 16
    path.write_bytes(header)


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _make_card_meta(
    trained_words: list[str],
    images: list[dict],
    *,
    model_id: int = 1001,
    version_id: int = 2001,
    base_model: str = "Krea 2",
    creator: str = "rly",
) -> dict:
    return {
        "base_model": base_model,
        "civitai": {
            "id": version_id,
            "modelId": model_id,
            "baseModel": base_model,
            "trainedWords": trained_words,
            "creator": {"username": creator},
            "stats": {"downloadCount": 42, "thumbsUpCount": 7},
            "images": images,
        },
    }


def _png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)


# ---------------------------------------------------------------------------
# Strict numeric & hygiene tests
# ---------------------------------------------------------------------------


def test_no_top_level_heavy_imports() -> None:
    source = (SCRIPTS_DIR / "rly_author_corpus.py").read_text(encoding="utf-8")
    tree_top_lines = source.split("def ", 1)[0]
    assert "import numpy" not in tree_top_lines
    assert "import cv2" not in tree_top_lines
    assert "from PIL" not in tree_top_lines


@pytest.mark.parametrize(
    "bad",
    [True, False, None, float("nan"), float("inf"), float("-inf"), "abc", "12.5", "", [], {}],
)
def test_safe_int_rejects_invalid(bad: object) -> None:
    assert rac._safe_int(bad) is None


def test_safe_int_accepts_valid() -> None:
    assert rac._safe_int(0) == 0
    assert rac._safe_int(42) == 42
    assert rac._safe_int(7.0) == 7
    assert rac._safe_int(" 123 ") == 123
    assert rac._safe_int("-5") == -5


@pytest.mark.parametrize(
    "bad",
    [True, False, None, float("nan"), float("inf"), float("-inf"), "nan", "inf", "abc", "", [], {}],
)
def test_safe_float_rejects_invalid(bad: object) -> None:
    assert rac._safe_float(bad) is None


def test_safe_float_accepts_valid() -> None:
    assert rac._safe_float(0) == 0.0
    assert rac._safe_float(1.25) == 1.25
    assert rac._safe_float("3.5") == 3.5
    assert rac._safe_float(-0.5) == -0.5


def test_corrupt_zlib_and_json_handled_gracefully(tmp_path: Path) -> None:
    path = tmp_path / "corrupt.jpg"
    ihdr = struct.pack(">IIBBBBB", 16, 16, 8, 2, 0, 0, 0)
    bad_ztxt = b"parameters\x00\x00" + b"not-valid-zlib-bytes"
    bad_wf = b"workflow\x00{not-json"
    bad_pr = b"prompt\x00[broken"
    raw = (
        rac.PNG_SIGNATURE
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"zTXt", bad_ztxt)
        + _png_chunk(b"tEXt", bad_wf)
        + _png_chunk(b"tEXt", bad_pr)
        + _png_chunk(b"IEND", b"")
    )
    path.write_bytes(raw)
    texts, _exif, size, _has_xmp = rac._read_png_chunks(path)
    assert size == (16, 16)
    assert "parameters" not in texts
    nodes_w, rec_w = rac._parse_comfy_workflow_graph(texts["workflow"])
    nodes_p, pr_p, rec_p, loras_p = rac._parse_comfy_prompt_graph(texts["prompt"])
    assert nodes_w == [] and rec_w is None
    assert nodes_p == [] and pr_p is None and rec_p is None and loras_p == []


def test_ftyp_video_brands_match_identity_eval() -> None:
    assert rac.FTYP_VIDEO_BRANDS == frozenset(
        {
            b"isom",
            b"iso2",
            b"mp41",
            b"mp42",
            b"qt  ",
            b"M4V ",
            b"avc1",
            b"mp71",
            b"f4v ",
            b"3gp4",
            b"3gp5",
            b"3g2a",
            b"3gp6",
        }
    )


# ---------------------------------------------------------------------------
# End-to-end harvest + SQLite STRICT schema tests
# ---------------------------------------------------------------------------


def test_disguised_png_so_workflow_ftyp_and_sqlite_strict(tmp_path: Path) -> None:
    root = tmp_path / "RLY_Thot"
    char_dir = root / "Bea"
    author_dir = char_dir / "author"

    _write_json(
        char_dir / "character.json",
        {
            "slug": "bea",
            "name": "Bea",
            "lora": "RLY-thot_shot-KREA2-bea-v1-trigger-rlybea.safetensors",
            "trigger": "rlybea",
        },
    )
    _write_json(
        char_dir / "RLY-thot_shot-KREA2-bea-v1-trigger-rlybea.metadata.json",
        _make_card_meta(
            trained_words=["rlybea", "freckles"],
            images=[
                {
                    "width": 64,
                    "height": 96,
                    "type": "image",
                    "nsfwLevel": 2,
                    "meta": {
                        "prompt": "rlybea freckles studio portrait #ff00aa",
                        "Model": "krea2Turbo",
                        "Model hash": "abcd1234",
                        "steps": 6,
                        "sampler": "er_sde",
                        "scheduler": "beta",
                        "seed": 123,
                        "vaes": ["qwen_image_vae.safetensors"],
                        "civitaiResources": [
                            {"type": "lora", "weight": 0.9, "modelVersionId": 2001}
                        ],
                    },
                },
                {
                    "width": 80,
                    "height": 120,
                    "type": "image",
                    "nsfwLevel": 4,
                    "meta": {"prompt": "Workflow attached."},
                },
            ],
        ),
    )

    # 1.jpg: disguised PNG matching slot 1 with full SO + A1111 + workflow + prompt
    so_gen = {
        "positive_prompt": "rlybea freckles mirror selfie  with , headroom #112233 hadow",
        "negative_prompt": "blurry",
        "steps": 8,
        "cfg": 1.0,
        "sampler_name": "er_sde",
        "scheduler": "simple",
        "denoise": 1.0,
        "shift": 1.25,
        "seed_used": 999999,
        "vae_name": "qwen_image_vae",
        "width": 64,
        "height": 96,
    }
    params = (
        "rlybea freckles mirror selfie <lora:RLY-bea:1>\n"
        "Negative prompt: blurry\n"
        'Steps: 8, Sampler: er_sde, CFG scale: 1.0, Seed: 999999, Size: 64x96, '
        'Model: sickOllie_krea2_full_int8, Model hash: afde753b7f, '
        'VAE: qwen_image_vae, Model shift: 1.25, '
        'Lora hashes: "RLY-bea: 4c65f21c24, realism: a671262944", '
        'Hashes: {"model": "afde753b7f"}'
    )
    prompt_graph = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": "cielbleu.safetensors", "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl.safetensors"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_vae.safetensors"}},
        "4": {"class_type": "LoraLoaderModelOnly", "inputs": {"lora_name": "RLY-bea.safetensors", "strength_model": 0.85}},
        "5": {"class_type": "PrimitiveStringMultiline", "inputs": {"value": "rlybea freckles from graph node"}},
        "6": {"class_type": "CLIPTextEncode", "inputs": {"text": ["5", 0], "clip": ["2", 0]}},
        "7": {"class_type": "KSampler", "inputs": {"steps": 10, "cfg": 1.0, "sampler_name": "res_2s", "scheduler": "beta", "denoise": 1.0, "seed": 77, "positive": ["6", 0]}},
    }
    workflow_graph = {
        "nodes": [
            {"id": 1, "type": "UNETLoader", "widgets_values": ["cielbleu.safetensors", "default"]},
            {"id": 7, "type": "KSampler", "widgets_values": [77, "fixed", 10, 1.0, "res_2s", "beta", 1.0]},
        ]
    }
    _save_disguised_png(
        author_dir / "1.jpg",
        size=(64, 96),
        text_chunks={
            "parameters": params,
            "so_generation_info": json.dumps(so_gen),
            "so_loader_core_diffusion_model": json.dumps("sickOllie_krea2_full_int8.safetensors"),
            "so_loader_core_weight_dtype": json.dumps("fp8"),
            "so_loader_core_main_file": json.dumps("RLY-bea.safetensors"),
            "so_loader_core_main_strength": json.dumps(1.0),
            "so_loader_core_main_trigger": json.dumps("rlybea"),
            "so_loader_core_secondary_loras": json.dumps(
                [{"file": "realism_engine.safetensors", "strength": 0.7}]
            ),
            "prompt": json.dumps(prompt_graph),
            "workflow": json.dumps(workflow_graph),
        },
    )

    # 2.jpg: disguised PNG with WRONG dims (64x96 vs Civitai 80x120) -> dim_mismatch!
    _save_disguised_png(
        author_dir / "2.jpg",
        size=(64, 96),
        text_chunks={
            "parameters": "rlybea embedded dim mismatch prompt\nSteps: 6, Sampler: er_sde, CFG scale: 1.0, Seed: 12, Size: 64x96"
        },
    )

    # 3.jpg: extra beyond civitai (only 2 civitai slots) with EXIF UserComment
    _save_jpeg(author_dir / "3.jpg", size=(64, 96), user_comment="rlybea exif prompt\nSteps: 4")

    # 4.jpg: ftyp MP4 misnamed .jpg -> MUST be flagged & excluded from still prompts
    _write_fake_ftyp_mp4(author_dir / "4.jpg", brand=b"mp42")

    corpus = rac.harvest_corpus(root)
    summary = corpus["summary"]
    assert summary["card_count"] == 1
    assert summary["disguised_png_count"] == 2
    assert summary["ftyp_video_count"] == 1
    assert summary["match_status_counts"] == {
        "civitai_only": 1,  # slot 2 unmatched due to dim_mismatch
        "dim_mismatch": 1,
        "extra_beyond_civitai": 1,
        "ftyp_video_disguised": 1,
        "matched": 1,
    }

    # Verify strict JSON roundtrip (allow_nan=False)
    encoded = json.dumps(summary, allow_nan=False)
    assert "civitai_only" in encoded

    # Build SQLite atomically and validate schema, ddl_sha256, views, and priority
    db_path = tmp_path / "out" / "corpus.db"
    ddl_sha = rac.write_sqlite_atomic(corpus, SCHEMA_PATH, db_path)
    expected_sha = hashlib.sha256(SCHEMA_PATH.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    assert ddl_sha == expected_sha

    conn = sqlite3.connect(f"file:{db_path.resolve().as_posix()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        assert [r[0] for r in conn.execute("PRAGMA integrity_check;").fetchall()] == ["ok"]
        meta_row = conn.execute("SELECT * FROM corpus_meta WHERE id = 1").fetchone()
        assert meta_row["schema_version"] == "rly.author_corpus.v1"
        assert meta_row["ddl_sha256"] == expected_sha
        assert meta_row["card_count"] == 1

        # Canonical prompt on 1.jpg must be so_prompt_core
        p1 = conn.execute(
            "SELECT * FROM v_canonical_prompt WHERE image_id = 'bea:local:1.jpg'"
        ).fetchone()
        assert p1["prompt_source"] == "so_prompt_core"
        assert p1["has_primary_trigger"] == 1
        assert p1["has_all_secondary"] == 1
        assert p1["has_hex_color"] == 1
        assert json.loads(p1["hex_tokens_json"]) == ["#112233"]
        assert p1["has_headroom_term"] == 1
        flags = set(json.loads(p1["artifact_flags_json"]))
        assert {"double_space", "hadow_typo", "space_before_punct", "stripped_before_comma"}.issubset(flags)

        # Canonical recipe on 1.jpg must be so_loader_core
        r1 = conn.execute(
            "SELECT * FROM v_canonical_recipe WHERE image_id = 'bea:local:1.jpg'"
        ).fetchone()
        assert r1["recipe_source"] == "so_loader_core"
        assert r1["model_name"] == "sickOllie_krea2_full_int8.safetensors"
        assert r1["weight_dtype"] == "fp8"
        assert r1["model_shift"] == pytest.approx(1.25)

        # Secondary lora recorded
        sec_lora = conn.execute(
            "SELECT name_or_file, strength FROM lora_usage WHERE image_id = 'bea:local:1.jpg' AND role = 'secondary'"
        ).fetchone()
        assert sec_lora["name_or_file"] == "realism_engine.safetensors"
        assert sec_lora["strength"] == pytest.approx(0.7)

        # Comfy prompt graph resolved PrimitiveStringMultiline link
        gp = conn.execute(
            "SELECT prompt_text FROM prompt WHERE image_id = 'bea:local:1.jpg' AND prompt_source = 'comfy_prompt_graph'"
        ).fetchone()
        assert gp["prompt_text"] == "rlybea freckles from graph node"

        # Workflow node count view works
        wcounts = conn.execute("SELECT * FROM v_workflow_type_counts").fetchall()
        assert len(wcounts) >= 2
        assert any(row["node_type"] == "KSampler" for row in wcounts)

        # 2.jpg dim_mismatch MUST keep its embedded prompt and NOT get civitai_slot prompt
        p2_sources = [
            row["prompt_source"]
            for row in conn.execute("SELECT prompt_source FROM prompt WHERE image_id = 'bea:local:2.jpg'")
        ]
        assert p2_sources == ["png_parameters"]

        # Unmatched slot 2 preserved as civitai_only with workflow_placeholder flag
        p_civ2 = conn.execute(
            "SELECT prompt_source, artifact_flags_json FROM prompt WHERE image_id = 'bea:civitai:02'"
        ).fetchone()
        assert p_civ2["prompt_source"] == "civitai_slot"
        assert "workflow_placeholder" in json.loads(p_civ2["artifact_flags_json"])

        # 3.jpg EXIF UserComment extracted
        p3 = conn.execute(
            "SELECT prompt_source, prompt_text FROM v_canonical_prompt WHERE image_id = 'bea:local:3.jpg'"
        ).fetchone()
        assert p3["prompt_source"] == "exif_parameters"
        assert p3["prompt_text"] == "rlybea exif prompt"

        # 4.jpg ftyp video excluded from prompts/recipes
        assert (
            conn.execute("SELECT COUNT(*) FROM prompt WHERE image_id = 'bea:local:4.jpg'").fetchone()[0]
            == 0
        )
    finally:
        conn.close()


def test_paige_canonical_metadata_selection_and_zero_still_dir(tmp_path: Path) -> None:
    root = tmp_path / "RLY_Thot"

    # Paige: two metadata.json files; character.json["lora"] selects v1, NOT v11
    paige_dir = root / "Paige"
    _write_json(
        paige_dir / "character.json",
        {
            "slug": "paige",
            "name": "Paige",
            "lora": "RLY-thot_shot-KREA2-paige-v1-trigger-rlypaige.safetensors",
            "trigger": "rlypaige",
        },
    )
    _write_json(
        paige_dir / "RLY-thot_shot-KREA2-paige-v1-trigger-rlypaige.metadata.json",
        _make_card_meta(["rlypaige"], [{"width": 64, "height": 96, "type": "image"}], version_id=111),
    )
    _write_json(
        paige_dir / "RLY-thot_shot-KREA2-paige-v11-trigger-rlypaige.metadata.json",
        _make_card_meta(["rlypaige"], [{"width": 64, "height": 96, "type": "image"}], version_id=999),
    )

    # Zero-still dir (Chelsea-style): civitai_only rows preserved
    chelsea_dir = root / "Chelsea"
    _write_json(chelsea_dir / "character.json", {"slug": "chelsea", "name": "Chelsea"})
    _write_json(
        chelsea_dir / "chelsea.metadata.json",
        _make_card_meta(
            ["rllychelsea"],
            [
                {"width": 100, "height": 150, "type": "image", "meta": {"prompt": "chelsea slot 1"}},
                {"width": 100, "height": 150, "type": "image", "meta": {"prompt": "chelsea slot 2"}},
            ],
            version_id=222,
        ),
    )

    corpus = rac.harvest_corpus(root)
    cards = {c["slug"]: c for c in corpus["cards"]}
    assert cards["paige"]["metadata_file"] == "RLY-thot_shot-KREA2-paige-v1-trigger-rlypaige.metadata.json"
    assert cards["paige"]["civitai_version_id"] == 111
    assert cards["paige"]["prefix_anomaly"] == 0

    assert cards["chelsea"]["author_still_count"] == 0
    assert cards["chelsea"]["civitai_image_count"] == 2
    assert cards["chelsea"]["prefix_anomaly"] == 1  # rllychelsea does not start with rly
    chelsea_imgs = [im for im in corpus["images"] if im["slug"] == "chelsea"]
    assert {im["image_id"] for im in chelsea_imgs} == {"chelsea:civitai:01", "chelsea:civitai:02"}
    assert all(im["source_kind"] == "civitai_only" for im in chelsea_imgs)


def test_backfill_txt_safety(tmp_path: Path) -> None:
    root = tmp_path / "RLY_Thot"
    char_dir = root / "Ada"
    author_dir = char_dir / "author"
    _write_json(char_dir / "character.json", {"slug": "ada", "name": "Ada"})
    _write_json(
        char_dir / "ada.metadata.json",
        _make_card_meta(
            ["rlyada"],
            [
                {"width": 64, "height": 96, "type": "image", "meta": {"prompt": "civitai only prompt"}},
                {"width": 64, "height": 96, "type": "image", "meta": {"prompt": "civitai slot 2"}},
            ],
        ),
    )
    # 1.jpg: matched to Civitai slot 1, NO embedded prompt -> MUST NOT backfill
    _save_disguised_png(author_dir / "1.jpg", size=(64, 96), text_chunks={})
    # 2.jpg: embedded prompt "Workflow attached." placeholder -> MUST NOT backfill
    _save_disguised_png(
        author_dir / "2.jpg",
        size=(64, 96),
        text_chunks={"parameters": "Workflow attached.\nSteps: 4"},
    )
    # 3.jpg: genuine embedded prompt, NO existing .txt -> SHOULD backfill
    _save_disguised_png(
        author_dir / "3.jpg",
        size=(64, 96),
        text_chunks={"parameters": "rlyada genuine embedded caption\nSteps: 8"},
    )
    # 4.jpg: genuine embedded prompt, existing .txt -> SKIP unless --overwrite
    _save_disguised_png(
        author_dir / "4.jpg",
        size=(64, 96),
        text_chunks={"parameters": "rlyada new caption\nSteps: 8"},
    )
    (author_dir / "4.txt").write_text("existing caption", encoding="utf-8")

    # Dry-run writes NOTHING
    dry = rac.harvest_corpus(root, backfill_txt=True, dry_run=True)
    assert not (author_dir / "1.txt").exists()
    assert not (author_dir / "2.txt").exists()
    assert not (author_dir / "3.txt").exists()
    assert (author_dir / "4.txt").read_text(encoding="utf-8") == "existing caption"
    assert dry["summary"]["backfill"]["candidates"] == 1
    assert dry["summary"]["backfill"]["written"] == 0
    assert dry["summary"]["backfill"]["skipped_existing"] == 1

    # Real run without --overwrite writes ONLY 3.txt
    run1 = rac.harvest_corpus(root, backfill_txt=True, overwrite=False, dry_run=False)
    assert not (author_dir / "1.txt").exists()
    assert not (author_dir / "2.txt").exists()
    assert (author_dir / "3.txt").read_text(encoding="utf-8").strip() == "rlyada genuine embedded caption"
    assert (author_dir / "4.txt").read_text(encoding="utf-8") == "existing caption"
    assert run1["summary"]["backfill"]["written"] == 1
    assert run1["summary"]["backfill"]["skipped_existing"] == 1

    # Real run with --overwrite replaces 4.txt
    rac.harvest_corpus(root, backfill_txt=True, overwrite=True, dry_run=False)
    assert (author_dir / "4.txt").read_text(encoding="utf-8").strip() == "rlyada new caption"


def test_symlink_outside_root_containment(tmp_path: Path) -> None:
    root = tmp_path / "RLY_Thot"
    outside = tmp_path / "outside"
    outside.mkdir(parents=True)
    secret_img = outside / "secret.jpg"
    _save_disguised_png(
        secret_img,
        size=(64, 96),
        text_chunks={"parameters": "SECRET OUTSIDE PROMPT\nSteps: 4"},
    )

    char_dir = root / "Eva"
    author_dir = char_dir / "author"
    author_dir.mkdir(parents=True)
    _write_json(char_dir / "character.json", {"slug": "eva", "name": "Eva"})
    _write_json(char_dir / "eva.metadata.json", _make_card_meta(["rlyeva"], []))

    link_path = author_dir / "1.jpg"
    try:
        os.symlink(secret_img, link_path)
    except OSError:
        pytest.skip("os.symlink not permitted in this Windows environment")

    corpus = rac.harvest_corpus(root)
    assert corpus["summary"]["skipped_outside_root"] >= 1
    assert corpus["images"] == []
    assert corpus["prompts"] == []


def test_cli_dry_run_and_json_out(tmp_path: Path) -> None:
    root = tmp_path / "RLY_Thot"
    char_dir = root / "Zoe"
    _write_json(char_dir / "character.json", {"slug": "zoe", "name": "Zoe"})
    _write_json(char_dir / "zoe.metadata.json", _make_card_meta(["rlyzoe"], []))
    db_path = tmp_path / "should_not_exist.db"
    json_out = tmp_path / "summary.json"

    rc = rac.main(
        [
            "--root",
            str(root),
            "--schema",
            str(SCHEMA_PATH),
            "--db",
            str(db_path),
            "--json-out",
            str(json_out),
            "--dry-run",
        ]
    )
    assert rc == 0
    assert not db_path.exists()
    data = json.loads(json_out.read_text(encoding="utf-8"))
    assert data["card_count"] == 1
    assert data["dry_run"] is True
    assert math.isfinite(0.0)


def test_so_generation_info_zero_steps_and_size_not_falsy_fallback() -> None:
    texts = {
        "so_loader_core_diffusion_model": json.dumps("model.safetensors"),
        "so_generation_info": json.dumps({"steps": 0, "width": 0, "height": 0}),
    }
    fallback_kv = {"Steps": "12", "Size": "832x1216"}
    _, recipe_dict, _, has_so = rac._extract_so_payload(texts, fallback_kv)
    assert has_so is True
    assert recipe_dict is not None
    assert recipe_dict["steps"] == 0
    assert recipe_dict["size_text"] == "0x0"


def test_corpus_meta_workflow_count_counts_distinct_images(tmp_path: Path) -> None:
    root = tmp_path / "RLY_Thot"
    char_dir = root / "Nia"
    author_dir = char_dir / "author"
    author_dir.mkdir(parents=True)
    _write_json(char_dir / "character.json", {"slug": "nia", "name": "Nia"})
    _write_json(char_dir / "nia.metadata.json", _make_card_meta(["rlynia"], []))
    wf = {
        "nodes": [
            {"id": 1, "type": "UNETLoader", "widgets_values": ["a.safetensors"]},
            {"id": 2, "type": "VAELoader", "widgets_values": ["v.safetensors"]},
        ]
    }
    pr = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": "a.safetensors"}},
        "2": {
            "class_type": "KSampler",
            "inputs": {
                "steps": 6,
                "cfg": 1.0,
                "sampler_name": "er_sde",
                "scheduler": "simple",
                "denoise": 1.0,
            },
        },
    }
    _save_disguised_png(
        author_dir / "01.jpg",
        (64, 64),
        {"workflow": json.dumps(wf), "prompt": json.dumps(pr)},
    )

    db_path = tmp_path / "corpus.db"
    corpus = rac.harvest_corpus(root)
    rac.write_sqlite_atomic(corpus, SCHEMA_PATH, db_path)
    conn = sqlite3.connect(str(db_path))
    try:
        wf_count = conn.execute("SELECT workflow_count FROM corpus_meta").fetchone()[0]
        node_rows = conn.execute("SELECT COUNT(*) FROM workflow_node").fetchone()[0]
    finally:
        conn.close()
    assert node_rows == 4
    assert wf_count == 1


# ---------------------------------------------------------------------------
# ADR-0044 hardening regression tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("bad", ["NaN", "Infinity", "-Infinity"])
def test_safe_json_loads_rejects_nonfinite_constants(bad: str) -> None:
    assert rac._safe_json_loads(bad) is None
    assert rac._safe_json_loads(f'{{"x": {bad}}}') is None
    assert rac._safe_json_loads(f"[1, {bad}]") is None
    assert rac._safe_json_loads('{"x": 1}') == {"x": 1}


def test_read_bounded_json_file_rejects_nonfinite(tmp_path: Path) -> None:
    path = tmp_path / "bad.json"
    path.write_text('{"x": NaN}', encoding="utf-8")
    assert rac._read_bounded_json_file(path) is None


def test_backfill_only_unmatched_stills(tmp_path: Path) -> None:
    root = tmp_path / "RLY_Thot"
    char_dir = root / "Mia"
    author_dir = char_dir / "author"
    _write_json(char_dir / "character.json", {"slug": "mia", "name": "Mia"})
    _write_json(
        char_dir / "mia.metadata.json",
        _make_card_meta(
            ["rlymia"],
            [
                {"width": 64, "height": 96, "type": "image", "meta": {"prompt": "slot1"}},
                {"width": 64, "height": 96, "type": "image", "meta": {"prompt": "slot2"}},
            ],
        ),
    )
    # 1.jpg matched (64x96) with genuine embedded prompt -> must NOT write.
    _save_disguised_png(author_dir / "1.jpg", size=(64, 96), text_chunks={"parameters": "rlymia matched prompt\nSteps: 8"})
    # 2.jpg dim_mismatch (32x48 vs 64x96) -> SHOULD write.
    _save_disguised_png(author_dir / "2.jpg", size=(32, 48), text_chunks={"parameters": "rlymia mismatch prompt\nSteps: 8"})
    # 3.jpg extra_beyond_civitai -> SHOULD write.
    _save_disguised_png(author_dir / "3.jpg", size=(64, 96), text_chunks={"parameters": "rlymia extra prompt\nSteps: 8"})

    dry = rac.harvest_corpus(root, backfill_txt=True, dry_run=True)
    assert dry["summary"]["backfill"]["candidates"] == 2
    assert dry["summary"]["backfill"]["written"] == 0
    assert not (author_dir / "2.txt").exists()

    run = rac.harvest_corpus(root, backfill_txt=True, dry_run=False)
    assert not (author_dir / "1.txt").exists()
    assert (author_dir / "2.txt").read_text(encoding="utf-8").strip() == "rlymia mismatch prompt"
    assert (author_dir / "3.txt").read_text(encoding="utf-8").strip() == "rlymia extra prompt"
    assert run["summary"]["backfill"]["candidates"] == 2
    assert run["summary"]["backfill"]["written"] == 2


def test_png_walk_chunk_count_and_total_budgets(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "many.jpg"
    ihdr = struct.pack(">IIBBBBB", 16, 16, 8, 2, 0, 0, 0)
    chunks = b"".join(_png_chunk(b"tEXt", f"k{i}\x00v{i}".encode()) for i in range(10))
    path.write_bytes(rac.PNG_SIGNATURE + _png_chunk(b"IHDR", ihdr) + chunks + _png_chunk(b"IEND", b""))
    monkeypatch.setattr(rac, "MAX_PNG_CHUNKS", 4)
    texts, _e, size, _x = rac._read_png_chunks(path)
    assert size == (16, 16)
    assert len(texts) <= 3  # walk stopped before exhausting all 10 tEXt chunks

    monkeypatch.setattr(rac, "MAX_PNG_CHUNKS", 10_000)
    monkeypatch.setattr(rac, "MAX_PNG_TOTAL_BYTES", 20)
    texts2, _e2, _s2, _x2 = rac._read_png_chunks(path)
    assert len(texts2) <= 2


def test_image_pixel_and_file_size_gates(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from PIL import Image as PILImage

    before = PILImage.MAX_IMAGE_PIXELS
    jpeg_path = tmp_path / "big.jpg"
    _save_jpeg(jpeg_path, size=(64, 96))
    monkeypatch.setattr(rac, "MAX_IMAGE_PIXELS_LIMIT", 100)
    meta = rac._read_image_metadata(jpeg_path, "jpeg")
    assert meta["width"] is None  # header pixel gate skipped PIL sizing
    assert PILImage.MAX_IMAGE_PIXELS == before  # global never mutated

    monkeypatch.setattr(rac, "MAX_IMAGE_PIXELS_LIMIT", 50_000_000)
    monkeypatch.setattr(rac, "MAX_IMAGE_FILE_BYTES", 10)
    assert rac._read_image_metadata(jpeg_path, "jpeg")["width"] is None
    assert rac._compute_laplacian_var(jpeg_path) is None


def test_write_sidecar_atomic_fsync_and_no_overwrite_toctou(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    target = tmp_path / "1.txt"
    target.write_text("original", encoding="utf-8")
    fsync_calls: list[int] = []
    real_fsync = os.fsync
    monkeypatch.setattr(os, "fsync", lambda fd: (fsync_calls.append(fd), real_fsync(fd))[1])

    with pytest.raises(FileExistsError):
        rac._write_sidecar_atomic(target, "racer", overwrite=False)
    assert target.read_text(encoding="utf-8") == "original"
    assert fsync_calls  # flushed+fsynced before the exclusive link attempt
    assert not list(tmp_path.glob(".*.tmp.txt"))

    rac._write_sidecar_atomic(target, "replaced", overwrite=True)
    assert target.read_text(encoding="utf-8").strip() == "replaced"
    fresh = tmp_path / "2.txt"
    rac._write_sidecar_atomic(fresh, "fresh caption", overwrite=False)
    assert fresh.read_text(encoding="utf-8").strip() == "fresh caption"


def test_harvest_prefers_media_author_dir_without_merging_shelf(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "RLY_Thot"
    char_dir = root / "Bea"
    shelf_author = char_dir / "author"
    shelf_author.mkdir(parents=True)
    _write_json(char_dir / "character.json", {"slug": "bea", "name": "Bea"})
    _write_json(char_dir / "bea.metadata.json", _make_card_meta(["rlybea"], []))
    _save_jpeg(shelf_author / "shelf.jpg")

    media = tmp_path / "media_vault"
    vault_author = media / "author" / "bea"
    vault_author.mkdir(parents=True)
    _save_jpeg(vault_author / "vault.jpg")
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))

    corpus = rac.harvest_corpus(root)
    local = [row for row in corpus["images"] if row["source_kind"] == "local_still"]
    assert [row["file_name"] for row in local] == ["vault.jpg"]
    assert local[0]["rel_path"] == "vault:bea/vault.jpg"


def test_harvest_falls_back_to_shelf_author_when_media_dir_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "RLY_Thot"
    char_dir = root / "Bea"
    shelf_author = char_dir / "author"
    shelf_author.mkdir(parents=True)
    _write_json(char_dir / "character.json", {"slug": "bea", "name": "Bea"})
    _write_json(char_dir / "bea.metadata.json", _make_card_meta(["rlybea"], []))
    _save_jpeg(shelf_author / "shelf.jpg")

    media = tmp_path / "media_vault"
    (media / "author").mkdir(parents=True)
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))

    corpus = rac.harvest_corpus(root)
    local = [row for row in corpus["images"] if row["source_kind"] == "local_still"]
    assert [row["file_name"] for row in local] == ["shelf.jpg"]
    assert local[0]["rel_path"] == "Bea/author/shelf.jpg"
    assert "falling back" in capsys.readouterr().err


def test_backfill_txt_does_not_write_into_media_vault_without_opt_in(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "RLY_Thot"
    char_dir = root / "Bea"
    char_dir.mkdir(parents=True)
    _write_json(char_dir / "character.json", {"slug": "bea", "name": "Bea"})
    _write_json(char_dir / "bea.metadata.json", _make_card_meta(["rlybea"], []))

    media = tmp_path / "media_vault"
    vault_author = media / "author" / "bea"
    vault_author.mkdir(parents=True)
    _save_disguised_png(
        vault_author / "1.jpg",
        size=(64, 96),
        text_chunks={"parameters": "rlybea vault embedded caption\nSteps: 8"},
    )
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))

    blocked = rac.harvest_corpus(root, backfill_txt=True, dry_run=False)
    assert not (vault_author / "1.txt").exists()
    assert blocked["summary"]["backfill"]["written"] == 0
    assert blocked["summary"]["backfill"]["skipped_vault"] == 1
    err = capsys.readouterr().err
    assert "read-only on the media vault" in err
    assert "--allow-vault-write" in err

    allowed = rac.harvest_corpus(
        root, backfill_txt=True, dry_run=False, allow_vault_write=True
    )
    assert (vault_author / "1.txt").read_text(encoding="utf-8").strip() == (
        "rlybea vault embedded caption"
    )
    assert allowed["summary"]["backfill"]["written"] == 1
    assert allowed["summary"]["backfill"]["skipped_vault"] == 0


def test_harvest_skips_vault_symlink_escaping_media_author_root(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "RLY_Thot"
    char_dir = root / "Bea"
    char_dir.mkdir(parents=True)
    _write_json(char_dir / "character.json", {"slug": "bea", "name": "Bea"})
    _write_json(char_dir / "bea.metadata.json", _make_card_meta(["rlybea"], []))

    media = tmp_path / "media_vault"
    vault_author = media / "author" / "bea"
    vault_author.mkdir(parents=True)
    outside = tmp_path / "outside.jpg"
    _save_jpeg(outside)
    try:
        os.symlink(outside, vault_author / "1.jpg")
    except OSError:
        pytest.skip("os.symlink not permitted in this Windows environment")
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))

    corpus = rac.harvest_corpus(root)
    assert corpus["summary"]["skipped_outside_root"] >= 1
    assert [row for row in corpus["images"] if row["source_kind"] == "local_still"] == []


def test_author_dir_is_media_vault_fails_closed_when_media_root_reread_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    media = tmp_path / "media_vault"
    vault_author = media / "author" / "bea"
    vault_author.mkdir(parents=True)
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))

    def _boom() -> Path:
        raise cast_paths.CastPathError("media_root re-read failed")

    monkeypatch.setattr(cast_paths, "media_author_root", _boom)
    monkeypatch.setattr(rac.cast_paths, "media_author_root", _boom)
    with pytest.raises(cast_paths.CastPathError, match="media_root re-read failed"):
        rac._author_dir_is_media_vault(vault_author)


def test_backfill_txt_fails_closed_when_media_root_reread_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "RLY_Thot"
    char_dir = root / "Bea"
    char_dir.mkdir(parents=True)
    _write_json(char_dir / "character.json", {"slug": "bea", "name": "Bea"})
    _write_json(char_dir / "bea.metadata.json", _make_card_meta(["rlybea"], []))

    media = tmp_path / "media_vault"
    vault_author = media / "author" / "bea"
    vault_author.mkdir(parents=True)
    _save_disguised_png(
        vault_author / "1.jpg",
        size=(64, 96),
        text_chunks={"parameters": "rlybea vault embedded caption\nSteps: 8"},
    )
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))

    real_media_author_root = cast_paths.media_author_root
    calls = {"n": 0}

    def _reread() -> Path | None:
        calls["n"] += 1
        if calls["n"] > 2:
            raise cast_paths.CastPathError("media_root re-read failed")
        return real_media_author_root()

    monkeypatch.setattr(cast_paths, "media_author_root", _reread)
    monkeypatch.setattr(rac.cast_paths, "media_author_root", _reread)

    with pytest.raises(cast_paths.CastPathError, match="media_root re-read failed"):
        rac.harvest_corpus(root, backfill_txt=True, dry_run=False)
    assert not (vault_author / "1.txt").exists()


def test_harvest_rejected_vault_dir_fails_closed_without_empty_stills(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "RLY_Thot"
    char_dir = root / "Bea"
    shelf_author = char_dir / "author"
    shelf_author.mkdir(parents=True)
    _write_json(char_dir / "character.json", {"slug": "bea", "name": "Bea"})
    _write_json(char_dir / "bea.metadata.json", _make_card_meta(["rlybea"], []))
    _save_jpeg(shelf_author / "shelf.jpg")

    media = tmp_path / "media_vault"
    author_root = media / "author"
    author_root.mkdir(parents=True)
    outside = tmp_path / "outside_vault"
    outside.mkdir()
    _save_jpeg(outside / "leak.jpg")
    link = author_root / "bea"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except OSError:
        link = author_root / "bea"
    if not os.path.lexists(link) and os.name == "nt":
        completed = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link), str(outside)],
            capture_output=True,
            text=True,
            check=False,
        )
        if completed.returncode != 0 or not os.path.lexists(link):
            pytest.skip("directory symlink and junction creation are unavailable")
    elif not os.path.lexists(link):
        pytest.skip("directory symlinks are not available")
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))

    with pytest.raises(cast_paths.CastPathError, match="escapes|containment|rejected"):
        rac.harvest_corpus(root)


def test_empty_vault_hit_does_not_merge_shelf_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "RLY_Thot"
    char_dir = root / "Bea"
    shelf_author = char_dir / "author"
    shelf_author.mkdir(parents=True)
    _write_json(char_dir / "character.json", {"slug": "bea", "name": "Bea"})
    _write_json(char_dir / "bea.metadata.json", _make_card_meta(["rlybea"], []))
    _save_jpeg(shelf_author / "shelf.jpg")

    media = tmp_path / "media_vault"
    (media / "author" / "bea").mkdir(parents=True)
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))

    corpus = rac.harvest_corpus(root)
    local = [row for row in corpus["images"] if row["source_kind"] == "local_still"]
    assert local == []
    assert corpus["cards"][0]["author_still_count"] == 0


def test_cli_blank_media_root_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "RLY_Thot"
    char_dir = root / "Zoe"
    _write_json(char_dir / "character.json", {"slug": "zoe", "name": "Zoe"})
    _write_json(char_dir / "zoe.metadata.json", _make_card_meta(["rlyzoe"], []))
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", "")

    rc = rac.main(
        [
            "--root",
            str(root),
            "--schema",
            str(SCHEMA_PATH),
            "--db",
            str(tmp_path / "should_not_exist.db"),
            "--dry-run",
        ]
    )
    captured = capsys.readouterr()
    assert rc != 0
    assert "VEIL_RLY_MEDIA_ROOT" in captured.err
    assert "Traceback" not in captured.err
    assert "Traceback" not in captured.out


def test_cli_missing_media_root_dir_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "RLY_Thot"
    char_dir = root / "Zoe"
    _write_json(char_dir / "character.json", {"slug": "zoe", "name": "Zoe"})
    _write_json(char_dir / "zoe.metadata.json", _make_card_meta(["rlyzoe"], []))
    missing = tmp_path / "missing_media_vault"
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(missing))

    rc = rac.main(
        [
            "--root",
            str(root),
            "--schema",
            str(SCHEMA_PATH),
            "--db",
            str(tmp_path / "should_not_exist.db"),
            "--dry-run",
        ]
    )
    captured = capsys.readouterr()
    assert rc != 0
    assert "VEIL_RLY_MEDIA_ROOT" in captured.err
    assert "Traceback" not in captured.err
    assert "Traceback" not in captured.out
