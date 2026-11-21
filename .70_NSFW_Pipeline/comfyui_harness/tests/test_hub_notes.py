from __future__ import annotations

from pathlib import Path

import pytest

from comfyui_harness.hub_notes import (
    create_note,
    delete_note,
    get_note,
    list_notes,
    update_note,
)


@pytest.fixture
def notes_db(tmp_path: Path) -> Path:
    return tmp_path / "hub_notes.db"


def test_create_list_get(notes_db: Path):
    n = create_note(
        scope="walkthrough:orient",
        title="First look",
        body_md="Read glossary",
        db_path=notes_db,
    )
    assert n.id.startswith("note-")
    got = get_note(n.id, db_path=notes_db)
    assert got is not None
    assert got.title == "First look"
    assert list_notes(scope="walkthrough:orient", db_path=notes_db)[0].id == n.id
    assert list_notes(scope="other", db_path=notes_db) == []


def test_update_and_delete(notes_db: Path):
    n = create_note(scope="free", title="t", body_md="a", db_path=notes_db)
    u = update_note(n.id, title="t2", body_md="b", db_path=notes_db)
    assert u.title == "t2"
    assert u.body_md == "b"
    assert delete_note(n.id, db_path=notes_db) is True
    assert get_note(n.id, db_path=notes_db) is None


def test_scope_required(notes_db: Path):
    with pytest.raises(ValueError):
        create_note(scope="  ", db_path=notes_db)
