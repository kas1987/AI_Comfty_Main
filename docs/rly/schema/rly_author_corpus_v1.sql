-- RLY author corpus projection (schema v1)
-- Authoritative sources: local RLY_Thot/*/author/* embedded PNG/EXIF metadata
-- and *.metadata.json civitai fields (plus read-only prompt_alignments.json join).
-- Pure offline/CPU harvest; does not mutate media, profiles, or ADR 0030 files.

PRAGMA foreign_keys = ON;

CREATE TABLE corpus_meta (
    id              INTEGER PRIMARY KEY CHECK (id = 1),
    schema_version  TEXT    NOT NULL CHECK (schema_version = 'rly.author_corpus.v1'),
    ddl_sha256      TEXT    NOT NULL,
    card_count      INTEGER NOT NULL CHECK (card_count >= 0),
    image_count     INTEGER NOT NULL CHECK (image_count >= 0),
    prompt_count    INTEGER NOT NULL CHECK (prompt_count >= 0),
    recipe_count    INTEGER NOT NULL CHECK (recipe_count >= 0),
    workflow_count  INTEGER NOT NULL CHECK (workflow_count >= 0),
    built_at_utc    TEXT    NOT NULL
) STRICT;

CREATE TABLE card (
    slug                TEXT PRIMARY KEY,
    name                TEXT NOT NULL,
    metadata_file       TEXT NOT NULL,
    primary_trigger     TEXT,
    trained_words_json  TEXT NOT NULL,
    trained_word_count  INTEGER NOT NULL CHECK (trained_word_count >= 0),
    base_model          TEXT,
    civitai_model_id    INTEGER,
    civitai_version_id  INTEGER,
    creator_name        TEXT,
    stats_json          TEXT,
    author_still_count  INTEGER NOT NULL CHECK (author_still_count >= 0),
    author_mp4_count    INTEGER NOT NULL CHECK (author_mp4_count >= 0),
    civitai_image_count INTEGER NOT NULL CHECK (civitai_image_count >= 0),
    filename_trigger    TEXT,
    prefix_anomaly      INTEGER NOT NULL CHECK (prefix_anomaly IN (0, 1))
) STRICT;

CREATE TABLE image (
    image_id            TEXT PRIMARY KEY,
    slug                TEXT NOT NULL REFERENCES card(slug),
    source_kind         TEXT NOT NULL CHECK (source_kind IN ('local_still', 'local_mp4', 'civitai_only')),
    file_name           TEXT,
    rel_path            TEXT,
    stem                TEXT,
    civitai_index       INTEGER,
    match_status        TEXT NOT NULL,
    detected_format     TEXT,
    is_disguised_png    INTEGER NOT NULL CHECK (is_disguised_png IN (0, 1)),
    is_ftyp_video       INTEGER NOT NULL CHECK (is_ftyp_video IN (0, 1)),
    width               INTEGER,
    height              INTEGER,
    civitai_width       INTEGER,
    civitai_height      INTEGER,
    aspect_ratio        REAL,
    file_size_bytes     INTEGER,
    nsfw_level          INTEGER,
    civitai_type        TEXT,
    has_embedded_meta   INTEGER NOT NULL CHECK (has_embedded_meta IN (0, 1)),
    has_parameters      INTEGER NOT NULL CHECK (has_parameters IN (0, 1)),
    has_workflow        INTEGER NOT NULL CHECK (has_workflow IN (0, 1)),
    has_prompt_graph    INTEGER NOT NULL CHECK (has_prompt_graph IN (0, 1)),
    has_so_loader       INTEGER NOT NULL CHECK (has_so_loader IN (0, 1)),
    has_exif            INTEGER NOT NULL CHECK (has_exif IN (0, 1)),
    has_xmp             INTEGER NOT NULL CHECK (has_xmp IN (0, 1)),
    laplacian_var       REAL
) STRICT;

CREATE TABLE prompt (
    prompt_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    image_id            TEXT NOT NULL REFERENCES image(image_id),
    slug                TEXT NOT NULL REFERENCES card(slug),
    prompt_source       TEXT NOT NULL CHECK (prompt_source IN (
        'civitai_slot',
        'png_parameters',
        'so_prompt_core',
        'comfy_prompt_graph',
        'exif_parameters'
    )),
    is_canonical        INTEGER NOT NULL CHECK (is_canonical IN (0, 1)),
    prompt_text         TEXT NOT NULL,
    negative_text       TEXT,
    word_count          INTEGER NOT NULL CHECK (word_count >= 0),
    char_count          INTEGER NOT NULL CHECK (char_count >= 0),
    has_hex_color       INTEGER NOT NULL CHECK (has_hex_color IN (0, 1)),
    hex_tokens_json     TEXT NOT NULL,
    has_primary_trigger INTEGER NOT NULL CHECK (has_primary_trigger IN (0, 1)),
    has_all_secondary   INTEGER NOT NULL CHECK (has_all_secondary IN (0, 1)),
    has_headroom_term   INTEGER NOT NULL CHECK (has_headroom_term IN (0, 1)),
    artifact_flags_json TEXT NOT NULL,
    UNIQUE (image_id, prompt_source)
) STRICT;

CREATE TABLE recipe (
    recipe_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    image_id            TEXT NOT NULL REFERENCES image(image_id),
    slug                TEXT NOT NULL REFERENCES card(slug),
    recipe_source       TEXT NOT NULL CHECK (recipe_source IN (
        'civitai_meta',
        'png_parameters',
        'so_loader_core',
        'comfy_prompt_graph',
        'comfy_workflow_graph'
    )),
    is_canonical        INTEGER NOT NULL CHECK (is_canonical IN (0, 1)),
    model_name          TEXT,
    model_hash          TEXT,
    weight_dtype        TEXT,
    steps               INTEGER,
    cfg_scale           REAL,
    sampler             TEXT,
    scheduler           TEXT,
    denoise             REAL,
    model_shift         REAL,
    seed                TEXT,
    vae_name            TEXT,
    clip_name           TEXT,
    size_text           TEXT,
    engine              TEXT,
    raw_json            TEXT,
    UNIQUE (image_id, recipe_source)
) STRICT;

CREATE TABLE lora_usage (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    image_id            TEXT NOT NULL REFERENCES image(image_id),
    slug                TEXT NOT NULL REFERENCES card(slug),
    usage_source        TEXT NOT NULL,
    role                TEXT NOT NULL CHECK (role IN ('main', 'secondary', 'civitai_resource', 'workflow_node', 'unknown')),
    name_or_file        TEXT,
    civitai_version_id  INTEGER,
    lora_hash           TEXT,
    strength            REAL,
    resource_type       TEXT
) STRICT;

CREATE TABLE workflow_node (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    image_id            TEXT NOT NULL REFERENCES image(image_id),
    slug                TEXT NOT NULL REFERENCES card(slug),
    graph_source        TEXT NOT NULL CHECK (graph_source IN ('workflow', 'prompt')),
    node_id             TEXT NOT NULL,
    node_type           TEXT NOT NULL,
    widgets_json        TEXT
) STRICT;

CREATE INDEX idx_image_slug ON image(slug);
CREATE INDEX idx_image_match_status ON image(match_status);
CREATE INDEX idx_prompt_slug ON prompt(slug);
CREATE INDEX idx_prompt_canonical ON prompt(is_canonical);
CREATE INDEX idx_recipe_model ON recipe(model_name);
CREATE INDEX idx_lora_role ON lora_usage(role);
CREATE INDEX idx_workflow_node_type ON workflow_node(node_type);

CREATE VIEW v_canonical_prompt AS
SELECT p.*, i.file_name, i.match_status, i.width, i.height, i.nsfw_level
FROM prompt p
JOIN image i ON i.image_id = p.image_id
WHERE p.is_canonical = 1;

CREATE VIEW v_canonical_recipe AS
SELECT r.*, i.file_name, i.match_status, i.width, i.height, i.nsfw_level
FROM recipe r
JOIN image i ON i.image_id = r.image_id
WHERE r.is_canonical = 1;

CREATE VIEW v_workflow_type_counts AS
SELECT graph_source, node_type, COUNT(*) AS node_occurrences, COUNT(DISTINCT image_id) AS graph_count
FROM workflow_node
GROUP BY graph_source, node_type
ORDER BY graph_count DESC, node_occurrences DESC;
