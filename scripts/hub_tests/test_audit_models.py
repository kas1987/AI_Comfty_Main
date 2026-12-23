"""Tests for scripts/audit_models.py."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from audit_models import main  # noqa: E402


CLEAN_YAML = """\
library:
    base_path: {base_path}
    is_default: true
    loras: loras
    vae: vae
    text_encoders: |
        text_encoders
        clip
    diffusion_models: |
        unet
        diffusion_models
"""


def _touch(path: Path, payload: bytes = b"weight") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)


def _seed_clean_tree(root: Path) -> tuple[Path, Path]:
    models = root / "Models"
    for name in ("loras", "vae", "text_encoders", "clip", "unet", "diffusion_models"):
        (models / name).mkdir(parents=True, exist_ok=True)
    _touch(models / "loras" / "style.safetensors")
    _touch(models / "diffusion_models" / "host.gguf")
    _touch(models / "vae" / "ae.onnx")
    _touch(models / "text_encoders" / "clip.safetensors")
    _touch(models / ".git" / "hidden.safetensors")
    _touch(models / "loras" / "__pycache__" / "cached.pt")
    _touch(models / "_archive" / "retired.safetensors")
    _touch(models / "_downloads" / "incoming.gguf")
    config = root / "ComfyUI-Art" / "extra_model_paths.yaml"
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text(
        CLEAN_YAML.format(base_path=models.as_posix()),
        encoding="utf-8",
    )
    return models, config


def _run(root: Path, extra: list[str] | None = None) -> int:
    argv = ["--repo-root", str(root), "--config", str(root / "ComfyUI-Art" / "extra_model_paths.yaml")]
    if extra:
        argv.extend(extra)
    return main(argv)


def test_clean_multiline_yaml_scans_weights_and_dynamic_timestamp(
    tmp_path: Path, capsys
) -> None:
    _seed_clean_tree(tmp_path)
    before = datetime.now(timezone.utc)
    code = _run(tmp_path, ["--json", "--strict"])
    after = datetime.now(timezone.utc)
    captured = capsys.readouterr()
    assert code == 0
    report = json.loads(captured.out)
    assert report["summary"]["total_models"] == 5
    assert report["summary"]["archive_models"] == 1
    assert report["summary"]["config_ok"] is True
    suffixes = {
        Path(item["path"]).suffix
        for shelf in report["scan"]["active"]["shelves"].values()
        for item in shelf["models"]
    }
    assert {".safetensors", ".gguf", ".onnx"} <= suffixes
    declared = {(row["key"], row["declared"]) for row in report["config"]["present"]}
    assert ("text_encoders", "text_encoders") in declared
    assert ("text_encoders", "clip") in declared
    assert ("diffusion_models", "unet") in declared
    assert ("diffusion_models", "diffusion_models") in declared
    stamp = datetime.fromisoformat(report["audit_date"])
    assert stamp.tzinfo is not None
    assert before <= stamp <= after
    assert report["audit_date"] != "2026-04-22"
    assert "All config paths verified" not in captured.err


def test_missing_yaml_strict_exits_one_without_verified_message(
    tmp_path: Path, capsys
) -> None:
    (tmp_path / "Models" / "loras").mkdir(parents=True)
    _touch(tmp_path / "Models" / "loras" / "style.safetensors")
    code = _run(tmp_path, ["--strict"])
    captured = capsys.readouterr()
    assert code == 1
    combined = captured.out + captured.err
    assert "All config paths verified" not in combined
    assert "missing config file" in combined


def test_missing_declared_path_strict_fails_default_succeeds(
    tmp_path: Path, capsys
) -> None:
    models, config = _seed_clean_tree(tmp_path)
    (models / "unet").rmdir()
    default_code = _run(tmp_path)
    default_out = capsys.readouterr()
    assert default_code == 0
    assert "Config mismatches:" in default_out.out
    assert "All config paths verified" not in default_out.out
    strict_code = _run(tmp_path, ["--strict"])
    strict_out = capsys.readouterr()
    assert strict_code == 1
    assert "unet" in strict_out.out
    assert config.is_file()


def test_malformed_yaml_strict_exits_one(tmp_path: Path, capsys) -> None:
    _seed_clean_tree(tmp_path)
    config = tmp_path / "ComfyUI-Art" / "extra_model_paths.yaml"
    config.write_text("library: [\n  - broken\n", encoding="utf-8")
    code = _run(tmp_path, ["--strict"])
    captured = capsys.readouterr()
    assert code == 1
    combined = captured.out + captured.err
    assert "malformed YAML" in combined
    assert "All config paths verified" not in combined


def test_read_only_default_writes_nothing_unless_asked(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    _seed_clean_tree(tmp_path)
    monkeypatch.chdir(tmp_path)
    default_code = _run(tmp_path)
    capsys.readouterr()
    assert default_code == 0
    assert not (tmp_path / "MODEL_AUDIT.json").exists()
    assert not (tmp_path / "ComfyUI" / "MODEL_AUDIT.json").exists()
    assert not (tmp_path / "ComfyUI-Art" / "MODEL_AUDIT.json").exists()
    assert not (tmp_path / "scripts" / "artifacts" / "MODEL_AUDIT.json").exists()

    write_code = _run(tmp_path, ["--write"])
    capsys.readouterr()
    assert write_code == 0
    default_out = tmp_path / "scripts" / "artifacts" / "MODEL_AUDIT.json"
    assert default_out.is_file()
    written = json.loads(default_out.read_text(encoding="utf-8"))
    assert written["summary"]["total_models"] == 5

    custom = tmp_path / "custom_audit.json"
    out_code = _run(tmp_path, ["--out", str(custom)])
    capsys.readouterr()
    assert out_code == 0
    assert custom.is_file()


def test_archive_weights_are_counted_separately(tmp_path: Path, capsys) -> None:
    _seed_clean_tree(tmp_path)
    code = _run(tmp_path, ["--json"])
    captured = capsys.readouterr()
    assert code == 0
    report = json.loads(captured.out)
    assert report["summary"]["total_models"] == 5
    assert report["summary"]["archive_models"] == 1
    assert report["scan"]["archive"]["exists"] is True
    assert "excluded from active totals" in report["scan"]["archive"]["note"]
    active_paths = [
        item["path"]
        for shelf in report["scan"]["active"]["shelves"].values()
        for item in shelf["models"]
    ]
    assert all(not path.startswith("_archive/") for path in active_paths)
    assert "_downloads" in report["scan"]["active"]["shelves"]
    human_code = _run(tmp_path)
    human = capsys.readouterr()
    assert human_code == 0
    assert "Archive (_archive, excluded from active totals): 1 models" in human.out
