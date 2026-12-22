-- RLY Atlas Frozen SQLite Projection (schema v1, ADR 0024)
-- Authoritative source: tracked JSON under docs/rly/
-- Engine: SQLite 3.45+ (STRICT tables, FOREIGN KEYs, CHECK constraints, freeze triggers)
-- Determinism: NO wall-clock timestamps inside this database.

PRAGMA foreign_keys = ON;

CREATE TABLE atlas_meta (
    id                INTEGER PRIMARY KEY CHECK (id = 1),
    schema_version    TEXT    NOT NULL CHECK (schema_version = 'rly.atlas_db.v1'),
    contract_version  TEXT    NOT NULL CHECK (contract_version = 'rly.atlas_contract.v1'),
    built_from_sha256 TEXT    NOT NULL CHECK (length(built_from_sha256) = 64 AND built_from_sha256 = lower(built_from_sha256) AND built_from_sha256 NOT GLOB '*[^0-9a-f]*'),
    ddl_sha256        TEXT    NOT NULL CHECK (length(ddl_sha256) = 64 AND ddl_sha256 = lower(ddl_sha256) AND ddl_sha256 NOT GLOB '*[^0-9a-f]*'),
    profile_count     INTEGER NOT NULL CHECK (profile_count >= 0),
    lock_count        INTEGER NOT NULL CHECK (lock_count >= 0),
    ready_count       INTEGER NOT NULL CHECK (ready_count >= 0),
    blocked_count     INTEGER NOT NULL CHECK (blocked_count >= 0),
    sister_count      INTEGER NOT NULL CHECK (sister_count >= 0),
    psychometrics_count INTEGER NOT NULL CHECK (psychometrics_count >= 0),
    frozen            INTEGER NOT NULL DEFAULT 0 CHECK (frozen IN (0, 1))
) STRICT;

CREATE TABLE rly_veil_sister (
    sister_id    TEXT PRIMARY KEY CHECK (length(trim(sister_id)) > 0),
    display_name TEXT NOT NULL CHECK (length(trim(display_name)) > 0),
    role         TEXT NOT NULL CHECK (length(trim(role)) > 0),
    direction    TEXT NOT NULL CHECK (length(trim(direction)) > 0),
    traits_json  TEXT NOT NULL CHECK (json_valid(traits_json) AND json_type(traits_json) = 'array'),
    coin_json    TEXT NOT NULL CHECK (json_valid(coin_json) AND json_type(coin_json) = 'object')
) STRICT;

CREATE TABLE rly_character (
    slug                      TEXT    PRIMARY KEY CHECK (slug NOT GLOB '*[^a-z0-9_-]*' AND length(slug) > 0),
    name                      TEXT    NOT NULL CHECK (length(trim(name)) > 0),
    trigger                   TEXT    NOT NULL CHECK (length(trim(trigger)) > 0),
    canon_status              TEXT    NOT NULL CHECK (canon_status IN ('extracted', 'authored')),
    review_status             TEXT    NOT NULL CHECK (review_status IN ('unreviewed', 'reviewed')),
    personality               TEXT,
    personality_primary       TEXT,
    personality_tertiary      TEXT,
    vibe                      TEXT,
    archetype                 TEXT,
    sister_id                 TEXT    REFERENCES rly_veil_sister(sister_id),
    veil_bond_status          TEXT    NOT NULL CHECK (veil_bond_status IN ('unassigned', 'assigned')),
    age_years                 INTEGER CHECK (age_years IS NULL OR age_years >= 18),
    age_bracket               TEXT,
    birthday                  TEXT    CHECK (birthday IS NULL OR birthday GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    sign                      TEXT,
    birthplace                TEXT,
    current_residence         TEXT,
    lives_with_family         TEXT    CHECK (lives_with_family IS NULL OR lives_with_family IN ('with', 'near', 'away')),
    sexuality                 TEXT,
    social_style              TEXT    CHECK (social_style IS NULL OR social_style IN ('introvert', 'ambivert', 'extrovert')),
    extraversion              INTEGER CHECK (extraversion IS NULL OR (extraversion BETWEEN 0 AND 100)),
    circle_size               INTEGER CHECK (circle_size IS NULL OR (circle_size BETWEEN 0 AND 15)),
    desire_status             TEXT    NOT NULL CHECK (desire_status IN ('unset', 'withheld', 'authored')),
    desire_experience         TEXT    CHECK (desire_experience IS NULL OR desire_experience IN ('virgin', 'inexperienced', 'experienced', 'very_experienced')),
    desire_kinks_count        INTEGER NOT NULL DEFAULT 0 CHECK (desire_kinks_count >= 0),
    desire_dominance          INTEGER CHECK (desire_dominance IS NULL OR (desire_dominance BETWEEN 0 AND 100)),
    desire_novelty            INTEGER CHECK (desire_novelty IS NULL OR (desire_novelty BETWEEN 0 AND 100)),
    desire_romance            INTEGER CHECK (desire_romance IS NULL OR (desire_romance BETWEEN 0 AND 100)),
    desire_exhibition         INTEGER CHECK (desire_exhibition IS NULL OR (desire_exhibition BETWEEN 0 AND 100)),
    desire_intensity          INTEGER CHECK (desire_intensity IS NULL OR (desire_intensity BETWEEN 0 AND 100)),
    lifestyle_class           TEXT    CHECK (lifestyle_class IS NULL OR lifestyle_class IN ('working', 'lower_middle', 'middle', 'upper_middle', 'wealthy', 'elite')),
    education_status          TEXT    CHECK (education_status IS NULL OR education_status IN ('none', 'some', 'current', 'completed', 'dropout')),
    mbti_type                 TEXT    CHECK (mbti_type IS NULL OR mbti_type IN ('ISTJ','ISFJ','INFJ','INTJ','ISTP','ISFP','INFP','INTP','ESTP','ESFP','ENFP','ENTP','ESTJ','ESFJ','ENFJ','ENTJ')),
    appearance_clause         TEXT,
    body_clause               TEXT,
    author_body_type          TEXT,
    author_bust_size_class    TEXT,
    author_bust_shape_hang    TEXT,
    author_breast_status      TEXT,
    veil_target_status        TEXT    NOT NULL CHECK (veil_target_status IN ('unset', 'intended', 'locked')),
    veil_target_bust_size     TEXT,
    veil_target_bust_hang     TEXT,
    veil_target_breast_status TEXT,
    repeatable_status         TEXT    NOT NULL CHECK (repeatable_status IN ('unlocked', 'locked')),
    repeatable_bust_size      TEXT,
    profile_json              TEXT    NOT NULL CHECK (json_valid(profile_json) AND json_type(profile_json) = 'object'),
    lived_json                TEXT    NOT NULL CHECK (json_valid(lived_json) AND json_type(lived_json) = 'object'),
    canon_json                TEXT    CHECK (canon_json IS NULL OR (json_valid(canon_json) AND json_type(canon_json) = 'object')),
    -- Cross-field contract constraints (ADR 0011, 0013, 0014, 0017, 0020)
    CHECK ((birthday IS NULL AND sign IS NULL) OR (birthday IS NOT NULL AND sign IS NOT NULL)),
    CHECK ((veil_bond_status = 'unassigned' AND sister_id IS NULL) OR (veil_bond_status = 'assigned' AND sister_id IS NOT NULL)),
    CHECK (canon_status <> 'authored' OR age_years IS NOT NULL),
    CHECK (age_years IS NULL OR age_years >= 21 OR (
        desire_status = 'withheld'
        AND desire_experience IS NULL
        AND desire_kinks_count = 0
        AND desire_dominance IS NULL
        AND desire_novelty IS NULL
        AND desire_romance IS NULL
        AND desire_exhibition IS NULL
        AND desire_intensity IS NULL
    )),
    CHECK (desire_experience <> 'virgin' OR desire_kinks_count = 0),
    CHECK (social_style <> 'introvert' OR mbti_type IS NULL OR substr(mbti_type, 1, 1) = 'I'),
    CHECK (social_style <> 'extrovert' OR mbti_type IS NULL OR substr(mbti_type, 1, 1) = 'E'),
    CHECK (canon_status <> 'authored' OR (personality_primary IS NOT NULL AND personality_tertiary IS NOT NULL AND personality_primary <> personality_tertiary))
) STRICT;

CREATE TABLE rly_roster_status (
    slug          TEXT PRIMARY KEY REFERENCES rly_character(slug),
    status        TEXT NOT NULL CHECK (status IN ('ready', 'blocked')),
    folder        TEXT,
    blockers_json TEXT NOT NULL CHECK (json_valid(blockers_json) AND json_type(blockers_json) = 'array')
) STRICT;

CREATE TABLE rly_identity_lock (
    slug              TEXT    PRIMARY KEY REFERENCES rly_character(slug),
    name              TEXT    NOT NULL CHECK (length(trim(name)) > 0),
    trigger           TEXT    NOT NULL CHECK (length(trim(trigger)) > 0),
    series            TEXT    NOT NULL CHECK (length(trim(series)) > 0),
    lora_relpath      TEXT    NOT NULL CHECK (length(trim(lora_relpath)) > 0 AND lora_relpath = trim(lora_relpath) AND instr(lora_relpath, '/') = 0 AND instr(lora_relpath, '\\') = 0 AND instr(lora_relpath, '\') > 0),
    lora_sha256       TEXT    NOT NULL CHECK (length(lora_sha256) = 64 AND lora_sha256 = lower(lora_sha256) AND lora_sha256 NOT GLOB '*[^0-9a-f]*'),
    hair_color        TEXT    NOT NULL CHECK (length(trim(hair_color)) > 0),
    hair_length       TEXT    NOT NULL CHECK (length(trim(hair_length)) > 0),
    eye_color         TEXT    NOT NULL CHECK (length(trim(eye_color)) > 0),
    skin_tone         TEXT    NOT NULL CHECK (length(trim(skin_tone)) > 0),
    face_shape        TEXT    NOT NULL CHECK (length(trim(face_shape)) > 0),
    body_type         TEXT    NOT NULL CHECK (length(trim(body_type)) > 0),
    bust_size_class   TEXT    NOT NULL CHECK (length(trim(bust_size_class)) > 0),
    bust_shape_hang   TEXT    NOT NULL CHECK (length(trim(bust_shape_hang)) > 0),
    breast_status     TEXT    NOT NULL CHECK (length(trim(breast_status)) > 0),
    recipe_host       TEXT    CHECK (recipe_host IS NULL),
    lora_strength     REAL    CHECK (lora_strength IS NULL),
    clip_strength     REAL    CHECK (clip_strength IS NULL),
    sampler           TEXT    NOT NULL CHECK (length(trim(sampler)) > 0),
    scheduler         TEXT    NOT NULL CHECK (length(trim(scheduler)) > 0),
    steps             INTEGER NOT NULL CHECK (steps >= 1),
    cfg               REAL    NOT NULL,
    width             INTEGER NOT NULL CHECK (width >= 64),
    height            INTEGER NOT NULL CHECK (height >= 64),
    seed              INTEGER NOT NULL,
    review_status     TEXT    NOT NULL CHECK (review_status IN ('unreviewed', 'reviewed')),
    lock_json         TEXT    NOT NULL CHECK (json_valid(lock_json) AND json_type(lock_json) = 'object')
) STRICT;

CREATE TABLE rly_lock_frame (
    slug       TEXT    NOT NULL REFERENCES rly_identity_lock(slug),
    frame_name TEXT    NOT NULL CHECK (length(trim(frame_name)) > 0 AND instr(frame_name, '/') = 0 AND instr(frame_name, '\') = 0 AND instr(frame_name, '..') = 0),
    is_trusted INTEGER NOT NULL CHECK (is_trusted IN (0, 1)),
    PRIMARY KEY (slug, frame_name)
) STRICT;

CREATE TABLE rly_lock_conflict (
    slug        TEXT    NOT NULL REFERENCES rly_identity_lock(slug),
    idx         INTEGER NOT NULL CHECK (idx >= 0),
    source      TEXT    NOT NULL CHECK (length(trim(source)) > 0),
    field       TEXT    NOT NULL CHECK (length(trim(field)) > 0),
    lock_value  TEXT    NOT NULL,
    other_value TEXT    NOT NULL,
    PRIMARY KEY (slug, idx)
) STRICT;

CREATE TABLE rly_social_edge (
    src_slug TEXT NOT NULL REFERENCES rly_character(slug),
    dst_slug TEXT NOT NULL REFERENCES rly_character(slug),
    kind     TEXT NOT NULL CHECK (kind IN ('friend', 'acquaintance', 'ex')),
    PRIMARY KEY (src_slug, dst_slug, kind),
    CHECK (src_slug <> dst_slug)
) STRICT;

CREATE TABLE rly_voice (
    slug             TEXT PRIMARY KEY REFERENCES rly_character(slug),
    accent           TEXT NOT NULL CHECK (length(trim(accent)) > 0 AND lower(accent) <> 'local'),
    dialect          TEXT NOT NULL CHECK (length(trim(dialect)) > 0),
    tts_language     TEXT NOT NULL CHECK (tts_language IN ('ar','cs','de','en','es','fr','hi','hu','it','ja','ko','nl','pl','pt','ru','tr','zh-cn')),
    moss_language    TEXT NOT NULL CHECK (length(trim(moss_language)) > 0),
    sample           TEXT NOT NULL CHECK (length(trim(sample)) > 0),
    sample_language  TEXT NOT NULL CHECK (sample_language = tts_language),
    visual_alignment TEXT NOT NULL CHECK (visual_alignment IN ('aligned', 'lived_elsewhere', 'look_differs')),
    visual_note      TEXT NOT NULL CHECK (length(trim(visual_note)) > 0),
    clone_note       TEXT NOT NULL CHECK (length(trim(clone_note)) > 0),
    languages_json   TEXT NOT NULL CHECK (json_valid(languages_json) AND json_type(languages_json) = 'array')
) STRICT;

CREATE TABLE rly_build_set (
    slug TEXT PRIMARY KEY REFERENCES rly_identity_lock(slug),
    why  TEXT NOT NULL CHECK (length(trim(why)) > 0)
) STRICT;

CREATE TABLE rly_psychometrics (
    slug               TEXT    PRIMARY KEY REFERENCES rly_character(slug),
    profile_sha256     TEXT    NOT NULL CHECK (length(profile_sha256) = 64 AND profile_sha256 = lower(profile_sha256) AND profile_sha256 NOT GLOB '*[^0-9a-f]*'),
    formula_version    TEXT    NOT NULL CHECK (length(trim(formula_version)) > 0),
    openness           INTEGER NOT NULL CHECK (openness BETWEEN 0 AND 100),
    conscientiousness  INTEGER NOT NULL CHECK (conscientiousness BETWEEN 0 AND 100),
    extraversion       INTEGER NOT NULL CHECK (extraversion BETWEEN 0 AND 100),
    agreeableness      INTEGER NOT NULL CHECK (agreeableness BETWEEN 0 AND 100),
    neuroticism        INTEGER NOT NULL CHECK (neuroticism BETWEEN 0 AND 100),
    mbti_ei            INTEGER NOT NULL CHECK (mbti_ei BETWEEN 0 AND 100),
    mbti_sn            INTEGER NOT NULL CHECK (mbti_sn BETWEEN 0 AND 100),
    mbti_tf            INTEGER NOT NULL CHECK (mbti_tf BETWEEN 0 AND 100),
    mbti_jp            INTEGER NOT NULL CHECK (mbti_jp BETWEEN 0 AND 100),
    circle_size        INTEGER NOT NULL CHECK (circle_size >= 0),
    friend_count       INTEGER NOT NULL CHECK (friend_count >= 0),
    acquaintance_count INTEGER NOT NULL CHECK (acquaintance_count >= 0),
    ex_count           INTEGER NOT NULL CHECK (ex_count >= 0),
    desire_status      TEXT    NOT NULL CHECK (desire_status IN ('unset', 'withheld', 'authored')),
    row_json           TEXT    NOT NULL CHECK (json_valid(row_json) AND json_type(row_json) = 'object'),
    CHECK (circle_size = friend_count + acquaintance_count)
) STRICT;

-- Indexes for common read patterns
CREATE INDEX idx_rly_character_sister ON rly_character(sister_id);
CREATE INDEX idx_rly_character_desire_status ON rly_character(desire_status);
CREATE INDEX idx_rly_social_edge_dst ON rly_social_edge(dst_slug, kind);
CREATE INDEX idx_rly_voice_tts_lang ON rly_voice(tts_language);
CREATE INDEX idx_rly_lock_frame_trusted ON rly_lock_frame(slug, is_trusted);

-- Read-only consumer views
CREATE VIEW v_lock_ready AS
SELECT
    l.slug,
    l.name,
    l.trigger,
    l.series,
    l.lora_relpath,
    l.lora_sha256,
    l.hair_color,
    l.hair_length,
    l.eye_color,
    l.skin_tone,
    l.face_shape,
    l.body_type,
    l.bust_size_class,
    l.bust_shape_hang,
    l.breast_status,
    l.review_status,
    c.sister_id,
    c.canon_status,
    v.tts_language,
    v.accent,
    (SELECT COUNT(*) FROM rly_lock_frame f WHERE f.slug = l.slug AND f.is_trusted = 1) AS trusted_frame_count,
    (SELECT COUNT(*) FROM rly_lock_frame f WHERE f.slug = l.slug) AS author_frame_count,
    (SELECT COUNT(*) FROM rly_lock_conflict k WHERE k.slug = l.slug) AS conflict_count
FROM rly_identity_lock l
JOIN rly_character c ON c.slug = l.slug
JOIN rly_voice v ON v.slug = l.slug
ORDER BY l.slug;

CREATE VIEW v_prompt_defaults AS
SELECT
    c.slug,
    c.name,
    c.trigger,
    c.appearance_clause,
    c.body_clause,
    c.author_body_type,
    c.author_bust_size_class,
    c.author_bust_shape_hang,
    c.author_breast_status,
    c.veil_target_status,
    c.veil_target_bust_size,
    c.veil_target_bust_hang,
    c.repeatable_status,
    c.repeatable_bust_size,
    l.recipe_host,
    l.lora_strength,
    l.clip_strength,
    l.sampler,
    l.scheduler,
    l.steps,
    l.cfg,
    l.width,
    l.height,
    l.seed
FROM rly_character c
LEFT JOIN rly_identity_lock l ON l.slug = c.slug
ORDER BY c.slug;

CREATE VIEW v_voice_tts AS
SELECT
    c.slug,
    c.name,
    c.trigger,
    v.accent,
    v.dialect,
    v.tts_language,
    v.moss_language,
    v.sample,
    v.sample_language,
    v.visual_alignment,
    v.visual_note,
    v.clone_note,
    v.languages_json
FROM rly_voice v
JOIN rly_character c ON c.slug = v.slug
ORDER BY c.slug;

CREATE VIEW v_social_mutual AS
SELECT
    e.src_slug,
    e.dst_slug,
    e.kind,
    r.kind AS reciprocal_kind
FROM rly_social_edge e
LEFT JOIN rly_social_edge r
    ON r.src_slug = e.dst_slug
   AND r.dst_slug = e.src_slug
   AND (
       (e.kind = 'ex' AND r.kind = 'ex')
       OR (e.kind IN ('friend', 'acquaintance') AND r.kind IN ('friend', 'acquaintance'))
   )
ORDER BY e.src_slug, e.kind, e.dst_slug;

CREATE VIEW v_identity_conflicts AS
SELECT
    k.slug,
    c.name,
    k.idx,
    k.field,
    k.lock_value,
    k.other_value,
    k.source,
    l.review_status
FROM rly_lock_conflict k
JOIN rly_identity_lock l ON l.slug = k.slug
JOIN rly_character c ON c.slug = k.slug
ORDER BY k.slug, k.idx;

CREATE VIEW v_psychometrics_macro AS
SELECT
    'roster' AS group_kind,
    'all' AS group_name,
    COUNT(*) AS n,
    ROUND(AVG(p.openness), 2) AS openness_mean,
    ROUND(AVG(p.conscientiousness), 2) AS conscientiousness_mean,
    ROUND(AVG(p.extraversion), 2) AS extraversion_mean,
    ROUND(AVG(p.agreeableness), 2) AS agreeableness_mean,
    ROUND(AVG(p.neuroticism), 2) AS neuroticism_mean
FROM rly_psychometrics p
JOIN rly_character c ON c.slug = p.slug
UNION ALL
SELECT
    'sister' AS group_kind,
    COALESCE(c.sister_id, 'unset') AS group_name,
    COUNT(*) AS n,
    ROUND(AVG(p.openness), 2) AS openness_mean,
    ROUND(AVG(p.conscientiousness), 2) AS conscientiousness_mean,
    ROUND(AVG(p.extraversion), 2) AS extraversion_mean,
    ROUND(AVG(p.agreeableness), 2) AS agreeableness_mean,
    ROUND(AVG(p.neuroticism), 2) AS neuroticism_mean
FROM rly_psychometrics p
JOIN rly_character c ON c.slug = p.slug
GROUP BY COALESCE(c.sister_id, 'unset')
UNION ALL
SELECT
    'social_style' AS group_kind,
    COALESCE(c.social_style, 'unset') AS group_name,
    COUNT(*) AS n,
    ROUND(AVG(p.openness), 2) AS openness_mean,
    ROUND(AVG(p.conscientiousness), 2) AS conscientiousness_mean,
    ROUND(AVG(p.extraversion), 2) AS extraversion_mean,
    ROUND(AVG(p.agreeableness), 2) AS agreeableness_mean,
    ROUND(AVG(p.neuroticism), 2) AS neuroticism_mean
FROM rly_psychometrics p
JOIN rly_character c ON c.slug = p.slug
GROUP BY COALESCE(c.social_style, 'unset')
UNION ALL
SELECT
    'age_band' AS group_kind,
    CASE WHEN c.age_years IS NOT NULL AND c.age_years < 21 THEN 'under_21' ELSE 'adult' END AS group_name,
    COUNT(*) AS n,
    ROUND(AVG(p.openness), 2) AS openness_mean,
    ROUND(AVG(p.conscientiousness), 2) AS conscientiousness_mean,
    ROUND(AVG(p.extraversion), 2) AS extraversion_mean,
    ROUND(AVG(p.agreeableness), 2) AS agreeableness_mean,
    ROUND(AVG(p.neuroticism), 2) AS neuroticism_mean
FROM rly_psychometrics p
JOIN rly_character c ON c.slug = p.slug
GROUP BY CASE WHEN c.age_years IS NOT NULL AND c.age_years < 21 THEN 'under_21' ELSE 'adult' END;

-- Freeze triggers: block every write once atlas_meta.frozen = 1
CREATE TRIGGER trg_atlas_meta_freeze_ins BEFORE INSERT ON atlas_meta WHEN (SELECT frozen FROM atlas_meta WHERE id = 1) = 1 BEGIN SELECT RAISE(ABORT, 'rly_atlas is frozen; rebuild from docs/rly/'); END;
CREATE TRIGGER trg_atlas_meta_freeze_upd BEFORE UPDATE ON atlas_meta WHEN (SELECT frozen FROM atlas_meta WHERE id = 1) = 1 BEGIN SELECT RAISE(ABORT, 'rly_atlas is frozen; rebuild from docs/rly/'); END;
CREATE TRIGGER trg_atlas_meta_freeze_del BEFORE DELETE ON atlas_meta WHEN (SELECT frozen FROM atlas_meta WHERE id = 1) = 1 BEGIN SELECT RAISE(ABORT, 'rly_atlas is frozen; rebuild from docs/rly/'); END;

CREATE TRIGGER trg_rly_veil_sister_freeze_ins BEFORE INSERT ON rly_veil_sister WHEN (SELECT frozen FROM atlas_meta WHERE id = 1) = 1 BEGIN SELECT RAISE(ABORT, 'rly_atlas is frozen; rebuild from docs/rly/'); END;
CREATE TRIGGER trg_rly_veil_sister_freeze_upd BEFORE UPDATE ON rly_veil_sister WHEN (SELECT frozen FROM atlas_meta WHERE id = 1) = 1 BEGIN SELECT RAISE(ABORT, 'rly_atlas is frozen; rebuild from docs/rly/'); END;
CREATE TRIGGER trg_rly_veil_sister_freeze_del BEFORE DELETE ON rly_veil_sister WHEN (SELECT frozen FROM atlas_meta WHERE id = 1) = 1 BEGIN SELECT RAISE(ABORT, 'rly_atlas is frozen; rebuild from docs/rly/'); END;

CREATE TRIGGER trg_rly_character_freeze_ins BEFORE INSERT ON rly_character WHEN (SELECT frozen FROM atlas_meta WHERE id = 1) = 1 BEGIN SELECT RAISE(ABORT, 'rly_atlas is frozen; rebuild from docs/rly/'); END;
CREATE TRIGGER trg_rly_character_freeze_upd BEFORE UPDATE ON rly_character WHEN (SELECT frozen FROM atlas_meta WHERE id = 1) = 1 BEGIN SELECT RAISE(ABORT, 'rly_atlas is frozen; rebuild from docs/rly/'); END;
CREATE TRIGGER trg_rly_character_freeze_del BEFORE DELETE ON rly_character WHEN (SELECT frozen FROM atlas_meta WHERE id = 1) = 1 BEGIN SELECT RAISE(ABORT, 'rly_atlas is frozen; rebuild from docs/rly/'); END;

CREATE TRIGGER trg_rly_roster_status_freeze_ins BEFORE INSERT ON rly_roster_status WHEN (SELECT frozen FROM atlas_meta WHERE id = 1) = 1 BEGIN SELECT RAISE(ABORT, 'rly_atlas is frozen; rebuild from docs/rly/'); END;
CREATE TRIGGER trg_rly_roster_status_freeze_upd BEFORE UPDATE ON rly_roster_status WHEN (SELECT frozen FROM atlas_meta WHERE id = 1) = 1 BEGIN SELECT RAISE(ABORT, 'rly_atlas is frozen; rebuild from docs/rly/'); END;
CREATE TRIGGER trg_rly_roster_status_freeze_del BEFORE DELETE ON rly_roster_status WHEN (SELECT frozen FROM atlas_meta WHERE id = 1) = 1 BEGIN SELECT RAISE(ABORT, 'rly_atlas is frozen; rebuild from docs/rly/'); END;

CREATE TRIGGER trg_rly_identity_lock_freeze_ins BEFORE INSERT ON rly_identity_lock WHEN (SELECT frozen FROM atlas_meta WHERE id = 1) = 1 BEGIN SELECT RAISE(ABORT, 'rly_atlas is frozen; rebuild from docs/rly/'); END;
CREATE TRIGGER trg_rly_identity_lock_freeze_upd BEFORE UPDATE ON rly_identity_lock WHEN (SELECT frozen FROM atlas_meta WHERE id = 1) = 1 BEGIN SELECT RAISE(ABORT, 'rly_atlas is frozen; rebuild from docs/rly/'); END;
CREATE TRIGGER trg_rly_identity_lock_freeze_del BEFORE DELETE ON rly_identity_lock WHEN (SELECT frozen FROM atlas_meta WHERE id = 1) = 1 BEGIN SELECT RAISE(ABORT, 'rly_atlas is frozen; rebuild from docs/rly/'); END;

CREATE TRIGGER trg_rly_lock_frame_freeze_ins BEFORE INSERT ON rly_lock_frame WHEN (SELECT frozen FROM atlas_meta WHERE id = 1) = 1 BEGIN SELECT RAISE(ABORT, 'rly_atlas is frozen; rebuild from docs/rly/'); END;
CREATE TRIGGER trg_rly_lock_frame_freeze_upd BEFORE UPDATE ON rly_lock_frame WHEN (SELECT frozen FROM atlas_meta WHERE id = 1) = 1 BEGIN SELECT RAISE(ABORT, 'rly_atlas is frozen; rebuild from docs/rly/'); END;
CREATE TRIGGER trg_rly_lock_frame_freeze_del BEFORE DELETE ON rly_lock_frame WHEN (SELECT frozen FROM atlas_meta WHERE id = 1) = 1 BEGIN SELECT RAISE(ABORT, 'rly_atlas is frozen; rebuild from docs/rly/'); END;

CREATE TRIGGER trg_rly_lock_conflict_freeze_ins BEFORE INSERT ON rly_lock_conflict WHEN (SELECT frozen FROM atlas_meta WHERE id = 1) = 1 BEGIN SELECT RAISE(ABORT, 'rly_atlas is frozen; rebuild from docs/rly/'); END;
CREATE TRIGGER trg_rly_lock_conflict_freeze_upd BEFORE UPDATE ON rly_lock_conflict WHEN (SELECT frozen FROM atlas_meta WHERE id = 1) = 1 BEGIN SELECT RAISE(ABORT, 'rly_atlas is frozen; rebuild from docs/rly/'); END;
CREATE TRIGGER trg_rly_lock_conflict_freeze_del BEFORE DELETE ON rly_lock_conflict WHEN (SELECT frozen FROM atlas_meta WHERE id = 1) = 1 BEGIN SELECT RAISE(ABORT, 'rly_atlas is frozen; rebuild from docs/rly/'); END;

CREATE TRIGGER trg_rly_social_edge_freeze_ins BEFORE INSERT ON rly_social_edge WHEN (SELECT frozen FROM atlas_meta WHERE id = 1) = 1 BEGIN SELECT RAISE(ABORT, 'rly_atlas is frozen; rebuild from docs/rly/'); END;
CREATE TRIGGER trg_rly_social_edge_freeze_upd BEFORE UPDATE ON rly_social_edge WHEN (SELECT frozen FROM atlas_meta WHERE id = 1) = 1 BEGIN SELECT RAISE(ABORT, 'rly_atlas is frozen; rebuild from docs/rly/'); END;
CREATE TRIGGER trg_rly_social_edge_freeze_del BEFORE DELETE ON rly_social_edge WHEN (SELECT frozen FROM atlas_meta WHERE id = 1) = 1 BEGIN SELECT RAISE(ABORT, 'rly_atlas is frozen; rebuild from docs/rly/'); END;

CREATE TRIGGER trg_rly_voice_freeze_ins BEFORE INSERT ON rly_voice WHEN (SELECT frozen FROM atlas_meta WHERE id = 1) = 1 BEGIN SELECT RAISE(ABORT, 'rly_atlas is frozen; rebuild from docs/rly/'); END;
CREATE TRIGGER trg_rly_voice_freeze_upd BEFORE UPDATE ON rly_voice WHEN (SELECT frozen FROM atlas_meta WHERE id = 1) = 1 BEGIN SELECT RAISE(ABORT, 'rly_atlas is frozen; rebuild from docs/rly/'); END;
CREATE TRIGGER trg_rly_voice_freeze_del BEFORE DELETE ON rly_voice WHEN (SELECT frozen FROM atlas_meta WHERE id = 1) = 1 BEGIN SELECT RAISE(ABORT, 'rly_atlas is frozen; rebuild from docs/rly/'); END;

CREATE TRIGGER trg_rly_build_set_freeze_ins BEFORE INSERT ON rly_build_set WHEN (SELECT frozen FROM atlas_meta WHERE id = 1) = 1 BEGIN SELECT RAISE(ABORT, 'rly_atlas is frozen; rebuild from docs/rly/'); END;
CREATE TRIGGER trg_rly_build_set_freeze_upd BEFORE UPDATE ON rly_build_set WHEN (SELECT frozen FROM atlas_meta WHERE id = 1) = 1 BEGIN SELECT RAISE(ABORT, 'rly_atlas is frozen; rebuild from docs/rly/'); END;
CREATE TRIGGER trg_rly_build_set_freeze_del BEFORE DELETE ON rly_build_set WHEN (SELECT frozen FROM atlas_meta WHERE id = 1) = 1 BEGIN SELECT RAISE(ABORT, 'rly_atlas is frozen; rebuild from docs/rly/'); END;

CREATE TRIGGER trg_rly_psychometrics_freeze_ins BEFORE INSERT ON rly_psychometrics WHEN (SELECT frozen FROM atlas_meta WHERE id = 1) = 1 BEGIN SELECT RAISE(ABORT, 'rly_atlas is frozen; rebuild from docs/rly/'); END;
CREATE TRIGGER trg_rly_psychometrics_freeze_upd BEFORE UPDATE ON rly_psychometrics WHEN (SELECT frozen FROM atlas_meta WHERE id = 1) = 1 BEGIN SELECT RAISE(ABORT, 'rly_atlas is frozen; rebuild from docs/rly/'); END;
CREATE TRIGGER trg_rly_psychometrics_freeze_del BEFORE DELETE ON rly_psychometrics WHEN (SELECT frozen FROM atlas_meta WHERE id = 1) = 1 BEGIN SELECT RAISE(ABORT, 'rly_atlas is frozen; rebuild from docs/rly/'); END;
