"""Observation quality warnings, confidence, and isolation routes.

Records contamination / low-confidence signals so solo vs multi lanes stay clean
and second-pass frames are isolated. Never writes CHARACTER_PROFILE.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any

# Warning codes (stable ids for DB / CLI)
WARN_MULTI_COMPONENT = "multi_component"
WARN_WEAK_IDENTITY = "weak_identity"
WARN_META_ETHNICITY = "meta_ethnicity"
WARN_META_EYE = "meta_eye_color"
WARN_META_BODY = "meta_body_type"
WARN_ETHNICITY_OBS = "ethnicity_obs_untrusted"
WARN_GEOMETRY = "geometry_untrusted"
WARN_IMPLANT = "implant_overclaim"
WARN_ACT_LOW_CONF = "act_low_confidence"
WARN_ACT_PARTNER_MISMATCH = "act_partner_mismatch"
WARN_PARTNERS_UNDERCLAIM = "partners_underclaim"
WARN_FLUID_WITHOUT_PRIMARY = "fluid_without_primary_act"
WARN_POISON = "poison_tag"

PARTNERED_ACTS = frozenset(
    {
        "blowjob_only",
        "facial",
        "anal",
        "creampie",
        "swallow",
        "dap",
        "double_penetration",
        "dpp",
        "footjob",
        "hjonly",
        "ass_to_mouth",
        "cum_swap",
        "gs",
        "tap",
        "tp",
        "tpp",
    }
)

PARTNER_HINT_RE = re.compile(
    r"\b("
    r"penis|cock|dick|phallus|erection|"
    r"another (?:man|woman|person)|second (?:man|woman|person)|"
    r"threesome|duo|couple|boyfriend|husband|girlfriend|"
    r"holding (?:his|a )?penis|with a man|male partner"
    r")\b",
    re.I,
)

GROUP_HINT_RE = re.compile(
    r"\b("
    r"threesome|foursome|orgy|gangbang|trio|"
    r"three (?:people|persons|men|women|guys)|"
    r"3 (?:people|persons|men|women|guys)|"
    r"four (?:people|persons|men)|"
    r"multiple (?:men|partners|cocks)|"
    r"two men|two guys"
    r")\b",
    re.I,
)

WEAK_SETTINGS = frozenset({"outdoor", "unknown"})


@dataclass
class QualityWarning:
    code: str
    severity: str  # info | warn | isolate
    detail: str = ""


@dataclass
class QualityReport:
    warnings: list[QualityWarning] = field(default_factory=list)
    confidence: str = "high"  # high | medium | low
    needs_second_pass: bool = False
    multi_component: bool = False
    route: str = "keep"  # keep | multi_act | second_pass
    route_stage: str = ""

    def codes(self) -> list[str]:
        return [w.code for w in self.warnings]

    def to_dict(self) -> dict[str, Any]:
        return {
            "warnings": [asdict(w) for w in self.warnings],
            "warning_codes": self.codes(),
            "confidence": self.confidence,
            "needs_second_pass": self.needs_second_pass,
            "multi_component": self.multi_component,
            "route": self.route,
            "route_stage": self.route_stage,
        }


def apply_multi_component_corrections(waves: dict[str, Any]) -> list[str]:
    """Mutate w3/w4 when partner evidence is present but flags say solo.

    Returns list of correction notes (also useful as warning details).
    """
    notes: list[str] = []
    w3 = dict(waves.get("w3") or {})
    w4 = dict(waves.get("w4") or {})
    if not w3 and not w4:
        return notes

    blob = " ".join(
        [
            str(w3.get("pose") or ""),
            str(w3.get("notes") or ""),
            str(w4.get("notes") or ""),
            " ".join(str(x) for x in (w3.get("wardrobe_details") or [])),
        ]
    )
    acts = [str(a) for a in (w4.get("acts") or [])]
    hint = bool(PARTNER_HINT_RE.search(blob))
    group_hint = bool(GROUP_HINT_RE.search(blob))
    partnered_act = any(a in PARTNERED_ACTS for a in acts)
    partners = str(w4.get("partners") or "unknown")
    multi = bool(w3.get("multi_person"))

    if (hint or partnered_act or partners in {"hetero_pair", "female_pair", "group"}) and not multi:
        w3["multi_person"] = True
        notes.append("set multi_person=true from partner evidence")
    if group_hint and partners != "group":
        w4["partners"] = "group"
        notes.append("set partners=group from 3+ evidence")
    elif (hint or partnered_act) and partners == "solo":
        w4["partners"] = "hetero_pair" if "female" not in blob.lower() else "female_pair"
        if partnered_act and any(
            a in {"lesbian_only"} for a in acts
        ):
            w4["partners"] = "female_pair"
        notes.append(f"set partners={w4['partners']} (was solo)")

    if w3:
        waves["w3"] = w3
    if w4:
        waves["w4"] = w4
    return notes


def score_observation_quality(
    *,
    waves: dict[str, Any],
    wave_status: dict[str, str],
    meta_conflicts: list[dict],
    body_conflicts: list[dict],
    face_conflicts: list[dict],
    poison: list[str],
    lane: str | None = None,
    act_tags: list[str] | None = None,
) -> QualityReport:
    """Derive warnings / confidence / isolation route from a normalized obs."""
    report = QualityReport()
    w1 = waves.get("w1") or {}
    w2 = waves.get("w2") or {}
    w3 = waves.get("w3") or {}
    w4 = waves.get("w4") or {}
    w5 = waves.get("w5") or {}

    partners = str(w4.get("partners") or "unknown")
    acts = [str(a) for a in (w4.get("acts") or [])]
    multi = bool(w3.get("multi_person"))
    pose = str(w3.get("pose") or "")
    hint = bool(PARTNER_HINT_RE.search(pose)) or bool(
        PARTNER_HINT_RE.search(str(w3.get("notes") or ""))
    )
    partner_evidence = bool(
        partners in {"hetero_pair", "female_pair", "group"}
        or hint
        or any(a in PARTNERED_ACTS for a in acts)
    )
    # Partner evidence required for multi_component. Bare multi_person alone is
    # often a VLM false positive (transit / desk / phone) → second_pass instead.
    multi_component = partner_evidence
    if (
        not partner_evidence
        and partners in {"solo", "unknown"}
        and acts
        and set(acts).issubset({"masturbation_only", "anal_toy", "non_sexual"})
    ):
        multi_component = False

    report.multi_component = multi_component
    if multi_component and (lane or "") == "solo_char":
        report.warnings.append(
            QualityWarning(
                WARN_MULTI_COMPONENT,
                "isolate",
                "Partner / multi evidence on solo_char lane — route to multi_act",
            )
        )
    elif multi_component:
        report.warnings.append(
            QualityWarning(
                WARN_MULTI_COMPONENT,
                "info",
                "Multi-component frame (expected on multi_act lane)",
            )
        )

    if multi and not partner_evidence:
        report.warnings.append(
            QualityWarning(
                WARN_ACT_PARTNER_MISMATCH,
                "isolate",
                "multi_person=true without partner evidence — second_pass",
            )
        )
    elif partners == "solo" and (multi or any(a in PARTNERED_ACTS for a in acts)):
        report.warnings.append(
            QualityWarning(
                WARN_ACT_PARTNER_MISMATCH,
                "warn",
                "partners=solo contradicts multi_person or partnered acts",
            )
        )

    group_blob = " ".join(
        [
            str(w3.get("pose") or ""),
            str(w3.get("notes") or ""),
            str(w4.get("notes") or ""),
        ]
    )
    if GROUP_HINT_RE.search(group_blob) and partners != "group":
        sev = "isolate" if (lane or "") == "solo_char" else "warn"
        report.warnings.append(
            QualityWarning(
                WARN_PARTNERS_UNDERCLAIM,
                sev,
                f"group evidence but partners={partners}",
            )
        )

    face_vis = str(w1.get("face_visible") or "unknown")
    gaze = str(w1.get("gaze") or "unknown")
    setting = str(w3.get("setting") or "unknown")
    if face_vis in {"none", "obscured"} or (
        setting in WEAK_SETTINGS and gaze in {"away", "closed", "unknown"}
    ):
        report.warnings.append(
            QualityWarning(
                WARN_WEAK_IDENTITY,
                "isolate",
                f"face_visible={face_vis} setting={setting} gaze={gaze}",
            )
        )

    eth_obs = str(w2.get("ethnicity_obs") or "unknown")
    if eth_obs not in {"", "unknown"}:
        report.warnings.append(
            QualityWarning(
                WARN_ETHNICITY_OBS,
                "warn",
                f"ethnicity_obs={eth_obs} (Meta lock for caption; never PROFILE write)",
            )
        )

    if w2.get("breast_implant_guess") == "enhanced":
        report.warnings.append(
            QualityWarning(
                WARN_IMPLANT,
                "info",
                "implant_guess=enhanced — Meta cup_size_class wins",
            )
        )

    # Geometry always untrusted for PROFILE (HITL)
    if w1 and any(
        w1.get(k) not in (None, "", "unknown")
        for k in ("face_shape", "jaw", "cheekbones", "nose", "eye_shape", "brows")
    ):
        report.warnings.append(
            QualityWarning(
                WARN_GEOMETRY,
                "info",
                "face geometry filled — research only, not PROFILE",
            )
        )

    for c in meta_conflicts + body_conflicts:
        field = str(c.get("field") or "")
        if field == "ethnicity":
            report.warnings.append(
                QualityWarning(WARN_META_ETHNICITY, "warn", str(c))
            )
        elif field == "eye_color":
            report.warnings.append(QualityWarning(WARN_META_EYE, "warn", str(c)))
        elif field in {"body_type", "breast_size_band"}:
            report.warnings.append(QualityWarning(WARN_META_BODY, "info", str(c)))

    conf = str(w4.get("act_confidence") or "unknown")
    if acts and conf in {"low", "medium", "unknown"}:
        report.warnings.append(
            QualityWarning(
                WARN_ACT_LOW_CONF,
                "warn",
                f"acts={acts} act_confidence={conf}",
            )
        )

    if wave_status.get("w5") == "ok" and w5.get("fluid_present") and not acts:
        report.warnings.append(
            QualityWarning(
                WARN_FLUID_WITHOUT_PRIMARY,
                "isolate",
                "W5 fluid without primary W4 act",
            )
        )

    if poison:
        report.warnings.append(
            QualityWarning(WARN_POISON, "isolate", f"poison={poison}")
        )

    severities = {w.severity for w in report.warnings}
    isolate_codes = {
        w.code
        for w in report.warnings
        if w.severity == "isolate"
    }
    # Warnings (ethnicity_obs, meta eye, act medium conf) are always recorded;
    # isolation is only for isolate-severity / solo multi-component / weak id.
    if "isolate" in severities or (
        report.multi_component and (lane or "") == "solo_char"
    ):
        report.confidence = "low"
        report.needs_second_pass = True
    elif "warn" in severities:
        report.confidence = "medium"
        report.needs_second_pass = False
    else:
        report.confidence = "high"
        report.needs_second_pass = False

    # Routing (move only when quarantine is required)
    if (lane or "") == "solo_char" and report.multi_component:
        report.route = "multi_act"
        report.route_stage = "31_wave_multi_act"
        report.needs_second_pass = True
        report.confidence = "low"
    elif (
        WARN_ACT_PARTNER_MISMATCH in isolate_codes
        or WARN_WEAK_IDENTITY in isolate_codes
        or WARN_PARTNERS_UNDERCLAIM in isolate_codes
    ):
        report.route = "second_pass"
        report.route_stage = "32_second_pass"
        report.needs_second_pass = True
        report.confidence = "low"
    elif WARN_POISON in isolate_codes or WARN_FLUID_WITHOUT_PRIMARY in isolate_codes:
        report.route = "second_pass"
        report.route_stage = "32_second_pass"
        report.needs_second_pass = True
    elif report.needs_second_pass:
        report.route = "second_pass"
        report.route_stage = "32_second_pass"
    else:
        report.route = "keep"
        report.route_stage = ""

    _ = act_tags  # reserved for future Micro-level checks
    _ = face_conflicts
    return report
