#!/usr/bin/env python3
"""Rebuild and validate RLY analysis history sidecars (ADR 0040).

Stdlib-only. Pass files under docs/rly/analysis/passes/ plus
docs/rly/population_alignment.json are the source of truth. Character
sidecars and index.json are a rebuildable projection. Analysis never
writes profiles, author cards, or review_status.

Usage:
    python scripts/rly_analysis_history.py validate
    python scripts/rly_analysis_history.py rebuild
    python scripts/rly_analysis_history.py show --slug asha
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from rly_active_roster import ACTIVE_COUNT, is_archived_slug  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent

PASS_SCHEMA = "rly.analysis_pass.v1"
HISTORY_SCHEMA = "rly.character_analysis_history.v1"
INDEX_SCHEMA = "rly.analysis_index.v1"
POPULATION_SCHEMA = "rly.population_alignment.v1"
POPULATION_PASS_ID = "population_alignment.v1"
POPULATION_KIND = "holistic_body_hypothesis"
POPULATION_REVIEWER = "team1_holistic_population_review"
POPULATION_REL = "docs/rly/population_alignment.json"
ADULT_AGE = 21
SCHEMA_REF_PREFIX = "#/$defs/"
SLUG_RE = re.compile(r"^[a-z0-9]+$")
BUST_FINDING_KEYS = ("still_pass", "cross_team", "media")
PROFILE_SUFFIX = "_profile.json"


def analysis_dir(root: Path) -> Path:
    return root / "docs" / "rly" / "analysis"


def passes_dir(root: Path) -> Path:
    return analysis_dir(root) / "passes"


def characters_dir(root: Path) -> Path:
    return analysis_dir(root) / "characters"


def index_path(root: Path) -> Path:
    return analysis_dir(root) / "index.json"


def population_path(root: Path) -> Path:
    return root / "docs" / "rly" / "population_alignment.json"


def schema_path(root: Path) -> Path:
    return root / "docs" / "rly" / "schema" / "rly_analysis_v1.json"


def profiles_dir(root: Path) -> Path:
    return root / "docs" / "rly" / "profiles"


def valid_slug(slug: Any) -> bool:
    return isinstance(slug, str) and bool(SLUG_RE.fullmatch(slug))


def sidecar_path(root: Path, slug: str) -> Path:
    if not valid_slug(slug):
        raise ValueError(f"invalid slug {slug!r}")
    char_root = characters_dir(root).resolve()
    candidate = (characters_dir(root) / f"{slug}.json").resolve()
    try:
        candidate.relative_to(char_root)
    except ValueError as exc:
        raise ValueError(f"sidecar path for {slug!r} escapes characters_dir") from exc
    if candidate.parent != char_root:
        raise ValueError(f"sidecar path for {slug!r} escapes characters_dir")
    return candidate


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _dump_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _rel(root: Path, path: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()


def _nonempty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_archived(slug: Any) -> bool:
    return is_archived_slug(str(slug) if slug is not None else None)


def _age_of(row: dict[str, Any]) -> Any:
    if "age_years" in row:
        return row.get("age_years")
    demographics = row.get("demographics")
    if isinstance(demographics, dict):
        return demographics.get("age_years")
    return None


def _canon_overwrite_errors(payload: Any, prefix: str) -> list[str]:
    errors: list[str] = []
    if isinstance(payload, dict):
        if "canon_overwrite" in payload and payload.get("canon_overwrite") is not False:
            errors.append(f"{prefix}: canon_overwrite must be false")
        for key, value in payload.items():
            errors.extend(_canon_overwrite_errors(value, f"{prefix}.{key}"))
    elif isinstance(payload, list):
        for index, item in enumerate(payload):
            errors.extend(_canon_overwrite_errors(item, f"{prefix}[{index}]"))
    return errors


def _under21_errors(slug: Any, age: Any, prefix: str) -> list[str]:
    errors: list[str] = []
    if _is_archived(slug):
        errors.append(f"{prefix}: under-21 slug {slug} is excluded")
    if not isinstance(age, int):
        errors.append(f"{prefix}: age_years must be an integer >= {ADULT_AGE}")
    elif age < ADULT_AGE:
        errors.append(f"{prefix}: age_years {age} is under 21")
    return errors


def _slug_errors(slug: Any, prefix: str) -> list[str]:
    if not _nonempty_str(slug):
        return [f"{prefix}.slug must be a non-empty string"]
    slug_text = str(slug)
    if slug_text != slug_text.strip() or not valid_slug(slug_text):
        return [f"{prefix}.slug must match ^[a-z0-9]+$"]
    return []


def expected_adult_slugs(root: Path) -> tuple[set[str], list[str]]:
    directory = profiles_dir(root)
    if not directory.is_dir():
        return set(), [f"missing docs/rly/profiles for the {ACTIVE_COUNT} adult roster"]
    slugs: set[str] = set()
    errors: list[str] = []
    for path in sorted(directory.glob(f"*{PROFILE_SUFFIX}")):
        slug = path.name[: -len(PROFILE_SUFFIX)]
        if not valid_slug(slug):
            errors.append(f"docs/rly/profiles/{path.name}: slug must match ^[a-z0-9]+$")
            continue
        if _is_archived(slug):
            errors.append(f"docs/rly/profiles/{path.name}: under-21 slug {slug} is excluded")
            continue
        slugs.add(slug)
    if len(slugs) != ACTIVE_COUNT:
        errors.append(f"docs/rly/profiles must contain {ACTIVE_COUNT} adult slugs, found {len(slugs)}")
    return slugs, errors


def _roster_completeness_errors(
    slugs: set[str],
    prefix: str,
    expected: set[str],
) -> list[str]:
    errors: list[str] = []
    if len(slugs) != ACTIVE_COUNT:
        errors.append(f"{prefix}: expected {ACTIVE_COUNT} adult slugs, found {len(slugs)}")
    if expected:
        missing = sorted(expected - slugs)
        extra = sorted(slugs - expected)
        if missing:
            errors.append(f"{prefix}: missing adult slugs: {', '.join(missing)}")
        if extra:
            errors.append(f"{prefix}: unexpected slugs: {', '.join(extra)}")
    return errors


def _resolve_ref(schema_root: dict[str, Any], ref: str) -> dict[str, Any]:
    if not ref.startswith(SCHEMA_REF_PREFIX):
        raise ValueError(f"unsupported schema ref {ref}")
    name = ref[len(SCHEMA_REF_PREFIX) :]
    defs = schema_root.get("$defs")
    if not isinstance(defs, dict) or name not in defs or not isinstance(defs[name], dict):
        raise ValueError(f"missing schema def {name}")
    return defs[name]


def schema_errors(
    instance: Any,
    schema: dict[str, Any],
    schema_root: dict[str, Any],
    path: str = "$",
) -> list[str]:
    errors: list[str] = []
    if "$ref" in schema:
        return schema_errors(instance, _resolve_ref(schema_root, str(schema["$ref"])), schema_root, path)

    expected_type = schema.get("type")
    if expected_type == "object":
        if not isinstance(instance, dict):
            return [f"{path} must be an object"]
        required = schema.get("required") or []
        for key in required:
            if key not in instance:
                errors.append(f"{path} missing required field {key}")
        properties = schema.get("properties") or {}
        if schema.get("additionalProperties") is False:
            extras = sorted(key for key in instance if key not in properties)
            if extras:
                errors.append(f"{path} unexpected keys: {', '.join(extras)}")
        for key, subschema in properties.items():
            if key in instance and isinstance(subschema, dict):
                errors.extend(schema_errors(instance[key], subschema, schema_root, f"{path}.{key}"))
    elif expected_type == "array":
        if not isinstance(instance, list):
            return [f"{path} must be an array"]
        min_items = schema.get("minItems")
        if isinstance(min_items, int) and len(instance) < min_items:
            errors.append(f"{path} must have at least {min_items} items")
        item_schema = schema.get("items")
        if isinstance(item_schema, dict):
            for index, item in enumerate(instance):
                errors.extend(schema_errors(item, item_schema, schema_root, f"{path}[{index}]"))
    elif expected_type == "string":
        if not isinstance(instance, str):
            return [f"{path} must be a string"]
        min_length = schema.get("minLength")
        if isinstance(min_length, int) and len(instance) < min_length:
            errors.append(f"{path} must be a non-empty string")
    elif expected_type == "integer":
        if not isinstance(instance, int) or isinstance(instance, bool):
            return [f"{path} must be an integer"]
        minimum = schema.get("minimum")
        if isinstance(minimum, int) and instance < minimum:
            errors.append(f"{path} must be >= {minimum}")
    elif expected_type == "boolean":
        if not isinstance(instance, bool):
            return [f"{path} must be a boolean"]

    if "const" in schema and instance != schema["const"]:
        errors.append(f"{path} must be {schema['const']!r}")
    return errors


def load_schema(root: Path) -> dict[str, Any]:
    path = schema_path(root)
    payload = _load_json(path)
    if not isinstance(payload, dict):
        raise ValueError(f"{_rel(root, path)} must contain a JSON object")
    return payload


def _schema_def(schema_root: dict[str, Any], name: str) -> dict[str, Any]:
    defs = schema_root.get("$defs")
    if not isinstance(defs, dict) or not isinstance(defs.get(name), dict):
        raise ValueError(f"schema missing $defs.{name}")
    return defs[name]


def compact_population_finding(row: dict[str, Any]) -> dict[str, Any]:
    body = row.get("proposed_body") if isinstance(row.get("proposed_body"), dict) else {}
    finding = {
        "reviewer": row.get("reviewer") or POPULATION_REVIEWER,
        "bust_action": body.get("bust_action"),
        "cup_est": body.get("cup_est"),
        "band_est": body.get("band_est"),
        "frame_build": body.get("frame_build"),
        "hang_target": body.get("recommended_hang_target") or body.get("hang_target"),
        "rationale": body.get("rationale"),
        "c_pre": row.get("pre_hitl_confidence"),
        "confidence_band": row.get("confidence_band"),
    }
    return {key: value for key, value in finding.items() if value is not None}


def compact_pass_finding(row: dict[str, Any], prefix: str = "character") -> tuple[dict[str, Any] | None, list[str]]:
    if "finding" in row:
        nested = row.get("finding")
        if isinstance(nested, dict):
            return dict(nested), []
        return None, [f"{prefix}: finding must be an object"]
    if all(key in row for key in BUST_FINDING_KEYS):
        finding: dict[str, Any] = {}
        for key in BUST_FINDING_KEYS:
            value = row[key]
            if not isinstance(value, dict):
                return None, [f"{prefix}.{key} must be an object"]
            finding[key] = value
        return finding, []
    return None, [f"{prefix}: unknown pass character shape"]


def _character_rows(payload: dict[str, Any], prefix: str) -> tuple[list[dict[str, Any]], list[str]]:
    errors: list[str] = []
    characters = payload.get("characters")
    if not isinstance(characters, list) or not characters:
        return [], [f"{prefix}: characters must be a non-empty array"]
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for index, row in enumerate(characters):
        item_prefix = f"{prefix}.characters[{index}]"
        if not isinstance(row, dict):
            errors.append(f"{item_prefix} must be an object")
            continue
        slug = row.get("slug")
        slug_errors = _slug_errors(slug, item_prefix)
        if slug_errors:
            errors.extend(slug_errors)
            continue
        slug_text = str(slug)
        errors.extend(_under21_errors(slug_text, _age_of(row), item_prefix))
        if slug_text in seen:
            errors.append(f"{prefix}: duplicate slug {slug_text}")
        seen.add(slug_text)
        rows.append(row)
    return rows, errors


def validate_population(
    payload: dict[str, Any],
    prefix: str = POPULATION_REL,
    expected_slugs: set[str] | None = None,
) -> list[str]:
    errors: list[str] = []
    if payload.get("schema") != POPULATION_SCHEMA:
        errors.append(f"{prefix}: schema must be {POPULATION_SCHEMA}")
    if payload.get("canon_overwrite") is not False:
        errors.append(f"{prefix}: canon_overwrite must be false")
    roster = payload.get("roster")
    if not isinstance(roster, dict) or roster.get("adult_only") is not True:
        errors.append(f"{prefix}: roster.adult_only must be true")
    rows, row_errors = _character_rows(payload, prefix)
    errors.extend(row_errors)
    errors.extend(
        _roster_completeness_errors(
            {str(row["slug"]) for row in rows},
            prefix,
            expected_slugs or set(),
        )
    )
    errors.extend(_canon_overwrite_errors(payload, prefix))
    return errors


def validate_pass_doc(
    payload: dict[str, Any],
    *,
    prefix: str,
    schema_root: dict[str, Any] | None = None,
    expected_pass_id: str | None = None,
    expected_slugs: set[str] | None = None,
) -> list[str]:
    errors: list[str] = []
    if schema_root is not None:
        errors.extend(schema_errors(payload, _schema_def(schema_root, "pass"), schema_root, prefix))
    if payload.get("schema") != PASS_SCHEMA:
        errors.append(f"{prefix}: schema must be {PASS_SCHEMA}")
    if payload.get("canon_overwrite") is not False:
        errors.append(f"{prefix}: canon_overwrite must be false")
    if payload.get("adult_only") is not True:
        errors.append(f"{prefix}: adult_only must be true")
    pass_id = payload.get("pass_id")
    if expected_pass_id and pass_id != expected_pass_id:
        errors.append(f"{prefix}: pass_id must match filename {expected_pass_id}")
    rows, row_errors = _character_rows(payload, prefix)
    errors.extend(row_errors)
    errors.extend(
        _roster_completeness_errors(
            {str(row["slug"]) for row in rows},
            prefix,
            expected_slugs or set(),
        )
    )
    for index, row in enumerate(rows):
        _finding, finding_errors = compact_pass_finding(row, f"{prefix}.characters[{index}]")
        errors.extend(finding_errors)
    errors.extend(_canon_overwrite_errors(payload, prefix))
    return errors


def list_pass_files(root: Path) -> list[Path]:
    directory = passes_dir(root)
    if not directory.is_dir():
        return []
    return sorted(path for path in directory.glob("*.json") if path.is_file())


def load_sources(root: Path) -> tuple[dict[str, Any], list[tuple[Path, dict[str, Any]]], list[str]]:
    errors: list[str] = []
    expected_slugs, roster_errors = expected_adult_slugs(root)
    errors.extend(roster_errors)

    pop_file = population_path(root)
    population: dict[str, Any] = {}
    if not pop_file.is_file():
        errors.append(f"missing {POPULATION_REL}")
    else:
        try:
            loaded = _load_json(pop_file)
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"failed to read {POPULATION_REL}: {exc}")
            loaded = None
        if loaded is not None and not isinstance(loaded, dict):
            errors.append(f"{POPULATION_REL} must contain a JSON object")
        elif isinstance(loaded, dict):
            population = loaded
            errors.extend(validate_population(population, expected_slugs=expected_slugs))

    schema_root: dict[str, Any] | None = None
    schema_file = schema_path(root)
    if not schema_file.is_file():
        errors.append(f"missing {_rel(root, schema_file)}")
    else:
        try:
            schema_root = load_schema(root)
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            errors.append(f"failed to read analysis schema: {exc}")

    passes: list[tuple[Path, dict[str, Any]]] = []
    pass_files = list_pass_files(root)
    if not pass_files:
        errors.append("no analysis pass files under docs/rly/analysis/passes/")
    for path in pass_files:
        prefix = _rel(root, path)
        try:
            loaded = _load_json(path)
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"failed to read {prefix}: {exc}")
            continue
        if not isinstance(loaded, dict):
            errors.append(f"{prefix} must contain a JSON object")
            continue
        errors.extend(
            validate_pass_doc(
                loaded,
                prefix=prefix,
                schema_root=schema_root,
                expected_pass_id=path.stem,
                expected_slugs=expected_slugs,
            )
        )
        passes.append((path, loaded))
    return population, passes, errors


def _population_index_entry() -> dict[str, str]:
    return {
        "pass_id": POPULATION_PASS_ID,
        "path": POPULATION_REL,
        "kind": POPULATION_KIND,
    }


def _population_pass_entry(row: dict[str, Any], status: str) -> dict[str, Any]:
    return {
        "pass_id": POPULATION_PASS_ID,
        "kind": POPULATION_KIND,
        "source": POPULATION_REL,
        "status": status,
        "finding": compact_population_finding(row),
    }


def _existing_population_snapshots(root: Path) -> tuple[dict[str, dict[str, Any]], list[str]]:
    snapshots: dict[str, dict[str, Any]] = {}
    errors: list[str] = []
    char_dir = characters_dir(root)
    if not char_dir.is_dir():
        return snapshots, errors
    for path in sorted(char_dir.glob("*.json")):
        slug = path.stem
        if not valid_slug(slug):
            errors.append(f"docs/rly/analysis/characters/{path.name}: slug must match ^[a-z0-9]+$")
            continue
        try:
            resolved = sidecar_path(root, slug)
        except ValueError as exc:
            errors.append(str(exc))
            continue
        if resolved != path.resolve():
            errors.append(f"docs/rly/analysis/characters/{path.name}: sidecar path escapes characters_dir")
            continue
        try:
            loaded = _load_json(path)
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"failed to read existing sidecar {slug}: {exc}")
            continue
        if not isinstance(loaded, dict):
            continue
        passes = loaded.get("passes")
        if not isinstance(passes, list):
            continue
        for item in passes:
            if isinstance(item, dict) and item.get("pass_id") == POPULATION_PASS_ID:
                snapshots[slug] = item
                break
    return snapshots, errors


def _json_equal(left: Any, right: Any) -> bool:
    return json.dumps(left, sort_keys=True, ensure_ascii=False) == json.dumps(
        right, sort_keys=True, ensure_ascii=False
    )


def project_history(root: Path) -> tuple[dict[str, Any], dict[str, dict[str, Any]], list[str]]:
    population, passes, errors = load_sources(root)
    snapshots, snapshot_errors = _existing_population_snapshots(root)
    errors.extend(snapshot_errors)
    if errors:
        return {}, {}, errors

    pop_rows, _ = _character_rows(population, POPULATION_REL)
    pop_by_slug = {str(row["slug"]): row for row in pop_rows}

    pass_entries: list[dict[str, str]] = [_population_index_entry()]
    findings_by_slug: dict[str, list[dict[str, Any]]] = {slug: [] for slug in pop_by_slug}

    pop_status = str(population.get("status") or "estimated_hypothesis")
    preserve_population = bool(snapshots) or index_path(root).is_file()
    for slug, row in pop_by_slug.items():
        live_entry = _population_pass_entry(row, pop_status)
        stored = snapshots.get(slug)
        if stored is not None:
            if not _json_equal(stored, live_entry):
                errors.append(
                    f"{slug}: {POPULATION_PASS_ID} is immutable; "
                    f"{POPULATION_REL} no longer matches the stored snapshot"
                )
            findings_by_slug[slug].append(stored)
        elif preserve_population:
            errors.append(
                f"{slug}: existing {POPULATION_PASS_ID} snapshot is missing; "
                "refusing to regenerate from the mutable population report"
            )
        else:
            findings_by_slug[slug].append(live_entry)

    if errors:
        return {}, {}, errors

    for path, payload in passes:
        rel = _rel(root, path)
        pass_id = str(payload.get("pass_id"))
        kind = str(payload.get("kind"))
        status = str(payload.get("status"))
        pass_entries.append({"pass_id": pass_id, "path": rel, "kind": kind})
        rows, _ = _character_rows(payload, rel)
        for index, row in enumerate(rows):
            slug = str(row["slug"])
            finding, finding_errors = compact_pass_finding(row, f"{rel}.characters[{index}]")
            if finding_errors or finding is None:
                errors.extend(finding_errors or [f"{rel}.characters[{index}]: unknown pass character shape"])
                continue
            findings_by_slug.setdefault(slug, []).append(
                {
                    "pass_id": pass_id,
                    "kind": kind,
                    "source": rel,
                    "status": status,
                    "finding": finding,
                }
            )

    if errors:
        return {}, {}, errors

    sidecars: dict[str, dict[str, Any]] = {}
    for slug in sorted(findings_by_slug):
        if _is_archived(slug):
            errors.append(f"under-21 slug {slug} is excluded")
            continue
        if not valid_slug(slug):
            errors.append(f"invalid slug {slug}")
            continue
        try:
            sidecar_path(root, slug)
        except ValueError as exc:
            errors.append(str(exc))
            continue
        sidecars[slug] = {
            "schema": HISTORY_SCHEMA,
            "slug": slug,
            "canon_overwrite": False,
            "review_status_unchanged": True,
            "passes": findings_by_slug[slug],
        }

    index = {
        "schema": INDEX_SCHEMA,
        "canon_overwrite": False,
        "passes": pass_entries,
        "characters": [f"docs/rly/analysis/characters/{slug}.json" for slug in sorted(sidecars)],
    }
    return index, sidecars, errors


def rebuild(root: Path | None = None) -> list[str]:
    repo = Path(root) if root is not None else REPO_ROOT
    index, sidecars, errors = project_history(repo)
    if errors:
        return errors

    schema_root = load_schema(repo)
    errors.extend(schema_errors(index, _schema_def(schema_root, "index"), schema_root, "index"))
    for slug, sidecar in sidecars.items():
        errors.extend(
            schema_errors(sidecar, _schema_def(schema_root, "history"), schema_root, f"characters/{slug}")
        )
        if sidecar.get("canon_overwrite") is not False:
            errors.append(f"{slug}: canon_overwrite must be false")
        if not valid_slug(slug):
            errors.append(f"invalid slug {slug}")
    if errors:
        return errors

    char_dir = characters_dir(repo)
    char_dir.mkdir(parents=True, exist_ok=True)
    expected = {f"{slug}.json" for slug in sidecars}
    unexpected = sorted(path.name for path in char_dir.glob("*.json") if path.name not in expected)
    if unexpected:
        return [f"unexpected sidecar files: {', '.join(unexpected)}"]
    for slug, sidecar in sidecars.items():
        _dump_json(sidecar_path(repo, slug), sidecar)
    _dump_json(index_path(repo), index)
    return []


def validate(root: Path | None = None) -> list[str]:
    repo = Path(root) if root is not None else REPO_ROOT
    index, sidecars, errors = project_history(repo)
    if errors:
        return errors

    try:
        schema_root = load_schema(repo)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        return [f"failed to read analysis schema: {exc}"]

    errors.extend(schema_errors(index, _schema_def(schema_root, "index"), schema_root, "projected index"))
    for slug, sidecar in sidecars.items():
        errors.extend(
            schema_errors(
                sidecar,
                _schema_def(schema_root, "history"),
                schema_root,
                f"projected characters/{slug}",
            )
        )

    idx_file = index_path(repo)
    if not idx_file.is_file():
        errors.append("missing docs/rly/analysis/index.json")
        loaded_index = None
    else:
        try:
            loaded_index = _load_json(idx_file)
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"failed to read index.json: {exc}")
            loaded_index = None
        if loaded_index is not None and not isinstance(loaded_index, dict):
            errors.append("index.json must contain a JSON object")
            loaded_index = None
        elif isinstance(loaded_index, dict):
            errors.extend(schema_errors(loaded_index, _schema_def(schema_root, "index"), schema_root, "index"))
            if loaded_index.get("canon_overwrite") is not False:
                errors.append("index.json: canon_overwrite must be false")
            if not _json_equal(loaded_index, index):
                errors.append("index.json drifted from analysis passes")

    char_dir = characters_dir(repo)
    on_disk = {path.stem: path for path in char_dir.glob("*.json")} if char_dir.is_dir() else {}
    for slug in sorted(set(on_disk) | set(sidecars)):
        prefix = f"docs/rly/analysis/characters/{slug}.json"
        if not valid_slug(slug):
            errors.append(f"{prefix}: slug must match ^[a-z0-9]+$")
            continue
        if _is_archived(slug):
            errors.append(f"{prefix}: under-21 slug {slug} is excluded")
        if slug not in on_disk:
            errors.append(f"missing sidecar {prefix}")
            continue
        if slug not in sidecars:
            errors.append(f"sidecar {prefix} is not in the pass projection")
            continue
        try:
            resolved = sidecar_path(repo, slug)
        except ValueError as exc:
            errors.append(str(exc))
            continue
        if resolved != on_disk[slug].resolve():
            errors.append(f"{prefix}: sidecar path escapes characters_dir")
            continue
        try:
            loaded = _load_json(on_disk[slug])
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"failed to read {prefix}: {exc}")
            continue
        if not isinstance(loaded, dict):
            errors.append(f"{prefix} must contain a JSON object")
            continue
        errors.extend(schema_errors(loaded, _schema_def(schema_root, "history"), schema_root, prefix))
        if loaded.get("canon_overwrite") is not False:
            errors.append(f"{prefix}: canon_overwrite must be false")
        if loaded.get("slug") != slug:
            errors.append(f"{prefix}: slug must be {slug}")
        if _is_archived(loaded.get("slug")):
            errors.append(f"{prefix}: under-21 slug {loaded.get('slug')} is excluded")
        errors.extend(_canon_overwrite_errors(loaded, prefix))
        if not _json_equal(loaded, sidecars[slug]):
            errors.append(f"{prefix} drifted from analysis passes")
    return errors


def show_slug(slug: str, root: Path | None = None) -> tuple[dict[str, Any] | None, list[str]]:
    repo = Path(root) if root is not None else REPO_ROOT
    slug_text = str(slug or "")
    if not slug_text.strip():
        return None, ["show requires --slug"]
    if slug_text != slug_text.strip() or not valid_slug(slug_text):
        return None, [f"slug must match ^[a-z0-9]+$"]
    if _is_archived(slug_text):
        return None, [f"under-21 slug {slug_text} is excluded"]
    try:
        path = sidecar_path(repo, slug_text)
    except ValueError as exc:
        return None, [str(exc)]
    errors = validate(repo)
    if errors:
        return None, errors
    if not path.is_file():
        return None, [f"missing sidecar docs/rly/analysis/characters/{slug_text}.json"]
    try:
        loaded = _load_json(path)
    except (OSError, json.JSONDecodeError) as exc:
        return None, [f"failed to read {slug_text}: {exc}"]
    if not isinstance(loaded, dict):
        return None, [f"{slug_text} sidecar must contain a JSON object"]
    return loaded, []


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("validate", "rebuild", "show"))
    parser.add_argument("--slug", default=None)
    parser.add_argument("--root", type=Path, default=None)
    args = parser.parse_args(argv)
    root = args.root.resolve() if args.root is not None else REPO_ROOT

    if args.command == "rebuild":
        errors = rebuild(root)
        if errors:
            for item in errors:
                print(f"REJECT: {item}")
            return 1
        index = _load_json(index_path(root))
        print(
            f"OK: rebuilt {len(index.get('characters') or [])} character sidecars "
            f"from {len(index.get('passes') or [])} passes"
        )
        return 0

    if args.command == "validate":
        errors = validate(root)
        if errors:
            for item in errors:
                print(f"REJECT: {item}")
            return 1
        print(f"OK: {index_path(root)}")
        return 0

    payload, errors = show_slug(args.slug or "", root)
    if errors:
        for item in errors:
            print(f"REJECT: {item}")
        return 1
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
