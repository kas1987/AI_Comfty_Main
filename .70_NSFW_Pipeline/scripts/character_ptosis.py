"""Measure hang on a character's own stills, then optionally audit with the VLM.

The filename is not a camera. A profile skin box with one nipple becomes a side
view, using whichever half held the nipple. Two nipples and a pose yaw within
15 degrees become a front view. Other frames keep their measurements and leave
the camera unspecified. Results are written outside the Atlas folders.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import hang_ptosis_score as score

ATLAS = Path(r"D:\.101_Persona_Metadata_Atlas\.01_Active_Atlas_Profiles")
OUT = Path(
    r"D:\.000_AI_Studio_Lib\media\.01_StudioShoot\NSFW\.15_Model_Lab"
    r"\krea2_xy\.01_Hang_analysis\.03_v3\profiles\character_images"
)
EXTS = {".jpg", ".jpeg", ".png", ".webp"}
SLUGS = ("kira_queen", "lolly_gartner", "kay_lovely", "kay_lovely_2")


def still_root(slug: str) -> Path | None:
    profile = ATLAS / slug
    if not profile.is_dir():
        return None
    stage = profile / "media" / "images" / "stages" / "10_dup_clean"
    pornpics = profile / "media" / "images" / "sources" / "pornpics"
    if stage.is_dir() and any(p.suffix.lower() in EXTS for p in stage.iterdir()):
        return stage
    if pornpics.is_dir():
        return pornpics
    return None


def list_stills(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in EXTS)


def derive(path: Path) -> dict:
    row = score.measure(path)
    if row.get("camera") is not None or row.get("status") == "no_skin":
        row["camera_source"] = "filename" if row.get("camera") else "unspecified"
        return row
    nipples = row.get("nipples_found") or 0
    yaw = row.get("yaw_deg")
    if row.get("view") == "profile" and nipples == 1 and row.get("anterior") in {"left", "right"}:
        derived = score.measure(path, camera_override="side", anterior=row["anterior"])
        derived["camera_source"] = "derived_side"
        return derived
    if row.get("view") == "two_breast" and nipples >= 2 and yaw is not None and abs(yaw) <= 15:
        derived = score.measure(path, camera_override="front")
        derived["camera_source"] = "derived_front"
        return derived
    row["camera_source"] = "unspecified"
    return row


def median(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return round(ordered[mid], 3)
    return round((ordered[mid - 1] + ordered[mid]) / 2, 3)


def summarize(rows: list[dict]) -> dict:
    by_camera: dict[str, dict] = {}
    for camera in ("front", "side", "unspecified"):
        cells = [row for row in rows if (row.get("camera") or "unspecified") == camera]
        if not cells:
            continue
        kept = [row for row in cells if row.get("status") not in {"rejected_blur", "no_skin"}]
        committed = [row for row in kept if row.get("status") == "committed"]

        def pack(name: str, source: list[dict]) -> dict:
            values = [row[name] for row in source if row.get(name) is not None]
            return {"n": len(values), "median": median(values)}

        by_camera[camera] = {
            "frames": len(cells),
            "status": {},
            "drop": pack("nipple_drop", kept),
            "committed_drop": pack("nipple_drop", committed),
            "upper_slope_deg": pack("upper_slope_deg", [row for row in kept if row.get("upper_slope_confidence") in {"high", "medium"}]),
            "asymmetry": pack("asymmetry", kept),
        }
        counts: dict[str, int] = {}
        for row in cells:
            counts[row.get("status") or "missing"] = counts.get(row.get("status") or "missing", 0) + 1
        by_camera[camera]["status"] = counts
    supported = [
        row for row in rows
        if isinstance(row.get("vlm"), dict)
        and row["vlm"].get("gravity_state") == "natural_unassisted_hang"
        and row["vlm"].get("audit_verdict") != "reject_artifact"
        and row.get("status") not in {"rejected_blur", "no_skin"}
        and row.get("nipple_drop") is not None
    ]
    return {
        "frames": len(rows),
        "nipples_found": sum(1 for row in rows if (row.get("nipples_found") or 0) > 0),
        "no_skin": sum(1 for row in rows if row.get("status") == "no_skin"),
        "by_camera": by_camera,
        "vlm_queue": [row["file"] for row in rows if row.get("vlm_eligible")],
        "vlm_supported_drop": {
            "n": len(supported),
            "median": median([row["nipple_drop"] for row in supported]),
        },
    }


def write_card(slug: str, payload: dict) -> None:
    summary = payload["summary"]
    lines = [
        f"# {slug} image ptosis",
        "",
        f"Source: `{payload['source']}`.",
        f"Frames {summary['frames']}. Nipple found on {summary['nipples_found']}. No skin on {summary['no_skin']}.",
        "",
    ]
    for camera, block in summary["by_camera"].items():
        lines.append(
            f"- `{camera}` frames {block['frames']} status {block['status']}. "
            f"Drop median {block['drop']['median']} on {block['drop']['n']}. "
            f"Committed drop {block['committed_drop']['median']} on {block['committed_drop']['n']}. "
            f"Upper slope median {block['upper_slope_deg']['median']} on {block['upper_slope_deg']['n']}. "
            f"Asymmetry median {block['asymmetry']['median']} on {block['asymmetry']['n']}."
        )
    lines.append("")
    lines.append(
        f"VLM queue: {len(summary['vlm_queue'])}. "
        f"Unassisted-hang drop median {summary['vlm_supported_drop']['median']} "
        f"on {summary['vlm_supported_drop']['n']} frames."
    )
    if payload.get("vlm_done"):
        verdicts: dict[str, int] = {}
        for row in payload["rows"]:
            verdict = row.get("vlm") if isinstance(row.get("vlm"), dict) else None
            if not verdict or "audit_verdict" not in verdict:
                continue
            verdicts[verdict["audit_verdict"]] = verdicts.get(verdict["audit_verdict"], 0) + 1
        lines.append(f"VLM verdicts: {verdicts}.")
        lines.append(
            "The gravity label does not check that the CPU spot is a nipple. A clothed frame can still be called unassisted hang."
        )
    lines.append("")
    folder = OUT / slug
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "summary.json").write_text(json.dumps({"slug": slug, "source": payload["source"], "summary": summary, "vlm_done": payload.get("vlm_done", False)}, indent=2), encoding="utf-8")
    (folder / "PROFILE.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines), flush=True)


def score_slug(slug: str, use_vlm: bool) -> None:
    folder = OUT / slug
    folder.mkdir(parents=True, exist_ok=True)
    store = folder / "ptosis_scores.json"
    root = still_root(slug)
    if root is None:
        payload = {"slug": slug, "source": None, "rows": [], "summary": summarize([]), "vlm_done": False}
        store.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        write_card(slug, payload)
        print(slug, "no still folder", flush=True)
        return
    if store.is_file() and use_vlm:
        payload = json.loads(store.read_text(encoding="utf-8"))
        rows = payload["rows"]
    else:
        paths = list_stills(root)
        print(slug, "scoring", len(paths), root, flush=True)
        rows = []
        for index, path in enumerate(paths, start=1):
            try:
                row = derive(path)
            except Exception as exc:
                row = {"file": path.name, "status": "read_error", "error": str(exc), "vlm_eligible": False}
            row["path"] = str(path)
            rows.append(row)
            if index % 25 == 0 or index == len(paths):
                print(slug, index, "/", len(paths), row["file"], row.get("camera_source"), row.get("nipples_found"), flush=True)
        score.annotate(rows)
        payload = {"slug": slug, "source": str(root), "rows": rows, "vlm_done": False}
    if use_vlm:
        if score.comfy_busy():
            raise SystemExit("Comfy queue is busy. Refusing the VLM pass.")
        for index, row in enumerate(rows, start=1):
            if row.get("vlm_eligible") and not (isinstance(row.get("vlm"), dict) and "audit_verdict" in row["vlm"]):
                try:
                    row["vlm"] = score.vlm_one(Path(row["path"]), row)
                except Exception as exc:
                    row["vlm"] = {"file": row.get("file"), "vlm_error": str(exc)}
                print(slug, index, row["file"], row["vlm"].get("audit_verdict") or row["vlm"].get("vlm_error"), flush=True)
                payload["rows"] = rows
                payload["summary"] = summarize(rows)
                store.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            elif "vlm" not in row:
                row["vlm"] = {"skipped": row.get("status")}
        payload["vlm_done"] = True
    payload["rows"] = rows
    payload["summary"] = summarize(rows)
    slim = {
        "slug": slug,
        "source": payload["source"],
        "summary": payload["summary"],
        "vlm_done": payload.get("vlm_done", False),
        "rows": [{key: value for key, value in row.items() if key != "path"} | {"path": row.get("path")} for row in rows],
    }
    store.write_text(json.dumps(slim, indent=2), encoding="utf-8")
    write_card(slug, payload)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--slug", action="append", choices=SLUGS)
    parser.add_argument("--vlm", action="store_true")
    args = parser.parse_args()
    if args.vlm and score.comfy_busy():
        print("Comfy queue is busy. Refusing the VLM pass.", flush=True)
        return 2
    for slug in args.slug or SLUGS:
        score_slug(slug, args.vlm)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
