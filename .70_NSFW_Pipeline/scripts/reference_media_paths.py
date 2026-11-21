"""Canonical owners for Pipeline reference media and result indexes."""
from pathlib import Path

PIPELINE_ROOT = Path(__file__).resolve().parents[1]
WORKSPACE_ROOT = PIPELINE_ROOT.parent
STUDIO_ROOT = Path(WORKSPACE_ROOT.anchor) / ".000_AI_Studio_Lib"
PIPELINE_RESULTS_ROOT = PIPELINE_ROOT / "agents" / "results"
REFERENCE_MEDIA_ROOT = STUDIO_ROOT / "media" / "reference-library" / "pipeline"
ACT_REFERENCES = REFERENCE_MEDIA_ROOT / "act_references"
K3NK_REFERENCES = REFERENCE_MEDIA_ROOT / "k3nk_references"
POSE_FRAMES = REFERENCE_MEDIA_ROOT / "pose_frames"
LORA_REFERENCES = REFERENCE_MEDIA_ROOT / "lora_references"
