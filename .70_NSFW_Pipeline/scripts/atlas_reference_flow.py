"""Provisional reference-flow trial.

W1 records person, face, and clothing. W0 records sfw or nsfw first.
An unknown person opens partial_frame instead of stopping.
Reserved paths are stored and not asked yet.
Files stay where they are. This does not write CHARACTER_PROFILE or tags.db.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

PIPELINE_ROOT = Path(__file__).resolve().parents[1]
if str(PIPELINE_ROOT) not in sys.path:
    sys.path.insert(0, str(PIPELINE_ROOT))

from comfyui_harness.atlas_profile_paths import images_root, metadata_root
from comfyui_harness.reference_flow import (
    ASKED_TIERS,
    CHEST_PROMPT,
    CLOTHING_PROMPT,
    FACE_PROMPT,
    SOLO_CLASSIFY_PROMPT,
    W0_PROMPT,
    decide_passes,
    open_tiers,
    parse_chest_json,
    parse_clothing_json,
    parse_face_json,
    parse_solo_classify_json,
    parse_w0_json,
    pipeline_for,
    summarize,
    w1_record,
    assemble_facts,
    parse_act_json,
    ACT_PROMPT,
)
from comfyui_harness.vision_extract import DEFAULT_API, _chat_image


def _asset_ids(slug: str) -> dict[str, str]:
    registry = metadata_root(slug) / "observations" / "media-assets" / "ASSET_REGISTRY.json"
    if not registry.is_file():
        return {}
    data = json.loads(registry.read_text(encoding="utf-8"))
    out: dict[str, str] = {}
    for asset in data.get("assets") or []:
        rel = str(asset.get("relative_path") or "")
        if rel:
            out[rel.replace("\\", "/")] = str(asset.get("asset_id") or "")
    return out


def select_images(slug: str, *, limit: int, offset: int = 0) -> list[Path]:
    folder = images_root(slug) / "sources" / "pornpics"
    return _slice_images(_image_files(folder), limit=limit, offset=offset, spread=False)


def _image_files(folder: Path) -> list[Path]:
    return sorted(
        p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}
    )


def _slice_images(files: list[Path], *, limit: int, offset: int, spread: bool) -> list[Path]:
    if spread and limit > 0 and len(files) > limit:
        step = len(files) / limit
        return [files[int(i * step)] for i in range(limit)]
    if offset > 0:
        files = files[offset:]
    if limit > 0:
        return files[:limit]
    return files


def _ask(image: Path, prompt: str, *, model: str, api: str, timeout: float) -> str:
    return _chat_image(image, prompt, model=model, api=api, timeout=timeout, max_tokens=200)


def run_one(
    image: Path,
    *,
    slug: str,
    asset_id: str,
    model: str,
    api: str,
    timeout: float,
    relative_path: str | None = None,
) -> dict[str, object]:
    rel = relative_path or f"sources/pornpics/{image.name}"
    row: dict[str, object] = {
        "relative_path": rel,
        "asset_id": asset_id,
        "pass1": None,
        "gate": "",
        "w0": {"content": "unknown"},
        "clothing": "",
        "w1": None,
        "opened": [],
        "chest": None,
        "face": None,
        "facts": None,
        "error": "",
    }
    try:
        row["w0"] = parse_w0_json(_ask(image, W0_PROMPT, model=model, api=api, timeout=timeout))
    except Exception as exc:
        row["error"] = f"w0: {exc}"
    try:
        pass1 = parse_solo_classify_json(_ask(image, SOLO_CLASSIFY_PROMPT, model=model, api=api, timeout=timeout))
    except Exception as exc:
        row["error"] = (str(row["error"]) + f" pass1: {exc}").strip()
        row["w1"] = w1_record({}, "unknown")
        row["gate"] = "partial"
        row["opened"] = open_tiers(row["w1"], row["w0"])
        row["facts"] = assemble_facts(row["w0"], row["gate"], row["w1"])
        return row
    row["pass1"] = pass1
    decision = decide_passes(pass1)
    row["gate"] = decision["gate"]
    if decision["run_clothing"]:
        try:
            row["clothing"] = parse_clothing_json(
                _ask(image, CLOTHING_PROMPT, model=model, api=api, timeout=timeout)
            )
        except Exception as exc:
            row["error"] = (str(row["error"]) + f" clothing: {exc}").strip()
    row["w1"] = w1_record(pass1, str(row["clothing"] or "unknown"))
    row["opened"] = open_tiers(row["w1"], row["w0"])
    if "chest" in row["opened"]:
        try:
            row["chest"] = parse_chest_json(_ask(image, CHEST_PROMPT, model=model, api=api, timeout=timeout))
        except Exception as exc:
            row["error"] = (str(row["error"]) + f" chest: {exc}").strip()
    if "face" in row["opened"] and "face" in ASKED_TIERS:
        try:
            row["face"] = parse_face_json(_ask(image, FACE_PROMPT, model=model, api=api, timeout=timeout))
        except Exception as exc:
            row["error"] = (str(row["error"]) + f" face: {exc}").strip()
    row["facts"] = assemble_facts(row["w0"], str(row["gate"]), row["w1"], row.get("chest"), row.get("face"))
    return row


def run_act(
    image: Path,
    *,
    model: str,
    api: str,
    timeout: float,
    relative_path: str,
) -> dict[str, object]:
    """Act references ask fluid and a second person. They do not ask chest or identity."""
    row: dict[str, object] = {
        "relative_path": relative_path,
        "asset_id": "",
        "pipeline": "act",
        "pass1": None,
        "gate": "act",
        "w0": {"content": "nsfw"},
        "clothing": "",
        "w1": None,
        "opened": ["act_fluid"],
        "chest": None,
        "face": None,
        "facts": None,
        "error": "",
    }
    try:
        act = parse_act_json(_ask(image, ACT_PROMPT, model=model, api=api, timeout=timeout))
    except Exception as exc:
        row["error"] = f"act: {exc}"
        row["facts"] = {"pipeline": "act", "content": "nsfw", "gate": "act"}
        return row
    row["facts"] = {"pipeline": "act", "content": "nsfw", "gate": "act", **act}
    return row


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the reference-flow trial on pornpics stills.")
    parser.add_argument("--slug", default="lolly_gartner")
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--folder", default="")
    parser.add_argument("--spread", action="store_true")
    parser.add_argument("--model", default="vlm-nsfw")
    parser.add_argument("--api", default=DEFAULT_API)
    parser.add_argument("--timeout", type=float, default=240.0)
    args = parser.parse_args()

    if args.folder:
        source = Path(args.folder)
        out_dir = source / "reference-flow"
        assets = {}
        images = _slice_images(_image_files(source), limit=args.limit, offset=args.offset, spread=args.spread)
        rel_for = lambda image: image.name
    else:
        out_dir = metadata_root(args.slug) / "observations" / "reference-flow"
        assets = _asset_ids(args.slug)
        images = select_images(args.slug, limit=args.limit, offset=args.offset)
        rel_for = lambda image: f"sources/pornpics/{image.name}"
    pipeline = pipeline_for(args.folder) if args.folder else "profile"
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    jsonl_path = out_dir / f"trial_{args.limit}_{stamp}.jsonl"
    summary_path = out_dir / f"trial_{args.limit}_{stamp}.summary.json"
    rows: list[dict[str, object]] = []
    with jsonl_path.open("w", encoding="utf-8") as handle:
        for index, image in enumerate(images, start=1):
            rel = rel_for(image)
            if pipeline == "act":
                row = run_act(
                    image,
                    model=args.model,
                    api=args.api,
                    timeout=args.timeout,
                    relative_path=rel,
                )
            else:
                row = run_one(
                    image,
                    slug=args.slug,
                    asset_id=assets.get(rel, ""),
                    model=args.model,
                    api=args.api,
                    timeout=args.timeout,
                    relative_path=rel,
                )
            rows.append(row)
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
            handle.flush()
            content = (row.get("w0") or {}).get("content", "")
            facts = row.get("facts") if isinstance(row.get("facts"), dict) else {}
            fluid = facts.get("fluid_on_face", "")
            opened = ",".join(row["opened"]) or "-"
            extra = f" fluid={fluid}" if fluid else ""
            print(
                f"{index}/{len(images)} {image.name} w0={content} gate={row['gate']} opened={opened}{extra} err={row['error']}",
                flush=True,
            )
    summary = {
        "slug": "" if args.folder else args.slug,
        "folder": args.folder,
        "pipeline": pipeline,
        "spread": args.spread,
        "model": args.model,
        "offset": args.offset,
        "limit": args.limit,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "jsonl": str(jsonl_path),
        "files_moved": False,
        "character_profile_mutated": False,
        "tags_db_exported": False,
        **summarize(rows),
    }
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
