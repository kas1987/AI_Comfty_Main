PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS cui_execution_run (
    run_id TEXT PRIMARY KEY NOT NULL,
    executed_at TEXT NOT NULL,
    cohort_slug TEXT NOT NULL,
    checkpoint_name TEXT NOT NULL,
    checkpoint_sha256 TEXT,
    lora_stack_json TEXT NOT NULL DEFAULT '[]' CHECK (json_valid(lora_stack_json)),
    sampler_name TEXT NOT NULL,
    scheduler TEXT NOT NULL,
    steps INTEGER NOT NULL CHECK (steps > 0),
    cfg_scale REAL NOT NULL,
    width INTEGER NOT NULL,
    height INTEGER NOT NULL,
    workflow_hash TEXT,
    notes TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS cui_generated_still (
    still_id TEXT PRIMARY KEY NOT NULL,
    run_id TEXT NOT NULL REFERENCES cui_execution_run(run_id) ON DELETE CASCADE,
    relative_path TEXT NOT NULL UNIQUE,
    filename TEXT NOT NULL,
    comfy_save_idx INTEGER NOT NULL,
    sampler_seed INTEGER,
    pose TEXT NOT NULL,
    camera TEXT NOT NULL,
    framing TEXT NOT NULL,
    cell_key TEXT NOT NULL,
    resolved_view TEXT NOT NULL CHECK (resolved_view IN ('one_breast', 'two_breast', 'abstained')),
    nipples_found INTEGER NOT NULL DEFAULT 0,
    skin_box_json TEXT NOT NULL CHECK (json_valid(skin_box_json)),
    review_status TEXT NOT NULL DEFAULT 'needs_review'
        CHECK (review_status IN ('committed', 'needs_review', 'rejected_blur', 'abstained'))
);

CREATE TABLE IF NOT EXISTS medical_anthropometric_prior (
    prior_id TEXT PRIMARY KEY NOT NULL,
    source_citation TEXT NOT NULL,
    pose TEXT NOT NULL,
    camera TEXT NOT NULL,
    frame_tier TEXT NOT NULL,
    tissue_type TEXT NOT NULL CHECK (tissue_type IN ('natural', 'augmented')),
    metric_name TEXT NOT NULL,
    clinical_mean REAL NOT NULL,
    clinical_sd REAL NOT NULL,
    physiological_min REAL NOT NULL,
    physiological_max REAL NOT NULL,
    UNIQUE(pose, camera, frame_tier, tissue_type, metric_name)
);

CREATE TABLE IF NOT EXISTS still_calibration_metric (
    still_id TEXT NOT NULL REFERENCES cui_generated_still(still_id) ON DELETE CASCADE,
    metric_name TEXT NOT NULL,
    metric_value REAL,
    confidence TEXT NOT NULL CHECK (confidence IN ('high', 'medium', 'low', 'abstained')),
    reliable INTEGER NOT NULL CHECK (reliable IN (0, 1)),
    extractor_source TEXT NOT NULL,
    abstain_reason TEXT NOT NULL DEFAULT '',
    clinical_z_score REAL,
    PRIMARY KEY (still_id, metric_name),
    CHECK (
        (confidence = 'abstained' AND metric_value IS NULL AND reliable = 0)
        OR confidence != 'abstained'
    )
);

CREATE TABLE IF NOT EXISTS cell_correlation_matrix (
    corr_id TEXT PRIMARY KEY NOT NULL,
    computed_at TEXT NOT NULL,
    checkpoint_name TEXT NOT NULL,
    cell_key TEXT NOT NULL,
    var_x TEXT NOT NULL,
    var_y TEXT NOT NULL,
    n_reliable_pairs INTEGER NOT NULL,
    pearson_r REAL,
    spearman_rho REAL,
    regression_slope REAL,
    p_value REAL,
    realism_alignment_verdict TEXT NOT NULL
        CHECK (realism_alignment_verdict IN (
            'insufficient_n',
            'sample_association',
            'weak_sample_association'
        ))
);

CREATE TABLE IF NOT EXISTS still_vlm_audit (
    still_id TEXT PRIMARY KEY NOT NULL REFERENCES cui_generated_still(still_id) ON DELETE CASCADE,
    audited_at TEXT NOT NULL,
    model_name TEXT NOT NULL,
    audit_json TEXT NOT NULL CHECK (json_valid(audit_json))
);
