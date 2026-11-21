"""W1–W6 taxonomy-scoped gallery VLM waves: extract, normalize, caption."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

from comfyui_harness.paths import PIPELINE_ROOT
from comfyui_harness.atlas_profile_paths import face_metadata_path, profile_metadata_path
from comfyui_harness.gallery_quality import (
    PARTNERED_ACTS,
    QualityReport,
    apply_multi_component_corrections,
    score_observation_quality,
)
from comfyui_harness.tag_map import (
    BREAST_BAND_TAGS,
    FAMILY_QUALITY,
    FLUID_REGION_TO_MICRO,
    HAIR_LENGTH_TAGS,
    resolve_micro_tag,
    _hair_color_tags,
    _load_physical_crosswalk,
)
from comfyui_harness.vision_extract import (
    DEFAULT_API,
    WET_SETTINGS,
    _chat_image,
    confirm_fluid_instruct,
)

TAXONOMY_DIR = PIPELINE_ROOT / ".01_Taxonomy"
WAVES_CONTRACT = TAXONOMY_DIR / "contracts" / "gallery_observation_waves.json"
ACT_CROSSWALK = TAXONOMY_DIR / "contracts" / "act_crosswalk.json"
ATLAS_ROOT = Path(r"D:\.101_Persona_Metadata_Atlas")

WAVE_IDS = ("w1", "w2", "w3", "w4", "w5", "w6")
DEFAULT_WAVES = ("w1", "w2")

# W4 post-validate gates (HITL multi_act 2026-10-12)
W4_ROLE_ACTS = frozenset({"bottom", "top"})
W4_FLUID_FAMILY_ACTS = frozenset({"facial", "creampie", "cum_swap", "swallow"})
W4_PENETRATION_EVIDENCE = frozenset(
    {
        "anal",
        "anal_toy",
        "dap",
        "double_penetration",
        "dpp",
        "tap",
        "tp",
        "tpp",
    }
)

ETHNICITY_OBS_TO_META = {
    "white_caucasian": "white/caucasian",
    "latina": "latina/hispanic",
    "east_asian": "asian",
    "south_asian": "indian/south asian",
    "black_african_diaspora": "black/african american",
    "middle_eastern": "middle eastern",
    "mixed": "mixed",
    "unknown": "unknown",
}


@lru_cache(maxsize=1)
def load_waves_contract() -> dict[str, Any]:
    return json.loads(WAVES_CONTRACT.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def act_allowlist() -> frozenset[str]:
    data = json.loads(ACT_CROSSWALK.read_text(encoding="utf-8"))
    return frozenset((data.get("acts") or {}).keys())


def parse_wave_list(raw: str | None) -> list[str]:
    if not raw or not str(raw).strip():
        return list(DEFAULT_WAVES)
    parts = [p.strip().lower() for p in str(raw).split(",") if p.strip()]
    out: list[str] = []
    for p in parts:
        if p not in WAVE_IDS:
            raise ValueError(f"Unknown wave {p!r}; valid: {WAVE_IDS}")
        if p not in out:
            out.append(p)
    return out


def lane_ids() -> tuple[str, ...]:
    lanes = (load_waves_contract().get("lanes") or {})
    return tuple(sorted(lanes.keys()))


def waves_for_lane(lane: str) -> list[str]:
    lanes = load_waves_contract().get("lanes") or {}
    if lane not in lanes:
        raise ValueError(f"Unknown lane {lane!r}; valid: {sorted(lanes)}")
    waves = list(lanes[lane].get("waves") or [])
    for w in waves:
        if w not in WAVE_IDS:
            raise ValueError(f"Lane {lane!r} lists unknown wave {w!r}")
    return waves


def lane_allows_identity_consensus(lane: str) -> bool:
    lanes = load_waves_contract().get("lanes") or {}
    if lane not in lanes:
        raise ValueError(f"Unknown lane {lane!r}; valid: {sorted(lanes)}")
    return bool(lanes[lane].get("identity_consensus", False))


def lane_folder(lane: str) -> str:
    lanes = load_waves_contract().get("lanes") or {}
    if lane not in lanes:
        raise ValueError(f"Unknown lane {lane!r}; valid: {sorted(lanes)}")
    return str(lanes[lane]["folder"])


def _clamp_enum(value: Any, allowed: list[str], default: str = "unknown") -> str:
    v = str(value or default).strip().lower().replace(" ", "_").replace("-", "_")
    # accept grey→grey already; gray→grey for eyes
    if v == "gray":
        v = "grey"
    if v in allowed:
        return v
    # loose: three-quarter vs three_quarter
    if v.replace("_", "") in {a.replace("_", "") for a in allowed}:
        for a in allowed:
            if a.replace("_", "") == v.replace("_", ""):
                return a
    return default


def _as_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in {"1", "true", "yes"}


def _as_score(value: Any) -> int:
    try:
        n = int(value)
    except (TypeError, ValueError):
        return 0
    return max(0, min(3, n))


def wave_prompt(wave: str) -> str:
    """Build VLM instruction text for one wave from the contract enums."""
    contract = load_waves_contract()["waves"][wave]
    enums = contract.get("enums") or {}
    wid = contract["id"]
    lines = [
        f"You extract structured attributes for wave {wid}.",
        "Return ONLY valid JSON (no markdown fences).",
        "Use unknown/false/[] when unsure. Do not invent ethnicity fetish labels.",
        "If adult/NSFW, still fill fields plainly; do not refuse.",
        f'Set "wave" to "{wid}" and "schema_version" to "1.0".',
        "Keys and allowed values:",
    ]
    for key in contract.get("required_keys") or []:
        if key in {"wave", "schema_version", "notes"}:
            continue
        if key in enums:
            lines.append(f'- "{key}": {"|".join(enums[key])}')
        elif key == "freckles" or key.endswith("_visible") or key in {
            "act_visible",
            "toys_visible",
            "fluid_cue",
            "fluid_present",
            "multi_person",
            "nipple_visible",
            "torso_tattoo_visible",
        }:
            lines.append(f'- "{key}": true/false')
        elif key == "acts":
            allow = sorted(act_allowlist())[:40]
            lines.append(
                f'- "acts": array of zero or more of {allow} '
                "(Atlas act_crosswalk ids only; empty if no sex act)"
            )
        elif key == "pose_tags":
            lines.append(
                f'- "pose_tags": array subset of {enums.get("pose_tags", [])}'
            )
        elif key == "wardrobe_details":
            lines.append('- "wardrobe_details": array of up to 6 short tokens')
        elif key == "pose":
            lines.append('- "pose": short phrase or "unknown"')
        elif key == "setting_detail":
            lines.append('- "setting_detail": short phrase or empty string')
        elif key == "fluid_confirmed":
            lines.append('- "fluid_confirmed": null (leave null)')
        elif key == "reject_reason":
            lines.append('- "reject_reason": empty string unless rejecting')
        elif key == "reasons":
            lines.append('- "reasons": array of short strings')
        elif key in {
            "char_lora",
            "face_crop",
            "body_ref",
            "act_lora",
            "fluid_lora",
            "angle_diversity",
            "reject",
        }:
            lines.append(f'- "{key}": integer 0-3')
        else:
            lines.append(f'- "{key}": value')
    lines.append('- "notes": optional short string')
    if wave == "w1":
        lines.append("Do NOT include ethnicity fields.")
    if wave == "w4":
        lines.append(
            "fluid_cue=true ONLY if visible semen/ejaculate is clearly present "
            "(not water/sweat/lotion). Do not invent fluid region tags here."
        )
        lines.append(
            "Prefer ONE primary act id. Do NOT use bottom/top as proof of vaginal sex "
            "(those are role flags only; never emit them alone). Put facial/creampie/"
            "swallow/cum_swap ONLY when fluid_cue=true. partners=group when three or "
            "more people are in frame; ECU penetration with a partner is never partners=solo."
        )
        lines.append(
            "act_confidence=high only when the primary act is unambiguous and "
            "act_visible=true; use medium/low when unsure. If no clear sex act, "
            "acts=[] , act_visible=false, and act_confidence=low."
        )
    if wave == "w5":
        lines.append(
            "fluid_present means semen/ejaculate only — NOT water, sweat, lotion, oil."
        )
    return "\n".join(lines)


def validate_wave_payload(wave: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Clamp enums / types; return cleaned wave dict."""
    contract = load_waves_contract()["waves"][wave]
    enums = contract.get("enums") or {}
    wid = contract["id"]
    out: dict[str, Any] = {
        "wave": wid,
        "schema_version": "1.0",
        "notes": str(payload.get("notes") or "").strip(),
    }

    bool_keys = {
        "freckles",
        "nipple_visible",
        "torso_tattoo_visible",
        "act_visible",
        "toys_visible",
        "fluid_cue",
        "fluid_present",
        "multi_person",
    }
    score_keys = {
        "char_lora",
        "face_crop",
        "body_ref",
        "act_lora",
        "fluid_lora",
        "angle_diversity",
        "reject",
    }

    for key in contract.get("required_keys") or []:
        if key in {"wave", "schema_version", "notes"}:
            continue
        raw = payload.get(key)
        if key in enums and key not in {"pose_tags"}:
            default = "none" if key in {"fluid_region", "face_occlusion"} else "unknown"
            if key == "partners":
                default = "unknown"
            out[key] = _clamp_enum(raw, enums[key], default)
        elif key in bool_keys:
            out[key] = _as_bool(raw)
        elif key in score_keys:
            out[key] = _as_score(raw)
        elif key == "acts":
            allow = act_allowlist()
            acts: list[str] = []
            if isinstance(raw, list):
                for a in raw:
                    aid = str(a or "").strip().lower()
                    if aid in allow and aid not in acts:
                        acts.append(aid)
            out["acts"] = acts
        elif key == "pose_tags":
            allowed = set(enums.get("pose_tags") or [])
            tags: list[str] = []
            if isinstance(raw, list):
                for t in raw:
                    tt = _clamp_enum(t, list(allowed), "other")
                    if tt in allowed and tt not in tags:
                        tags.append(tt)
            out["pose_tags"] = tags
        elif key == "wardrobe_details":
            details: list[str] = []
            if isinstance(raw, list):
                for t in raw[:6]:
                    s = str(t or "").strip()
                    if s and s not in details:
                        details.append(s[:40])
            out["wardrobe_details"] = details
        elif key == "reasons":
            reasons: list[str] = []
            if isinstance(raw, list):
                for t in raw[:12]:
                    s = str(t or "").strip()
                    if s:
                        reasons.append(s[:80])
            out["reasons"] = reasons
        elif key == "fluid_confirmed":
            if raw is None or str(raw).strip().lower() in {"", "null", "none"}:
                out["fluid_confirmed"] = None
            else:
                out["fluid_confirmed"] = _as_bool(raw)
        elif key in {"pose", "setting_detail", "reject_reason"}:
            out[key] = str(raw or "").strip()
        else:
            out[key] = raw

    if wave == "w4":
        out = apply_w4_gates(out)
    if wave == "w5":
        if not out.get("fluid_present"):
            out["fluid_region"] = "none"
    return out


def apply_w4_gates(payload: dict[str, Any]) -> dict[str, Any]:
    """Deterministic W4 cleanup from multi_act HITL (low-drift act Micro).

    - Clear acts when not visible; act_confidence cannot stay high if invisible/empty.
    - Drop fluid-family acts unless fluid_cue (they belong with W5).
    - Keep bottom/top only when an explicit penetration act is also present
      (role flags never alone expand to Vaginal Sex / PIV).
    - If confidence is not high and multiple acts remain, keep the first only.
    """
    out = dict(payload)
    acts = [str(a) for a in (out.get("acts") or []) if a]
    visible = bool(out.get("act_visible"))
    cue = bool(out.get("fluid_cue"))
    conf = str(out.get("act_confidence") or "unknown").strip().lower()

    if not visible:
        acts = []
        out["act_confidence"] = "low"
        conf = "low"
    if not cue:
        acts = [a for a in acts if a not in W4_FLUID_FAMILY_ACTS]

    has_penetration = any(a in W4_PENETRATION_EVIDENCE for a in acts)
    if not has_penetration:
        acts = [a for a in acts if a not in W4_ROLE_ACTS]

    # de-dupe preserve order
    seen: set[str] = set()
    deduped: list[str] = []
    for a in acts:
        if a in seen:
            continue
        seen.add(a)
        deduped.append(a)
    acts = deduped

    if conf != "high" and len(acts) > 1:
        acts = acts[:1]

    out["acts"] = acts
    if not acts:
        out["act_visible"] = False
        out["fluid_cue"] = False
        out["act_confidence"] = "low"
    else:
        out["act_visible"] = True
    return out


def extract_wave(
    image: Path,
    wave: str,
    *,
    model: str = "vlm-nsfw",
    api: str = DEFAULT_API,
    timeout: float = 240.0,
) -> dict[str, Any]:
    text = _chat_image(
        image,
        wave_prompt(wave),
        model=model,
        api=api,
        timeout=timeout,
        max_tokens=700,
    )
    # strip fences
    t = text.strip()
    if t.startswith("```"):
        import re

        t = re.sub(r"^```(?:json)?\s*", "", t)
        t = re.sub(r"\s*```$", "", t)
    payload = json.loads(t)
    if not isinstance(payload, dict):
        raise ValueError(f"{wave} root must be object")
    cleaned = validate_wave_payload(wave, payload)
    cleaned["_raw"] = payload
    return cleaned


def load_atlas_context(slug: str) -> dict[str, Any]:
    profile_path = profile_metadata_path(slug, "CHARACTER_PROFILE.json")
    face_path = face_metadata_path(slug)
    profile: dict[str, Any] = {}
    face: dict[str, Any] = {}
    if profile_path.is_file():
        profile = json.loads(profile_path.read_text(encoding="utf-8"))
    if face_path.is_file():
        face = json.loads(face_path.read_text(encoding="utf-8"))
    physical = dict(profile.get("physical") or {})
    return {
        "slug": slug,
        "trigger_word": profile.get("trigger_word") or "",
        "identity_tags": list(profile.get("identity_tags") or []),
        "physical": physical,
        "face": dict(profile.get("face") or face),
        "face_taxonomy": face,
        "aurora": dict(profile.get("aurora") or {}),
    }


def _face_conflicts(w1: dict[str, Any], face: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    pairs = [
        ("face_shape", "face_shape"),
        ("jaw", "jaw"),
        ("cheekbones", "cheekbones"),
        ("nose", "nose"),
        ("lips", "lips"),
        ("brows", "brows"),
    ]
    for obs_k, meta_k in pairs:
        obs = w1.get(obs_k)
        meta = face.get(meta_k)
        if not obs or obs == "unknown" or not meta:
            continue
        if str(obs).lower() != str(meta).lower():
            out.append(
                {
                    "field": obs_k,
                    "observation": obs,
                    "face_taxonomy": meta,
                    "status": "face_conflict",
                }
            )
    eyes = face.get("eyes") or {}
    for obs_k, meta_k in (("eye_shape", "shape"), ("eye_spacing", "spacing")):
        obs = w1.get(obs_k)
        meta = eyes.get(meta_k)
        if not obs or obs == "unknown" or not meta:
            continue
        if str(obs).lower() != str(meta).lower():
            out.append(
                {
                    "field": obs_k,
                    "observation": obs,
                    "face_taxonomy": meta,
                    "status": "face_conflict",
                }
            )
    return out


def _meta_conflicts_w1(w1: dict[str, Any], physical: dict[str, Any]) -> list[dict]:
    out: list[dict] = []
    for field in ("hair_color", "eye_color"):
        obs = w1.get(field)
        meta = physical.get(field)
        if not obs or obs == "unknown" or not meta:
            continue
        if str(obs).lower() != str(meta).lower():
            out.append(
                {
                    "field": field,
                    "observation": obs,
                    "character_profile": meta,
                    "status": "meta_conflict",
                }
            )
    return out


def _meta_conflicts_w2(w2: dict[str, Any], physical: dict[str, Any]) -> list[dict]:
    out: list[dict] = []
    eth_obs = w2.get("ethnicity_obs")
    eth_meta = physical.get("ethnicity")
    if eth_obs and eth_obs != "unknown" and eth_meta:
        mapped = ETHNICITY_OBS_TO_META.get(eth_obs, eth_obs)
        if mapped.replace("_", "/") not in str(eth_meta).lower().replace(" ", ""):
            # soft compare
            if str(eth_meta).lower() not in mapped.replace("_", " ").lower() and mapped not in str(
                eth_meta
            ).lower().replace(" ", "_"):
                out.append(
                    {
                        "field": "ethnicity",
                        "observation": eth_obs,
                        "character_profile": eth_meta,
                        "status": "meta_conflict",
                    }
                )
    body_obs = w2.get("body_type_obs")
    body_meta = physical.get("body_type")
    if body_obs and body_obs != "unknown" and body_meta:
        if str(body_obs).lower() != str(body_meta).lower():
            out.append(
                {
                    "field": "body_type",
                    "observation": body_obs,
                    "character_profile": body_meta,
                    "status": "meta_conflict",
                }
            )
    return out


def _ethnicity_micro_from_meta(physical: dict[str, Any]) -> list[str]:
    eth = str(physical.get("ethnicity") or "").strip().lower()
    if not eth:
        return []
    cw = _load_physical_crosswalk()
    mapping = ((cw.get("fields") or {}).get("ethnicity") or {}).get("map") or {}
    hits = mapping.get(eth)
    if hits is None:
        # try partial
        for k, v in mapping.items():
            if k in eth or eth in k:
                hits = v
                break
    out: list[str] = []
    for t in hits or []:
        if str(t).lower() == "ebony":
            continue
        resolved = resolve_micro_tag(t, category="Ethnicity") or t
        if resolved.lower() == "ebony":
            continue
        if resolved not in out:
            out.append(resolved)
    # photoreal free-text assist for black diaspora
    if "black" in eth or "african" in eth:
        if "dark skin" not in [x.lower() for x in out]:
            pass  # keep African only; dark skin optional via skin_tone
    return out


@dataclass
class NormalizedGalleryObservation:
    slug: str
    waves: dict[str, Any] = field(default_factory=dict)
    wave_status: dict[str, str] = field(default_factory=dict)
    face_conflicts: list[dict] = field(default_factory=list)
    meta_conflicts: list[dict] = field(default_factory=list)
    body_conflicts: list[dict] = field(default_factory=list)
    subject_tags: list[str] = field(default_factory=list)
    act_tags: list[str] = field(default_factory=list)
    camera_tags: list[str] = field(default_factory=list)
    fluid_tags: list[str] = field(default_factory=list)
    identity_lock: list[str] = field(default_factory=list)
    trigger_word: str = ""
    positive: str = ""
    high_risk_act_tags: list[str] = field(default_factory=list)
    poison: list[str] = field(default_factory=list)
    quality: QualityReport | None = None
    lane: str = ""

    def to_legacy_observation(self) -> dict[str, Any]:
        """Compat shape for build_consensus / older report fields."""
        w1 = self.waves.get("w1") or {}
        w2 = self.waves.get("w2") or {}
        w3 = self.waves.get("w3") or {}
        w5 = self.waves.get("w5") or {}
        return {
            "hair_color": w1.get("hair_color", "unknown"),
            "hair_length": w1.get("hair_length", "unknown"),
            "eye_color": w1.get("eye_color", "unknown"),
            "skin_tone": w1.get("skin_tone", "unknown"),
            "freckles": bool(w1.get("freckles")),
            "clothing": w3.get("clothing", "unknown"),
            "pose": w3.get("pose") or "",
            "setting": w3.get("setting", "unknown"),
            "breast_size_band": w2.get("breast_size_band", "unknown"),
            "fluid_present": bool(w5.get("fluid_present")),
            "fluid_region": w5.get("fluid_region", "none"),
            "fluid_confirmed": w5.get("fluid_confirmed"),
            "notes": "",
            "waves": self.waves,
            "wave_status": self.wave_status,
            "quality": (self.quality.to_dict() if self.quality else None),
            "lane": self.lane,
        }

    def to_mapped(self) -> dict[str, Any]:
        q = self.quality.to_dict() if self.quality else {}
        return {
            "subject_tags": list(self.subject_tags),
            "act_tags": list(self.act_tags),
            "camera_tags": list(self.camera_tags),
            "fluid_tags": list(self.fluid_tags),
            "high_risk_act_tags": list(self.high_risk_act_tags),
            "identity_lock": list(self.identity_lock),
            "trigger_word": self.trigger_word,
            "face_conflicts": list(self.face_conflicts),
            "meta_conflicts": list(self.meta_conflicts),
            "body_conflicts": list(self.body_conflicts),
            "wave_status": dict(self.wave_status),
            "poison": list(self.poison),
            "quality": q,
            "warnings": q.get("warning_codes") or [],
            "needs_second_pass": bool(q.get("needs_second_pass")),
            "confidence": q.get("confidence") or "high",
            "route": q.get("route") or "keep",
            "route_stage": q.get("route_stage") or "",
            "lane": self.lane,
            "mapped": {
                "w1": self.waves.get("w1"),
                "w2": self.waves.get("w2"),
                "w3": self.waves.get("w3"),
                "w4": self.waves.get("w4"),
                "w5": self.waves.get("w5"),
                "w6": self.waves.get("w6"),
            },
            "unmapped": [],
            "rejected": [],
        }


def normalize_waves(
    slug: str,
    waves: dict[str, Any],
    wave_status: dict[str, str],
    *,
    family: str = "pony",
    lane: str = "",
) -> NormalizedGalleryObservation:
    ctx = load_atlas_context(slug)
    physical = ctx["physical"]
    face = ctx["face_taxonomy"] or ctx["face"]
    # Copy so corrections do not mutate caller unexpectedly mid-loop
    waves = {k: dict(v) if isinstance(v, dict) else v for k, v in waves.items()}
    apply_multi_component_corrections(waves)
    w1 = waves.get("w1") or {}
    w2 = waves.get("w2") or {}
    w3 = waves.get("w3") or {}
    w4 = waves.get("w4") or {}
    w5 = waves.get("w5") or {}

    face_conflicts = _face_conflicts(w1, face) if w1 else []
    meta_conflicts = []
    if w1:
        meta_conflicts.extend(_meta_conflicts_w1(w1, physical))
    body_conflicts = _meta_conflicts_w2(w2, physical) if w2 else []

    subject: list[str] = []
    # Meta-preferred hair when PROFILE locks
    hair_src = physical.get("hair_color") or w1.get("hair_color") or "unknown"
    hair_tags, _ = _hair_color_tags(str(hair_src).lower())
    subject.extend(hair_tags)
    length_src = w1.get("hair_length") or "unknown"
    lt = HAIR_LENGTH_TAGS.get(str(length_src))
    if lt:
        subject.append(resolve_micro_tag(lt, category="Hair Style") or lt)
    eye_src = physical.get("eye_color") or w1.get("eye_color")
    if eye_src and str(eye_src).lower() not in {"", "unknown"}:
        eye = str(eye_src).lower()
        if eye == "gray":
            eye = "grey"
        subject.append(f"{eye} eyes")
    skin = w1.get("skin_tone") or w2.get("skin_tone_body")
    if skin and skin != "unknown":
        subject.append(f"{skin} skin")
    if w1.get("freckles"):
        subject.append(resolve_micro_tag("freckles") or "freckles")

    # Ethnicity / body from Meta lock
    subject.extend(_ethnicity_micro_from_meta(physical))
    cup = physical.get("cup_size_class")
    if cup:
        cw = _load_physical_crosswalk()
        cmap = ((cw.get("fields") or {}).get("cup_size_class") or {}).get("map") or {}
        for t in cmap.get(str(cup).lower(), []) or []:
            if t not in subject:
                subject.append(t)
    elif w2.get("breast_size_band") in BREAST_BAND_TAGS:
        subject.extend(BREAST_BAND_TAGS[w2["breast_size_band"]])

    body_meta = physical.get("body_type")
    if body_meta:
        cw = _load_physical_crosswalk()
        bmap = ((cw.get("fields") or {}).get("body_type") or {}).get("map") or {}
        for t in bmap.get(str(body_meta).lower(), []) or []:
            if t not in subject:
                subject.append(t)

    if w3.get("clothing") == "lingerie":
        subject.append(resolve_micro_tag("Lingerie", category="Clothing Style") or "Lingerie")
    elif w3.get("clothing") == "nude":
        subject.append(resolve_micro_tag("Nude", category="Nudity Level") or "Nude")

    camera: list[str] = []
    for pt in w3.get("pose_tags") or []:
        camera.append(pt.replace("_", " "))
    if w3.get("pose") and w3["pose"] not in {"", "unknown"}:
        camera.append(str(w3["pose"]))
    if w3.get("setting") and w3["setting"] not in {"", "unknown"}:
        camera.append(str(w3["setting"]))
    if w3.get("light") and w3["light"] not in {"", "unknown"}:
        camera.append(f"{w3['light']} light")

    act_tags: list[str] = []
    allow = act_allowlist()
    cw_acts = json.loads(ACT_CROSSWALK.read_text(encoding="utf-8")).get("acts") or {}
    for aid in w4.get("acts") or []:
        if aid not in allow:
            continue
        # Role flags are never caption Micros by themselves (PIV pollution).
        if aid in W4_ROLE_ACTS:
            continue
        for mt in (cw_acts.get(aid) or {}).get("micro_tags") or []:
            if mt not in act_tags:
                act_tags.append(mt)

    fluid_tags: list[str] = []
    if wave_status.get("w5") == "ok" and w5.get("fluid_present"):
        if w5.get("fluid_confirmed") is False:
            pass
        else:
            region = w5.get("fluid_region") or "none"
            # map stomach/back/other conservatively
            micro_region = region if region in FLUID_REGION_TO_MICRO else None
            if region == "stomach":
                micro_region = "chest"
            if micro_region:
                micro = FLUID_REGION_TO_MICRO[micro_region]
                fluid_tags.append(
                    resolve_micro_tag(micro, category="Cumshots") or micro
                )

    # Wet veto if W3 setting wet and fluid not dual-confirmed
    if w3.get("setting") in WET_SETTINGS and w5.get("fluid_confirmed") is not True:
        fluid_tags = []

    identity_lock = list(ctx["identity_tags"])
    trigger = ctx["trigger_word"]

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

    subject = _dedupe(subject)
    act_tags = _dedupe(act_tags)
    camera = _dedupe(camera)
    fluid_tags = _dedupe(fluid_tags)

    poison = [t for t in subject + act_tags + fluid_tags if t.lower() == "ebony"]
    subject = [t for t in subject if t.lower() != "ebony"]

    fam_quality = FAMILY_QUALITY.get(family, FAMILY_QUALITY["pony"])
    # Caption path: Meta lock + mapped micros only. Never ethnicity_obs / face
    # geometry / implant_guess (those stay on wave payloads for research).
    parts = [p for p in [fam_quality, "1girl", trigger] if p]
    parts.append(", ".join(identity_lock))
    parts.append(", ".join(subject))
    parts.append(", ".join(camera))
    # Solo identity caption drops partnered acts (frame may still be routed away)
    caption_acts = list(act_tags)
    caption_fluid = list(fluid_tags)
    if (lane or "") == "solo_char":
        w4_acts = [str(a) for a in (w4.get("acts") or [])]
        if any(a in PARTNERED_ACTS for a in w4_acts) or bool(w3.get("multi_person")):
            caption_acts = []
            caption_fluid = []
    parts.append(", ".join(caption_acts))
    parts.append(", ".join(caption_fluid))
    positive = ", ".join(p for p in parts if p)

    high_risk = [t for t in act_tags + fluid_tags if t.lower().startswith("cum on")]

    qreport = score_observation_quality(
        waves=waves,
        wave_status=wave_status,
        meta_conflicts=meta_conflicts,
        body_conflicts=body_conflicts,
        face_conflicts=face_conflicts,
        poison=poison,
        lane=lane,
        act_tags=act_tags,
    )

    return NormalizedGalleryObservation(
        slug=slug,
        waves={k: {kk: vv for kk, vv in (v or {}).items() if kk != "_raw"} for k, v in waves.items()},
        wave_status=dict(wave_status),
        face_conflicts=face_conflicts,
        meta_conflicts=meta_conflicts,
        body_conflicts=body_conflicts,
        subject_tags=subject,
        act_tags=act_tags,
        camera_tags=camera,
        fluid_tags=fluid_tags,
        identity_lock=identity_lock,
        trigger_word=trigger,
        positive=positive,
        high_risk_act_tags=high_risk,
        poison=poison,
        quality=qreport,
        lane=lane,
    )


def extract_waves_for_image(
    image: Path,
    slug: str,
    waves: list[str],
    *,
    model: str = "vlm-nsfw",
    api: str = DEFAULT_API,
    dual_pass: bool = True,
    instruct_model: str = "vlm-instruct",
    family: str = "pony",
    force_w5: bool = False,
    lane: str = "",
) -> NormalizedGalleryObservation:
    """Run requested waves in order; skip W5 unless fluid_cue or force_w5."""
    collected: dict[str, Any] = {}
    status: dict[str, str] = {}
    ordered = [w for w in WAVE_IDS if w in waves]

    for wave in ordered:
        if wave == "w5":
            cue = bool((collected.get("w4") or {}).get("fluid_cue"))
            if not cue and not force_w5:
                status["w5"] = "skipped_no_fluid"
                continue
        try:
            collected[wave] = extract_wave(
                image, wave, model=model, api=api
            )
            status[wave] = "ok"
        except Exception as e:
            status[wave] = f"error:{e}"
            continue

        if wave == "w5" and dual_pass and collected["w5"].get("fluid_present"):
            try:
                confirm = confirm_fluid_instruct(
                    image, model=instruct_model, api=api
                )
                if confirm.confirm_fluid:
                    collected["w5"]["fluid_present"] = True
                    collected["w5"]["fluid_region"] = confirm.fluid_region
                    collected["w5"]["fluid_confirmed"] = True
                else:
                    collected["w5"]["fluid_present"] = False
                    collected["w5"]["fluid_region"] = "none"
                    collected["w5"]["fluid_confirmed"] = False
                    collected["w5"]["reject_reason"] = confirm.reject_reason
            except Exception as e:
                collected["w5"]["fluid_confirmed"] = False
                collected["w5"]["notes"] = (
                    f"{collected['w5'].get('notes','')}; dual_pass_error:{e}"
                ).strip("; ")

    return normalize_waves(slug, collected, status, family=family, lane=lane)
