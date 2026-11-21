"""Score a sequential fluid strip and tally cumshots from f_0008 onward.

Each frame is one VLM JSON. A cumshot is a run of frames where semen is
leaving a penis. Coverage is a separate face percentage. Per-penis ropes,
thickness, amount, and landing zones stay on that penis.

  python scripts/fluid_shot_vlm.py --frames PATH --from f_0008.jpg
  python scripts/fluid_shot_vlm.py --frames REFS --pass pick
"""
from __future__ import annotations

import argparse
import json
import shutil
import urllib.error
import urllib.request
from pathlib import Path

API = "http://127.0.0.1:1234/v1/chat/completions"
MODEL = "qwen3-vl-8b-nsfw-caption-v4.5"
SIDES = ("left", "right", "above", "below")
MARKS = ("blue_sneaker", "white_sock", "black_sock", "bare_foot", "watch", "none")
LANDS = ("forehead", "eyes", "nose", "cheeks", "mouth", "chin", "tongue", "hair", "chest", "air")
EXPRESSIONS = ("surprised", "excited", "happy", "laughing", "overwhelmed", "neutral")
THICKNESS = ("none", "thin", "medium", "thick")
AMOUNTS = ("none", "dribble", "spurt", "heavy")

MID_PROMPT = """This is one frame. Reply with JSON only, no markdown.
{"in_flight":false,"ropes":0,"thickness":"none"}
in_flight is true only when you can see a white semen strand crossing open air, with a visible gap between the penis tip and the face.
A penis pressed against the cheek, with no white line in the air, is false.
Semen already painted on the nose or cheek, with no free strand and no air gap, is false.
A thin string that still bridges the tip and the face across open air is true.
ropes: count only those free strands. 0 if in_flight is false.
thickness: thin, medium, or thick for the free strand, otherwise none.
Sweat and shine are not a rope."""

PICK_PROMPT = """This is one still, not a sequence. Reply with JSON only, no markdown.
{"in_flight":false,"ropes":0,"thickness":"none","penis_count":0,"coverage_pct":0,"watermark":false}
in_flight is true only when a white semen strand crosses open air, with a visible gap between the penis tip and the face.
A penis pressed against the cheek, with no white line in the air, is false.
Semen already painted on the face, with no free strand and no air gap, is false.
ropes: count only those free strands. 0 if in_flight is false.
thickness: thin, medium, or thick when a rope is visible, including one that has already landed. none if you see no rope.
penis_count: how many penises are actually visible, including one cut off by the edge. 0 if none.
coverage_pct: 0 to 100, how much of the face is already covered by semen.
watermark: true only when a site name or URL is readable in the picture. A corner logo you cannot read as a web address is false.
Sweat and shine are not semen.
"""

PROMPT = """This is one frame from a sequential facial. Reply with JSON only, no markdown.
{"expression":"neutral","coverage_pct":0,"penises":[]}
expression: surprised, excited, happy, laughing, overwhelmed, or neutral.
coverage_pct: 0 to 100, how much of her face is already covered by semen. This is the whole face, not one man's shot.
penises: one object per penis actually in the frame, including one cut off by the edge. Empty if none.
Each penis object:
{"side":"left","mark":"none","spraying":false,"ropes":0,"thickness":"none","amount":"none","lands_on":[]}
side: left, right, above, or below her face.
mark: blue_sneaker, white_sock, black_sock, bare_foot, watch, or none.
spraying: true only when semen is leaving this penis right now. Semen already on the face is not spraying.
ropes: how many separate semen ropes or streams are leaving this penis in this frame. 0 if none.
thickness: none, thin, medium, or thick. none if ropes is 0.
amount: none, dribble, spurt, or heavy. none if ropes is 0.
lands_on: where THIS penis's semen is going or has just landed, from forehead, eyes, nose, cheeks, mouth, chin, tongue, hair, chest, air. air means it is still in flight. Empty if none.
Semen only. Sweat, saliva, and shine are not semen."""


def _ask(image: Path, prompt: str, max_tokens: int) -> dict:
    import base64

    data = base64.b64encode(image.read_bytes()).decode("ascii")
    payload = {
        "model": MODEL,
        "temperature": 0.1,
        "max_tokens": max_tokens,
        "messages": [{
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{data}"}},
            ],
        }],
    }
    req = urllib.request.Request(
        API,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=90) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    text = body["choices"][0]["message"]["content"].strip()
    text = text.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        raw = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        raw, _ = json.JSONDecoder().raw_decode(text[start:])
    return raw


def _vlm(image: Path) -> dict:
    return _clean(_ask(image, PROMPT, 420))


def _pick(image: Path) -> dict:
    raw = _ask(image, PICK_PROMPT, 160)
    try:
        ropes = int(raw.get("ropes") or 0)
    except (TypeError, ValueError):
        ropes = 0
    ropes = max(0, min(ropes, 6))
    in_flight = raw.get("in_flight") is True or str(raw.get("in_flight")).lower() == "true"
    if ropes == 0:
        in_flight = False
    thickness = _choice(raw.get("thickness"), THICKNESS, "none")
    if not in_flight:
        ropes = 0
        if thickness == "thin":
            thickness = "none"
    try:
        penis_count = int(raw.get("penis_count") or 0)
    except (TypeError, ValueError):
        penis_count = 0
    try:
        coverage = int(raw.get("coverage_pct") or 0)
    except (TypeError, ValueError):
        coverage = 0
    watermark = raw.get("watermark") is True or str(raw.get("watermark")).lower() == "true"
    row = {
        "in_flight": in_flight,
        "ropes": ropes,
        "thickness": thickness,
        "penis_count": max(0, min(penis_count, 6)),
        "coverage_pct": max(0, min(coverage, 100)),
        "watermark": watermark,
    }
    row["word"] = _pick_word(row)
    return row


def _pick_word(row: dict) -> str:
    """One training word. A free strand wins, then two penises, then a thick rope, then a painted face."""
    if row.get("watermark"):
        return "skip"
    if row.get("in_flight") and int(row.get("ropes") or 0) > 0:
        return "cumshot"
    if int(row.get("penis_count") or 0) >= 2:
        return "bukkake"
    if row.get("thickness") in {"medium", "thick"}:
        return "thick cum"
    if int(row.get("coverage_pct") or 0) >= 60:
        return "cum covered"
    return "skip"


def _midflight(image: Path) -> dict:
    raw = _ask(image, MID_PROMPT, 120)
    try:
        ropes = int(raw.get("ropes") or 0)
    except (TypeError, ValueError):
        ropes = 0
    ropes = max(0, min(ropes, 6))
    in_flight = raw.get("in_flight") is True or str(raw.get("in_flight")).lower() == "true"
    if ropes == 0:
        in_flight = False
    thickness = _choice(raw.get("thickness"), THICKNESS, "none")
    if not in_flight:
        thickness = "none"
        ropes = 0
    return {"in_flight": in_flight, "ropes": ropes, "thickness": thickness}


def _choice(value, allowed: tuple[str, ...], default: str) -> str:
    name = str(value or default).strip().lower().replace(" ", "_")
    return name if name in allowed else default


def _clean_penis(raw: dict) -> dict | None:
    if not isinstance(raw, dict):
        return None
    side = _choice(raw.get("side"), SIDES, "")
    if not side:
        return None
    try:
        ropes = int(raw.get("ropes") or 0)
    except (TypeError, ValueError):
        ropes = 0
    ropes = max(0, min(ropes, 6))
    spraying = raw.get("spraying") is True or str(raw.get("spraying")).lower() == "true"
    if ropes > 0:
        spraying = True
    thickness = _choice(raw.get("thickness"), THICKNESS, "none")
    amount = _choice(raw.get("amount"), AMOUNTS, "none")
    if ropes == 0 and not spraying:
        thickness = "none"
        amount = "none"
    lands = []
    for zone in raw.get("lands_on") or []:
        name = str(zone).strip().lower()
        if name in LANDS and name not in lands:
            lands.append(name)
    return {
        "side": side,
        "mark": _choice(raw.get("mark"), MARKS, "none"),
        "spraying": spraying,
        "ropes": ropes,
        "thickness": thickness if ropes or spraying else "none",
        "amount": amount if ropes or spraying else "none",
        "lands_on": lands,
    }


def _clean(raw: dict) -> dict:
    penises = []
    for item in raw.get("penises") or []:
        penis = _clean_penis(item)
        if penis is not None:
            penises.append(penis)
    try:
        pct = int(raw.get("coverage_pct") or 0)
    except (TypeError, ValueError):
        pct = 0
    return {
        "expression": _choice(raw.get("expression"), EXPRESSIONS, "neutral"),
        "coverage_pct": max(0, min(pct, 100)),
        "penises": penises[:4],
    }


def _rank(value: str, order: tuple[str, ...]) -> int:
    try:
        return order.index(value)
    except ValueError:
        return 0


def _mid(vlm: dict) -> bool:
    return any(penis["spraying"] or penis["ropes"] > 0 for penis in vlm["penises"])


def _held_runs(rows: list[dict], active, step: float, min_seconds: float) -> list[dict]:
    """Keep a run only when it lasts min_seconds. One idle frame does not split it."""
    runs = []
    open_run = None
    gap = 0

    def close(at: str) -> None:
        nonlocal open_run
        if open_run is None:
            return
        seconds = round(len(open_run["frames"]) * step, 2)
        open_run["seconds"] = seconds
        open_run["leave_by"] = at
        if seconds + 1e-6 >= min_seconds:
            open_run["n"] = len(runs) + 1
            runs.append(open_run)
        open_run = None

    for row in rows:
        if not active(row["vlm"]):
            gap += 1
            if gap >= 2:
                close(row["clock"])
            continue
        gap = 0
        if open_run is None:
            open_run = {"enter": row["clock"], "file": row["file"], "frames": [], "ropes_max": 0, "thickness": "none", "lands_on": []}
        open_run["frames"].append(row["file"])
        for penis in row["vlm"]["penises"]:
            if penis["ropes"] <= 0 or penis["thickness"] not in {"medium", "thick"}:
                continue
            open_run["ropes_max"] = max(open_run["ropes_max"], penis["ropes"])
            if _rank(penis["thickness"], THICKNESS) > _rank(open_run["thickness"], THICKNESS):
                open_run["thickness"] = penis["thickness"]
            for zone in penis["lands_on"]:
                if zone not in open_run["lands_on"]:
                    open_run["lands_on"].append(zone)
    if rows and open_run is not None:
        close(rows[-1]["clock"])
    return runs


def tally(rows: list[dict], step: float = 1.0, thick_seconds: float = 1.0) -> dict:
    """A cumshot survives one non-spraying frame so a single miss does not split it."""
    shots = []
    open_shot = None
    gap = 0
    expressions: dict[str, int] = {}
    peak = 0
    end_pct = 0
    penises: dict[str, dict] = {}

    def blank_penis(side: str, mark: str) -> dict:
        return {
            "side": side,
            "mark": mark,
            "spraying_frames": 0,
            "ropes_max": 0,
            "thickness": "none",
            "amount": "none",
            "lands_on": [],
        }

    def absorb(bucket: dict, penis: dict) -> None:
        if penis["spraying"] or penis["ropes"] > 0:
            bucket["spraying_frames"] += 1
        bucket["ropes_max"] = max(bucket["ropes_max"], penis["ropes"])
        if _rank(penis["thickness"], THICKNESS) > _rank(bucket["thickness"], THICKNESS):
            bucket["thickness"] = penis["thickness"]
        if _rank(penis["amount"], AMOUNTS) > _rank(bucket["amount"], AMOUNTS):
            bucket["amount"] = penis["amount"]
        if bucket["mark"] == "none" and penis["mark"] != "none":
            bucket["mark"] = penis["mark"]
        for zone in penis["lands_on"]:
            if zone not in bucket["lands_on"]:
                bucket["lands_on"].append(zone)

    def close(at: str) -> None:
        nonlocal open_shot
        if open_shot is None:
            return
        open_shot["leave_by"] = at
        open_shot["penises"] = list(open_shot["penises"].values())
        shots.append(open_shot)
        open_shot = None

    for row in rows:
        vlm = row["vlm"]
        expressions[vlm["expression"]] = expressions.get(vlm["expression"], 0) + 1
        peak = max(peak, vlm["coverage_pct"])
        end_pct = vlm["coverage_pct"]
        if not _mid(vlm):
            gap += 1
            if gap >= 2:
                close(row["clock"])
            continue
        gap = 0
        if open_shot is None:
            open_shot = {
                "n": len(shots) + 1,
                "enter": row["clock"],
                "file": row["file"],
                "frames": [],
                "penises": {},
            }
        open_shot["frames"].append(row["file"])
        for penis in vlm["penises"]:
            if not penis["spraying"] and penis["ropes"] == 0:
                continue
            key = penis["side"]
            bucket = open_shot["penises"].get(key)
            if bucket is None:
                bucket = blank_penis(penis["side"], penis["mark"])
                open_shot["penises"][key] = bucket
            absorb(bucket, penis)
            total = penises.get(key)
            if total is None:
                total = blank_penis(penis["side"], penis["mark"])
                penises[key] = total
            absorb(total, penis)
    if rows and open_shot is not None:
        close(rows[-1]["clock"])

    mid_frames = [row["file"] for row in rows if _mid(row["vlm"])]
    thick_runs = _held_runs(rows, _thick, step, thick_seconds)
    by_penis = sorted(
        penises.values(),
        key=lambda item: (item["ropes_max"], item["spraying_frames"]),
        reverse=True,
    )
    return {
        "cumshot_count": len(shots),
        "cumshots": shots,
        "mid_shot_count": len(mid_frames),
        "mid_shots": mid_frames,
        "thick_seconds": thick_seconds,
        "thick_rope_count": len(thick_runs),
        "thick_ropes": thick_runs,
        "coverage_pct_peak": peak,
        "coverage_pct_end": end_pct,
        "expressions": expressions,
        "by_penis": by_penis,
    }


def _meta(folder: Path) -> tuple[float, float]:
    start, step = 0.0, 1.0
    meta = folder / "FLUID.json"
    if not meta.exists():
        return start, step
    try:
        payload = json.loads(meta.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return start, step
    return float(payload.get("start_sec") or 0), float(payload.get("step_sec") or 1)


def _clock(start: float, step: float, index: int) -> str:
    sec = start + index * step
    whole = int(sec)
    clock = f"{whole // 60:02d}:{whole % 60:02d}"
    if step < 1:
        clock += f".{int(round((sec - whole) * 10)):d}"
    return clock


def _thick(vlm: dict) -> bool:
    return any(
        penis["ropes"] > 0 and penis["thickness"] in {"medium", "thick"}
        for penis in vlm["penises"]
    )


def _usable(row: dict) -> bool:
    vlm = row.get("vlm")
    return isinstance(vlm, dict) and "penises" in vlm and "coverage_pct" in vlm


def _run_pick(folder: Path, out: Path) -> None:
    files = sorted(folder.glob("*.jpg"))
    done: dict[str, dict] = {}
    if out.exists():
        prior = json.loads(out.read_text(encoding="utf-8"))
        for row in prior.get("frames") or []:
            if isinstance(row.get("pick"), dict) and "word" in row["pick"]:
                done[row["file"]] = row
    rows = []
    counts: dict[str, int] = {}
    for path in files:
        row = done.get(path.name) or {"file": path.name}
        if "pick" not in row:
            try:
                row["pick"] = _pick(path)
                row.pop("pick_error", None)
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError, RuntimeError) as exc:
                row["pick_error"] = str(exc)
            print(f"{path.name} {row.get('pick') or row.get('pick_error')}", flush=True)
        word = (row.get("pick") or {}).get("word", "skip")
        counts[word] = counts.get(word, 0) + 1
        rows.append(row)
        out.write_text(json.dumps({
            "folder": str(folder),
            "model": MODEL,
            "pass": "pick",
            "frame_count": len(files),
            "counts": counts,
            "frames": rows,
        }, indent=2) + "\n", encoding="utf-8")
    pick_root = folder / "pick"
    if pick_root.exists():
        shutil.rmtree(pick_root)
    for row in rows:
        word = (row.get("pick") or {}).get("word")
        if word in {None, "skip"}:
            continue
        dest = pick_root / word.replace(" ", "_")
        dest.mkdir(parents=True, exist_ok=True)
        shutil.copy2(folder / row["file"], dest / row["file"])
    print(json.dumps({"scored": len(rows), "counts": counts, "pick": str(pick_root)}, indent=2))


def _run_midflight(folder: Path, out: Path) -> None:
    start, step = _meta(folder)
    files = sorted(folder.glob("f_*.jpg"))
    rows = []
    kept = []
    for path in files:
        index = int(path.stem.split("_")[1]) - 1
        row = {"file": path.name, "clock": _clock(start, step, index)}
        try:
            row["flight"] = _midflight(path)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError, RuntimeError) as exc:
            row["flight_error"] = str(exc)
        if row.get("flight", {}).get("in_flight"):
            kept.append(path.name)
        print(f"{row['clock']} {path.name} {row.get('flight') or row.get('flight_error')}", flush=True)
        rows.append(row)
    dest = folder / "mid_flight"
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir()
    for name in kept:
        shutil.copy2(folder / name, dest / name)
    payload = {
        "folder": str(folder),
        "model": MODEL,
        "pass": "midflight",
        "frame_count": len(files),
        "in_flight": kept,
        "frames": rows,
    }
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"in_flight": kept}, indent=2))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--frames", type=Path, required=True)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--from", dest="start_file", default="")
    ap.add_argument("--thick-seconds", type=float, default=1.0)
    ap.add_argument("--pass", dest="which", default="full", choices=("full", "midflight", "pick"))
    ap.add_argument("--only", default="")
    args = ap.parse_args()
    folder = args.frames.resolve()
    if args.which == "midflight":
        _run_midflight(folder, args.out.resolve() if args.out else folder / "FLIGHT_VLM.json")
        return
    if args.which == "pick":
        _run_pick(folder, args.out.resolve() if args.out else folder / "REFS_VLM.json")
        return
    out = args.out.resolve() if args.out else folder / "FLUID_VLM.json"
    wanted = {name.strip() for name in args.only.split(",") if name.strip()}
    files = sorted(folder.glob("f_*.jpg"))
    if args.start_file:
        files = [path for path in files if path.name >= args.start_file]
    if wanted:
        files = [path for path in files if path.name in wanted]
    done: dict[str, dict] = {}
    if out.exists() and not wanted:
        prior = json.loads(out.read_text(encoding="utf-8"))
        for row in prior.get("frames") or []:
            if _usable(row):
                done[row["file"]] = row
    rows = []
    for path in files:
        index = int(path.stem.split("_")[1]) - 1
        start, step = _meta(folder)
        row = done.get(path.name) or {"file": path.name, "clock": _clock(start, step, index)}
        if not _usable(row):
            try:
                row["vlm"] = _vlm(path)
                row.pop("vlm_error", None)
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError, RuntimeError) as exc:
                row["vlm_error"] = str(exc)
            print(f"{row['clock']} {path.name} {row.get('vlm') or row.get('vlm_error')}", flush=True)
        rows.append(row)
        if not wanted:
            out.write_text(json.dumps({"folder": str(folder), "model": MODEL, "frames": rows}, indent=2) + "\n", encoding="utf-8")
    scored = [row for row in rows if _usable(row)]
    _, step = _meta(folder)
    summary = tally(scored, step, args.thick_seconds)
    mid_dir = folder / "mid_shots"
    if mid_dir.exists():
        shutil.rmtree(mid_dir)
    mid_dir.mkdir()
    for name in summary["mid_shots"]:
        src = folder / name
        if src.exists():
            shutil.copy2(src, mid_dir / name)
    payload = {
        "folder": str(folder),
        "model": MODEL,
        "count_from": args.start_file,
        "frame_count": len(files),
        "scored": len(scored),
        "errors": sum(1 for row in rows if "vlm_error" in row),
        **summary,
        "frames": rows,
    }
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    brief = {key: payload[key] for key in (
        "count_from", "scored", "errors", "cumshot_count", "mid_shot_count",
        "thick_rope_count", "thick_seconds", "coverage_pct_peak", "coverage_pct_end",
        "expressions", "by_penis",
    )}
    brief["cumshots"] = [
        {"n": shot["n"], "enter": shot["enter"], "leave_by": shot["leave_by"], "frames": len(shot["frames"]), "penises": shot["penises"]}
        for shot in summary["cumshots"]
    ]
    print(json.dumps(brief, indent=2))


if __name__ == "__main__":
    main()
