#!/usr/bin/env python3
"""Read-only cross-artifact auditor for the RLY Atlas under docs/rly/ (ADR 0023).

Stdlib-only. Reuses ``rly_identity_lock.validate_lock`` and
``rly_character_profile.validate_profile`` and verifies exact parity across:

  - ``aspen_identity_lock.schema.json`` and ``character_profile.schema.json``
  - ``veil_sisters.json``
  - ``*_identity_lock.json``
  - ``profiles/*_profile.json``
  - ``roster_index.json``
  - ``veil_sister_map.json``
  - ``social_graph.json``
  - ``voice_roster.json``
  - ``veil_canon_build_set.json``
  - ``build_set.json``
  - ``psychometrics.json``
  - ``prompt_alignments.json``

Usage:
    python scripts/audit_rly_atlas.py [--strict] [--json] [--rly-dir PATH]
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from rly_character_profile import validate_profile  # noqa: E402
from rly_identity_lock import validate_lock  # noqa: E402
from rly_prompt_alignment import validate_roster  # noqa: E402
from rly_psychometrics import validate_report  # noqa: E402

DEFAULT_RLY_DIR = REPO_ROOT / "docs" / "rly"
LOCK_SCHEMA_NAME = "aspen_identity_lock.schema.json"
PROFILE_SCHEMA_NAME = "character_profile.schema.json"
VOICE_OVERLAP_KEYS = (
    "accent",
    "languages",
    "dialect",
    "tts_language",
    "moss_language",
    "sample",
    "sample_language",
    "clone_note",
    "visual_alignment",
    "visual_note",
)
CANON_PARITY_KEYS = (
    "veil_bond",
    "personality_layers",
    "social",
    "mbti",
    "desire",
    "lifestyle",
    "lived",
    "health",
    "service",
    "hobbies",
    "likes",
    "dislikes",
    "personality",
)
CANON_VITALS_KEYS = (
    "age_years",
    "birthday",
    "birthplace",
    "current_residence",
    "family_members",
    "lives_with_family",
    "sexuality",
)


def _strict_equal(left: Any, right: Any) -> bool:
    """Equality that never conflates bool with int (True != 1, False != 0)."""
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        if left.keys() != right.keys():
            return False
        return all(_strict_equal(left[k], right[k]) for k in left)
    if isinstance(left, list):
        return len(left) == len(right) and all(_strict_equal(a, b) for a, b in zip(left, right))
    return left == right


def _add(findings: list[dict[str, str]], check: str, message: str) -> None:
    findings.append({"check": check, "message": message})


def _load_object(
    path: Path,
    check: str,
    findings: list[dict[str, str]],
) -> dict[str, Any] | None:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        _add(findings, check, f"unable to load {path.name}: {exc}")
        return None
    if not isinstance(payload, dict):
        _add(findings, check, f"{path.name} must be a JSON object")
        return None
    return payload


def _nonempty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _find_duplicates(items: list[str]) -> list[str]:
    seen: set[str] = set()
    dups: list[str] = []
    for item in items:
        if item in seen and item not in dups:
            dups.append(item)
        seen.add(item)
    return dups


def _diff_summary(expected: set[str], actual: set[str], label: str) -> list[str]:
    parts: list[str] = []
    missing = sorted(expected - actual)
    extra = sorted(actual - expected)
    if missing:
        parts.append(f"missing {label}: {', '.join(missing)}")
    if extra:
        parts.append(f"unexpected {label}: {', '.join(extra)}")
    return parts


def _load_sisters(
    rly_dir: Path,
    findings: list[dict[str, str]],
) -> tuple[set[str], bool]:
    payload = _load_object(rly_dir / "veil_sisters.json", "veil_sisters", findings)
    if payload is None:
        return set(), False
    sisters = payload.get("sisters")
    if not isinstance(sisters, list) or not sisters:
        _add(findings, "veil_sisters", "veil_sisters.json must contain a non-empty sisters array")
        return set(), False
    ids: list[str] = []
    for index, item in enumerate(sisters):
        if not isinstance(item, dict):
            _add(findings, "veil_sisters", f"sisters[{index}] must be an object")
            continue
        sister_id = item.get("id")
        if not _nonempty_str(sister_id):
            _add(findings, "veil_sisters", f"sisters[{index}].id must be a non-empty string")
            continue
        ids.append(sister_id)
    for dup in _find_duplicates(ids):
        _add(findings, "veil_sisters", f"duplicate sister id: {dup}")
    known = set(ids)
    if not known:
        _add(findings, "veil_sisters", "no valid sister ids found in veil_sisters.json")
        return set(), False
    return known, True


def _audit_locks(
    rly_dir: Path,
    lock_schema: dict[str, Any] | None,
    findings: list[dict[str, str]],
) -> dict[str, dict[str, Any]]:
    locks: dict[str, dict[str, Any]] = {}
    paths = sorted(rly_dir.glob("*_identity_lock.json"))
    if not paths:
        _add(findings, "identity_locks", "no *_identity_lock.json files found")
        return locks
    for path in paths:
        lock = _load_object(path, "identity_locks", findings)
        if lock is None:
            continue
        if lock_schema is not None:
            for err in validate_lock(lock, lock_schema):
                _add(findings, "identity_locks", f"{path.name}: {err}")
        slug = lock.get("slug")
        if not _nonempty_str(slug):
            _add(findings, "identity_locks", f"{path.name}: slug must be a non-empty string")
            continue
        expected_name = f"{slug}_identity_lock.json"
        if path.name != expected_name:
            _add(
                findings,
                "identity_locks",
                f"{path.name}: filename must match slug ({expected_name})",
            )
        if slug in locks:
            _add(findings, "identity_locks", f"duplicate lock slug: {slug}")
            continue
        locks[slug] = lock
    return locks


def _audit_profiles(
    rly_dir: Path,
    profile_schema: dict[str, Any] | None,
    known_sisters: set[str],
    findings: list[dict[str, str]],
) -> dict[str, dict[str, Any]]:
    profiles: dict[str, dict[str, Any]] = {}
    profile_dir = rly_dir / "profiles"
    if not profile_dir.is_dir():
        _add(findings, "character_profiles", "missing profiles directory")
        return profiles
    paths = sorted(profile_dir.glob("*_profile.json"))
    if not paths:
        _add(findings, "character_profiles", "no profiles/*_profile.json files found")
        return profiles
    for path in paths:
        profile = _load_object(path, "character_profiles", findings)
        if profile is None:
            continue
        if profile_schema is not None:
            # Always pass explicit sisters set so validate_profile never falls
            # back to the global repo SISTERS_PATH during isolated audits.
            for err in validate_profile(profile, profile_schema, sisters=known_sisters):
                _add(findings, "character_profiles", f"{path.name}: {err}")
        slug = profile.get("slug")
        if not _nonempty_str(slug):
            _add(findings, "character_profiles", f"{path.name}: slug must be a non-empty string")
            continue
        expected_name = f"{slug}_profile.json"
        if path.name != expected_name:
            _add(
                findings,
                "character_profiles",
                f"{path.name}: filename must match slug ({expected_name})",
            )
        if slug in profiles:
            _add(findings, "character_profiles", f"duplicate profile slug: {slug}")
            continue
        profiles[slug] = profile
    return profiles


def _audit_roster_index(
    rly_dir: Path,
    lock_slugs: set[str],
    profile_slugs: set[str],
    findings: list[dict[str, str]],
) -> tuple[int, int]:
    payload = _load_object(rly_dir / "roster_index.json", "roster_index", findings)
    if payload is None:
        return 0, 0
    raw_ready = payload.get("ready")
    raw_blocked = payload.get("blocked")
    ready: list[str] = []
    if not isinstance(raw_ready, list):
        _add(findings, "roster_index", "ready must be an array")
    else:
        for index, item in enumerate(raw_ready):
            if not _nonempty_str(item):
                _add(findings, "roster_index", f"ready[{index}] must be a non-empty string")
                continue
            ready.append(item)
        for dup in _find_duplicates(ready):
            _add(findings, "roster_index", f"duplicate slug in ready: {dup}")

    blocked: list[str] = []
    if not isinstance(raw_blocked, list):
        _add(findings, "roster_index", "blocked must be an array")
    else:
        for index, item in enumerate(raw_blocked):
            if not isinstance(item, dict):
                _add(findings, "roster_index", f"blocked[{index}] must be an object")
                continue
            slug = item.get("slug")
            if not _nonempty_str(slug):
                _add(findings, "roster_index", f"blocked[{index}].slug must be a non-empty string")
                continue
            blocked.append(slug)
        for dup in _find_duplicates(blocked):
            _add(findings, "roster_index", f"duplicate slug in blocked: {dup}")

    ready_set = set(ready)
    blocked_set = set(blocked)
    if isinstance(raw_ready, list):
        for msg in _diff_summary(lock_slugs, ready_set, "lock slug(s) in ready"):
            _add(findings, "roster_index", msg)
    overlap = sorted(ready_set & blocked_set)
    if overlap:
        _add(findings, "roster_index", f"ready and blocked overlap: {', '.join(overlap)}")
    if isinstance(raw_ready, list) and isinstance(raw_blocked, list):
        for msg in _diff_summary(profile_slugs, ready_set | blocked_set, "profile slug(s) in ready|blocked"):
            _add(findings, "roster_index", msg)
    return len(ready), len(blocked)


def _audit_lock_profile_parity(
    locks: dict[str, dict[str, Any]],
    profiles: dict[str, dict[str, Any]],
    findings: list[dict[str, str]],
) -> None:
    for slug in sorted(locks):
        lock = locks[slug]
        profile = profiles.get(slug)
        if profile is None:
            _add(findings, "lock_profile_parity", f"{slug}: missing matching profile")
            continue
        for field in ("slug", "name", "trigger"):
            if lock.get(field) != profile.get(field):
                _add(
                    findings,
                    "lock_profile_parity",
                    f"{slug}: {field} mismatch (lock={lock.get(field)!r} profile={profile.get(field)!r})",
                )
        prompt_body = profile.get("prompt_body")
        author_card = prompt_body.get("author_card") if isinstance(prompt_body, dict) else None
        if lock.get("body") != author_card:
            _add(
                findings,
                "lock_profile_parity",
                f"{slug}: body mismatch (lock={lock.get('body')!r} profile={author_card!r})",
            )


def _audit_sister_map(
    rly_dir: Path,
    profiles: dict[str, dict[str, Any]],
    known_sisters: set[str],
    findings: list[dict[str, str]],
) -> None:
    payload = _load_object(rly_dir / "veil_sister_map.json", "veil_sister_map", findings)
    if payload is None:
        return
    assignments = payload.get("assignments")
    if not isinstance(assignments, dict):
        _add(findings, "veil_sister_map", "assignments must be an object")
        return
    profile_slugs = set(profiles)
    for msg in _diff_summary(profile_slugs, set(assignments), "slug(s) in assignments"):
        _add(findings, "veil_sister_map", msg)

    tally: Counter[str] = Counter()
    for slug in sorted(assignments):
        sister = assignments[slug]
        if not _nonempty_str(sister):
            _add(findings, "veil_sister_map", f"{slug}: assigned sister must be a non-empty string")
            continue
        tally[sister] += 1
        if sister not in known_sisters:
            _add(findings, "veil_sister_map", f"{slug}: unknown sister {sister!r}")
        profile = profiles.get(slug)
        if profile is not None:
            veil_bond = profile.get("veil_bond")
            profile_sister = veil_bond.get("sister") if isinstance(veil_bond, dict) else None
            if sister != profile_sister:
                _add(
                    findings,
                    "veil_sister_map",
                    f"{slug}: sister mismatch (map={sister!r} profile={profile_sister!r})",
                )

    counts = payload.get("counts")
    if not isinstance(counts, dict):
        _add(findings, "veil_sister_map", "counts must be an object")
        return
    expected_counts = dict(sorted(tally.items()))
    if not _strict_equal(counts, expected_counts):
        _add(
            findings,
            "veil_sister_map",
            f"counts mismatch (map={counts!r} expected={expected_counts!r})",
        )


def _as_str_list(
    value: Any,
    label: str,
    check: str,
    findings: list[dict[str, str]],
) -> list[str] | None:
    if not isinstance(value, list):
        _add(findings, check, f"{label} must be an array")
        return None
    out: list[str] = []
    for index, item in enumerate(value):
        if not _nonempty_str(item):
            _add(findings, check, f"{label}[{index}] must be a non-empty string")
            return None
        out.append(item)
    return out


def _audit_social_graph(
    rly_dir: Path,
    profiles: dict[str, dict[str, Any]],
    findings: list[dict[str, str]],
) -> None:
    payload = _load_object(rly_dir / "social_graph.json", "social_graph", findings)
    if payload is None:
        return
    characters = payload.get("characters")
    if not isinstance(characters, dict):
        _add(findings, "social_graph", "characters must be an object")
        return
    profile_slugs = set(profiles)
    for msg in _diff_summary(profile_slugs, set(characters), "slug(s) in characters"):
        _add(findings, "social_graph", msg)

    parsed: dict[str, tuple[set[str], set[str], set[str]]] = {}
    for slug in sorted(characters):
        entry = characters[slug]
        if not isinstance(entry, dict):
            _add(findings, "social_graph", f"{slug}: entry must be an object")
            continue
        profile = profiles.get(slug)
        if profile is not None and not _strict_equal(entry, profile.get("social")):
            _add(findings, "social_graph", f"{slug}: social_graph entry differs from profile.social")
        friends = _as_str_list(entry.get("friends"), f"{slug}.friends", "social_graph", findings)
        acquaintances = _as_str_list(
            entry.get("acquaintances"),
            f"{slug}.acquaintances",
            "social_graph",
            findings,
        )
        exes = _as_str_list(entry.get("exes"), f"{slug}.exes", "social_graph", findings)
        if friends is None or acquaintances is None or exes is None:
            continue
        for field_name, items in (
            ("friends", friends),
            ("acquaintances", acquaintances),
            ("exes", exes),
        ):
            for dup in _find_duplicates(items):
                _add(findings, "social_graph", f"{slug}.{field_name}: duplicate entry {dup!r}")
            for ref in items:
                if ref == slug:
                    _add(findings, "social_graph", f"{slug}.{field_name}: self-edge to {slug!r}")
                elif ref not in profile_slugs:
                    _add(findings, "social_graph", f"{slug}.{field_name}: unknown profile {ref!r}")
        friend_set = set(friends)
        acq_set = set(acquaintances)
        ex_set = set(exes)
        for other in sorted(friend_set & acq_set):
            _add(findings, "social_graph", f"{slug}: {other!r} appears in both friends and acquaintances")
        for other in sorted(friend_set & ex_set):
            _add(findings, "social_graph", f"{slug}: {other!r} appears in both friends and exes")
        circle_size = entry.get("circle_size")
        expected_size = len(friends) + len(acquaintances)
        if isinstance(circle_size, bool) or circle_size != expected_size:
            _add(
                findings,
                "social_graph",
                f"{slug}: circle_size mismatch (got={circle_size!r} expected={expected_size!r})",
            )
        parsed[slug] = (friend_set, acq_set, ex_set)

    for slug in sorted(parsed):
        friends, acqs, exes = parsed[slug]
        for other in sorted(friends | acqs):
            other_entry = parsed.get(other)
            if other_entry is not None and slug not in (other_entry[0] | other_entry[1]):
                _add(
                    findings,
                    "social_graph",
                    f"{slug} -> {other}: non-mutual circle edge (missing {slug!r} in {other}'s friends|acquaintances)",
                )
        for other in sorted(exes):
            other_entry = parsed.get(other)
            if other_entry is not None and slug not in other_entry[2]:
                _add(
                    findings,
                    "social_graph",
                    f"{slug} -> {other}: non-mutual ex edge (missing {slug!r} in {other}'s exes)",
                )


def _audit_voice_roster(
    rly_dir: Path,
    profiles: dict[str, dict[str, Any]],
    findings: list[dict[str, str]],
) -> None:
    payload = _load_object(rly_dir / "voice_roster.json", "voice_roster", findings)
    if payload is None:
        return
    xtts_languages = payload.get("xtts_languages")
    if not isinstance(xtts_languages, dict) or not xtts_languages:
        _add(findings, "voice_roster", "xtts_languages must be a non-empty object")
        xtts_languages = {}

    characters = payload.get("characters")
    if not isinstance(characters, list):
        _add(findings, "voice_roster", "characters must be an array")
        return

    seen_slugs: list[str] = []
    for index, entry in enumerate(characters):
        if not isinstance(entry, dict):
            _add(findings, "voice_roster", f"characters[{index}] must be an object")
            continue
        slug = entry.get("slug")
        if not _nonempty_str(slug):
            _add(findings, "voice_roster", f"characters[{index}].slug must be a non-empty string")
            continue
        seen_slugs.append(slug)

        tts_lang = entry.get("tts_language")
        if not _nonempty_str(tts_lang) or tts_lang not in xtts_languages:
            _add(findings, "voice_roster", f"{slug}: tts_language {tts_lang!r} not in xtts_languages")
        sample_lang = entry.get("sample_language")
        if sample_lang != tts_lang:
            _add(
                findings,
                "voice_roster",
                f"{slug}: sample_language {sample_lang!r} must equal tts_language {tts_lang!r}",
            )
        if entry.get("accent") == "local":
            _add(findings, "voice_roster", f"{slug}: accent must not be 'local'")

        profile = profiles.get(slug)
        if profile is None:
            continue
        lived = profile.get("lived")
        voice = lived.get("voice") if isinstance(lived, dict) else None
        if not isinstance(voice, dict):
            _add(findings, "voice_roster", f"{slug}: profile.lived.voice must be an object")
            continue
        for key in VOICE_OVERLAP_KEYS:
            if key in entry and key in voice and entry[key] != voice[key]:
                _add(
                    findings,
                    "voice_roster",
                    f"{slug}: {key} mismatch (roster={entry[key]!r} profile={voice[key]!r})",
                )
            elif (key in entry) != (key in voice):
                _add(
                    findings,
                    "voice_roster",
                    f"{slug}: {key} presence mismatch (in_roster={key in entry} in_profile={key in voice})",
                )

    for dup in _find_duplicates(seen_slugs):
        _add(findings, "voice_roster", f"duplicate slug in characters: {dup}")
    for msg in _diff_summary(set(profiles), set(seen_slugs), "slug(s) in characters"):
        _add(findings, "voice_roster", msg)


def _audit_canon_build_set(
    rly_dir: Path,
    profiles: dict[str, dict[str, Any]],
    findings: list[dict[str, str]],
) -> None:
    payload = _load_object(rly_dir / "veil_canon_build_set.json", "veil_canon_build_set", findings)
    if payload is None:
        return
    characters = payload.get("characters")
    if not isinstance(characters, dict):
        _add(findings, "veil_canon_build_set", "characters must be an object")
        return
    for msg in _diff_summary(set(profiles), set(characters), "slug(s) in characters"):
        _add(findings, "veil_canon_build_set", msg)

    for slug in sorted(characters):
        entry = characters[slug]
        if not isinstance(entry, dict):
            _add(findings, "veil_canon_build_set", f"{slug}: entry must be an object")
            continue
        profile = profiles.get(slug)
        if profile is None:
            continue
        for key in CANON_PARITY_KEYS:
            if key in entry and not _strict_equal(entry.get(key), profile.get(key)):
                _add(
                    findings,
                    "veil_canon_build_set",
                    f"{slug}: {key} mismatch against profile",
                )
        profile_vitals = profile.get("vitals") if isinstance(profile.get("vitals"), dict) else {}
        for vkey in CANON_VITALS_KEYS:
            if vkey in entry and not _strict_equal(entry.get(vkey), profile_vitals.get(vkey)):
                _add(
                    findings,
                    "veil_canon_build_set",
                    f"{slug}: vitals.{vkey} mismatch against profile",
                )


def _audit_build_set(
    rly_dir: Path,
    lock_slugs: set[str],
    profile_slugs: set[str],
    findings: list[dict[str, str]],
) -> None:
    payload = _load_object(rly_dir / "build_set.json", "build_set", findings)
    if payload is None:
        return
    raw_slugs = payload.get("slugs")
    slugs = _as_str_list(raw_slugs, "slugs", "build_set", findings)
    if slugs is None:
        return
    for dup in _find_duplicates(slugs):
        _add(findings, "build_set", f"duplicate slug in slugs: {dup}")
    for slug in slugs:
        if slug not in profile_slugs:
            _add(findings, "build_set", f"{slug}: missing from profiles")
        if slug not in lock_slugs:
            _add(findings, "build_set", f"{slug}: missing from identity locks")
    why = payload.get("why")
    if not isinstance(why, dict):
        _add(findings, "build_set", "why must be an object")
        return
    for msg in _diff_summary(set(slugs), set(why), "slug(s) in why"):
        _add(findings, "build_set", msg)


def _audit_psychometrics(
    rly_dir: Path,
    profiles: dict[str, dict[str, Any]],
    findings: list[dict[str, str]],
) -> None:
    path = rly_dir / "psychometrics.json"
    payload = _load_object(path, "psychometrics", findings)
    if payload is None:
        return
    errors = validate_report(payload, [profiles[slug] for slug in sorted(profiles)])
    for err in errors:
        _add(findings, "psychometrics", err)


def _audit_prompt_alignments(
    rly_dir: Path,
    findings: list[dict[str, str]],
) -> None:
    path = rly_dir / "prompt_alignments.json"
    payload = _load_object(path, "prompt_alignments", findings)
    if payload is None:
        return
    workstation = rly_dir.resolve() == DEFAULT_RLY_DIR.resolve()
    errors = validate_roster(payload, workstation=workstation, rly_dir=rly_dir)
    for err in errors:
        _add(findings, "prompt_alignments", err)


def audit_rly_atlas(rly_dir: Path | None = None) -> dict[str, Any]:
    """Run all cross-artifact RLY Atlas checks and return a structured report."""
    root = Path(rly_dir).resolve() if rly_dir is not None else DEFAULT_RLY_DIR
    findings: list[dict[str, str]] = []

    lock_schema = _load_object(root / LOCK_SCHEMA_NAME, "schemas", findings)
    profile_schema = _load_object(root / PROFILE_SCHEMA_NAME, "schemas", findings)
    known_sisters, _sisters_ok = _load_sisters(root, findings)

    locks = _audit_locks(root, lock_schema, findings)
    profiles = _audit_profiles(root, profile_schema, known_sisters, findings)
    lock_slugs = set(locks)
    profile_slugs = set(profiles)

    ready_count, blocked_count = _audit_roster_index(root, lock_slugs, profile_slugs, findings)
    _audit_lock_profile_parity(locks, profiles, findings)
    _audit_sister_map(root, profiles, known_sisters, findings)
    _audit_social_graph(root, profiles, findings)
    _audit_voice_roster(root, profiles, findings)
    _audit_canon_build_set(root, profiles, findings)
    _audit_build_set(root, lock_slugs, profile_slugs, findings)
    _audit_psychometrics(root, profiles, findings)
    _audit_prompt_alignments(root, findings)

    return {
        "rly_dir": str(root),
        "counts": {
            "locks": len(locks),
            "profiles": len(profiles),
            "ready": ready_count,
            "blocked": blocked_count,
            "sisters": len(known_sisters),
        },
        "findings": findings,
    }


def _print_report(report: dict[str, Any]) -> None:
    counts = report["counts"]
    findings = report["findings"]
    status = "OK" if not findings else "FAIL"
    print(f"{status}: RLY Atlas audit ({report['rly_dir']})")
    print(
        "  counts: "
        f"locks={counts['locks']} "
        f"profiles={counts['profiles']} "
        f"ready={counts['ready']} "
        f"blocked={counts['blocked']} "
        f"sisters={counts['sisters']}"
    )
    print(f"  findings: {len(findings)}")
    for item in findings:
        print(f"  [{item['check']}] {item['message']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--strict",
        action="store_true",
        help="fail on any finding (default behavior, retained for gate symmetry)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="emit report as JSON",
    )
    parser.add_argument(
        "--rly-dir",
        type=Path,
        default=None,
        help="override docs/rly directory path",
    )
    parser.add_argument(
        "--verify-db",
        action="store_true",
        help="also verify the frozen SQLite projection at .80_DBs/rly_atlas/rly_atlas.db when present",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=None,
        help="override SQLite projection path for --verify-db",
    )
    args = parser.parse_args(argv)

    report = audit_rly_atlas(args.rly_dir)
    if args.verify_db:
        from rly_atlas_db import DEFAULT_DB_PATH, verify_rly_atlas_db

        target_db = args.db if args.db is not None else DEFAULT_DB_PATH
        if target_db.is_file() or args.db is not None:
            db_report = verify_rly_atlas_db(target_db, rly_dir=args.rly_dir)
            report["db_verify"] = db_report
            for msg in db_report["findings"]:
                report["findings"].append({"check": "sql_db", "message": msg})
        else:
            report["db_verify"] = {"db_path": str(target_db), "skipped": "absent"}
    if args.as_json:
        print(json.dumps(report, indent=2))
    else:
        _print_report(report)
    return 1 if report["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
