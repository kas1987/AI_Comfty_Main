"""Canonical local dataset root for training workflows."""
from __future__ import annotations

from pathlib import Path

PIPELINE_ROOT = Path(__file__).resolve().parents[1]
WORKSPACE_ROOT = PIPELINE_ROOT.parent
LAB_ROOT = Path(WORKSPACE_ROOT.anchor) / ".000_AI_LoRA_Lab"
TRAINING_ROOT = LAB_ROOT / "data" / "training"
DB_DIR = PIPELINE_ROOT.parent / ".80_DBs" / "pipeline"  # canonical pipeline DB home (aligned with db_paths.py, 2026-10-13)
SCENE_TAXONOMY_DB = DB_DIR / "scene_taxonomy.db"   # consolidated 2026-10-13 from agents/results
REFERENCE_FRAMES_DB = DB_DIR / "reference_frames.db"  # consolidated 2026-10-13 from agents/results

