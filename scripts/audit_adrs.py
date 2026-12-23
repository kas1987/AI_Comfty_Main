#!/usr/bin/env python3
"""Audit the hub ADRs for status hygiene, catalog parity, and artifact existence.

Pure stdlib, read-only. Mirrors the sibling audit in
``D:\\.101_Persona_Metadata_Atlas\\scripts\\audit_adrs.py`` so a reader of one
repository can read the other's table. Checks six invariants across
``docs/adr/[0-9][0-9][0-9][0-9]-*.md``:

1. ``missing_status``: explicit Status header present before the first ``##``.
2. ``missing_readme_row``: the filename is listed in ``docs/adr/README.md``.
3. ``missing_artifact``: a backticked ``scripts/`` or ``docs/`` path exists (including ``.sql``).
4. ``asymmetric_supersedes``: a Supersedes target exists and is Superseded.
5. ``proposed_unsettled``: flag records still in Proposed status (warning).
6. ``readme_status_drift``: README table row status matches the ADR ``Status:`` header.

Usage:
    python scripts/audit_adrs.py
    python scripts/audit_adrs.py --strict
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ADR_DIR = REPO_ROOT / "docs" / "adr"

HEADER_RE = re.compile(
    r"^\s*(?:[-*]\s*)?(?:\*\*)?([A-Za-z][A-Za-z _-]{1,24}?)(?:\*\*)?\s*:\s*(?:\*\*)?\s*(.+?)\s*$"
)
ARTIFACT_RE = re.compile(
    r"`((?:scripts|docs)/[A-Za-z0-9_./-]+\.(?:py|json|md|ps1|yml|sql))`"
)
ADR_NUM_RE = re.compile(r"\b(?:ADR[ -]?)?(\d{4})\b")
TABLE_SEP_RE = re.compile(r"^:?-{1,}:?$")
README_ADR_FILE_RE = re.compile(r"(\d{4}-[A-Za-z0-9._-]+\.md)")


def _extract_headers(lines: list[str]) -> dict[str, str]:
    headers: dict[str, str] = {}
    for line in lines[:30]:
        if line.startswith("## "):
            break
        m = HEADER_RE.match(line)
        if not m:
            continue
        key = m.group(1).strip().lower().replace("-", "_").replace(" ", "_")
        val = m.group(2).strip().rstrip("*").strip()
        if key not in headers and val:
            headers[key] = val
    return headers


def _extract_artifacts(text: str) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()
    for m in ARTIFACT_RE.finditer(text):
        rel = m.group(1).replace("\\", "/")
        if any(tok in rel for tok in ("<", ">", "*", "NNNN", "...")):
            continue
        if rel not in seen:
            seen.add(rel)
            found.append(rel)
    return sorted(found)


def _normalize_status(raw: str | None) -> str | None:
    if not raw:
        return None
    cleaned = raw.strip().lstrip("(*_`")
    first = re.split(r"[\s,;—–(:)]", cleaned, maxsplit=1)[0].strip("*_`()").lower()
    return first or None


def _extract_readme_rows(readme_text: str) -> tuple[dict[str, str], list[str]]:
    """Map ADR filename -> status cell text using ONLY the first column of table rows."""
    rows: dict[str, str] = {}
    duplicates: list[str] = []
    lines = readme_text.splitlines()
    status_col: int | None = None
    in_table = False

    for i, line in enumerate(lines):
        stripped = line.strip()
        if not stripped.startswith("|"):
            status_col = None
            in_table = False
            continue

        cells = [c.strip() for c in stripped.strip("|").split("|")]
        if all(TABLE_SEP_RE.fullmatch(c) or not c for c in cells):
            continue

        if not in_table and i + 1 < len(lines):
            next_stripped = lines[i + 1].strip()
            if next_stripped.startswith("|"):
                next_cells = [c.strip() for c in next_stripped.strip("|").split("|")]
                if next_cells and all(
                    TABLE_SEP_RE.fullmatch(c) or not c for c in next_cells
                ):
                    in_table = True
                    status_col = next(
                        (idx for idx, cell in enumerate(cells) if "status" in cell.lower()),
                        None,
                    )
                    continue

        in_table = True
        if len(cells) < 2:
            continue

        col_idx = (
            status_col
            if status_col is not None and status_col < len(cells)
            else len(cells) - 1
        )
        status_cell = cells[col_idx]
        # Match ONLY the first (ADR link/file) column so cross-references in summary
        # cells cannot hijack another ADR's status row.
        for match in README_ADR_FILE_RE.finditer(cells[0]):
            fname = match.group(1)
            if fname in rows:
                duplicates.append(fname)
            else:
                rows[fname] = status_cell

    return rows, sorted(set(duplicates))


def parse_adr(path: Path, repo_root: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    title = next(
        (ln.lstrip("#").strip() for ln in lines if ln.startswith("# ")), path.name
    )
    headers = _extract_headers(lines)
    num_match = re.match(r"^(\d{4})-", path.name)
    number = num_match.group(1) if num_match else ""

    supersedes_raw = headers.get("supersedes", "")
    superseded_refs: list[str] = []
    if supersedes_raw and not supersedes_raw.lower().startswith("none"):
        superseded_refs = sorted(set(ADR_NUM_RE.findall(supersedes_raw)))

    artifacts = _extract_artifacts(text)
    missing = [a for a in artifacts if not (repo_root / a).exists()]

    return {
        "number": number,
        "file": path.name,
        "title": title,
        "status": _normalize_status(headers.get("status")),
        "implementation": headers.get("implementation"),
        "verified_by": headers.get("verified_by"),
        "date": headers.get("date"),
        "supersedes": superseded_refs,
        "artifacts": artifacts,
        "missing_artifacts": missing,
    }


def audit_adrs(adr_dir: Path, repo_root: Path) -> dict[str, Any]:
    readme = adr_dir / "README.md"
    readme_text = (
        readme.read_text(encoding="utf-8", errors="replace") if readme.is_file() else ""
    )
    readme_rows, duplicate_readme_rows = _extract_readme_rows(readme_text)
    paths = sorted(p for p in adr_dir.glob("[0-9][0-9][0-9][0-9]-*.md") if p.is_file())
    adrs = [parse_adr(p, repo_root) for p in paths]
    by_number = {a["number"]: a for a in adrs}

    findings: list[dict[str, str]] = []
    for dup in duplicate_readme_rows:
        findings.append({
            "severity": "error",
            "adr": dup,
            "code": "duplicate_readme_row",
            "message": "file appears in multiple table rows in docs/adr/README.md",
        })
    for a in adrs:
        a["in_readme"] = a["file"] in readme_rows
        if not a["status"]:
            findings.append({"severity": "error", "adr": a["file"], "code": "missing_status",
                             "message": "no explicit Status header before the first ## section"})
        if not a["in_readme"]:
            findings.append({"severity": "error", "adr": a["file"], "code": "missing_readme_row",
                             "message": "file is not listed in docs/adr/README.md"})
        elif a["status"] and a["file"] in readme_rows:
            row_status_cell = readme_rows[a["file"]]
            row_status = _normalize_status(row_status_cell)
            if row_status != a["status"]:
                findings.append({
                    "severity": "error",
                    "adr": a["file"],
                    "code": "readme_status_drift",
                    "message": (
                        f"Status header is {a['status']!r}, but README row status cell "
                        f"is {row_status!r} ({row_status_cell!r})"
                    ),
                })
        for rel in a["missing_artifacts"]:
            findings.append({"severity": "error", "adr": a["file"], "code": "missing_artifact",
                             "message": f"referenced path does not exist: {rel}"})
        if a["status"] == "proposed":
            findings.append({"severity": "warn", "adr": a["file"], "code": "proposed_unsettled",
                             "message": "status is Proposed; implementation and acceptance pending"})
        for ref in a["supersedes"]:
            target = by_number.get(ref)
            if target is None:
                findings.append({"severity": "error", "adr": a["file"],
                                 "code": "asymmetric_supersedes",
                                 "message": f"Supersedes ADR {ref}, but no such record exists"})
            elif target["status"] != "superseded":
                findings.append({"severity": "error", "adr": a["file"],
                                 "code": "asymmetric_supersedes",
                                 "message": f"Supersedes ADR {ref}, but {target['file']} status is "
                                            f"{target['status']!r} (expected 'superseded')"})

    return {
        "adr_dir": str(adr_dir),
        "count": len(adrs),
        "adrs": adrs,
        "findings": findings,
        "ok": not any(f["severity"] == "error" for f in findings),
        "has_warnings": any(f["severity"] == "warn" for f in findings),
    }


def format_audit_table(report: dict[str, Any]) -> str:
    lines = [
        f"ADR audit: {report['count']} records ({report['adr_dir']})",
        f"{'ADR':<6} {'Status':<11} {'Impl':<12} {'README':<7} {'Art ok/miss':<13} File",
        "-" * 96,
    ]
    for a in report["adrs"]:
        arts = f"{len(a['artifacts']) - len(a['missing_artifacts'])}/{len(a['missing_artifacts'])}"
        lines.append(
            f"{a['number']:<6} {a['status'] or 'MISSING':<11} {a['implementation'] or '-':<12} "
            f"{'yes' if a['in_readme'] else 'no':<7} {arts:<13} {a['file']}"
        )
    if report["findings"]:
        lines.append(f"\nFindings ({len(report['findings'])}):")
        for f in report["findings"]:
            lines.append(f"  [{f['severity'].upper()}] {f['adr']} ({f['code']}): {f['message']}")
    else:
        lines.append("\nFindings: clean")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--adr-dir", default=str(DEFAULT_ADR_DIR))
    parser.add_argument("--repo-root", default=str(REPO_ROOT))
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--strict", action="store_true", help="exit 1 on error findings")
    parser.add_argument("--strict-all", action="store_true", help="exit 1 on any finding")
    args = parser.parse_args(argv)

    report = audit_adrs(Path(args.adr_dir), Path(args.repo_root))
    print(json.dumps(report, indent=2) if args.json else format_audit_table(report))

    if args.strict_all and report["findings"]:
        return 1
    if args.strict and not report["ok"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

