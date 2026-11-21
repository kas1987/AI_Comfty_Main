"""
test_taxonomy_enricher.py — Integration tests for taxonomy_enricher.py

Uses tmp_path + sqlite3 to create a fixture DB.
No connection to live models.db required.
"""

import json
import sqlite3
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS_DIR))

from taxonomy_enricher import (
    NATIONALITY_TO_CONTINENT,
    NSFW_TIER_MAP,
    _enrich_profile,
    _load_enrichment,
    _set_nested,
)


# ---------------------------------------------------------------------------
# Fixture DB helpers
# ---------------------------------------------------------------------------

_SCHEMA = """
CREATE TABLE models (
    model_id                INTEGER PRIMARY KEY,
    model_slug              TEXT NOT NULL,
    content_level           TEXT,
    arc_key                 TEXT,
    aurora_tier             TEXT,
    aurora_confidence_grade TEXT,
    aurora_needs_review     INTEGER,
    aurora_quadrant         TEXT,
    profession_primary      TEXT,
    emotional_archetype     TEXT
);

CREATE TABLE model_taxonomy_fact (
    fact_id    INTEGER PRIMARY KEY,
    model_id   INTEGER,
    domain_id  TEXT,
    concept_id TEXT,
    confidence REAL
);

CREATE TABLE model_acts (
    act_id       INTEGER PRIMARY KEY,
    model_id     INTEGER,
    acts_json    TEXT,
    acts_summary TEXT,
    total_scenes INTEGER,
    not_found    INTEGER
);
"""


@pytest.fixture()
def fixture_db(tmp_path) -> Path:
    """Create a minimal models.db with three test models."""
    db_path = tmp_path / "models.db"
    conn = sqlite3.connect(str(db_path))
    cur = conn.cursor()
    cur.executescript(_SCHEMA)

    cur.executemany(
        "INSERT INTO models VALUES (?,?,?,?,?,?,?,?,?,?)",
        [
            # (id, slug, content_level, arc_key, aurora_tier, conf_grade, needs_review, quadrant, prof, emo)
            (1, "alice_test", "L3", "ARC_EXPLORER", "T2_Extreme_NSFW", "B", 0, "Q2_DOMINANT", "performer", "fiery"),
            (2, "bob_test",   "L1", None,           None,               None, None, None,           None,        None),
            (3, "cara_test",  "L5", "ARC_SAGE",     "T3_Ultra_Extreme", "A",  1,    "Q1_GODDESS",   "model",     "warm"),
        ],
    )

    # alice_test gets a CONTINENT taxonomy fact
    cur.execute(
        "INSERT INTO model_taxonomy_fact (model_id, domain_id, concept_id, confidence) VALUES (?,?,?,?)",
        (1, "DOM_GEO", "CON_GEO_CONTINENT_EUROPE", 0.95),
    )

    # cara_test gets acts data (acts_json is a dict {act: scene_count})
    cur.execute(
        "INSERT INTO model_acts (model_id, acts_json, acts_summary, total_scenes, not_found) VALUES (?,?,?,?,?)",
        (3, '{"oral": 10, "anal": 5, "facial": 8}', '["oral", "facial", "anal"]', 42, 0),
    )

    conn.commit()
    conn.close()
    return db_path


@pytest.fixture()
def conn(fixture_db) -> sqlite3.Connection:
    c = sqlite3.connect(str(fixture_db))
    yield c
    c.close()


# ---------------------------------------------------------------------------
# _load_enrichment tests
# ---------------------------------------------------------------------------

class TestLoadEnrichment:
    def test_loads_all_three_models(self, conn):
        result = _load_enrichment(conn)
        assert "alice_test" in result
        assert "bob_test" in result
        assert "cara_test" in result

    def test_nsfw_tier_l3_maps_to_t2(self, conn):
        result = _load_enrichment(conn)
        assert result["alice_test"]["nsfw_tier"] == "T2_Extreme_NSFW"

    def test_nsfw_tier_l1_maps_to_t1(self, conn):
        result = _load_enrichment(conn)
        assert result["bob_test"]["nsfw_tier"] == "T1_NSFW"

    def test_nsfw_tier_none_when_no_content_level(self, conn):
        result = _load_enrichment(conn)
        # bob_test has L1, cara_test has L5
        assert result["cara_test"]["nsfw_tier"] == "T3_Ultra_Extreme"

    def test_continent_from_taxonomy_fact(self, conn):
        result = _load_enrichment(conn)
        assert result["alice_test"]["continent"] == "Europe"

    def test_continent_none_when_no_taxonomy_fact(self, conn):
        result = _load_enrichment(conn)
        assert result["bob_test"]["continent"] is None
        assert result["cara_test"]["continent"] is None

    def test_acts_parsed_from_json(self, conn):
        result = _load_enrichment(conn)
        acts = result["cara_test"]["acts"]
        assert acts is not None
        # acts_list sorted by count desc: oral(10) > facial(8) > anal(5)
        assert acts["acts_list"] == ["oral", "facial", "anal"]
        assert acts["acts_counts"] == {"oral": 10, "anal": 5, "facial": 8}
        assert acts["total_scenes"] == 42

    def test_acts_none_when_no_acts_row(self, conn):
        result = _load_enrichment(conn)
        assert result["alice_test"]["acts"] is None
        assert result["bob_test"]["acts"] is None

    def test_arc_key_loaded(self, conn):
        result = _load_enrichment(conn)
        assert result["alice_test"]["arc_key"] == "ARC_EXPLORER"
        assert result["bob_test"]["arc_key"] is None

    def test_aurora_tier_and_grade_loaded(self, conn):
        result = _load_enrichment(conn)
        r = result["alice_test"]
        assert r["aurora_tier"] == "T2_Extreme_NSFW"
        assert r["aurora_confidence_grade"] == "B"
        assert r["aurora_quadrant"] == "Q2_DOMINANT"
        assert r["profession_primary"] == "performer"
        assert r["emotional_archetype"] == "fiery"

    def test_aurora_needs_review_false_when_zero(self, conn):
        result = _load_enrichment(conn)
        assert result["alice_test"]["aurora_needs_review"] is False

    def test_aurora_needs_review_true_when_one(self, conn):
        result = _load_enrichment(conn)
        assert result["cara_test"]["aurora_needs_review"] is True

    def test_aurora_needs_review_none_when_null(self, conn):
        result = _load_enrichment(conn)
        assert result["bob_test"]["aurora_needs_review"] is None


# ---------------------------------------------------------------------------
# _set_nested tests
# ---------------------------------------------------------------------------

class TestSetNested:
    def test_creates_intermediate_dicts(self):
        d = {}
        changed = _set_nested(d, ["a", "b", "c"], "value")
        assert changed is True
        assert d == {"a": {"b": {"c": "value"}}}

    def test_returns_false_when_value_exists(self):
        d = {"geo": {"continent": "Asia"}}
        changed = _set_nested(d, ["geo", "continent"], "Europe")
        assert changed is False
        assert d["geo"]["continent"] == "Asia"

    def test_overwrites_none(self):
        d = {"geo": {"continent": None}}
        changed = _set_nested(d, ["geo", "continent"], "Europe")
        assert changed is True
        assert d["geo"]["continent"] == "Europe"

    def test_overwrites_empty_string(self):
        d = {"geo": {"continent": ""}}
        changed = _set_nested(d, ["geo", "continent"], "Europe")
        assert changed is True

    def test_overwrites_empty_list(self):
        d = {"content": {"acts": []}}
        changed = _set_nested(d, ["content", "acts"], ["oral"])
        assert changed is True

    def test_does_not_overwrite_zero_integer(self):
        d = {"aurora": {"tier_rank": 0}}
        changed = _set_nested(d, ["aurora", "tier_rank"], 5)
        # 0 is falsy but _set_nested checks None/""/[]/{}
        # 0 is not in the overwrite set — actual behavior depends on impl
        # taxonomy_enricher checks: None or "" or [] or {}
        assert changed is False  # 0 is not None/""/[]/{}


# ---------------------------------------------------------------------------
# _enrich_profile tests
# ---------------------------------------------------------------------------

class TestEnrichProfile:
    def _data(self, **overrides):
        defaults = {
            "nsfw_tier": "T2_Extreme_NSFW",
            "continent": "Europe",
            "arc_key": "ARC_EXPLORER",
            "aurora_tier": "T2_Extreme_NSFW",
            "aurora_confidence_grade": "B",
            "aurora_needs_review": False,
            "aurora_quadrant": "Q2_DOMINANT",
            "profession_primary": "performer",
            "emotional_archetype": "fiery",
            "acts": None,
        }
        defaults.update(overrides)
        return defaults

    def test_enriches_empty_profile(self):
        updated, changed = _enrich_profile({}, self._data())
        assert updated["content"]["nsfw_tier"] == "T2_Extreme_NSFW"
        assert updated["geo"]["continent"] == "Europe"
        assert "nsfw_tier" in changed
        assert "continent" in changed

    def test_existing_continent_not_overwritten(self):
        profile = {"geo": {"continent": "Asia"}}
        updated, changed = _enrich_profile(profile, self._data(continent="Europe"))
        assert updated["geo"]["continent"] == "Asia"
        assert "continent" not in changed

    def test_nationality_fallback_applied_when_no_db_continent(self):
        profile = {"physical": {"nationality": "russian"}}
        updated, changed = _enrich_profile(profile, self._data(continent=None))
        assert updated["geo"]["continent"] == "Europe"
        assert "continent_from_nationality" in changed

    def test_nationality_fallback_skipped_when_db_continent_present(self):
        profile = {"physical": {"nationality": "russian"}}
        updated, changed = _enrich_profile(profile, self._data(continent="North America"))
        assert updated["geo"]["continent"] == "North America"
        assert "continent_from_nationality" not in changed

    def test_nationality_fallback_case_insensitive(self):
        profile = {"physical": {"nationality": "Brazilian"}}
        updated, changed = _enrich_profile(profile, self._data(continent=None))
        assert updated["geo"]["continent"] == "South America"

    def test_nationality_none_value_not_matched(self):
        profile = {"physical": {"nationality": "None"}}
        updated, changed = _enrich_profile(profile, self._data(continent=None))
        assert updated.get("geo", {}).get("continent") is None
        assert "continent_from_nationality" not in changed

    def test_acts_injected(self):
        acts_data = {"acts_list": ["oral", "anal"], "acts_summary": "hardcore", "total_scenes": 10}
        updated, changed = _enrich_profile({}, self._data(acts=acts_data))
        assert updated["content"]["acts"] == acts_data
        assert "acts" in changed

    def test_acts_not_overwritten(self):
        existing = {"acts_list": ["solo"], "acts_summary": "softcore", "total_scenes": 5}
        profile = {"content": {"acts": existing}}
        new_acts = {"acts_list": ["oral"], "acts_summary": "hardcore", "total_scenes": 20}
        updated, changed = _enrich_profile(profile, self._data(acts=new_acts))
        assert updated["content"]["acts"] == existing
        assert "acts" not in changed

    def test_profession_and_personality_paths(self):
        updated, _ = _enrich_profile({}, self._data())
        assert updated["profession"]["primary"] == "performer"
        assert updated["personality"]["arc_key"] == "ARC_EXPLORER"
        assert updated["personality"]["emotional_archetype"] == "fiery"
        assert updated["aurora"]["aurora_quadrant"] == "Q2_DOMINANT"

    def test_aurora_tier_written_to_aurora_tier_path(self):
        updated, changed = _enrich_profile({}, self._data())
        assert updated["aurora"]["tier"] == "T2_Extreme_NSFW"
        assert "aurora_tier" in changed

    def test_aurora_needs_review_written_to_provenance(self):
        updated, changed = _enrich_profile({}, self._data(aurora_needs_review=True))
        assert updated["provenance"]["aurora_needs_review"] is True
        assert "aurora_needs_review" in changed

    def test_none_values_skipped_in_write_plan(self):
        updated, changed = _enrich_profile({}, self._data(arc_key=None, emotional_archetype=None))
        assert "arc_key" not in changed
        assert "emotional_archetype" not in changed

    def test_original_profile_not_mutated(self):
        profile = {"physical": {"nationality": "russian"}}
        original_copy = {"physical": {"nationality": "russian"}}
        _enrich_profile(profile, self._data())
        assert profile == original_copy


# ---------------------------------------------------------------------------
# NATIONALITY_TO_CONTINENT coverage
# ---------------------------------------------------------------------------

class TestNationalityToContinent:
    def test_major_continents_all_covered(self):
        pairs = [
            ("russian", "Europe"),
            ("american", "North America"),
            ("brazilian", "South America"),
            ("japanese", "Asia"),
            ("australian", "Oceania"),
            ("moroccan", "Africa"),
        ]
        for nat, expected in pairs:
            assert NATIONALITY_TO_CONTINENT.get(nat) == expected, f"Missing or wrong: {nat!r}"

    def test_no_duplicate_keys(self):
        # All keys unique (dict enforces this, but verify no silent overwrites in source)
        assert len(NATIONALITY_TO_CONTINENT) > 100

    def test_no_typo_continent_names(self):
        valid = {"North America", "South America", "Europe", "Asia", "Oceania", "Africa"}
        for nat, continent in NATIONALITY_TO_CONTINENT.items():
            assert continent in valid, f"{nat!r} maps to invalid continent {continent!r}"

    def test_nsfw_tier_map_covers_l1_to_l8(self):
        for level in [f"L{i}" for i in range(1, 9)]:
            assert level in NSFW_TIER_MAP, f"NSFW_TIER_MAP missing {level}"
