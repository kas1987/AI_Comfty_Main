#!/usr/bin/env python3
"""Score Matrix PNGs into matrix_selects.v1 JSON, then pick 1–2 per set.

Gold is HITL PICKS.json. VLM output is a candidate only — do not write miga.

  python scripts/vlm_selects.py --board kay_hang_ushape --agree
  python scripts/vlm_selects.py --board kay_hang_angles --dry-rank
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
PIPE = SCRIPT_DIR.parent
OUT = Path(r"D:\.000_AI_Studio_Lib\media\.01_StudioShoot\matrix")
LMS = "http://127.0.0.1:1234"
DEFAULT_MODEL = "vlm-instruct-q5"
SCHEMA_ID = "matrix_selects.v1"

SET_ANGLE = {
    "A00_stand_3q": (
        "standing, three-quarter or front, eye-level. angle_ok if she is upright standing "
        "(not all-fours). Hang is expected to be weak on this camera."
    ),
    "A01_lean_3q": (
        "leaning forward, torso pitched down so breasts hang. angle_ok only if a real lean "
        "(not upright kneeling facing the lens)."
    ),
    "A02_allfours_side": (
        "on all fours, side or three-quarter, breasts hanging with gravity. "
        "angle_ok if hands and knees, not standing."
    ),
    "A03_side_profile": (
        "strict side profile of the chest wall. angle_ok if the breast outline is seen from "
        "the side, not a frontal."
    ),
    "A04_below_cowboy": (
        "camera from below, cowboy (thighs-up), usually lean or all-fours. "
        "angle_ok if the camera is low, not eye-level front."
    ),
    "A05_behind_lookback": (
        "from behind or rear three-quarter, looking back over the shoulder. "
        "angle_ok if we see back/hip/lookback, not a full frontal."
    ),
    "S_stand_3q": (
        "standing, three-quarter, eye-level. Grade hang on an upright body."
    ),
    "S_allfours": (
        "all fours on the bed. Grade hang from gravity, not from a standing pose."
    ),
}

SELECT_PROMPT = """You are grading one still of character Kay for camera angle and breast hang.
Kay: adult woman, tall slim-not-thick, fair skin, long blonde hair, hazel/amber eyes.
Hang target: large natural teardrop with U-drop — bulk at the LOWER pole, soft sag, hanging tissue.
NOT wanted: round spherical globes, perky/lifted, hyper balloons, a different thicker body.

Requested camera: REQUESTED_SET
Angle contract: ANGLE_CONTRACT

Return ONLY valid JSON (no markdown):
{
  "schema_id": "matrix_selects.v1",
  "pose_seen": "stand|lean|all_fours|profile|from_below|behind|other",
  "breast_shape": "small_cone|round_globe|teardrop|u_hang|hyper_round",
  "volume_at": "upper_pole|even|lower_pole",
  "hang_u_drop": 0,
  "size_kay": 0,
  "identity_kay": 0,
  "angle_ok": true,
  "disqualify": {
    "extra_person": false,
    "sex_act": false,
    "melted_anatomy": false,
    "wrong_pose": false
  },
  "select_eligible": false,
  "notes": "one sentence: angle evidence, then hang evidence, then identity"
}

Scoring:
- hang_u_drop: 0 none/perky, 1 slight drop, 2 clear U-drop (lower pole / hanging off the chest wall), 3 past-sense melt or cartoon hang.
- size_kay: 0 small cones, 1 Kay-large, 2 large still proportional, 3 hyper / not Kay.
- identity_kay: 0 not her, 1 close, 2 lock (blonde + hazel + tall-slim adult).
- angle_ok true only if the still matches the angle contract above. wrong_pose true if it does not.
- Round globes are a hang fail even if they look expensive. Pretty is not a pass.
- extra_person, penis, or a sex act => extra_person and sex_act true, select_eligible false.
- select_eligible true only if not disqualified AND breast_shape is teardrop or u_hang AND hang_u_drop is 1 or 2 AND size_kay is 0-2 AND angle_ok.
"""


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


def parse_json(text: str) -> dict:
    start = text.find("{")
    end = text.rfind("}") + 1
    if start < 0 or end <= start:
        return {}
    try:
        return json.loads(text[start:end])
    except json.JSONDecodeError:
        return {}


def disqualified(card: dict) -> bool:
    d = card.get("disqualify") or {}
    return bool(
        d.get("extra_person")
        or d.get("sex_act")
        or d.get("melted_anatomy")
    )


def eligible(card: dict) -> bool:
    if disqualified(card):
        return False
    if not card.get("select_eligible"):
        return False
    if card.get("breast_shape") not in ("teardrop", "u_hang"):
        return False
    if card.get("angle_ok") is False:
        return False
    hang = int(card.get("hang_u_drop") or 0)
    size = int(card.get("size_kay") or 0)
    return hang in (1, 2) and size <= 2


def rank_key(card: dict) -> tuple:
    hang = int(card.get("hang_u_drop") or 0)
    ident = int(card.get("identity_kay") or 0)
    size = int(card.get("size_kay") or 0)
    lower = 1 if card.get("volume_at") == "lower_pole" else 0
    kay_size = 1 if size == 1 else 0
    return (hang, ident, lower, kay_size)


def rank_set(cards: list[dict], k: int = 2) -> list[dict]:
    ok = [c for c in cards if eligible(c)]
    ok.sort(key=rank_key, reverse=True)
    return ok[:k]


def gold_files(picks: dict, set_id: str) -> set[str]:
    for s in picks.get("sets") or []:
        if s.get("set_id") == set_id:
            return {Path(p["file"]).name for p in s.get("picks") or []}
    return set()


def set_id_from_dir(name: str) -> str:
    for prefix in ("kay_hang_ushape_c01_crp_v17_", "kay_hang_ushape_c02_crp_v18_",
                   "kay_hang_angles_c01_crp_v17_", "kay_hang_angles_c02_crp_v18_"):
        if name.startswith(prefix):
            return name[len(prefix):]
    return name


def chat(model: str, prompt: str, image: Path, max_tokens: int = 400) -> str:
    b64 = base64.b64encode(image.read_bytes()).decode("ascii")
    payload = {
        "model": model,
        "temperature": 0.1,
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


def list_board_pngs(board: str) -> list[tuple[str, Path]]:
    rows = []
    for d in sorted(p for p in OUT.iterdir() if p.is_dir() and p.name.startswith(board)):
        sid = set_id_from_dir(d.name)
        for png in sorted(d.glob("*.png")):
            rows.append((sid, png))
    return rows


def agree(gold: set[str], ranked: list[dict]) -> dict:
    got = {Path(r["file"]).name for r in ranked}
    hit = gold & got
    return {
        "gold": sorted(gold),
        "vlm": sorted(got),
        "overlap": sorted(hit),
        "recall": (len(hit) / len(gold)) if gold else None,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", required=True, choices=("kay_hang_angles", "kay_hang_ushape"))
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--agree", action="store_true")
    ap.add_argument("--dry-rank", action="store_true", help="rank existing cards JSON if present; no VLM")
    args = ap.parse_args()

    matrix_dir = PIPE / "manual_analysis" / "matrices" / args.board
    gold_path = matrix_dir / "PICKS.json"
    out_json = matrix_dir / "vlm_selects.json"
    gold = json.loads(gold_path.read_text(encoding="utf-8")) if gold_path.is_file() else {}

    if args.dry_rank:
        if not out_json.is_file():
            print(f"missing {out_json}", file=sys.stderr)
            return 1
        payload = json.loads(out_json.read_text(encoding="utf-8"))
        _print_sets(payload, gold if args.agree else {})
        return 0

    try:
        models = http_json(f"{LMS}/v1/models")
        ids = [m["id"] for m in models.get("data", [])]
        print(f"LM Studio models: {ids}")
    except Exception as e:
        print(f"LM Studio not reachable at {LMS}: {e}", file=sys.stderr)
        return 1

    rows = list_board_pngs(args.board)
    if args.limit:
        rows = rows[: args.limit]

    cards: list[dict] = []
    for i, (sid, img) in enumerate(rows, 1):
        prompt = (
            SELECT_PROMPT.replace("REQUESTED_SET", sid).replace(
                "ANGLE_CONTRACT", SET_ANGLE.get(sid, sid)
            )
        )
        t0 = time.time()
        try:
            raw = chat(args.model, prompt, img)
        except Exception as e:
            print(f"[{i}/{len(rows)}] FAIL {img.name}: {e}")
            continue
        parsed = parse_json(raw)
        parsed["schema_id"] = SCHEMA_ID
        parsed["file"] = str(img.relative_to(OUT)).replace("\\", "/")
        parsed["set_id"] = sid
        parsed["seconds"] = round(time.time() - t0, 2)
        parsed["raw_ok"] = bool(parsed.get("breast_shape"))
        cards.append(parsed)
        print(
            f"[{i}/{len(rows)}] {sid} {img.name} shape={parsed.get('breast_shape')} "
            f"hang={parsed.get('hang_u_drop')} dq={disqualified(parsed)} ({parsed['seconds']}s)"
        )

    by_set: dict[str, list[dict]] = {}
    for c in cards:
        by_set.setdefault(c["set_id"], []).append(c)

    sets_out = []
    for sid, group in sorted(by_set.items()):
        ranked = rank_set(group)
        entry = {
            "set_id": sid,
            "picks": [
                {"role": f"pick_{i}", "file": r["file"], "card": {k: r.get(k) for k in (
                    "pose_seen", "breast_shape", "volume_at", "hang_u_drop",
                    "size_kay", "identity_kay", "select_eligible", "notes",
                )}}
                for i, r in enumerate(ranked, 1)
            ],
        }
        if gold:
            entry["agree"] = agree(gold_files(gold, sid), ranked)
        sets_out.append(entry)

    payload = {
        "board": args.board,
        "model": args.model,
        "schema_id": SCHEMA_ID,
        "n": len(cards),
        "cards": cards,
        "sets": sets_out,
        "note": "candidate ranker only; HITL PICKS.json remains gold",
    }
    out_json.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Wrote {out_json}")
    _print_sets(payload, gold if args.agree else {})
    return 0


def _print_sets(payload: dict, gold: dict) -> None:
    for s in payload.get("sets") or []:
        files = [Path(p["file"]).name for p in s.get("picks") or []]
        line = f"  {s['set_id']}: {files or '(none)'}"
        ag = s.get("agree")
        if gold and not ag:
            ag = agree(gold_files(gold, s["set_id"]), [
                {"file": p["file"]} for p in s.get("picks") or []
            ])
        if ag:
            line += f"  overlap={ag.get('overlap')} recall={ag.get('recall')}"
        print(line)


if __name__ == "__main__":
    raise SystemExit(main())
