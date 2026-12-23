#!/usr/bin/env python3
"""Audit saved ComfyUI graphs against the live Art runtime.

A saved workflow fails in ways the ComfyUI sidebar cannot show you:

* a node class the running server does not have (custom node removed or renamed);
* a combo widget pointing at a file the server no longer lists (weight deleted, LoRA
  renamed, shelf reorganised);
* a ``LoadImage`` / ``PixaromaLoadImageMini`` fixture that is not in Art's input
  listing (``MISSING_INPUT``). That is a missing sample image, not a missing
  custom-node class or a missing ``.safetensors`` / ``.gguf`` weight.

Both stay silent until you open the graph and see red nodes. This script reads ``/object_info``
from Art and checks every graph under ``ComfyUI-Art/user/default/workflows`` against it. By default it is **read-only**: it prints a verdict per graph and
optionally writes JSON/Markdown, and nothing is moved, renamed or deleted. The two repair flags are
opt-in and both copy the original into ``scripts/artifacts/fix_backup/`` first — ``--fix`` for drifted
paths, ``--retarget`` for deleted weights that have a sanctioned substitute on the shelf.

Combo values are matched with one deliberate tolerance: a value is only an error when the node
class offers it *nowhere*. Custom nodes with dynamic widgets shift ``widgets_values`` positions,
and a positional mismatch would raise a false alarm whenever the value is plainly one the server
lists. Values are checked against the union of that node's combo options; position is used only
to name the input in the message.

Art must be up for a live audit. ``--offline`` reuses the cached ``/object_info`` snapshot, but a
stale cache hides exactly the deletions this script exists to find, so the report says so.

Two JSON files under the workflow root are not UI graphs and stay ``SKIP``:
``Bench/Sliders/RANGES.json`` (slider-lab sidecar) and
``Studio/Chromatic_Studio/Aspen_3D_Rig_Demo_API.json`` (API-format export).

The three Bench graphs that currently fail a full audit do so only because their
sample input images are absent from ``ComfyUI-Art/input``. ``--production``
already excludes those Bench lanes.

Usage:
    python scripts/audit_workflows.py                     # both roots, verdicts + top findings
    python scripts/audit_workflows.py --root workflows    # one root only
    python scripts/audit_workflows.py --only-broken       # hide the graphs that are fine
    python scripts/audit_workflows.py --production        # production lanes only
    python scripts/audit_workflows.py --json scripts/artifacts/workflow_audit.json
    python scripts/audit_workflows.py --md scripts/artifacts/workflow_audit.md
    python scripts/audit_workflows.py --offline           # cached /object_info

Repointing a deleted weight at a file that is on disk:

    python scripts/audit_workflows.py --root workflows \
        --retarget "old-name.safetensors=Krea-2\\NSFW\\FP8 (native 4070)\\new-name.safetensors"

``--retarget`` only touches diffusion-model loader nodes (``UNETLoader``, ``UnetLoaderGGUF``). It
switches the class as well as the name, because the class decides which extensions the combo lists:
a GGUF graph pointed at a ``.safetensors`` needs ``UNETLoader`` plus the ``weight_dtype`` slot.

Reports belong in ``scripts/artifacts/`` (git-ignored): they are snapshots, not sources.

Exit codes: 0 = every graph loads, 1 = at least one graph is broken or missing a
required input fixture, 2 = no snapshot available.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
ART_URL = "http://127.0.0.1:8188"
WORKFLOW_ROOT = REPO_ROOT / "ComfyUI-Art" / "user" / "default"
MODELS_ROOT = REPO_ROOT / "Models"
INPUT_ROOT = REPO_ROOT / "ComfyUI-Art" / "input"
CACHE_PATH = REPO_ROOT / "scripts" / "artifacts" / "comfy_object_info.json"

DEFAULT_ROOTS = ("workflows",)

# Relative paths under a workflow root (forward slashes). Bench/Reference stay in full audits.
PRODUCTION_LANE_PREFIXES = (
    "Studio/StudioShoot/",
    "Studio/Chromatic_Studio/",
    "MOSS/",
    "Cleanup/",
    "Bench/Sliders/",
)

# Copy-in plug-in loop templates (see docs/adr/0006-krea2-quick-loop-templates-and-seams.md).
TEMPLATE_LANE_PREFIXES = (
    "Studio/Templates/",
)

# In-tree museum / catalogs — excluded unless --include-museum (sidebar noise; see ADR 0005).
MUSEUM_REL_MARKERS = ("/_archive/", "/retired-catalogs/")

# Widget-ish input types. Everything else is a socket with no slot in widgets_values.
WIDGET_TYPES = {"INT", "FLOAT", "STRING", "BOOLEAN", "COMBO"}

# Node modes that stop a graph from executing the node. Errors under these are downgrades.
MODE_MUTE = 2
MODE_BYPASS = 4

MODEL_EXT = re.compile(r"\.(safetensors|gguf|ckpt|pt|pth|bin|onnx)$", re.I)
MODEL_SUFFIXES = {".safetensors", ".gguf", ".ckpt", ".pt", ".pth", ".bin", ".onnx"}
IMAGE_EXT = re.compile(r"\.(png|jpe?g|webp|bmp|gif|tif?f)$", re.I)
IMAGE_LOADERS = {
    "LoadImage",
    "LoadImageMask",
    "LoadImageOutput",
    "PixaromaLoadImageMini",
}
IMAGE_INPUT_NAMES = {"image", "image_path"}

# Diffusion-model loaders and the widget slots each expects. The class decides which extensions its
# ``unet_name`` combo lists, so a graph saved against the GGUF loader cannot be pointed at a
# ``.safetensors`` by editing the name alone: the class has to move with the file, and the core
# ``UNETLoader`` carries an extra ``weight_dtype`` slot the GGUF loader does not have.
UNET_LOADERS = {
    "UNETLoader": ("unet_name", "weight_dtype"),
    "UnetLoaderGGUF": ("unet_name",),
    "UnetLoaderGGUFAdvanced": ("unet_name",),
}

# Model type -> subdirectories under Models/, mirroring extra_model_paths.yaml. The graph stores a
# path relative to the type directory, so a shelf reorg keeps the file but breaks the reference.
MODEL_DIRS = {
    "loras": ("loras",),
    "diffusion_models": ("unet", "diffusion_models"),
    "vae": ("vae",),
    "text_encoders": ("text_encoders", "clip"),
    "checkpoints": ("checkpoints",),
    "controlnet": ("controlnet",),
    "upscale_models": ("upscale_models",),
    "clip_vision": ("clip_vision",),
    "model_patches": ("model_patches",),
    "embeddings": ("embeddings",),
}

# Loader input name -> model type. Core nodes agree on these; the Chromatic custom nodes reuse
# lora_name / unet_name for the same shelves, which is why a path check beats a combo check.
INPUT_TYPE = {
    "lora_name": "loras",
    "unet_name": "diffusion_models",
    "ckpt_name": "checkpoints",
    "vae_name": "vae",
    "clip_name": "text_encoders",
    "clip_name1": "text_encoders",
    "clip_name2": "text_encoders",
    "clip_name3": "text_encoders",
    "control_net_name": "controlnet",
    "model_name": "upscale_models",
}

# Classes the ComfyUI frontend provides itself, so they never appear in /object_info. rgthree's
# muters, labels and collectors are the same kind of virtual node — UI state, not execution.
FRONTEND_ONLY = {
    "Note",
    "MarkdownNote",
    "Reroute",
    "PrimitiveNode",
    "Fast Groups Muter (rgthree)",
    "Fast Muter (rgthree)",
    "Fast Bypasser (rgthree)",
    "Label (rgthree)",
    "Mute / Bypass Repeater (rgthree)",
    "Node Collector (rgthree)",
    "Bookmark (rgthree)",
}

# Families retired per AGENTS.md / MODEL_HOSTS.md. A filename that also says Krea is live and is
# never flagged — CyberRealistic_Krea2_* is current, cyberrealisticXL_* is not.
RETIRED_PATTERNS = (
    (re.compile(r"cyberrealisticxl|cyberrealistic[_-]?xl|(?:^|[^a-z0-9])crp(?:[^a-z0-9]|$)", re.I), "SDXL-era CyberRealistic / CRP"),
    (re.compile(r"pony", re.I), "Pony (purged SDXL family)"),
    (re.compile(r"realvisxl|realvislightning", re.I), "RealVis XL (SDXL)"),
    (re.compile(r"(?:^|[^a-z0-9])sdxl(?:[^a-z0-9]|$)", re.I), "SDXL-era checkpoint"),
    (re.compile(r"\bjuggernaut(?!_moss)", re.I), "SDXL-era Juggernaut checkpoint"),
    (re.compile(r"z[_-]?image|zimage", re.I), "Z-Image (retired)"),
    (re.compile(r"klein|flux[._-]?2(?!-vae_small)", re.I), "Flux2-Klein (retired)"),
    (re.compile(r"stablediffusion|(?:^|[^a-z0-9])sd1[._]5(?:[^a-z0-9]|$)", re.I), "SD 1.5-era checkpoint"),
)
RETIRED_LIVE_EXEMPT = re.compile(r"cyberrealistic[_-]?krea", re.I)



# -------------------------------------------------------------------------- runtime snapshot


def fetch_object_info(offline: bool) -> tuple[dict, str]:
    """Return ({class_name: class_info}, provenance)."""
    if not offline:
        try:
            with urllib.request.urlopen(f"{ART_URL}/object_info", timeout=30) as resp:
                info = json.loads(resp.read().decode("utf-8"))
            CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
            CACHE_PATH.write_text(json.dumps(info), encoding="utf-8")
            return info, f"live {ART_URL}/object_info"
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            if not CACHE_PATH.exists():
                print(
                    f"Art is not answering on {ART_URL} and no cache exists at {CACHE_PATH}\n"
                    f"Start it with .00_Starter_BATs\\Start_ComfyUI_Art.bat  ({exc})",
                    file=sys.stderr,
                )
                raise SystemExit(2) from exc
            print(f"  !!  Art unreachable ({exc}); falling back to cache")

    if not CACHE_PATH.exists():
        print(f"no cached /object_info at {CACHE_PATH}; run once with Art up", file=sys.stderr)
        raise SystemExit(2)

    age_h = (time.time() - CACHE_PATH.stat().st_mtime) / 3600
    return json.loads(CACHE_PATH.read_text(encoding="utf-8")), f"cache {CACHE_PATH.name} ({age_h:.1f}h old)"


def effective_widgets(node: dict, specs: list[str | None]) -> list[tuple[str | None, object]]:
    """The widget values the frontend will actually use, as ``[(name, value)]``.

    A node stores its widgets twice: positional ``widgets_values`` and a name-keyed
    ``widgets_values_named``. The frontend treats the named store as authoritative when it exists
    (``treeUtil`` canonicalises with ``widgets_values_named ?? …``), so a repair that only rewrites
    the positional array leaves the node still pointing at the old file. Named wins here for the same
    reason it wins there; slots the named store does not cover keep their positional value.
    """
    values = node.get("widgets_values")
    if isinstance(values, dict):
        pairs: dict[str | None, object] = dict(values)
    else:
        values = list(values or [])
        pairs = {}
        for index in range(min(len(values), len(specs))):
            pairs[specs[index]] = values[index]
    named = node.get("widgets_values_named")
    if isinstance(named, dict):
        for name, value in named.items():
            pairs[name] = value
    return list(pairs.items())


def widget_specs(class_info: dict) -> list[str | None]:
    """Ordered widget slots for a node class.

    ``None`` marks a slot that consumes a ``widgets_values`` entry but has nothing to validate
    (the ``control_after_generate`` companion that follows a seed).
    """
    specs: list[str | None] = []
    inputs = class_info.get("input") or {}
    for section in ("required", "optional"):
        for name, spec in (inputs.get(section) or {}).items():
            if not isinstance(spec, list) or not spec:
                continue
            kind = spec[0]
            opts = spec[1] if len(spec) > 1 and isinstance(spec[1], dict) else {}
            if opts.get("forceInput"):
                continue  # promoted to a socket in this build; no widget slot
            if isinstance(kind, list) or kind == "COMBO" or kind in WIDGET_TYPES:
                specs.append(name)
                if opts.get("control_after_generate"):
                    specs.append(None)
    return specs


def combo_options(class_info: dict) -> dict[str, list]:
    """{input_name: allowed values} for every combo input on the class."""
    out: dict[str, list] = {}
    inputs = class_info.get("input") or {}
    for section in ("required", "optional"):
        for name, spec in (inputs.get(section) or {}).items():
            if not isinstance(spec, list) or not spec:
                continue
            kind = spec[0]
            if isinstance(kind, list):
                out[name] = kind
            elif kind == "COMBO":
                opts = spec[1] if len(spec) > 1 and isinstance(spec[1], dict) else {}
                out[name] = list(opts.get("options") or [])
    return out


# -------------------------------------------------------------------------- graph walking


def graph_nodes(graph: dict) -> list[dict]:
    """Every node in a UI-format graph, including subgraph and group-node definitions."""
    nodes = list(graph.get("nodes") or [])
    definitions = graph.get("definitions") or {}
    for sub in definitions.get("subgraphs") or []:
        nodes.extend(sub.get("nodes") or [])
    for group in ((graph.get("extra") or {}).get("groupNodes") or {}).values():
        nodes.extend(group.get("nodes") or [])
    return nodes


def subgraph_names(graph: dict) -> set[str]:
    """Types that stand for a subgraph/group node rather than a server class."""
    names: set[str] = set()
    for sub in ((graph.get("definitions") or {}).get("subgraphs") or []):
        for key in ("id", "name"):
            if sub.get(key):
                names.add(str(sub[key]))
    for name in ((graph.get("extra") or {}).get("groupNodes") or {}):
        names.add(str(name))
    return names


def retired_hits(value: str) -> list[str]:
    if RETIRED_LIVE_EXEMPT.search(value):
        return []
    return [reason for pattern, reason in RETIRED_PATTERNS if pattern.search(value)]


def build_disk_index(models_root: Path) -> dict[str, list[tuple[str, str]]]:
    """{basename_lower: [(model_type, path_relative_to_that_type_dir)]} for every weight on disk.

    Names only — the walk never opens a file, so the whole Models/ tree indexes in a second or two.
    """
    index: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for model_type, dirs in MODEL_DIRS.items():
        for sub in dirs:
            base = models_root / sub
            if not base.is_dir():
                continue
            for path in base.rglob("*"):
                if path.is_file() and path.suffix.lower() in MODEL_SUFFIXES:
                    index[path.name.lower()].append((model_type, str(path.relative_to(base))))
    return index


def resolve_model(value: str, model_type: str | None,
                  disk: dict[str, list[tuple[str, str]]]) -> tuple[str, str]:
    """Locate a path a graph remembers. Returns (state, detail) where state is ok / drift / missing.

    ``drift`` is the repairable case: the weight is still on disk under a different shelf. That is
    what a reorg leaves behind, and it is why "broken workflow" is usually not a missing download.
    """
    wanted = value.replace("/", "\\")
    hits = disk.get(Path(wanted).name.lower()) or []
    if not hits:
        return "missing", ""
    same_type = [(kind, rel) for kind, rel in hits if model_type is None or kind == model_type] or hits
    if any(rel == wanted for _kind, rel in same_type):
        return "ok", ""
    if len(same_type) == 1:
        return "drift", same_type[0][1]
    return "ambiguous", f"{len(same_type)} files share that name ({same_type[0][1]} ...)"


def is_missing_input_fixture(node_type: str, input_name: str | None, value: str) -> bool:
    """True when a LoadImage-style combo names a sample file the runtime does not list."""
    if node_type not in IMAGE_LOADERS:
        return False
    if input_name not in IMAGE_INPUT_NAMES:
        return False
    return bool(IMAGE_EXT.search(value) or Path(value.replace("/", "\\")).suffix)


def input_fixture_detail(value: str, input_root: Path | None) -> str:
    if input_root is None:
        return value
    candidate = input_root / value.replace("/", "\\")
    if candidate.is_file():
        return f"{value} (on disk but not in the live input listing)"
    return f"{value} (not under {input_root})"


def audit_graph(
    path: Path,
    object_info: dict,
    disk: dict[str, list[tuple[str, str]]],
    input_root: Path | None = None,
) -> dict:
    try:
        graph = json.loads(path.read_text(encoding="utf-8-sig"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        return {"path": path, "verdict": "BROKEN", "errors": [f"unreadable JSON: {exc}"],
                "stale": [], "warnings": [], "missing_input": []}

    if not isinstance(graph, dict):
        return {"path": path, "verdict": "BROKEN", "errors": ["top level is not an object"],
                "stale": [], "warnings": [], "missing_input": []}
    if "nodes" not in graph and "definitions" not in graph:
        # API-format export or a stray sidecar; still valid JSON, just not an openable graph.
        return {"path": path, "verdict": "SKIP", "errors": [], "stale": [],
                "warnings": ["not a UI graph"], "missing_input": []}

    broken: list[str] = []
    stale: list[str] = []
    warnings: list[str] = []
    missing_input: list[str] = []
    soft: list[str] = []  # findings under muted/bypassed nodes
    internal = subgraph_names(graph)
    fixtures_root = INPUT_ROOT if input_root is None else input_root

    for node in graph_nodes(graph):
        node_type = str(node.get("type") or "")
        if (not node_type or node_type in internal or node_type in FRONTEND_ONLY
                or node_type.startswith("workflow>")):
            continue
        muted = node.get("mode") in (MODE_MUTE, MODE_BYPASS)
        suffix = " [bypassed]" if muted else ""
        where = f"{node_type}#{node.get('id')}"

        class_info = object_info.get(node_type)
        if class_info is None:
            (soft if muted else broken).append(
                f"unknown node class {node_type} (custom node missing?){suffix}")
            continue

        specs = widget_specs(class_info)
        options = combo_options(class_info)
        offered = {str(option) for values in options.values() for option in values}

        values = node.get("widgets_values")
        if isinstance(values, dict):
            values = list(values.values())
        values = list(values or [])
        named_values = node.get("widgets_values_named")
        if isinstance(named_values, dict):
            values.extend(named_values.values())

        # Only combo slots are checkable against the server; free-text and numeric slots accept
        # anything. Slots past the end of the current spec list are dead state the frontend drops
        # on load, so they are skipped rather than reported.
        for name, value in effective_widgets(node, specs):
            if not name or not isinstance(value, str) or not value:
                continue
            allowed = options.get(name)
            if allowed is not None and value in {str(option) for option in allowed}:
                continue
            if allowed is not None and value in offered:
                continue  # position drifted; the value is still valid somewhere on this class
            if not MODEL_EXT.search(value):
                if allowed is not None:
                    if is_missing_input_fixture(node_type, name, value):
                        detail = input_fixture_detail(value, fixtures_root)
                        (soft if muted else missing_input).append(
                            f"{where} {name}: MISSING_INPUT -- {detail}{suffix}")
                    else:
                        (soft if muted else broken).append(
                            f"{where} {name}: value not offered -- {value}{suffix}")
                continue  # free text such as a filename_prefix
            # A weight path: the combo cannot settle it (Chromatic_LoraPicker stores it as a
            # STRING), so resolve the name against the shelves that exist now.
            state, detail = resolve_model(value, INPUT_TYPE.get(name), disk)
            if state == "drift":
                (soft if muted else stale).append(
                    f"{where} {name}: moved -> {detail}{suffix}")
            elif state == "ambiguous":
                (soft if muted else stale).append(
                    f"{where} {name}: ambiguous -> {detail}{suffix}")
            elif state == "missing":
                (soft if muted else broken).append(
                    f"{where} {name}: missing weight -- {value}{suffix}")

        for value in values:
            if not isinstance(value, str) or not MODEL_EXT.search(value):
                continue  # retired-family checks only make sense on a weight path, not on prose
            for reason in retired_hits(value):
                note = f"{where} retired family ({reason}): {value}"
                if note not in warnings:
                    warnings.append(note)

    if broken:
        verdict = "BROKEN"
    elif missing_input:
        verdict = "MISSING_INPUT"
    elif stale:
        verdict = "STALE"
    elif warnings or soft:
        verdict = "WARN"
    else:
        verdict = "OK"
    return {"path": path, "verdict": verdict, "errors": broken + soft,
            "stale": stale, "warnings": warnings, "missing_input": missing_input}


# -------------------------------------------------------------------------- repair


def drifted_values(graph: dict, object_info: dict,
                   disk: dict[str, list[tuple[str, str]]]) -> dict[str, str]:
    """{old_path: new_path} for every weight the shelves moved, unambiguous cases only.

    Only ``drift`` is returned — a name that resolves to exactly one file. ``ambiguous`` and
    ``missing`` are deliberately left alone: guessing which of two same-named LoRAs a graph meant
    is how a repair silently changes the look of a shot.
    """
    fixes: dict[str, str] = {}
    internal = subgraph_names(graph)
    for node in graph_nodes(graph):
        node_type = str(node.get("type") or "")
        if (not node_type or node_type in internal or node_type in FRONTEND_ONLY
                or node_type.startswith("workflow>")):
            continue
        class_info = object_info.get(node_type)
        if class_info is None:
            continue
        specs = widget_specs(class_info)
        for name, value in effective_widgets(node, specs):
            if not name or not isinstance(value, str) or not MODEL_EXT.search(value):
                continue
            state, detail = resolve_model(value, INPUT_TYPE.get(name), disk)
            if state == "drift" and detail != value:
                fixes[value] = detail
    return fixes


def apply_fixes(path: Path, fixes: dict[str, str], backup_root: Path, root: Path) -> list[tuple[str, str]]:
    """Rewrite drifted strings in place, updating both widget stores.

    The JSON is edited as text first so formatting elsewhere is preserved byte-for-byte.
    A structural check follows so neither ``widgets_values`` nor ``widgets_values_named``
    can stay stale when stored with different slash style or Unicode escaping.
    """
    raw = path.read_text(encoding="utf-8-sig")
    new_raw = raw
    applied: list[tuple[str, str]] = []
    for old, new in fixes.items():
        token_new = json.dumps(new)   # escapes backslashes exactly as the file stores them
        replaced = False
        for token_old in dict.fromkeys((json.dumps(old), json.dumps(old, ensure_ascii=False))):
            if token_old in new_raw:
                new_raw = new_raw.replace(token_old, token_new)
                replaced = True
        if replaced:
            applied.append((old, new))

    fixes_norm = {old.replace("/", "\\"): new for old, new in fixes.items()}
    try:
        graph = json.loads(new_raw)
    except json.JSONDecodeError:
        graph = None
    structural_changed = False
    if isinstance(graph, dict):
        for node in graph_nodes(graph):
            values = node.get("widgets_values")
            if isinstance(values, list):
                for idx, val in enumerate(values):
                    if isinstance(val, str):
                        target = fixes.get(val) or fixes_norm.get(val.replace("/", "\\"))
                        if target is not None and target != val:
                            values[idx] = target
                            structural_changed = True
                            pair = (val, target)
                            if pair not in applied:
                                applied.append(pair)
            elif isinstance(values, dict):
                for key, val in values.items():
                    if isinstance(val, str):
                        target = fixes.get(val) or fixes_norm.get(val.replace("/", "\\"))
                        if target is not None and target != val:
                            values[key] = target
                            structural_changed = True
                            pair = (val, target)
                            if pair not in applied:
                                applied.append(pair)
            named = node.get("widgets_values_named")
            if isinstance(named, dict):
                for key, val in named.items():
                    if isinstance(val, str):
                        target = fixes.get(val) or fixes_norm.get(val.replace("/", "\\"))
                        if target is not None and target != val:
                            named[key] = target
                            structural_changed = True
                            pair = (val, target)
                            if pair not in applied:
                                applied.append(pair)
        if structural_changed:
            new_raw = json.dumps(graph, indent=2, ensure_ascii=False) + "\n"

    if not applied:
        return []
    backup = backup_root / path.relative_to(root)
    backup.parent.mkdir(parents=True, exist_ok=True)
    backup.write_text(raw, encoding="utf-8")
    path.write_text(new_raw, encoding="utf-8")
    return applied


# -------------------------------------------------------------------------- retargeting

def normalize_widget_path(value: str) -> str:
    """Collapse the backslash runs that a shell or a copied JSON string leave behind.

    In memory a widget path carries **one** backslash per separator; ``json.dumps`` escapes it to
    two in the file. A path pasted straight out of a graph (or built by a shell that did its own
    escaping) arrives with two or four, and writing that through gives the frontend a literal
    doubled separator — which is an HTTP 400 on load, not a style question.
    """
    return re.sub(r"\\{2,}", lambda _match: "\\", value.replace("/", "\\"))


def parse_retarget_rules(pairs: list[str] | None) -> dict[str, str]:
    """``--retarget OLD_NAME=NEW_PATH`` pairs, keyed by lowercased basename.

    Keyed on the basename so a rule keeps working after the shelves move again: the graph's stored
    directory is exactly the part that goes stale.
    """
    rules: dict[str, str] = {}
    for pair in pairs or []:
        old, sep, new = pair.partition("=")
        if not sep or not old.strip() or not new.strip():
            raise SystemExit(f"--retarget wants OLD_NAME=NEW_PATH, got {pair!r}")
        rules[Path(old.strip().replace("/", "\\")).name.lower()] = normalize_widget_path(new.strip())
    return rules


def apply_retarget(path: Path, rules: dict[str, str], backup_root: Path,
                   root: Path) -> list[tuple[str, str]]:
    """Repoint every diffusion-model loader that holds a name in ``rules``.

    Only ``UNET_LOADERS`` are touched, so a LoRA, VAE or upscale rule can never fire here by
    accident. Both widget stores are repaired — positional ``widgets_values`` and the name-keyed
    ``widgets_values_named`` that newer frontends treat as authoritative — because fixing one and
    not the other leaves the node still showing the deleted file. The rewrite stays textual when the
    class is already right, which keeps the diff to the changed values; a class change, a missing
    ``weight_dtype`` slot or a dict-shaped store forces a structural rewrite.
    """
    if not rules:
        return []
    raw = path.read_text(encoding="utf-8-sig")
    try:
        graph = json.loads(raw)
    except json.JSONDecodeError:
        return []
    if not isinstance(graph, dict):
        return []

    plans: list[tuple[dict, list[str], str, str]] = []   # (node, old values, target, new type)
    structural = False
    for node in graph_nodes(graph):
        node_type = str(node.get("type") or "")
        if node_type not in UNET_LOADERS:
            continue
        values = node.get("widgets_values")
        named = node.get("widgets_values_named")
        found: list[str] = []
        if isinstance(values, dict):
            if isinstance(values.get("unet_name"), str):
                found.append(values["unet_name"])
        elif isinstance(values, list) and values and isinstance(values[0], str):
            found.append(values[0])
        if isinstance(named, dict) and isinstance(named.get("unet_name"), str):
            found.append(named["unet_name"])

        target = None
        for value in found:
            candidate = rules.get(Path(value.replace("/", "\\")).name.lower())
            if candidate:
                target = candidate
                break
        if not target:
            continue
        olds = [value for value in found if value != target]
        if not olds:
            continue   # both stores already agree with the rule
        target_is_gguf = target.lower().endswith(".gguf")
        new_type = "UnetLoaderGGUF" if target_is_gguf else "UNETLoader"
        if new_type != node_type or isinstance(values, dict) or isinstance(named, dict):
            structural = True
        if not target_is_gguf and isinstance(values, list) and len(values) < 2:
            structural = True   # core UNETLoader needs the weight_dtype slot that GGUF lacks
        plans.append((node, olds, target, new_type))

    if not plans:
        return []

    if structural:
        for node, _olds, target, new_type in plans:
            values = node.get("widgets_values")
            if isinstance(values, dict):
                values["unet_name"] = target
            else:
                seq = list(values or [])
                if seq:
                    seq[0] = target
                else:
                    seq = [target]
                if len(UNET_LOADERS[node_type_default(new_type)]) > 1 and len(seq) < 2:
                    seq.append("default")
                node["widgets_values"] = seq
            named = node.get("widgets_values_named")
            if isinstance(named, dict) and "unet_name" in named:
                named["unet_name"] = target
            node["type"] = new_type
            properties = node.get("properties")
            if isinstance(properties, dict) and "Node name for S&R" in properties:
                properties["Node name for S&R"] = new_type
        new_raw = json.dumps(graph, indent=2, ensure_ascii=False) + "\n"
    else:
        new_raw = raw
        for _node, olds, target, _new_type in plans:
            token_new = json.dumps(target)
            for old in olds:
                token_old = json.dumps(old)
                if token_old not in new_raw:
                    return []   # the value is not stored as a plain JSON string; leave it alone
                new_raw = new_raw.replace(token_old, token_new)

    backup = backup_root / path.relative_to(root)
    backup.parent.mkdir(parents=True, exist_ok=True)
    backup.write_text(raw, encoding="utf-8")
    path.write_text(new_raw, encoding="utf-8")
    return [(old, target) for _node, olds, target, _new_type in plans for old in olds]


def node_type_default(name: str) -> str:
    """Guard for the slot lookup above: an unknown class falls back to the one-slot shape."""
    return name if name in UNET_LOADERS else "UnetLoaderGGUF"


# -------------------------------------------------------------------------- reporting


def normalize_rel_path(root: Path, graph_path: Path) -> str:
    return graph_path.relative_to(root).as_posix()


def is_museum_rel(rel_posix: str) -> bool:
    norm = rel_posix.replace("\\", "/")
    return any(marker in f"/{norm}/" for marker in MUSEUM_REL_MARKERS)


def is_production_lane(rel_posix: str) -> bool:
    norm = rel_posix.replace("\\", "/")
    return any(norm.startswith(prefix) for prefix in PRODUCTION_LANE_PREFIXES)


def is_template_lane(rel_posix: str) -> bool:
    norm = rel_posix.replace("\\", "/")
    return any(norm.startswith(prefix) for prefix in TEMPLATE_LANE_PREFIXES)


def iter_graphs(
    root: Path,
    *,
    production_only: bool = False,
    templates_only: bool = False,
    include_museum: bool = False,
) -> list[Path]:
    if not root.is_dir():
        return []
    out: list[Path] = []
    for path in sorted(root.rglob("*.json")):
        if not path.is_file() or path.name.startswith("."):
            continue
        rel = normalize_rel_path(root, path)
        if not include_museum and is_museum_rel(rel):
            continue
        if templates_only and not is_template_lane(rel):
            continue
        if production_only and not is_production_lane(rel):
            continue
        out.append(path)
    return out


def main() -> int:
    # Prompts and filenames carry arrows and em dashes; a cp1252 console would kill the run.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", action="append", metavar="DIR",
                        help="workflow root under ComfyUI-Art/user/default (repeatable)")
    parser.add_argument("--offline", action="store_true", help="reuse cached /object_info")
    parser.add_argument("--only-broken", action="store_true", help="list only graphs that will not load")
    parser.add_argument("--production", action="store_true",
                        help="audit production lanes only (StudioShoot, Chromatic_Studio, MOSS, Cleanup, Bench/Sliders)")
    parser.add_argument("--templates", action="store_true",
                        help="audit plug-in loop templates only (Studio/Templates/)")
    parser.add_argument("--include-museum", action="store_true",
                        help="include in-tree _archive/ and retired-catalogs graphs (default: skip)")
    parser.add_argument("--json", metavar="PATH", help="write the full result set")
    parser.add_argument("--md", metavar="PATH", help="write a Markdown report")
    parser.add_argument("--fix", action="store_true",
                        help="rewrite drifted weight paths in place (unambiguous moves only)")
    parser.add_argument("--backup-dir", metavar="DIR",
                        help="where --fix copies the originals (default: scripts/artifacts/fix_backup)")
    parser.add_argument("--retarget", action="append", metavar="OLD_NAME=NEW_PATH",
                        help="repoint any diffusion-model loader holding OLD_NAME at NEW_PATH "
                             "(repeatable; converts UnetLoaderGGUF to UNETLoader for .safetensors)")
    args = parser.parse_args()

    rules = parse_retarget_rules(args.retarget)

    roots = args.root or list(DEFAULT_ROOTS)
    object_info, provenance = fetch_object_info(args.offline)
    disk = build_disk_index(MODELS_ROOT)
    backup_root = Path(args.backup_dir) if args.backup_dir else REPO_ROOT / "scripts" / "artifacts" / "fix_backup"
    if not backup_root.is_absolute():
        backup_root = REPO_ROOT / backup_root
    print(f"runtime: {len(object_info)} node classes from {provenance}")
    print(f"weights: {sum(len(v) for v in disk.values())} files indexed under {MODELS_ROOT}\n")

    results: list[dict] = []
    for name in roots:
        root = WORKFLOW_ROOT / name
        graphs = iter_graphs(
            root,
            production_only=args.production,
            templates_only=args.templates,
            include_museum=args.include_museum,
        )
        if not graphs:
            print(f"  !!  no graphs under {root}")
            continue
        for graph_path in graphs:
            if rules:
                retargeted = apply_retarget(graph_path, rules, backup_root, root)
                for old, new in retargeted:
                    print(f"  retarget  {name}/{graph_path.relative_to(root)}\n"
                          f"         {old}\n"
                          f"      -> {new}")
            if args.fix:
                try:
                    graph = json.loads(graph_path.read_text(encoding="utf-8-sig"))
                except (json.JSONDecodeError, UnicodeDecodeError, OSError):
                    graph = None
                if isinstance(graph, dict):
                    fixes = drifted_values(graph, object_info, disk)
                    if fixes:
                        applied = apply_fixes(graph_path, fixes, backup_root, root)
                        for old, new in applied:
                            print(f"  fix  {name}/{graph_path.relative_to(root)}\n"
                                  f"         {old}\n"
                                  f"      -> {new}")
            result = audit_graph(graph_path, object_info, disk, input_root=INPUT_ROOT)
            result["root"] = name
            result["rel"] = str(graph_path.relative_to(root))
            results.append(result)

    by_verdict: dict[str, int] = defaultdict(int)
    by_root: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for result in results:
        by_verdict[result["verdict"]] += 1
        by_root[result["root"]][result["verdict"]] += 1

    print("verdicts:")
    for root, counts in sorted(by_root.items()):
        print(f"  {root:<16} {sum(counts.values()):>4} graphs    "
              f"OK {counts['OK']:>4}    STALE {counts['STALE']:>3}    "
              f"BROKEN {counts['BROKEN']:>3}    MISSING_INPUT {counts['MISSING_INPUT']:>3}    "
              f"WARN {counts['WARN']:>3}    SKIP {counts['SKIP']:>2}")
    print("\n  STALE = the weight is on disk but the graph holds the pre-reorg path (repairable)")
    print("  BROKEN = a node class or a weight file does not exist at all (needs a download)")
    print("  MISSING_INPUT = a LoadImage-style sample file is not in the live input listing")
    skipped = [r for r in results if r["verdict"] == "SKIP"]
    if skipped:
        print("  SKIP = JSON that is not an openable UI graph:")
        for result in skipped:
            print(f"        {result['root']}/{result['rel']}")

    if not args.only_broken:
        tally: dict[str, int] = defaultdict(int)
        for result in results:
            for message in result["errors"] + result.get("missing_input", []) + result["stale"] + result["warnings"]:
                tally[re.sub(r"#\d+", "#N", message)] += 1
        if tally:
            print("\nmost common findings:")
            for message, count in sorted(tally.items(), key=lambda kv: -kv[1])[:12]:
                print(f"  {count:>3}x  {message}")

    order = {"BROKEN": 0, "MISSING_INPUT": 1, "STALE": 2, "WARN": 3}
    flagged = [r for r in results if r["verdict"] in order]
    if flagged:
        print(f"\n{len(flagged)} graph(s) need attention (broken first):")
        for result in sorted(flagged, key=lambda r: (order[r["verdict"]], r["root"], r["rel"])):
            print(f"\n  [{result['verdict']}] {result['root']}/{result['rel']}")
            for message in result["errors"][:8]:
                print(f"        XX  {message}")
            for message in result.get("missing_input", [])[:8]:
                print(f"        MI  {message}")
            for message in result["stale"][:8]:
                print(f"        ~~  {message}")
            for message in result["warnings"][:8]:
                print(f"        !!  {message}")
            hidden = (
                len(result["errors"])
                + len(result.get("missing_input", []))
                + len(result["stale"])
                + len(result["warnings"])
            ) - 32
            if hidden > 0:
                print(f"        ..  {hidden} more (use --json for the full list)")

    if args.json:
        out = Path(args.json)
        out = out if out.is_absolute() else REPO_ROOT / out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(
            {"provenance": provenance, "verdicts": dict(by_verdict),
             "graphs": [{**r, "path": str(r["path"])} for r in results]}, indent=2), encoding="utf-8")
        print(f"\nwrote {out}")

    if args.md:
        out = Path(args.md)
        out = out if out.is_absolute() else REPO_ROOT / out
        out.parent.mkdir(parents=True, exist_ok=True)
        lines = ["# Workflow audit", "",
                 f"Runtime: {len(object_info)} node classes from `{provenance}`. "
                 f"Weights indexed: {sum(len(v) for v in disk.values())} under `{MODELS_ROOT}`.", "",
                 "`STALE` = the weight is on disk under a different shelf, so the graph holds a "
                 "pre-reorg path and is repairable. `BROKEN` = the class or the file is absent. "
                 "`MISSING_INPUT` = a LoadImage-style sample file is not in the live input listing.", "",
                 "| Root | Graphs | OK | STALE | BROKEN | MISSING_INPUT | WARN | SKIP |",
                 "|---|---|---|---|---|---|---|---|"]
        for root, counts in sorted(by_root.items()):
            lines.append(f"| `{root}` | {sum(counts.values())} | {counts['OK']} | "
                         f"{counts['STALE']} | {counts['BROKEN']} | {counts['MISSING_INPUT']} | "
                         f"{counts['WARN']} | {counts['SKIP']} |")
        lines += ["", "## Graphs needing attention", ""]
        for result in sorted((r for r in results if r["verdict"] in order),
                             key=lambda r: (order[r["verdict"]], r["root"], r["rel"])):
            lines += [f"### `{result['root']}/{result['rel']}` — {result['verdict']}", ""]
            lines += [f"- **broken** {message}" for message in result["errors"]]
            lines += [f"- **missing input** {message}" for message in result.get("missing_input", [])]
            lines += [f"- _moved_ {message}" for message in result["stale"]]
            lines += [f"- warn {message}" for message in result["warnings"]]
            lines.append("")
        out.write_text("\n".join(lines), encoding="utf-8")
        print(f"wrote {out}")

    print()
    print(f"{by_verdict['BROKEN']} broken, {by_verdict['MISSING_INPUT']} missing-input, "
          f"{by_verdict['STALE']} stale-path, "
          f"{by_verdict['WARN']} warn, {by_verdict['OK']} ok, "
          f"{by_verdict['SKIP']} skipped across {len(results)} files")
    return 1 if by_verdict["BROKEN"] or by_verdict["MISSING_INPUT"] else 0


if __name__ == "__main__":
    sys.exit(main())
