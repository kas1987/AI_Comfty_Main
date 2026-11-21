from __future__ import annotations

import copy
import json
from pathlib import Path
from argparse import Namespace

import pytest

from scripts import media_image_review
from scripts.media_image_review import _output_schema, _taxonomy_catalog, _validate_tier_crosswalk


TAXONOMY_ROOT = Path(__file__).resolve().parents[2] / ".01_Taxonomy"


def test_live_taxonomy_catalog_has_runtime_act_and_micro_tag_alignment():
    acts, master, tier, visual_taxonomy, crosswalk, refs = _taxonomy_catalog()
    canonical_tags = {
        item["tag"]
        for category in master["categories"].values()
        for item in category["tags"]
        if item.get("canonical") is True
    }
    assert acts
    assert all(item.get("status") == "mapped" for item in acts.values())
    assert all(set(item.get("micro_tags", [])) <= canonical_tags for item in acts.values())
    assert visual_taxonomy["namespace"] == "atlas.visual_act"
    assert set(visual_taxonomy["acts"]) == set(crosswalk["visual_acts"])
    assert "image_act_crosswalk_sha256" in refs
    _validate_tier_crosswalk(tier)


def test_model_schema_allows_only_visual_act_ids_not_career_act_ids():
    acts, _master, tier, _visual_taxonomy, _crosswalk, _refs = _taxonomy_catalog()
    levels = sorted(tier["levels"])
    atlas_root = Path(__file__).resolve().parents[4] / ".101_Persona_Metadata_Atlas"
    base = json.loads((atlas_root / "schemas" / "image-observation-output-v3.schema.json").read_text(encoding="utf-8"))
    schema = _output_schema(base, sorted(acts), levels)
    ids = schema["$defs"]["visual_act"]["properties"]["visual_act_id"]["enum"]
    assert "anal_penetration" in ids
    assert "bottom" not in ids
    assert "top" not in ids
    assert "blowjob_only" not in ids
    assert "semen_exchange_oral" not in ids


def test_tier_lookup_must_match_tier_owned_primary_membership():
    tier = json.loads((TAXONOMY_ROOT / "contracts" / "tier_level_crosswalk.json").read_text(encoding="utf-8"))
    tier["levels"]["L5"]["t_tier_primary"] = "T1_NSFW"
    with pytest.raises(ValueError, match="tier crosswalk disagreement for L5"):
        _validate_tier_crosswalk(tier)


def test_tier_primary_level_must_have_exactly_one_owner():
    tier = json.loads((TAXONOMY_ROOT / "contracts" / "tier_level_crosswalk.json").read_text(encoding="utf-8"))
    tier["tiers"]["T1_NSFW"]["l_tier_primary"].append("L5")
    with pytest.raises(ValueError, match="tier crosswalk disagreement for L5"):
        _validate_tier_crosswalk(tier)


def test_tier_primary_membership_cannot_reference_undefined_level():
    tier = json.loads((TAXONOMY_ROOT / "contracts" / "tier_level_crosswalk.json").read_text(encoding="utf-8"))
    tier["tiers"]["T1_NSFW"]["l_tier_primary"].append("L9")
    with pytest.raises(ValueError, match="no level definition"):
        _validate_tier_crosswalk(tier)


def test_classify_one_emits_v3_visual_act_and_derives_micro_tags(monkeypatch):
    payload = {
        "image_roles": {
            "head": {"state": "present", "confidence": 0.95, "evidence": "Face is clearly visible."},
            "body": {"state": "not_present", "confidence": 0.95, "evidence": "No substantial body view."},
            "act": {"state": "present", "confidence": 0.93, "evidence": "Penetration is visibly depicted."},
        },
        "face_lock_suitability": "candidate",
        "visual_acts": [{"visual_act_id": "anal_penetration", "state": "present", "confidence": 0.93, "evidence": "Visible penetration."}],
        "content_level": "L5",
        "notes": "",
    }
    stored = {}

    class FakeConnection:
        def commit(self):
            pass

        def rollback(self):
            pass

        def close(self):
            pass

    monkeypatch.setattr(media_image_review, "_asset", lambda *_args: (Path("fixture.jpg"), "a" * 64))
    monkeypatch.setattr(media_image_review, "_chat_image", lambda *_args, **_kwargs: json.dumps(payload))
    monkeypatch.setattr(media_image_review, "connect", lambda _path: FakeConnection())
    monkeypatch.setattr(media_image_review, "save_image_classification", lambda _con, document, *, observation_sha256: stored.update(document=document, sha=observation_sha256))

    result = media_image_review.classify_one(Namespace(
        slug="example_profile", asset_id="123e4567-e89b-42d3-a456-426614174000",
        db=Path("fixture.db"), model="vlm-caption-v45", api="http://localhost:1234/v1",
        timeout=10,
    ))

    document = stored["document"]
    assert result["status"] == "provisional"
    assert document["schema_version"] == 3
    assert document["visual_acts"][0]["visual_act_id"] == "anal_penetration"
    assert document["visual_acts"][0]["micro_tags"] == ["Anal Penetration", "Anal Sex", "Penis In Ass"]
    assert document["nsfw_tier"] == "T2_Extreme_NSFW"
    assert "act_crosswalk_sha256" not in document["taxonomy_refs"]
    assert len(stored["sha"]) == 64
