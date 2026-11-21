from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_EXPORT = Path(__file__).resolve().parents[2] / "scripts" / "export_char_lora_dataset.py"
_DRAIN = Path(__file__).resolve().parents[2] / "scripts" / "drain_solo_wave_extract.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_export_caption_is_trigger_and_class(tmp_path: Path, monkeypatch) -> None:
    export = _load("export_char_lora_dataset", _EXPORT)
    slug = "kira_queen"
    atlas = tmp_path / "atlas"
    keepers = atlas / slug / "galleries" / "55_User_Reviewed"
    keepers.mkdir(parents=True)
    (atlas / slug / "CHARACTER_PROFILE.json").write_text(
        '{"trigger_word": "kira queen"}',
        encoding="utf-8",
    )
    (keepers / "face.jpg").write_bytes(b"jpg")
    monkeypatch.setattr(export, "DATASETS_ROOT", tmp_path / "datasets")
    hub = tmp_path / "missing.db"

    manifest = export.export_dataset(
        slug=slug,
        atlas_root=atlas,
        hub_db=hub,
        repeats=10,
        caption_extra="",
        make_zip=False,
        pretrained=export.DEFAULT_CKPT,
    )
    assert manifest["image_count"] == 1
    assert manifest["files"][0]["caption"] == "kira queen, 1girl"
    pack = Path(manifest["kohya_repeats_folder"])
    text = next(pack.glob("*.txt")).read_text(encoding="utf-8").strip()
    assert text == "kira queen, 1girl"
    rules = Path(manifest["kohya_image_folder"]).parent / "CAPTION_RULES.md"
    assert "kira queen, 1girl" in rules.read_text(encoding="utf-8")
    assert "wave JSON" in rules.read_text(encoding="utf-8")
    assert "archived" in rules.read_text(encoding="utf-8").lower()


def test_export_copies_sidecar_caption(tmp_path: Path, monkeypatch) -> None:
    export = _load("export_char_lora_dataset_sidecar", _EXPORT)
    slug = "kira_queen"
    atlas = tmp_path / "atlas"
    keepers = atlas / slug / "galleries" / "55_User_Reviewed"
    keepers.mkdir(parents=True)
    (atlas / slug / "CHARACTER_PROFILE.json").write_text(
        '{"trigger_word": "kira queen"}',
        encoding="utf-8",
    )
    (keepers / "face.jpg").write_bytes(b"jpg")
    (keepers / "face.txt").write_text(
        "kira queen, 1girl, full body, from side, nude, indoors\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(export, "DATASETS_ROOT", tmp_path / "datasets")

    manifest = export.export_dataset(
        slug=slug,
        atlas_root=atlas,
        hub_db=tmp_path / "missing.db",
        repeats=10,
        caption_extra="ignored",
        make_zip=False,
        pretrained=export.DEFAULT_CKPT,
    )
    assert manifest["files"][0]["caption"] == (
        "kira queen, 1girl, full body, from side, nude, indoors"
    )


def test_wave_drain_refuses_without_fitness(capsys) -> None:
    drain = _load("drain_solo_wave_extract", _DRAIN)
    old = sys.argv
    sys.argv = ["drain_solo_wave_extract.py", "--slug", "kira_queen"]
    try:
        code = drain.main()
    finally:
        sys.argv = old
    err = capsys.readouterr().err
    assert code == 2
    assert "export_char_lora_dataset.py" in err
    assert "--fitness" in err
