-- RLY bust baseline projection (schema v1)
-- Authoritative source: tracked JSON under docs/rly/bust_baseline/
-- This database records author-card classes and baseline still reads.
-- It does not store Atlas bust metrics.

PRAGMA foreign_keys = ON;

CREATE TABLE baseline_meta (
    id              INTEGER PRIMARY KEY CHECK (id = 1),
    schema_version  TEXT    NOT NULL CHECK (schema_version = 'rly.bust_baseline.v1'),
    recipe_id       TEXT    NOT NULL,
    character_count INTEGER NOT NULL CHECK (character_count >= 0),
    rendered_count  INTEGER NOT NULL CHECK (rendered_count >= 0)
) STRICT;

CREATE TABLE baseline_character (
    slug                    TEXT PRIMARY KEY,
    name                    TEXT NOT NULL,
    age_years               INTEGER,
    age_gate                TEXT NOT NULL,
    lock_status             TEXT NOT NULL,
    batch_id                TEXT,
    author_bust_size_class  TEXT,
    author_bust_shape_hang  TEXT,
    author_breast_status    TEXT,
    author_body_type        TEXT,
    author_cup              TEXT,
    author_band             TEXT,
    author_body_clause      TEXT,
    veil_bust_size_class    TEXT,
    veil_bust_shape_hang    TEXT
) STRICT;

CREATE TABLE baseline_still (
    slug                    TEXT PRIMARY KEY REFERENCES baseline_character(slug),
    batch_id                TEXT NOT NULL,
    recipe_id               TEXT NOT NULL,
    still_path              TEXT,
    seed                    INTEGER NOT NULL,
    identity_holds          TEXT,
    baseline_size_read      TEXT,
    baseline_hang_read      TEXT,
    baseline_imf_read       TEXT,
    baseline_cup_estimate   TEXT,
    size_delta              TEXT,
    hang_delta              TEXT,
    review_status           TEXT NOT NULL,
    notes                   TEXT
) STRICT;
