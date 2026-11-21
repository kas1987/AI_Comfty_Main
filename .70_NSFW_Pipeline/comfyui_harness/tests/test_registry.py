"""L0 unit tests for HarnessRegistry — all offline, uses real registry file."""

import pytest
from pathlib import Path

from comfyui_harness.registry import HarnessRegistry, WorkflowRecipe, REGISTRY_PATH

REGISTRY = HarnessRegistry()

EXPECTED_ETHNICITIES = [
    "american_black",
    "american_tan",
    "brazilian_bronze",
    "east_euro_blonde",
    "east_euro_brunette",
    "indian_medium",
    "japanese",
    "korean",
    "latina_athletic",
    "latina_curvy",
    "mediterranean_brunette",
    "middle_eastern",
    "mixed_bw",
    "nordic_blonde",
    "southeast_asian",
]

EXPECTED_ACTS = [
    "anal",
    "blowjob",
    "cowgirl",
    "creampie",
    "dap",
    "doggy",
    "facial",
    "missionary",
    "pile_driver",
    "reverse_cowgirl",
    "spitroast",
    "titjob",
]


def test_load():
    """Registry loads without error and populates data."""
    reg = HarnessRegistry()
    reg.load()
    assert reg._loaded is True
    assert len(reg._data) == 15


def test_list_ethnicities():
    assert REGISTRY.list_ethnicities() == sorted(EXPECTED_ETHNICITIES)


def test_list_acts():
    assert REGISTRY.list_acts() == sorted(EXPECTED_ACTS)


def test_get_recipe_pmp6():
    recipe = REGISTRY.get_recipe("american_black", "blowjob", family="Pony_PMP6")
    assert isinstance(recipe, WorkflowRecipe)
    assert recipe.checkpoint_family == "PMP"
    assert recipe.family_label == "Pony_PMP6"
    assert recipe.checkpoint.endswith(".safetensors")
    assert recipe.steps > 0
    assert recipe.cfg > 0
    assert recipe.width > 0
    assert recipe.height > 0


def test_get_recipe_bsy():
    # korean/doggy does not have BSY — use american_black/anal which is confirmed present
    recipe = REGISTRY.get_recipe("american_black", "anal", family="SDXL_BSY")
    assert isinstance(recipe, WorkflowRecipe)
    assert recipe.checkpoint_family == "BSY"
    assert recipe.family_label == "SDXL_BSY"
    assert recipe.checkpoint.endswith(".safetensors")


def test_invalid_ethnicity_raises():
    with pytest.raises(ValueError, match="Unknown ethnicity"):
        REGISTRY.get_recipe("martian", "blowjob")


def test_invalid_act_raises():
    with pytest.raises(ValueError, match="Unknown act"):
        REGISTRY.get_recipe("japanese", "skydiving")


def test_invalid_family_raises():
    with pytest.raises(ValueError, match="Unknown family"):
        REGISTRY.get_recipe("japanese", "doggy", family="FLUX_XYZ")


def test_list_all_pairs():
    """Every ethnicity × act pair must validate successfully."""
    ethnicities = REGISTRY.list_ethnicities()
    acts = REGISTRY.list_acts()
    assert len(ethnicities) == 15
    assert len(acts) == 12
    for eth in ethnicities:
        for act in acts:
            assert REGISTRY.validate_pair(eth, act), f"Missing pair: {eth}/{act}"


def test_family_alias_normalization():
    """Short aliases 'PMP' and 'BSY' resolve the same as long labels."""
    r1 = REGISTRY.get_recipe("nordic_blonde", "missionary", family="Pony_PMP6")
    r2 = REGISTRY.get_recipe("nordic_blonde", "missionary", family="PMP")
    assert r1.checkpoint == r2.checkpoint
    assert r1.checkpoint_family == r2.checkpoint_family

    r3 = REGISTRY.get_recipe("nordic_blonde", "missionary", family="SDXL_BSY")
    r4 = REGISTRY.get_recipe("nordic_blonde", "missionary", family="BSY")
    assert r3.checkpoint == r4.checkpoint
    assert r3.checkpoint_family == r4.checkpoint_family


def test_recipe_has_positive_prompt():
    recipe = REGISTRY.get_recipe("latina_curvy", "cowgirl")
    assert isinstance(recipe.positive_prompt, str)
    assert len(recipe.positive_prompt) > 10


def test_recipe_loras_is_list():
    recipe = REGISTRY.get_recipe("southeast_asian", "facial")
    assert isinstance(recipe.loras, list)
    if recipe.loras:
        lora = recipe.loras[0]
        assert "name" in lora
        assert "strength_model" in lora
        assert "strength_clip" in lora


def test_lazy_load():
    """_ensure_loaded triggers load only once."""
    reg = HarnessRegistry()
    assert reg._loaded is False
    reg._ensure_loaded()
    assert reg._loaded is True
    # Second call is a no-op (no exception)
    reg._ensure_loaded()
    assert reg._loaded is True


def test_validate_pair_false_for_unknown():
    assert REGISTRY.validate_pair("nonexistent", "blowjob") is False
    assert REGISTRY.validate_pair("japanese", "nonexistent") is False


def test_registry_path_exists():
    assert REGISTRY_PATH.exists(), f"Registry file not found: {REGISTRY_PATH}"
