"""Academic ptosis readings for one still.

Each reading keeps the published measure's name, population, and unit.
A photo column is not a Regnault grade, and it is not the Mallucci survey.
The inframammary fold is not detected, so the grade stays abstained.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import hang_ptosis_score as score

PUBLISHED = (
    {
        "measure": "ptosis_grade",
        "source": "Regnault 1976",
        "citation": "Regnault P. Breast ptosis. Definition and treatment. Clin Plast Surg. 1976;3(2):193-203.",
        "population": "a clinical definition, not a sampled mean",
        "unit": "ordinal position of the nipple",
        "landmark": "nipple against the inframammary fold and the lowest breast contour",
        "levels": {
            "pseudoptosis": "nipple above the fold, gland below the fold",
            "grade_1": "nipple at the fold",
            "grade_2": "nipple below the fold and above the lowest contour",
            "grade_3": "nipple at the lowest contour and below the fold",
        },
    },
    {
        "measure": "upper_to_lower_pole",
        "source": "Mallucci and Branford 2011",
        "citation": "Mallucci P, Branford OA. Concepts in aesthetic breast dimensions. J Plast Reconstr Aesthet Surg. 2012;65(1):29-35.",
        "population": "100 topless models chosen by magazine editors",
        "unit": "percent of the breast above the nipple line : percent below",
        "reported_pattern": "45:55",
        "landmark": "nipple line on a breast photograph",
        "note": "a pattern in that selected set, not a mean of unselected women",
    },
    {
        "measure": "nipple_angle",
        "source": "Mallucci and Branford 2011",
        "citation": "Mallucci P, Branford OA. Concepts in aesthetic breast dimensions. J Plast Reconstr Aesthet Surg. 2012;65(1):29-35.",
        "population": "100 topless models chosen by magazine editors",
        "unit": "degrees upward from the nipple line",
        "reported_pattern": "about 20 degrees up",
        "landmark": "the direction the nipple points",
        "not_this_pipeline": "upper_slope_deg",
    },
    {
        "measure": "preference_survey",
        "source": "Mallucci and Branford 2014",
        "citation": "Mallucci P, Branford OA. Population analysis of the perfect breast. Plast Reconstr Surg. 2014;134(3):436-447.",
        "population": "1315 survey respondents ranking morphed photographs",
        "unit": "preference rank",
        "reported_pattern": "45:55 ranked above 35:65, 50:50, and 55:45",
        "landmark": "none on the sitter; this is an audience rank",
    },
)


def _reading(measure: str, value, confidence: str, reason: str, unit: str, source: str) -> dict:
    reliable = value is not None and confidence in {"high", "medium"}
    return {
        "measure": measure,
        "value": value,
        "unit": unit,
        "confidence": confidence,
        "reliable": reliable,
        "reason": reason,
        "source": source,
    }


def read_still(path: Path, camera: str | None = None, anterior: str | None = None) -> dict:
    row = score.measure(path, camera_override=camera, anterior=anterior)
    poles = row.get("poles") or []
    if poles and all(pole.get("value") is not None for pole in poles):
        values = [pole["value"] for pole in poles]
        pole = _reading(
            "photo_column_upper_fraction",
            values[0] if len(values) == 1 else values,
            "medium",
            poles[0]["reason"],
            "fraction of the skin-column height above the nipple",
            "this still",
        )
    else:
        reason = "; ".join(pole.get("reason") or "no nipple" for pole in poles) or "no nipple"
        pole = _reading(
            "photo_column_upper_fraction",
            None,
            "abstained",
            reason,
            "fraction of the skin-column height above the nipple",
            "this still",
        )
    pole["sides"] = poles
    return {
        "file": path.name,
        "path": str(path),
        "camera": row.get("camera"),
        "view": row.get("view"),
        "nipples_found": row.get("nipples_found"),
        "readings": [
            _reading(
                "ptosis_grade",
                None,
                "abstained",
                "the inframammary fold is not identified, so no Regnault grade is assigned",
                "ordinal grade",
                "Regnault 1976",
            ),
            pole,
            _reading(
                "nipple_angle_deg",
                None,
                "abstained",
                "the direction the nipple points is not measured; upper_slope_deg is a different angle",
                "degrees upward from the nipple line",
                "Mallucci and Branford 2011",
            ),
            _reading(
                "upper_slope_deg",
                row.get("upper_slope_deg"),
                row.get("upper_slope_confidence") or "abstained",
                "angle of the skin edge above the nipple, from horizontal",
                "degrees from horizontal",
                "this still",
            ),
            _reading(
                "lower_curve",
                row.get("lower_curve"),
                "medium" if row.get("lower_curve") is not None else "abstained",
                "lower-contour arc length divided by its chord; not a convex-pole label",
                "arc over chord",
                "this still",
            ),
            _reading(
                "drop",
                row.get("nipple_drop"),
                "medium" if row.get("nipple_drop") is not None else "abstained",
                "nipple position as a fraction of the breast-column height; not a ptosis grade",
                "fraction of the skin column",
                "this still",
            ),
        ],
        "published": list(PUBLISHED),
    }


def render_matrix() -> str:
    lines = [
        "# Ptosis measure matrix",
        "",
        "A row is one published measure. A photo reading is listed only under its own name.",
        "",
        "| Measure | Source | Unit | Landmark |",
        "|---|---|---|---|",
    ]
    for item in PUBLISHED:
        lines.append(
            f"| `{item['measure']}` | {item['source']} | {item['unit']} | {item['landmark'] if 'landmark' in item else 'audience rank'} |"
        )
    lines.extend(
        [
            "",
            "This pipeline also records `photo_column_upper_fraction`, `upper_slope_deg`, `lower_curve`, and `drop` from the still.",
            "Those four are not Regnault grades and they are not the 45:55 survey result.",
            "The fold is not detected, so `ptosis_grade` stays abstained.",
            "The nipple's pointing direction is not detected, so `nipple_angle_deg` stays abstained.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("images", nargs="*", type=Path)
    parser.add_argument("--matrix", action="store_true")
    parser.add_argument("--camera", choices=("front", "side", "three-quarter", "rear-side"))
    parser.add_argument("--anterior", choices=("left", "right"))
    args = parser.parse_args()
    if args.matrix or not args.images:
        print(render_matrix())
    reports = [read_still(path, args.camera, args.anterior) for path in args.images]
    if reports:
        print(json.dumps(reports, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
