"""Canonical portfolio paths for D:\\.000_AI pipeline scripts.

Import from here instead of inventing paths. ``comfyui_harness.paths`` re-exports
the filesystem constants below for in-package callers.
"""
from __future__ import annotations

from pathlib import Path

PIPELINE_ROOT = Path(__file__).resolve().parents[1]
HUB_ROOT = PIPELINE_ROOT.parent
HUB_DBS = HUB_ROOT / ".80_DBs"
DB_DIR = HUB_DBS / "pipeline"

# Generated files live under the Studio media root.
# Images match Start_ComfyUI_Art.bat. Audio matches Start_ComfyUI_Audio.bat.
# Studio :8190 matches Start_ComfyUI_Studio.bat.
MEDIA_ROOT = Path(r"D:\.000_AI_Studio_Lib") / "media"
MATRIX_SEEDS_OUT = MEDIA_ROOT / ".01_StudioShoot"
COMFY_LIVE_OUT = MATRIX_SEEDS_OUT
COMFY_AUDIO_OUT = MEDIA_ROOT / ".02_Audio"
COMFY_STUDIO_OUT = MEDIA_ROOT / ".02_StudioOutbox"
LEGACY_MATRIX_OUT = HUB_ROOT / ".20_Matrix_Seeds" / "_OUT"

# Historical generations — read-only (pipeline migration into Studio Lib).
ARCHIVE_OUT = (
    Path(r"D:\.000_AI_Studio_Lib")
    / "media"
    / "archive"
    / "pipeline_migration_2026-10-13"
    / ".01_OUT"
)
REGISTRY_PATH = ARCHIVE_OUT / "00_ComfyUI_Master_Registry.json"
# Optional local snapshot under pipeline tree (may be absent after migration).
PIPELINE_ARCHIVE_OUT = PIPELINE_ROOT / "archive" / ".01_OUT"

# Mastery evidence home (top-level surface since 2026-10-13; junctioned from .70_NSFW_Pipeline/manual_analysis)
MANUAL_ANALYSIS = HUB_ROOT / ".75_Manual_Analysis"

MIGA_DB = DB_DIR / "miga.db"
MASTERY_DB = DB_DIR / "mastery.db"
GEN_INTELLIGENCE_DB = DB_DIR / "gen_intelligence.db"
GENERATIONS_TRACKER_DB = DB_DIR / "generations_tracker.db"
CHARACTER_MEMORY_DB = DB_DIR / "character_memory.db"
EXERCISES_DB = DB_DIR / "exercises.db"
FLUID_ACTS_DB = DB_DIR / "fluid_acts.db"
VIDEO_EXTRACT_DB = DB_DIR / "video_extract.db"
FACE_REVIEW_DB = DB_DIR / "face_review.db"
WARDROBE_DB = DB_DIR / "wardrobe.db"
WARDROBE_SQL = DB_DIR / "wardrobe.sql"
HUB_NOTES_DB = DB_DIR / "hub_notes.db"
SEED_LIBRARY_DB = HUB_DBS / "seed_library.db"
RUN_INDEX_DB = HUB_DBS / "run_index.db"
VOICE_VAULT_DB = HUB_DBS / "voice_vault.db"
ATLAS_ROOT = Path(r"D:\.101_Persona_Metadata_Atlas")
ATLAS_DBS = ATLAS_ROOT / ".80_DBs"
ATLAS_AURORA_METRICS_DB = ATLAS_DBS / "atlas_aurora_metrics.db"
GALLERY_OBSERVATIONS_DB = ATLAS_DBS / "persona_gallery_observations.db"
REVIEW_HUB_DB = PIPELINE_ROOT / "AI_REVIEW_HUB" / "db" / "image_review_scores.sqlite"

# LoRA catalog SoT lives under ComfyUI-Art (Art + Pipeline roots).
ART_LIBRARY = HUB_ROOT / "ComfyUI-Art" / "library"
LORAS_JSON = ART_LIBRARY / "loras.json"
LORA_STACKS_JSON = ART_LIBRARY / "lora_stacks.json"