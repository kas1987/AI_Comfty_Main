"""Classify and review one registered Atlas image asset.

VLM output is stored as provisional evidence. This tool never writes a
Character Profile or moves media files.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PIPELINE_ROOT = Path(__file__).resolve().parents[1]
if str(PIPELINE_ROOT) not in sys.path:
    sys.path.insert(0, str(PIPELINE_ROOT))

from comfyui_harness.gallery_observations import (
    DEFAULT_DB, connect, file_sha256, gallery_dir, review_image_classification,
    save_image_classification,
)
from comfyui_harness.vision_extract import DEFAULT_API, _chat_image

ATLAS_ROOT = Path(PIPELINE_ROOT.anchor) / ".101_Persona_Metadata_Atlas"
IMAGE_ACT_TAXONOMY = ATLAS_ROOT / "metadata" / "image-act-taxonomy-v2.json"
SCHEMA_PATH = ATLAS_ROOT / "schemas" / "image-observation-v3.schema.json"
OUTPUT_SCHEMA_PATH = ATLAS_ROOT / "schemas" / "image-observation-output-v3.schema.json"
IMAGE_ACT_CROSSWALK = PIPELINE_ROOT / ".01_Taxonomy" / "contracts" / "image_act_crosswalk_v2.json"
TAXONOMY_MASTER = PIPELINE_ROOT / ".01_Taxonomy" / "taxonomy_master.json"
TIER_CROSSWALK = PIPELINE_ROOT / ".01_Taxonomy" / "contracts" / "tier_level_crosswalk.json"
EXTRACTOR_ID = "atlas-image-role-vlm"
EXTRACTOR_VERSION = "3.0.0"

PROMPT = """Assess one profile image. Return only a JSON object with these keys:
{
  "image_roles": {
    "head": {"state":"present|not_present|uncertain","confidence":0.0,"evidence":"short visible cue"},
    "body": {"state":"present|not_present|uncertain","confidence":0.0,"evidence":"short visible cue"},
    "act": {"state":"present|not_present|uncertain","confidence":0.0,"evidence":"short visible cue"}
  },
  "face_lock_suitability":"candidate|not_candidate|uncertain",
  "visual_acts":[{"visual_act_id":"existing id from allowed list","state":"present|uncertain","confidence":0.0,"evidence":"short visible cue"}],
  "content_level":"L1|L2|L3|L4|L5|L6|L7|L8|uncertain",
  "notes":"short, factual note or empty string"
}

Allowed frame-scoped visual act definitions: {visual_acts}
Content levels come from the shared tier crosswalk: {levels}
Rules:
- Describe only visible evidence. Do not infer an act from nudity, a suggestive pose, a scene title, or profile biography.
- Head means a close portrait/head-and-shoulders image that is useful for face review. A face elsewhere in a full scene does not qualify.
- Face-lock candidate requires one dominant subject, a visible face, good focus, and enough resolution. Use uncertain if image quality cannot be judged.
- Body means a full-body or substantial-body reference without depicted sexual activity. Nudity alone does not make an image an act.
- Act requires a clearly depicted act. Body and Act may not both be present. Head and Act may co-occur.
- Use only allowed visual_act_id values; these describe this image frame and are not profile/career act IDs. If an act is unclear or has no mapped ID, leave visual_acts empty and mark the Act role uncertain.
- Select a content level only from directly visible content, using the level definitions supplied by the shared taxonomy. Use uncertain if the image does not support a level. Never infer a level from the profile or surrounding files.
- Do not identify the person, estimate age, write narrative, or describe explicit details. Keep evidence phrases brief.
"""


def _strip_fences(value: str) -> str:
    text = value.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1]
        if text.endswith("```"):
            text = text[:-3]
    return text.strip()


def _taxonomy_catalog() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any], dict[str, str]]:
    visual_taxonomy_bytes = IMAGE_ACT_TAXONOMY.read_bytes()
    crosswalk_bytes = IMAGE_ACT_CROSSWALK.read_bytes()
    master_bytes = TAXONOMY_MASTER.read_bytes()
    tier_bytes = TIER_CROSSWALK.read_bytes()
    visual_taxonomy = json.loads(visual_taxonomy_bytes.decode("utf-8"))
    crosswalk = json.loads(crosswalk_bytes.decode("utf-8"))
    master = json.loads(master_bytes.decode("utf-8"))
    tier = json.loads(tier_bytes.decode("utf-8"))
    taxonomy_acts = visual_taxonomy.get("acts") or {}
    crosswalk_acts = crosswalk.get("visual_acts") or {}
    if visual_taxonomy.get("namespace") != "atlas.visual_act":
        raise ValueError("image act taxonomy must use the atlas.visual_act namespace")
    if crosswalk.get("career_act_crosswalk_is_not_visual_evidence") is not True:
        raise ValueError("visual act crosswalk must explicitly separate career acts from frame evidence")
    if set(taxonomy_acts) != set(crosswalk_acts):
        raise ValueError(
            "image taxonomy and Bridge crosswalk IDs differ: "
            f"taxonomy_only={sorted(set(taxonomy_acts) - set(crosswalk_acts))}, "
            f"crosswalk_only={sorted(set(crosswalk_acts) - set(taxonomy_acts))}"
        )
    invalid_statuses = {
        key: value.get("status")
        for key, value in crosswalk_acts.items()
        if not isinstance(value, dict) or value.get("status") not in {"mapped", "pending"}
    }
    if invalid_statuses:
        raise ValueError(f"image act crosswalk has invalid mapping statuses: {invalid_statuses}")
    pending_with_tags = {
        key: value.get("micro_tags")
        for key, value in crosswalk_acts.items()
        if value.get("status") == "pending" and value.get("micro_tags")
    }
    if pending_with_tags:
        raise ValueError(f"pending visual act mappings must not emit Micro tags: {pending_with_tags}")
    # Only reviewed Bridge mappings are offered to the VLM. Pending concepts
    # remain in the taxonomy for mapping work but cannot be emitted as tags.
    acts = {key: value for key, value in crosswalk_acts.items()
            if isinstance(value, dict) and value.get("status") == "mapped"}
    canonical_tags = {
        item.get("tag")
        for category in (master.get("categories") or {}).values()
        for item in (category.get("tags") or [])
        if isinstance(item, dict) and item.get("canonical") is True
    }
    for act_id, item in acts.items():
        unknown_tags = set(item.get("micro_tags") or []) - canonical_tags
        if unknown_tags:
            raise ValueError(f"image act crosswalk {act_id} refers to tags absent from taxonomy_master: {sorted(unknown_tags)}")
    _validate_tier_crosswalk(tier)
    refs = {
        "image_act_taxonomy_version": str(visual_taxonomy.get("schema_version", "unknown")),
        "image_act_taxonomy_sha256": hashlib.sha256(visual_taxonomy_bytes).hexdigest(),
        "image_act_crosswalk_version": str(crosswalk.get("schema_version", "unknown")),
        "image_act_crosswalk_sha256": hashlib.sha256(crosswalk_bytes).hexdigest(),
        "taxonomy_master_version": str(master.get("version", "unknown")),
        "taxonomy_master_sha256": hashlib.sha256(master_bytes).hexdigest(),
        "tier_crosswalk_version": str(tier.get("schema_version", "unknown")),
        "tier_crosswalk_sha256": hashlib.sha256(tier_bytes).hexdigest(),
    }
    return acts, master, tier, visual_taxonomy, crosswalk, refs


def _validate_tier_crosswalk(tier: dict[str, Any]) -> None:
    """Ensure the L→T lookup agrees with each T tier's primary L membership.

    The two tables in tier_level_crosswalk.json are a deliberate denormalized
    lookup and must not silently disagree: the prompt/model-facing `levels`
    table supplies the primary T tier, while `tiers` is the tier-owned source
    mapping used by the rest of the pipeline.
    """
    tiers = tier.get("tiers")
    levels = tier.get("levels")
    if not isinstance(tiers, dict) or not isinstance(levels, dict):
        raise ValueError("tier crosswalk must define both tiers and levels objects")
    primary_by_level: dict[str, list[str]] = {}
    for tier_id, definition in tiers.items():
        if not isinstance(definition, dict):
            raise ValueError(f"tier crosswalk entry {tier_id!r} must be an object")
        for level in definition.get("l_tier_primary", []):
            primary_by_level.setdefault(level, []).append(tier_id)
    for level, definition in levels.items():
        if not isinstance(definition, dict):
            raise ValueError(f"tier crosswalk level {level!r} must be an object")
        matches = primary_by_level.get(level, [])
        declared = definition.get("t_tier_primary")
        if len(matches) != 1 or matches[0] != declared:
            raise ValueError(
                f"tier crosswalk disagreement for {level}: levels declares {declared!r}, "
                f"tiers primary membership is {matches}"
            )
    missing_levels = sorted(set(primary_by_level) - set(levels))
    if missing_levels:
        raise ValueError(f"tier primary membership has no level definition: {missing_levels}")


def _output_schema(base: dict[str, Any], act_ids: list[str], levels: list[str]) -> dict[str, Any]:
    import copy
    schema = copy.deepcopy(base)
    schema["$defs"]["visual_act"]["properties"]["visual_act_id"]["enum"] = act_ids
    schema["properties"]["content_level"]["enum"] = [*levels, "uncertain"]
    return schema


def _persisted_schema(base: dict[str, Any], act_ids: list[str], micro_tags: list[str]) -> dict[str, Any]:
    import copy
    schema = copy.deepcopy(base)
    schema["$defs"]["visual_act"]["properties"]["visual_act_id"]["enum"] = act_ids
    schema["$defs"]["visual_act"]["properties"]["micro_tags"]["items"]["enum"] = micro_tags
    return schema


def _asset(slug: str, asset_id: str, db_path: Path) -> tuple[Path, str]:
    con = connect(db_path)
    try:
        row = con.execute(
            "SELECT relative_path, sha256, asset_status FROM image_file WHERE slug=? AND asset_id=?",
            (slug, asset_id),
        ).fetchone()
    finally:
        con.close()
    if row is None or row["asset_status"] != "present":
        raise ValueError(f"registered present asset not found: {slug}/{asset_id}")
    root = gallery_dir(slug)
    path = (root / Path(str(row["relative_path"]))).resolve()
    if root.resolve() not in path.parents or not path.is_file():
        raise ValueError("registered image path is unavailable or escapes media/images")
    actual_hash = file_sha256(path)
    if actual_hash != row["sha256"]:
        raise ValueError("gallery index hash is stale; reconcile the asset registry first")
    return path, actual_hash


def classify_one(args: argparse.Namespace) -> dict[str, Any]:
    try:
        import jsonschema
    except ImportError as exc:  # pragma: no cover - declared project dependency
        raise RuntimeError("jsonschema is required to validate image observations") from exc
    path, source_sha = _asset(args.slug, args.asset_id, args.db)
    acts_catalog, taxonomy_master, tier_crosswalk, visual_taxonomy, _crosswalk, taxonomy_refs = _taxonomy_catalog()
    allowed = sorted(acts_catalog)
    level_defs = tier_crosswalk.get("levels") or {}
    level_ids = sorted(level_defs)
    # The prompt contains a literal JSON example; replace only this named
    # token so its JSON braces are not treated as str.format placeholders.
    visual_act_defs = {
        act_id: {"label": definition.get("label"), "definition": definition.get("definition"),
                 "include": definition.get("include", []), "exclude": definition.get("exclude", [])}
        for act_id, definition in visual_taxonomy["acts"].items() if act_id in acts_catalog
    }
    prompt = PROMPT.replace("{visual_acts}", json.dumps(visual_act_defs, ensure_ascii=False)).replace(
        "{levels}", json.dumps({key: value.get("label") for key, value in level_defs.items()}, ensure_ascii=False)
    )
    output_schema = _output_schema(json.loads(OUTPUT_SCHEMA_PATH.read_text(encoding="utf-8")), allowed, level_ids)
    raw_text = _chat_image(
        path, prompt, model=args.model, api=args.api,
        timeout=args.timeout, max_tokens=900, temperature=0.0,
        response_schema=output_schema,
    )
    try:
        payload = json.loads(_strip_fences(raw_text))
    except json.JSONDecodeError as exc:
        raise ValueError(f"VLM returned invalid JSON: {exc}") from exc
    if not isinstance(payload, dict):
        raise ValueError("VLM response root must be an object")
    jsonschema.Draft202012Validator(output_schema).validate(payload)
    acts = payload.get("visual_acts")
    if not isinstance(acts, list):
        raise ValueError("VLM response visual_acts must be an array")
    unknown = sorted({str(item.get("visual_act_id")) for item in acts if isinstance(item, dict)} - set(allowed))
    if unknown:
        raise ValueError(f"VLM returned unmapped visual act IDs: {unknown}")
    visual_act_ids = [item["visual_act_id"] for item in acts]
    if len(visual_act_ids) != len(set(visual_act_ids)):
        raise ValueError("VLM returned duplicate visual_act_id values")
    level = payload.get("content_level", "uncertain")
    tier = (level_defs.get(level) or {}).get("t_tier_primary", "uncertain")
    normalized_acts = []
    for act in acts:
        crosswalk = acts_catalog[act["visual_act_id"]]
        normalized_acts.append({**act, "micro_tags": sorted(set(crosswalk.get("micro_tags") or []))})
    document = {
        "schema_version": 3,
        "observation_id": str(uuid.uuid4()),
        "profile_slug": args.slug,
        "asset_id": args.asset_id,
        "observed_at": datetime.now(timezone.utc).isoformat(),
        "extractor": {
            "id": EXTRACTOR_ID,
            "version": EXTRACTOR_VERSION,
            "model": args.model,
            "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
        },
        "source_sha256": source_sha,
        "taxonomy_refs": taxonomy_refs,
        "image_roles": payload.get("image_roles"),
        "face_lock_suitability": payload.get("face_lock_suitability"),
        "visual_acts": normalized_acts,
        "content_level": level,
        "nsfw_tier": tier,
        "notes": str(payload.get("notes") or ""),
        "provisional": True,
    }
    canonical_tags = sorted({
        item.get("tag")
        for category in (taxonomy_master.get("categories") or {}).values()
        for item in (category.get("tags") or [])
        if isinstance(item, dict) and item.get("canonical") is True
    })
    schema = _persisted_schema(json.loads(SCHEMA_PATH.read_text(encoding="utf-8")), allowed, canonical_tags)
    jsonschema.Draft202012Validator(schema).validate(document)
    encoded = json.dumps(document, sort_keys=True, separators=(",", ":"))
    observation_sha = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
    con = connect(args.db)
    try:
        save_image_classification(con, document, observation_sha256=observation_sha)
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()
    return {"observation_id": document["observation_id"], "asset_id": args.asset_id,
            "slug": args.slug, "status": "provisional", "observation_sha256": observation_sha,
            "image_roles": document["image_roles"], "face_lock_suitability": document.get("face_lock_suitability"),
            "visual_act_ids": [item["visual_act_id"] for item in normalized_acts], "content_level": level, "nsfw_tier": tier}


def record_review(args: argparse.Namespace) -> dict[str, Any]:
    con = connect(args.db)
    try:
        observation = con.execute(
            """SELECT o.slug, o.asset_id, o.source_sha256, f.sha256, f.asset_status
               FROM image_classification_observation o
               LEFT JOIN image_file f ON f.slug=o.slug AND f.asset_id=o.asset_id
               WHERE o.observation_id=?""",
            (args.observation_id,),
        ).fetchone()
        if observation is None:
            raise ValueError(f"image observation not found: {args.observation_id}")
        if observation["asset_status"] != "present" or observation["source_sha256"] != observation["sha256"]:
            raise ValueError("observation is stale because the registered image bytes changed or are unavailable")
        review_id = review_image_classification(
            con, args.observation_id, decision=args.decision,
            reviewer=args.reviewer, rationale=args.reason,
        )
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()
    return {"review_id": review_id, "observation_id": args.observation_id,
            "decision": args.decision, "reviewer": args.reviewer}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    classify = sub.add_parser("classify", help="create one provisional VLM image observation")
    classify.add_argument("--slug", required=True)
    classify.add_argument("--asset-id", required=True)
    classify.add_argument(
        "--model", default="vlm-caption-v45",
        help="served LM Studio model ID (default: vlm-caption-v45)",
    )
    classify.add_argument("--api", default=DEFAULT_API)
    classify.add_argument("--timeout", type=float, default=240)
    classify.add_argument("--db", type=Path, default=DEFAULT_DB)
    classify.set_defaults(func=classify_one)
    review = sub.add_parser("review", help="append a human decision for one observation")
    review.add_argument("--observation-id", required=True)
    review.add_argument("--decision", choices=["accept", "reject", "defer"], required=True)
    review.add_argument("--reviewer", required=True)
    review.add_argument("--reason", default="")
    review.add_argument("--db", type=Path, default=DEFAULT_DB)
    review.set_defaults(func=record_review)
    args = parser.parse_args(argv)
    try:
        print(json.dumps(args.func(args), indent=2))
    except (OSError, RuntimeError, ValueError, KeyError, json.JSONDecodeError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
