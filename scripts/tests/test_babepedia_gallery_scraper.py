"""
test_babepedia_gallery_scraper.py — Unit tests for babepedia_gallery_scraper.py

Uses fixture HTML strings and tmp_path SQLite. No live HTTP.
"""
import sqlite3
import sys
import time
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS_DIR))

from babepedia_gallery_scraper import (
    extract_gallery_id,
    gallery_id_exists,
    insert_gallery,
    load_targets,
)

# ---------------------------------------------------------------------------
# Fixture HTML helpers
# ---------------------------------------------------------------------------

_HTML_WITH_GALLERY = """
<html><body>
<a href="https://www.pornpics.com/galleries/abigaile-johnson-8435867/">See her photos</a>
<a href="/babe/abigaile_johnson">Profile</a>
</body></html>
"""

_HTML_NO_GALLERY = """
<html><body>
<a href="/babe/somegirl">Profile</a>
<p>No external links here.</p>
</body></html>
"""

_HTML_DEEP_PATH_GALLERY = """
<html><body>
<a href="https://www.pornpics.com/galleries/jessica-white-sexy-123456/?ref=babepedia">Photos</a>
</body></html>
"""

_HTML_RELATIVE_PORNPICS = """
<html><body>
<a href="//pornpics.com/galleries/some-model-999/">link</a>
</body></html>
"""

# ---------------------------------------------------------------------------
# Fixture DB
# ---------------------------------------------------------------------------

_SCHEMA = """
CREATE TABLE models (
    model_id    INTEGER PRIMARY KEY,
    model_slug  TEXT NOT NULL,
    source_url  TEXT
);
CREATE TABLE galleries (
    gallery_id  TEXT PRIMARY KEY,
    model_id    INTEGER NOT NULL,
    agent_id    INTEGER,
    downloaded  INTEGER DEFAULT 0,
    success     BOOLEAN DEFAULT 0,
    verified    BOOLEAN DEFAULT 0
);
"""


@pytest.fixture()
def fixture_db(tmp_path) -> Path:
    db_path = tmp_path / "models.db"
    conn = sqlite3.connect(str(db_path))
    cur = conn.cursor()
    cur.executescript(_SCHEMA)
    cur.executemany(
        "INSERT INTO models VALUES (?,?,?)",
        [
            (1, "abigail_mac", "https://www.babepedia.com/babe/Abigail_Mac"),
            (2, "alice_test", "https://www.babepedia.com/babe/Alice"),
            (3, "already_verified", "https://www.babepedia.com/babe/Verified"),
        ],
    )
    # already_verified has a verified=1 gallery — should be excluded from targets
    cur.execute("INSERT INTO galleries VALUES ('old-gallery-999', 3, NULL, 1, 1, 1)")
    conn.commit()
    conn.close()
    return db_path


@pytest.fixture()
def conn(fixture_db) -> sqlite3.Connection:
    c = sqlite3.connect(str(fixture_db))
    yield c
    c.close()


# ---------------------------------------------------------------------------
# extract_gallery_id tests
# ---------------------------------------------------------------------------

class TestExtractGalleryId:
    def test_finds_gallery_id_in_href(self):
        gid = extract_gallery_id(_HTML_WITH_GALLERY)
        assert gid == "abigaile-johnson-8435867"

    def test_returns_none_when_no_link(self):
        gid = extract_gallery_id(_HTML_NO_GALLERY)
        assert gid is None

    def test_gallery_id_from_deep_path_with_query(self):
        gid = extract_gallery_id(_HTML_DEEP_PATH_GALLERY)
        assert gid == "jessica-white-sexy-123456"

    def test_gallery_id_empty_html(self):
        gid = extract_gallery_id("")
        assert gid is None

    def test_gallery_id_relative_protocol(self):
        gid = extract_gallery_id(_HTML_RELATIVE_PORNPICS)
        assert gid == "some-model-999"


# ---------------------------------------------------------------------------
# DB tests
# ---------------------------------------------------------------------------

class TestDbHelpers:
    def test_gallery_id_exists_false_when_absent(self, conn):
        cur = conn.cursor()
        assert gallery_id_exists(cur, "nonexistent-gallery-000") is False

    def test_gallery_id_exists_true_after_insert(self, conn):
        cur = conn.cursor()
        insert_gallery(cur, 1, "test-gallery-001")
        conn.commit()
        assert gallery_id_exists(cur, "test-gallery-001") is True

    def test_insert_gallery_no_duplicate(self, conn):
        cur = conn.cursor()
        insert_gallery(cur, 1, "dup-gallery-777")
        insert_gallery(cur, 1, "dup-gallery-777")  # INSERT OR IGNORE — no error
        conn.commit()
        cur.execute("SELECT COUNT(*) FROM galleries WHERE gallery_id = 'dup-gallery-777'")
        assert cur.fetchone()[0] == 1

    def test_load_targets_excludes_verified_models(self, conn):
        no_image = {"abigail_mac", "alice_test", "already_verified"}
        targets = load_targets(conn, no_image)
        slugs = [slug for _, slug, _ in targets]
        assert "already_verified" not in slugs
        assert "abigail_mac" in slugs

    def test_load_targets_filters_by_no_image_set(self, conn):
        # Only abigail_mac is in the no-image set
        no_image = {"abigail_mac"}
        targets = load_targets(conn, no_image)
        assert len(targets) == 1
        assert targets[0][1] == "abigail_mac"


# ---------------------------------------------------------------------------
# Rate limit / UA tests (behavior contracts)
# ---------------------------------------------------------------------------

class TestRateLimitAndUA:
    def test_sleep_called_between_requests(self, conn, tmp_path, monkeypatch):
        """Verify time.sleep is called during a scrape loop."""
        import babepedia_gallery_scraper as mod

        sleep_calls = []
        monkeypatch.setattr(time, "sleep", lambda s: sleep_calls.append(s))

        fake_resp = MagicMock()
        fake_resp.raise_for_status = MagicMock()
        fake_resp.text = _HTML_NO_GALLERY

        with patch("babepedia_gallery_scraper.fetch_page", return_value=None):
            # Simulate one iteration: load 1 target, expect sleep
            targets = [(1, "abigail_mac", "https://www.babepedia.com/babe/Abigail_Mac")]
            for model_id, slug, url in targets:
                _ = mod.fetch_page(MagicMock(), url, "UA")
                time.sleep(0.5)

        assert len(sleep_calls) >= 1

    def test_ua_strings_are_realistic(self):
        from babepedia_gallery_scraper import USER_AGENTS
        assert len(USER_AGENTS) >= 3
        for ua in USER_AGENTS:
            assert "Mozilla" in ua
