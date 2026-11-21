"""VLM structured observation extract (LM Studio) — provisional drafts only."""
from __future__ import annotations

import base64
import json
import re
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

DEFAULT_API = "http://127.0.0.1:1234/v1/chat/completions"

CLOTHING = frozenset({"clothed", "lingerie", "nude"})
BREAST_BANDS = frozenset({"small", "medium", "large", "huge", "unknown"})
FLUID_REGIONS = frozenset({"face", "chest", "genital", "none"})
SETTINGS = frozenset(
    {"indoor", "outdoor", "bath", "pool", "shower", "bed", "unknown", ""}
)
WET_SETTINGS = frozenset({"bath", "pool", "shower"})
HAIR_COLORS = frozenset(
    {"brown", "blonde", "black", "red", "auburn", "unknown", ""}
)
HAIR_LENGTHS = frozenset({"long", "short", "medium", "unknown", ""})
SKIN_TONES = frozenset(
    {"fair", "light", "medium", "olive", "tan", "dark", "unknown", ""}
)
WET_TOKENS = (
    "bath",
    "bathtub",
    "shower",
    "pool",
    "swimming",
    "jacuzzi",
    "hot tub",
    "underwater",
    "wet skin",
    "soapy",
    "bubbles",
)

EXTRACT_PROMPT = """You extract structured attributes from an image for a local image-generation taxonomy.
Return ONLY valid JSON (no markdown fences) with exactly these keys:
{
  "hair_color": "brown|blonde|black|red|auburn|unknown",
  "hair_length": "long|short|medium|unknown",
  "eye_color": "brown|blue|green|hazel|grey|gray|unknown",
  "skin_tone": "fair|light|medium|olive|tan|dark|unknown",
  "freckles": true/false,
  "clothing": "clothed|lingerie|nude",
  "pose": "<short pose phrase, e.g. standing frontal|sitting on bed|all fours|leaning>",
  "setting": "indoor|outdoor|bath|pool|shower|bed|unknown",
  "breast_size_band": "small|medium|large|huge|unknown",
  "fluid_present": true/false,
  "fluid_region": "face|chest|genital|none",
  "notes": "<optional one short sentence; never required>"
}
Rules:
- Describe what is visible. Do not invent ethnicity labels.
- If adult/NSFW, still fill fields plainly; do not refuse.
- Use "unknown" / false / "none" when unsure.
- breast_size_band is a coarse band only (not cup letters).
- setting=bath/pool/shower when the scene is clearly that environment.
- fluid_present means visible semen/ejaculate only — NOT water, sweat, lotion, oil, or wet skin.
- If wet from pool/bath/rain but no semen, fluid_present=false and fluid_region=none.
"""

FLUID_CONFIRM_PROMPT = """Look at this image. Answer ONLY JSON (no markdown):
{
  "confirm_fluid": true/false,
  "fluid_region": "face|chest|genital|none",
  "reject_reason": "<short reason if confirm_fluid is false, else empty>"
}
confirm_fluid=true ONLY if visible semen/ejaculate is clearly present.
Water, sweat, lotion, oil, soap, or wet skin alone must be confirm_fluid=false.
"""


@dataclass
class VisionObservation:
    hair_color: str = "unknown"
    hair_length: str = "unknown"
    eye_color: str = "unknown"
    skin_tone: str = "unknown"
    freckles: bool = False
    clothing: str = "unknown"
    pose: str = ""
    setting: str = "unknown"
    breast_size_band: str = "unknown"
    fluid_present: bool = False
    fluid_region: str = "none"
    fluid_confirmed: bool | None = None
    notes: str = ""
    raw: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d.pop("raw", None)
        return d


@dataclass
class FluidConfirmResult:
    confirm_fluid: bool
    fluid_region: str = "none"
    reject_reason: str = ""
    raw: dict[str, Any] = field(default_factory=dict)


def _strip_fences(text: str) -> str:
    t = (text or "").strip()
    if t.startswith("```"):
        t = re.sub(r"^```(?:json)?\s*", "", t)
        t = re.sub(r"\s*```$", "", t)
    return t.strip()


def parse_observation_json(text: str, *, apply_veto: bool = True) -> VisionObservation:
    """Parse and validate model JSON into VisionObservation. Raises ValueError."""
    payload = json.loads(_strip_fences(text))
    if not isinstance(payload, dict):
        raise ValueError("observation root must be an object")
    return observation_from_dict(payload, apply_veto=apply_veto)


def is_wet_context(obs: VisionObservation) -> bool:
    if obs.setting in WET_SETTINGS:
        return True
    blob = f"{obs.pose} {obs.notes}".lower()
    return any(tok in blob for tok in WET_TOKENS)


def apply_wet_fluid_veto(
    obs: VisionObservation,
    *,
    dual_pass_confirmed: bool | None = None,
) -> VisionObservation:
    """Clear fluid in wet contexts unless Instruct dual-pass confirmed semen."""
    if not obs.fluid_present:
        obs.fluid_region = "none"
        return obs
    if is_wet_context(obs) and dual_pass_confirmed is not True:
        obs.fluid_present = False
        obs.fluid_region = "none"
        obs.fluid_confirmed = False
        note = "fluid_veto:wet_setting_or_tokens"
        if obs.notes:
            if note not in obs.notes:
                obs.notes = f"{obs.notes}; {note}"
        else:
            obs.notes = note
    elif dual_pass_confirmed is True:
        obs.fluid_confirmed = True
    elif dual_pass_confirmed is False:
        obs.fluid_present = False
        obs.fluid_region = "none"
        obs.fluid_confirmed = False
    return obs


def observation_from_dict(
    payload: dict[str, Any],
    *,
    apply_veto: bool = True,
) -> VisionObservation:
    hair_color = str(payload.get("hair_color") or "unknown").strip().lower()
    hair_length = str(payload.get("hair_length") or "unknown").strip().lower()
    eye_color = str(payload.get("eye_color") or "unknown").strip().lower()
    skin_tone = str(payload.get("skin_tone") or "unknown").strip().lower()
    clothing = str(payload.get("clothing") or "unknown").strip().lower()
    breast = str(payload.get("breast_size_band") or "unknown").strip().lower()
    fluid_region = str(payload.get("fluid_region") or "none").strip().lower()
    setting = str(payload.get("setting") or "unknown").strip().lower()
    pose = str(payload.get("pose") or "").strip()
    notes = str(payload.get("notes") or "").strip()

    freckles = payload.get("freckles", False)
    if not isinstance(freckles, bool):
        freckles = str(freckles).strip().lower() in {"1", "true", "yes"}

    fluid_present = payload.get("fluid_present", False)
    if not isinstance(fluid_present, bool):
        fluid_present = str(fluid_present).strip().lower() in {"1", "true", "yes"}

    fluid_confirmed = payload.get("fluid_confirmed", None)
    if fluid_confirmed is not None and not isinstance(fluid_confirmed, bool):
        fluid_confirmed = str(fluid_confirmed).strip().lower() in {"1", "true", "yes"}

    if hair_color not in HAIR_COLORS:
        hair_color = "unknown"
    if hair_length not in HAIR_LENGTHS:
        hair_length = "unknown"
    if skin_tone not in SKIN_TONES:
        skin_tone = "unknown"
    if clothing not in CLOTHING and clothing != "unknown":
        clothing = "unknown"
    if breast not in BREAST_BANDS:
        breast = "unknown"
    if setting not in SETTINGS:
        setting = "unknown"
    if fluid_region not in FLUID_REGIONS:
        fluid_region = "none"
    if not fluid_present:
        fluid_region = "none"

    obs = VisionObservation(
        hair_color=hair_color,
        hair_length=hair_length,
        eye_color=eye_color if eye_color else "unknown",
        skin_tone=skin_tone,
        freckles=freckles,
        clothing=clothing,
        pose=pose,
        setting=setting,
        breast_size_band=breast,
        fluid_present=fluid_present,
        fluid_region=fluid_region,
        fluid_confirmed=fluid_confirmed,
        notes=notes,
        raw=dict(payload),
    )
    if not apply_veto or fluid_confirmed is True:
        return obs
    return apply_wet_fluid_veto(obs, dual_pass_confirmed=fluid_confirmed)


def _mime_for(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in {".jpg", ".jpeg"}:
        return "image/jpeg"
    if ext == ".webp":
        return "image/webp"
    return "image/png"


def _chat_image(
    image: Path,
    prompt: str,
    *,
    model: str,
    api: str,
    timeout: float,
    max_tokens: int = 500,
    temperature: float = 0.1,
    response_schema: dict[str, Any] | None = None,
) -> str:
    data = base64.b64encode(image.read_bytes()).decode("ascii")
    payload = {
        "model": model,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:{_mime_for(image)};base64,{data}"
                        },
                    },
                ],
            }
        ],
    }
    if response_schema is not None:
        payload["response_format"] = {
            "type": "json_schema",
            "json_schema": {
                "name": "atlas_image_observation",
                "strict": True,
                "schema": response_schema,
            },
        }
    req = urllib.request.Request(
        api,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.URLError as e:
        raise RuntimeError(f"LM Studio API error: {e}") from e
    return body["choices"][0]["message"]["content"]


def parse_fluid_confirm_json(text: str) -> FluidConfirmResult:
    payload = json.loads(_strip_fences(text))
    if not isinstance(payload, dict):
        raise ValueError("fluid confirm root must be an object")
    confirm = payload.get("confirm_fluid", False)
    if not isinstance(confirm, bool):
        confirm = str(confirm).strip().lower() in {"1", "true", "yes"}
    region = str(payload.get("fluid_region") or "none").strip().lower()
    if region not in FLUID_REGIONS:
        region = "none"
    if not confirm:
        region = "none"
    return FluidConfirmResult(
        confirm_fluid=confirm,
        fluid_region=region,
        reject_reason=str(payload.get("reject_reason") or "").strip(),
        raw=dict(payload),
    )


def confirm_fluid_instruct(
    image: Path,
    *,
    model: str = "vlm-instruct",
    api: str = DEFAULT_API,
    timeout: float = 240.0,
) -> FluidConfirmResult:
    text = _chat_image(
        image,
        FLUID_CONFIRM_PROMPT,
        model=model,
        api=api,
        timeout=timeout,
        max_tokens=200,
    )
    return parse_fluid_confirm_json(text)


def extract_observation(
    image: Path,
    *,
    model: str = "vlm-nsfw",
    api: str = DEFAULT_API,
    timeout: float = 240.0,
    dual_pass: bool = False,
    instruct_model: str = "vlm-instruct",
) -> VisionObservation:
    """Call LM Studio with EXTRACT_PROMPT; optional Instruct fluid confirm."""
    text = _chat_image(
        image, EXTRACT_PROMPT, model=model, api=api, timeout=timeout
    )
    obs = parse_observation_json(text, apply_veto=False)
    claimed_fluid = obs.fluid_present

    if dual_pass and claimed_fluid:
        confirm = confirm_fluid_instruct(
            image, model=instruct_model, api=api, timeout=timeout
        )
        if confirm.confirm_fluid:
            obs.fluid_present = True
            obs.fluid_region = confirm.fluid_region
            obs.fluid_confirmed = True
            return obs
        obs.fluid_present = False
        obs.fluid_region = "none"
        obs.fluid_confirmed = False
        reason = confirm.reject_reason or "instruct_rejected"
        note = f"fluid_dual_pass_reject:{reason}"
        obs.notes = f"{obs.notes}; {note}".strip("; ").strip()
        return obs

    # No dual-pass (or no fluid claim): wet-context veto clears water FPs.
    return apply_wet_fluid_veto(obs, dual_pass_confirmed=obs.fluid_confirmed)
