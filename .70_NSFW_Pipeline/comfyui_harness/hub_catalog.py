"""Read-only catalog bundle for pipeline tooling: glossary, contracts, findings, progress."""
from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

PIPELINE_ROOT = Path(__file__).resolve().parents[1]
HUB_ROOT = PIPELINE_ROOT.parent
CONTEXT_MD = PIPELINE_ROOT / "CONTEXT.md"
AGENTS_MD = PIPELINE_ROOT / "AGENTS.md"
FINDINGS_INDEX_MD = PIPELINE_ROOT / "FINDINGS_INDEX.md"
FINDINGS_REGISTRY = PIPELINE_ROOT / "library" / "findings_registry.json"
CONTRACTS_DIR = PIPELINE_ROOT / ".01_Taxonomy" / "contracts"
LORAS_JSON = HUB_ROOT / "ComfyUI-Art" / "library" / "loras.json"
LORA_STACKS_JSON = HUB_ROOT / "ComfyUI-Art" / "library" / "lora_stacks.json"

try:
    from db_paths import LORA_STACKS_JSON as _STACKS
    from db_paths import LORAS_JSON as _LORAS

    LORAS_JSON = _LORAS
    LORA_STACKS_JSON = _STACKS
except ImportError:
    pass

_TERM_RE = re.compile(r"^\*\*(.+?)\*\*:\s*$")
_AVOID_RE = re.compile(r"^_Avoid_:\s*(.*)$")
_MODULE_ROW_RE = re.compile(
    r"^\|\s*(\d+)\s*\|\s*\*\*(.+?)\*\*\s*(?:\(([^)]*)\))?\s*\|\s*(.+?)\s*\|\s*$"
)


@dataclass
class GlossaryTerm:
    name: str
    definition: str
    avoid: str = ""

    def to_dict(self) -> dict[str, str]:
        return {"name": self.name, "definition": self.definition, "avoid": self.avoid}


@dataclass
class WalkthroughStage:
    id: str
    title: str
    intent: str
    glossary: list[str] = field(default_factory=list)
    cli: list[str] = field(default_factory=list)
    progress_keys: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "intent": self.intent,
            "glossary": list(self.glossary),
            "cli": list(self.cli),
            "progress_keys": list(self.progress_keys),
        }


def parse_glossary(text: str | None = None, path: Path | None = None) -> list[GlossaryTerm]:
    """Parse CONTEXT.md glossary blocks: **Term**: / body / _Avoid_: ..."""
    if text is None:
        p = path or CONTEXT_MD
        text = p.read_text(encoding="utf-8")
    terms: list[GlossaryTerm] = []
    current: GlossaryTerm | None = None
    body: list[str] = []

    def flush() -> None:
        nonlocal current, body
        if current is None:
            return
        current.definition = " ".join(s.strip() for s in body if s.strip()).strip()
        terms.append(current)
        current = None
        body = []

    for line in text.splitlines():
        m = _TERM_RE.match(line.strip())
        if m:
            flush()
            current = GlossaryTerm(name=m.group(1).strip(), definition="")
            continue
        if current is None:
            continue
        am = _AVOID_RE.match(line.strip())
        if am:
            current.avoid = am.group(1).strip()
            flush()
            continue
        if line.strip().startswith("##"):
            flush()
            continue
        body.append(line)
    flush()
    return terms


def parse_module_table(text: str | None = None, path: Path | None = None) -> list[dict[str, str]]:
    """Parse AGENTS.md refactor module rows into {n, name, code, state}."""
    if text is None:
        p = path or AGENTS_MD
        text = p.read_text(encoding="utf-8")
    rows: list[dict[str, str]] = []
    for line in text.splitlines():
        m = _MODULE_ROW_RE.match(line)
        if not m:
            continue
        code = (m.group(3) or "").strip().replace("`", "")
        rows.append(
            {
                "n": m.group(1),
                "name": m.group(2).strip(),
                "code": code,
                "state": m.group(4).strip(),
            }
        )
    return rows


def walkthrough_stages() -> list[WalkthroughStage]:
    return [
        WalkthroughStage(
            id="orient",
            title="Glossary and contracts",
            intent="Learn the shared vocabulary and Meta↔Micro contracts before changing prompts or queues.",
            glossary=["Prompt Recipe", "Seed", "Matrix Seeds Out", "Evidence Edge"],
            cli=["# read CONTEXT.md and .01_Taxonomy/contracts/"],
            progress_keys=["modules_done", "contracts"],
        ),
        WalkthroughStage(
            id="recipe-seed",
            title="Prompt Recipe + Seed Policy",
            intent="Lock named recipe parts and a screening seed; never invent bare SEED ints or pasted NEG blocks.",
            glossary=["Prompt Recipe", "Seed"],
            cli=[
                "from comfyui_harness.prompt_recipe import PromptRecipe",
                "from comfyui_harness.seed_policy import screening",
            ],
            progress_keys=["modules_done"],
        ),
        WalkthroughStage(
            id="run-record",
            title="Generation Run / Run Record",
            intent="Queue one image request; miga.db is authoritative; PNG metadata is recovery only.",
            glossary=["Generation Run", "Run Record", "Sweep"],
            cli=["# use GenerationRuns + dispatcher; live images -> D:/.000_AI_Studio_Lib/media/.01_StudioShoot"],
            progress_keys=["runs", "scores"],
        ),
        WalkthroughStage(
            id="exercise",
            title="Prompt Exercise expand",
            intent="One hypothesis, one axis. Expand into tagged Generation Runs.",
            glossary=["Prompt Exercise"],
            cli=[
                "python scripts/exercise_board.py create --hypothesis '...' --axis act --values a b --checkpoint CKPT",
                "python scripts/exercise_board.py expand EXERCISE_ID --queue",
            ],
            progress_keys=["exercises", "exercises_by_status"],
        ),
        WalkthroughStage(
            id="score",
            title="Score Evidence",
            intent="Write human/VLM/preference judgments through score_evidence into run_scores.",
            glossary=["Score Evidence"],
            cli=["# pipeline.db_write_miga / score_evidence.record_evidence"],
            progress_keys=["scores"],
        ),
        WalkthroughStage(
            id="edges",
            title="Evidence Edge accept/reject",
            intent="Propose directed claims from an exercise; only accepted edges feed curated findings.",
            glossary=["Evidence Edge", "Prompt Exercise"],
            cli=[
                "python scripts/exercise_board.py propose EXERCISE_ID --from axis:act --to trait:X --direction improves --n 2",
                "python scripts/exercise_board.py edge EDGE_ID --accept",
            ],
            progress_keys=["edges", "edges_by_status"],
        ),
        WalkthroughStage(
            id="findings",
            title="Findings promotion",
            intent="Promote keepers into FINDINGS_INDEX / library by hand; hub notes are scratch only.",
            glossary=["Evidence Edge"],
            cli=["# see FINDINGS_INDEX.md; python scripts/findings_status.py"],
            progress_keys=["edges_accepted", "findings_surfaces"],
        ),
    ]


def list_contracts(contracts_dir: Path | None = None) -> list[dict[str, Any]]:
    root = contracts_dir or CONTRACTS_DIR
    if not root.is_dir():
        return []
    out: list[dict[str, Any]] = []
    for p in sorted(root.glob("*.json")):
        item: dict[str, Any] = {"name": p.name, "path": str(p), "bytes": p.stat().st_size}
        if p.name == "SCHEMA_REGISTRY.json":
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                item["summary"] = {
                    "keys": sorted(data.keys()) if isinstance(data, dict) else [],
                    "type": type(data).__name__,
                }
            except (OSError, json.JSONDecodeError) as e:
                item["summary"] = {"error": str(e)}
        out.append(item)
    return out


def read_contract(name: str, contracts_dir: Path | None = None) -> dict[str, Any]:
    root = contracts_dir or CONTRACTS_DIR
    safe = Path(name).name
    path = (root / safe).resolve()
    try:
        path.relative_to(root.resolve())
    except ValueError as e:
        raise FileNotFoundError(safe) from e
    if not path.is_file():
        raise FileNotFoundError(safe)
    text = path.read_text(encoding="utf-8")
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        data = None
    return {"name": safe, "path": str(path), "json": data, "text": text if data is None else None}


def findings_index(
    registry_path: Path | None = None,
    index_md: Path | None = None,
) -> dict[str, Any]:
    reg_path = registry_path or FINDINGS_REGISTRY
    md_path = index_md or FINDINGS_INDEX_MD
    registry: dict[str, Any] = {}
    if reg_path.is_file():
        registry = json.loads(reg_path.read_text(encoding="utf-8"))
    surfaces = registry.get("surfaces") or []
    legend = registry.get("status_legend") or {}
    start_here: list[dict[str, str]] = []
    if md_path.is_file():
        in_table = False
        for line in md_path.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith("| Need |"):
                in_table = True
                continue
            if in_table:
                if not line.strip().startswith("|"):
                    break
                if line.strip().startswith("|---"):
                    continue
                cols = [c.strip() for c in line.strip().strip("|").split("|")]
                if len(cols) >= 3:
                    start_here.append({"need": cols[0], "open": cols[1], "status": cols[2]})
    return {
        "status_legend": legend,
        "surfaces": [
            {
                "id": s.get("id"),
                "lane": s.get("lane"),
                "status": s.get("status"),
                "role": s.get("role"),
                "path": s.get("path"),
                "claims": s.get("claims"),
                "last_verified": s.get("last_verified"),
            }
            for s in surfaces
            if isinstance(s, dict)
        ],
        "start_here": start_here,
        "index_path": str(md_path),
        "registry_path": str(reg_path),
    }


def _count_by(conn: sqlite3.Connection, table: str, col: str) -> dict[str, int]:
    try:
        rows = conn.execute(f"SELECT {col}, COUNT(*) AS n FROM {table} GROUP BY {col}").fetchall()
    except sqlite3.Error:
        return {}
    return {str(r[0]): int(r[1]) for r in rows}


def progress_snapshot(
    *,
    miga_db: Path | None = None,
    exercises_db: Path | None = None,
    agents_md: Path | None = None,
    contracts_dir: Path | None = None,
    registry_path: Path | None = None,
) -> dict[str, Any]:
    modules = parse_module_table(path=agents_md)
    modules_done = sum(1 for m in modules if m["state"].lower().startswith("done"))
    contracts = list_contracts(contracts_dir)
    findings = findings_index(registry_path=registry_path)

    runs = 0
    scores = 0
    recent_runs: list[dict[str, Any]] = []
    if miga_db and miga_db.is_file():
        conn = sqlite3.connect(str(miga_db))
        conn.row_factory = sqlite3.Row
        try:
            runs = int(conn.execute("SELECT COUNT(*) FROM generation_runs").fetchone()[0])
            try:
                scores = int(conn.execute("SELECT COUNT(*) FROM run_scores").fetchone()[0])
            except sqlite3.Error:
                scores = 0
            recent = conn.execute(
                """SELECT id, session_name, status, run_name, started_at, output_path
                   FROM generation_runs ORDER BY id DESC LIMIT 12"""
            ).fetchall()
            recent_runs = [dict(r) for r in recent]
        except sqlite3.Error:
            pass
        finally:
            conn.close()

    exercises_by_status: dict[str, int] = {}
    edges_by_status: dict[str, int] = {}
    exercises = 0
    edges = 0
    if exercises_db and exercises_db.is_file():
        conn = sqlite3.connect(str(exercises_db))
        try:
            exercises_by_status = _count_by(conn, "prompt_exercises", "status")
            edges_by_status = _count_by(conn, "evidence_edges", "status")
            exercises = sum(exercises_by_status.values())
            edges = sum(edges_by_status.values())
        finally:
            conn.close()

    return {
        "modules": modules,
        "modules_done": modules_done,
        "modules_total": len(modules),
        "contracts": len(contracts),
        "runs": runs,
        "scores": scores,
        "exercises": exercises,
        "exercises_by_status": exercises_by_status,
        "edges": edges,
        "edges_by_status": edges_by_status,
        "edges_accepted": edges_by_status.get("accepted", 0),
        "findings_surfaces": len(findings.get("surfaces") or []),
        "recent_runs": recent_runs,
    }


def load_loras_catalog(path: Path | None = None) -> dict[str, Any]:
    p = path or LORAS_JSON
    if not p.is_file():
        return {"version": 0, "loras": [], "counts": {}, "categories": []}
    return json.loads(p.read_text(encoding="utf-8"))


def load_lora_stacks(path: Path | None = None) -> dict[str, Any]:
    p = path or LORA_STACKS_JSON
    if not p.is_file():
        return {"version": 0, "stacks": []}
    return json.loads(p.read_text(encoding="utf-8"))


def _resolve_lora_widget_name(raw: str, catalog: dict[str, Any] | None = None) -> str:
    """Map bare filename or rel_path to ComfyUI lora_name (backslash widget path)."""
    raw = (raw or "").strip()
    if not raw:
        return raw
    norm = raw.replace("\\", "/")
    # Already a foldered widget path
    if "/" in norm and norm.lower().endswith(".safetensors"):
        return norm.replace("/", "\\")
    cat = catalog if catalog is not None else load_loras_catalog()
    base = Path(norm).name
    hits = [
        e
        for e in (cat.get("loras") or [])
        if (e.get("filename") or "") == base or Path((e.get("rel_path") or "")).name == base
    ]
    if not hits:
        return raw.replace("/", "\\")
    # Prefer Models-root entries when duplicates exist
    hits.sort(key=lambda e: 0 if (e.get("source") or e.get("root") or "") == "Models" else 1)
    rel = (hits[0].get("rel_path") or base).replace("/", "\\")
    return rel


def stack_to_locked_loras(stack: dict[str, Any]) -> list[dict[str, Any]]:
    cat = load_loras_catalog()
    out: list[dict[str, Any]] = []
    for item in stack.get("loras") or []:
        raw = item.get("filename") or item.get("name") or ""
        out.append(
            {
                "name": _resolve_lora_widget_name(raw, cat),
                "weight_model": item.get("weight_model", 0.5),
                "weight_clip": item.get("weight_clip", item.get("weight_model", 0.5)),
            }
        )
    return out


def get_stack(stack_id: str, path: Path | None = None) -> dict[str, Any] | None:
    for s in load_lora_stacks(path).get("stacks") or []:
        if s.get("id") == stack_id:
            return s
    return None


def loras_summary(
    *,
    category: str | None = None,
    stack_role: str | None = None,
    family: str | None = None,
    source: str | None = None,
    q: str | None = None,
    catalog_path: Path | None = None,
) -> dict[str, Any]:
    cat = load_loras_catalog(catalog_path)
    rows = list(cat.get("loras") or [])
    if category:
        rows = [e for e in rows if e.get("category") == category]
    if stack_role:
        rows = [e for e in rows if e.get("stack_role") == stack_role]
    if family:
        rows = [e for e in rows if (e.get("family") or "").lower() == family.lower()]
    if source:
        rows = [e for e in rows if e.get("source") == source]
    if q:
        ql = q.lower()
        rows = [
            e
            for e in rows
            if ql in (e.get("filename") or "").lower()
            or ql in (e.get("best_use") or "").lower()
            or ql in (e.get("notes") or "").lower()
            or ql in (e.get("label") or "").lower()
        ]
    by_role: dict[str, int] = {}
    by_cat: dict[str, int] = {}
    guided = 0
    for e in cat.get("loras") or []:
        role = e.get("stack_role") or "base"
        by_role[role] = by_role.get(role, 0) + 1
        c = e.get("category") or "other"
        by_cat[c] = by_cat.get(c, 0) + 1
        if e.get("best_use"):
            guided += 1
    slim = [
        {
            "id": e.get("id"),
            "filename": e.get("filename"),
            "label": e.get("label"),
            "category": e.get("category"),
            "stack_role": e.get("stack_role"),
            "family": e.get("family"),
            "source": e.get("source"),
            "gameart_fit": e.get("gameart_fit"),
            "best_use": e.get("best_use") or "",
            "weak_at": e.get("weak_at") or "",
            "pairs_with": e.get("pairs_with") or [],
            "conflicts_with": e.get("conflicts_with") or [],
            "default_weight": e.get("default_weight"),
            "tested": bool(e.get("tested")),
            "notes": e.get("notes") or "",
            "rel_path": e.get("rel_path"),
        }
        for e in rows
    ]
    return {
        "total": len(cat.get("loras") or []),
        "filtered": len(slim),
        "guided": guided,
        "by_role": by_role,
        "by_category": by_cat,
        "loras": slim,
        "catalog_path": str(catalog_path or LORAS_JSON),
    }


def catalog_bundle(
    *,
    miga_db: Path | None = None,
    exercises_db: Path | None = None,
) -> dict[str, Any]:
    stacks = load_lora_stacks()
    loras_cat = load_loras_catalog()
    return {
        "glossary": [t.to_dict() for t in parse_glossary()],
        "walkthrough": [s.to_dict() for s in walkthrough_stages()],
        "contracts": list_contracts(),
        "findings": findings_index(),
        "progress": progress_snapshot(miga_db=miga_db, exercises_db=exercises_db),
        "modules": parse_module_table(),
        "lora_stacks": stacks.get("stacks") or [],
        "loras_meta": {
            "total": (loras_cat.get("counts") or {}).get("total")
            or len(loras_cat.get("loras") or []),
            "guided": sum(1 for e in (loras_cat.get("loras") or []) if e.get("best_use")),
            "stacks": len(stacks.get("stacks") or []),
        },
    }
