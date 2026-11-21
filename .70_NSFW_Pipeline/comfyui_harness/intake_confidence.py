"""Multi-source intake consensus → confidence that PROFILE should change."""
from __future__ import annotations

from typing import Any

# Tier weights for studio_credited physical Meta (IAFD primary when present).
SOURCE_WEIGHT: dict[str, float] = {
    "iafd": 1.25,
    "freeones": 1.0,
    "boobpedia": 0.75,
    "babepedia": 0.70,
}

# Stable fields: agreement is stronger evidence PROFILE is wrong (not eras).
STABLE_FIELDS = frozenset(
    {"height_cm", "eye_color", "ethnicity", "nationality", "birth_date"}
)

# Fields we score for consensus recommendations.
SCORED_FIELDS = (
    "height_cm",
    "weight_kg",
    "cup_letter",
    "cup_size_class",
    "bra_band",
    "hair_color",
    "eye_color",
    "bust_in",
    "waist_in",
    "hip_in",
)


def _canon(field: str, value: Any) -> str | None:
    if value is None or value == "":
        return None
    if field in ("height_cm", "weight_kg", "bust_in", "waist_in", "hip_in", "bra_band"):
        try:
            n = float(value)
        except (TypeError, ValueError):
            return None
        if field == "bra_band":
            return str(int(round(n)))
        if field in ("bust_in", "waist_in", "hip_in"):
            return str(int(round(n)))
        # cm/kg: one decimal
        return f"{round(n, 1):.1f}"
    s = str(value).strip().lower()
    if field == "cup_size_class":
        s = s.replace("  ", " ")
    if field == "hair_color":
        # collapse dark brown → brown for consensus? keep distinct; dark brown ≠ brown
        s = s.replace("dark ", "dark_")  # preserve then normalize spaces
        s = s.replace("_", " ")
    return s or None


def _display(field: str, canon: str) -> Any:
    if field in ("height_cm", "weight_kg"):
        return float(canon)
    if field in ("bust_in", "waist_in", "hip_in", "bra_band"):
        return int(canon)
    return canon


def consensus_confidence(
    *,
    n_sources: int,
    weight_sum: float,
    includes_iafd: bool,
    includes_freeones: bool,
    stable_field: bool,
) -> float:
    """
    P(PROFILE is wrong | multi-source consensus), given PROFILE disagrees.

    Heuristic (not calibrated ML): more agreeing sources + Tier-1 presence → higher.
    Caps at 0.95 — never claim certainty without human review.
    """
    # Base from count of agreeing intakes
    if n_sources >= 3:
        p = 0.88
    elif n_sources == 2:
        p = 0.72
    else:
        p = 0.45  # single source — weak

    # Weighted support beyond bare count
    if weight_sum >= 2.5:
        p += 0.05
    elif weight_sum >= 1.7:
        p += 0.03

    if includes_iafd:
        p += 0.06
    if includes_freeones:
        p += 0.03
    if stable_field and n_sources >= 2:
        p += 0.04  # height/eyes: agreement is reporting truth, not eras

    return round(min(0.95, p), 3)


def fill_confidence(*, n_sources: int, weight_sum: float, includes_freeones: bool) -> float:
    """Confidence to null-fill PROFILE from consensus (PROFILE currently null)."""
    if n_sources >= 3:
        p = 0.82
    elif n_sources == 2:
        p = 0.68
    else:
        p = 0.40
    if weight_sum >= 2.0:
        p += 0.05
    if includes_freeones:
        p += 0.04
    return round(min(0.92, p), 3)


def score_field(
    field: str,
    observations: dict[str, dict[str, Any]],
    *,
    profile_value: Any,
) -> dict[str, Any] | None:
    """
    observations: source_name → normalized observation dict.
    Returns recommendation or None if no multi-source signal.
    """
    votes: dict[str, list[str]] = {}
    weights: dict[str, float] = {}
    for src, obs in observations.items():
        if not obs:
            continue
        raw = obs.get(field)
        key = _canon(field, raw)
        if key is None:
            continue
        votes.setdefault(key, []).append(src)
        weights[key] = weights.get(key, 0.0) + SOURCE_WEIGHT.get(src, 0.5)

    if not votes:
        return None

    # Best consensus value
    best = max(votes.keys(), key=lambda k: (len(votes[k]), weights[k]))
    n = len(votes[best])
    w = weights[best]
    supporters = votes[best]
    if n < 2 and w < 1.5:
        return None  # need 2 intakes or one strong Tier-1 alone is not enough for PROFILE overturn

    # Single strong source never overturns PROFILE here (need 2+)
    if n < 2:
        return None

    prof_key = _canon(field, profile_value)
    includes_iafd = "iafd" in supporters
    includes_fo = "freeones" in supporters
    stable = field in STABLE_FIELDS or field == "height_cm"

    if prof_key is None:
        conf = fill_confidence(
            n_sources=n, weight_sum=w, includes_freeones=includes_fo
        )
        return {
            "field": field,
            "action": "null_fill",
            "recommended": _display(field, best),
            "profile": None,
            "agreeing_sources": supporters,
            "n_agree": n,
            "weight_sum": round(w, 3),
            "confidence": conf,
            "rationale": (
                f"{n} sources agree on {best!r} (weight {w:.2f}); PROFILE null → fill candidate"
            ),
        }

    if prof_key == best:
        return {
            "field": field,
            "action": "confirm",
            "recommended": _display(field, best),
            "profile": profile_value,
            "agreeing_sources": supporters,
            "n_agree": n,
            "weight_sum": round(w, 3),
            "confidence": round(min(0.95, 0.55 + 0.12 * n + (0.05 if includes_iafd else 0)), 3),
            "rationale": f"PROFILE already matches {n}-source consensus {best!r}",
        }

    # PROFILE differs from consensus → likely PROFILE wrong
    conf = consensus_confidence(
        n_sources=n,
        weight_sum=w,
        includes_iafd=includes_iafd,
        includes_freeones=includes_fo,
        stable_field=stable,
    )
    return {
        "field": field,
        "action": "profile_likely_wrong",
        "recommended": _display(field, best),
        "profile": profile_value,
        "agreeing_sources": supporters,
        "n_agree": n,
        "weight_sum": round(w, 3),
        "confidence": conf,
        "rationale": (
            f"{n} intakes agree on {best!r} (weight {w:.2f}) vs PROFILE {prof_key!r} — "
            f"treat PROFILE as likely wrong (p≈{conf})"
        ),
    }


def score_probe(probe: dict[str, Any]) -> dict[str, Any]:
    """Score one probe JSON payload (sources.*.normalized + PROFILE via conflicts/cups)."""
    sources = probe.get("sources") or {}
    observations: dict[str, dict] = {}
    for name, entry in sources.items():
        if entry.get("http_status") != 200 or entry.get("error"):
            continue
        n = entry.get("normalized")
        if isinstance(n, dict):
            observations[name] = n

    # Prefer live CHARACTER_PROFILE physical (profile_physical); probe conflicts are stale after merge
    profile_vals: dict[str, Any] = {}
    prof = probe.get("profile_physical") or {}
    for k in SCORED_FIELDS:
        if prof.get(k) is not None:
            profile_vals[k] = prof[k]
    cups = probe.get("cup_size_class_candidates") or {}
    if "PROFILE" in cups and "cup_size_class" not in profile_vals:
        profile_vals["cup_size_class"] = cups["PROFILE"]
    for c in probe.get("conflicts") or []:
        vals = c.get("values") or {}
        field = c.get("field")
        if field and field not in profile_vals and "PROFILE" in vals:
            profile_vals[field] = vals["PROFILE"]

    recs = []
    for field in SCORED_FIELDS:
        r = score_field(field, observations, profile_value=profile_vals.get(field))
        if r:
            recs.append(r)

    overturn = [r for r in recs if r["action"] == "profile_likely_wrong"]
    fills = [r for r in recs if r["action"] == "null_fill"]
    confirms = [r for r in recs if r["action"] == "confirm"]

    # Slug-level: max confidence among overturns
    max_overturn = max((r["confidence"] for r in overturn), default=0.0)
    return {
        "slug": probe.get("slug"),
        "n_sources_ok": len(observations),
        "sources_ok": sorted(observations.keys()),
        "recommendations": recs,
        "summary": {
            "profile_likely_wrong": len(overturn),
            "null_fill": len(fills),
            "confirm": len(confirms),
            "max_overturn_confidence": max_overturn,
            "high_confidence_overturns": [
                r for r in overturn if r["confidence"] >= 0.80
            ],
        },
    }
