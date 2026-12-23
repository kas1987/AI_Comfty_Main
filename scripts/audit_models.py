#!/usr/bin/env python3
"""Audit Models/ weights against ComfyUI-Art/extra_model_paths.yaml.

Read-only by default: prints a concise summary and never writes a report unless
``--write`` or ``--out`` is passed. ``--json`` prints the full report to stdout.

Scan rules
----------
* Resolve the hub from ``Path(__file__).resolve().parents[1]``, never from CWD.
* Count ``.safetensors``, ``.gguf``, ``.ckpt``, ``.pth``, ``.pt``, ``.bin``, and
  ``.onnx`` files under ``Models/``.
* Skip ``.git``, ``__pycache__``, and any directory whose name starts with ``.``.
* Keep ``Models/_archive`` out of the active totals. Retired weights are reported
  separately so they are not mixed with live shelves. Staging folders such as
  ``_downloads`` and ``_incoming`` stay in the active scan.

Config rules
------------
Parse every library section in ``ComfyUI-Art/extra_model_paths.yaml``, including
``base_path`` and multiline entries such as ``text_encoders`` and
``diffusion_models``. A missing config file, malformed YAML, or a declared
directory that is not on disk is a finding. Default exit is 0 so a casual run
stays informational. ``--strict`` exits 1 on those findings.

Usage:
    python scripts/audit_models.py
    python scripts/audit_models.py --strict
    python scripts/audit_models.py --json
    python scripts/audit_models.py --write
    python scripts/audit_models.py --out path/to/MODEL_AUDIT.json
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:  # pragma: no cover - hub Pythons ship PyYAML
    yaml = None  # type: ignore[assignment]

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG_REL = Path("ComfyUI-Art") / "extra_model_paths.yaml"
DEFAULT_WRITE_REL = Path("scripts") / "artifacts" / "MODEL_AUDIT.json"
WEIGHT_SUFFIXES = frozenset(
    {".safetensors", ".gguf", ".ckpt", ".pth", ".pt", ".bin", ".onnx"}
)
SKIP_DIR_NAMES = frozenset({".git", "__pycache__"})
ARCHIVE_DIR_NAME = "_archive"
META_KEYS = frozenset({"base_path", "is_default"})
SUMMARY_MODELS_PER_SHELF = 5


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def should_skip_dirname(name: str) -> bool:
    return name in SKIP_DIR_NAMES or name.startswith(".")


def is_weight_file(path: Path) -> bool:
    return path.is_file() and path.suffix.lower() in WEIGHT_SUFFIXES


def iter_weight_files(root: Path, *, skip_archive: bool) -> list[Path]:
    """Return weight files under ``root``, pruning skipped directories."""
    found: list[Path] = []
    if not root.is_dir():
        return found
    for dirpath, dirnames, filenames in os.walk(root):
        kept: list[str] = []
        for name in dirnames:
            if should_skip_dirname(name):
                continue
            if skip_archive and name == ARCHIVE_DIR_NAME:
                continue
            kept.append(name)
        dirnames[:] = kept
        current = Path(dirpath)
        for filename in filenames:
            candidate = current / filename
            if candidate.suffix.lower() in WEIGHT_SUFFIXES and candidate.is_file():
                found.append(candidate)
    found.sort()
    return found


def _shelf_name(models_dir: Path, weight: Path) -> str:
    relative = weight.relative_to(models_dir)
    return relative.parts[0] if relative.parts else "."


def _summarize_weights(models_dir: Path, weights: list[Path]) -> dict[str, Any]:
    shelves: dict[str, dict[str, Any]] = {}
    total_bytes = 0
    for weight in weights:
        size = weight.stat().st_size
        total_bytes += size
        shelf = _shelf_name(models_dir, weight)
        bucket = shelves.setdefault(
            shelf,
            {"count": 0, "total_size_bytes": 0, "models": []},
        )
        bucket["count"] += 1
        bucket["total_size_bytes"] += size
        if len(bucket["models"]) < SUMMARY_MODELS_PER_SHELF:
            bucket["models"].append(
                {
                    "name": weight.name,
                    "size_mb": round(size / (1024 * 1024), 2),
                    "path": str(weight.relative_to(models_dir)).replace("\\", "/"),
                }
            )
    for bucket in shelves.values():
        bucket["total_size_gb"] = round(bucket["total_size_bytes"] / (1024**3), 2)
    return {
        "count": len(weights),
        "total_size_bytes": total_bytes,
        "total_size_gb": round(total_bytes / (1024**3), 2),
        "shelves": dict(sorted(shelves.items())),
    }


def scan_models(models_dir: Path) -> dict[str, Any]:
    """Scan live shelves and report ``_archive`` separately."""
    active = _summarize_weights(
        models_dir, iter_weight_files(models_dir, skip_archive=True)
    )
    archive_root = models_dir / ARCHIVE_DIR_NAME
    archive_weights = (
        iter_weight_files(archive_root, skip_archive=False)
        if archive_root.is_dir()
        else []
    )
    archive_bytes = sum(path.stat().st_size for path in archive_weights)
    return {
        "models_dir": str(models_dir),
        "models_dir_exists": models_dir.is_dir(),
        "active": active,
        "archive": {
            "path": str(archive_root),
            "exists": archive_root.is_dir(),
            "count": len(archive_weights),
            "total_size_bytes": archive_bytes,
            "total_size_gb": round(archive_bytes / (1024**3), 2),
            "note": (
                "Retired weights under Models/_archive are excluded from active totals."
            ),
        },
    }


def _path_values(value: Any) -> list[str]:
    if value is None or isinstance(value, (bool, int, float)):
        return []
    if isinstance(value, str):
        return [line.strip() for line in value.splitlines() if line.strip()]
    if isinstance(value, (list, tuple)):
        paths: list[str] = []
        for item in value:
            paths.extend(_path_values(item))
        return paths
    return []


def _resolve_base_path(raw: str, repo_root: Path) -> Path:
    base = Path(raw)
    if not base.is_absolute():
        base = repo_root / base
    return base


def load_config(config_path: Path) -> tuple[dict[str, Any] | None, list[str]]:
    errors: list[str] = []
    if yaml is None:
        errors.append("PyYAML is required to parse extra_model_paths.yaml")
        return None, errors
    if not config_path.is_file():
        errors.append(f"missing config file: {config_path}")
        return None, errors
    try:
        loaded = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        errors.append(f"malformed YAML: {exc}")
        return None, errors
    except OSError as exc:
        errors.append(f"unreadable config file: {exc}")
        return None, errors
    if not isinstance(loaded, dict) or not loaded:
        errors.append("malformed YAML: expected a mapping of library sections")
        return None, errors
    return loaded, errors


def declared_model_dirs(
    config: dict[str, Any], repo_root: Path
) -> tuple[list[dict[str, Any]], list[str]]:
    """Expand every library section into resolved directory declarations."""
    declared: list[dict[str, Any]] = []
    errors: list[str] = []
    for section_name, section in config.items():
        if not isinstance(section, dict):
            errors.append(
                f"malformed YAML: section {section_name!r} is not a mapping"
            )
            continue
        raw_base = section.get("base_path")
        if not isinstance(raw_base, str) or not raw_base.strip():
            errors.append(
                f"malformed YAML: section {section_name!r} is missing base_path"
            )
            continue
        base_path = _resolve_base_path(raw_base.strip(), repo_root)
        declared.append(
            {
                "section": str(section_name),
                "key": "base_path",
                "declared": raw_base.strip(),
                "path": base_path,
            }
        )
        for key, value in section.items():
            if key in META_KEYS:
                continue
            relatives = _path_values(value)
            if not relatives:
                errors.append(
                    f"malformed YAML: section {section_name!r} key {key!r} "
                    "has no directory path"
                )
                continue
            for relative in relatives:
                declared.append(
                    {
                        "section": str(section_name),
                        "key": str(key),
                        "declared": relative,
                        "path": (base_path / relative),
                    }
                )
    return declared, errors


def check_declared_dirs(
    declared: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    present: list[dict[str, Any]] = []
    missing: list[dict[str, Any]] = []
    for row in declared:
        path: Path = row["path"]
        record = {
            "section": row["section"],
            "key": row["key"],
            "declared": row["declared"],
            "path": str(path),
            "exists": path.is_dir(),
        }
        if record["exists"]:
            present.append(record)
        else:
            missing.append(record)
    return present, missing


def build_report(
    repo_root: Path,
    config_path: Path,
) -> dict[str, Any]:
    models_dir = repo_root / "Models"
    scan = scan_models(models_dir)
    config, config_errors = load_config(config_path)
    parse_errors: list[str] = []
    declared: list[dict[str, Any]] = []
    if config is not None:
        declared, parse_errors = declared_model_dirs(config, repo_root)
    present, missing = check_declared_dirs(declared)
    findings = list(config_errors) + list(parse_errors)
    for row in missing:
        findings.append(
            f"missing configured directory: {row['section']}.{row['key']} -> {row['path']}"
        )
    if not scan["models_dir_exists"]:
        findings.append(f"missing Models directory: {models_dir}")
    return {
        "audit_date": utc_now_iso(),
        "repo_root": str(repo_root),
        "config_path": str(config_path),
        "read_only": True,
        "summary": {
            "total_models": scan["active"]["count"],
            "total_size_gb": scan["active"]["total_size_gb"],
            "shelves": len(scan["active"]["shelves"]),
            "archive_models": scan["archive"]["count"],
            "archive_size_gb": scan["archive"]["total_size_gb"],
            "configured_dirs": len(declared),
            "missing_configured_dirs": len(missing),
            "config_ok": not findings,
        },
        "scan": scan,
        "config": {
            "present": present,
            "missing": missing,
            "errors": list(config_errors) + list(parse_errors),
        },
        "findings": findings,
    }


def format_summary(report: dict[str, Any]) -> str:
    summary = report["summary"]
    scan = report["scan"]
    lines = [
        f"Audited {summary['total_models']} active models "
        f"across {summary['shelves']} shelves "
        f"({summary['total_size_gb']} GB)",
        (
            f"Archive (_archive, excluded from active totals): "
            f"{summary['archive_models']} models "
            f"({summary['archive_size_gb']} GB)"
        ),
        "",
        "Active shelves:",
    ]
    shelves = scan["active"]["shelves"]
    if shelves:
        for name, info in shelves.items():
            lines.append(
                f"  {name}: {info['count']} models ({info['total_size_gb']} GB)"
            )
    else:
        lines.append("  (none)")
    lines.append("")
    errors = report["config"]["errors"]
    missing = report["config"]["missing"]
    if errors:
        lines.append("Config errors:")
        for error in errors:
            lines.append(f"  {error}")
    if missing:
        lines.append(f"Config mismatches: {len(missing)}")
        for row in missing:
            lines.append(
                f"  {row['section']}.{row['key']}: {row['path']}"
            )
    if not errors and not missing and scan["models_dir_exists"]:
        lines.append("All config paths verified")
    elif not errors and not missing:
        lines.append("Config paths verified, but Models/ is missing")
    lines.append(f"Audit date: {report['audit_date']}")
    return "\n".join(lines)


def default_config_path(repo_root: Path) -> Path:
    return repo_root / DEFAULT_CONFIG_REL


def default_write_path(repo_root: Path) -> Path:
    return repo_root / DEFAULT_WRITE_REL


def write_report(report: dict[str, Any], destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    payload = dict(report)
    payload["read_only"] = False
    destination.write_text(
        json.dumps(payload, indent=2) + "\n",
        encoding="utf-8",
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--strict",
        action="store_true",
        help="exit 1 if the config is missing/malformed or a declared directory is missing",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="print the full report as JSON on stdout",
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help=f"write the report to {DEFAULT_WRITE_REL.as_posix()} under the repo root",
    )
    parser.add_argument(
        "--out",
        metavar="PATH",
        help="write the report to PATH (implies a write)",
    )
    parser.add_argument(
        "--repo-root",
        default=str(REPO_ROOT),
        help="hub root that contains Models/ (default: this checkout)",
    )
    parser.add_argument(
        "--config",
        default=None,
        help="extra_model_paths.yaml path (default: <repo-root>/ComfyUI-Art/extra_model_paths.yaml)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    repo_root = Path(args.repo_root).resolve()
    config_path = (
        Path(args.config).resolve()
        if args.config
        else default_config_path(repo_root)
    )
    report = build_report(repo_root, config_path)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(format_summary(report))
    destination: Path | None = None
    if args.out:
        destination = Path(args.out)
        if not destination.is_absolute():
            destination = Path.cwd() / destination
    elif args.write:
        destination = default_write_path(repo_root)
    if destination is not None:
        write_report(report, destination)
        if not args.json:
            print(f"Wrote {destination}")
    if args.strict and report["findings"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
