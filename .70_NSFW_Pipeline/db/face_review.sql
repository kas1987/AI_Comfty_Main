-- Review copy of a profile face card. FACE_TAXONOMY.json stays the source.
-- face_check is filled later by a face-lock re-read. It does not overwrite the JSON.

CREATE TABLE IF NOT EXISTS face_card (
    slug TEXT PRIMARY KEY,
    analyzed_at TEXT,
    images_analyzed INTEGER,
    images_attempted INTEGER,
    face_shape TEXT,
    face_shape_confidence REAL,
    jaw TEXT,
    cheekbones TEXT,
    nose TEXT,
    lips TEXT,
    eye_shape TEXT,
    eye_spacing TEXT,
    brows TEXT,
    third_upper REAL,
    third_middle REAL,
    third_lower REAL,
    narrative TEXT,
    review_status TEXT,
    source_path TEXT,
    projected_at TEXT
);

CREATE TABLE IF NOT EXISTS face_check (
    id INTEGER PRIMARY KEY,
    slug TEXT NOT NULL,
    image_path TEXT NOT NULL,
    source_kind TEXT,
    passed_screen INTEGER,
    geometry_json TEXT,
    label_json TEXT,
    agrees TEXT,
    note TEXT,
    checked_at TEXT
);
