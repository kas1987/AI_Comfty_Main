"""Manual Analysis Packs — separate from Hub Generation Runs; link later by id only."""
from __future__ import annotations

import json
import re
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from comfyui_harness.db import MIGA_DB
from comfyui_harness.hub_notes import create_note
from comfyui_harness.paths import ARCHIVE_OUT, MATRIX_SEEDS_OUT, PIPELINE_ROOT
from comfyui_harness.media_resolve import normalize_rel_path, resolve_media_file
from comfyui_harness.run_record import get_run, iter_runs

MANUAL_ROOT = PIPELINE_ROOT / "manual_analysis"
PACKS_ROOT = MANUAL_ROOT / "packs"
WORKFLOWS_ROOT = MANUAL_ROOT / "workflows"
RUNLOG_PATH = MANUAL_ROOT / "RUNLOG.md"
COMFY_USER_WORKFLOWS = (
    PIPELINE_ROOT.parent / "ComfyUI-Art" / "user" / "default" / "workflows" / "MatrixSeeding"
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _slug(text: str, n: int = 48) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", (text or "").strip().lower()).strip("-")
    return (s or "pack")[:n]


def ensure_manual_tree() -> None:
    PACKS_ROOT.mkdir(parents=True, exist_ok=True)
    WORKFLOWS_ROOT.mkdir(parents=True, exist_ok=True)
    if not RUNLOG_PATH.is_file():
        RUNLOG_PATH.write_text(
            "# Manual Analysis RUNLOG\n\n"
            "Append-only index. Hub Generation Runs stay in `miga.db`.\n"
            "Combine later via Hub notes / Evidence Edges with explicit ids.\n\n"
            "| When (UTC) | Pack | Tier | Note |\n|---|---|---|---|\n",
            encoding="utf-8",
        )


def append_runlog(pack_id: str, *, tier: str = "", note: str = "") -> None:
    ensure_manual_tree()
    line = f"| {_utc_now()} | `{pack_id}` | {tier or '—'} | {note.replace('|', '/')} |\n"
    with RUNLOG_PATH.open("a", encoding="utf-8") as f:
        f.write(line)


def pack_dir(pack_id: str) -> Path:
    return PACKS_ROOT / pack_id


def load_card(pack_id: str) -> dict[str, Any]:
    path = pack_dir(pack_id) / "CARD.json"
    if not path.is_file():
        raise FileNotFoundError(f"unknown pack: {pack_id}")
    return json.loads(path.read_text(encoding="utf-8"))


def save_card(pack_id: str, card: dict[str, Any]) -> Path:
    d = pack_dir(pack_id)
    d.mkdir(parents=True, exist_ok=True)
    path = d / "CARD.json"
    path.write_text(json.dumps(card, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def _char_label(meta: dict[str, Any], axis_value: str, index: int) -> str:
    extras = meta.get("prompt_parts", {}).get("extras") if isinstance(meta.get("prompt_parts"), dict) else None
    # prompt_parts may not nest extras; check metadata root
    keys = (meta.get("prompt_parts") or {}).get("extras") if isinstance(meta.get("prompt_parts"), dict) else None
    if not keys:
        keys = (meta.get("extras") or {}) if isinstance(meta.get("extras"), dict) else {}
    char_keys = keys.get("char_keys") if isinstance(keys, dict) else None
    if isinstance(char_keys, list) and index < len(char_keys):
        return str(char_keys[index])
    # Heuristic from subject text
    blob = (axis_value or "").lower()
    for token in (
        "nordic",
        "scandinavian",
        "latina",
        "japanese",
        "korean",
        "indian",
        "mediterranean",
        "brazilian",
        "american black",
        "african american",
        "polish",
        "swedish",
    ):
        if token in blob:
            return token.replace(" ", "_")
    return f"axis_{index:02d}"


def _load_runs_for_exercise(exercise_id: str, miga_db: Path) -> list[dict[str, Any]]:
    return list(iter_runs(miga_db, exercise_id=exercise_id))


def export_exercise_pack(
    exercise_id: str,
    *,
    pack_id: str | None = None,
    miga_db: Path | None = None,
    out_root: Path | None = None,
    char_keys: list[str] | None = None,
) -> dict[str, Any]:
    """Snapshot a Hub exercise into a Manual Analysis Pack (API graphs + CARD)."""
    ensure_manual_tree()
    db = miga_db or MIGA_DB
    runs = _load_runs_for_exercise(exercise_id, db)
    if not runs:
        raise ValueError(f"no generation_runs with exercise_id={exercise_id!r}")

    first = runs[0]
    meta0 = first["metadata"]
    parts0 = meta0.get("prompt_parts") or {}
    pid = pack_id or f"{_slug(first.get('session_name') or exercise_id)}_{_utc_now()[:10]}"
    dest = pack_dir(pid)
    api_dir = dest / "api"
    api_dir.mkdir(parents=True, exist_ok=True)

    # Source workflows under OUT/exercises/<id>/
    src_dir = (out_root or MATRIX_SEEDS_OUT) / "exercises" / exercise_id
    axis_values = []
    run_log_lines = [
        f"# Pack RUNLOG — `{pid}`",
        "",
        f"Linked Hub exercise: `{exercise_id}`",
        "",
        "| # | run_id | label | seed | status | output | api workflow |",
        "|---|---|---|---|---|---|---|",
    ]
    exported_api: list[str] = []
    linked_ids: list[int] = []
    labels = char_keys or []

    for i, run in enumerate(runs):
        meta = run["metadata"]
        axis_val = meta.get("axis_value") or ""
        if axis_val:
            axis_values.append(axis_val)
        label = labels[i] if i < len(labels) else _char_label(meta, str(axis_val), i)
        linked_ids.append(int(run["id"]))
        # Find matching workflow file
        wf_src = None
        if src_dir.is_dir():
            candidates = sorted(src_dir.glob(f"{run['run_name']}.workflow.json"))
            if not candidates:
                candidates = sorted(src_dir.glob("*.workflow.json"))
                # match by index prefix in filename when names differ
                for c in candidates:
                    if f"_{i:02d}_" in c.name or c.name.startswith(f"{i:02d}_"):
                        wf_src = c
                        break
                if wf_src is None and i < len(candidates):
                    # fall back: sorted order by run order — prefer exact run_name
                    pass
            else:
                wf_src = candidates[0]
            if wf_src is None:
                exact = src_dir / f"{run['run_name']}.workflow.json"
                if exact.is_file():
                    wf_src = exact
                else:
                    all_wf = sorted(src_dir.glob("*.workflow.json"))
                    if i < len(all_wf):
                        wf_src = all_wf[i]
        api_name = f"{i + 1:02d}_{_slug(label, 32)}.api.json"
        if wf_src and wf_src.is_file():
            target = api_dir / api_name
            shutil.copy2(wf_src, target)
            exported_api.append(api_name)
        else:
            api_name = ""
        run_log_lines.append(
            f"| {i + 1} | {run['id']} | {label} | {run['seed']} | {run['status']} | "
            f"`{run['output_path'] or ''}` | `{api_name}` |"
        )

    recipe = {
        "exercise_id": exercise_id,
        "session_name": first.get("session_name"),
        "checkpoint": meta0.get("checkpoint") or "",
        "stack_id": meta0.get("stack_id"),
        "seed": first.get("seed"),
        "steps": first.get("steps"),
        "cfg": first.get("cfg_scale"),
        "sampler": first.get("sampler"),
        "scheduler": meta0.get("scheduler"),
        "width": meta0.get("width"),
        "height": meta0.get("height"),
        "axis_name": meta0.get("axis_name"),
        "axis_values": axis_values,
        "locked_recipe_parts": {
            "quality": parts0.get("quality") or "",
            "act": parts0.get("act") or "",
            "camera": parts0.get("camera") or "",
            "negatives": parts0.get("negatives") or [],
            "extras": parts0.get("extras") or {},
        },
        "subject_axis_values": axis_values,
    }
    (dest / "RECIPE.json").write_text(
        json.dumps(recipe, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (dest / "RUNLOG.md").write_text("\n".join(run_log_lines) + "\n", encoding="utf-8")

    card = {
        "id": pid,
        "hypothesis": f"Hub export of exercise {exercise_id}",
        "tier": "hub_export",
        "source": "hub",
        "linked_exercise_id": exercise_id,
        "linked_run_ids": linked_ids,
        "checkpoint": recipe["checkpoint"],
        "seed": recipe["seed"],
        "recipe_parts": recipe["locked_recipe_parts"],
        "notes": "Exported from Hub track. Manual edits belong in a new pack (source=manual).",
        "outputs": [r.get("output_path") for r in runs if r.get("output_path")],
        "updated_at": _utc_now(),
    }
    save_card(pid, card)

    card_md = [
        f"# {pid}",
        "",
        f"- **Source lane:** Hub export",
        f"- **Exercise:** `{exercise_id}`",
        f"- **Runs:** {', '.join(str(i) for i in linked_ids)}",
        f"- **Checkpoint:** `{recipe['checkpoint']}`",
        f"- **Seed:** {recipe['seed']} · {recipe['sampler']} / {recipe.get('scheduler')} · "
        f"{recipe['steps']} steps · CFG {recipe['cfg']} · {recipe.get('width')}x{recipe.get('height')}",
        f"- **Axis:** `{recipe.get('axis_name')}` ({len(axis_values)} values)",
        "",
        "## Locked act",
        "",
        recipe["locked_recipe_parts"].get("act") or "—",
        "",
        "## Locked camera",
        "",
        recipe["locked_recipe_parts"].get("camera") or "—",
        "",
        "## Open in ComfyUI",
        "",
        "1. Start ComfyUI-Art (`Start_ComfyUI_Art.bat` or Hub Ensure Comfy).",
        "2. Workflow → Load → pick a file under `api/*.api.json` (API format).",
        "3. If Load fails: Settings → Enable Dev mode → Load API format.",
        "4. For interactive editing, start from `manual_analysis/workflows/easy_txt2img.json` and paste from RECIPE.json.",
        "",
    ]
    (dest / "CARD.md").write_text("\n".join(card_md), encoding="utf-8")
    (dest / "README.md").write_text(
        f"# Pack `{pid}`\n\n"
        f"Hub exercise `{exercise_id}` snapshot.\n\n"
        f"- [CARD.md](CARD.md) — human summary\n"
        f"- [RECIPE.json](RECIPE.json) — locked parts + axis\n"
        f"- [RUNLOG.md](RUNLOG.md) — run_id ↔ label ↔ output\n"
        f"- [api/](api/) — reloadable API graphs\n",
        encoding="utf-8",
    )
    append_runlog(pid, tier="hub_export", note=f"export exercise {exercise_id}")
    return {"pack_id": pid, "path": str(dest), "run_ids": linked_ids, "api_files": exported_api}


def new_manual_pack(
    *,
    pack_id: str | None = None,
    hypothesis: str = "",
    tier: str = "easy",
    checkpoint: str = "",
    seed: int = 42100,
    from_exercise: str | None = None,
    miga_db: Path | None = None,
) -> dict[str, Any]:
    ensure_manual_tree()
    if from_exercise:
        exported = export_exercise_pack(from_exercise, pack_id=pack_id, miga_db=miga_db)
        # Re-tag as manual scaffold linked to hub
        card = load_card(exported["pack_id"])
        card["source"] = "manual"
        card["tier"] = tier
        card["hypothesis"] = hypothesis or card.get("hypothesis") or f"Manual follow-up of {from_exercise}"
        card["notes"] = (
            "Scaffolded from Hub export. Keep Hub outputs unchanged; log new manual PNGs with "
            "`manual_pack.py log`."
        )
        card["updated_at"] = _utc_now()
        save_card(exported["pack_id"], card)
        append_runlog(exported["pack_id"], tier=tier, note="scaffolded manual from hub export")
        return exported

    pid = pack_id or f"manual-{_slug(hypothesis or 'analysis')}-{_utc_now()[:10]}"
    dest = pack_dir(pid)
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "api").mkdir(exist_ok=True)
    card = {
        "id": pid,
        "hypothesis": hypothesis or "Manual prompt analysis",
        "tier": tier,
        "source": "manual",
        "linked_exercise_id": None,
        "linked_run_ids": [],
        "checkpoint": checkpoint,
        "seed": seed,
        "recipe_parts": {
            "quality": "",
            "subject": "",
            "act": "",
            "camera": "",
            "negatives": [],
        },
        "notes": "",
        "outputs": [],
        "updated_at": _utc_now(),
    }
    save_card(pid, card)
    (dest / "CARD.md").write_text(
        f"# {pid}\n\nHypothesis: {card['hypothesis']}\n\nTier: {tier}\n",
        encoding="utf-8",
    )
    (dest / "RECIPE.json").write_text(
        json.dumps({"seed": seed, "checkpoint": checkpoint, "recipe_parts": card["recipe_parts"]}, indent=2)
        + "\n",
        encoding="utf-8",
    )
    (dest / "RUNLOG.md").write_text(
        f"# Pack RUNLOG — `{pid}`\n\n| When | Output | Note |\n|---|---|---|\n",
        encoding="utf-8",
    )
    (dest / "README.md").write_text(
        f"# Pack `{pid}`\n\nManual track. Load templates from `../workflows/`.\n",
        encoding="utf-8",
    )
    append_runlog(pid, tier=tier, note="new manual pack")
    return {"pack_id": pid, "path": str(dest)}


def log_manual_output(
    pack_id: str,
    *,
    output_path: str,
    note: str = "",
) -> dict[str, Any]:
    card = load_card(pack_id)
    outputs = list(card.get("outputs") or [])
    outputs.append(output_path)
    card["outputs"] = outputs
    card["updated_at"] = _utc_now()
    save_card(pack_id, card)
    runlog = pack_dir(pack_id) / "RUNLOG.md"
    with runlog.open("a", encoding="utf-8") as f:
        f.write(f"| {_utc_now()} | `{output_path}` | {note.replace('|', '/')} |\n")
    append_runlog(pack_id, tier=str(card.get("tier") or ""), note=note or output_path)
    return card


def link_pack_to_hub(
    pack_id: str,
    *,
    exercise_id: str | None = None,
    run_ids: list[int] | None = None,
) -> dict[str, Any]:
    card = load_card(pack_id)
    if exercise_id:
        card["linked_exercise_id"] = exercise_id
    if run_ids is not None:
        card["linked_run_ids"] = list(run_ids)
    card["updated_at"] = _utc_now()
    save_card(pack_id, card)

    eid = card.get("linked_exercise_id") or exercise_id or ""
    rids = card.get("linked_run_ids") or []
    body = (
        f"**source_lane:** manual\n\n"
        f"**manual_pack_id:** `{pack_id}`\n\n"
        f"**linked_exercise_id:** `{eid}`\n\n"
        f"**linked_run_ids:** {rids}\n\n"
        f"Path: `{pack_dir(pack_id)}`\n"
    )
    note = create_note(
        scope=f"manual_pack:{pack_id}",
        title=f"Link manual pack {pack_id}",
        body_md=body,
    )
    if eid:
        create_note(
            scope=f"exercise:{eid}",
            title=f"Linked manual pack {pack_id}",
            body_md=body.replace("source_lane:** manual", "source_lane:** hub↔manual"),
        )
    append_runlog(pack_id, tier=str(card.get("tier") or ""), note=f"linked hub note {note.id}")
    return {"card": card, "note": note.to_dict()}


def run_paths(
    run_id: int,
    *,
    miga_db: Path | None = None,
    live_root: Path | None = None,
    archive_root: Path | None = None,
) -> dict[str, Any]:
    """Resolve filesystem paths for a Generation Run (Hub open-folder helper)."""
    record = get_run(run_id, db_path=miga_db or MIGA_DB)
    if record is None:
        raise KeyError(run_id)
    meta = record["metadata"]
    eid = meta.get("exercise_id") or ""
    out_rel = normalize_rel_path(record["output_path"])
    live = live_root or MATRIX_SEEDS_OUT
    archive = archive_root or ARCHIVE_OUT
    out_abs = resolve_media_file(out_rel, live_root=live, archive_root=archive)
    exercise_dir = (live / "exercises" / eid).resolve() if eid else None
    wf = None
    if exercise_dir and exercise_dir.is_dir():
        candidate = exercise_dir / f"{record['run_name']}.workflow.json"
        if candidate.is_file():
            wf = candidate
        else:
            matches = sorted(exercise_dir.glob("*.workflow.json"))
            wf = matches[0] if len(matches) == 1 else None
    return {
        "run_id": run_id,
        "exercise_id": eid or None,
        "output_path": out_rel or None,
        "output_abs": str(out_abs) if out_abs else None,
        "exercise_dir": str(exercise_dir) if exercise_dir and exercise_dir.is_dir() else None,
        "workflow_abs": str(wf) if wf and wf.is_file() else None,
        "media_url": f"/media/{out_rel}" if out_abs and out_rel else None,
    }
