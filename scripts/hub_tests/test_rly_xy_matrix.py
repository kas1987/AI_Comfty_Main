"""Hermetic tests for scripts/rly_xy_matrix.py (ADR 0043 Q4)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import rly_xy_matrix as matrix  # noqa: E402

SCRIPT_RE = re.compile(r"<script>(.*?)</script>", re.DOTALL | re.IGNORECASE)


def _schema_payload(**overrides) -> dict:
    payload = {
        "title": "Demo Matrix",
        "refs": [
            {
                "label": "Author 01",
                "thumb": "thumbs/author_01.jpg",
                "path": "refs/author_01.jpg",
            }
        ],
        "axes": [
            {"id": "ckpt", "label": "Checkpoint", "order_key": "ckpt_order"},
            {"id": "arm", "label": "Arm", "order_key": "arm_order"},
        ],
        "items": [
            {
                "id": "lomo__A",
                "ckpt": "lomo",
                "arm": "A",
                "ckpt_order": 0,
                "arm_order": 0,
                "label": "Lomo A",
                "thumb": "thumbs/lomo_A.jpg",
                "path": "stills/lomo_A.png",
                "cos_auth": 0.61,
                "cos_base": 0.40,
            },
            {
                "id": "lust__A",
                "ckpt": "lust",
                "arm": "A",
                "ckpt_order": 1,
                "arm_order": 0,
                "label": "Lust A",
                "thumb": "thumbs/lust_A.jpg",
                "path": "stills/lust_A.png",
                "cos_auth": 0.55,
                "cos_base": 0.33,
            },
        ],
        "metrics": [
            {"id": "cos_auth", "label": "ArcFace", "higher_is_better": True},
            {"id": "cos_base", "label": "Base leak", "higher_is_better": False},
        ],
        "default_y": "ckpt",
        "default_x": "arm",
        "filters": ["ckpt", "arm"],
    }
    payload.update(overrides)
    return payload


def _phoenix_payload() -> dict:
    return {
        "lomo_v50_fp8": {
            "A_old_zones": {
                "path": "stills/lomo_A.png",
                "thumb": "thumbs/lomo_A.jpg",
                "cos_auth": 0.5366,
                "cos_base": 0.4783,
                "mae_base": 27.04,
                "status": "committed",
            }
        },
        "lustify_v10_fp8": {
            "A_old_zones": {
                "path": "stills/lust_A.png",
                "thumb": "thumbs/lust_A.jpg",
                "cos_auth": 0.5906,
                "cos_base": 0.4059,
                "mae_base": 20.98,
                "status": "rejected_blur",
            }
        },
    }


def _extract_script(page: str) -> str:
    match = SCRIPT_RE.search(page)
    assert match is not None, "rendered HTML is missing a <script> block"
    return match.group(1)


def test_schema_rejects_empty_non_dict_and_nan() -> None:
    with pytest.raises(matrix.MatrixSchemaError, match="JSON object"):
        matrix.validate_payload(["not", "a", "dict"])
    with pytest.raises(matrix.MatrixSchemaError, match="JSON object"):
        matrix.validate_payload("nope")
    with pytest.raises(matrix.MatrixSchemaError, match="empty"):
        matrix.validate_payload({})
    bad = _schema_payload()
    bad["items"][0]["cos_auth"] = float("nan")
    with pytest.raises(matrix.MatrixSchemaError, match="non-finite"):
        matrix.validate_payload(bad)
    inf = _schema_payload()
    inf["items"][0]["cos_base"] = float("inf")
    with pytest.raises(matrix.MatrixSchemaError, match="non-finite"):
        matrix.validate_payload(inf)


def test_js_embed_escapes_script_breakers_and_comment() -> None:
    encoded = matrix.js_embed(
        {
            "label": "</script><script>alert(1)</script>",
            "note": "<!-- injected -->",
            "ls": "line\u2028sep",
            "ps": "para\u2029sep",
        }
    )
    assert "</script>" not in encoded
    assert "<!--" not in encoded
    assert "\u2028" not in encoded
    assert "\u2029" not in encoded
    assert "<\\/script>" in encoded
    assert "<\\!-- injected -->" in encoded
    parsed = json.loads(encoded.replace("<\\/", "</").replace("<\\!--", "<!--"))
    assert parsed["label"].startswith("</script>")


def test_placeholder_literal_is_not_resubstituted() -> None:
    payload = _schema_payload(title="Title __DATA_JSON__ stays")
    payload["items"][0]["label"] = "cell __DATA_JSON__ literal"
    page = matrix.render_html(payload, link_mode="none", output_dir=Path("."))
    assert page.count("const PAYLOAD = ") == 1
    assert "Title __DATA_JSON__ stays" in page
    script = _extract_script(page)
    assert "cell __DATA_JSON__ literal" in script
    assert script.strip().startswith("const PAYLOAD = ")


def test_script_injection_cannot_close_tag() -> None:
    payload = _schema_payload()
    payload["items"][0]["label"] = "</script><script>window.pwned=1</script>"
    payload["refs"][0]["label"] = "<!-- still a ref -->"
    page = matrix.render_html(payload, link_mode="relative", output_dir=Path("."))
    scripts = SCRIPT_RE.findall(page)
    assert len(scripts) == 1
    assert "window.pwned" in scripts[0]
    assert "</script>" not in scripts[0]
    assert "<!-- still a ref -->" not in page.split("<script>", 1)[1]


def test_link_mode_file_relative_none(tmp_path: Path) -> None:
    still = tmp_path / "stills" / "lomo_A.png"
    still.parent.mkdir(parents=True)
    still.write_bytes(b"png")
    html_dir = tmp_path / "out"
    html_dir.mkdir()
    payload = _schema_payload()
    payload["items"][0]["path"] = str(still)
    payload["items"][1]["path"] = str(tmp_path / "stills" / "lust_A.png")
    payload["refs"][0]["path"] = str(tmp_path / "refs" / "author_01.jpg")

    file_page = matrix.render_html(payload, link_mode="file", output_dir=html_dir)
    file_script = _extract_script(file_page)
    assert "file:///" in file_script
    assert still.resolve().as_posix() in file_script.replace("%3A", ":") or still.name in file_script

    rel_page = matrix.render_html(payload, link_mode="relative", output_dir=html_dir)
    rel_script = _extract_script(rel_page)
    assert "file:///" not in rel_script
    assert "../stills/lomo_A.png" in rel_script

    none_page = matrix.render_html(payload, link_mode="none", output_dir=html_dir)
    none_script = _extract_script(none_page)
    assert "file:///" not in none_script
    none_payload = json.loads(
        none_script.split("const PAYLOAD = ", 1)[1].split(";\n", 1)[0]
        .replace("<\\/", "</")
        .replace("<\\!--", "<!--")
    )
    assert none_payload["link_mode"] == "none"
    assert none_payload["items"][0]["href"] is None
    assert none_payload["refs"][0]["href"] is None
    assert "path" not in none_payload["items"][0]


def test_phoenix_dict_adapter() -> None:
    adapted = matrix.normalize_payload(_phoenix_payload(), title="Phoenix 3ckpt")
    assert adapted["title"] == "Phoenix 3ckpt"
    assert {axis["id"] for axis in adapted["axes"]} == {"ckpt", "arm"}
    ids = {item["id"] for item in adapted["items"]}
    assert ids == {"lomo_v50_fp8__A_old_zones", "lustify_v10_fp8__A_old_zones"}
    page = matrix.render_html(_phoenix_payload(), link_mode="relative", output_dir=Path("."))
    assert "lomo_v50_fp8__A_old_zones" in page
    assert "Compare Selected" in page
    assert "Swap X↔Y" in page


def test_write_matrix_html_is_atomic(tmp_path: Path) -> None:
    out = tmp_path / "index.html"
    matrix.write_matrix_html(_schema_payload(), out, link_mode="relative")
    assert out.is_file()
    leftovers = list(tmp_path.glob("*.tmp"))
    assert leftovers == []
    text = out.read_text(encoding="utf-8")
    assert "Demo Matrix" in text
    assert "__DATA_JSON__" not in text.split("<script>", 1)[0]


def test_extracted_script_passes_node_check(tmp_path: Path) -> None:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    page = matrix.render_html(_schema_payload(), link_mode="relative", output_dir=tmp_path)
    script_path = tmp_path / "matrix.js"
    script_path.write_text(_extract_script(page), encoding="utf-8")
    result = subprocess.run(
        [node, "--check", str(script_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def test_cli_writes_html(tmp_path: Path) -> None:
    src = tmp_path / "matrix.json"
    out = tmp_path / "view" / "index.html"
    src.write_text(json.dumps(_schema_payload()), encoding="utf-8")
    rc = matrix.main(
        ["--input", str(src), "--output", str(out), "--link-mode", "none"]
    )
    assert rc == 0
    assert out.is_file()
    assert "file:///" not in out.read_text(encoding="utf-8")


def _payload_json(page: str) -> dict:
    script = _extract_script(page)
    raw = script.split("const PAYLOAD = ", 1)[1].split(";\n", 1)[0]
    return json.loads(raw.replace("<\\/", "</").replace("<\\!--", "<!--"))


@pytest.mark.parametrize("link_mode", ["file", "relative", "none"])
@pytest.mark.parametrize(
    "bad",
    [
        "javascript:alert(1)",
        "JAVASCRIPT:alert(1)",
        "  javascript:alert(1)",
        "java\tscript:alert(1)",
        "data:text/html,hi",
        "vbscript:msgbox(1)",
        "//evil.example/x.png",
        "\\\\evil.example\\x.png",
    ],
)
def test_unsafe_href_and_thumb_are_dropped_on_items_and_refs(link_mode, bad) -> None:
    payload = _schema_payload()
    payload["items"][0]["path"] = bad
    payload["items"][0]["thumb"] = bad
    payload["refs"][0]["path"] = bad
    payload["refs"][0]["thumb"] = bad
    prepared = _payload_json(matrix.render_html(payload, link_mode=link_mode, output_dir=Path(".")))
    assert prepared["items"][0]["href"] in (None, "")
    assert prepared["items"][0]["thumb"] in (None, "")
    assert prepared["refs"][0]["href"] in (None, "")
    assert prepared["refs"][0]["thumb"] in (None, "")
    dumped = json.dumps(prepared)
    assert "javascript:" not in dumped.lower()
    assert "vbscript:" not in dumped.lower()
    assert "data:text/html" not in dumped.lower()


def test_thumb_for_rejects_unknown_link_mode() -> None:
    with pytest.raises(ValueError, match="link_mode"):
        matrix.thumb_for("https://example.test/thumb.jpg", link_mode="bogus", output_dir=Path("."))


def test_safe_http_https_file_and_relative_refs_are_kept() -> None:
    payload = _schema_payload()
    payload["items"][0]["path"] = "https://example.test/full.png"
    payload["items"][0]["thumb"] = "http://example.test/thumb.jpg"
    payload["refs"][0]["path"] = "file:///D:/refs/author_01.jpg"
    payload["refs"][0]["thumb"] = "thumbs/author_01.jpg"
    prepared = _payload_json(
        matrix.render_html(payload, link_mode="relative", output_dir=Path("."))
    )
    assert prepared["items"][0]["href"] == "https://example.test/full.png"
    assert prepared["items"][0]["thumb"] == "http://example.test/thumb.jpg"
    assert prepared["refs"][0]["href"] == "file:///D:/refs/author_01.jpg"
    assert prepared["refs"][0]["thumb"] == "thumbs/author_01.jpg"


def test_relative_thumbs_survive_none_and_relative_modes() -> None:
    payload = _schema_payload()
    none_payload = _payload_json(
        matrix.render_html(payload, link_mode="none", output_dir=Path("."))
    )
    assert none_payload["items"][0]["thumb"] == "thumbs/lomo_A.jpg"
    rel_payload = _payload_json(
        matrix.render_html(payload, link_mode="relative", output_dir=Path("."))
    )
    assert rel_payload["items"][0]["thumb"] == "thumbs/lomo_A.jpg"


def test_metrics_require_nonempty_string_id() -> None:
    missing_id = _schema_payload()
    missing_id["metrics"] = [{"key": "lap_1024", "label": "lap@1024"}]
    with pytest.raises(ValueError, match="id"):
        matrix.validate_payload(missing_id)

    empty_id = _schema_payload()
    empty_id["metrics"] = [{"id": "", "label": "lap@1024", "higher_is_better": True}]
    with pytest.raises(ValueError, match="id"):
        matrix.validate_payload(empty_id)

    blank_id = _schema_payload()
    blank_id["metrics"] = [{"id": "   ", "label": "lap@1024", "higher_is_better": True}]
    with pytest.raises(ValueError, match="id"):
        matrix.validate_payload(blank_id)

    non_string_id = _schema_payload()
    non_string_id["metrics"] = [{"id": 1024, "label": "lap@1024", "higher_is_better": True}]
    with pytest.raises(ValueError, match="id"):
        matrix.validate_payload(non_string_id)

    duplicate = _schema_payload()
    duplicate["metrics"] = [
        {"id": "lap_1024", "label": "lap@1024", "higher_is_better": True},
        {"id": "lap_1024", "label": "lap again", "higher_is_better": True},
    ]
    with pytest.raises(ValueError, match="duplicate metric id"):
        matrix.validate_payload(duplicate)

    valid = _schema_payload()
    valid["metrics"] = [
        {"id": "lap_1024", "label": "lap@1024", "higher_is_better": True}
    ]
    validated = matrix.validate_payload(valid)
    assert validated["metrics"] == [
        {"id": "lap_1024", "label": "lap@1024", "higher_is_better": True}
    ]


@pytest.mark.parametrize("padded", [" a", "a ", " a ", "\ta", "a\t"])
def test_s6_whitespace_padded_metric_id_rejected(padded: str) -> None:
    payload = _schema_payload()
    payload["metrics"] = [{"id": padded, "label": "lap@1024", "higher_is_better": True}]
    with pytest.raises(matrix.MatrixSchemaError, match="whitespace|id"):
        matrix.validate_payload(payload)


def test_s6_padded_metric_id_cannot_evade_duplicate_check() -> None:
    payload = _schema_payload()
    payload["metrics"] = [
        {"id": "lap_1024", "label": "lap@1024", "higher_is_better": True},
        {"id": "lap_1024 ", "label": "lap again", "higher_is_better": True},
    ]
    with pytest.raises(matrix.MatrixSchemaError, match="whitespace|duplicate"):
        matrix.validate_payload(payload)


def test_schema_requires_string_axis_labels_and_values() -> None:
    bad_id = _schema_payload()
    bad_id["axes"][0]["id"] = 1
    with pytest.raises(matrix.MatrixSchemaError, match="string"):
        matrix.validate_payload(bad_id)
    bad_label = _schema_payload()
    bad_label["axes"][0]["label"] = 9
    with pytest.raises(matrix.MatrixSchemaError, match="label must be a string"):
        matrix.validate_payload(bad_label)
    bad_value = _schema_payload()
    bad_value["items"][0]["ckpt"] = 3
    with pytest.raises(matrix.MatrixSchemaError, match="must be a string"):
        matrix.validate_payload(bad_value)


def test_cli_schema_error_returns_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    src = tmp_path / "bad.json"
    out = tmp_path / "index.html"
    src.write_text(json.dumps({"title": "x"}), encoding="utf-8")
    rc = matrix.main(["--input", str(src), "--output", str(out)])
    captured = capsys.readouterr()
    assert rc == 2
    assert "missing keys" in captured.err
    assert not out.exists()


def test_lightbox_arrows_ignore_modifier_keys(tmp_path: Path) -> None:
    page = matrix.render_html(_schema_payload(), link_mode="relative", output_dir=tmp_path)
    script = _extract_script(page)
    assert "ev.ctrlKey || ev.metaKey || ev.altKey" in script


@pytest.mark.parametrize(
    "bad_thumb",
    [
        "D:\\x.png",
        "file:///D:/x.png",
        "/abs/x.png",
        "https://example.com/x.png",
        "../escape.png",
    ],
)
def test_none_link_mode_drops_non_relative_thumbs(bad_thumb: str) -> None:
    assert (
        matrix.thumb_for(bad_thumb, link_mode="none", output_dir=Path("."))
        is None
    )


def test_none_link_mode_keeps_clean_relative_thumb() -> None:
    assert (
        matrix.thumb_for("thumbs/a.jpg", link_mode="none", output_dir=Path("."))
        == "thumbs/a.jpg"
    )


def test_keydown_handler_ignores_form_controls(tmp_path: Path) -> None:
    page = matrix.render_html(_schema_payload(), link_mode="relative", output_dir=tmp_path)
    script = _extract_script(page)
    assert "keydown" in script
    assert "INPUT" in script
    assert "SELECT" in script
    assert "TEXTAREA" in script
    assert "isContentEditable" in script


def test_compare_modal_link_sets_noopener(tmp_path: Path) -> None:
    page = matrix.render_html(_schema_payload(), link_mode="relative", output_dir=tmp_path)
    script = _extract_script(page)
    assert 'a.rel = "noopener"' in script


def test_atomic_write_text_fsyncs_and_writes_atomically(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[int] = []
    real_fsync = __import__("os").fsync

    def _spy(fd: int) -> None:
        calls.append(fd)
        real_fsync(fd)

    monkeypatch.setattr(__import__("os"), "fsync", _spy)
    out = tmp_path / "sub" / "index.html"
    matrix.atomic_write_text(out, "hello")
    assert out.read_text(encoding="utf-8") == "hello"
    assert calls, "expected os.fsync to be called"
    assert list(tmp_path.rglob("*.tmp")) == []


# ---------------------------------------------------------------------------
# build_lab_xy_payload (ADR 0050)
# ---------------------------------------------------------------------------

LAB_DIR = "D:\\lab_private"


def _eval_row(name: str = "a.png", **overrides) -> dict:
    row = {
        "schema": "rly.lab_eval.v1",
        "slug": "phoenix",
        "still_path": f"{LAB_DIR}\\{name}",
        "sha256": "0" * 64,
        "lap1024": 131.4,
        "spec_clip_pct": 0.31,
        "noise_proxy": 5.2,
        "max_edge": 1024,
        "spec_threshold": 250,
        "cos_auth": 0.58,
        "cos_auth_max": 0.66,
        "cos_base": 0.41,
        "mae_base": 22.7,
    }
    row.update(overrides)
    return row


def _still_row(name: str = "a.png", **overrides) -> dict:
    row = {
        "slug": "phoenix",
        "still_path": f"{LAB_DIR}\\{name}",
        "res_arm": "R0_1mp",
        "sampler_arm": "S0_control",
        "seed": 7,
    }
    row.update(overrides)
    return row


def _lab_files(tmp_path: Path, evals, stills) -> tuple[Path, Path]:
    """Write both inputs; a str is written verbatim, a list is serialized."""
    jsonl = tmp_path / "lab_eval.jsonl"
    manifest = tmp_path / "stills_manifest.json"
    if not isinstance(evals, str):
        evals = "".join(json.dumps(row) + "\n" for row in evals)
    if not isinstance(stills, str):
        stills = json.dumps({"stills": stills})
    jsonl.write_text(evals, encoding="utf-8", newline="\n")
    manifest.write_text(stills, encoding="utf-8", newline="\n")
    return jsonl, manifest


def _lab_payload(tmp_path: Path, evals, stills, **kwargs) -> dict:
    return matrix.build_lab_xy_payload(*_lab_files(tmp_path, evals, stills), **kwargs)


def _assert_lab_rejected(tmp_path: Path, evals, stills, needle: str) -> None:
    with pytest.raises(matrix.MatrixSchemaError, match=needle):
        _lab_payload(tmp_path, evals, stills)


def test_lab_payload_round_trips_through_html(tmp_path: Path) -> None:
    evals = [_eval_row("a.png"), _eval_row("b.png", slug="aspen", cos_auth=None)]
    # Reversed on purpose: the join is by path, not by position.
    stills = [
        _still_row("b.png", slug="aspen", res_arm="R1_18mp", sampler_arm="S1_lds_ab2"),
        _still_row("a.png"),
    ]
    payload = _lab_payload(tmp_path, evals, stills)
    assert matrix.validate_payload(payload) == payload
    assert payload["title"] == "RLY Lab Evaluation Matrix"
    assert [axis["id"] for axis in payload["axes"]] == ["slug", "arm"]
    assert (payload["default_y"], payload["default_x"]) == ("slug", "arm")
    assert [(item["slug"], item["arm"]) for item in payload["items"]] == [
        ("phoenix", "R0_1mp × S0_control"),
        ("aspen", "R1_18mp × S1_lds_ab2"),
    ]

    out = matrix.write_matrix_html(payload, tmp_path / "index.html", link_mode="none")
    page = out.read_text(encoding="utf-8")
    embedded = _payload_json(page)
    assert [item["cos_auth"] for item in embedded["items"]] == [0.58, None]
    assert embedded["metrics"] == payload["metrics"]
    assert "lab_private" not in page


def test_lab_payload_exact_metric_ids_and_directions(tmp_path: Path) -> None:
    payload = _lab_payload(tmp_path, [_eval_row()], [_still_row()])
    assert [(m["id"], m["higher_is_better"]) for m in payload["metrics"]] == [
        ("cos_auth", True),
        ("lap1024", True),
        ("spec_clip_pct", False),
    ]
    assert all("key" not in metric for metric in payload["metrics"])
    item = payload["items"][0]
    assert (item["cos_auth"], item["lap1024"], item["spec_clip_pct"]) == (0.58, 131.4, 0.31)


def test_lab_payload_keeps_null_distinct_from_zero_cos_auth(tmp_path: Path) -> None:
    evals = [_eval_row("a.png", cos_auth=None), _eval_row("b.png", cos_auth=0.0)]
    payload = _lab_payload(tmp_path, evals, [_still_row("a.png"), _still_row("b.png")])
    null_item, zero_item = payload["items"]
    assert null_item["cos_auth"] is None
    assert zero_item["cos_auth"] == 0.0 and zero_item["cos_auth"] is not None


def test_lab_payload_joins_on_producer_path_normalization(tmp_path: Path) -> None:
    alias = "d:/LAB_PRIVATE/my%20still.PNG"
    payload = _lab_payload(
        tmp_path,
        [_eval_row("my still.png", slug="Phoenix")],
        [_still_row(still_path=alias)],
    )
    assert payload["items"][0]["slug"] == "phoenix"
    assert payload["items"][0]["path"] == f"{LAB_DIR}\\my still.png"


def test_lab_payload_optional_axes_and_seed(tmp_path: Path) -> None:
    payload = _lab_payload(
        tmp_path,
        [_eval_row("a.png"), _eval_row("b.png")],
        [
            _still_row("a.png", prompt_arm="P1", host="lomo", seed=2**64 - 1),
            _still_row("b.png", prompt_arm="P2", seed=None),
        ],
    )
    assert [axis["id"] for axis in payload["axes"]] == ["slug", "arm", "prompt_arm", "host"]
    assert payload["filters"] == ["slug", "arm", "prompt_arm", "host"]
    first, second = payload["items"]
    assert (first["prompt_arm"], first["host"]) == ("P1", "lomo")
    assert (second["prompt_arm"], second["host"]) == ("P2", "unspecified")
    # The browser rounds 64-bit numbers, so the shown seed has to be text.
    assert first["recipe"] == f"seed {2**64 - 1}"
    assert "seed" not in second


def test_lab_payload_same_cell_seeds_get_unique_ids(tmp_path: Path) -> None:
    names = ["a.png", "b.png", "c.png"]
    payload = _lab_payload(
        tmp_path,
        [_eval_row(name) for name in names],
        [_still_row(name, seed=seed) for seed, name in enumerate(names)],
    )
    assert len({item["id"] for item in payload["items"]}) == 3
    assert {item["arm_order"] for item in payload["items"]} == {0}


def test_lab_payload_does_not_touch_inputs(tmp_path: Path) -> None:
    files = _lab_files(tmp_path, [_eval_row()], [_still_row()])
    before = [path.read_bytes() for path in files]
    matrix.build_lab_xy_payload(*files, title="Custom")
    assert [path.read_bytes() for path in files] == before


def test_lab_payload_rejects_duplicate_json_keys(tmp_path: Path) -> None:
    line = json.dumps(_eval_row())
    duplicated = line[:-1] + ', "cos_auth": 0.99}\n'
    _assert_lab_rejected(tmp_path, duplicated, [_still_row()], "duplicate JSON key")
    still = json.dumps(_still_row())
    manifest = '{"stills": [' + still[:-1] + ', "res_arm": "R9"}]}'
    _assert_lab_rejected(tmp_path, [_eval_row()], manifest, "duplicate JSON key")


@pytest.mark.parametrize("token", ["NaN", "Infinity", "-Infinity", "1e999"])
def test_lab_payload_rejects_non_finite(tmp_path: Path, token: str) -> None:
    line = json.dumps(_eval_row(lap1024="@")).replace('"@"', token)
    _assert_lab_rejected(tmp_path, line, [_still_row()], "non-finite")
    manifest = json.dumps({"stills": [_still_row(seed="@")]}).replace('"@"', token)
    _assert_lab_rejected(tmp_path, [_eval_row()], manifest, "non-finite")


@pytest.mark.parametrize(
    "overrides,needle",
    [
        ({"schema": "rly.lab_eval.v2"}, "schema must be"),
        ({"mae_auth": 1.0}, "mae_auth"),
        ({"res_arm": "R0_1mp"}, "res_arm"),
        ({"slug": " "}, "slug"),
        ({"slug": "eliza_ibarra"}, "excluded or archived"),
        ({"slug": "WINNIE"}, "excluded or archived"),
        ({"still_path": None}, "still_path"),
        ({"still_path": "\\\\host\\share\\a.png"}, "UNC"),
        ({"sha256": "0" * 63}, "sha256"),
        ({"max_edge": 2048}, "max_edge"),
        ({"max_edge": 1024.0}, "max_edge"),
        ({"spec_threshold": 240}, "spec_threshold"),
        ({"lap1024": None}, "lap1024"),
        ({"lap1024": True}, "lap1024"),
        ({"lap1024": 10**400}, "lap1024"),
        ({"spec_clip_pct": 100.5}, "spec_clip_pct"),
        ({"noise_proxy": -1}, "noise_proxy"),
        ({"cos_auth": "0.5"}, "cos_auth"),
        ({"cos_auth": 1.01}, "cos_auth"),
        ({"mae_base": 256}, "mae_base"),
    ],
)
def test_lab_payload_rejects_bad_eval_rows(tmp_path: Path, overrides, needle) -> None:
    _assert_lab_rejected(tmp_path, [_eval_row(**overrides)], [_still_row()], needle)


@pytest.mark.parametrize("key", sorted(matrix.LAB_EVAL_KEYS))
def test_lab_payload_requires_every_eval_key(tmp_path: Path, key: str) -> None:
    row = _eval_row()
    del row[key]
    _assert_lab_rejected(tmp_path, [row], [_still_row()], key)


@pytest.mark.parametrize(
    "text,needle",
    [("", "no rows"), ("[]\n", "JSON object"), ("{nope\n", "strict JSON"), ("\n{}\n", "strict JSON")],
)
def test_lab_payload_rejects_malformed_jsonl(tmp_path: Path, text: str, needle: str) -> None:
    _assert_lab_rejected(tmp_path, text, [_still_row()], needle)


@pytest.mark.parametrize(
    "stills,needle",
    [
        ("[]", "JSON object"),
        ([], "non-empty 'stills'"),
        ([1], "must be an object"),
        ([_still_row(res_arm=None)], "res_arm"),
        ([_still_row(sampler_arm=" ")], "sampler_arm"),
        ([_still_row(host=3)], "host"),
        ([_still_row(seed=True)], "seed"),
        ([_still_row(seed=2**64)], "seed"),
        ([_still_row(slug="winnie")], "excluded or archived"),
    ],
)
def test_lab_payload_rejects_bad_manifest(tmp_path: Path, stills, needle: str) -> None:
    _assert_lab_rejected(tmp_path, [_eval_row()], stills, needle)


def test_lab_payload_rejects_bad_joins(tmp_path: Path) -> None:
    one_eval, one_still = [_eval_row()], [_still_row()]
    alias = f"{LAB_DIR}\\A.PNG".replace("\\", "/")
    _assert_lab_rejected(
        tmp_path, [*one_eval, _eval_row(still_path=alias)], one_still, "line 2.*duplicate"
    )
    _assert_lab_rejected(
        tmp_path, one_eval, [*one_still, _still_row(still_path=alias)], r"stills\[1\].*duplicate"
    )
    _assert_lab_rejected(
        tmp_path, [*one_eval, _eval_row("b.png")], one_still, "unmatched in the stills manifest"
    )
    _assert_lab_rejected(
        tmp_path, one_eval, [*one_still, _still_row("b.png")], "unmatched in the lab eval"
    )
    _assert_lab_rejected(tmp_path, one_eval, [_still_row(slug="aspen")], "conflicting slug")


def test_lab_payload_missing_files_raise_schema_error(tmp_path: Path) -> None:
    jsonl, manifest = _lab_files(tmp_path, [_eval_row()], [_still_row()])
    with pytest.raises(matrix.MatrixSchemaError):
        matrix.build_lab_xy_payload(tmp_path / "absent.jsonl", manifest)
    with pytest.raises(matrix.MatrixSchemaError, match="not found"):
        matrix.build_lab_xy_payload(jsonl, tmp_path / "absent.json")


def test_lab_payload_fails_closed_without_archive_roster(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(matrix._lab_readiness(), "REPO_ROOT", tmp_path / "no_repo")
    _assert_lab_rejected(tmp_path, [_eval_row()], [_still_row()], "roster")


def test_cli_lab_mode_writes_html(tmp_path: Path) -> None:
    jsonl, manifest = _lab_files(tmp_path, [_eval_row()], [_still_row()])
    out = tmp_path / "index.html"
    argv = ["--lab-eval-jsonl", str(jsonl), "--stills-manifest", str(manifest)]
    argv += ["--output", str(out), "--link-mode", "none"]
    assert matrix.main(argv) == 0
    assert _payload_json(out.read_text(encoding="utf-8"))["title"] == "RLY Lab Evaluation Matrix"
    assert matrix.main([*argv, "--title", "Smoke"]) == 0
    assert _payload_json(out.read_text(encoding="utf-8"))["title"] == "Smoke"


def test_cli_lab_mode_bad_row_returns_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    jsonl, manifest = _lab_files(tmp_path, [_eval_row(mae_auth=1.0)], [_still_row()])
    out = tmp_path / "index.html"
    argv = ["--lab-eval-jsonl", str(jsonl), "--stills-manifest", str(manifest)]
    assert matrix.main([*argv, "--output", str(out)]) == 2
    assert "mae_auth" in capsys.readouterr().err
    assert not out.exists()


@pytest.mark.parametrize(
    "flags",
    [
        [],
        ["--lab-eval-jsonl", "a.jsonl"],
        ["--stills-manifest", "b.json"],
        ["--input", "m.json", "--stills-manifest", "b.json"],
        ["--input", "m.json", "--lab-eval-jsonl", "a.jsonl", "--stills-manifest", "b.json"],
    ],
)
def test_cli_rejects_ambiguous_input_flags(tmp_path: Path, flags: list[str]) -> None:
    out = tmp_path / "index.html"
    with pytest.raises(SystemExit) as excinfo:
        matrix.main([*flags, "--output", str(out)])
    assert excinfo.value.code == 2
    assert not out.exists()
