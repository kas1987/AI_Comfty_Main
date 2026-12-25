"""Hermetic tests for scripts/rly_cast_paths.py."""

from __future__ import annotations

import ast
import json
import os
import subprocess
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
    monkeypatch.delenv("VEIL_RLY_MEDIA_ROOT", raising=False)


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


def _write_media_toml(
    veil: Path,
    media_root: Path,
    *,
    author_rel: str | None = None,
) -> Path:
    veil.mkdir(parents=True, exist_ok=True)
    lines = [
        "[paths]",
        f'media_root = "{media_root.as_posix()}"',
    ]
    if author_rel is not None:
        lines.append(f'author_rel = "{author_rel}"')
    path = veil / "cast_paths.toml"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _shelf_author(shelf_folder: Path, name: str = "01.jpg") -> Path:
    author = shelf_folder / "author"
    author.mkdir(parents=True, exist_ok=True)
    plate = author / name
    plate.write_bytes(b"shelf")
    return author


def _link_dir(link: Path, target: Path) -> None:
    """Create a directory symlink, or a Windows junction if symlink is denied."""
    try:
        link.symlink_to(target, target_is_directory=True)
        if os.path.lexists(link):
            return
    except OSError:
        pass
    if os.name == "nt":
        completed = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link), str(target)],
            capture_output=True,
            text=True,
            check=False,
        )
        if completed.returncode == 0 and os.path.lexists(link):
            return
        detail = (completed.stderr or completed.stdout or "").strip()
        pytest.skip(
            "directory symlink and junction creation are unavailable"
            + (f": {detail}" if detail else "")
        )
    pytest.skip("directory symlinks are not available")


def test_configured_media_root_missing_toml_returns_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    veil = tmp_path / "veil_no_toml"
    veil.mkdir()
    monkeypatch.setenv("VEIL_RLY_ROOT", str(veil))
    assert cast_paths.configured_media_root() is None
    assert cast_paths.media_author_root() is None


def test_author_rel_defaults_when_omitted_from_toml(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    veil = tmp_path / "veil_old_toml"
    media = tmp_path / "media_vault"
    media.mkdir()
    _write_media_toml(veil, media)
    monkeypatch.setenv("VEIL_RLY_ROOT", str(veil))
    assert cast_paths.configured_media_root() == media
    assert cast_paths.media_author_root() == media / "author"


def test_author_rel_from_toml_is_honored(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    veil = tmp_path / "veil_author_rel"
    media = tmp_path / "media_vault"
    media.mkdir()
    _write_media_toml(veil, media, author_rel="author")
    monkeypatch.setenv("VEIL_RLY_ROOT", str(veil))
    assert cast_paths.media_author_root() == media / "author"


def test_blank_media_root_env_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", "   ")
    with pytest.raises(cast_paths.CastPathError, match="empty"):
        cast_paths.configured_media_root()


def test_missing_media_root_env_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    missing = tmp_path / "missing_media_vault"
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(missing))
    with pytest.raises(cast_paths.CastPathError, match="not a directory"):
        cast_paths.configured_media_root()
    with pytest.raises(cast_paths.CastPathError, match="not a directory"):
        cast_paths.media_author_root()


def test_config_media_root_may_be_absent_on_disk(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    veil = tmp_path / "veil_absent_media"
    missing = tmp_path / "absent_media_vault"
    _write_media_toml(veil, missing)
    monkeypatch.setenv("VEIL_RLY_ROOT", str(veil))
    assert not missing.exists()
    assert cast_paths.configured_media_root() == missing
    assert cast_paths.media_author_root() == missing / "author"


@pytest.mark.parametrize(
    "bad",
    [
        "relative/media",
        r".\media",
        r"\\server\share\media",
        r"\\?\C:\media",
        r"\\.\C:\media",
    ],
)
def test_invalid_media_root_env_fails_closed(
    monkeypatch: pytest.MonkeyPatch, bad: str
) -> None:
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", bad)
    with pytest.raises(cast_paths.CastPathError):
        cast_paths.configured_media_root()


def test_nul_media_root_env_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", r"C:\media_root")
    original_get = cast_paths.os.environ.get

    def _get(key, default=None):
        if key == "VEIL_RLY_MEDIA_ROOT":
            return "C:\\media\x00root"
        return original_get(key, default)

    monkeypatch.setattr(cast_paths.os.environ, "get", _get)
    with pytest.raises(cast_paths.CastPathError, match="NUL"):
        cast_paths.configured_media_root()


def test_malformed_cast_paths_toml_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    veil = tmp_path / "veil_bad_toml"
    veil.mkdir()
    (veil / "cast_paths.toml").write_text("this is not toml [[[", encoding="utf-8")
    monkeypatch.setenv("VEIL_RLY_ROOT", str(veil))
    with pytest.raises(cast_paths.CastPathError, match="malformed"):
        cast_paths.configured_media_root()


def test_media_author_dir_takes_precedence_over_shelf(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    media = tmp_path / "media_vault"
    vault_author = media / "author" / "aspen"
    vault_author.mkdir(parents=True)
    (vault_author / "vault.jpg").write_bytes(b"vault")
    shelf_folder = tmp_path / "shelf" / "Aspen"
    _shelf_author(shelf_folder, "shelf.jpg")
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))
    resolved = cast_paths.resolve_author_dir("aspen", shelf_folder)
    assert resolved is not None
    chosen, containment = resolved
    assert chosen == vault_author.resolve()
    assert containment == vault_author.resolve()
    assert (chosen / "vault.jpg").is_file()
    assert not (chosen / "shelf.jpg").exists()


def test_missing_media_author_dir_falls_back_to_shelf_with_warning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    media = tmp_path / "media_vault"
    (media / "author").mkdir(parents=True)
    shelf_folder = tmp_path / "shelf" / "Aspen"
    shelf_author = _shelf_author(shelf_folder)
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))
    resolved = cast_paths.resolve_author_dir("aspen", shelf_folder)
    assert resolved is not None
    chosen, containment = resolved
    assert chosen == shelf_author.resolve()
    assert containment == shelf_folder.resolve()
    err = capsys.readouterr().err
    assert "falling back" in err
    assert "aspen" in err


def test_media_author_dir_does_not_merge_shelf_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    media = tmp_path / "media_vault"
    vault_author = media / "author" / "aspen"
    vault_author.mkdir(parents=True)
    (vault_author / "only_vault.jpg").write_bytes(b"vault")
    shelf_folder = tmp_path / "shelf" / "Aspen"
    _shelf_author(shelf_folder, "only_shelf.jpg")
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))
    resolved = cast_paths.resolve_author_dir("aspen", shelf_folder, warn=False)
    assert resolved is not None
    chosen, _containment = resolved
    names = {path.name for path in chosen.iterdir()}
    assert names == {"only_vault.jpg"}


def test_escaping_media_author_symlink_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    media = tmp_path / "media_vault"
    author_root = media / "author"
    author_root.mkdir(parents=True)
    outside = tmp_path / "outside_vault"
    outside.mkdir()
    (outside / "leak.jpg").write_bytes(b"leak")
    link = author_root / "aspen"
    _link_dir(link, outside)
    shelf_folder = tmp_path / "shelf" / "Aspen"
    _shelf_author(shelf_folder)
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))
    result = cast_paths.resolve_author_dir_result("aspen", shelf_folder, warn=False)
    assert result.status == "rejected"
    assert result.author_dir is None
    assert result.containment_root is None
    assert result.source is None
    assert result.reason
    with pytest.raises(cast_paths.CastPathError, match="escapes|containment"):
        cast_paths.resolve_author_dir("aspen", shelf_folder, warn=False)


def test_cross_slug_vault_file_symlink_is_rejected_by_per_slug_containment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    media = tmp_path / "media_vault"
    aspen = media / "author" / "aspen"
    amelia = media / "author" / "amelia"
    aspen.mkdir(parents=True)
    amelia.mkdir(parents=True)
    (amelia / "01.jpg").write_bytes(b"amelia")
    try:
        os.symlink(amelia / "01.jpg", aspen / "cross.jpg")
    except OSError:
        pytest.skip("file symlinks are not available")
    shelf_folder = tmp_path / "shelf" / "Aspen"
    _shelf_author(shelf_folder)
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))
    resolved = cast_paths.resolve_author_dir("aspen", shelf_folder, warn=False)
    assert resolved is not None
    chosen, containment = resolved
    assert chosen == aspen.resolve()
    assert containment == aspen.resolve()
    cross = chosen / "cross.jpg"
    assert os.path.lexists(cross)
    assert not cross.resolve().is_relative_to(containment)


def test_escaping_shelf_author_symlink_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    veil = tmp_path / "veil_no_toml"
    veil.mkdir()
    monkeypatch.setenv("VEIL_RLY_ROOT", str(veil))
    shelf_folder = tmp_path / "shelf" / "Aspen"
    shelf_folder.mkdir(parents=True)
    outside = tmp_path / "outside_shelf"
    outside.mkdir()
    (outside / "leak.jpg").write_bytes(b"leak")
    _link_dir(shelf_folder / "author", outside)
    assert cast_paths.resolve_author_dir("aspen", shelf_folder) is None
    missing = cast_paths.resolve_author_dir_result("aspen", shelf_folder, warn=False)
    assert missing.status == "missing"


def test_archived_under_21_slug_never_resolves_from_media_author_root(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    media = tmp_path / "media_vault"
    vault_author = media / "author" / "winnie"
    vault_author.mkdir(parents=True)
    (vault_author / "vault.jpg").write_bytes(b"vault")
    shelf_folder = tmp_path / "shelf" / "Winnie"
    shelf_author = _shelf_author(shelf_folder)
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))
    resolved = cast_paths.resolve_author_dir("winnie", shelf_folder, warn=False)
    assert resolved is not None
    chosen, containment = resolved
    assert chosen == shelf_author.resolve()
    assert containment == shelf_folder.resolve()
    assert chosen != vault_author.resolve()
    result = cast_paths.resolve_author_dir_result("winnie", shelf_folder, warn=False)
    assert result.status == "shelf_fallback"
    assert result.source == "shelf"
    assert result.author_dir == shelf_author.resolve()


@pytest.mark.parametrize(
    ("slug", "expected"),
    [
        ("aspen", True),
        ("aspen_01", True),
        ("a", True),
        ("aspen-01", False),
        ("aspen/01", False),
        ("aspen\\01", False),
        ("aspen.01", False),
        ("Aspen", False),
        ("", False),
        ("_aspen", False),
        ("aspen_", False),
        ("aspen 01", False),
    ],
)
def test_is_safe_slug_boundaries(slug: str, expected: bool) -> None:
    assert cast_paths.is_safe_slug(slug) is expected
    assert cast_paths._is_safe_slug(slug) is expected


def test_is_safe_slug_alias_is_public_function() -> None:
    assert cast_paths._is_safe_slug is cast_paths.is_safe_slug


def test_resolve_author_dir_result_vault_hit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    media = tmp_path / "media_vault"
    vault_author = media / "author" / "aspen"
    vault_author.mkdir(parents=True)
    (vault_author / "vault.jpg").write_bytes(b"vault")
    shelf_folder = tmp_path / "shelf" / "Aspen"
    _shelf_author(shelf_folder, "shelf.jpg")
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))
    result = cast_paths.resolve_author_dir_result("aspen", shelf_folder, warn=False)
    assert result.status == "vault_hit"
    assert result.source == "vault"
    assert result.author_dir == vault_author.resolve()
    assert result.containment_root == vault_author.resolve()
    assert result.reason is None


def test_empty_vault_slug_dir_is_vault_hit_without_shelf_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    media = tmp_path / "media_vault"
    vault_author = media / "author" / "aspen"
    vault_author.mkdir(parents=True)
    shelf_folder = tmp_path / "shelf" / "Aspen"
    _shelf_author(shelf_folder, "shelf.jpg")
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))
    result = cast_paths.resolve_author_dir_result("aspen", shelf_folder, warn=False)
    assert result.status == "vault_hit"
    assert result.author_dir == vault_author.resolve()
    assert list(result.author_dir.iterdir()) == []
    resolved = cast_paths.resolve_author_dir("aspen", shelf_folder, warn=False)
    assert resolved is not None
    chosen, containment = resolved
    assert chosen == vault_author.resolve()
    assert containment == vault_author.resolve()
    assert not (chosen / "shelf.jpg").exists()


def test_resolve_author_dir_result_shelf_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    media = tmp_path / "media_vault"
    (media / "author").mkdir(parents=True)
    shelf_folder = tmp_path / "shelf" / "Aspen"
    shelf_author = _shelf_author(shelf_folder)
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))
    result = cast_paths.resolve_author_dir_result("aspen", shelf_folder, warn=False)
    assert result.status == "shelf_fallback"
    assert result.source == "shelf"
    assert result.author_dir == shelf_author.resolve()
    assert result.containment_root == shelf_folder.resolve()


def test_resolve_author_dir_result_missing_when_neither_folder_exists(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    media = tmp_path / "media_vault"
    (media / "author").mkdir(parents=True)
    shelf_folder = tmp_path / "shelf" / "Aspen"
    shelf_folder.mkdir(parents=True)
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))
    result = cast_paths.resolve_author_dir_result("aspen", shelf_folder, warn=False)
    assert result.status == "missing"
    assert result.author_dir is None
    assert result.containment_root is None
    assert result.source is None
    assert cast_paths.resolve_author_dir("aspen", shelf_folder, warn=False) is None


def test_escaping_vault_dir_result_is_rejected_and_wrapper_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    media = tmp_path / "media_vault"
    author_root = media / "author"
    author_root.mkdir(parents=True)
    outside = tmp_path / "outside_vault"
    outside.mkdir()
    (outside / "leak.jpg").write_bytes(b"leak")
    _link_dir(author_root / "aspen", outside)
    shelf_folder = tmp_path / "shelf" / "Aspen"
    _shelf_author(shelf_folder)
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))
    result = cast_paths.resolve_author_dir_result("aspen", shelf_folder, warn=False)
    assert result.status == "rejected"
    assert result.author_dir is None
    with pytest.raises(cast_paths.CastPathError, match="escapes|containment"):
        cast_paths.resolve_author_dir("aspen", shelf_folder, warn=False)


def test_toml_missing_paths_table_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    veil = tmp_path / "veil_no_paths"
    veil.mkdir()
    (veil / "cast_paths.toml").write_text('title = "no paths"\n', encoding="utf-8")
    monkeypatch.setenv("VEIL_RLY_ROOT", str(veil))
    with pytest.raises(cast_paths.CastPathError, match=r"\[paths\]"):
        cast_paths.configured_media_root()


def test_toml_missing_media_root_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    veil = tmp_path / "veil_no_media_root"
    veil.mkdir()
    (veil / "cast_paths.toml").write_text(
        '[paths]\nauthor_rel = "author"\n', encoding="utf-8"
    )
    monkeypatch.setenv("VEIL_RLY_ROOT", str(veil))
    with pytest.raises(cast_paths.CastPathError, match="media_root"):
        cast_paths.configured_media_root()


def test_toml_file_valued_media_root_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    veil = tmp_path / "veil_file_media"
    media_file = tmp_path / "media_root_file"
    media_file.write_text("not a directory", encoding="utf-8")
    _write_media_toml(veil, media_file)
    monkeypatch.setenv("VEIL_RLY_ROOT", str(veil))
    with pytest.raises(cast_paths.CastPathError, match="not a directory"):
        cast_paths.configured_media_root()


@pytest.mark.parametrize(
    "author_rel",
    [
        "../escape",
        r"..\escape",
        "C:/abs_author",
        r"C:\abs_author",
        r"\\server\share\author",
        "",
        "   ",
        "author\x00rel",
    ],
)
def test_invalid_author_rel_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, author_rel: str
) -> None:
    veil = tmp_path / "veil_bad_author_rel"
    media = tmp_path / "media_vault"
    media.mkdir()
    veil.mkdir()
    if "\x00" in author_rel:
        (veil / "cast_paths.toml").write_bytes(
            b'[paths]\nmedia_root = "'
            + media.as_posix().encode("utf-8")
            + b'"\nauthor_rel = "author\x00rel"\n'
        )
    else:
        escaped = author_rel.replace("\\", "\\\\").replace('"', '\\"')
        (veil / "cast_paths.toml").write_text(
            "[paths]\n"
            f'media_root = "{media.as_posix()}"\n'
            f'author_rel = "{escaped}"\n',
            encoding="utf-8",
        )
    monkeypatch.setenv("VEIL_RLY_ROOT", str(veil))
    with pytest.raises(cast_paths.CastPathError):
        cast_paths.media_author_root()


@pytest.mark.parametrize(
    "nested",
    [
        REPO_ROOT / "docs",
        REPO_ROOT.parent / ".135_Veil_RLY",
        REPO_ROOT.parent / ".116_Ref_Media",
    ],
)
def test_media_root_nested_inside_forbidden_trees_fails_closed(
    nested: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    if not nested.is_dir():
        pytest.skip(f"nested media fixture is absent: {nested}")
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(nested))
    with pytest.raises(cast_paths.CastPathError, match="inside|forbidden"):
        cast_paths.configured_media_root()


def test_media_root_nested_inside_configured_veil_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    veil = tmp_path / "veil_nested_media"
    nested = veil / "inside_repo"
    nested.mkdir(parents=True)
    monkeypatch.setenv("VEIL_RLY_ROOT", str(veil))
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(nested))
    with pytest.raises(cast_paths.CastPathError, match="Veil RLY git repo"):
        cast_paths.configured_media_root()


def test_media_root_forbidden_dir_name_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    media = tmp_path / ".116_Ref_Media" / "vault"
    media.mkdir(parents=True)
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))
    with pytest.raises(cast_paths.CastPathError, match="forbidden"):
        cast_paths.configured_media_root()


def test_tmp_media_root_remains_allowed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    media = tmp_path / "media_vault"
    media.mkdir()
    monkeypatch.setenv("VEIL_RLY_MEDIA_ROOT", str(media))
    assert cast_paths.configured_media_root() == media
