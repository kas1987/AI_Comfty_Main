"""Caption a gallery stage with the loaded VLM and move the stills to 40_VLM tagged.

Does not touch 55_User_Reviewed. A file already in the destination is skipped.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from comfyui_harness.vision_extract import DEFAULT_API, _chat_image
from comfyui_harness.atlas_profile_paths import images_root, metadata_root, stage_dir

ATLAS = Path(r"D:\.101_Persona_Metadata_Atlas")
DEST_NAME = "40_VLM tagged"
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}
PROMPT = (
    "Create a concise comma-separated LoRA VLM review caption using only clearly "
    "visible details: framing/view, pose, clothing or nudity, visible setting, "
    "visible interaction or act only when unambiguous, and image quality when notable. "
    "Do not infer identity, age, ethnicity, consent, intent, or anything hidden/out of frame. "
    "Omit uncertain tags. Return one line of short tags only, no preamble or prose."
)


def images(folder: Path) -> list[Path]:
    if not folder.is_dir():
        return []
    return sorted(
        p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXT
    )


def write_manifest(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--slug", required=True)
    ap.add_argument("--sources", nargs="+", required=True)
    ap.add_argument("--model", default="vlm-caption-v45")
    ap.add_argument("--manifest-name", default="VLM_REVIEW_30_MANIFEST.json")
    args = ap.parse_args()

    galleries = images_root(args.slug, ATLAS)
    dest = stage_dir(args.slug, DEST_NAME, ATLAS)
    dest.mkdir(parents=True, exist_ok=True)
    manifest_path = metadata_root(args.slug, ATLAS) / "observations" / "gallery-review" / args.manifest_name
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "slug": args.slug,
        "source_stages": args.sources,
        "destination_stage": DEST_NAME,
        "destination_path": str(dest),
        "purpose": "VLM review drafts. Not the user-reviewed LoRA lock.",
        "model_id": args.model,
        "model": "qwen3-vl-8b-nsfw-caption-v4.5",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "prompt": PROMPT,
        "captions": [],
        "errors": [],
    }
    if manifest_path.is_file():
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
        payload.setdefault("captions", [])
        payload.setdefault("errors", [])

    done = {row["file"] for row in payload["captions"]}
    for stage in args.sources:
        for src in images(stage_dir(args.slug, stage, ATLAS)):
            if src.name in done or (dest / src.name).is_file():
                print(f"skip {src.name}", flush=True)
                continue
            try:
                raw = _chat_image(
                    src,
                    PROMPT,
                    model=args.model,
                    api=DEFAULT_API,
                    timeout=180,
                    max_tokens=400,
                )
            except Exception as exc:
                payload["errors"].append({"file": src.name, "stage": stage, "error": str(exc)})
                write_manifest(manifest_path, payload)
                print(f"error {src.name} {exc}", flush=True)
                continue
            caption = " ".join(raw.split())
            src.replace(dest / src.name)
            sidecar = src.with_suffix(".txt")
            if sidecar.is_file():
                sidecar.unlink()
            payload["captions"].append(
                {"file": src.name, "stage": stage, "caption": caption}
            )
            payload["image_count"] = len(payload["captions"])
            payload["updated_at"] = datetime.now(timezone.utc).isoformat()
            write_manifest(manifest_path, payload)
            print(f"{len(payload['captions'])} {stage} {src.name}", flush=True)

    print(json.dumps({"captions": len(payload["captions"]), "errors": len(payload["errors"])}))


if __name__ == "__main__":
    main()
