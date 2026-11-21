"""Local HTML review for a Manual Analysis MATRIX board.

Tabs: Cards · Prompts · Image Matrix · Grades. Left rail: Runs. Right rail: card metadata.

Usage:
  python scripts/matrix_board_review.py
  python scripts/matrix_board_review.py --matrix manual_analysis/matrices/type_coverage_board/MATRIX.json
  python scripts/matrix_board_review.py --port 8792 --open
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import sys
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

_SCRIPTS = Path(__file__).resolve().parent
_PIPELINE = _SCRIPTS.parent
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from comfyui_harness.prompt_recipe import PromptRecipe  # noqa: E402
from db_paths import MATRIX_SEEDS_OUT  # noqa: E402
from run_focus_matrix import (  # noqa: E402
    _part_order_for_phase,
    _quality_for_run,
    apply_checkpoint,
    load_matrix,
    phase_subjects,
    select_checkpoints,
)

DEFAULT_MATRIX = (
    _PIPELINE / "manual_analysis" / "matrices" / "type_coverage_board" / "MATRIX.json"
)


def _parse_session_name(name: str, matrix_id: str, ckpt_ids: list[str], phase_ids: list[str]) -> dict:
    """Best-effort split: {matrix_id}_{ckpt}_{phase_id}."""
    out = {"session": name, "ckpt_id": None, "phase_id": None, "board": None}
    if name.startswith(matrix_id + "_"):
        out["board"] = matrix_id
        rest = name[len(matrix_id) + 1 :]
    else:
        # other boards — first segment until known pattern fails
        out["board"] = name.split("_board")[0] + "_board" if "_board" in name else name.split("_")[0]
        rest = name
        if name.startswith(out["board"] + "_"):
            rest = name[len(out["board"]) + 1 :]
    for ck in sorted(ckpt_ids, key=len, reverse=True):
        if rest.startswith(ck + "_"):
            out["ckpt_id"] = ck
            phase = rest[len(ck) + 1 :]
            out["phase_id"] = phase if phase in phase_ids or phase else phase
            return out
    # unknown ckpt — try phase at end
    for ph in sorted(phase_ids, key=len, reverse=True):
        if rest.endswith("_" + ph) or rest == ph:
            out["phase_id"] = ph
            out["ckpt_id"] = rest[: -(len(ph) + 1)] if rest.endswith("_" + ph) else None
            return out
    out["ckpt_id"] = rest
    return out


def list_matrix_runs(
    matrix_id: str,
    ckpt_ids: list[str],
    phase_ids: list[str],
    *,
    board_only: bool = True,
    limit: int = 80,
) -> list[dict]:
    root = MATRIX_SEEDS_OUT / "matrix"
    if not root.is_dir():
        return []
    dirs = [d for d in root.iterdir() if d.is_dir()]
    dirs.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    rows: list[dict] = []
    for d in dirs:
        if board_only and not d.name.startswith(matrix_id):
            continue
        pngs = sorted(d.glob("*.png"))
        if not pngs:
            pngs = sorted(d.rglob("*.png"))
        meta = _parse_session_name(d.name, matrix_id, ckpt_ids, phase_ids)
        rows.append(
            {
                "id": d.name,
                "mtime": d.stat().st_mtime,
                "mtime_iso": time.strftime("%Y-%m-%d %H:%M", time.localtime(d.stat().st_mtime)),
                "png_count": len(pngs),
                "board": meta["board"],
                "ckpt_id": meta["ckpt_id"],
                "phase_id": meta["phase_id"],
                "pngs": [
                    {
                        "name": p.name,
                        "rel": p.relative_to(MATRIX_SEEDS_OUT).as_posix(),
                    }
                    for p in pngs[:48]
                ],
            }
        )
        if len(rows) >= limit:
            break
    return rows


def _compose_cell(matrix: dict, ckpt: dict, phase: dict, subject: dict) -> dict:
    m = apply_checkpoint(matrix, ckpt)
    lock = m["lock"]
    part_order = _part_order_for_phase(m, phase)
    quality = _quality_for_run(m, phase, lock)
    neg_base = str(m.get("neg_base") or phase.get("neg_base") or ckpt.get("neg_base") or "")
    negs = [neg_base]
    if phase.get("use_opposite_neg") and subject.get("neg_opposite"):
        negs.append(subject["neg_opposite"])
    recipe = PromptRecipe(
        quality=quality,
        subject=subject["subject"],
        act=phase["act"],
        camera=phase.get("camera") or m.get("camera") or "",
        negatives=negs,
        part_order=part_order,
        dedupe_chunks=bool(
            phase.get("dedupe_chunks", m.get("dedupe_chunks", (m.get("lock") or {}).get("dedupe_chunks")))
        ),
    )
    pos, neg = recipe.render()
    repeats = recipe.repeat_report()
    session = f"{m['run']['session_prefix']}_{phase['id']}"
    seed = int(m["lock"].get("seed") or 172100)
    key = subject["key"]
    slug = "".join(c if c.isalnum() or c in "-_" else "-" for c in key)[:40]
    keys = [s["key"] for s in phase_subjects(m, phase)]
    idx = keys.index(key) if key in keys else 0
    run_name = f"00_{idx:02d}_{slug}_s{seed}"
    session_dir = MATRIX_SEEDS_OUT / "matrix" / session
    hits = sorted(session_dir.glob(f"{run_name}*.png")) if session_dir.is_dir() else []
    if not hits and session_dir.is_dir():
        hits = sorted(session_dir.glob(f"*{slug}*.png"))
    png_rel = hits[0].relative_to(MATRIX_SEEDS_OUT).as_posix() if hits else None
    return {
        "type_key": key,
        "ckpt_id": ckpt["id"],
        "phase_id": phase["id"],
        "checkpoint": ckpt["checkpoint"],
        "family": ckpt.get("family"),
        "steps": ckpt.get("steps") or lock.get("steps"),
        "cfg": ckpt.get("cfg") or lock.get("cfg"),
        "sampler": ckpt.get("sampler") or lock.get("sampler"),
        "scheduler": ckpt.get("scheduler") or lock.get("scheduler"),
        "loras": ckpt.get("loras") or lock.get("loras") or [],
        "seed": seed,
        "part_order": list(part_order),
        "parts": {
            "quality": quality,
            "camera": recipe.camera,
            "subject": recipe.subject,
            "act": recipe.act,
        },
        "neg_parts": negs,
        "positive": pos,
        "negative": neg,
        "repeated_chunks": [{"chunk": c, "count": n} for c, n in repeats],
        "dedupe_chunks": recipe.dedupe_chunks,
        "session": session,
        "run_name": run_name,
        "png": png_rel,
        "type_ref": subject.get("type_ref"),
    }


def build_payload(matrix_path: Path) -> dict:
    matrix = load_matrix(matrix_path)
    ckpts = select_checkpoints(matrix, None)
    phases = list(matrix.get("phases") or [])
    subjects = list(matrix.get("subjects") or [])
    cells = []
    for ckpt in ckpts:
        for phase in phases:
            for sub in subjects:
                cells.append(_compose_cell(matrix, ckpt, phase, sub))

    def tokset(s: str) -> set[str]:
        return {t.strip().lower() for t in s.split(",") if t.strip()}

    if subjects:
        shared = tokset(subjects[0]["subject"])
        for s in subjects[1:]:
            shared &= tokset(s["subject"])
    else:
        shared = set()
    type_keywords = {}
    for s in subjects:
        own = sorted(tokset(s["subject"]) - shared)
        type_keywords[s["key"]] = own
    grades_path = matrix_path.parent / "GRADES.md"
    matrix_id = matrix["id"]
    ckpt_ids = [c["id"] for c in ckpts]
    phase_ids = [p["id"] for p in phases]
    runs = list_matrix_runs(matrix_id, ckpt_ids, phase_ids, board_only=True)
    expected_sessions = sorted({c["session"] for c in cells})
    have = {r["id"] for r in runs}
    return {
        "matrix_id": matrix_id,
        "matrix_path": str(matrix_path),
        "matrix_version": matrix.get("version"),
        "version_note": matrix.get("version_note") or "",
        "hypothesis": matrix.get("hypothesis") or "",
        "seed": (matrix.get("lock") or {}).get("seed"),
        "grades_md": grades_path.read_text(encoding="utf-8") if grades_path.is_file() else "",
        "ckpt_ids": ckpt_ids,
        "phase_ids": phase_ids,
        "type_keys": [s["key"] for s in subjects],
        "shared_subject_tokens": sorted(shared),
        "type_keywords": type_keywords,
        "cells": cells,
        "out_root": str(MATRIX_SEEDS_OUT),
        "runs": runs,
        "expected_sessions": expected_sessions,
        "missing_sessions": [s for s in expected_sessions if s not in have],
        "png_hit": sum(1 for c in cells if c.get("png")),
        "png_miss": sum(1 for c in cells if not c.get("png")),
    }


HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>Matrix Board Review</title>
<style>
:root {
  --bg: #14181c; --panel: #1c2329; --text: #e8eef2; --muted: #8a9aa6;
  --accent: #3d9a7a; --line: #2a343c; --chip: #243038; --warn: #c4a35a;
  --fail: #c45c5c; --pass: #3d9a7a;
  --rail: 300px;
  --meta-rail: 340px;
  font-family: "Segoe UI", system-ui, sans-serif;
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--text); }
header {
  position: sticky; top: 0; z-index: 5;
  background: #101418ee; backdrop-filter: blur(8px);
  border-bottom: 1px solid var(--line);
  padding: 12px 20px; display: flex; flex-wrap: wrap; gap: 12px; align-items: center;
  margin-right: 0;
}
body.rail-open header, body.rail-open main { margin-left: var(--rail); }
body.meta-open header, body.meta-open main { margin-right: var(--meta-rail); }
header h1 { font-size: 1.05rem; margin: 0; font-weight: 600; }
header .meta { color: var(--muted); font-size: 0.85rem; }
.tabs { display: flex; gap: 6px; margin-left: auto; }
.tabs button, .filters select, .filters button, .runs-body button, .runs-head button, .meta-body button {
  background: var(--chip); color: var(--text); border: 1px solid var(--line);
  border-radius: 6px; padding: 6px 12px; cursor: pointer; font-size: 0.85rem;
}
.tabs button.active { background: var(--accent); border-color: var(--accent); color: #04120c; font-weight: 600; }
#boardRefresh {
  order: -1; flex-shrink: 0;
  width: 36px; height: 36px; padding: 0;
  display: inline-flex; align-items: center; justify-content: center;
  border-radius: 8px; background: var(--chip); color: var(--text);
  border: 1px solid var(--line); cursor: pointer;
}
#boardRefresh svg { width: 18px; height: 18px; display: block; }
#boardRefresh.run-done {
  background: #2f8f6e; border-color: #3d9a7a; color: #04120c;
}
#boardRefresh.run-pending {
  background: #a84848; border-color: #c45c5c; color: #fff;
}
#boardRefresh:disabled { opacity: 0.7; }
#boardRefresh.spinning svg { animation: spin .8s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
.header-title { flex: 1; min-width: 140px; }
.filters .size-row { display: inline-flex; align-items: center; gap: 8px; color: var(--muted); font-size: 0.8rem; }
.filters .size-row input[type=range] { width: 120px; accent-color: var(--accent); }
.gate {
  border: 1px dashed var(--line); border-radius: 12px; background: #161c21;
  padding: 36px 20px; text-align: center; color: var(--muted);
}
.gate strong { display: block; color: var(--text); font-size: 1rem; margin-bottom: 8px; }
.gate button { margin-top: 14px; }
.gate .meta { margin-top: 6px; font-size: 0.8rem; }
.pcard {
  background: var(--panel); border: 1px solid var(--line); border-radius: 10px;
  margin-bottom: 10px; overflow: hidden;
}
.pcard > .pcard-head {
  display: flex; align-items: flex-start; gap: 8px; width: 100%;
  background: #161c21; border: none; color: var(--text);
  padding: 10px 14px; cursor: pointer; text-align: left; font-size: 0.9rem;
}
.pcard > .pcard-head:hover { background: #1a2228; }
.pcard .pcard-twist { color: var(--muted); width: 14px; flex-shrink: 0; margin-top: 2px; }
.pcard .pcard-title { flex: 1; font-weight: 600; }
.pcard .pcard-sub { display: block; font-weight: 400; color: var(--muted); font-size: 0.75rem; margin-top: 2px; }
.pcard .pcard-body { display: none; padding: 4px 14px 14px; border-top: 1px solid var(--line); }
.pcard.open > .pcard-body { display: block; }
.pcard .pcard-body h3 { margin: 12px 0 6px; font-size: 0.85rem; color: var(--muted); text-transform: uppercase; letter-spacing: .04em; }
main { padding: 16px 20px 48px; max-width: 1600px; margin: 0 auto; transition: margin .2s ease; }
.panel { display: none; }
.panel.active { display: block; }
.filters { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 14px; align-items: center; }
.filters label { color: var(--muted); font-size: 0.8rem; }
.card {
  background: var(--panel); border: 1px solid var(--line); border-radius: 10px;
  padding: 14px 16px; margin-bottom: 12px;
}
.card h2 { margin: 0 0 8px; font-size: 1rem; }
.card h3 { margin: 12px 0 6px; font-size: 0.85rem; color: var(--muted); text-transform: uppercase; letter-spacing: .04em; }
.chips { display: flex; flex-wrap: wrap; gap: 6px; margin: 8px 0; }
.chip {
  background: var(--chip); border: 1px solid var(--line); border-radius: 999px;
  padding: 2px 10px; font-size: 0.78rem; color: var(--muted);
}
.chip.key { color: #d8c48a; border-color: #5a4e2e; background: #2a2618; }
.chip.shared { opacity: 0.65; }
.chip.warn { color: var(--warn); border-color: #5a4e2e; }
.chip.ok { color: #9ddec4; border-color: #2e5a4a; }
pre.prompt {
  white-space: pre-wrap; word-break: break-word;
  background: #0e1215; border: 1px solid var(--line); border-radius: 8px;
  padding: 10px 12px; font-size: 0.78rem; line-height: 1.45; margin: 0;
}
.mark { background: #3a3420; color: #f0e2a8; border-radius: 3px; padding: 0 2px; }
.grid {
  display: grid;
  grid-template-columns: 140px repeat(auto-fill, minmax(140px, 1fr));
  gap: 8px; align-items: start;
}
.grid .corner, .grid .colh, .grid .rowh {
  font-size: 0.72rem; color: var(--muted); padding: 4px;
}
.grid .colh { text-align: center; font-weight: 600; }
.grid .rowh { font-weight: 600; color: var(--text); position: sticky; left: 0; background: var(--bg); }
.thumb {
  aspect-ratio: 832/1216; background: #0a0d10; border: 1px solid var(--line);
  border-radius: 8px; overflow: hidden; cursor: zoom-in; position: relative;
}
.thumb img { width: 100%; height: 100%; object-fit: cover; display: block; }
.thumb .miss { display:flex; align-items:center; justify-content:center; height:100%;
  color: var(--muted); font-size: 0.7rem; padding: 8px; text-align: center; }
.thumb:hover { border-color: var(--accent); }
#lightbox {
  display: none; position: fixed; inset: 0; background: #000c; z-index: 40;
  align-items: center; justify-content: center; padding: 24px;
}
#lightbox.open { display: flex; }
#lightbox img { max-width: min(90vw, 720px); max-height: 90vh; border-radius: 8px; }
#lightbox .cap {
  position: absolute; bottom: 16px; left: 50%; transform: translateX(-50%);
  background: #000a; padding: 8px 14px; border-radius: 8px; font-size: 0.8rem; max-width: 90vw;
}
.grades { font-size: 0.85rem; line-height: 1.5; white-space: pre-wrap; color: var(--muted); }
.row { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
@media (max-width: 900px) { .row { grid-template-columns: 1fr; } }

/* —— Grades UI —— */
.grades-wrap { display: flex; flex-direction: column; gap: 14px; }
.grades-hero {
  background: var(--panel); border: 1px solid var(--line); border-radius: 12px;
  padding: 16px 18px;
}
.grades-hero h2 { margin: 0 0 6px; font-size: 1.1rem; }
.grades-hero .lede { color: var(--muted); font-size: 0.85rem; margin: 0 0 10px; }
.grades-table-wrap {
  overflow: auto; border: 1px solid var(--line); border-radius: 12px; background: var(--panel);
}
.grades-table { width: 100%; border-collapse: collapse; font-size: 0.85rem; }
.grades-table th, .grades-table td {
  padding: 10px 12px; border-bottom: 1px solid var(--line); text-align: left; vertical-align: top;
}
.grades-table th {
  background: #161c21; color: var(--muted); font-size: 0.72rem;
  text-transform: uppercase; letter-spacing: .04em; position: sticky; top: 0;
}
.grades-table tr:last-child td { border-bottom: none; }
.grades-table td.empty { color: #3a4650; font-style: italic; }
.grades-table .ckpt-cell { font-weight: 600; white-space: nowrap; }
.grades-section {
  background: var(--panel); border: 1px solid var(--line); border-radius: 12px; padding: 14px 16px;
}
.grades-section h3 { margin: 0 0 8px; font-size: 0.9rem; }
.grades-section pre {
  margin: 0; white-space: pre-wrap; color: var(--muted); font-size: 0.8rem;
  font-family: ui-monospace, Consolas, monospace;
}
.grades-empty { color: var(--muted); padding: 24px; text-align: center; }

/* —— A/B compare —— */
.ab-bar { display: flex; flex-wrap: wrap; gap: 8px; align-items: end; margin-bottom: 14px; }
.ab-bar label { display: flex; flex-direction: column; gap: 4px; color: var(--muted); font-size: 0.75rem; }
.ab-stage {
  display: grid; grid-template-columns: 1fr 1fr; gap: 16px; align-items: start;
}
@media (max-width: 900px) { .ab-stage { grid-template-columns: 1fr; } }
.ab-slot {
  background: var(--panel); border: 1px solid var(--line); border-radius: 12px; overflow: hidden;
}
.ab-slot .ab-label {
  display: flex; align-items: center; gap: 8px; padding: 10px 12px;
  background: #161c21; border-bottom: 1px solid var(--line); font-size: 0.85rem;
}
.ab-slot .ab-label .tag {
  background: var(--chip); border: 1px solid var(--line); border-radius: 4px;
  padding: 1px 6px; font-size: 0.7rem; color: var(--muted); font-weight: 700;
}
.ab-slot .ab-img {
  aspect-ratio: 832/1216; background: #0a0d10; cursor: zoom-in;
}
.ab-slot .ab-img img { width: 100%; height: 100%; object-fit: cover; display: block; }
.ab-slot .ab-img .miss {
  display:flex; align-items:center; justify-content:center; height:100%;
  color: var(--muted); font-size: 0.8rem;
}
.ab-slot .ab-meta { padding: 10px 12px; font-size: 0.75rem; color: var(--muted); line-height: 1.4; }
.ab-empty { color: var(--muted); font-size: 0.85rem; padding: 24px; text-align: center; border: 1px dashed var(--line); border-radius: 12px; }
.matrix-extra { margin-top: 18px; padding-top: 12px; border-top: 1px solid var(--line); }

/* —— Runs rail (LEFT) —— */
.runs-rail {
  position: fixed; top: 0; left: 0; bottom: 0; z-index: 30;
  width: 0; pointer-events: none;
}
.runs-tab {
  pointer-events: auto;
  position: absolute; top: 72px; left: 0;
  writing-mode: vertical-rl; text-orientation: mixed;
  background: var(--panel); color: var(--text); border: 1px solid var(--line);
  border-left: none; border-radius: 0 8px 8px 0;
  padding: 14px 8px; cursor: pointer; font-size: 0.8rem; letter-spacing: .06em;
  box-shadow: 4px 0 16px #0006;
}
body.rail-open .runs-tab { left: var(--rail); }
.runs-body {
  pointer-events: auto;
  position: absolute; top: 0; left: 0; bottom: 0; width: var(--rail);
  background: #12171b; border-right: 1px solid var(--line);
  transform: translateX(-100%); transition: transform .2s ease;
  display: flex; flex-direction: column; overflow: hidden;
}
body.rail-open .runs-body { transform: translateX(0); }

/* —— Metadata rail (RIGHT) —— */
.meta-rail {
  position: fixed; top: 0; right: 0; bottom: 0; z-index: 30;
  width: 0; pointer-events: none;
}
.meta-tab {
  pointer-events: auto;
  position: absolute; top: 72px; right: 0;
  writing-mode: vertical-rl; text-orientation: mixed;
  background: var(--panel); color: var(--text); border: 1px solid var(--line);
  border-right: none; border-radius: 8px 0 0 8px;
  padding: 14px 8px; cursor: pointer; font-size: 0.8rem; letter-spacing: .06em;
  box-shadow: -4px 0 16px #0006;
}
body.meta-open .meta-tab { right: var(--meta-rail); }
.meta-body {
  pointer-events: auto;
  position: absolute; top: 0; right: 0; bottom: 0; width: var(--meta-rail);
  background: #12171b; border-left: 1px solid var(--line);
  transform: translateX(100%); transition: transform .2s ease;
  display: flex; flex-direction: column; overflow: hidden;
}
body.meta-open .meta-body { transform: translateX(0); }
.meta-head {
  display: flex; align-items: center; gap: 6px;
  padding: 12px 12px 8px; border-bottom: 1px solid var(--line); flex-shrink: 0;
}
.meta-head strong { flex: 1; font-size: 0.9rem; }
.meta-head button { padding: 4px 8px; font-size: 0.75rem; }
.meta-scroll { overflow: auto; flex: 1; padding: 10px 12px 24px; }
.meta-scroll h3 { margin: 12px 0 6px; font-size: 0.75rem; color: var(--muted); text-transform: uppercase; letter-spacing: .04em; }
.meta-scroll .meta-empty { color: var(--muted); font-size: 0.85rem; padding: 12px 4px; }
.meta-hero {
  width: 100%; aspect-ratio: 832/1216; object-fit: cover;
  border-radius: 8px; border: 1px solid var(--line); background: #0a0d10; cursor: zoom-in;
}

/* —— Baseball cards —— */
.bb-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(var(--bb-min, 180px), 1fr));
  gap: 16px;
}
.bb-card {
  background: linear-gradient(160deg, #1e262c 0%, #14191e 100%);
  border: 2px solid #3a4650;
  border-radius: 12px;
  padding: 8px;
  cursor: pointer;
  box-shadow: 0 8px 20px #0007;
  transition: transform .15s ease, border-color .15s ease, box-shadow .15s ease;
}
.bb-card:hover { transform: translateY(-3px); border-color: var(--accent); }
.bb-card.selected {
  border-color: #d4b45a;
  box-shadow: 0 0 0 2px #d4b45a55, 0 10px 24px #000a;
}
.bb-frame {
  background: #0a0d10; border-radius: 8px; overflow: hidden;
  aspect-ratio: 832/1216; border: 1px solid #2a343c; position: relative;
}
.bb-frame img { width: 100%; height: 100%; object-fit: cover; display: block; }
.bb-frame .miss {
  display:flex; align-items:center; justify-content:center; height:100%;
  color: var(--muted); font-size: 0.75rem; text-align: center; padding: 8px;
}
.bb-plate {
  margin-top: 8px; padding: 6px 4px 2px;
  border-top: 1px solid #3a4650;
  text-align: center;
}
.bb-name { font-weight: 700; font-size: 0.82rem; letter-spacing: .02em; }
.bb-stats { color: var(--muted); font-size: 0.68rem; margin-top: 2px; line-height: 1.35; }
.bb-badge {
  position: absolute; top: 6px; left: 6px;
  background: #000a; color: #d4b45a; font-size: 0.65rem;
  padding: 2px 6px; border-radius: 4px; border: 1px solid #5a4e2e;
}

.runs-head {
  display: flex; align-items: center; gap: 6px;
  padding: 12px 12px 8px; border-bottom: 1px solid var(--line);
  flex-shrink: 0;
}
.runs-head strong { flex: 1; font-size: 0.9rem; }
.runs-head button { padding: 4px 8px; font-size: 0.75rem; }
.runs-tools {
  padding: 8px 12px; border-bottom: 1px solid var(--line);
  font-size: 0.75rem; color: var(--muted); flex-shrink: 0;
}
.runs-tools label { display: flex; align-items: center; gap: 6px; margin-bottom: 6px; cursor: pointer; }
.runs-status { font-size: 0.72rem; color: var(--muted); padding: 0 12px 8px; }
.runs-tree { overflow: auto; flex: 1; padding: 4px 8px 24px; }
.folder {
  border: 1px solid transparent; border-radius: 6px; margin-bottom: 2px;
}
.folder > .rowbtn {
  display: flex; align-items: flex-start; gap: 6px; width: 100%;
  background: transparent; border: none; color: var(--text);
  text-align: left; padding: 6px 8px; cursor: pointer; border-radius: 6px;
  font-size: 0.78rem; line-height: 1.3;
}
.folder > .rowbtn:hover { background: var(--chip); }
.folder.active { border-color: var(--accent); background: #1a2a24; }
.folder .twist { width: 12px; color: var(--muted); flex-shrink: 0; }
.folder .fname { flex: 1; word-break: break-all; }
.folder .meta { color: var(--muted); font-size: 0.68rem; white-space: nowrap; }
.folder .kids { display: none; padding: 0 0 6px 14px; }
.folder.open > .kids { display: block; }
.file {
  display: flex; gap: 8px; align-items: center;
  padding: 4px 6px; border-radius: 4px; cursor: pointer;
  font-size: 0.72rem; color: var(--muted);
}
.file:hover { background: var(--chip); color: var(--text); }
.file .mini {
  width: 28px; height: 40px; border-radius: 3px; object-fit: cover;
  background: #0a0d10; border: 1px solid var(--line); flex-shrink: 0;
}
.group-h {
  font-size: 0.7rem; text-transform: uppercase; letter-spacing: .05em;
  color: var(--muted); padding: 10px 8px 4px; font-weight: 600;
}
.chip.tog { cursor: pointer; user-select: none; }
.chip.tog.on { color: #9ddec4; border-color: #2e5a4a; background: #1a2a24; }
.chip.tog.off { opacity: 0.45; }
.lib {
  border: 1px solid var(--line); border-radius: 10px; margin-bottom: 12px;
  background: var(--panel); overflow: hidden;
}
.lib > .lib-head {
  display: flex; align-items: center; gap: 10px; width: 100%;
  background: #161c21; border: none; color: var(--text);
  padding: 10px 14px; cursor: pointer; text-align: left; font-size: 0.9rem;
}
.lib > .lib-head:hover { background: #1a2228; }
.lib .lib-twist { color: var(--muted); width: 14px; }
.lib .lib-meta { color: var(--muted); font-size: 0.75rem; margin-left: auto; }
.lib .lib-body { display: none; padding: 8px 12px 14px; border-top: 1px solid var(--line); }
.lib.open > .lib-body { display: block; }
.lib .lib-body .grid { margin-top: 4px; }

</style>
</head>
<body class="rail-open">
<header>
  <button type="button" id="boardRefresh" title="Reload prompts + runs from disk" aria-label="Refresh">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
      <path d="M21 12a9 9 0 1 1-2.6-6.3"/>
      <polyline points="21 3 21 9 15 9"/>
    </svg>
  </button>
  <div class="header-title">
    <h1 id="title">Matrix Board Review</h1>
    <div class="meta" id="meta"></div>
  </div>
  <div class="tabs">
    <button type="button" data-tab="cards" class="active">Cards</button>
    <button type="button" data-tab="prompts">Prompts</button>
    <button type="button" data-tab="images">Image Matrix</button>
    <button type="button" data-tab="grades">Grades</button>
  </div>
</header>
<main>
  <section id="tab-cards" class="panel active">
    <div class="filters">
      <label>Type <select id="cardTypeSel"></select></label>
      <label>Checkpoint <select id="cardCkptSel"></select></label>
      <label>Phase <select id="cardPhaseSel"></select></label>
      <span class="size-row">
        Size
        <input type="range" id="cardSize" min="120" max="320" step="10" value="180"/>
        <span id="cardSizeVal">180px</span>
      </span>
      <button type="button" id="cardShowBtn">Show cards</button>
      <button type="button" id="cardHideBtn" style="display:none">Hide cards</button>
      <span class="meta">Click a card for metadata on the right.</span>
    </div>
    <div id="bbGate" class="gate">
      <strong>Cards are hidden</strong>
      Images stay unloaded until you show them.
      <div class="meta" id="cardGateMeta"></div>
      <button type="button" id="cardShowBtnGate">Show cards</button>
    </div>
    <div class="bb-grid" id="bbGrid" style="display:none"></div>
  </section>
  <section id="tab-prompts" class="panel">
    <div class="filters">
      <label>Type <select id="typeSel"></select></label>
      <label>Checkpoint <select id="ckptSel"></select></label>
      <label>Camera / phase <select id="phaseSel"></select></label>
      <button type="button" id="promptExpandAll">Expand all</button>
      <button type="button" id="promptCollapseAll">Condense all</button>
    </div>
    <div id="promptCards"></div>
  </section>
  <section id="tab-images" class="panel">
    <div class="filters" id="imgFilters">
      <span class="meta">A/B compare — pick type, phase, and two checkpoints. No images load until both sides are set.</span>
    </div>
    <div class="ab-bar">
      <label>Type <select id="abTypeSel"></select></label>
      <label>Phase <select id="abPhaseSel"></select></label>
      <label>A <select id="abCkptA"></select></label>
      <label>B <select id="abCkptB"></select></label>
      <button type="button" id="abSwap">Swap A/B</button>
      <button type="button" id="abClear">Clear</button>
    </div>
    <div id="abStage"></div>
    <div class="matrix-extra">
      <div class="filters">
        <button type="button" id="matrixShowBtn">Show full matrix</button>
        <button type="button" id="matrixHideBtn" style="display:none">Hide full matrix</button>
        <span class="meta" id="imgHint">Optional grid of libraries (type × phase per checkpoint).</span>
      </div>
      <div id="matrixGate" class="gate" style="display:none"></div>
      <div id="imgMatrixWrap" style="display:none">
        <div class="filters">
          <span class="meta">Checkpoints</span>
          <div class="chips" id="imgCkptChips"></div>
          <button type="button" id="imgAllCkpts">All</button>
          <button type="button" id="imgNoneCkpts">None</button>
          <button type="button" id="imgExpandLibs">Expand libraries</button>
          <button type="button" id="imgCollapseLibs">Condense</button>
        </div>
        <div id="imgGrid"></div>
      </div>
    </div>
  </section>
  <section id="tab-grades" class="panel">
    <div class="grades-wrap" id="gradesBody"></div>
  </section>
</main>

<aside class="runs-rail" id="runsRail">
  <button type="button" class="runs-tab" id="runsTab" title="Toggle matrix runs">Runs</button>
  <div class="runs-body">
    <div class="runs-head">
      <strong>Matrix runs</strong>
      <button type="button" id="runsRefresh" title="Rescan OUT">↻</button>
      <button type="button" id="runsCollapse" title="Collapse">‹</button>
    </div>
    <div class="runs-tools">
      <label><input type="checkbox" id="runsBoardOnly" checked/> this board only</label>
      <button type="button" id="runsClear" style="width:100%">Clear session focus</button>
    </div>
    <div class="runs-status" id="runsStatus"></div>
    <div class="runs-tree" id="runsTree"></div>
  </div>
</aside>

<aside class="meta-rail" id="metaRail">
  <button type="button" class="meta-tab" id="metaTab" title="Toggle card metadata">Meta</button>
  <div class="meta-body">
    <div class="meta-head">
      <strong>Card metadata</strong>
      <button type="button" id="metaClear" title="Clear selection">Clear</button>
      <button type="button" id="metaCollapse" title="Collapse">›</button>
    </div>
    <div class="meta-scroll" id="metaScroll">
      <div class="meta-empty">Select a baseball card to inspect prompts, seed, session, and PNG path.</div>
    </div>
  </div>
</aside>

<div id="lightbox"><img alt=""/><div class="cap"></div></div>
<script>
let DATA = __DATA__;
let focusSession = null; // session folder id when browsing a past run
let openFolders = new Set();
let imgCkptOn = new Set(); // which checkpoints show in Image Matrix
let openLibs = new Set();  // expanded library ids (ckpt ids)
let selectedCardId = null; // type|ckpt|phase for Cards view
let cardsShown = false;    // opt-in before loading card images
let matrixShown = false;   // opt-in for full matrix grid
let cardSizePx = 180;

function $(id){ return document.getElementById(id); }
function highlight(text, keys){
  if(!keys || !keys.length) return escapeHtml(text);
  let out = escapeHtml(text);
  const sorted = [...keys].sort((a,b)=>b.length-a.length);
  for(const k of sorted){
    if(k.length < 3) continue;
    const re = new RegExp('('+escapeReg(k)+')', 'gi');
    out = out.replace(re, '<span class="mark">$1</span>');
  }
  return out;
}
function escapeHtml(s){
  return String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}
function escapeReg(s){ return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); }

function setRail(open){
  document.body.classList.toggle('rail-open', open);
  try { localStorage.setItem('mbr_rail', open ? '1' : '0'); } catch(e){}
}
function setMetaRail(open){
  document.body.classList.toggle('meta-open', open);
  try { localStorage.setItem('mbr_meta', open ? '1' : '0'); } catch(e){}
}
function initRail(){
  let open = true;
  try { open = localStorage.getItem('mbr_rail') !== '0'; } catch(e){}
  setRail(open);
  $('runsTab').onclick = () => setRail(!document.body.classList.contains('rail-open'));
  $('runsCollapse').onclick = () => setRail(false);
  $('runsRefresh').onclick = () => refreshBoard();
  $('runsBoardOnly').onchange = () => refreshBoard();
  $('runsClear').onclick = () => { focusSession = null; renderRuns(); renderImages(); renderCards(); renderAB(); };
}
function initMetaRail(){
  let open = false;
  try { open = localStorage.getItem('mbr_meta') === '1'; } catch(e){}
  setMetaRail(open);
  $('metaTab').onclick = () => setMetaRail(!document.body.classList.contains('meta-open'));
  $('metaCollapse').onclick = () => setMetaRail(false);
  $('metaClear').onclick = () => {
    selectedCardId = null;
    renderCards();
    renderMetaPanel(null);
  };
}

let openPromptCards = new Set();

function fillSelect(selId, values, prefer, allLabel){
  const el = $(selId);
  const prev = prefer !== undefined ? prefer : el.value;
  el.innerHTML = '';
  if(allLabel){
    const o = document.createElement('option');
    o.value = '';
    o.textContent = allLabel;
    el.appendChild(o);
  }
  values.forEach(id => addOpt(selId, id));
  if(prev === '' && allLabel) el.value = '';
  else if(prev && values.includes(prev)) el.value = prev;
  else if(allLabel) el.value = '';
  else if(values.length) el.value = values[0];
}

function boardComplete(){
  const total = (DATA.cells || []).length;
  const hit = DATA.png_hit != null ? DATA.png_hit : (DATA.cells || []).filter(c => c.png).length;
  return total > 0 && hit >= total;
}

function updateRefreshBtn(){
  const btn = $('boardRefresh');
  if(!btn) return;
  const done = boardComplete();
  btn.classList.toggle('run-done', done);
  btn.classList.toggle('run-pending', !done);
  const hit = DATA.png_hit != null ? DATA.png_hit : (DATA.cells || []).filter(c => c.png).length;
  const total = (DATA.cells || []).length;
  btn.title = done
    ? `Board complete — ${hit}/${total} png. Click to refresh.`
    : `Board incomplete — ${hit}/${total} png. Click to refresh.`;
}

function applyData(j){
  DATA = j;
  updateMeta();
  updateRefreshBtn();
  fillSelect('typeSel', DATA.type_keys || [], undefined, '(all types)');
  fillSelect('ckptSel', DATA.ckpt_ids || [], undefined, '(all ckpts)');
  fillSelect('phaseSel', DATA.phase_ids || [], undefined, '(all phases)');
  fillSelect('cardTypeSel', DATA.type_keys || [], undefined, '(all types)');
  fillSelect('cardCkptSel', DATA.ckpt_ids || [], undefined, '(all ckpts)');
  fillSelect('cardPhaseSel', DATA.phase_ids || [], undefined, '(all phases)');
  fillSelect('abTypeSel', DATA.type_keys || [], undefined, null);
  fillSelect('abPhaseSel', DATA.phase_ids || [], undefined, null);
  fillSelect('abCkptA', DATA.ckpt_ids || [], undefined, '(pick A)');
  fillSelect('abCkptB', DATA.ckpt_ids || [], undefined, '(pick B)');
  const ids = DATA.ckpt_ids || [];
  if(!imgCkptOn.size){
    ids.forEach(id => imgCkptOn.add(id));
  } else {
    imgCkptOn = new Set([...imgCkptOn].filter(id => ids.includes(id)));
    if(!imgCkptOn.size) ids.forEach(id => imgCkptOn.add(id));
  }
  renderImgCkptChips();
  renderGrades();
  renderPrompts();
  renderImages();
  renderCards();
  renderAB();
  renderRuns();
  if(selectedCardId){
    const c = (DATA.cells || []).find(x => promptCardId(x) === selectedCardId);
    renderMetaPanel(c || null);
  }
}

async function refreshBoard(){
  const btn = $('boardRefresh');
  if(btn){ btn.classList.add('spinning'); btn.disabled = true; }
  try {
    const boardOnly = $('runsBoardOnly') && !$('runsBoardOnly').checked ? '0' : '1';
    const r = await fetch('/api/board.json?board_only=' + boardOnly + '&_=' + Date.now(), { cache: 'no-store' });
    if(!r.ok) throw new Error('HTTP ' + r.status);
    const j = await r.json();
    if($('runsBoardOnly') && !$('runsBoardOnly').checked){
      const rr = await fetch('/api/runs?board_only=0&_=' + Date.now(), { cache: 'no-store' });
      if(rr.ok){
        const rj = await rr.json();
        j.runs = rj.runs;
      }
    }
    applyData(j);
    if($('runsStatus')){
      const t = new Date().toLocaleTimeString();
      $('runsStatus').innerHTML =
        `<span class="chip ok">refreshed ${escapeHtml(t)}</span> · ` +
        `<span class="chip ok">${DATA.png_hit||0} png hit</span> ` +
        `<span class="chip warn">${DATA.png_miss||0} miss</span> · ${ (DATA.runs||[]).length } folders`;
    }
  } catch(e){
    if($('runsStatus')) $('runsStatus').textContent = 'Refresh failed: ' + e;
    else alert('Refresh failed: ' + e);
  } finally {
    if(btn){ btn.classList.remove('spinning'); btn.disabled = false; }
  }
}

function renderRuns(){
  const runs = DATA.runs || [];
  const miss = DATA.missing_sessions || [];
  $('runsStatus').innerHTML =
    `<span class="chip ok">${DATA.png_hit||0} png hit</span> ` +
    `<span class="chip warn">${DATA.png_miss||0} miss</span> · ` +
    `${runs.length} folders` +
    (focusSession ? ` · focus <code>${escapeHtml(focusSession)}</code>` : '');
  let html = '';
  if(miss.length){
    html += `<div class="pending"><b>Next run (no folder yet)</b><br/>` +
      miss.slice(0,12).map(s => escapeHtml(s)).join('<br/>') +
      (miss.length > 12 ? `<br/>… +${miss.length-12}` : '') + `</div>`;
  }
  // group by ckpt
  const byCkpt = {};
  for(const r of runs){
    const g = r.ckpt_id || '(other)';
    (byCkpt[g] = byCkpt[g] || []).push(r);
  }
  const order = [...DATA.ckpt_ids, ...Object.keys(byCkpt).filter(k => !DATA.ckpt_ids.includes(k))];
  for(const ck of order){
    const list = byCkpt[ck];
    if(!list || !list.length) continue;
    html += `<div class="group-h">${escapeHtml(ck)}</div>`;
    for(const r of list){
      const open = openFolders.has(r.id);
      const active = focusSession === r.id;
      html += `<div class="folder ${open?'open':''} ${active?'active':''}" data-id="${escapeHtml(r.id)}">`;
      html += `<button type="button" class="rowbtn" data-act="toggle">`;
      html += `<span class="twist">${open?'▾':'▸'}</span>`;
      html += `<span class="fname">${escapeHtml(r.phase_id || r.id)}<br/><span class="meta">${escapeHtml(r.mtime_iso)} · ${r.png_count} png</span></span>`;
      html += `</button>`;
      html += `<div class="kids">`;
      html += `<button type="button" class="rowbtn" data-act="focus" style="font-size:0.72rem;color:var(--accent)">Focus grid on this folder</button>`;
      for(const p of (r.pngs||[])){
        html += `<div class="file" data-rel="${escapeHtml(p.rel)}" data-name="${escapeHtml(p.name)}">`;
        html += `<img class="mini" src="/media/${p.rel}" loading="lazy" alt=""/>`;
        html += `<span>${escapeHtml(p.name)}</span></div>`;
      }
      if(!r.png_count) html += `<div class="meta" style="padding:4px 8px">empty</div>`;
      html += `</div></div>`;
    }
  }
  if(!runs.length) html += `<div class="meta" style="padding:12px">No sessions under OUT/matrix for this board yet.</div>`;
  $('runsTree').innerHTML = html;
  $('runsTree').querySelectorAll('.folder').forEach(el => {
    el.querySelector('[data-act="toggle"]').onclick = (ev) => {
      ev.stopPropagation();
      const id = el.dataset.id;
      if(openFolders.has(id)) openFolders.delete(id); else openFolders.add(id);
      renderRuns();
    };
    const foc = el.querySelector('[data-act="focus"]');
    if(foc) foc.onclick = (ev) => {
      ev.stopPropagation();
      focusSession = el.dataset.id;
      openFolders.add(focusSession);
      renderRuns();
      const run = (DATA.runs||[]).find(x => x.id === focusSession);
      if(run && run.ckpt_id && DATA.ckpt_ids.includes(run.ckpt_id)){
        imgCkptOn.add(run.ckpt_id);
        openLibs.add(run.ckpt_id);
        persistOpenLibs();
        renderImgCkptChips();
      }
      document.querySelectorAll('.tabs button[data-tab]').forEach(x => x.classList.remove('active'));
      document.querySelectorAll('.panel').forEach(x => x.classList.remove('active'));
      document.querySelector('.tabs button[data-tab="images"]').classList.add('active');
      $('tab-images').classList.add('active');
      if(run && run.ckpt_id){
        if($('abCkptA')) $('abCkptA').value = run.ckpt_id;
        renderAB();
      }
      setMatrixShown(true);
    };
  });
  $('runsTree').querySelectorAll('.file').forEach(el => {
    el.onclick = () => zoom('/media/'+el.dataset.rel, el.dataset.name);
  });
}

function pngForCell(c){
  if(!focusSession) return c.png;
  const run = (DATA.runs||[]).find(x => x.id === focusSession);
  if(!run) return c.png;
  // if focused session matches this cell's expected session, use cell png
  if(run.id === c.session) return c.png;
  // else try match by type slug inside focused folder
  const slug = c.type_key;
  const hit = (run.pngs||[]).find(p => p.name.includes(slug));
  return hit ? hit.rel : null;
}

function updateMeta(){
  $('title').textContent = DATA.matrix_id + ' — review';
  const v = DATA.matrix_version != null ? `v${DATA.matrix_version}` : '';
  const hit = DATA.png_hit != null ? DATA.png_hit : (DATA.cells || []).filter(c => c.png).length;
  $('meta').textContent =
    `${v} · seed ${DATA.seed} · ${DATA.cells.length} cells · png ${hit}/${DATA.cells.length} · OUT ${DATA.out_root}`;
  updateRefreshBtn();
}

function init(){
  updateMeta();
  fillSelect('typeSel', DATA.type_keys || [], '', '(all types)');
  fillSelect('ckptSel', DATA.ckpt_ids || [], '', '(all ckpts)');
  fillSelect('phaseSel', DATA.phase_ids || [], '', '(all phases)');
  fillSelect('cardTypeSel', DATA.type_keys || [], '', '(all types)');
  fillSelect('cardCkptSel', DATA.ckpt_ids || [], '', '(all ckpts)');
  fillSelect('cardPhaseSel', DATA.phase_ids || [], '', '(all phases)');
  fillSelect('abTypeSel', DATA.type_keys || [], undefined, null);
  fillSelect('abPhaseSel', DATA.phase_ids || [], undefined, null);
  fillSelect('abCkptA', DATA.ckpt_ids || [], '', '(pick A)');
  fillSelect('abCkptB', DATA.ckpt_ids || [], '', '(pick B)');
  (DATA.ckpt_ids || []).forEach(id => imgCkptOn.add(id));
  try {
    const raw = localStorage.getItem('mbr_open_libs');
    if(raw) JSON.parse(raw).forEach(id => openLibs.add(id));
  } catch(e){}
  try {
    const raw = localStorage.getItem('mbr_open_prompts');
    if(raw) JSON.parse(raw).forEach(id => openPromptCards.add(id));
  } catch(e){}
  try {
    selectedCardId = localStorage.getItem('mbr_card') || null;
  } catch(e){}
  try {
    const s = parseInt(localStorage.getItem('mbr_card_size') || '180', 10);
    if(s >= 120 && s <= 320) cardSizePx = s;
  } catch(e){}
  applyCardSize();
  renderImgCkptChips();
  document.querySelectorAll('.tabs button[data-tab]').forEach(b => {
    b.onclick = () => {
      document.querySelectorAll('.tabs button[data-tab]').forEach(x => x.classList.remove('active'));
      document.querySelectorAll('.panel').forEach(x => x.classList.remove('active'));
      b.classList.add('active');
      $('tab-'+b.dataset.tab).classList.add('active');
      if(b.dataset.tab === 'images'){ renderAB(); if(matrixShown) renderImages(); }
      if(b.dataset.tab === 'cards') renderCards();
      if(b.dataset.tab === 'grades') renderGrades();
    };
  });
  ['typeSel','ckptSel','phaseSel'].forEach(id => $(id).onchange = renderPrompts);
  ['cardTypeSel','cardCkptSel','cardPhaseSel'].forEach(id => $(id).onchange = renderCards);
  ['abTypeSel','abPhaseSel','abCkptA','abCkptB'].forEach(id => $(id).onchange = renderAB);
  $('cardSize').value = String(cardSizePx);
  $('cardSize').oninput = () => {
    cardSizePx = parseInt($('cardSize').value, 10) || 180;
    applyCardSize();
  };
  const showCards = () => setCardsShown(true);
  const hideCards = () => setCardsShown(false);
  $('cardShowBtn').onclick = showCards;
  $('cardShowBtnGate').onclick = showCards;
  $('cardHideBtn').onclick = hideCards;
  $('matrixShowBtn').onclick = () => setMatrixShown(true);
  $('matrixHideBtn').onclick = () => setMatrixShown(false);
  $('abSwap').onclick = () => {
    const a = $('abCkptA').value, b = $('abCkptB').value;
    $('abCkptA').value = b; $('abCkptB').value = a;
    renderAB();
  };
  $('abClear').onclick = () => {
    $('abCkptA').value = ''; $('abCkptB').value = '';
    renderAB();
  };
  $('lightbox').onclick = () => $('lightbox').classList.remove('open');
  $('boardRefresh').onclick = () => refreshBoard();
  $('promptExpandAll').onclick = () => {
    filteredPromptCells().forEach(c => openPromptCards.add(promptCardId(c)));
    persistOpenPrompts();
    renderPrompts();
  };
  $('promptCollapseAll').onclick = () => {
    openPromptCards.clear();
    persistOpenPrompts();
    renderPrompts();
  };
  $('imgAllCkpts').onclick = () => { (DATA.ckpt_ids||[]).forEach(id => imgCkptOn.add(id)); renderImgCkptChips(); renderImages(); };
  $('imgNoneCkpts').onclick = () => { imgCkptOn.clear(); renderImgCkptChips(); renderImages(); };
  $('imgExpandLibs').onclick = () => {
    [...imgCkptOn].forEach(id => openLibs.add(id));
    persistOpenLibs();
    renderImages();
  };
  $('imgCollapseLibs').onclick = () => {
    openLibs.clear();
    persistOpenLibs();
    renderImages();
  };
  initRail();
  initMetaRail();
  renderGrades();
  renderPrompts();
  renderImages();
  renderCards();
  renderAB();
  renderRuns();
  if(selectedCardId){
    const c = (DATA.cells || []).find(x => promptCardId(x) === selectedCardId);
    if(c){ setMetaRail(true); renderMetaPanel(c); }
    else { selectedCardId = null; renderMetaPanel(null); }
  }
}
function applyCardSize(){
  document.documentElement.style.setProperty('--bb-min', cardSizePx + 'px');
  if($('cardSizeVal')) $('cardSizeVal').textContent = cardSizePx + 'px';
  try { localStorage.setItem('mbr_card_size', String(cardSizePx)); } catch(e){}
}
function setCardsShown(on){
  cardsShown = !!on;
  if($('cardShowBtn')) $('cardShowBtn').style.display = cardsShown ? 'none' : '';
  if($('cardHideBtn')) $('cardHideBtn').style.display = cardsShown ? '' : 'none';
  if($('bbGate')) $('bbGate').style.display = cardsShown ? 'none' : '';
  if($('bbGrid')) $('bbGrid').style.display = cardsShown ? '' : 'none';
  renderCards();
}
function setMatrixShown(on){
  matrixShown = !!on;
  if($('matrixShowBtn')) $('matrixShowBtn').style.display = matrixShown ? 'none' : '';
  if($('matrixHideBtn')) $('matrixHideBtn').style.display = matrixShown ? '' : 'none';
  if($('imgMatrixWrap')) $('imgMatrixWrap').style.display = matrixShown ? '' : 'none';
  if(matrixShown) renderImages();
  else if($('imgGrid')) $('imgGrid').innerHTML = '';
}
function persistOpenLibs(){
  try { localStorage.setItem('mbr_open_libs', JSON.stringify([...openLibs])); } catch(e){}
}
function persistOpenPrompts(){
  try { localStorage.setItem('mbr_open_prompts', JSON.stringify([...openPromptCards])); } catch(e){}
}
function promptCardId(c){
  return c.type_key + '|' + c.ckpt_id + '|' + c.phase_id;
}
function filteredPromptCells(){
  const type = $('typeSel').value;
  const ckpt = $('ckptSel').value;
  const phase = $('phaseSel').value;
  return (DATA.cells || []).filter(c =>
    (!type || c.type_key === type) &&
    (!ckpt || c.ckpt_id === ckpt) &&
    (!phase || c.phase_id === phase)
  );
}
function filteredCardCells(){
  const type = $('cardTypeSel').value;
  const ckpt = $('cardCkptSel').value;
  const phase = $('cardPhaseSel').value;
  return (DATA.cells || []).filter(c =>
    (!type || c.type_key === type) &&
    (!ckpt || c.ckpt_id === ckpt) &&
    (!phase || c.phase_id === phase)
  );
}
function selectCard(c){
  selectedCardId = c ? promptCardId(c) : null;
  try {
    if(selectedCardId) localStorage.setItem('mbr_card', selectedCardId);
    else localStorage.removeItem('mbr_card');
  } catch(e){}
  renderCards();
  setMetaRail(true);
  renderMetaPanel(c);
}
function renderMetaPanel(c){
  const box = $('metaScroll');
  if(!box) return;
  if(!c){
    box.innerHTML = '<div class="meta-empty">Select a baseball card to inspect prompts, seed, session, and PNG path.</div>';
    return;
  }
  const keys = DATA.type_keywords[c.type_key] || [];
  const png = pngForCell(c);
  let html = '';
  if(png){
    html += `<img class="meta-hero" src="/media/${png}" alt="" onclick="zoom('/media/${png}','${escapeHtml(c.type_key)} · ${escapeHtml(c.ckpt_id)}')"/>`;
  } else {
    html += `<div class="thumb" style="margin-bottom:8px"><div class="miss">no png</div></div>`;
  }
  html += `<h3>Identity</h3><div class="chips">
    <span class="chip key">${escapeHtml(c.type_key)}</span>
    <span class="chip">${escapeHtml(c.ckpt_id)}</span>
    <span class="chip">${escapeHtml(c.phase_id)}</span>
    ${c.family ? `<span class="chip">${escapeHtml(c.family)}</span>` : ''}
  </div>`;
  html += `<h3>Sampler</h3><div class="chips">
    <span class="chip">seed ${c.seed}</span>
    <span class="chip">${c.steps} steps · cfg ${c.cfg}</span>
    <span class="chip">${escapeHtml(c.sampler)} / ${escapeHtml(c.scheduler)}</span>
  </div>`;
  html += `<h3>Checkpoint</h3><pre class="prompt">${escapeHtml(c.checkpoint)}</pre>`;
  html += `<h3>Session / run</h3><pre class="prompt">${escapeHtml(c.session)}\n${escapeHtml(c.run_name)}</pre>`;
  if(png) html += `<h3>PNG</h3><pre class="prompt">${escapeHtml(png)}</pre>`;
  html += `<h3>Type keywords</h3><div class="chips">${keys.map(k=>`<span class="chip key">${escapeHtml(k)}</span>`).join('') || '<span class="chip">—</span>'}</div>`;
  html += `<h3>Positive</h3><pre class="prompt">${highlight(c.positive, keys)}</pre>`;
  html += `<h3>Negative</h3><pre class="prompt">${escapeHtml(c.negative)}</pre>`;
  html += `<h3>Parts</h3>
    <pre class="prompt"><b>quality</b>\n${highlight(c.parts.quality, keys)}</pre>
    <pre class="prompt"><b>camera</b>\n${highlight(c.parts.camera, keys)}</pre>
    <pre class="prompt"><b>subject</b>\n${highlight(c.parts.subject, keys)}</pre>
    <pre class="prompt"><b>act</b>\n${highlight(c.parts.act, keys)}</pre>`;
  box.innerHTML = html;
}
function renderCards(){
  const cells = filteredCardCells();
  const hit = cells.filter(c => pngForCell(c)).length;
  if($('cardGateMeta')){
    $('cardGateMeta').textContent = `${cells.length} cards · ${hit} with png · size ${cardSizePx}px`;
  }
  const box = $('bbGrid');
  if(!box) return;
  if(!cardsShown){
    box.innerHTML = '';
    return;
  }
  if(!cells.length){
    box.innerHTML = '<div class="card">No cells match filters</div>';
    return;
  }
  let html = '';
  for(const c of cells){
    const id = promptCardId(c);
    const png = pngForCell(c);
    const sel = selectedCardId === id ? 'selected' : '';
    html += `<div class="bb-card ${sel}" data-id="${escapeHtml(id)}">`;
    html += `<div class="bb-frame">`;
    if(c.family) html += `<span class="bb-badge">${escapeHtml(c.family)}</span>`;
    if(png) html += `<img src="/media/${png}" loading="lazy" alt=""/>`;
    else html += `<div class="miss">no png</div>`;
    html += `</div>`;
    html += `<div class="bb-plate">`;
    html += `<div class="bb-name">${escapeHtml(c.type_key)}</div>`;
    html += `<div class="bb-stats">${escapeHtml(c.ckpt_id)} · ${escapeHtml(c.phase_id)}<br/>seed ${c.seed}${png ? '' : ' · pending'}</div>`;
    html += `</div></div>`;
  }
  box.innerHTML = html;
  box.querySelectorAll('.bb-card').forEach(el => {
    el.onclick = () => {
      const c = (DATA.cells || []).find(x => promptCardId(x) === el.dataset.id);
      if(c) selectCard(c);
    };
  });
}
function renderAB(){
  const stage = $('abStage');
  if(!stage) return;
  const type = $('abTypeSel') ? $('abTypeSel').value : '';
  const phase = $('abPhaseSel') ? $('abPhaseSel').value : '';
  const ckA = $('abCkptA') ? $('abCkptA').value : '';
  const ckB = $('abCkptB') ? $('abCkptB').value : '';
  if(!type || !phase){
    stage.innerHTML = '<div class="ab-empty">Pick a type and phase to start A/B.</div>';
    return;
  }
  if(!ckA && !ckB){
    stage.innerHTML = '<div class="ab-empty">Pick checkpoint A and/or B — images load only for selected slots.</div>';
    return;
  }
  function slotHtml(tag, ckpt){
    if(!ckpt){
      return `<div class="ab-slot"><div class="ab-label"><span class="tag">${tag}</span> <span class="meta">not selected</span></div><div class="ab-empty" style="border:none">Pick a checkpoint</div></div>`;
    }
    const c = findCell(type, ckpt, phase);
    if(!c){
      return `<div class="ab-slot"><div class="ab-label"><span class="tag">${tag}</span> ${escapeHtml(ckpt)}</div><div class="ab-empty" style="border:none">No cell for this combo</div></div>`;
    }
    const png = pngForCell(c);
    let h = `<div class="ab-slot" data-id="${escapeHtml(promptCardId(c))}">`;
    h += `<div class="ab-label"><span class="tag">${tag}</span> <strong>${escapeHtml(ckpt)}</strong>`;
    if(c.family) h += ` <span class="chip">${escapeHtml(c.family)}</span>`;
    h += `</div>`;
    h += `<div class="ab-img" data-zoom="${png ? '/media/'+png : ''}" data-cap="${escapeHtml(c.type_key + ' · ' + ckpt)}">`;
    if(png) h += `<img src="/media/${png}" loading="lazy" alt=""/>`;
    else h += `<div class="miss">no png</div>`;
    h += `</div>`;
    h += `<div class="ab-meta">${escapeHtml(c.phase_id)} · seed ${c.seed} · ${c.steps} steps · cfg ${c.cfg}<br/>${escapeHtml(c.sampler)} / ${escapeHtml(c.scheduler)}</div>`;
    h += `</div>`;
    return h;
  }
  stage.innerHTML = `<div class="ab-stage">${slotHtml('A', ckA)}${slotHtml('B', ckB)}</div>`;
  stage.querySelectorAll('.ab-img').forEach(el => {
    el.onclick = () => {
      if(el.dataset.zoom) zoom(el.dataset.zoom, el.dataset.cap || '');
    };
  });
  stage.querySelectorAll('.ab-slot[data-id]').forEach(el => {
    el.querySelector('.ab-label').onclick = () => {
      const c = (DATA.cells || []).find(x => promptCardId(x) === el.dataset.id);
      if(c){ selectedCardId = promptCardId(c); setMetaRail(true); renderMetaPanel(c); }
    };
  });
}
function parseGradesMd(md){
  const text = (md || '').trim();
  if(!text) return null;
  const lines = text.split(/\r?\n/);
  let title = '';
  const lede = [];
  const sections = [];
  let table = null;
  let i = 0;
  while(i < lines.length){
    const line = lines[i];
    if(!title && /^#\s+/.test(line)){
      title = line.replace(/^#\s+/, '').trim();
      i++; continue;
    }
    if(/^\|/.test(line) && i+1 < lines.length && /^\|[\s\-:|]+$/.test(lines[i+1])){
      const headers = line.split('|').slice(1, -1).map(s => s.trim());
      i += 2;
      const rows = [];
      while(i < lines.length && /^\|/.test(lines[i])){
        rows.push(lines[i].split('|').slice(1, -1).map(s => s.trim()));
        i++;
      }
      table = { headers, rows };
      continue;
    }
    if(/^##\s+/.test(line)){
      const h = line.replace(/^##\s+/, '').trim();
      const body = [];
      i++;
      while(i < lines.length && !/^##\s+/.test(lines[i]) && !(/^\|/.test(lines[i]) && i+1 < lines.length && /^\|[\s\-:|]+$/.test(lines[i+1]))){
        body.push(lines[i]); i++;
      }
      sections.push({ title: h, body: body.join('\n').trim() });
      continue;
    }
    if(line.trim()) lede.push(line);
    i++;
  }
  return { title, lede: lede.join('\n').trim(), table, sections };
}
function renderGrades(){
  const box = $('gradesBody');
  if(!box) return;
  const parsed = parseGradesMd(DATA.grades_md || '');
  if(!parsed){
    box.innerHTML = '<div class="grades-empty">No GRADES.md for this board yet.</div>';
    return;
  }
  let html = `<div class="grades-hero"><h2>${escapeHtml(parsed.title || DATA.matrix_id + ' grades')}</h2>`;
  if(parsed.lede){
    const chips = [];
    const status = parsed.lede.match(/\*\*Status:\*\*\s*([^*.\n]+)/i);
    if(status) chips.push(`<span class="chip warn">${escapeHtml(status[1].trim())}</span>`);
    const seed = parsed.lede.match(/Seed\s+`?(\d+)`?/i);
    if(seed) chips.push(`<span class="chip">seed ${escapeHtml(seed[1])}</span>`);
    html += `<p class="lede">${escapeHtml(parsed.lede.replace(/\*\*/g,'').replace(/`/g,''))}</p>`;
    if(chips.length) html += `<div class="chips">${chips.join('')}</div>`;
  }
  html += `</div>`;
  if(parsed.table){
    html += `<div class="grades-table-wrap"><table class="grades-table"><thead><tr>`;
    parsed.table.headers.forEach(h => { html += `<th>${escapeHtml(h)}</th>`; });
    html += `</tr></thead><tbody>`;
    parsed.table.rows.forEach(row => {
      html += `<tr>`;
      row.forEach((cell, idx) => {
        const cls = idx === 0 ? 'ckpt-cell' : (!cell ? 'empty' : '');
        html += `<td class="${cls}">${cell ? escapeHtml(cell) : '—'}</td>`;
      });
      html += `</tr>`;
    });
    html += `</tbody></table></div>`;
  }
  parsed.sections.forEach(sec => {
    html += `<div class="grades-section"><h3>${escapeHtml(sec.title)}</h3><pre>${escapeHtml(sec.body || '')}</pre></div>`;
  });
  if(!parsed.table && !parsed.sections.length && DATA.grades_md){
    html += `<div class="grades-section"><pre>${escapeHtml(DATA.grades_md)}</pre></div>`;
  }
  box.innerHTML = html;
}
function renderImgCkptChips(){
  const box = $('imgCkptChips');
  if(!box) return;
  box.innerHTML = (DATA.ckpt_ids || []).map(id => {
    const on = imgCkptOn.has(id);
    return `<span class="chip tog ${on?'on':'off'}" data-ckpt="${escapeHtml(id)}">${escapeHtml(id)}</span>`;
  }).join('');
  box.querySelectorAll('.chip.tog').forEach(el => {
    el.onclick = () => {
      const id = el.dataset.ckpt;
      if(imgCkptOn.has(id)) imgCkptOn.delete(id); else imgCkptOn.add(id);
      renderImgCkptChips();
      renderImages();
    };
  });
}
function addOpt(selId, val){
  const o = document.createElement('option');
  o.value = val; o.textContent = val;
  $(selId).appendChild(o);
}
function findCell(type, ckpt, phase){
  return DATA.cells.find(c => c.type_key===type && c.ckpt_id===ckpt && c.phase_id===phase);
}
function renderPrompts(){
  const cells = filteredPromptCells();
  const box = $('promptCards');
  if(!cells.length){ box.innerHTML = '<div class="card">No cells match filters</div>'; return; }
  let html = '';
  for(const c of cells){
    const id = promptCardId(c);
    const open = openPromptCards.has(id);
    const keys = DATA.type_keywords[c.type_key] || [];
    const note = DATA.version_note ? `<span class="chip warn">${escapeHtml(DATA.version_note)}</span>` : '';
    html += `<div class="pcard ${open?'open':''}" data-id="${escapeHtml(id)}">`;
    html += `<button type="button" class="pcard-head" data-act="toggle-prompt">`;
    html += `<span class="pcard-twist">${open?'▾':'▸'}</span>`;
    html += `<span class="pcard-title">${escapeHtml(c.type_key)} · ${escapeHtml(c.ckpt_id)} · ${escapeHtml(c.phase_id)}`;
    html += `<span class="pcard-sub">${escapeHtml(c.family||'')} · seed ${c.seed} · ${c.png ? 'png ready' : 'png pending'}</span></span>`;
    html += `<span class="chip ${c.png?'ok':'warn'}">${c.png ? 'ready' : 'pending'}</span>`;
    html += `</button>`;
    html += `<div class="pcard-body">`;
    if(open){
      html += `<div class="chips">${note}
        <span class="chip">${escapeHtml(c.checkpoint)}</span>
        <span class="chip">${c.steps} steps · cfg ${c.cfg}</span>
        <span class="chip">${escapeHtml(c.sampler)} / ${escapeHtml(c.scheduler)}</span>
        <span class="chip">order: ${escapeHtml(c.part_order.join(' → '))}</span>
        ${(c.repeated_chunks&&c.repeated_chunks.length)?`<span class="chip warn">repeats: ${c.repeated_chunks.map(r=>escapeHtml(r.chunk)+'×'+r.count).join(', ')}${c.dedupe_chunks?' (deduped)':''}</span>`:''}
      </div>`;
      html += `<h3>Expected OUT session</h3><pre class="prompt">${escapeHtml(c.session)}</pre>`;
      html += `<h3>Type-owned keywords</h3><div class="chips">${keys.map(k=>`<span class="chip key">${escapeHtml(k)}</span>`).join('') || '<span class="chip">—</span>'}</div>`;
      html += `<div class="row">
        <div>
          <h3>quality</h3><pre class="prompt">${highlight(c.parts.quality, keys)}</pre>
          <h3>camera</h3><pre class="prompt">${highlight(c.parts.camera, keys)}</pre>
          <h3>subject</h3><pre class="prompt">${highlight(c.parts.subject, keys)}</pre>
          <h3>act</h3><pre class="prompt">${highlight(c.parts.act, keys)}</pre>
        </div>
        <div>
          <h3>Rendered Positive</h3><pre class="prompt">${highlight(c.positive, keys)}</pre>
          <h3>Rendered Negative</h3><pre class="prompt">${escapeHtml(c.negative)}</pre>
          <h3>NEG parts</h3><pre class="prompt">${escapeHtml((c.neg_parts||[]).join('\\n---\\n'))}</pre>
        </div>
      </div>`;
      html += c.png
        ? `<h3>PNG</h3><div class="thumb" style="max-width:220px" onclick="zoom('/media/${c.png}','${escapeHtml(c.run_name)}')"><img src="/media/${c.png}" loading="lazy"/></div>`
        : `<h3>PNG</h3><div class="meta">missing on disk</div>`;
    }
    html += `</div></div>`;
  }
  box.innerHTML = html;
  box.querySelectorAll('[data-act="toggle-prompt"]').forEach(btn => {
    btn.onclick = () => {
      const id = btn.closest('.pcard').dataset.id;
      if(openPromptCards.has(id)) openPromptCards.delete(id); else openPromptCards.add(id);
      persistOpenPrompts();
      renderPrompts();
    };
  });
}
function renderOneGrid(ckpt){
  const phases = DATA.phase_ids;
  const types = DATA.type_keys;
  let html = '<div class="grid">';
  html += '<div class="corner"></div>';
  phases.forEach(p => { html += `<div class="colh">${escapeHtml(p)}</div>`; });
  for(const t of types){
    html += `<div class="rowh">${escapeHtml(t)}</div>`;
    for(const p of phases){
      const c = findCell(t, ckpt, p);
      const png = c ? pngForCell(c) : null;
      if(png){
        html += `<div class="thumb" onclick="zoom('/media/${png}','${escapeHtml(t)} · ${escapeHtml(ckpt)} · ${escapeHtml(p)}')"><img src="/media/${png}" loading="lazy" alt=""/></div>`;
      } else {
        html += `<div class="thumb"><div class="miss">no png</div></div>`;
      }
    }
  }
  html += '</div>';
  return html;
}
function libStats(ckpt){
  let hit = 0, total = 0;
  for(const t of DATA.type_keys){
    for(const p of DATA.phase_ids){
      total++;
      const c = findCell(t, ckpt, p);
      if(c && pngForCell(c)) hit++;
    }
  }
  const cell = DATA.cells.find(c => c.ckpt_id === ckpt);
  const fam = cell ? (cell.family || '') : '';
  return { hit, total, fam };
}
function renderImages(){
  const hint = $('imgHint');
  if(hint){
    hint.textContent = focusSession
      ? `Focused folder: ${focusSession}. Clear focus in Runs rail for expected paths.`
      : 'Optional full matrix — hidden until you show it. Prefer A/B above.';
  }
  if(!matrixShown){
    if($('imgGrid')) $('imgGrid').innerHTML = '';
    return;
  }
  const ckpts = (DATA.ckpt_ids || []).filter(id => imgCkptOn.has(id));
  if(!ckpts.length){
    $('imgGrid').innerHTML = '<div class="card meta">No checkpoints selected — click All or a chip.</div>';
    return;
  }
  let html = '';
  for(const ck of ckpts){
    const open = openLibs.has(ck);
    const st = libStats(ck);
    html += `<div class="lib ${open?'open':''}" data-ckpt="${escapeHtml(ck)}">`;
    html += `<button type="button" class="lib-head" data-act="toggle-lib">`;
    html += `<span class="lib-twist">${open?'▾':'▸'}</span>`;
    html += `<strong>${escapeHtml(ck)}</strong>`;
    if(st.fam) html += `<span class="chip">${escapeHtml(st.fam)}</span>`;
    html += `<span class="lib-meta">${st.hit}/${st.total} png · ${DATA.type_keys.length} × ${DATA.phase_ids.length}</span>`;
    html += `</button>`;
    html += `<div class="lib-body">${open ? renderOneGrid(ck) : ''}</div>`;
    html += `</div>`;
  }
  $('imgGrid').innerHTML = html;
  $('imgGrid').querySelectorAll('[data-act="toggle-lib"]').forEach(btn => {
    btn.onclick = () => {
      const lib = btn.closest('.lib');
      const id = lib.dataset.ckpt;
      if(openLibs.has(id)) openLibs.delete(id); else openLibs.add(id);
      persistOpenLibs();
      renderImages();
    };
  });
}
function zoom(src, cap){
  const lb = $('lightbox');
  lb.querySelector('img').src = src;
  lb.querySelector('.cap').textContent = cap;
  lb.classList.add('open');
}
init();
</script>
</body>
</html>
"""


def make_handler(matrix_path: Path):
    def current_payload() -> dict:
        return build_payload(matrix_path)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

        def do_GET(self):
            parsed = urlparse(self.path)
            path = unquote(parsed.path)
            qs = parse_qs(parsed.query)

            if path in ("/", "/index.html"):
                payload = current_payload()
                body = HTML.replace("__DATA__", json.dumps(payload)).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            if path == "/api/board.json":
                payload = current_payload()
                body = json.dumps(payload, indent=2).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            if path == "/api/runs":
                payload = current_payload()
                board_only = (qs.get("board_only") or ["1"])[0] != "0"
                runs = list_matrix_runs(
                    payload["matrix_id"],
                    payload["ckpt_ids"],
                    payload["phase_ids"],
                    board_only=board_only,
                    limit=120,
                )
                body = json.dumps(
                    {
                        "runs": runs,
                        "missing_sessions": payload["missing_sessions"],
                        "png_hit": payload["png_hit"],
                        "png_miss": payload["png_miss"],
                        "cells": [
                            {
                                "type_key": c["type_key"],
                                "ckpt_id": c["ckpt_id"],
                                "phase_id": c["phase_id"],
                                "png": c["png"],
                                "session": c["session"],
                            }
                            for c in payload["cells"]
                        ],
                    }
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            if path.startswith("/media/"):
                rel = path[len("/media/") :]
                target = (MATRIX_SEEDS_OUT / rel).resolve()
                if not str(target).startswith(str(MATRIX_SEEDS_OUT.resolve())):
                    self.send_error(403)
                    return
                if not target.is_file():
                    self.send_error(404)
                    return
                data = target.read_bytes()
                ctype = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
                self.send_response(200)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "max-age=60")
                self.end_headers()
                self.wfile.write(data)
                return
            self.send_error(404)

    return Handler


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--matrix", type=Path, default=DEFAULT_MATRIX)
    ap.add_argument("--port", type=int, default=8792)
    ap.add_argument("--open", action="store_true", help="Open browser")
    ap.add_argument(
        "--write-html",
        action="store_true",
        help="Also write review/index.html next to MATRIX (media still needs server)",
    )
    args = ap.parse_args()
    matrix_path = args.matrix if args.matrix.is_absolute() else _PIPELINE / args.matrix
    payload = build_payload(matrix_path)
    if args.write_html:
        out = matrix_path.parent / "review" / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(HTML.replace("__DATA__", json.dumps(payload)), encoding="utf-8")
        (matrix_path.parent / "review" / "README.md").write_text(
            "# Board review UI\n\n"
            "Images need the local server (browser blocks file:// to OUT):\n\n"
            f"```text\npython scripts/matrix_board_review.py --matrix {matrix_path.as_posix()} --open\n```\n"
            f"Open http://127.0.0.1:{args.port}/\n\n"
            "Left **Runs** rail lists `OUT/matrix/` folders for this board; right **Meta** rail shows card metadata. ↻ rescans after a queue.\n",
            encoding="utf-8",
        )
        print("wrote", out)

    handler = make_handler(matrix_path)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    url = f"http://127.0.0.1:{args.port}/"
    print(f"Board review: {url}")
    print(f"Matrix: {matrix_path} v{payload.get('matrix_version')}")
    print(
        f"Cells: {len(payload['cells'])} · png {payload['png_hit']}/{len(payload['cells'])} · "
        f"runs {len(payload['runs'])}"
    )
    if args.open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
