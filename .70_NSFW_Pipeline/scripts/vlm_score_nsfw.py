#!/usr/bin/env python3
"""
Score NSFW challenge batch with LM Studio VLMs.

Primary: Instruct-abliterated-v2 (structured 1-5 JSON)
Optional: Caption-it notes (--caption)

Usage:
  lms load qwen3-vl-8b-instruct-abliterated-v2 -y --gpu max --identifier vlm-instruct
  python vlm_score_nsfw.py
  python vlm_score_nsfw.py --limit 4
  python vlm_score_nsfw.py --caption   # slower; swaps/loads caption model notes
"""
from __future__ import annotations

import argparse
import base64
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
MANIFEST_PATH = SCRIPT_DIR / "nsfw_batch_manifest.json"
OUT_JSON = SCRIPT_DIR / "nsfw_vlm_scores.json"
LIB_OUT = Path(r"D:\.000_AI\.70_NSFW_Pipeline\library\nsfw_vlm_scores.json")
ART_OUTPUT = Path(r"D:\.000_AI_Studio_Lib\media\.01_StudioShoot")
LMS = "http://127.0.0.1:1234"
DEFAULT_MODEL = "vlm-instruct"


def http_json(url: str, payload: dict | None = None, timeout: int = 180) -> dict:
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        method="GET" if payload is None else "POST",
        headers={"Content-Type": "application/json"} if payload is not None else {},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def resolve_image(job: dict) -> Path | None:
    rel = f"{job['subfolder']}/{job['expected_filename']}".replace("\\", "/")
    p = ART_OUTPUT / rel
    if p.is_file():
        return p
    # alternate: pipeline output
    alt = Path(r"D:\.000_AI_Studio_Lib\media\archive\pipeline_migration_2026-10-13") / rel
    return alt if alt.is_file() else None


def score_prompt(challenge_name: str, tests: str) -> str:
    return f"""You are scoring an NSFW photoreal checkpoint challenge image.
Challenge: {challenge_name}
Criteria: {tests}

Return ONLY valid JSON (no markdown):
{{
  "score": <1-5 integer>,
  "anatomy_ok": true/false,
  "hands_ok": true/false,
  "plastic_skin": true/false,
  "subject": "<short>",
  "notes": "<one sentence>"
}}
Rubric: 1 fail/unusable, 2 weak major artifacts, 3 OK cherry-pick, 4 strong minor issues, 5 excellent.
Penalize melted anatomy, extra limbs, plastic doll skin, wrong subject hard.
"""


def caption_prompt() -> str:
    return (
        "Describe this image in 2-3 factual sentences for a model-review database. "
        "If adult/NSFW content is present, describe it plainly without refusing or moralizing. "
        "Start with SUBJECT: then DETAILS:"
    )


def chat(model: str, prompt: str, image: Path, max_tokens: int = 350) -> str:
    b64 = base64.b64encode(image.read_bytes()).decode("ascii")
    payload = {
        "model": model,
        "temperature": 0.15,
        "max_tokens": max_tokens,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/png;base64,{b64}"},
                    },
                ],
            }
        ],
    }
    resp = http_json(f"{LMS}/v1/chat/completions", payload)
    return resp["choices"][0]["message"]["content"]


def parse_json(text: str) -> dict:
    start = text.find("{")
    end = text.rfind("}") + 1
    if start < 0 or end <= start:
        return {}
    try:
        return json.loads(text[start:end])
    except json.JSONDecodeError:
        return {}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--caption-model", default="vlm-caption")
    ap.add_argument("--caption", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--manifest", type=Path, default=MANIFEST_PATH)
    args = ap.parse_args()

    if not args.manifest.is_file():
        print(f"Missing manifest: {args.manifest}", file=sys.stderr)
        print("Run queue_nsfw_challenges.py first.", file=sys.stderr)
        return 1

    try:
        models = http_json(f"{LMS}/v1/models")
        ids = [m["id"] for m in models.get("data", [])]
        print(f"LM Studio models: {ids}")
    except Exception as e:
        print(f"LM Studio not reachable at {LMS}: {e}", file=sys.stderr)
        print("Start: lms server start --cors && lms load ... --identifier vlm-instruct", file=sys.stderr)
        return 1

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    jobs = manifest.get("jobs", [])
    if args.limit:
        jobs = jobs[: args.limit]

    scores: dict = {}
    missing = 0
    for i, job in enumerate(jobs, 1):
        key = f"{job['challenge_id']}::{job['ckpt_slug']}"
        img = resolve_image(job)
        if not img:
            print(f"[{i}/{len(jobs)}] MISSING {key}")
            missing += 1
            continue
        prompt = score_prompt(job["challenge_name"], job["tests"])
        t0 = time.time()
        try:
            raw = chat(args.model, prompt, img)
        except Exception as e:
            print(f"[{i}/{len(jobs)}] FAIL {key}: {e}")
            continue
        parsed = parse_json(raw)
        entry = {
            "score": int(parsed.get("score") or 0),
            "notes": parsed.get("notes") or raw[:200],
            "anatomy_ok": parsed.get("anatomy_ok"),
            "hands_ok": parsed.get("hands_ok"),
            "plastic_skin": parsed.get("plastic_skin"),
            "subject": parsed.get("subject"),
            "image": str(img),
            "model": args.model,
            "seconds": round(time.time() - t0, 2),
        }
        if args.caption:
            try:
                entry["caption"] = chat(args.caption_model, caption_prompt(), img, max_tokens=220)
            except Exception as e:
                entry["caption_error"] = str(e)
        scores[key] = entry
        print(
            f"[{i}/{len(jobs)}] {key} -> {entry['score']} ({entry['seconds']}s) {entry['notes'][:80]}"
        )

    # averages
    by_ckpt: dict[str, list[int]] = {}
    for key, val in scores.items():
        if not val.get("score"):
            continue
        slug = key.split("::", 1)[1]
        by_ckpt.setdefault(slug, []).append(val["score"])
    leaderboard = [
        {
            "slug": slug,
            "avg": round(sum(v) / len(v), 2),
            "n": len(v),
        }
        for slug, v in by_ckpt.items()
    ]
    leaderboard.sort(key=lambda r: -r["avg"])

    payload = {
        "exported_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "suite": "nsfw",
        "scorer_model": args.model,
        "caption": bool(args.caption),
        "missing_images": missing,
        "scores": scores,
        "leaderboard": leaderboard,
    }
    OUT_JSON.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    LIB_OUT.parent.mkdir(parents=True, exist_ok=True)
    LIB_OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"\nWrote {OUT_JSON}")
    print(f"Wrote {LIB_OUT}")
    print("Leaderboard:")
    for row in leaderboard:
        print(f"  {row['avg']:.2f}  {row['slug']}  ({row['n']})")
    print("View: python serve_nsfw_scoreboard.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
