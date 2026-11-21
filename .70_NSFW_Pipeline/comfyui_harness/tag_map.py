"""Map VisionObservation fields → Micro taxonomy tags + PromptRecipe dry-run."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

from comfyui_harness.paths import PIPELINE_ROOT
from comfyui_harness.prompt_recipe import PromptRecipe
from comfyui_harness.vision_extract import VisionObservation

TAXONOMY_DIR = PIPELINE_ROOT / ".01_Taxonomy"
PHYSICAL_CROSSWALK = TAXONOMY_DIR / "contracts" / "physical_crosswalk.json"
TAXONOMY_MASTER = TAXONOMY_DIR / "taxonomy_master.json"
NSFW_SCHEMA = TAXONOMY_DIR / "nsfw_normalization_schema_v2.json"

# Coarse breast bands → Micro breast attribute tags (no cup letters).
BREAST_BAND_TAGS = {
    "small": ["Small Breasts", "Natural Breasts"],
    "medium": ["Medium Breasts", "Natural Breasts"],
    "large": ["Large Breasts", "Natural Breasts"],
    "huge": ["Huge Breasts", "Natural Breasts"],
}

HAIR_LENGTH_TAGS = {
    "long": "Long Hair",
    "short": "Short Hair",
    "medium": "Medium Hair",
}

CLOTHING_TAGS = {
    "lingerie": ["Lingerie"],
    "nude": ["Nude"],
    "clothed": [],  # no generic clothing tag forced
}

FLUID_REGION_TO_MICRO = {
    "face": "Cum On Face",
    "chest": "Cum On Breasts",
    "genital": "Cum On Pussy",
}

# Family quality wrappers (lane stacks). Not from VLM.
FAMILY_QUALITY = {
    "pony": "score_9, score_8_up, score_7_up",
    "illustrious": "masterpiece, best quality",
    "bsy": "",  # PDXL embedding removed 2026-10-28
    "sdxl": "",
}

# Pose phrases → short camera/act draft chunks (v1; not full act_crosswalk).
POSE_CHUNKS = {
    "all fours": "all fours",
    "on all fours": "all fours",
    "hands and knees": "all fours",
    "on hands and knees": "all fours",
    "leaning": "leaning forward",
    "lean": "leaning forward",
    "sitting": "sitting",
    "lying": "lying on back",
    "standing": "standing",
    "kneeling": "kneeling",
}


HIGH_RISK_ACT_PREFIXES = ("cum on",)


def _is_high_risk_act(tag: str) -> bool:
    t = tag.lower()
    return any(t.startswith(p) or p in t for p in HIGH_RISK_ACT_PREFIXES)


@dataclass
class MapResult:
    subject_tags: list[str] = field(default_factory=list)
    act_tags: list[str] = field(default_factory=list)
    camera_tags: list[str] = field(default_factory=list)
    high_risk_act_tags: list[str] = field(default_factory=list)
    mapped: dict[str, list[str]] = field(default_factory=dict)
    unmapped: list[str] = field(default_factory=list)
    rejected: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "subject_tags": list(self.subject_tags),
            "act_tags": list(self.act_tags),
            "camera_tags": list(self.camera_tags),
            "high_risk_act_tags": list(self.high_risk_act_tags),
            "mapped": {k: list(v) for k, v in self.mapped.items()},
            "unmapped": list(self.unmapped),
            "rejected": list(self.rejected),
        }


@lru_cache(maxsize=1)
def _load_physical_crosswalk() -> dict[str, Any]:
    return json.loads(PHYSICAL_CROSSWALK.read_text(encoding="utf-8"))


def _index_category_entries(body: dict[str, Any]) -> dict[str, str]:
    index: dict[str, str] = {}
    for entry in body.get("tags") or []:
        tag = entry.get("tag")
        if not tag:
            continue
        index.setdefault(tag.lower(), tag)
        for p in entry.get("prompts") or []:
            index.setdefault(str(p).lower(), tag)
        for s in entry.get("synonyms") or []:
            index.setdefault(str(s).lower(), tag)
    return index


@lru_cache(maxsize=1)
def _load_master_prompt_index() -> dict[str, str]:
    """Flat lowercase prompt/synonym → canonical tag (first category wins)."""
    data = json.loads(TAXONOMY_MASTER.read_text(encoding="utf-8"))
    index: dict[str, str] = {}
    for _cat, body in (data.get("categories") or {}).items():
        for key, tag in _index_category_entries(body).items():
            index.setdefault(key, tag)
    return index


@lru_cache(maxsize=1)
def _load_master_category_indexes() -> dict[str, dict[str, str]]:
    """Category name → (prompt/synonym → canonical tag)."""
    data = json.loads(TAXONOMY_MASTER.read_text(encoding="utf-8"))
    out: dict[str, dict[str, str]] = {}
    for cat, body in (data.get("categories") or {}).items():
        out[str(cat)] = _index_category_entries(body)
    return out


def resolve_micro_tag(
    phrase: str,
    *,
    category: str | None = None,
) -> str | None:
    """Resolve a phrase to a taxonomy_master canonical tag.

    When ``category`` is set, only that category's prompts/synonyms are used
    (avoids Hair Color ``Black`` resolving to Ethnicity ``Ebony``).
    """
    key = " ".join((phrase or "").strip().lower().split())
    if not key:
        return None
    if category:
        cat_index = _load_master_category_indexes().get(category) or {}
        # Exact canonical tag name wins over shared prompts (e.g. "black hair"
        # is both a prompt under Black and the tag Black Hair).
        for tag in cat_index.values():
            if tag.lower() == key:
                return tag
        return cat_index.get(key)
    flat = _load_master_prompt_index()
    for tag in set(flat.values()):
        if tag.lower() == key:
            return tag
    return flat.get(key)


def _hair_color_tags(value: str) -> tuple[list[str], str | None]:
    cw = _load_physical_crosswalk()
    field = (cw.get("fields") or {}).get("hair_color") or {}
    mapping = field.get("map") or {}
    micro_cat = field.get("micro_category") or "Hair Color"
    hits = mapping.get(value)
    if hits is None and value != "unknown":
        return [], value
    if not hits:
        return [], None if value in {"", "unknown"} else value
    cat_index = _load_master_category_indexes().get(micro_cat) or {}
    canon_by_lower = {v.lower(): v for v in cat_index.values()}
    out: list[str] = []
    for t in hits:
        # Prefer exact canonical tag names from the crosswalk (Black Hair stays
        # Black Hair; do not collapse via prompt "black hair" → tag Black).
        if t.lower() in canon_by_lower:
            resolved = canon_by_lower[t.lower()]
        else:
            resolved = resolve_micro_tag(t, category=micro_cat) or t
        if resolved.lower() == "ebony":
            continue
        if resolved not in out:
            out.append(resolved)
    return out, None


def _breast_tags(band: str) -> tuple[list[str], str | None]:
    if band in {"", "unknown"}:
        return [], None
    tags = BREAST_BAND_TAGS.get(band)
    if not tags:
        return [], band
    return list(tags), None


def _eye_free_text(eye: str) -> str | None:
    if eye in {"", "unknown"}:
        return None
    # physical_crosswalk: no Eye Color category — free prompt text
    if eye == "gray":
        eye = "grey"
    return f"{eye} eyes"


def _skin_free_text(skin: str) -> str | None:
    if skin in {"", "unknown"}:
        return None
    return f"{skin} skin"


def _fluid_tags(present: bool, region: str) -> tuple[list[str], str | None]:
    if not present or region in {"", "none"}:
        return [], None
    micro = FLUID_REGION_TO_MICRO.get(region)
    if not micro:
        return [], f"fluid_region:{region}"
    resolved = resolve_micro_tag(micro, category="Cumshots") or (
        resolve_micro_tag(micro) or micro
    )
    return [resolved], None


def _pose_chunk(pose: str) -> tuple[str | None, str | None]:
    p = " ".join((pose or "").strip().lower().split())
    if not p:
        return None, None
    for key, chunk in POSE_CHUNKS.items():
        if key in p:
            return chunk, None
    # Keep short pose as camera draft; do not invent taxonomy act
    if len(p) <= 40:
        return p, None
    return None, f"pose:{pose[:48]}"


def map_observation(obs: VisionObservation) -> MapResult:
    """Deterministic field→tag map with mapped / unmapped / rejected lists."""
    result = MapResult()
    subject: list[str] = []
    act: list[str] = []
    camera: list[str] = []

    hair_tags, hair_un = _hair_color_tags(obs.hair_color)
    if hair_tags:
        subject.extend(hair_tags)
        result.mapped["hair_color"] = hair_tags
    elif hair_un:
        result.unmapped.append(f"hair_color:{hair_un}")

    length_tag = HAIR_LENGTH_TAGS.get(obs.hair_length)
    if length_tag:
        resolved = resolve_micro_tag(length_tag, category="Hair Style") or (
            resolve_micro_tag(length_tag) or length_tag
        )
        subject.append(resolved)
        result.mapped["hair_length"] = [resolved]
    elif obs.hair_length not in {"", "unknown"}:
        result.unmapped.append(f"hair_length:{obs.hair_length}")

    eye = _eye_free_text(obs.eye_color)
    if eye:
        subject.append(eye)
        result.mapped["eye_color"] = [eye]

    skin = _skin_free_text(obs.skin_tone)
    if skin:
        subject.append(skin)
        result.mapped["skin_tone"] = [skin]

    if obs.freckles:
        freckles = resolve_micro_tag("freckles") or "freckles"
        subject.append(freckles)
        result.mapped["freckles"] = [freckles]

    cloth_tags = CLOTHING_TAGS.get(obs.clothing)
    if cloth_tags is None and obs.clothing not in {"", "unknown"}:
        result.unmapped.append(f"clothing:{obs.clothing}")
    elif cloth_tags:
        resolved_c = [(resolve_micro_tag(t) or t) for t in cloth_tags]
        subject.extend(resolved_c)
        result.mapped["clothing"] = resolved_c

    breast_tags, breast_un = _breast_tags(obs.breast_size_band)
    if breast_tags:
        subject.extend(breast_tags)
        result.mapped["breast_size_band"] = breast_tags
    elif breast_un:
        result.unmapped.append(f"breast_size_band:{breast_un}")

    fluid_tags, fluid_un = _fluid_tags(obs.fluid_present, obs.fluid_region)
    if fluid_tags:
        # Require dual-pass confirmation when present; wet veto already cleared FPs.
        if obs.fluid_confirmed is False:
            result.rejected.append("fluid:dual_pass_or_wet_veto")
        else:
            act.extend(fluid_tags)
            result.mapped["fluid"] = fluid_tags
    elif fluid_un:
        result.unmapped.append(fluid_un)
    if obs.notes and "fluid_veto:" in obs.notes:
        result.rejected.append("fluid:wet_setting_veto")
    if obs.notes and "fluid_dual_pass_reject:" in obs.notes:
        result.rejected.append("fluid:dual_pass_reject")

    pose_chunk, pose_un = _pose_chunk(obs.pose)
    if pose_chunk:
        camera.append(pose_chunk)
        result.mapped["pose"] = [pose_chunk]
    elif pose_un:
        result.unmapped.append(pose_un)

    # notes never enter tags
    if obs.notes:
        result.rejected.append("notes:excluded_from_pos")

    # de-dupe preserving order
    def _dedupe(items: list[str]) -> list[str]:
        seen: set[str] = set()
        out: list[str] = []
        for x in items:
            k = x.lower()
            if k in seen:
                continue
            seen.add(k)
            out.append(x)
        return out

    result.subject_tags = _dedupe(subject)
    result.act_tags = _dedupe(act)
    result.camera_tags = _dedupe(camera)
    result.high_risk_act_tags = [t for t in result.act_tags if _is_high_risk_act(t)]
    return result


def recipe_from_mapped(
    mapped: MapResult,
    *,
    family: str = "bsy",
    negatives: list[str] | None = None,
) -> PromptRecipe:
    """Fill PromptRecipe parts from mapped tags + family quality wrapper."""
    quality = FAMILY_QUALITY.get(family, "")
    if family not in FAMILY_QUALITY:
        raise ValueError(f"Unknown family for dry-run quality: {family}")
    return PromptRecipe(
        quality=quality,
        subject=", ".join(mapped.subject_tags),
        act=", ".join(mapped.act_tags),
        camera=", ".join(mapped.camera_tags),
        negatives=list(negatives or []),
        extras={"family": family, "source": "vlm_tag_map"},
        dedupe_chunks=True,
    )


def dry_run_observation(
    obs: VisionObservation,
    *,
    family: str = "bsy",
) -> dict[str, Any]:
    mapped = map_observation(obs)
    recipe = recipe_from_mapped(mapped, family=family)
    pos, neg = recipe.render()
    return {
        "observation": obs.to_dict(),
        "map": mapped.to_dict(),
        "recipe": recipe.parts_dict(),
        "positive": pos,
        "negative": neg,
        "provisional": True,
    }
