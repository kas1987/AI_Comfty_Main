#!/usr/bin/env python3
"""Scan LoRA .safetensors for author / title / base / triggers → follow list.

Reads embedded training metadata (+ optional Comfy sidecar .metadata.json).
Writes:
  - provenance.json  (full rows)
  - FOLLOW.md        (creators to follow + per-LoRA table)

Usage:
  python scripts/lora_provenance_scan.py
  python scripts/lora_provenance_scan.py --root models/loras/Pony/fluid
  python scripts/lora_provenance_scan.py --out-dir manual_analysis/lora_provenance
"""
from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path
from urllib.parse import quote

from safetensors import safe_open

DEFAULT_ROOT = Path(r"D:\.000_AI\.70_NSFW_Pipeline\models\loras")
EXTRA_ROOTS = [
    Path(r"D:\.000_AI\Models\loras"),
]
DEFAULT_OUT = Path(r"D:\.000_AI\.70_NSFW_Pipeline\manual_analysis\lora_provenance")

# Filename / path heuristics when safetensors omit author
CREATOR_HINTS: list[tuple[re.Pattern[str], str, str]] = [
    (re.compile(r"Stable_Yogi|By_Stable_Yogi", re.I), "Stable_Yogi", "https://civitai.com/user/Stable_Yogi"),
    (re.compile(r"psoft|extreme_bukkake|mating_press_v0|multiple_insertions_v0|reverse_upright_straddle", re.I), "psoft", "https://civitai.com/user/psoft"),
    (re.compile(r"Quiron|DAPdoubleanalQuiron", re.I), "Quiron", "https://civitai.com/user/Quiron"),
    (re.compile(r"nochekaiser", re.I), "nochekaiser", "https://civitai.com/user/nochekaiser"),
    (re.compile(r"goofy", re.I), "Goofy_Ai", "https://civitai.com/user/Goofy_Ai"),
    (re.compile(r"PornMaster", re.I), "PornMaster", "https://civitai.com/search/models?query=PornMaster%20cum"),
    (re.compile(r"subtle-[\w-]+-xl", re.I), "subtle-xl3-pack", "https://civitai.com/search/models?query=subtle-cum-xl3"),
    (re.compile(r"f4c14l14|better_cum_pony", re.I), "f4c14l14", "https://civitai.com/search/models?query=f4c14l14"),
    (re.compile(r"TigOlBitties|Tig_Ol_Bitties", re.I), "TigOlBitties", "https://civitai.com/search/models?query=TigOlBitties%20PONY"),
    (re.compile(r"EauDeNoire", re.I), "EauDeNoire", "https://civitai.com/search/models?query=EauDeNoire"),
]


def load_sidecar(st_path: Path) -> dict:
    meta_path = st_path.with_suffix(".metadata.json")
    if not meta_path.exists():
        # also try stem.metadata.json next to file (Comfy style)
        alt = st_path.parent / f"{st_path.stem}.metadata.json"
        meta_path = alt if alt.exists() else meta_path
    if not meta_path.exists():
        return {}
    try:
        return json.loads(meta_path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def read_st_meta(path: Path) -> dict[str, str]:
    try:
        with safe_open(str(path), framework="pt", device="cpu") as f:
            return {k: str(v) for k, v in (f.metadata() or {}).items()}
    except Exception as e:
        return {"_error": f"{type(e).__name__}: {e}"}


def first(*vals: str | None) -> str:
    for v in vals:
        if v and str(v).strip() and str(v).strip().lower() not in {"none", "null", "unknown"}:
            return str(v).strip()
    return ""


def extract_civitai_user(text: str) -> str:
    m = re.search(r"civitai\.com/user/([A-Za-z0-9_\-\.]+)", text or "", re.I)
    return m.group(1) if m else ""


def guess_triggers(meta: dict[str, str], output_name: str) -> str:
    # Common places triggers show up
    for key in (
        "ss_tag_frequency",
        "modelspec.usage_hint",
        "ss_training_comment",
        "modelspec.description",
    ):
        raw = meta.get(key, "")
        if not raw:
            continue
        # tag_frequency JSON: first high-frequency short tokens often = trigger
        if key == "ss_tag_frequency":
            try:
                freq = json.loads(raw)
                # nested {folder: {tag: count}}
                counts: dict[str, int] = {}
                for bucket in freq.values() if isinstance(freq, dict) else []:
                    if isinstance(bucket, dict):
                        for tag, n in bucket.items():
                            if isinstance(n, int):
                                counts[tag] = counts.get(tag, 0) + n
                # prefer short tags matching output name / not generic
                skip = {
                    "1girl",
                    "solo",
                    "breasts",
                    "blush",
                    "open mouth",
                    "nude",
                    "hetero",
                    "large breasts",
                    "looking at viewer",
                }
                ranked = sorted(counts.items(), key=lambda x: -x[1])
                picks = []
                for tag, _n in ranked:
                    t = tag.strip()
                    if not t or t.lower() in skip or len(t) > 40:
                        continue
                    if " " in t and t.count(" ") > 3:
                        continue
                    picks.append(t)
                    if len(picks) >= 5:
                        break
                if picks:
                    return ", ".join(picks)
            except Exception:
                pass
    if output_name:
        return output_name
    return ""


def apply_creator_hints(path: Path, author: str, civitai_user: str, profile: str) -> tuple[str, str, str, str]:
    blob = f"{path.as_posix()} {path.name}"
    matched = ""
    for pat, handle, url in CREATOR_HINTS:
        if not pat.search(blob):
            continue
        matched = handle
        if not author:
            author = handle
        if not civitai_user and "civitai.com/user/" in url:
            civitai_user = handle
            profile = url
        elif not profile:
            profile = url
        break
    return author, civitai_user, profile, matched


def row_for(path: Path, root: Path) -> dict:
    meta = read_st_meta(path)
    side = load_sidecar(path)
    rel = str(path.relative_to(root)).replace("\\", "/")

    raw_title = first(
        meta.get("modelspec.title"),
        meta.get("ss_output_name"),
        side.get("model_name"),
        path.stem,
    )
    # Generic OneTrainer/Stability title → prefer filename
    if raw_title.lower() in {
        "stable diffusion xl 1.0 base lora",
        "stable diffusion xl 1.0 base",
    }:
        title = path.stem
    else:
        title = raw_title

    author = first(
        meta.get("modelspec.author"),
        extract_civitai_user(meta.get("ss_training_comment", "")),
        extract_civitai_user(meta.get("modelspec.description", "")),
    )
    if author.lower() in {"stabilityai", "stability ai"}:
        author = ""

    comment = first(meta.get("ss_training_comment"), meta.get("modelspec.description"))
    civitai_user = extract_civitai_user(comment)
    if not civitai_user and author and re.fullmatch(r"[A-Za-z0-9_\-\.]{2,40}", author):
        civitai_user = author
    profile = f"https://civitai.com/user/{civitai_user}" if civitai_user else ""

    author, civitai_user, profile, hint = apply_creator_hints(path, author, civitai_user, profile)

    base_ckpt = first(meta.get("ss_sd_model_name"), meta.get("ss_base_model_version"))
    trained = first(meta.get("modelspec.date"), meta.get("ss_training_finished_at"))
    output_name = first(meta.get("ss_output_name"), path.stem)
    triggers = guess_triggers(meta, output_name)

    sha = first(side.get("sha256"), meta.get("modelspec.hash_sha256", "").removeprefix("0x"))
    autov3 = first(side.get("autov3"), meta.get("sshs_model_hash", "")[:12])

    search_q = quote(path.stem if title != path.stem else title)
    # Prefer stem for search when title is cryptic training ids
    if title.startswith("training_") or title.lower().startswith("stable diffusion"):
        search_q = quote(path.stem)

    return {
        "rel_path": rel,
        "filename": path.name,
        "family": rel.split("/")[0] if "/" in rel else "",
        "title": title,
        "author": author,
        "creator_hint": hint,
        "civitai_user": civitai_user,
        "civitai_profile": profile,
        "civitai_search": f"https://civitai.com/search/models?query={search_q}",
        "civitai_by_hash": (
            f"https://civitai.com/api/v1/model-versions/by-hash/{sha}" if sha else ""
        ),
        "base_ckpt": base_ckpt,
        "triggers_guess": triggers,
        "training_comment": comment[:500],
        "trained_at": trained,
        "sha256": sha,
        "autov3": autov3,
        "park_dead": "Park_Dead" in rel or "/park" in rel.lower(),
        "error": meta.get("_error", ""),
    }


def write_follow_md(rows: list[dict], out_path: Path) -> None:
    by_author: dict[str, list[dict]] = defaultdict(list)
    unknown: list[dict] = []
    for r in rows:
        key = r["civitai_user"] or r["author"] or r.get("creator_hint") or ""
        if key:
            by_author[key].append(r)
        else:
            unknown.append(r)

    lines = [
        "# LoRA provenance — who to follow",
        "",
        "Generated by `scripts/lora_provenance_scan.py`.",
        "Use creator profiles to check Discord / newer LoRAs / checkpoints.",
        "",
        "Re-run:",
        "```text",
        "cd .70_NSFW_Pipeline",
        "python scripts/lora_provenance_scan.py",
        "```",
        "",
        "## Priority follows (Kay / fluid / body)",
        "",
        "| Creator | Why | Link |",
        "|---|---|---|",
        "| `psoft` | bukkake + several act LoRAs in our tree | https://civitai.com/user/psoft |",
        "| `Stable_Yogi` | LargeBreasts / Pointy / realism LoRAs | https://civitai.com/user/Stable_Yogi |",
        "| `f4c14l14` search | better_cum keeper (trigger/title) | https://civitai.com/search/models?query=f4c14l14 |",
        "| subtle-xl3 pack | subtle-cum + subtle act LoRAs | https://civitai.com/search/models?query=subtle-cum-xl3 |",
        "",
        "## Creators to follow",
        "",
        "| Creator | Profile | # LoRAs here | Sample titles |",
        "|---|---|---:|---|",
    ]
    for creator, items in sorted(by_author.items(), key=lambda x: (-len(x[1]), x[0].lower())):
        profile = next((i.get("civitai_profile") for i in items if i.get("civitai_profile")), "")
        if not profile:
            profile = next((i.get("civitai_search") for i in items if i.get("civitai_search")), "")
        samples = "; ".join(sorted({i["title"] for i in items})[:4])
        lines.append(
            f"| `{creator}` | {profile or '—'} | {len(items)} | {samples} |"
        )

    lines += [
        "",
        f"## Unknown author ({len(unknown)})",
        "",
        "Open the search link (or by-hash API with a Civitai key) to resolve.",
        "",
        "| File | Title | Base ckpt | Search |",
        "|---|---|---|---|",
    ]
    for r in sorted(unknown, key=lambda x: x["rel_path"])[:200]:
        lines.append(
            f"| `{r['rel_path']}` | {r['title']} | `{r['base_ckpt'] or '—'}` | [search]({r['civitai_search']}) |"
        )
    if len(unknown) > 200:
        lines.append(f"| … | {len(unknown) - 200} more in JSON | | |")

    lines += [
        "",
        "## All LoRAs",
        "",
        "| Path | Author | Title | Base | Triggers (guess) | Links |",
        "|---|---|---|---|---|---|",
    ]
    for r in sorted(rows, key=lambda x: x["rel_path"]):
        author = r["civitai_user"] or r["author"] or "—"
        trig = (r["triggers_guess"] or "—").replace("|", "/")
        links = []
        if r["civitai_profile"]:
            links.append(f"[profile]({r['civitai_profile']})")
        links.append(f"[search]({r['civitai_search']})")
        flag = " ⚠park" if r["park_dead"] else ""
        lines.append(
            f"| `{r['rel_path']}`{flag} | {author} | {r['title']} | "
            f"`{r['base_ckpt'] or '—'}` | {trig} | {' · '.join(links)} |"
        )

    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def collect_files(roots: list[Path]) -> list[tuple[Path, Path]]:
    """Return (file, root) pairs; skip duplicates by resolved path."""
    seen: set[Path] = set()
    out: list[tuple[Path, Path]] = []
    for root in roots:
        if not root.exists():
            continue
        for path in sorted(root.rglob("*.safetensors")):
            key = path.resolve()
            if key in seen:
                continue
            seen.add(key)
            out.append((path, root.resolve()))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--limit", type=int, default=0, help="Optional cap for smoke tests")
    ap.add_argument("--no-extra-roots", action="store_true")
    args = ap.parse_args()

    roots = [args.root.resolve()]
    if not args.no_extra_roots:
        for er in EXTRA_ROOTS:
            if er.resolve() not in roots and er.exists():
                roots.append(er.resolve())

    out_dir = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    files = collect_files(roots)
    if args.limit:
        files = files[: args.limit]
    print(f"Scanning {len(files)} LoRAs under {', '.join(str(r) for r in roots)}")

    rows = []
    for i, (path, root) in enumerate(files, 1):
        if i % 25 == 0 or i == len(files):
            print(f"  {i}/{len(files)} {path.name}")
        rows.append(row_for(path, root))

    json_path = out_dir / "provenance.json"
    md_path = out_dir / "FOLLOW.md"
    json_path.write_text(
        json.dumps({"roots": [str(r) for r in roots], "count": len(rows), "loras": rows}, indent=2),
        encoding="utf-8",
    )
    write_follow_md(rows, md_path)

    known = sum(1 for r in rows if r["civitai_user"] or r["author"] or r.get("creator_hint"))
    print(f"Wrote {md_path}")
    print(f"Wrote {json_path}")
    print(f"Resolved author/handle/hint: {known}/{len(rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
