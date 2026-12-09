#!/usr/bin/env python3
"""Knowledge-plane gate for D:\\.000_CUI (compat junction D:\\.000_AI).

The tracked knowledge documents are the only thing an agent reads before it writes a workflow.
When they disagree with disk, a session builds prompts against checkpoints that cannot load
(``TECH_ASSETS.md`` §10 records four such incidents). This script makes that class of drift a
build failure instead of a discovery.

Two environments are deliberately distinguished:

* **workstation** — a real checkout on ``D:\\.000_CUI`` (compat ``D:\\.000_AI``) where ``Models/``, ``ComfyUI-Art/`` and the
  other git-ignored trees are present. Path claims are checked against the filesystem.
* **ci** — a bare clone. Git-ignored trees are absent, so a cited path only has to be *tracked* or
  *declared* in ``MODEL_HOSTS.md``. Claiming a host that is neither is an error in both modes.

Usage:
    python scripts/check_knowledge.py              # auto-detect environment
    python scripts/check_knowledge.py --ci         # force the bare-clone rules
    python scripts/check_knowledge.py --quiet      # only failures

Exit code is 1 if any check reports an error, else 0. Warnings never fail the build.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

# The document set a session is expected to read first. The retired-token check is scoped to
# these because audit documents (TECH_ASSETS.md) legitimately discuss purged weights at length.
ROUTING_DOCS = [
    "AGENTS.md",
    "REPO_STATUS.md",
    "COMFYUI_HUB.md",
    "MODEL_HOSTS.md",
    "docs/HF_CACHE.md",
]

HF_CACHE_POLICY = "docs/HF_CACHE.md"
HF_BANNED_CACHE_DIRS = ["HuggingFace/models--krea--Krea-2-Raw"]
HF_BANNED_DOWNLOAD_PATTERNS = [
    re.compile(r"hf\s+download\s+[^\n`]*\bkrea/Krea-2-Raw\b", re.I),
    re.compile(r"huggingface-cli\s+download\s+[^\n`]*krea", re.I),
    re.compile(r"snapshot_download\s*\([^)]*Krea-2-Raw", re.I),
    re.compile(r"repo_id\s*=\s*['\"]krea/Krea-2-Raw['\"]", re.I),
]
HF_DOWNLOAD_SCAN_DIRS = ("scripts", ".00_Starter_BATs")

HOST_TABLE = "MODEL_HOSTS.md"

REQUIRED_INDEX_KEYS = [
    "name",
    "repo_id",
    "role",
    "github",
    "version",
    "status",
    "updated_at",
    "surface_kind",
    "source_of_truth",
    "allowDirectories",
]

# Tokens that must never appear as a live routing option again.
RETIRED_TOKENS = [
    "ponyRealism_V23",
    "CyberRealisticPony",
    "cyberrealisticXL",
    "CyberRealisticXL",
    "BSY_",
    # Hosts retired 2026-12-04. Their quarantine is gone as well (verified 2026-12-09),
    # They stayed routed-to as the "governance hub" for five days because this gate could not
    # see them: check_surface skips absolute source_of_truth values before testing existence.
    "12_ComftyUI-Harness",
    "03_Harnesses",
]

# A line may mention a retired token only while also saying one of these.
RETIREMENT_WORDS = (
    "purge",
    "retire",
    "delet",
    "gone",
    "no longer",
    "never",
    "historical",
    "quarantin",
    "removed",
    "does not exist",
    "not the",
    "legacy",
)

WEIGHT_EXTS = {".safetensors", ".gguf", ".ckpt", ".pt", ".pth", ".bin", ".onnx"}

LINK_RE = re.compile(r"\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
MODELS_PATH_RE = re.compile(r"`(Models[\\/][^`\n]*)`")
SKIP_LINK_PREFIXES = ("http://", "https://", "mailto:", "tel:", "#", "data:", "file:")


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.skipped: list[str] = []
        self.passed = 0

    def error(self, check: str, msg: str) -> None:
        self.errors.append(f"[{check}] {msg}")

    def warn(self, check: str, msg: str) -> None:
        self.warnings.append(f"[{check}] {msg}")

    def skip(self, check: str, msg: str) -> None:
        self.skipped.append(f"[{check}] {msg}")


def git(*args: str) -> str:
    """Run git in the repo root and return stdout, or '' when git is unavailable."""
    try:
        out = subprocess.run(
            ["git", "-C", str(REPO_ROOT), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except (OSError, ValueError):
        return ""
    return out.stdout if out.returncode == 0 else ""


def tracked_files() -> list[str]:
    raw = git("ls-files", "-z")
    if not raw:
        return []
    return [p for p in raw.split("\0") if p]


def read_text(rel: str) -> str | None:
    """Read a file's *committed* content, falling back to disk.

    Reading the working tree made the local gate disagree with CI: a doc that was already fixed on
    disk but not yet committed passed here and failed on the runner. Judging the index keeps the two
    honest, which is the whole point of a gate.
    """
    out = git("show", f":{rel}")
    if out:
        return out
    try:
        return (REPO_ROOT / rel).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return None


def normalize(path: str) -> str:
    return path.replace("\\", "/").strip()


# ---------------------------------------------------------------- checks


def check_json(rep: Report, tracked: list[str]) -> None:
    files = [f for f in tracked if f.lower().endswith(".json")]
    bad = 0
    for rel in files:
        text = read_text(rel)
        if text is None:
            rep.error("json", f"{rel}: unreadable as UTF-8")
            bad += 1
            continue
        try:
            json.loads(text)
        except json.JSONDecodeError as exc:
            rep.error("json", f"{rel}: {exc.msg} at line {exc.lineno} col {exc.colno}")
            bad += 1
    if not bad:
        rep.passed += 1
        print(f"  ok  json        {len(files)} tracked JSON files parse")


def check_jsonl(rep: Report, tracked: list[str]) -> None:
    files = [f for f in tracked if f.lower().endswith(".jsonl")]
    bad = 0
    for rel in files:
        text = read_text(rel) or ""
        for lineno, line in enumerate(text.splitlines(), 1):
            if not line.strip():
                continue
            try:
                json.loads(line)
            except json.JSONDecodeError as exc:
                rep.error("jsonl", f"{rel}:{lineno}: {exc.msg}")
                bad += 1
    if not bad:
        rep.passed += 1
        print(f"  ok  jsonl       {len(files)} tracked JSONL files parse")


def check_yaml(rep: Report, tracked: list[str]) -> None:
    files = [f for f in tracked if f.lower().endswith((".yaml", ".yml"))]
    try:
        import yaml  # type: ignore
    except ImportError:
        rep.skip("yaml", f"PyYAML not installed; {len(files)} YAML files unchecked")
        return
    bad = 0
    for rel in files:
        text = read_text(rel)
        if text is None:
            rep.error("yaml", f"{rel}: unreadable as UTF-8")
            bad += 1
            continue
        try:
            yaml.safe_load(text)
        except yaml.YAMLError as exc:
            rep.error("yaml", f"{rel}: {str(exc).splitlines()[0]}")
            bad += 1
    if not bad:
        rep.passed += 1
        print(f"  ok  yaml        {len(files)} tracked YAML files parse")


def check_surface(rep: Report, tracked: list[str]) -> None:
    rel = "PROJECT_INDEX.json"
    text = read_text(rel)
    if text is None:
        rep.error("surface", f"{rel} is missing or unreadable")
        return
    try:
        index = json.loads(text)
    except json.JSONDecodeError as exc:
        rep.error("surface", f"{rel}: {exc.msg} at line {exc.lineno}")
        return

    missing = [k for k in REQUIRED_INDEX_KEYS if k not in index]
    for key in missing:
        rep.error("surface", f"{rel}: missing required key '{key}'")

    sot = index.get("source_of_truth") or {}
    for key, value in sorted(sot.items()):
        if not isinstance(value, str):
            continue
        if re.match(r"^[A-Za-z]:[\\/]", value) or value.startswith("/"):
            rep.warn("surface", f"source_of_truth.{key} is an absolute path: {value}")
            continue
        if not (REPO_ROOT / normalize(value)).exists():
            rep.error("surface", f"source_of_truth.{key} -> '{value}' does not exist")
    if not missing:
        rep.passed += 1
        print(f"  ok  surface     {rel} keys and {len(sot)} source_of_truth entries")


def gitignored_roots() -> list[str]:
    """Directory prefixes that are expected to be absent in a bare clone.

    Nested patterns matter: ``.gitignore`` lists both ``tools/`` and
    ``.70_NSFW_Pipeline/manual_analysis/``, and matching only the first path segment would let
    links into the nested tree be reported as broken on a runner where it simply is not checked out.
    """
    roots: list[str] = []
    text = read_text(".gitignore") or ""
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or line.startswith("!"):
            continue
        if "*" in line or line.startswith("**"):
            continue
        if line.endswith("/"):
            prefix = line.strip("/")
            if prefix:
                roots.append(prefix)
    return roots


def is_gitignored(repo_posix: str, roots: list[str]) -> bool:
    return any(repo_posix == r or repo_posix.startswith(r + "/") for r in roots)


def duplicate_tracked_paths() -> set[str]:
    """Tracked paths whose blob is committed at more than one location.

    Historically, junction-mirrored trees could commit the same blob at two depths where no
    single relative link could be valid from both. Links inside any remaining duplicated path
    are surfaced as advisory instead of failing a build on an unresolvable contradiction.
    """
    raw = git("ls-files", "-s")
    if not raw:
        return set()
    by_hash: dict[str, list[str]] = {}
    path_hash: dict[str, str] = {}
    for line in raw.splitlines():
        meta, _, path = line.partition("\t")
        parts = meta.split()
        if len(parts) < 2 or not path:
            continue
        blob = parts[1]
        by_hash.setdefault(blob, []).append(path)
        path_hash[path] = blob
    dup_hashes = {h for h, paths in by_hash.items() if len(paths) > 1}
    return {p for p, h in path_hash.items() if h in dup_hashes}


def check_links(rep: Report, tracked: list[str], workstation: bool) -> None:
    tracked_set = {normalize(p) for p in tracked}
    tracked_dirs: set[str] = set()
    for path in tracked_set:
        parts = path.split("/")
        for i in range(1, len(parts)):
            tracked_dirs.add("/".join(parts[:i]))

    ignored = gitignored_roots()
    dup_paths = duplicate_tracked_paths()
    docs = [f for f in tracked if f.lower().endswith(".md")]
    checked = dead = external = absent = aliased = unversioned = 0

    for rel in docs:
        text = read_text(rel)
        if text is None:
            continue
        doc_dir = (REPO_ROOT / rel).parent
        # Same content committed at two depths (junction on the workstation, two real files in a
        # clone) means no single relative link can be right for both. Keep it advisory.
        junction_aliased = (REPO_ROOT / rel).resolve() != Path(os.path.normpath(REPO_ROOT / rel))
        aliased_doc = junction_aliased or rel in dup_paths

        for raw in LINK_RE.findall(text):
            target = raw.strip()
            if not target or target.lower().startswith(SKIP_LINK_PREFIXES):
                continue
            target = target.split("#", 1)[0].split("?", 1)[0]
            if not target:
                continue
            if re.match(r"^[A-Za-z]:[\\/]", target) or target.startswith("/"):
                external += 1
                continue

            checked += 1
            # Deliberately lexical: some tracked docs may live under junctions, and resolving
            # junctions to an external root would report a false escape from the repo.
            candidate = Path(os.path.normpath(doc_dir / target))
            try:
                inside = candidate.relative_to(REPO_ROOT)
            except ValueError:
                external += 1
                rep.warn("links", f"{rel}: link escapes the repo -> {target}")
                continue

            repo_posix = inside.as_posix()
            if repo_posix in tracked_set or repo_posix in tracked_dirs:
                continue
            # A bare clone contains tracked paths and nothing else, so --ci does not accept a file
            # merely because it happens to be on this disk. That makes the flag a real rehearsal.
            if workstation and candidate.exists():
                continue

            # From here the path is not part of the committed tree.
            if aliased_doc:
                aliased += 1
                continue
            if is_gitignored(repo_posix, ignored):
                absent += 1
                continue
            if not workstation:
                parent = repo_posix.rsplit("/", 1)[0] if "/" in repo_posix else ""
                if parent and parent not in tracked_dirs:
                    # Sits in a tree this repo does not version; a clone cannot tell "deleted"
                    # from "never committed", so it is advisory rather than a failure.
                    unversioned += 1
                    continue
            dead += 1
            rep.error("links", f"{rel}: broken relative link -> {target}")

    if not dead:
        rep.passed += 1
        note = (
            f", {absent} in git-ignored trees, {aliased} duplicated/aliased, "
            f"{unversioned} unversioned, {external} external"
        )
        print(f"  ok  links       {checked} relative links across {len(docs)} markdown files{note}")


def declared_host_paths(rep: Report) -> set[str]:
    """Every `Models\\...` path that MODEL_HOSTS.md declares."""
    text = read_text(HOST_TABLE)
    if text is None:
        rep.error("hosts", f"{HOST_TABLE} is missing; the tracked host table is required")
        return set()
    return {normalize(p) for p in MODELS_PATH_RE.findall(text)}


def check_hosts(rep: Report, tracked: list[str], workstation: bool) -> None:
    declared = declared_host_paths(rep)
    if not declared:
        return
    tracked_set = {normalize(p) for p in tracked}

    consumer_bad = 0
    for rel in ROUTING_DOCS:
        if rel == HOST_TABLE:
            continue
        text = read_text(rel)
        if text is None:
            continue
        for cited in MODELS_PATH_RE.findall(text):
            path = normalize(cited).rstrip("/")
            if not path:
                continue
            is_dir = cited.rstrip().endswith(("/", "\\")) or "<" in cited or "*" in cited or "..." in cited

            if is_dir:
                related = any(
                    d.rstrip("/") == path or d.startswith(path + "/") or path.startswith(d.rstrip("/") + "/")
                    for d in declared
                )
                if not related:
                    consumer_bad += 1
                    rep.error("hosts", f"{rel}: cites unknown host tree '{cited}' (not in {HOST_TABLE})")
                continue

            if workstation:
                target = REPO_ROOT.joinpath(*path.split("/"))
                if not target.exists():
                    consumer_bad += 1
                    rep.error("hosts", f"{rel}: cites host file that is not on disk -> {cited}")
                continue

            if path in tracked_set or path in declared:
                continue
            consumer_bad += 1
            rep.error("hosts", f"{rel}: cites host file that is neither tracked nor declared -> {cited}")

    if not consumer_bad:
        rep.passed += 1
        print(f"  ok  hosts       {len(declared)} declared paths, all citations resolve")


def check_retired(rep: Report) -> None:
    hits = 0
    for rel in ROUTING_DOCS:
        text = read_text(rel)
        if text is None:
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            lowered = line.lower()
            for token in RETIRED_TOKENS:
                if token not in line:
                    continue
                if any(word in lowered for word in RETIREMENT_WORDS):
                    continue
                hits += 1
                rep.error("retired", f"{rel}:{lineno}: '{token}' stated without a retirement qualifier")
    if not hits:
        rep.passed += 1
        print(f"  ok  retired     no purged host presented as live in {len(ROUTING_DOCS)} routing docs")


def check_hf_cache(rep: Report, workstation: bool) -> None:
    """Hub cache must follow docs/HF_CACHE.md — no banned cache trees or download scripts."""
    policy = REPO_ROOT / HF_CACHE_POLICY
    if not policy.is_file():
        rep.error("hf_cache", f"missing policy -> {HF_CACHE_POLICY}")
        return

    bad_disk = 0
    if workstation:
        for rel in HF_BANNED_CACHE_DIRS:
            if (REPO_ROOT / rel).exists():
                bad_disk += 1
                rep.error("hf_cache", f"banned cache directory on disk -> {rel}")

    bad_scripts = 0
    for rel_dir in HF_DOWNLOAD_SCAN_DIRS:
        base = REPO_ROOT / rel_dir
        if not base.is_dir():
            continue
        for path in base.rglob("*"):
            if path.suffix not in {".py", ".ps1", ".bat", ".sh"}:
                continue
            if any(part in {".venv", "node_modules", "__pycache__"} for part in path.parts):
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for pat in HF_BANNED_DOWNLOAD_PATTERNS:
                if pat.search(text):
                    bad_scripts += 1
                    rep.error(
                        "hf_cache",
                        f"{path.relative_to(REPO_ROOT)}: matches banned HF download pattern",
                    )
                    break

    token = REPO_ROOT / "HuggingFace/token"
    if workstation and not token.is_file():
        rep.warn("hf_cache", "HuggingFace/token missing (gated Hub downloads may fail)")

    if not bad_disk and not bad_scripts:
        rep.passed += 1
        print("  ok  hf_cache    policy present; no banned cache dirs or download hooks")


def check_workstation(rep: Report, workstation: bool) -> None:
    if not workstation:
        rep.skip("disk", "bare clone: filesystem claims (allowDirectories, host weights) not checked")
        return
    bad = 0
    text = read_text("PROJECT_INDEX.json")
    if text:
        for name in json.loads(text).get("allowDirectories", []):
            if not (REPO_ROOT / name).is_dir():
                bad += 1
                rep.warn("disk", f"PROJECT_INDEX.allowDirectories: '{name}' is not a directory here")
    for path in sorted(declared_host_paths(rep)):
        target = REPO_ROOT.joinpath(*path.rstrip("/").split("/"))
        if not target.exists():
            bad += 1
            rep.error("disk", f"{HOST_TABLE} declares a path that is not on disk -> {path}")
    host_path = REPO_ROOT / HOST_TABLE
    try:
        host_text = host_path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        host_text = read_text(HOST_TABLE) or ""
    for rel_weight in sorted(set(re.findall(r"`(Krea-2[\\/][^`\n]*\.(?:safetensors|gguf))`", host_text))):
        target = REPO_ROOT / "Models" / "diffusion_models" / Path(normalize(rel_weight))
        if not target.exists():
            bad += 1
            rep.error("disk", f"{HOST_TABLE} lists Krea-2 weight not on disk -> {rel_weight}")
    if not bad:
        rep.passed += 1
        print("  ok  disk        allowDirectories and every declared host path exist")


# ---------------------------------------------------------------- main


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate the tracked knowledge plane.")
    parser.add_argument("--ci", action="store_true", help="force bare-clone rules")
    parser.add_argument("--quiet", action="store_true", help="print only failures")
    args = parser.parse_args(argv)

    tracked = tracked_files()
    workstation = not args.ci and (REPO_ROOT / "Models").is_dir()
    rep = Report()

    if not args.quiet:
        env = "workstation" if workstation else "bare clone"
        print(f"knowledge check — {REPO_ROOT} ({env}, {len(tracked)} tracked files)\n")

    if not tracked:
        rep.warn("git", "no tracked files found; run inside a git checkout")

    check_json(rep, tracked)
    check_jsonl(rep, tracked)
    check_yaml(rep, tracked)
    check_surface(rep, tracked)
    check_links(rep, tracked, workstation)
    check_hosts(rep, tracked, workstation)
    check_retired(rep)
    check_hf_cache(rep, workstation)
    check_workstation(rep, workstation)

    for line in rep.skipped:
        print(f"  --  {line}")
    for line in rep.warnings:
        print(f"  !!  {line}")
    for line in rep.errors:
        print(f"  XX  {line}")

    print()
    if rep.errors:
        print(f"FAILED — {len(rep.errors)} error(s), {len(rep.warnings)} warning(s)")
        return 1
    print(f"PASSED — {rep.passed} checks, {len(rep.warnings)} warning(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())


