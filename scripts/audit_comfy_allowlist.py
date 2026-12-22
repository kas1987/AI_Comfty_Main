#!/usr/bin/env python3
"""Read-only ComfyUI custom-node allowlist drift report.

Compares immediate children of ``ComfyUI-Art/custom_nodes`` with the Art,
Audio, and Studio allowlists in ``scripts/comfyui/profiles.py``. Nothing is
moved, renamed, or deleted.

Classification of each installed pack:

* ``art`` / ``audio`` / ``studio`` — on exactly one profile allowlist
* ``multi_profile`` — on more than one profile allowlist
* ``withheld_known`` — listed in a profile ``withheld_packs`` tuple
* ``unassigned`` — installed, not allowlisted, and not withheld

The explicit known list is the union of every profile allowlist plus every
withheld pack. Default exit is 0. ``--strict`` exits 1 only when an
unknown/unassigned pack appears beyond that known list.

Usage:
    python scripts/audit_comfy_allowlist.py
    python scripts/audit_comfy_allowlist.py --json
    python scripts/audit_comfy_allowlist.py --write scripts/artifacts/allowlist_drift.json
    python scripts/audit_comfy_allowlist.py --check-live
    python scripts/audit_comfy_allowlist.py --strict
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from comfyui.profiles import ART, AUDIO, PROFILES, STUDIO  # noqa: E402

PROFILES_PATH = REPO_ROOT / "scripts" / "comfyui" / "profiles.py"
DEFAULT_CUSTOM_NODES = REPO_ROOT / "ComfyUI-Art" / "custom_nodes"
LIVE_OBJECT_INFO = f"{ART.url}/object_info"
CLASSIFICATIONS = (
    "art",
    "audio",
    "studio",
    "multi_profile",
    "withheld_known",
    "unassigned",
)
IGNORE_NAMES = frozenset({"__pycache__", ".git"})


def is_ignored_name(name: str) -> bool:
    """Skip caches, VCS metadata, and ComfyUI disabled/dot prefixes."""
    if name in IGNORE_NAMES:
        return True
    if name.startswith("."):
        return True
    if name.endswith(".disabled") or name.startswith("disabled"):
        return True
    return False


def known_pack_names(profiles: Iterable[Any] | None = None) -> frozenset[str]:
    """Explicit known list: every allowlisted name plus every withheld pack."""
    selected = tuple(profiles) if profiles is not None else (ART, AUDIO, STUDIO)
    names: set[str] = set()
    for profile in selected:
        names.update(profile.whitelist)
        names.update(profile.withheld_packs)
    return frozenset(names)


def withheld_pack_names(profiles: Iterable[Any] | None = None) -> frozenset[str]:
    selected = tuple(profiles) if profiles is not None else (ART, AUDIO, STUDIO)
    names: set[str] = set()
    for profile in selected:
        names.update(profile.withheld_packs)
    return frozenset(names)


def profiles_for_pack(name: str, profiles: Iterable[Any] | None = None) -> tuple[str, ...]:
    selected = tuple(profiles) if profiles is not None else (ART, AUDIO, STUDIO)
    return tuple(profile.name for profile in selected if name in profile.whitelist)


def classify_pack(name: str, profiles: Iterable[Any] | None = None) -> str:
    matched = profiles_for_pack(name, profiles)
    if len(matched) > 1:
        return "multi_profile"
    if len(matched) == 1:
        return matched[0]
    if name in withheld_pack_names(profiles):
        return "withheld_known"
    return "unassigned"


def list_custom_node_entries(custom_nodes: Path) -> dict[str, list[str]]:
    """Return immediate directories, files, and ignored names under custom_nodes."""
    directories: list[str] = []
    files: list[str] = []
    ignored: list[str] = []
    if not custom_nodes.is_dir():
        return {"directories": directories, "files": files, "ignored": ignored}
    for entry in sorted(custom_nodes.iterdir(), key=lambda path: path.name.lower()):
        if is_ignored_name(entry.name):
            ignored.append(entry.name)
            continue
        if entry.is_dir():
            directories.append(entry.name)
        elif entry.is_file():
            files.append(entry.name)
        else:
            ignored.append(entry.name)
    return {"directories": directories, "files": files, "ignored": ignored}


def _pack_record(name: str, kind: str, profiles: Iterable[Any] | None = None) -> dict[str, Any]:
    matched = profiles_for_pack(name, profiles)
    classification = classify_pack(name, profiles)
    return {
        "name": name,
        "kind": kind,
        "classification": classification,
        "profiles": list(matched),
        "known": name in known_pack_names(profiles),
    }


def missing_allowlisted(
    custom_nodes: Path, profiles: Iterable[Any] | None = None
) -> list[dict[str, str]]:
    selected = tuple(profiles) if profiles is not None else (ART, AUDIO, STUDIO)
    missing: list[dict[str, str]] = []
    for profile in selected:
        for pack in profile.whitelist:
            path = custom_nodes / pack
            present = path.is_file() if pack.endswith(".py") else path.is_dir()
            if not present:
                missing.append({"profile": profile.name, "pack": pack})
    return missing


def probe_live_object_info(
    url: str = LIVE_OBJECT_INFO, timeout: float = 3.0
) -> dict[str, Any]:
    """Probe Art /object_info. Unreachable servers are reported, never raised."""
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (
        urllib.error.URLError,
        TimeoutError,
        OSError,
        json.JSONDecodeError,
        ValueError,
    ) as exc:
        reason = getattr(exc, "reason", exc)
        return {
            "reachable": False,
            "url": url,
            "error": str(reason),
            "loaded_modules": [],
        }
    if not isinstance(payload, dict):
        return {
            "reachable": True,
            "url": url,
            "error": "/object_info did not return a JSON object",
            "loaded_modules": [],
        }
    modules = sorted(
        {
            node.get("python_module")
            for node in payload.values()
            if isinstance(node, dict) and isinstance(node.get("python_module"), str)
        }
    )
    loaded_packs = sorted(
        {
            module.split(".", 1)[1]
            for module in modules
            if module.startswith("custom_nodes.") and "." in module
        }
    )
    return {
        "reachable": True,
        "url": url,
        "error": None,
        "node_count": len(payload),
        "loaded_modules": modules,
        "loaded_packs": loaded_packs,
    }


def audit_allowlist(
    custom_nodes: Path | None = None,
    *,
    profiles: Iterable[Any] | None = None,
    check_live: bool = False,
    live_url: str = LIVE_OBJECT_INFO,
    live_timeout: float = 3.0,
) -> dict[str, Any]:
    root = custom_nodes or DEFAULT_CUSTOM_NODES
    selected = tuple(profiles) if profiles is not None else tuple(PROFILES[name] for name in ("art", "audio", "studio"))
    listing = list_custom_node_entries(root)
    packs = [_pack_record(name, "dir", selected) for name in listing["directories"]]
    whitelist_files = [
        _pack_record(name, "file", selected)
        for name in listing["files"]
        if name in known_pack_names(selected)
    ]
    extra_files = [name for name in listing["files"] if name not in known_pack_names(selected)]
    counts = Counter(pack["classification"] for pack in packs)
    count_map = {name: int(counts.get(name, 0)) for name in CLASSIFICATIONS}
    unassigned = [pack["name"] for pack in packs if pack["classification"] == "unassigned"]
    known = sorted(known_pack_names(selected))
    report: dict[str, Any] = {
        "custom_nodes": str(root),
        "profiles_source": str(PROFILES_PATH),
        "known_list": known,
        "ignored": listing["ignored"],
        "extra_files": extra_files,
        "whitelist_files": whitelist_files,
        "packs": packs,
        "counts": count_map,
        "unassigned": unassigned,
        "missing_allowlisted": missing_allowlisted(root, selected),
        "live": None,
        "ok": not unassigned,
    }
    if check_live:
        report["live"] = probe_live_object_info(live_url, timeout=live_timeout)
    return report


def format_text(report: dict[str, Any]) -> str:
    counts = report["counts"]
    lines = [
        f"ComfyUI allowlist drift: {report['custom_nodes']}",
        f"Profiles: {report['profiles_source']}",
        (
            "Counts: "
            f"art={counts['art']} audio={counts['audio']} studio={counts['studio']} "
            f"multi_profile={counts['multi_profile']} withheld_known={counts['withheld_known']} "
            f"unassigned={counts['unassigned']}"
        ),
    ]
    if report["ignored"]:
        lines.append("Ignored: " + ", ".join(report["ignored"]))
    if report["whitelist_files"]:
        files = ", ".join(
            f"{item['name']} ({item['classification']})" for item in report["whitelist_files"]
        )
        lines.append("Allowlisted files: " + files)
    if report["extra_files"]:
        lines.append("Other files: " + ", ".join(report["extra_files"]))
    for pack in report["packs"]:
        profile_note = ",".join(pack["profiles"]) if pack["profiles"] else "-"
        lines.append(f"  [{pack['classification']}] {pack['name']} profiles={profile_note}")
    if report["unassigned"]:
        lines.append("Unassigned: " + ", ".join(report["unassigned"]))
    else:
        lines.append("Unassigned: none")
    if report["missing_allowlisted"]:
        missing = ", ".join(
            f"{item['profile']}:{item['pack']}" for item in report["missing_allowlisted"]
        )
        lines.append("Missing allowlisted: " + missing)
    else:
        lines.append("Missing allowlisted: none")
    live = report.get("live")
    if live is None:
        lines.append("Live probe: skipped")
    elif live.get("reachable"):
        loaded = live.get("loaded_packs") or []
        lines.append(
            f"Live probe: reachable nodes={live.get('node_count', 0)} packs={len(loaded)}"
        )
    else:
        lines.append(f"Live probe: unreachable ({live.get('error')})")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--custom-nodes",
        default=str(DEFAULT_CUSTOM_NODES),
        help="custom_nodes directory to scan",
    )
    parser.add_argument("--json", action="store_true", help="print machine-readable JSON")
    parser.add_argument("--write", metavar="PATH", help="write the JSON report to PATH")
    parser.add_argument(
        "--check-live",
        action="store_true",
        help="probe Art /object_info if the server is up; never fails if unreachable",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="exit 1 if an unknown/unassigned pack appears beyond the explicit known list",
    )
    parser.add_argument("--live-url", default=LIVE_OBJECT_INFO, help=argparse.SUPPRESS)
    parser.add_argument("--live-timeout", type=float, default=3.0, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    report = audit_allowlist(
        Path(args.custom_nodes),
        check_live=args.check_live,
        live_url=args.live_url,
        live_timeout=args.live_timeout,
    )
    payload = json.dumps(report, indent=2)
    if args.write:
        write_path = Path(args.write)
        write_path.parent.mkdir(parents=True, exist_ok=True)
        write_path.write_text(payload + "\n", encoding="utf-8")
    if args.json:
        print(payload)
    else:
        print(format_text(report))
        if args.write:
            print(f"Wrote {args.write}")
    if args.strict and report["unassigned"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
