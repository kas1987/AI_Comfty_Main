#!/usr/bin/env python3
"""Probe curated Meta sources for a slug; normalize dual units + cups. No PROFILE merge."""
from __future__ import annotations

import argparse
import html as html_lib
import json
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_PIPELINE = Path(__file__).resolve().parents[1]
_HUB = _PIPELINE.parent
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))
if str(_PIPELINE / "scripts") not in sys.path:
    sys.path.insert(0, str(_PIPELINE / "scripts"))
if str(_HUB / "scripts") not in sys.path:
    sys.path.insert(0, str(_HUB / "scripts"))

from comfyui_harness.atlas_profile_paths import metadata_root, profile_metadata_path  # noqa: E402

from comfyui_harness.meta_normalize import (  # noqa: E402
    conflict_matrix,
    normalize_observation,
    parse_bra,
    parse_height_cm,
    parse_weight_kg,
)

ATLAS_ROOT = Path(r"D:\.101_Persona_Metadata_Atlas")
RUNS = _HUB / "Models" / "vision_language" / "runs"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
)

DEFAULT_URLS = {
    "peta_jensen": {
        "freeones": "https://www.freeones.com/peta-jensen/bio",
        "iafd": "https://www.iafd.com/person.rme/id=7dc6f47f-9783-4e1e-bc75-98bec74661c3",
        "babepedia": "https://www.babepedia.com/babe/Peta_Jensen",
        "boobpedia": "https://www.boobpedia.com/boobs/Peta_Jensen",
    }
}


def fetch(url: str, timeout: float = 30.0) -> tuple[int, str]:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace") if e.fp else ""
        return int(e.code), body
    except urllib.error.URLError as e:
        raise RuntimeError(f"fetch failed: {url}: {e}") from e


_SOURCE_HOST = {
    "freeones": "freeones.com",
    "iafd": "iafd.com",
    "babepedia": "babepedia.com",
    "boobpedia": "boobpedia.com",
}


def _fo_bio_url(url: str) -> str:
    if "freeones.com" in url and "/bio" not in url:
        if re.search(r"freeones\.com/[^/?#]+/?$", url.rstrip("/")):
            return url.rstrip("/") + "/bio"
    return url


def curated_urls(slug: str, atlas_root: Path) -> dict[str, str]:
    """Prefer real site hosts; ignore affiliate URLs mislabeled as freeones."""
    out: dict[str, str] = dict(DEFAULT_URLS.get(slug) or {})

    master_path = metadata_root(slug, atlas_root) / "derived" / f"{slug}_MASTER.json"
    if master_path.is_file():
        try:
            master = json.loads(master_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            master = {}
        fo = master.get("freeones") or {}
        fo_url = fo.get("url") or fo.get("profile_url") or ""
        if fo_url and "freeones.com" in fo_url:
            out["freeones"] = _fo_bio_url(fo_url)
        # occasional outbound DB links in MASTER
        for key, src in (
            ("iafd_url", "iafd"),
            ("babepedia_url", "babepedia"),
            ("boobpedia_url", "boobpedia"),
        ):
            u = fo.get(key) or master.get(key) or ""
            host = _SOURCE_HOST[src]
            if u and host in u:
                out[src] = u

    links_path = atlas_root / slug / "external_links.json"
    if links_path.is_file():
        data = json.loads(links_path.read_text(encoding="utf-8"))
        for link in data.get("links") or []:
            src = (link.get("source") or "").lower()
            url = link.get("url") or ""
            status = link.get("status") or ""
            if status == "not_found" or not url or src not in _SOURCE_HOST:
                continue
            host = _SOURCE_HOST[src]
            if host not in url:
                continue  # affiliate spam tagged as freeones
            if src == "freeones":
                url = _fo_bio_url(url)
            out[src] = url

    # Slug-guess Babepedia/Boobpedia when still missing (Tier-2 fill)
    title = slug.replace("_", " ").title().replace(" ", "_")
    if "babepedia" not in out:
        out["babepedia"] = f"https://www.babepedia.com/babe/{title}"
    if "boobpedia" not in out:
        out["boobpedia"] = f"https://www.boobpedia.com/boobs/{title}"

    return out


def _strip_tags(fragment: str) -> str:
    text = html_lib.unescape(fragment or "")
    text = text.replace("\xa0", " ")
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)).strip()


def _fo_labeled(soup, label: str) -> str | None:
    """Exact FreeOnes bio label (avoids 'Big boobs GIFs' false hits)."""
    pat = re.compile(rf"^{re.escape(label)}\s*:?\s*$", re.I)
    for el in soup.find_all(string=pat):
        parent = el.find_parent(["dt", "th", "td", "li", "span", "div", "label"])
        if not parent:
            continue
        sib = parent.find_next_sibling()
        if sib:
            val = sib.get_text(" ", strip=True)
            if val:
                return val
    return None


def parse_freeones(html: str, url: str) -> dict:
    from bs4 import BeautifulSoup
    from freeones_scraper import parse_bio_page

    data = parse_bio_page(html, url)
    soup = BeautifulSoup(html, "html.parser")
    boobs = _fo_labeled(soup, "Boobs")
    bra = _fo_labeled(soup, "Bra")
    cup = _fo_labeled(soup, "Cup")
    bra_combined = None
    if bra and re.search(r"\d{2}\s*[A-Za-z]", bra):
        bra_combined = bra
    elif bra and cup:
        bra_combined = f"{bra}{cup}"
    elif data.get("bra_cup"):
        bra_combined = str(data.get("bra_cup"))

    raw = {
        "height_cm": data.get("height_cm"),
        "weight_kg": data.get("weight_kg"),
        "bust_cm": data.get("bust_cm"),
        "waist_cm": data.get("waist_cm"),
        "hip_cm": data.get("hip_cm"),
        "bra": bra_combined,
        "cup": cup or data.get("bra_cup"),
        "boobs": boobs,
        "hair_color": data.get("hair_color"),
        "eye_color": data.get("eye_color"),
        "ethnicity": data.get("ethnicity"),
        "nationality": data.get("nationality"),
        "birth_date": data.get("birth_date"),
        "aliases": data.get("aliases") or [],
        "measurements": None,
    }
    return {
        "raw": {**data, "boobs": boobs, "bra_field": bra, "cup_field": cup},
        "normalize_input": raw,
    }


def parse_iafd(html: str) -> dict:
    text = re.sub(r"<[^>]+>", "\n", html)
    text = re.sub(r"\n+", "\n", text)

    def after(label: str) -> str | None:
        m = re.search(rf"{label}\s*\n\s*([^\n]+)", text, re.I)
        return m.group(1).strip() if m else None

    height_t = after("Height")
    weight_t = after("Weight")
    meas = after("Measurements")
    hair = after("Hair Color")
    eyes = after("Eye Color")
    eth = after("Ethnicity")
    nat = after("Nationality")
    bday = after("Birthday")
    aka = after("Performer AKA")

    birth = None
    if bday:
        m = re.search(r"([A-Za-z]+ \d{1,2}, \d{4})", bday)
        birth = m.group(1) if m else bday.split("(")[0].strip()

    raw = {
        "height_cm": parse_height_cm(height_t),
        "height_text": height_t,
        "weight_kg": parse_weight_kg(weight_t),
        "weight_text": weight_t,
        "measurements": meas,
        "hair_color": hair,
        "eye_color": eyes,
        "ethnicity": eth,
        "nationality": nat,
        "birth_date": birth,
        "aliases": [a.strip() for a in re.split(r"[,;]", aka or "") if a.strip()],
        "boobs": None,
    }
    return {
        "raw": {
            "height": height_t,
            "weight": weight_t,
            "measurements": meas,
            "hair": hair,
            "eyes": eyes,
            "aka": aka,
            "birthday": bday,
        },
        "normalize_input": raw,
    }


def _babepedia_fields(html: str) -> dict[str, str]:
    pat = re.compile(
        r'class="label"[^>]*>(.*?)</span>\s*<span class="value"[^>]*>(.*?)</span>',
        re.I | re.S,
    )
    out: dict[str, str] = {}
    for m in pat.finditer(html):
        lab = _strip_tags(m.group(1)).rstrip(":").strip().lower()
        val = _strip_tags(m.group(2))
        if lab and val:
            out[lab] = val
    return out


def parse_babepedia(html: str) -> dict:
    fields = _babepedia_fields(html)
    height_t = fields.get("height")
    weight_t = fields.get("weight")
    meas = fields.get("measurements")
    bra = fields.get("bra/cup size")
    if bra:
        bra = bra.split("show conversions")[0].strip()
    boobs = fields.get("boobs")
    hair = fields.get("hair color")
    eyes = fields.get("eye color")
    body = fields.get("body type")
    eth = fields.get("ethnicity")
    nat = fields.get("nationality")
    born = fields.get("born")

    meas_norm = None
    if meas:
        # "34&ndash;26&ndash;36" may already be decoded by strip
        m = re.search(r"(\d+)\s*[–\-]\s*(\d+)\s*[–\-]\s*(\d+)", meas)
        if m:
            meas_norm = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"

    band, letter = parse_bra(bra)
    raw = {
        "height_cm": parse_height_cm(height_t),
        "weight_kg": parse_weight_kg(weight_t),
        "measurements": meas_norm,
        "bra": bra,
        "cup": letter,
        "bra_band": band,
        "boobs": boobs,
        "hair_color": hair,
        "eye_color": eyes,
        "body_type": body,
        "ethnicity": eth,
        "nationality": nat,
        "birth_date": born,
        "aliases": [],
    }
    aka = fields.get("also known as")
    if aka:
        raw["aliases"] = [a.strip() for a in re.split(r"\s*-\s*", aka) if a.strip()]

    return {
        "raw": {
            "height": height_t,
            "weight": weight_t,
            "measurements": meas,
            "bra": bra,
            "boobs": boobs,
            "hair": hair,
            "eyes": eyes,
        },
        "normalize_input": raw,
    }


def _boobpedia_fields(html: str) -> dict[str, str]:
    """Boobpedia infobox: <td><b>Label</b></td><td>value</td> (entities decoded)."""
    pat = re.compile(
        r"<td[^>]*>\s*<b>\s*(.*?)\s*</b>\s*</td>\s*<td[^>]*>(.*?)</td>",
        re.I | re.S,
    )
    out: dict[str, str] = {}
    for m in pat.finditer(html):
        lab = _strip_tags(m.group(1)).lower()
        # Nested section headers can glue into the label — keep trailing key token
        if "\n" in m.group(1) or "measurements" in lab and lab != "measurements":
            if "measurements" in lab:
                lab = "measurements"
            elif "bra/cup" in lab:
                lab = "bra/cup size"
            elif "also known" in lab:
                lab = "also known as"
        val = _strip_tags(m.group(2))
        if lab and val:
            out[lab] = val
    return out


def parse_boobpedia(html: str) -> dict:
    fields = _boobpedia_fields(html)
    height_t = fields.get("height")
    weight_t = fields.get("weight")
    meas = fields.get("measurements")
    bra = fields.get("bra/cup size")
    boobs = fields.get("boobs")
    hair = fields.get("hair color") or fields.get("hair")
    eyes = fields.get("eye color")
    body = fields.get("body type")
    eth = fields.get("ethnicity")
    nat = fields.get("nationality")
    born = fields.get("born")
    aka = fields.get("also known as")

    meas_norm = None
    if meas:
        m = re.search(r"(\d+)\s*[-–]\s*(\d+)\s*[-–]\s*(\d+)", meas)
        if m:
            meas_norm = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"

    bra_clean = bra.split("(")[0].strip() if bra else None
    raw = {
        "height_cm": parse_height_cm(height_t),
        "weight_kg": parse_weight_kg(weight_t),
        "measurements": meas_norm,
        "bra": bra_clean,
        "boobs": boobs,
        "hair_color": (hair.split()[0] if hair else None),
        "eye_color": eyes,
        "body_type": body,
        "ethnicity": eth,
        "nationality": nat,
        "birth_date": born,
        "aliases": [a.strip() for a in re.split(r"[,;]", aka or "") if a.strip()],
    }
    return {
        "raw": {
            "measurements": meas,
            "bra": bra,
            "boobs": boobs,
            "height": height_t,
            "weight": weight_t,
            "hair": hair,
            "eyes": eyes,
        },
        "normalize_input": raw,
    }


PARSERS = {
    "freeones": parse_freeones,
    "iafd": parse_iafd,
    "babepedia": parse_babepedia,
    "boobpedia": parse_boobpedia,
}


def load_profile(slug: str, atlas_root: Path) -> dict | None:
    path = profile_metadata_path(slug, "CHARACTER_PROFILE.json", atlas_root)
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def run_probe(slug: str, atlas_root: Path) -> dict:
    urls = curated_urls(slug, atlas_root)
    sources: dict[str, Any] = {}
    normalized: dict[str, dict] = {}

    for name, url in urls.items():
        entry: dict = {"url": url, "http_status": None, "error": None}
        try:
            status, html = fetch(url)
            entry["http_status"] = status
            if status != 200:
                entry["error"] = f"http_{status}"
                sources[name] = entry
                continue
            parser = PARSERS.get(name)
            if not parser:
                entry["error"] = "no_parser"
                sources[name] = entry
                continue
            parsed = parser(html, url) if name == "freeones" else parser(html)
            entry["raw_fields"] = parsed["raw"]
            norm = normalize_observation(parsed["normalize_input"])
            entry["normalized"] = norm
            normalized[name] = norm
        except Exception as e:
            entry["error"] = str(e)
        sources[name] = entry

    profile = load_profile(slug, atlas_root)
    conflicts = conflict_matrix(normalized, profile=profile)

    cup_candidates = {
        src: (obs or {}).get("cup_size_class")
        for src, obs in normalized.items()
    }
    if profile:
        cup_candidates["PROFILE"] = (profile.get("physical") or {}).get(
            "cup_size_class"
        )

    return {
        "slug": slug,
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "performer_class": "studio_credited"
        if "iafd" in urls or "freeones" in urls
        else "social_first",
        "character_profile_mutated": False,
        "sources": sources,
        "conflicts": conflicts,
        "cup_size_class_candidates": cup_candidates,
        "notes": [
            "Intake + normalize only — no PROFILE merge",
            "Averages/confidence deferred",
            "Height conflicts are stable-field reporting noise, not eras",
        ],
    }


def write_intake(slug: str, payload: dict, atlas_root: Path) -> tuple[Path, Path]:
    intake = metadata_root(slug, atlas_root) / "intake"
    intake.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_json = intake / f"probe_{stamp}.json"
    out_json.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    lines = [
        f"# Intake probe — `{slug}`",
        "",
        f"When: {payload['captured_at']}",
        f"Class: `{payload.get('performer_class')}`",
        "PROFILE mutated: **no**",
        "",
        "## Sources",
        "",
    ]
    for name, src in (payload.get("sources") or {}).items():
        ok = src.get("http_status") == 200 and not src.get("error")
        lines.append(
            f"- **{name}**: status={src.get('http_status')} "
            f"{'OK' if ok else 'FAIL'} · `{src.get('url')}`"
        )
        if src.get("error"):
            lines.append(f"  - error: `{src['error']}`")
        n = src.get("normalized") or {}
        if n:
            lines.append(
                f"  - norm: height={n.get('height_cm')}cm/{n.get('height_ft_in')}, "
                f"weight={n.get('weight_kg')}kg/{n.get('weight_lb')}lb, "
                f"cup={n.get('cup_letter')} band={n.get('bra_band')} "
                f"implant={n.get('breast_implant')} → `{n.get('cup_size_class')}`"
            )
            raw = src.get("raw_fields") or {}
            if raw:
                lines.append(
                    f"  - raw: height={raw.get('height') or raw.get('height_cm')}, "
                    f"weight={raw.get('weight') or raw.get('weight_kg')}, "
                    f"meas/bra={raw.get('measurements') or raw.get('bra') or raw.get('bra_field')}, "
                    f"boobs={raw.get('boobs')}, hair={raw.get('hair') or raw.get('hair_color')}"
                )
    lines += ["", "## cup_size_class candidates", ""]
    for k, v in (payload.get("cup_size_class_candidates") or {}).items():
        lines.append(f"- {k}: `{v}`")
    lines += ["", "## Conflicts", ""]
    for c in payload.get("conflicts") or []:
        lines.append(
            f"- **{c['field']}** ({c.get('stability')}): `{c.get('values')}`"
        )
    if not payload.get("conflicts"):
        lines.append("- none")
    lines += ["", "## Aliases", ""]
    alias_rows = 0
    for name, src in (payload.get("sources") or {}).items():
        aliases = ((src.get("normalized") or {}).get("aliases")) or []
        if not aliases:
            continue
        alias_rows += 1
        lines.append(
            f"- **{name}** `{src.get('url') or ''}`: "
            + ", ".join(str(a) for a in aliases)
        )
    if not alias_rows:
        lines.append("- none recorded in this probe")
    lines += [
        "",
        "Profile `aliases` are not cleared for record merge or "
        "training-image selection until reviewed against this list.",
        "",
        "## Cross-source snapshot",
        "",
        "Teaching-case sample numbers are not this slug's evidence. "
        "See ATLAS.md § Worked example — `peta_jensen`.",
        "",
        "## Policy",
        "",
        "- Null-fill: Tier-1 preferred, else Tier-2 structured",
        "- Non-null PROFILE + disagree → keep PROFILE until human review",
        "- Height = stable (no eras); weight/cup/hair/implant may get eras later",
        "- Bridge only via normalized lowercase `cup_size_class` "
        "(e.g. `f cup enhanced` → Huge Breasts + Enhanced Breasts)",
        "- Averages / confidence / Jev: deferred",
        "- SEO bio farms / affiliate spam / VLM cup invent: reject",
        "",
    ]
    out_md = intake / "INTAKE.md"
    out_md.write_text("\n".join(lines), encoding="utf-8")
    return out_json, out_md


def _slugs_from_cohort(path: Path, *, limit: int | None, include_fixtures: bool) -> list[str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    slugs = [m["slug"] for m in (data.get("members") or []) if m.get("slug")]
    if include_fixtures:
        for f in data.get("fixtures") or []:
            s = f.get("slug")
            if s and s not in slugs:
                slugs.append(s)
    if limit is not None:
        slugs = slugs[: max(0, limit)]
    return slugs


def _probe_one(slug: str, atlas_root: Path) -> dict:
    payload = run_probe(slug, atlas_root)
    out_json, out_md = write_intake(slug, payload, atlas_root)
    RUNS.mkdir(parents=True, exist_ok=True)
    run_copy = RUNS / (
        f"atlas_probe_{slug}_"
        f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json"
    )
    run_copy.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Wrote {out_json}")
    print(f"Wrote {out_md}")
    print(f"Wrote {run_copy}")
    print(f"Conflicts: {len(payload.get('conflicts') or [])}")
    print(f"Cup candidates: {payload.get('cup_size_class_candidates')}")
    return payload


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--slug", default="peta_jensen")
    ap.add_argument(
        "--cohort",
        type=Path,
        default=None,
        help="Intake cohort JSON (e.g. Atlas _intake_cohorts/top100_freeones_rank.json)",
    )
    ap.add_argument(
        "--limit",
        type=int,
        default=None,
        help="With --cohort, only probe first N members (fixtures still appended unless --no-fixtures)",
    )
    ap.add_argument(
        "--no-fixtures",
        action="store_true",
        help="With --cohort, skip fixture slugs (peta_jensen / addison_ivy)",
    )
    ap.add_argument("--atlas-root", type=Path, default=ATLAS_ROOT)
    args = ap.parse_args()

    if args.cohort:
        slugs = _slugs_from_cohort(
            args.cohort,
            limit=args.limit,
            include_fixtures=not args.no_fixtures,
        )
        if not slugs:
            print("No slugs in cohort", file=sys.stderr)
            return 1
        summary = []
        for slug in slugs:
            print(f"\n=== {slug} ===")
            try:
                payload = _probe_one(slug, args.atlas_root)
                summary.append(
                    {
                        "slug": slug,
                        "ok": True,
                        "conflicts": len(payload.get("conflicts") or []),
                        "cups": payload.get("cup_size_class_candidates"),
                    }
                )
            except Exception as e:
                print(f"FAIL {slug}: {e}", file=sys.stderr)
                summary.append({"slug": slug, "ok": False, "error": str(e)})
        RUNS.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        batch = RUNS / f"atlas_probe_cohort_{stamp}.json"
        batch.write_text(json.dumps({"cohort": str(args.cohort), "results": summary}, indent=2), encoding="utf-8")
        print(f"\nBatch summary: {batch}")
        print(f"OK: {sum(1 for r in summary if r.get('ok'))}/{len(summary)}")
        return 0 if all(r.get("ok") for r in summary) else 2

    _probe_one(args.slug, args.atlas_root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
