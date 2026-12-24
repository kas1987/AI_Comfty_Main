"""Hermetic tests for scripts/rly_cast_paths.py."""

from __future__ import annotations

import ast
import json
import sys
from pathlib import Path
from urllib.parse import quote

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import rly_author_macro_report as macro  # noqa: E402
import rly_bust_angles as angles  # noqa: E402
import rly_bust_baseline as baseline  # noqa: E402
import rly_bust_round2 as round2  # noqa: E402
import rly_bust_side_series as side_series  # noqa: E402
import rly_cast_paths as cast_paths  # noqa: E402

STAYING_SCRIPTS = (
    "rly_author_macro_report.py",
    "rly_bust_baseline.py",
    "rly_bust_round2.py",
    "rly_bust_angles.py",
    "rly_bust_side_series.py",
    "rly_lab_bench.py",
    "rly_studio_catalog.py",
)
FORBIDDEN_IMPORTS = frozenset({"rly_active_roster", "rly_atlas_db"})
# Golden copy of the static under-21 floor. Phase 4 deletes rly_active_roster,
# so these tests must not import that module.
GOLDEN_ARCHIVED_UNDER_21 = frozenset({"georgia", "ione", "taliya", "winnie"})
LIVE_ROSTER = {
    "schema": "rly.archive.under_21.v1",
    "slugs": ["georgia", "ione", "taliya", "winnie"],
}


def _expected_ro_uri(path: Path) -> str:
    resolved = Path(path).resolve().as_posix()
    encoded = quote(resolved, safe="/:")
    return f"file:{encoded}?mode=ro"


def _write_veil_cast(veil: Path, roster: dict | None = None) -> Path:
    roster_path = veil / "cast" / "archive" / "under_21" / "roster.json"
    roster_path.parent.mkdir(parents=True, exist_ok=True)
    payload = LIVE_ROSTER if roster is None else roster
    roster_path.write_text(json.dumps(payload), encoding="utf-8")
    (veil / "cast" / "registries").mkdir(parents=True, exist_ok=True)
    (veil / "cast" / "profiles").mkdir(parents=True, exist_ok=True)
    return roster_path


@pytest.fixture(autouse=True)
def _clear_veil_root(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("VEIL_RLY_ROOT", raising=False)


def _sibling_veil_root() -> Path:
    return REPO_ROOT.parent / ".135_Veil_RLY"


def test_default_paths_use_sibling_veil_root() -> None:
    sibling = _sibling_veil_root()
    assert cast_paths.default_veil_rly_root() == sibling
    assert cast_paths.veil_rly_root() == sibling
    assert cast_paths.prompt_alignments_path() == sibling / "cast" / "registries" / "prompt_alignments.json"
    assert cast_paths.profiles_dir() == sibling / "cast" / "profiles"
    assert cast_paths.under21_archive_dir() == sibling / "cast" / "archive" / "under_21"
    assert cast_paths.under21_roster_path() == (
        sibling / "cast" / "archive" / "under_21" / "roster.json"
    )
    assert cast_paths.veil_bust_baseline_db_path() == (
        sibling / "dbs" / "rly_bust_baseline" / "rly_bust_baseline.db"
    )
    # Worktree parent is not the live drive root; math still uses REPO_ROOT.parent.
    assert sibling == Path(cast_paths.REPO_ROOT).parent / ".135_Veil_RLY"


def test_explicit_veil_root_uses_cast_layout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    veil = tmp_path / "veil_rly"
    monkeypatch.setenv("VEIL_RLY_ROOT", str(veil))
    assert cast_paths.prompt_alignments_path() == veil / "cast" / "registries" / "prompt_alignments.json"
    assert cast_paths.profiles_dir() == veil / "cast" / "profiles"
    assert cast_paths.under21_archive_dir() == veil / "cast" / "archive" / "under_21"
    assert cast_paths.under21_roster_path() == veil / "cast" / "archive" / "under_21" / "roster.json"
    default_align = _sibling_veil_root() / "cast" / "registries" / "prompt_alignments.json"
    assert cast_paths.prompt_alignments_path() != default_align


def test_blank_veil_root_keeps_default_layout(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VEIL_RLY_ROOT", "   ")
    sibling = _sibling_veil_root()
    assert cast_paths.veil_rly_root() == sibling
    assert cast_paths.prompt_alignments_path() == sibling / "cast" / "registries" / "prompt_alignments.json"


def test_nul_veil_root_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        cast_paths.os.environ,
        "get",
        lambda key, default=None: "C:\\veil\x00root" if key == "VEIL_RLY_ROOT" else default,
    )
    with pytest.raises(cast_paths.CastPathError, match="NUL"):
        cast_paths.veil_rly_root()


def test_unc_veil_root_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VEIL_RLY_ROOT", r"\\server\share\veil")
    with pytest.raises(cast_paths.CastPathError, match="UNC"):
        cast_paths.prompt_alignments_path()


@pytest.mark.parametrize(
    "bad",
    [
        "relative/veil",
        r".\veil",
        "veil_rly",
    ],
)
def test_relative_veil_root_is_rejected(
    monkeypatch: pytest.MonkeyPatch, bad: str
) -> None:
    monkeypatch.setenv("VEIL_RLY_ROOT", bad)
    with pytest.raises(cast_paths.CastPathError, match="absolute"):
        cast_paths.veil_rly_root()


def test_dotdot_veil_root_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bad = str(tmp_path) + r"\veil\..\other"
    monkeypatch.setenv("VEIL_RLY_ROOT", bad)
    with pytest.raises(cast_paths.CastPathError, match=r"\.\."):
        cast_paths.veil_rly_root()


@pytest.mark.parametrize(
    "bad",
    [
        r"\\server\share\veil",
        "//server/share/veil",
    ],
)
def test_unc_forward_and_back_slash_veil_root_rejected(
    monkeypatch: pytest.MonkeyPatch, bad: str
) -> None:
    monkeypatch.setenv("VEIL_RLY_ROOT", bad)
    with pytest.raises(cast_paths.CastPathError, match="UNC"):
        cast_paths.veil_rly_root()


@pytest.mark.parametrize(
    "bad",
    [
        r"\\?\C:\veil",
        r"\\.\C:\veil",
        "//?/C:/veil",
        "//./C:/veil",
    ],
)
def test_extended_device_veil_root_is_rejected(
    monkeypatch: pytest.MonkeyPatch, bad: str
) -> None:
    monkeypatch.setenv("VEIL_RLY_ROOT", bad)
    with pytest.raises(cast_paths.CastPathError, match="extended|UNC|device"):
        cast_paths.veil_rly_root()


def _write_excluded_registry(veil: Path, payload: dict | str) -> Path:
    path = veil / "cast" / "registries" / "excluded_under_21.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    text = payload if isinstance(payload, str) else json.dumps(payload)
    path.write_text(text, encoding="utf-8")
    (veil / "cast" / "profiles").mkdir(parents=True, exist_ok=True)
    return path


def test_excluded_registry_lookup_without_archive_roster(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    veil = tmp_path / "clean_clone"
    _write_excluded_registry(veil, {"slugs": ["winnie"]})
    roster = veil / "cast" / "archive" / "under_21" / "roster.json"
    assert not roster.exists()
    monkeypatch.setenv("VEIL_RLY_ROOT", str(veil))
    assert cast_paths.excluded_under_21_path() == (
        veil / "cast" / "registries" / "excluded_under_21.json"
    )
    assert cast_paths.under21_exclusion_path() == cast_paths.excluded_under_21_path()
    assert cast_paths.archived_under_21_slugs() == GOLDEN_ARCHIVED_UNDER_21


def test_excluded_registry_unions_extra_slug_with_static_floor(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    veil = tmp_path / "clean_clone_extra"
    _write_excluded_registry(veil, {"slugs": ["extra_kid"]})
    monkeypatch.setenv("VEIL_RLY_ROOT", str(veil))
    assert cast_paths.archived_under_21_slugs() == (
        GOLDEN_ARCHIVED_UNDER_21 | frozenset({"extra_kid"})
    )


def test_excluded_registry_duplicate_keys_fail_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    veil = tmp_path / "clean_clone_dup"
    _write_excluded_registry(veil, '{"slugs":["winnie"],"slugs":[]}')
    monkeypatch.setenv("VEIL_RLY_ROOT", str(veil))
    with pytest.raises(ValueError, match="duplicate JSON key"):
        cast_paths.archived_under_21_slugs()


@pytest.mark.parametrize(
    "slug",
    ["georgia/../aspen", "Georgia", "winnie-x", "", "_winnie", "winnie_", "__"],
)
def test_excluded_registry_junk_slugs_fail_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, slug: str
) -> None:
    veil = tmp_path / "clean_clone_junk"
    _write_excluded_registry(veil, {"slugs": [slug] if slug else [""]})
    monkeypatch.setenv("VEIL_RLY_ROOT", str(veil))
    with pytest.raises(ValueError, match="invalid slug"):
        cast_paths.archived_under_21_slugs()


def test_excluded_registry_falls_back_to_archive_roster(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    veil = tmp_path / "veil_with_roster"
    _write_veil_cast(veil)
    monkeypatch.setenv("VEIL_RLY_ROOT", str(veil))
    assert not (veil / "cast" / "registries" / "excluded_under_21.json").is_file()
    assert cast_paths.under21_exclusion_path() == cast_paths.under21_roster_path()
    assert cast_paths.archived_under_21_slugs() == GOLDEN_ARCHIVED_UNDER_21


def test_archived_slugs_match_golden_floor_on_live_schema(tmp_path: Path) -> None:
    live = cast_paths.under21_exclusion_path()
    if live.is_file():
        assert cast_paths.archived_under_21_slugs() == GOLDEN_ARCHIVED_UNDER_21
        roster = cast_paths.under21_roster_path()
        if roster.is_file():
            assert cast_paths.archived_under_21_slugs(roster) == GOLDEN_ARCHIVED_UNDER_21
    else:
        fixture = tmp_path / "roster.json"
        fixture.write_text(json.dumps(LIVE_ROSTER), encoding="utf-8")
        assert cast_paths.archived_under_21_slugs(fixture) == GOLDEN_ARCHIVED_UNDER_21
        assert cast_paths.archived_under_21_slugs() == GOLDEN_ARCHIVED_UNDER_21


def test_missing_default_roster_falls_back_to_static_set() -> None:
    if cast_paths.under21_exclusion_path().is_file() or cast_paths.under21_roster_path().is_file():
        pytest.skip("live sibling under-21 source is present")
    assert cast_paths.archived_under_21_slugs() == GOLDEN_ARCHIVED_UNDER_21


def test_configured_root_does_not_fall_back_when_roster_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VEIL_RLY_ROOT", str(tmp_path / "missing_veil"))
    with pytest.raises(FileNotFoundError, match="under-21 roster not found"):
        cast_paths.archived_under_21_slugs()


def test_malformed_roster_fails_closed(tmp_path: Path) -> None:
    bad = tmp_path / "roster.json"
    bad.write_text("{not json", encoding="utf-8")
    with pytest.raises(ValueError, match="malformed"):
        cast_paths.archived_under_21_slugs(bad)
    bad.write_text(json.dumps({"folders": ["Georgia"]}), encoding="utf-8")
    with pytest.raises(ValueError, match="slugs list"):
        cast_paths.archived_under_21_slugs(bad)
    bad.write_text(json.dumps(["georgia"]), encoding="utf-8")
    with pytest.raises(ValueError, match="JSON object"):
        cast_paths.archived_under_21_slugs(bad)


def test_duplicate_slugs_key_fails_closed(tmp_path: Path) -> None:
    bad = tmp_path / "roster.json"
    bad.write_text('{"slugs":["winnie"],"slugs":[]}', encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate JSON key"):
        cast_paths.archived_under_21_slugs(bad)


def test_partial_roster_retains_static_under_21_floor(tmp_path: Path) -> None:
    fixture = tmp_path / "roster.json"
    fixture.write_text(json.dumps({"slugs": ["winnie"]}), encoding="utf-8")
    assert cast_paths.archived_under_21_slugs(fixture) == GOLDEN_ARCHIVED_UNDER_21


def test_separator_junk_slug_fails_closed(tmp_path: Path) -> None:
    bad = tmp_path / "roster.json"
    bad.write_text(json.dumps({"slugs": ["georgia/../aspen"]}), encoding="utf-8")
    with pytest.raises(ValueError, match="invalid slug"):
        cast_paths.archived_under_21_slugs(bad)


def test_ro_sqlite_uri_matches_golden_encoding(tmp_path: Path) -> None:
    samples = (
        tmp_path / "plain.db",
        tmp_path / "dir with spaces" / "corpus.db",
        tmp_path / "hash#mark" / "file.db",
        tmp_path / "percent%20name" / "file.db",
    )
    for path in samples:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"sqlite")
        assert cast_paths.ro_sqlite_uri(path) == _expected_ro_uri(path)
        uri = cast_paths.ro_sqlite_uri(path)
        assert uri.startswith("file:")
        assert uri.endswith("?mode=ro")


def test_post_import_veil_root_changes_runtime_resolution(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    veil = tmp_path / "veil_after_import"
    _write_veil_cast(veil)
    monkeypatch.setenv("VEIL_RLY_ROOT", str(veil))

    expected_align = veil / "cast" / "registries" / "prompt_alignments.json"
    expected_profiles = veil / "cast" / "profiles"
    assert baseline.align_path() == expected_align
    assert baseline.profile_dir() == expected_profiles
    assert baseline.withheld_slugs() == set(GOLDEN_ARCHIVED_UNDER_21)
    assert macro.default_alignments_path() == expected_align
    assert angles.withheld_slugs() == set(GOLDEN_ARCHIVED_UNDER_21)
    assert round2.withheld_slugs() == set(GOLDEN_ARCHIVED_UNDER_21)
    assert side_series.withheld_slugs() == set(GOLDEN_ARCHIVED_UNDER_21)


def _imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                names.add(alias.name.split(".", 1)[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module.split(".", 1)[0])
    return names


def test_staying_scripts_do_not_import_moving_modules() -> None:
    for name in STAYING_SCRIPTS:
        imported = _imported_modules(SCRIPTS_DIR / name)
        banned = imported & FORBIDDEN_IMPORTS
        assert not banned, f"{name} still imports {sorted(banned)}"
        source = (SCRIPTS_DIR / name).read_text(encoding="utf-8")
        assert "rly_cast_paths" in source


def test_cast_paths_tests_do_not_import_moving_modules() -> None:
    imported = _imported_modules(Path(__file__))
    banned = imported & FORBIDDEN_IMPORTS
    assert not banned, f"test_rly_cast_paths.py still imports {sorted(banned)}"
