"""Hermetic tests for scripts/rly_author_macro_report.py (ADR 0044 Wave 1B)."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "scripts"
DDL_PATH = REPO_ROOT / "docs" / "rly" / "schema" / "rly_author_corpus_v1.sql"
LIVE_WORKFLOW_PATH = (
    REPO_ROOT
    / "ComfyUI-Art"
    / "user"
    / "default"
    / "workflows"
    / "Bench"
    / "RLY"
    / "RLY_Character_Still.json"
)
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import rly_author_macro_report as macro  # noqa: E402

SCRIPT_RE = re.compile(r"<script>(.*?)</script>", re.DOTALL | re.IGNORECASE)


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _create_db(
    db_path: Path,
    *,
    include_workflows: bool = True,
    include_recipes: bool = True,
    include_sharpness: bool = True,
    include_cards: bool = True,
) -> Path:
    ddl_text = DDL_PATH.read_text(encoding="utf-8")
    ddl_sha = hashlib.sha256(ddl_text.encode("utf-8")).hexdigest()
    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute("PRAGMA journal_mode = DELETE;")
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.executescript(ddl_text)

        cards = (
            [
                (
                    "amara",
                    "Amara",
                    "amara.metadata.json",
                    "rlyamara",
                    json.dumps(["rlyamara", "black woman"]),
                    2,
                    "Krea-2",
                    1001,
                    2001,
                    "authorA",
                    json.dumps({"downloads": 120}),
                    2,
                    0,
                    2,
                    "rlyamara",
                    0,
                ),
                (
                    "annika",
                    "Annika </script><script>alert(1)</script>",
                    "annika.metadata.json",
                    "rllyannika",
                    json.dumps(["rllyannika", "blonde hair"]),
                    2,
                    "Krea-2",
                    1002,
                    2002,
                    "authorA",
                    json.dumps({"downloads": 95}),
                    1,
                    1,
                    1,
                    "rlyannika",
                    1,
                ),
                (
                    "adeline",
                    "Adeline",
                    "adeline.metadata.json",
                    "rlyadeline",
                    json.dumps(["rlyadeline"]),
                    1,
                    "Krea-2",
                    1003,
                    2003,
                    "authorA",
                    json.dumps({"downloads": 200}),
                    1,
                    0,
                    1,
                    "rlyadeline",
                    0,
                ),
            ]
            if include_cards
            else []
        )

        images = (
            [
                (
                    "amara:01",
                    "amara",
                    "local_still",
                    "01.jpg",
                    "Amara/author/01.jpg",
                    "01",
                    0,
                    "matched",
                    "PNG",
                    1,
                    0,
                    832,
                    1216,
                    832,
                    1216,
                    round(832 / 1216, 4),
                    123456,
                    4,
                    "image",
                    1,
                    1,
                    1 if include_workflows else 0,
                    1 if include_workflows else 0,
                    1,
                    0,
                    0,
                    155.5 if include_sharpness else None,
                ),
                (
                    "amara:02",
                    "amara",
                    "local_still",
                    "02.jpg",
                    "Amara/author/02.jpg",
                    "02",
                    None,
                    "extra_beyond_civitai",
                    "PNG",
                    1,
                    0,
                    1024,
                    1024,
                    None,
                    None,
                    1.0,
                    98765,
                    2,
                    "image",
                    1,
                    0,
                    0,
                    0,
                    0,
                    1,
                    0,
                    210.25 if include_sharpness else None,
                ),
                (
                    "annika:01",
                    "annika",
                    "local_still",
                    "01.jpg",
                    "Annika/author/01.jpg",
                    "01",
                    0,
                    "dim_mismatch",
                    "JPEG",
                    0,
                    0,
                    768,
                    1152,
                    832,
                    1216,
                    round(768 / 1152, 4),
                    88000,
                    4,
                    "image",
                    1,
                    1,
                    0,
                    0,
                    0,
                    0,
                    0,
                    90.0 if include_sharpness else None,
                ),
                (
                    "annika:mp4",
                    "annika",
                    "local_mp4",
                    "clip.jpg",
                    "Annika/author/clip.jpg",
                    "clip",
                    None,
                    "unmatched_video",
                    "MP4",
                    0,
                    1,
                    None,
                    None,
                    None,
                    None,
                    None,
                    500000,
                    None,
                    "video",
                    0,
                    0,
                    0,
                    0,
                    0,
                    0,
                    0,
                    None,
                ),
                (
                    "adeline:01",
                    "adeline",
                    "local_still",
                    "01.jpg",
                    "Adeline/author/01.jpg",
                    "01",
                    0,
                    "matched",
                    "PNG",
                    1,
                    0,
                    832,
                    1216,
                    832,
                    1216,
                    round(832 / 1216, 4),
                    111000,
                    2,
                    "image",
                    1,
                    1,
                    0,
                    0,
                    0,
                    0,
                    0,
                    None,
                ),
            ]
            if include_cards
            else []
        )

        prompts = (
            [
                (
                    "amara:01",
                    "amara",
                    "so_prompt_core",
                    1,
                    "rlyamara black woman wearing #ff00aa top, ample headroom above head",
                    "",
                    10,
                    66,
                    1,
                    json.dumps(["#ff00aa"]),
                    1,
                    1,
                    1,
                    json.dumps(["double_space"]),
                ),
                (
                    "amara:01",
                    "amara",
                    "civitai_slot",
                    0,
                    "rlyamara black woman alt prompt",
                    "",
                    5,
                    31,
                    0,
                    json.dumps([]),
                    1,
                    1,
                    0,
                    json.dumps([]),
                ),
                (
                    "annika:01",
                    "annika",
                    "png_parameters",
                    1,
                    "rllyannika standing near window </script><script>alert(1)</script>",
                    "blurry",
                    6,
                    65,
                    0,
                    json.dumps([]),
                    1,
                    0,
                    0,
                    json.dumps(["html_tag"]),
                ),
                (
                    "adeline:01",
                    "adeline",
                    "civitai_slot",
                    1,
                    "rlyadeline candid daylight portrait",
                    "",
                    4,
                    34,
                    0,
                    json.dumps([]),
                    1,
                    1,
                    0,
                    json.dumps([]),
                ),
            ]
            if include_cards
            else []
        )

        recipes = (
            [
                (
                    "amara:01",
                    "amara",
                    "so_loader_core",
                    1,
                    "Krea-2\\krea2Turbo_v10_2951489.safetensors",
                    "abc123",
                    "fp8_e4m3fn",
                    8,
                    1.5,
                    "res_2s",
                    "beta",
                    0.95,
                    3.2,
                    "42",
                    "qwen_image_vae.safetensors",
                    "qwen3vl_4b_fp8_scaled.safetensors",
                    "832x1216",
                    "comfyui",
                    "{}",
                ),
                (
                    "annika:01",
                    "annika",
                    "civitai_meta",
                    1,
                    "sickOllie_krea2_full_bf16.safetensors",
                    "def456",
                    "bf16",
                    6,
                    1.0,
                    "er_sde",
                    "beta57",
                    1.0,
                    2.5,
                    "99",
                    "qwen_image_vae.safetensors",
                    "qwen3vl_4b_fp8_scaled.safetensors",
                    "768x1152",
                    "civitai",
                    "{}",
                ),
            ]
            if (include_cards and include_recipes)
            else []
        )

        loras = (
            [
                ("amara:01", "amara", "so_loader_core", "main", "amara.safetensors", None, "h1", 0.85, "LORA"),
                ("amara:01", "amara", "so_loader_core", "secondary", "detailer_v2.safetensors", None, "h2", 0.35, "LORA"),
                ("annika:01", "annika", "civitai_meta", "civitai_resource", "SkinFix", 777123, "h3", 0.4, "LORA"),
            ]
            if (include_cards and include_recipes)
            else []
        )

        wf_nodes = (
            [
                (
                    "amara:01",
                    "amara",
                    "workflow",
                    "10",
                    "UNETLoader",
                    json.dumps(["krea2Turbo_v10_2951489.safetensors", "fp8_e4m3fn"]),
                ),
                (
                    "amara:01",
                    "amara",
                    "workflow",
                    "11",
                    "KSampler",
                    json.dumps([1234, "fixed", 6, 1.5, "res_2s", "beta", 0.9]),
                ),
                (
                    "amara:01",
                    "amara",
                    "workflow",
                    "12",
                    "ModelSamplingAuraFlow",
                    json.dumps([3.5]),
                ),
                (
                    "amara:01",
                    "amara",
                    "prompt",
                    "99",
                    "Power Lora Loader (rgthree)",
                    json.dumps({"lora_01": {"strength": 0.8}, "model": ["10", 0]}),
                ),
                (
                    "amara:01",
                    "amara",
                    "prompt",
                    "100",
                    "VAELoader",
                    json.dumps({"vae_name": "qwen_image_vae.safetensors"}),
                ),
            ]
            if (include_cards and include_workflows)
            else []
        )

        with conn:
            conn.execute(
                """
                INSERT INTO corpus_meta (
                    id, schema_version, ddl_sha256, card_count, image_count,
                    prompt_count, recipe_count, workflow_count, built_at_utc
                ) VALUES (1, 'rly.author_corpus.v1', ?, ?, ?, ?, ?, ?, '2026-12-23T00:00:00Z')
                """,
                (ddl_sha, len(cards), len(images), len(prompts), len(recipes), 1 if (include_cards and include_workflows) else 0),
            )
            conn.executemany(
                "INSERT INTO card VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                cards,
            )
            conn.executemany(
                "INSERT INTO image VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                images,
            )
            conn.executemany(
                "INSERT INTO prompt (image_id, slug, prompt_source, is_canonical, prompt_text, negative_text, word_count, char_count, has_hex_color, hex_tokens_json, has_primary_trigger, has_all_secondary, has_headroom_term, artifact_flags_json) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                prompts,
            )
            conn.executemany(
                "INSERT INTO recipe (image_id, slug, recipe_source, is_canonical, model_name, model_hash, weight_dtype, steps, cfg_scale, sampler, scheduler, denoise, model_shift, seed, vae_name, clip_name, size_text, engine, raw_json) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                recipes,
            )
            conn.executemany(
                "INSERT INTO lora_usage (image_id, slug, usage_source, role, name_or_file, civitai_version_id, lora_hash, strength, resource_type) VALUES (?,?,?,?,?,?,?,?,?)",
                loras,
            )
            conn.executemany(
                "INSERT INTO workflow_node (image_id, slug, graph_source, node_id, node_type, widgets_json) VALUES (?,?,?,?,?,?)",
                wf_nodes,
            )
    finally:
        conn.close()
    return db_path


def _create_alignments(path: Path) -> Path:
    doc = {
        "schema": "rly.prompt_alignment.v1",
        "characters": [
            {
                "slug": "amara",
                "trigger": "rlyamara",
                "helper_words": ["black woman"],
                "first_run_prompt": "a young woman (rlyamara), dark skin, african american",
            },
            {
                "slug": "annika",
                "trigger": "rllyannika",
                "helper_words": ["blonde hair"],
                "first_run_prompt": "a young woman (rllyannika), blonde hair, light skin",
            },
            {
                "slug": "adeline",
                "trigger": "rlyadeline",
                "helper_words": [],
                "first_run_prompt": "a young woman (rlyadeline), brown hair",
            },
        ],
    }
    path.write_text(json.dumps(doc, indent=2), encoding="utf-8")
    return path


def _extract_embedded_payload(html_text: str) -> dict:
    match = SCRIPT_RE.search(html_text)
    assert match is not None
    script_body = match.group(1)
    prefix = "const PAYLOAD = "
    start = script_body.index(prefix) + len(prefix)
    end = script_body.index(";\nconst ITEMS", start)
    return json.loads(script_body[start:end])


def test_readonly_open_missing_and_no_sidecar_mutation(tmp_path: Path) -> None:
    missing = tmp_path / "does_not_exist.db"
    with pytest.raises(FileNotFoundError):
        macro.open_corpus_readonly(missing)
    assert not missing.exists()

    # Path with spaces exercises URL encoding in _ro_uri.
    spaced_dir = tmp_path / "dir with spaces"
    spaced_dir.mkdir()
    db_path = _create_db(spaced_dir / "author corpus.db")
    before_sha = _sha256_file(db_path)

    conn = macro.open_corpus_readonly(db_path)
    try:
        with pytest.raises(sqlite3.OperationalError):
            conn.execute("DELETE FROM card")
    finally:
        conn.close()

    assert _sha256_file(db_path) == before_sha
    assert not Path(str(db_path) + "-wal").exists()
    assert not Path(str(db_path) + "-journal").exists()


def test_rly_character_positional_widgets_are_character_plate_strength() -> None:
    mapped = macro._parse_widgets_dict(
        "Chromatic_RLYCharacter",
        ["Phoenix", "01.jpg", 1.0, False, 0.0, 0.8, 1.0, 1.0, 0.2],
    )
    assert mapped["character"] == "Phoenix"
    assert mapped["plate"] == "01.jpg"
    assert mapped["strength"] == 1.0
    parsed = macro.parse_workflow_json(
        {
            "nodes": [
                {
                    "id": 2,
                    "type": "Chromatic_RLYCharacter",
                    "widgets_values": ["Phoenix", "01.jpg", 1.0],
                }
            ]
        }
    )
    assert parsed["semantic_defaults"]["lora_strength"]["distribution"][0]["value"] == "1"


def test_workflow_parser_ignores_pos_size_and_node_ids() -> None:
    gui_a = {
        "nodes": [
            {
                "id": 1,
                "type": "KSampler",
                "pos": [0, 0],
                "size": [100, 100],
                "widgets_values": [123, "fixed", 12, 1.0, "euler", "simple", 1.0],
            },
            {
                "id": 2,
                "type": "VAELoader",
                "pos": [20, 40],
                "size": [200, 60],
                "widgets_values": ["qwen_image_vae.safetensors"],
            },
        ]
    }
    gui_b = {
        "nodes": [
            {
                "id": 999,
                "type": "KSampler",
                "pos": [5000, -300],
                "size": [800, 900],
                "widgets_values": [123, "fixed", 12, 1.0, "euler", "simple", 1.0],
            },
            {
                "id": 42,
                "type": "VAELoader",
                "pos": [999, 999],
                "size": [10, 10],
                "widgets_values": ["qwen_image_vae.safetensors"],
            },
        ]
    }
    parsed_a = macro.parse_workflow_json(gui_a)
    parsed_b = macro.parse_workflow_json(gui_b)
    assert parsed_a == parsed_b

    api_graph = {
        "77": {
            "class_type": "KSampler",
            "inputs": {
                "model": ["10", 0],
                "steps": 12,
                "cfg": 1.0,
                "sampler_name": "euler",
                "scheduler": "simple",
                "denoise": 1.0,
            },
        },
        "88": {
            "class_type": "VAELoader",
            "inputs": {"vae_name": "qwen_image_vae.safetensors"},
        },
    }
    parsed_api = macro.parse_workflow_json(api_graph)
    assert parsed_api["graph_source"] == "prompt"
    assert parsed_api["node_type_counts"] == parsed_a["node_type_counts"]
    assert parsed_api["semantic_defaults"] == parsed_a["semantic_defaults"]


def test_full_macro_report_markdown_json_and_html(tmp_path: Path) -> None:
    db_path = _create_db(tmp_path / "corpus.db")
    align_path = _create_alignments(tmp_path / "prompt_alignments.json")
    before_db_sha = _sha256_file(db_path)
    before_align_sha = _sha256_file(align_path)

    report_out = tmp_path / "macro_report.md"
    json_out = tmp_path / "macro_summary.json"
    html_none = tmp_path / "dashboard_none.html"
    html_rel = tmp_path / "dashboard_rel.html"

    rc = macro.main(
        [
            "--db",
            str(db_path),
            "--workflow",
            str(LIVE_WORKFLOW_PATH),
            "--prompt-alignments",
            str(align_path),
            "--report-out",
            str(report_out),
            "--json-out",
            str(json_out),
            "--html-out",
            str(html_none),
            "--link-mode",
            "none",
        ]
    )
    assert rc == 0

    rc2 = macro.main(
        [
            "--db",
            str(db_path),
            "--workflow",
            str(LIVE_WORKFLOW_PATH),
            "--prompt-alignments",
            str(align_path),
            "--html-out",
            str(html_rel),
            "--link-mode",
            "relative",
        ]
    )
    assert rc2 == 0

    # Strict finite JSON check.
    raw_json = json_out.read_text(encoding="utf-8")
    data = json.loads(raw_json)
    assert json.dumps(data, allow_nan=False)

    # Coverage & recovery.
    assert data["coverage"]["cards"] == 3
    assert data["coverage"]["images"] == 5
    assert data["coverage"]["is_disguised_png"] == 3
    assert data["coverage"]["is_ftyp_video"] == 1
    assert data["coverage"]["prompts"]["total"] == 4
    assert data["coverage"]["prompts"]["canonical"] == 3
    assert data["coverage"]["recipes"]["canonical"] == 2
    assert data["coverage"]["laplacian_sharpness"]["count"] == 3

    # Workflow diff against live RLY_Character_Still.json.
    wdiff = data["workflow_diff"]
    assert wdiff["ignores_pos_size_node_ids"] is True
    author_only = {row["node_type"] for row in wdiff["author_only_node_types"]}
    studio_only = {row["node_type"] for row in wdiff["studio_only_node_types"]}
    shared = {row["node_type"] for row in wdiff["shared_node_types"]}
    assert "KSampler" in author_only
    assert "Power Lora Loader (rgthree)" in author_only
    assert "Chromatic_RLYCharacter" in studio_only
    assert {"UNETLoader", "VAELoader", "ModelSamplingAuraFlow"} <= shared
    deltas = {row["parameter"]: row for row in wdiff["parameter_deltas"]}
    assert deltas["steps"]["studio_value"] in {"5", "6"}
    assert deltas["steps"]["author_workflow_median"] == 6.0
    assert deltas["sampler"]["studio_value"] == "dpmpp_sde"
    assert deltas["sampler"]["author_workflow_primary"] == "res_2s"
    assert deltas["sampler"]["differs"] is True
    assert deltas["lora_strength"]["author_workflow_median"] == 0.8

    # Prompt alignments join (multi-trainedWords miss/hit + prefix_anomaly).
    join = data["prompt_anatomy"]["prompt_alignments_join"]
    assert join["multi_trained_words_cards"] == 2
    assert join["multi_tw_all_present_in_first_run"] == 1
    assert join["multi_tw_omitted_in_first_run"] == 1
    assert join["helper_words_omitted_cards"] == 1
    assert join["helper_words_present_cards"] == 1
    assert join["omitted_details"][0]["slug"] == "amara"
    assert join["omitted_details"][0]["missing_helper_words"] == ["black woman"]
    assert join["prefix_anomaly_count"] == 1
    assert join["prefix_anomalies"][0]["slug"] == "annika"
    assert join["filename_trigger_drift_count"] == 1
    assert join["filename_trigger_drift"][0]["slug"] == "annika"

    # Markdown report contains all required sections.
    md = report_out.read_text(encoding="utf-8")
    for heading in (
        "# RLY Author Corpus Macro Pipeline Report",
        "## Coverage & Recovery",
        "## Checkpoints & Quantization",
        "## Sampling Recipe & Resolutions",
        "## LoRA Usage",
        "## Workflow Graph Diff vs Studio Baseline",
        "## Prompt Anatomy & `trainedWords` Alignment",
    ):
        assert heading in md
    assert "amara" in md and "rllyannika" in md

    # HTML dashboard checks (--link-mode none & relative, escaping, <=3 metrics).
    html_none_text = html_none.read_text(encoding="utf-8")
    assert "</script><script>alert(1)</script>" not in html_none_text
    assert "<\\/script><script>alert(1)<\\/script>" in html_none_text
    payload_none = _extract_embedded_payload(html_none_text)
    assert payload_none["link_mode"] == "none"
    assert len(payload_none["metrics"]) <= 3
    for item in payload_none["items"]:
        assert item["href"] is None
        assert "path" not in item
        assert item.get("thumb") is None
    none_by_id = {it["id"]: it for it in payload_none["items"]}
    assert none_by_id["annika"]["label"] == "Annika </script><script>alert(1)</script>"

    html_rel_text = html_rel.read_text(encoding="utf-8")
    payload_rel = _extract_embedded_payload(html_rel_text)
    assert payload_rel["link_mode"] == "relative"
    assert len(payload_rel["metrics"]) <= 3
    by_id = {it["id"]: it for it in payload_rel["items"]}
    # Fix #7: relative hrefs are rebased from html_out.parent to the corpus
    # root (falling back to the original corpus-relative path across drives).
    try:
        expected_href = Path(
            os.path.relpath(str(macro.DEFAULT_CORPUS_ROOT / "Amara/author/01.jpg"), str(html_rel.parent))
        ).as_posix()
    except ValueError:
        expected_href = "Amara/author/01.jpg"
    assert by_id["amara"]["href"] == expected_href
    assert by_id["amara"]["prompts"] == 1
    assert by_id["amara"]["recipes"] == 1
    assert by_id["amara"]["w_med"] == 10.0

    # Strict read-only: neither DB nor prompt_alignments.json changed.
    assert _sha256_file(db_path) == before_db_sha
    assert _sha256_file(align_path) == before_align_sha


def test_empty_optional_tables_no_div_by_zero(tmp_path: Path) -> None:
    db_path = _create_db(
        tmp_path / "sparse.db",
        include_workflows=False,
        include_recipes=False,
        include_sharpness=False,
    )
    align_path = _create_alignments(tmp_path / "prompt_alignments.json")
    html_out = tmp_path / "sparse.html"
    md_out = tmp_path / "sparse.md"
    json_out = tmp_path / "sparse.json"

    rc = macro.main(
        [
            "--db",
            str(db_path),
            "--workflow",
            str(LIVE_WORKFLOW_PATH),
            "--prompt-alignments",
            str(align_path),
            "--html-out",
            str(html_out),
            "--report-out",
            str(md_out),
            "--json-out",
            str(json_out),
        ]
    )
    assert rc == 0
    data = json.loads(json_out.read_text(encoding="utf-8"))
    assert data["coverage"]["laplacian_sharpness"] is None
    assert data["checkpoints"]["canonical_recipe_rows"] == 0
    assert data["workflow_diff"]["author_graph_image_count"] == 0
    assert data["loras"]["total_rows"] == 0
    assert "_(none)_" in md_out.read_text(encoding="utf-8")
    assert html_out.is_file()


def test_completely_empty_db_clean(tmp_path: Path) -> None:
    db_path = _create_db(tmp_path / "empty.db", include_cards=False)
    align_path = _create_alignments(tmp_path / "prompt_alignments.json")
    html_out = tmp_path / "empty.html"
    rc = macro.main(
        [
            "--db",
            str(db_path),
            "--workflow",
            str(LIVE_WORKFLOW_PATH),
            "--prompt-alignments",
            str(align_path),
            "--html-out",
            str(html_out),
        ]
    )
    assert rc == 0
    payload = _extract_embedded_payload(html_out.read_text(encoding="utf-8"))
    assert len(payload["items"]) == 1
    assert payload["items"][0]["id"] == "__empty__"


# ---------------------------------------------------------------------------
# ADR-0044 hardening regression tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("bad", ["NaN", "Infinity", "-Infinity"])
def test_macro_safe_json_loads_rejects_nonfinite(bad: str) -> None:
    fallback = {"fallback": True}
    assert macro._safe_json_loads(f'{{"x": {bad}}}', fallback) is fallback
    assert macro._safe_json_loads('{"x": 1}', fallback) == {"x": 1}


def test_macro_safe_json_loads_recursion_fallback() -> None:
    deep = "[" * 5000 + "]" * 5000
    assert macro._safe_json_loads(deep, []) == []


def test_bounded_json_file_rejects_nonfinite_oversize_and_recursion(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text('{"x": Infinity}', encoding="utf-8")
    with pytest.raises(ValueError):
        macro._read_bounded_json_file(bad)

    big = tmp_path / "big.json"
    big.write_text('{"x": "aaaaaaaaaaaaaaaaaaaa"}', encoding="utf-8")
    with pytest.raises(ValueError):
        macro._read_bounded_json_file(big, max_bytes=8)

    deep = tmp_path / "deep.json"
    deep.write_text("[" * 5000 + "]" * 5000, encoding="utf-8")
    with pytest.raises(ValueError):
        macro._read_bounded_json_file(deep)


def test_main_returns_2_on_nonfinite_alignments_and_workflow(tmp_path: Path) -> None:
    db_path = _create_db(tmp_path / "corpus.db")
    align_path = _create_alignments(tmp_path / "prompt_alignments.json")
    align_path.write_text('{"characters": NaN}', encoding="utf-8")
    rc = macro.main(["--db", str(db_path), "--workflow", str(LIVE_WORKFLOW_PATH), "--prompt-alignments", str(align_path)])
    assert rc == 2

    align2 = _create_alignments(tmp_path / "align2.json")
    wf_bad = tmp_path / "wf.json"
    wf_bad.write_text('{"nodes": NaN}', encoding="utf-8")
    rc2 = macro.main(["--db", str(db_path), "--workflow", str(wf_bad), "--prompt-alignments", str(align2)])
    assert rc2 == 2

    align3 = _create_alignments(tmp_path / "align3.json")
    align3.write_text("[" * 5000 + "]" * 5000, encoding="utf-8")
    rc3 = macro.main(["--db", str(db_path), "--workflow", str(LIVE_WORKFLOW_PATH), "--prompt-alignments", str(align3)])
    assert rc3 == 2


def test_dashboard_rep_path_rebased_to_html_out(tmp_path: Path) -> None:
    db_path = _create_db(tmp_path / "corpus.db")
    corpus_root = tmp_path / "corpus"
    html_out = tmp_path / "out" / "dashboard.html"
    conn = macro.open_corpus_readonly(db_path)
    try:
        payload = macro.build_dashboard_payload(
            conn,
            {"coverage": {"cards": 3, "images": 5}},
            {},
            link_mode="relative",
            html_out=html_out,
            corpus_root=corpus_root,
        )
    finally:
        conn.close()
    by_id = {item["id"]: item for item in payload["items"]}
    assert by_id["amara"]["path"] == "../corpus/Amara/author/01.jpg"
    assert by_id["amara"]["thumb"] == "../corpus/Amara/author/01.jpg"

    # Another-drive target cannot be expressed relatively -> safe fallback.
    assert macro._rebase_rep_path("Amara/author/01.jpg", html_out, Path("Z:\\corpus")) == "Amara/author/01.jpg"
    # No html_out -> unchanged (covered by existing payload tests).
    assert macro._rebase_rep_path("Amara/author/01.jpg", html_out) != ""


def test_rebase_rep_path_resolves_vault_locator_under_media_author_root(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    media = tmp_path / "media_vault"
    vault_file = media / "author" / "bea" / "01.jpg"
    vault_file.parent.mkdir(parents=True)
    vault_file.write_bytes(b"vault")
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))
    html_out = tmp_path / "out" / "dashboard.html"
    html_out.parent.mkdir(parents=True)

    vault_rebased = macro._rebase_rep_path("vault:bea/01.jpg", html_out)
    expected_vault = Path(
        os.path.relpath(str(vault_file.resolve()), str(html_out.parent))
    ).as_posix()
    assert vault_rebased == expected_vault
    assert "RLY_Thot" not in vault_rebased
    assert (html_out.parent / vault_rebased).resolve() == vault_file.resolve()

    shelf_rebased = macro._rebase_rep_path("Bea/author/01.jpg", html_out)
    try:
        expected_shelf = Path(
            os.path.relpath(
                str(macro.DEFAULT_CORPUS_ROOT / "Bea/author/01.jpg"),
                str(html_out.parent),
            )
        ).as_posix()
    except ValueError:
        expected_shelf = "Bea/author/01.jpg"
    assert shelf_rebased == expected_shelf
    assert "vault:" not in shelf_rebased
    if expected_shelf != "Bea/author/01.jpg":
        assert (html_out.parent / shelf_rebased).resolve() == (
            macro.DEFAULT_CORPUS_ROOT / "Bea/author/01.jpg"
        ).resolve()


def test_rebase_rep_path_rejects_malformed_and_drive_relative_vault_locators(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    media = tmp_path / "media_vault"
    (media / "author" / "bea").mkdir(parents=True)
    vault_file = media / "author" / "bea" / "01.jpg"
    vault_file.write_bytes(b"vault")
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))
    html_out = tmp_path / "out" / "dashboard.html"
    html_out.parent.mkdir(parents=True)

    for bad in ("vault:../secret.png", "vault:/abs", "vault:bea/../../evil.png", "vault:bea/", "vault:bea/D:01.jpg"):
        assert macro._rebase_rep_path(bad, html_out) == ""

    # Cross-drive relpath failure emits a file:// URI rather than echoing vault:
    monkeypatch.setattr(macro.os.path, "relpath", lambda *_a, **_kw: (_ for _ in ()).throw(ValueError("different drives")))
    assert macro._rebase_rep_path("vault:bea/01.jpg", html_out) == vault_file.resolve().as_uri()
