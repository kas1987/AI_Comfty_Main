import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from feature_extractor import (
    bucket_cfg,
    bucket_steps,
    bucket_weight,
    extract_features,
    parse_tags,
)


def _run():
    return {
        "checkpoint": ".01_Best\\PMP6_PR23_merge35.safetensors",
        "lora_stack": [
            {"name": "TigOlBitties_PONY.safetensors", "weight_model": 0.65},
            {"name": "tattoogirls-PN.safetensors", "weight_model": 0.60},
        ],
        "cfg_scale": 5.5,
        "steps": 10,
        "sampler": "euler_ancestral",
        "positive_prompt": "score_9, (large natural breasts:1.3), anal sex",
        "act": "anal",
    }


def test_extract_returns_expected_types():
    feats = extract_features(_run())
    types = {f[0] for f in feats}
    assert "checkpoint" in types
    assert "lora" in types
    assert "act" in types
    assert "cfg_bucket" in types
    assert "sampler" in types
    assert "steps_bucket" in types


def test_checkpoint_stem_only():
    feats = extract_features(_run())
    ckpts = [v for t, v in feats if t == "checkpoint"]
    assert ckpts == ["PMP6_PR23_merge35.safetensors"]


def test_lora_weight_bucket_present():
    feats = extract_features(_run())
    lw = [(t, v) for t, v in feats if t == "lora_weight"]
    assert any("TigOlBitties" in v for _, v in lw)
    assert any("tattoogirls" in v for _, v in lw)


def test_parse_tags_strips_weights():
    tags = parse_tags("(large natural breasts:1.3), anal sex, score_9")
    assert "large natural breasts" in tags
    assert "anal sex" in tags
    assert "score_9" not in tags


def test_bucket_cfg():
    assert bucket_cfg(5.5) == "5.0-6.0"
    assert bucket_cfg(7.2) == "7.0-8.0"
    assert bucket_cfg(3.0) == "0-4"
    assert bucket_cfg(9.0) == "8+"


def test_bucket_steps():
    assert bucket_steps(10) == "8-12"
    assert bucket_steps(28) == "25-35"
    assert bucket_steps(5) == "1-8"


def test_bucket_weight():
    assert bucket_weight(0.65) == "0.65-0.8"
    assert bucket_weight(0.3) == "0.3-0.5"
    assert bucket_weight(0.9) == "0.8+"


def test_legacy_lora_stack_strings():
    run = _run()
    run["lora_stack"] = ["TigOlBitties_PONY.safetensors", "tattoogirls-PN.safetensors"]
    feats = extract_features(run)
    loras = [v for t, v in feats if t == "lora"]
    assert "TigOlBitties_PONY.safetensors" in loras
    assert "tattoogirls-PN.safetensors" in loras
    # No lora_weight entries for legacy string format
    assert not any(t == "lora_weight" for t, _ in feats)


def test_act_feature():
    feats = extract_features(_run())
    acts = [v for t, v in feats if t == "act"]
    assert acts == ["anal"]


def test_empty_run_no_crash():
    feats = extract_features({})
    assert feats == []
