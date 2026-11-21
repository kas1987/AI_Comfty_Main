"""Caption lock images with one loaded LM Studio VLM and diff against the lock.

The model must already be loaded under --model. This does not start Kohya
and does not write training sidecars.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from comfyui_harness.vision_extract import DEFAULT_API, _chat_image

LOCK = Path(r"D:\.101_Persona_Metadata_Atlas\kira_queen\char_lora\char_lora.db")
GALLERY = Path(r"D:\.101_Persona_Metadata_Atlas\.01_Active_Atlas_Profiles\kira_queen\media\images\stages")
OUT = Path(r"D:\.000_AI_LoRA_Lab\data\training\reports\kira_queen_vlm_lock_compare.json")

PROMPT = """Write one training caption for this image.
Output the caption line only. No explanation, no markdown.
Start with exactly: kira queen, 1girl
Then comma-separated tags for shot, view, pose or act, clothing, and setting.
If a male partner or a penis is visible in the frame, include the tags: 1boy, penis
Do not mention hair color, eye color, ethnicity, cup size, or any other person's name.
Do not write a paragraph.
"""


def tags(line: str) -> list[str]:
    return [part.strip().lower() for part in line.split(",") if part.strip()]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", required=True)
    ap.add_argument("--files", nargs="+", required=True)
    ap.add_argument("--timeout", type=float, default=180.0)
    ap.add_argument("--max-tokens", type=int, default=400)
    args = ap.parse_args()

    con = sqlite3.connect(LOCK)
    locked = {
        name: caption
        for name, caption in con.execute("SELECT filename, caption FROM char_lora_image")
    }
    con.close()

    rows = []
    for name in args.files:
        path = GALLERY / "55_User_Reviewed" / name
        if not path.is_file():
            raise SystemExit(f"missing keeper {path}")
        lock_line = locked[name]
        raw = _chat_image(
            path,
            PROMPT,
            model=args.model,
            api=DEFAULT_API,
            timeout=args.timeout,
            max_tokens=args.max_tokens,
        )
        vlm_line = " ".join(raw.split())
        lock_tags = tags(lock_line)
        vlm_tags = tags(vlm_line.split("\n", 1)[0])
        rows.append(
            {
                "filename": name,
                "lock": lock_line,
                "vlm": vlm_line,
                "missing_from_vlm": [tag for tag in lock_tags if tag not in vlm_tags],
                "extra_in_vlm": [tag for tag in vlm_tags if tag not in lock_tags],
            }
        )
        print(name, flush=True)

    payload = {}
    if OUT.is_file():
        payload = json.loads(OUT.read_text(encoding="utf-8"))
    payload.setdefault("slug", "kira_queen")
    payload.setdefault("prompt", PROMPT.strip())
    payload["updated_at"] = datetime.now(timezone.utc).isoformat()
    models = payload.setdefault("models", {})
    models[args.model] = {"images": rows}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"model": args.model, "images": len(rows), "out": str(OUT)}))


if __name__ == "__main__":
    main()
