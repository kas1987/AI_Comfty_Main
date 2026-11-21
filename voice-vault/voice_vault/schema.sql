CREATE TABLE IF NOT EXISTS character (
  slug TEXT PRIMARY KEY,
  display_name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS register (
  register_id TEXT PRIMARY KEY,
  slug TEXT NOT NULL REFERENCES character(slug),
  label TEXT NOT NULL,
  f0_min_hz REAL NOT NULL,
  f0_max_hz REAL NOT NULL,
  lufs_min REAL,
  lufs_max REAL
);

CREATE TABLE IF NOT EXISTS clip (
  sha256 TEXT PRIMARY KEY,
  slug TEXT NOT NULL REFERENCES character(slug),
  register_id TEXT REFERENCES register(register_id),
  root_key TEXT NOT NULL,
  relative_path TEXT NOT NULL,
  transcript TEXT NOT NULL DEFAULT '',
  duration_s REAL NOT NULL,
  sample_rate INTEGER NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('candidate', 'in_register', 'drift', 'rejected')),
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS metric (
  sha256 TEXT PRIMARY KEY REFERENCES clip(sha256),
  f0_hz REAL,
  f0_std_hz REAL,
  active_rms_dbfs REAL,
  noise_floor_dbfs REAL,
  snr_db REAL,
  lufs REAL,
  spectral_centroid REAL,
  peak_dbfs REAL,
  c50 REAL,
  si_sdr REAL,
  pesq REAL,
  stoi REAL,
  speaking_rate REAL,
  hnr_db REAL,
  jitter_local REAL,
  shimmer_local_db REAL,
  f1_hz REAL,
  f2_hz REAL,
  f3_hz REAL,
  spectral_slope REAL,
  egemaps_json TEXT,
  f0_contour_json TEXT,
  extractor TEXT NOT NULL,
  extracted_at TEXT NOT NULL
);
