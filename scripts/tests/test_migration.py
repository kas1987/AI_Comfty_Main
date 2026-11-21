"""
Tests for migrate_scraped_models.py
Uses tmp_path exclusively — no real E: or D: paths.
"""

import json
import sqlite3
import sys
from pathlib import Path

import pytest

# Locate the script relative to this test file (no hardcoded drives)
SCRIPTS_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS_DIR))

import migrate_scraped_models as mig


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture()
def base(tmp_path: Path) -> Path:
    """Synthetic scraped_models directory."""
    d = tmp_path / "scraped_models"
    d.mkdir()
    return d


@pytest.fixture()
def db_path(tmp_path: Path) -> Path:
    """Minimal in-memory-style models.db written to tmp_path."""
    path = tmp_path / "models.db"
    conn = sqlite3.connect(str(path))
    conn.execute(
        """
        CREATE TABLE models (
            model_id INTEGER PRIMARY KEY AUTOINCREMENT,
            model_slug TEXT NOT NULL UNIQUE,
            model_directory TEXT,
            updated_at TEXT
        )
        """
    )
    rows = [
        ("alissa_foxy",       r"E:\scraped_models\Alissa_Foxy"),
        ("alysha_bandy",      r"E:\scraped_models\Alysha_Bandy"),
        ("adriana-sweetblonde", r"E:\scraped_models\adriana-sweetblonde"),
    ]
    conn.executemany("INSERT INTO models (model_slug, model_directory) VALUES (?,?)", rows)
    conn.commit()
    conn.close()
    return path


def make_char_folder(base: Path, name: str, files: list[str] | None = None) -> Path:
    """Create a character folder with optional internal files."""
    folder = base / name
    folder.mkdir(parents=True, exist_ok=True)
    for fname in (files or []):
        (folder / fname).write_text("placeholder", encoding="utf-8")
    return folder


# ---------------------------------------------------------------------------
# Detection helpers
# ---------------------------------------------------------------------------

class TestDetectionHelpers:
    def test_capitalized_underscore_detected(self):
        assert mig.is_capitalized_underscore("Alissa_Foxy") is True
        assert mig.is_capitalized_underscore("La_Petite_Ange") is True

    def test_all_lowercase_underscore_not_detected(self):
        assert mig.is_capitalized_underscore("alissa_foxy") is False

    def test_hyphenated_lowercase_detected(self):
        assert mig.is_hyphenated_lowercase("adriana-sweetblonde") is True

    def test_capitalized_not_hyphenated(self):
        assert mig.is_hyphenated_lowercase("Alissa_Foxy") is False

    def test_hyphenated_with_uppercase_not_detected(self):
        assert mig.is_hyphenated_lowercase("Adriana-Sweetblonde") is False


# ---------------------------------------------------------------------------
# collect_renames — dry-run planning
# ---------------------------------------------------------------------------

class TestCollectRenames:
    def test_capitalized_folders_in_rename_list(self, base: Path):
        make_char_folder(base, "Alissa_Foxy")
        make_char_folder(base, "Alysha_Bandy")
        make_char_folder(base, "adriana-sweetblonde")  # should NOT appear by default

        ops = mig.collect_renames(base, normalize_hyphens=False)
        names = [op["old_name"] for op in ops]

        assert "Alissa_Foxy" in names
        assert "Alysha_Bandy" in names
        assert "adriana-sweetblonde" not in names

    def test_hyphenated_not_in_default_rename_list(self, base: Path):
        make_char_folder(base, "adriana-sweetblonde")
        make_char_folder(base, "alexa-throat")

        ops = mig.collect_renames(base, normalize_hyphens=False)
        names = [op["old_name"] for op in ops]

        assert "adriana-sweetblonde" not in names
        assert "alexa-throat" not in names

    def test_hyphenated_included_when_flag_set(self, base: Path):
        make_char_folder(base, "adriana-sweetblonde")
        make_char_folder(base, "Alissa_Foxy")

        ops = mig.collect_renames(base, normalize_hyphens=True)
        names = [op["old_name"] for op in ops]

        assert "adriana-sweetblonde" in names
        assert "Alissa_Foxy" in names

    def test_rename_targets_correct_lowercase(self, base: Path):
        make_char_folder(base, "Alissa_Foxy")

        ops = mig.collect_renames(base, normalize_hyphens=False)
        op = next(o for o in ops if o["old_name"] == "Alissa_Foxy")

        assert op["new_name"] == "alissa_foxy"
        assert op["reason"] == "capitalized_underscore"

    def test_already_normalized_folder_not_collected(self, base: Path):
        make_char_folder(base, "alissa_foxy")  # already lowercase

        ops = mig.collect_renames(base, normalize_hyphens=False)
        names = [op["old_name"] for op in ops]

        assert "alissa_foxy" not in names


# ---------------------------------------------------------------------------
# internal_file_renames
# ---------------------------------------------------------------------------

class TestInternalFileRenames:
    def test_normalized_json_renamed(self, base: Path):
        folder = make_char_folder(
            base, "Alissa_Foxy",
            files=["Alissa_Foxy_normalized.json", "Alissa_Foxy_personality_profile.json"],
        )
        pairs = mig.internal_file_renames(folder, "Alissa_Foxy", "alissa_foxy")
        names = {src.name: dst.name for src, dst in pairs}

        assert names.get("Alissa_Foxy_normalized.json") == "alissa_foxy_normalized.json"
        assert names.get("Alissa_Foxy_personality_profile.json") == "alissa_foxy_personality_profile.json"

    def test_non_matching_files_excluded(self, base: Path):
        folder = make_char_folder(
            base, "Alissa_Foxy",
            files=["CHARACTER_PROFILE.json", "galleries", "Alissa_Foxy_normalized.json"],
        )
        pairs = mig.internal_file_renames(folder, "Alissa_Foxy", "alissa_foxy")
        src_names = [src.name for src, _ in pairs]

        assert "CHARACTER_PROFILE.json" not in src_names
        # galleries is a dir, not a file — excluded naturally
        assert "Alissa_Foxy_normalized.json" in src_names

    def test_md_files_renamed(self, base: Path):
        folder = make_char_folder(
            base, "Alissa_Foxy",
            files=["Alissa_Foxy_notes.md"],
        )
        pairs = mig.internal_file_renames(folder, "Alissa_Foxy", "alissa_foxy")
        names = {src.name: dst.name for src, dst in pairs}

        assert names.get("Alissa_Foxy_notes.md") == "alissa_foxy_notes.md"

    def test_empty_folder_returns_empty(self, base: Path):
        folder = make_char_folder(base, "Alissa_Foxy")
        pairs = mig.internal_file_renames(folder, "Alissa_Foxy", "alissa_foxy")
        assert pairs == []


# ---------------------------------------------------------------------------
# execute_rename — idempotency
# ---------------------------------------------------------------------------

class TestIdempotency:
    def test_already_done_entry_skipped(self, base: Path):
        # Use a name where old != new as actual different filesystem paths
        # (avoids Windows case-insensitive FS collision between Foo and foo)
        make_char_folder(base, "Alissa_Foxy")

        state = {"capitalized_underscore:Alissa_Foxy": {"status": "done", "new_name": "alissa_foxy"}}
        op = {
            "old_name": "Alissa_Foxy",
            "new_name": "alissa_foxy",
            "old_path": str(base / "Alissa_Foxy"),
            "new_path": str(base / "alissa_foxy"),
            "reason": "capitalized_underscore",
        }

        acted = mig.execute_rename(op, base, state, dry_run=False, do_backup=False)

        # Key assertion: skip reported, no rename executed
        assert acted is False
        # On Windows the lowercase path resolves to the same inode; the folder still exists
        # under the original mixed-case name — confirm it was not removed/moved elsewhere.
        assert (base / "Alissa_Foxy").exists(), "Source folder should still exist (skipped)"

    def test_dest_exists_source_gone_skipped(self, base: Path):
        # Destination already exists, source is gone — re-run should be no-op
        make_char_folder(base, "alissa_foxy")  # dest exists
        # source "Alissa_Foxy" never created

        state = {}
        op = {
            "old_name": "Alissa_Foxy",
            "new_name": "alissa_foxy",
            "old_path": str(base / "Alissa_Foxy"),
            "new_path": str(base / "alissa_foxy"),
            "reason": "capitalized_underscore",
        }

        acted = mig.execute_rename(op, base, state, dry_run=False, do_backup=False)
        assert acted is False

    def test_rerun_after_success_is_noop(self, base: Path, tmp_path: Path):
        """Execute rename, then re-run: second run skips via state file."""
        make_char_folder(
            base, "Alissa_Foxy",
            files=["Alissa_Foxy_normalized.json"],
        )

        state_file = tmp_path / "state.json"
        state: dict = {}
        op = {
            "old_name": "Alissa_Foxy",
            "new_name": "alissa_foxy",
            "old_path": str(base / "Alissa_Foxy"),
            "new_path": str(base / "alissa_foxy"),
            "reason": "capitalized_underscore",
        }

        # First run
        mig.execute_rename(op, base, state, dry_run=False, do_backup=False)
        assert (base / "alissa_foxy").exists()

        # Simulate second run with state loaded
        acted = mig.execute_rename(op, base, state, dry_run=False, do_backup=False)
        assert acted is False


# ---------------------------------------------------------------------------
# execute_rename — dry-run
# ---------------------------------------------------------------------------

class TestDryRun:
    def test_dry_run_does_not_rename_folder(self, base: Path):
        # Use a hyphenated -> underscore rename: old "addr-test" and new "addr_test"
        # are genuinely different strings on all filesystems (no case-collision issue).
        make_char_folder(
            base, "addr-test",
            files=[],
        )
        state: dict = {}
        op = {
            "old_name": "addr-test",
            "new_name": "addr_test",
            "old_path": str(base / "addr-test"),
            "new_path": str(base / "addr_test"),
            "reason": "hyphenated_lowercase",
        }

        acted = mig.execute_rename(op, base, state, dry_run=True, do_backup=False)

        assert acted is True  # would act
        assert (base / "addr-test").exists(), "Source must still exist after dry-run"
        assert not (base / "addr_test").exists(), "Dest must NOT exist after dry-run"

    def test_dry_run_does_not_write_state(self, base: Path):
        make_char_folder(base, "Alissa_Foxy")
        state: dict = {}
        op = {
            "old_name": "Alissa_Foxy",
            "new_name": "alissa_foxy",
            "old_path": str(base / "Alissa_Foxy"),
            "new_path": str(base / "alissa_foxy"),
            "reason": "capitalized_underscore",
        }

        mig.execute_rename(op, base, state, dry_run=True, do_backup=False)

        # State dict is not written to disk in dry-run; it's also not mutated
        assert state == {}


# ---------------------------------------------------------------------------
# Database update
# ---------------------------------------------------------------------------

class TestDbUpdate:
    def test_directory_updated_for_known_slug(self, db_path: Path):
        new_dir = r"E:\scraped_models\alissa_foxy"
        ok = mig.db_update_directory(db_path, "alissa_foxy", new_dir, dry_run=False)
        assert ok is True

        conn = sqlite3.connect(str(db_path))
        row = conn.execute(
            "SELECT model_directory FROM models WHERE model_slug = 'alissa_foxy'"
        ).fetchone()
        conn.close()
        assert row[0] == new_dir

    def test_dry_run_does_not_update_db(self, db_path: Path):
        original = r"E:\scraped_models\Alissa_Foxy"
        ok = mig.db_update_directory(
            db_path, "alissa_foxy", r"E:\scraped_models\alissa_foxy", dry_run=True
        )
        assert ok is True  # row found

        conn = sqlite3.connect(str(db_path))
        row = conn.execute(
            "SELECT model_directory FROM models WHERE model_slug = 'alissa_foxy'"
        ).fetchone()
        conn.close()
        assert row[0] == original, "Dry-run must not modify DB"

    def test_missing_slug_returns_false(self, db_path: Path):
        ok = mig.db_update_directory(
            db_path, "nonexistent_slug", r"E:\scraped_models\nonexistent_slug", dry_run=False
        )
        assert ok is False

    def test_missing_db_returns_false(self, tmp_path: Path):
        missing = tmp_path / "no_such.db"
        ok = mig.db_update_directory(missing, "alissa_foxy", "/any/path", dry_run=False)
        assert ok is False


# ---------------------------------------------------------------------------
# LoRA subdir rename
# ---------------------------------------------------------------------------

class TestLoraRenames:
    def test_lora_build_set_collected(self, base: Path):
        char_folder = make_char_folder(base, "alissa_foxy")
        (char_folder / "LoRA Build Set").mkdir()

        ops = mig.collect_lora_renames(base, "alissa_foxy")

        assert len(ops) == 1
        assert ops[0]["old_name"] == "LoRA Build Set"
        assert ops[0]["new_name"] == "lora_build_set"

    def test_lora_absent_returns_empty(self, base: Path):
        make_char_folder(base, "alissa_foxy")  # no LoRA Build Set subdir

        ops = mig.collect_lora_renames(base, "alissa_foxy")
        assert ops == []

    def test_lora_rename_executed(self, base: Path):
        char_folder = make_char_folder(base, "alissa_foxy")
        lora_dir = char_folder / "LoRA Build Set"
        lora_dir.mkdir()

        state: dict = {}
        op = {
            "old_name": "LoRA Build Set",
            "new_name": "lora_build_set",
            "old_path": str(lora_dir),
            "new_path": str(char_folder / "lora_build_set"),
            "reason": "lora_build_set",
        }

        mig.execute_rename(op, base, state, dry_run=False, do_backup=False)

        assert not lora_dir.exists()
        assert (char_folder / "lora_build_set").exists()


# ---------------------------------------------------------------------------
# State persistence
# ---------------------------------------------------------------------------

class TestStatePersistence:
    def test_state_round_trips(self, tmp_path: Path):
        state_file = tmp_path / "state.json"
        data = {"capitalized_underscore:Alissa_Foxy": {"status": "done", "new_name": "alissa_foxy"}}

        # Temporarily override LOGS_DIR
        original = mig.LOGS_DIR
        mig.LOGS_DIR = tmp_path
        try:
            mig.save_state(state_file, data)
            loaded = mig.load_state(state_file)
        finally:
            mig.LOGS_DIR = original

        assert loaded == data

    def test_load_missing_state_returns_empty(self, tmp_path: Path):
        result = mig.load_state(tmp_path / "nonexistent.json")
        assert result == {}
