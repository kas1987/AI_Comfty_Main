#!/usr/bin/env python3
"""Pull the scraped-intake folder for one Atlas slug.

Writes metadata/New Process/Scraped Intake beside the Kay Lovely capture:
one raw JSON and a short markdown note per source, a field list, and a ledger.
Does not write CHARACTER_PROFILE.json and does not copy film catalogs.

    python scripts/scraped_intake.py --slug kayden_kross
"""
from __future__ import annotations

import argparse
import hashlib
import html as html_lib
import json
import re
import sqlite3
import sys
import urllib.request
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

_PIPELINE = Path(__file__).resolve().parents[1]
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))
if str(_PIPELINE / "scripts") not in sys.path:
    sys.path.insert(0, str(_PIPELINE / "scripts"))

from comfyui_harness.atlas_profile_paths import metadata_root  # noqa: E402
from comfyui_harness.meta_normalize import normalize_observation  # noqa: E402
from atlas_source_probe import (  # noqa: E402
    UA,
    _strip_tags,
    fetch,
    parse_babepedia,
    parse_boobpedia,
    parse_freeones,
    parse_iafd,
)

ATLAS_ROOT = Path(r"D:\.101_Persona_Metadata_Atlas")
MODELS_DB = Path(r"D:\.000_AI\models.db")
INTAKE_DATE = date.today().isoformat()
CM_PER_IN = 2.54

SOURCE_ORDER = (
    "freeones",
    "babepedia",
    "boobpedia",
    "iafd",
    "adultfilmdatabase",
    "wikidata",
)
FOLDERS = {
    "freeones": ("Freeones", "01_freeones_bio"),
    "babepedia": ("Babepedia", "01_babepedia_babe"),
    "boobpedia": ("Boobpedia", "01_boobpedia"),
    "iafd": ("IAFD", "01_iafd"),
    "adultfilmdatabase": ("Adult Film Database", "01_adultfilmdatabase"),
    "wikidata": ("Wikidata", "01_wikidata"),
}
VOTE_FIELDS = (
    "identity.name",
    "life.birth_date",
    "origin.birthplace",
    "origin.nationality",
    "body.ethnicity",
    "body.height_cm",
    "body.weight_kg",
    "body.bust_in",
    "body.waist_in",
    "body.hip_in",
    "body.bra_band",
    "body.bra_cup",
    "body.boobs",
    "body.hair_color",
    "body.eye_color",
    "career.start_year",
    "career.end_year",
    "career.status",
)
TOLERANCE = {
    "body.height_cm": 3.0,
    "body.weight_kg": 3.0,
    "body.bust_in": 2.0,
    "body.waist_in": 2.0,
    "body.hip_in": 2.0,
}


def display_name(slug: str) -> str:
    return slug.replace("_", " ").title()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def fetch_identity(url: str, timeout: float = 40.0) -> tuple[int, str]:
    """FreeOnes answers with brotli. Ask for an uncompressed body."""
    req = urllib.request.Request(
        url,
        headers={"User-Agent": UA, "Accept-Encoding": "identity"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return int(resp.status), resp.read().decode("utf-8", errors="replace")


def page_title(html: str) -> str | None:
    match = re.search(r"<title>(.*?)</title>", html, re.I | re.S)
    if not match:
        return None
    return _strip_tags(match.group(1))


def babepedia_url(slug: str, name: str) -> str:
    if MODELS_DB.is_file():
        conn = sqlite3.connect(MODELS_DB)
        row = conn.execute(
            "select source_url from models where model_slug = ?",
            (slug,),
        ).fetchone()
        conn.close()
        if row and row[0] and "babepedia.com/babe/" in row[0]:
            return row[0]
    title = name.replace(" ", "_")
    return f"https://www.babepedia.com/babe/{title}"


def wikidata_search(name: str) -> str | None:
    url = (
        "https://www.wikidata.org/w/api.php?action=wbsearchentities"
        f"&search={urllib.request.quote(name)}&language=en&format=json&limit=5"
    )
    status, body = fetch(url)
    if status != 200:
        return None
    hits = json.loads(body).get("search") or []
    for hit in hits:
        label = ((hit.get("label") or "") if isinstance(hit.get("label"), str) else "")
        if not label:
            label = ((hit.get("display") or {}).get("label") or {}).get("value") or ""
        if label.lower() == name.lower():
            return hit.get("id")
    return hits[0].get("id") if hits else None


def wikidata_entity(qid: str) -> dict:
    url = (
        "https://www.wikidata.org/w/api.php?action=wbgetentities"
        f"&ids={qid}&props=labels|descriptions|aliases|claims&languages=en&format=json"
    )
    status, body = 0, ""
    for attempt in range(3):
        status, body = fetch(url)
        if status != 429:
            break
        import time
        time.sleep(2 + attempt * 3)
    if status != 200:
        raise RuntimeError(f"wikidata {qid} http_{status}")
    return json.loads(body)["entities"][qid]


def _snak_value(snak: dict) -> Any:
    data = (snak or {}).get("datavalue") or {}
    value = data.get("value")
    if isinstance(value, dict) and "time" in value:
        return str(value["time"])[:11].lstrip("+")
    if isinstance(value, dict) and "id" in value:
        return value["id"]
    if isinstance(value, dict) and "amount" in value:
        return value
    if isinstance(value, str):
        return value
    return value


def wikidata_labels(qids: list[str]) -> dict[str, str]:
    if not qids:
        return {}
    labels: dict[str, str] = {}
    unique = list(dict.fromkeys(qids))
    for start in range(0, len(unique), 40):
        chunk = "|".join(unique[start : start + 40])
        url = (
            "https://www.wikidata.org/w/api.php?action=wbgetentities"
            f"&ids={chunk}&props=labels&languages=en&format=json"
        )
        status, body = fetch(url)
        if status != 200:
            continue
        entities = json.loads(body).get("entities") or {}
        for qid, entity in entities.items():
            labels[qid] = ((entity.get("labels") or {}).get("en") or {}).get("value") or qid
    return labels


def parse_wikidata(name: str) -> dict:
    qid = wikidata_search(name)
    if not qid:
        raise RuntimeError(f"wikidata search missed {name}")
    entity = wikidata_entity(qid)
    claims = entity.get("claims") or {}
    wanted = {
        "P21": "sex_or_gender",
        "P19": "place_of_birth",
        "P27": "country_of_citizenship",
        "P106": "occupation",
        "P172": "ethnicity",
        "P1340": "eye_color",
        "P1884": "hair_color",
        "P569": "date_of_birth",
        "P570": "date_of_death",
        "P2048": "height",
        "P2067": "mass",
        "P2031": "work_period_start",
        "P2032": "work_period_end",
        "P2002": "twitter",
        "P2003": "instagram",
        "P345": "imdb",
        "P856": "website",
    }
    pending: list[str] = []
    raw_claims: list[dict] = []
    for prop, label in wanted.items():
        for claim in claims.get(prop) or []:
            value = _snak_value(claim.get("mainsnak") or {})
            raw_claims.append({"property": prop, "property_label": label, "value": value})
            if isinstance(value, str) and value.startswith("Q"):
                pending.append(value)
    labels = wikidata_labels(pending)
    resolved = []
    for row in raw_claims:
        value = row["value"]
        if isinstance(value, str) and value.startswith("Q"):
            row = {**row, "value_label": labels.get(value, value)}
        elif isinstance(value, dict) and "amount" in value:
            amount = float(value["amount"])
            unit = value.get("unit") or ""
            if unit.endswith("Q11573"):
                row = {**row, "value_label": f"{amount:g} cm"}
            elif unit.endswith("Q11570"):
                row = {**row, "value_label": f"{amount:g} kg"}
            else:
                row = {**row, "value_label": f"{amount:g}"}
        resolved.append(row)

    def first(prop: str) -> dict | None:
        for row in resolved:
            if row["property"] == prop:
                return row
        return None

    height = first("P2048")
    mass = first("P2067")
    height_cm = None
    if height and isinstance(height["value"], dict):
        amount = float(height["value"]["amount"])
        unit = height["value"].get("unit") or ""
        height_cm = amount * 100 if unit.endswith("Q11574") else amount
    weight_kg = None
    if mass and isinstance(mass["value"], dict):
        weight_kg = float(mass["value"]["amount"])
    birth = first("P569")
    start = first("P2031")
    end = first("P2032")
    return {
        "entity": qid,
        "source": f"https://www.wikidata.org/wiki/{qid}",
        "label": ((entity.get("labels") or {}).get("en") or {}).get("value"),
        "description": ((entity.get("descriptions") or {}).get("en") or {}).get("value"),
        "aliases": [
            item.get("value")
            for item in ((entity.get("aliases") or {}).get("en") or [])
            if item.get("value")
        ],
        "claims": resolved,
        "normalize_input": {
            "height_cm": height_cm,
            "weight_kg": weight_kg,
            "birth_date": (birth or {}).get("value"),
            "nationality": (first("P27") or {}).get("value_label"),
            "ethnicity": (first("P172") or {}).get("value_label"),
            "hair_color": (first("P1884") or {}).get("value_label"),
            "eye_color": (first("P1340") or {}).get("value_label"),
            "aliases": [],
        },
        "extra": {
            "identity.name": ((entity.get("labels") or {}).get("en") or {}).get("value"),
            "origin.birthplace": (first("P19") or {}).get("value_label"),
            "career.start_year": year_of((start or {}).get("value")),
            "career.end_year": year_of((end or {}).get("value")),
            "identity.gender": (first("P21") or {}).get("value_label"),
        },
    }


def iso_date(value: Any) -> str | None:
    if value in (None, ""):
        return None
    text = html_lib.unescape(str(value)).replace("\xa0", " ")
    text = re.sub(r"\s+", " ", text)
    exact = re.search(r"(19|20)\d{2}-\d{2}-\d{2}", text)
    if exact:
        return exact.group(0)
    months = {
        name: index
        for index, name in enumerate(
            (
                "january", "february", "march", "april", "may", "june",
                "july", "august", "september", "october", "november", "december",
            ),
            start=1,
        )
    }
    month_first = re.search(
        r"([A-Za-z]+)\s+(\d{1,2})(?:st|nd|rd|th)?\s*,?\s*((19|20)\d{2})",
        text,
    )
    day_first = re.search(
        r"(\d{1,2})(?:st|nd|rd|th)?\s+of\s+([A-Za-z]+)\s+((19|20)\d{2})",
        text,
    )
    if month_first and month_first.group(1).lower() in months:
        return f"{month_first.group(3)}-{months[month_first.group(1).lower()]:02d}-{int(month_first.group(2)):02d}"
    if day_first and day_first.group(2).lower() in months:
        return f"{day_first.group(3)}-{months[day_first.group(2).lower()]:02d}-{int(day_first.group(1)):02d}"
    year = re.search(r"(19|20)\d{2}", text)
    return year.group(0) if year else None


def clean_place(value: Any) -> str | None:
    if value in (None, ""):
        return None
    text = html_lib.unescape(str(value)).replace("\xa0", " ")
    text = re.sub(r"\s*\(#\d+\)", "", text)
    text = re.sub(r"\s+", " ", text).strip(" ,")
    if not text or text.lower().startswith("no data"):
        return None
    if re.search(r"(19|20)\d{2}", text):
        tail = re.split(r"\]\s*", text)[-1].strip(" ,")
        if not tail or re.search(r"(19|20)\d{2}", tail):
            return None
        text = tail
    text = re.sub(r"\b[A-Z]{2}\s*-\s*", "", text)
    text = re.sub(r"\s*,\s*", ", ", text)
    text = re.sub(r"\s+", " ", text).strip(" ,")
    return text or None


def year_of(value: Any) -> int | None:
    if value is None:
        return None
    match = re.search(r"(19|20)\d{2}", str(value))
    return int(match.group(0)) if match else None


def iafd_url(name: str) -> str | None:
    query = urllib.request.quote(name)
    status, html = fetch(
        "https://www.iafd.com/results.asp?searchtype=comprehensive&searchstring=" + query.replace("%20", "+")
    )
    if status != 200:
        return None
    for match in re.finditer(r'href="([^"]*person\.rme[^"]*)"[^>]*>([^<]+)', html, re.I):
        label = _strip_tags(match.group(2))
        if label.lower() == name.lower():
            href = match.group(1)
            if href.startswith("/"):
                href = "https://www.iafd.com" + href
            return href.split("/gender=")[0]
    return None


def find_afdb(html_blobs: list[str], name: str) -> str | None:
    for html in html_blobs:
        match = re.search(
            r"https?://www\.adultfilmdatabase\.com/actor(?:\.cfm\?actorid=\d+|/[a-z0-9\-]+-\d+)/?",
            html,
            re.I,
        )
        if match:
            return match.group(0)
    slug = name.lower().replace(" ", "-")
    for candidate in (
        f"https://www.adultfilmdatabase.com/actor/{slug}/",
        f"https://www.adultfilmdatabase.com/actor.cfm?name={urllib.request.quote(name)}",
    ):
        try:
            status, html = fetch(candidate)
        except Exception:
            continue
        if status == 200 and name.lower() in _strip_tags(html).lower() and "page not found" not in html.lower():
            return candidate
    return None


def years_from_text(text: str | None) -> tuple[int | None, int | None]:
    if not text:
        return None, None
    match = re.search(r"(19|20)\d{2}\s*[-–]\s*((19|20)\d{2}|present)", text, re.I)
    if not match:
        return year_of(text), None
    start = int(match.group(0)[:4])
    end_token = match.group(2)
    end = None if end_token.lower() == "present" else int(end_token)
    return start, end


def claims_from_parsed(name: str, parsed: dict, extra: dict | None = None) -> dict[str, Any]:
    norm = normalize_observation(parsed.get("normalize_input") or {})
    extra = extra or {}
    start_year = extra.get("career.start_year")
    end_year = extra.get("career.end_year")
    if extra.get("years_active") and start_year is None:
        parsed_start, parsed_end = years_from_text(extra.get("years_active"))
        start_year = parsed_start
        if end_year is None:
            end_year = parsed_end
    height = norm.get("height_cm")
    weight = norm.get("weight_kg")
    implant = norm.get("breast_implant")
    boobs = None
    if implant is True:
        boobs = "enhanced"
    elif implant is False:
        boobs = "natural"
    if end_year == date.today().year:
        end_year = None
        status = extra.get("career.status") or "Active"
    else:
        status = extra.get("career.status")
    row = {
        "identity.name": extra.get("identity.name") or name,
        "life.birth_date": iso_date(norm.get("birth_date")),
        "origin.birthplace": clean_place(extra.get("birthplace") or extra.get("origin.birthplace")),
        "origin.nationality": norm.get("nationality"),
        "body.ethnicity": norm.get("ethnicity"),
        "body.height_cm": None if height is None else round(float(height), 1),
        "body.weight_kg": None if weight is None else round(float(weight), 1),
        "body.bust_in": norm.get("bust_in"),
        "body.waist_in": norm.get("waist_in"),
        "body.hip_in": norm.get("hip_in"),
        "body.bra_band": norm.get("bra_band"),
        "body.bra_cup": norm.get("cup_letter"),
        "body.boobs": boobs,
        "body.hair_color": norm.get("hair_color"),
        "body.eye_color": norm.get("eye_color"),
        "career.start_year": start_year,
        "career.end_year": end_year,
        "career.status": status,
    }
    return {"normalized": norm, "claims": {key: value for key, value in row.items() if value not in (None, "")}}


def markdown_for(source: str, record: dict) -> str:
    lines = [
        f"# {source} — {record.get('subject')}",
        "",
        f"Intake date: {record['intake_date']}",
        f"Source: {record['source']}",
        "",
        "Structured fields captured from the page. Film catalogs are not copied.",
        "",
        "| Field | Value |",
        "|---|---|",
    ]
    claims = record.get("claims") or {}
    for key in VOTE_FIELDS:
        if key in claims:
            lines.append(f"| {key} | {claims[key]} |")
    lines.append("")
    return "\n".join(lines)


def same_number(left: Any, right: Any, tolerance: float) -> bool:
    try:
        return abs(float(left) - float(right)) <= tolerance
    except (TypeError, ValueError):
        return False


def vote(field: str, ballots: list[tuple[str, Any]]) -> dict:
    present = [(source, value) for source, value in ballots if value not in (None, "")]
    if not present:
        return {"field": field, "result": None, "reason": "no votes", "votes": []}
    tolerance = TOLERANCE.get(field)
    clusters: list[dict] = []
    for source, value in present:
        placed = False
        if tolerance is not None:
            for cluster in clusters:
                if same_number(cluster["value"], value, tolerance):
                    cluster["sources"].append(source)
                    placed = True
                    break
        if not placed and field == "life.birth_date":
            text = str(value)
            for cluster in clusters:
                other = str(cluster["value"])
                if text.startswith(other) or other.startswith(text):
                    if len(text) > len(other):
                        cluster["value"] = value
                        cluster["key"] = text
                    cluster["sources"].append(source)
                    placed = True
                    break
        if not placed:
            key = str(value).lower() if isinstance(value, str) else value
            match = next((cluster for cluster in clusters if cluster["key"] == key), None)
            if match:
                match["sources"].append(source)
            else:
                clusters.append({"key": key, "value": value, "sources": [source]})
    clusters.sort(key=lambda cluster: len(cluster["sources"]), reverse=True)
    top = clusters[0]
    tied = [cluster for cluster in clusters if len(cluster["sources"]) == len(top["sources"])]
    resolved = top["value"] if len(tied) == 1 else None
    reason = "mode" if resolved is not None else "tie"
    if len(clusters) == 1:
        reason = "unanimous" if tolerance is None else "stabilized"
    return {
        "field": field,
        "result": resolved,
        "reason": reason,
        "votes": [
            {"value": cluster["value"], "sources": cluster["sources"]}
            for cluster in clusters
        ],
    }


def write_ledger(folder: Path, subject: str, records: list[dict]) -> None:
    ledger = folder / "Ledger"
    ledger.mkdir(parents=True, exist_ok=True)
    raw_lines = []
    norm_lines = []
    ballots: dict[str, list[tuple[str, Any]]] = {field: [] for field in VOTE_FIELDS}
    for record in records:
        path = Path(record["raw_path"])
        raw_lines.append(json.dumps({
            "source": record["source_key"],
            "path": str(path),
            "bytes": path.stat().st_size,
            "sha256": sha256(path),
        }))
        claims = record["claims"]
        norm_lines.append(json.dumps({"source": record["source_key"], "claims": claims}))
        for field in VOTE_FIELDS:
            ballots[field].append((record["source_key"], claims.get(field)))
    (ledger / "raw_probe.jsonl").write_text("\n".join(raw_lines) + "\n", encoding="utf-8")
    (ledger / "normalized_probe.jsonl").write_text("\n".join(norm_lines) + "\n", encoding="utf-8")
    decisions = [vote(field, ballots[field]) for field in VOTE_FIELDS]
    merge = {
        "subject": subject,
        "intake_date": INTAKE_DATE,
        "character_profile_mutated": False,
        "decisions": decisions,
    }
    (ledger / "consensus_merge.json").write_text(json.dumps(merge, indent=2), encoding="utf-8")
    canonical = {
        "subject": subject,
        "intake_date": INTAKE_DATE,
        "fields": {row["field"]: row["result"] for row in decisions if row["result"] is not None},
    }
    (ledger / "canonical_view.json").write_text(json.dumps(canonical, indent=2), encoding="utf-8")
    lines = [
        f"# Intake ledger — {subject}",
        "",
        f"Intake date: {INTAKE_DATE}",
        "",
        "The scrape stays in this folder. Face embeddings, image intake, and ComfyUI do not read these files. CHARACTER_PROFILE.json was not written.",
        "",
        "A stable or mutable field uses the most common value. Measures within the Kay Lovely tolerances collapse first: height 3 cm, weight 3 kg, bust waist and hip 2 inches. A tie stays empty. A career end equal to the intake year is an open date, so the status stays Active.",
        "",
        "| Field | Result | Vote |",
        "|---|---|---|",
    ]
    for row in decisions:
        if row["result"] is None:
            continue
        votes = "; ".join(
            f"{item['value']} ({', '.join(item['sources'])})" for item in row["votes"]
        )
        lines.append(f"| {row['field']} | {row['result']} | {row['reason']}: {votes} |")
    lines += ["", "## Left empty", ""]
    empty = [row for row in decisions if row["result"] is None]
    if not empty:
        lines.append("Every voted field resolved.")
    for row in empty:
        lines.append(f"- {row['field']}: {row['reason']}")
    lines.append("")
    (ledger / "LEDGER.md").write_text("\n".join(lines), encoding="utf-8")


def field_list(subject: str, records: list[dict]) -> str:
    lines = [
        f"# Field list by source — {subject}",
        "",
        f"Intake date: {INTAKE_DATE}",
        "",
        "Each scraped page is mapped onto the same slot names. This file does not choose a winning value.",
        "",
    ]
    for record in records:
        lines.append(f"## {record['source_key']}")
        lines.append("")
        lines.append(f"Source: `{record['source']}`")
        lines.append("")
        lines.append("| Field | Value |")
        lines.append("|---|---|")
        for key, value in (record.get("claims") or {}).items():
            lines.append(f"| {key} | {value} |")
        lines.append("")
    return "\n".join(lines)


def capture_html_source(source_key: str, url: str, html: str, subject: str, parsed: dict, extra: dict | None = None) -> dict:
    packed = claims_from_parsed(subject, parsed, extra)
    title = page_title(html)
    record = {
        "intake_date": INTAKE_DATE,
        "subject": subject,
        "source_key": source_key,
        "source": url,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "page_title": title,
        "parsed_raw": parsed.get("raw"),
        "normalize_input": parsed.get("normalize_input"),
        "normalized": packed["normalized"],
        "claims": packed["claims"],
        "extra": extra or {},
    }
    return record


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--slug", required=True)
    parser.add_argument("--atlas-root", type=Path, default=ATLAS_ROOT)
    args = parser.parse_args()
    subject = display_name(args.slug)
    out = metadata_root(args.slug, args.atlas_root) / "New Process" / "Scraped Intake"
    out.mkdir(parents=True, exist_ok=True)

    urls: dict[str, str] = {
        "babepedia": babepedia_url(args.slug, subject),
        "boobpedia": f"https://www.boobpedia.com/boobs/{subject.replace(' ', '_')}",
        "freeones": f"https://www.freeones.com/{args.slug.replace('_', '-')}/bio",
    }
    iafd = iafd_url(subject)
    if iafd:
        urls["iafd"] = iafd

    html_by_source: dict[str, str] = {}
    records: list[dict] = []

    def store(source_key: str, url: str, html: str, parsed: dict, extra: dict | None = None) -> None:
        record = capture_html_source(source_key, url, html, subject, parsed, extra)
        folder_name, stem = FOLDERS[source_key]
        dest = out / folder_name
        dest.mkdir(parents=True, exist_ok=True)
        raw_path = dest / f"{stem}.raw.json"
        raw_path.write_text(json.dumps(record, indent=2), encoding="utf-8")
        (dest / f"{stem}.md").write_text(markdown_for(source_key, record), encoding="utf-8")
        record["raw_path"] = str(raw_path)
        records.append(record)
        print(f"{source_key}: {len(record['claims'])} fields <- {url}")

    for source_key in ("babepedia", "boobpedia"):
        url = urls[source_key]
        status, html = fetch(url)
        html_by_source[source_key] = html
        if status != 200 or subject.lower() not in _strip_tags(html).lower():
            print(f"{source_key}: skipped status={status} url={url}")
            continue
        parsed = parse_babepedia(html) if source_key == "babepedia" else parse_boobpedia(html)
        fields = {}
        if source_key == "babepedia":
            from atlas_source_probe import _babepedia_fields
            fields = _babepedia_fields(html)
        else:
            from atlas_source_probe import _boobpedia_fields
            fields = _boobpedia_fields(html)
        start, end = years_from_text(fields.get("years active"))
        extra = {
            "birthplace": fields.get("birthplace") or fields.get("born"),
            "years_active": fields.get("years active"),
            "career.start_year": start,
            "career.end_year": end,
        }
        if source_key == "babepedia":
            extra["birthplace"] = fields.get("birthplace")
        store(source_key, url, html, parsed, extra)

    afdb = find_afdb(list(html_by_source.values()), subject)
    if afdb:
        urls["adultfilmdatabase"] = afdb
        status, html = fetch(afdb)
        if status == 200:
            text = _strip_tags(html)
            store(
                "adultfilmdatabase",
                afdb,
                html,
                {"raw": {"page_text_excerpt": text[:500]}, "normalize_input": {}},
                {"identity.name": subject},
            )

    status, html = fetch_identity(urls["freeones"])
    if status == 200 and "personal information" in html.lower():
        parsed = parse_freeones(html, urls["freeones"])
        from atlas_source_probe import _fo_labeled
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(html, "html.parser")
        extra = {
            "birthplace": _fo_labeled(soup, "Place of birth"),
            "career.start_year": year_of(_fo_labeled(soup, "Career start")),
            "career.end_year": year_of(_fo_labeled(soup, "Career end")),
            "career.status": _fo_labeled(soup, "Career status"),
        }
        store("freeones", urls["freeones"], html, parsed, extra)
    else:
        print(f"freeones: skipped status={status}")

    if "iafd" in urls:
        status, html = fetch(urls["iafd"])
        if status == 200:
            parsed = parse_iafd(html)
            text = re.sub(r"<[^>]+>", "\n", html)
            text = re.sub(r"\n+", "\n", text)

            def after(label: str) -> str | None:
                match = re.search(rf"{label}\s*\n\s*([^\n]+)", text, re.I)
                return match.group(1).strip() if match else None

            start, end = years_from_text(after("Years Active"))
            extra = {
                "birthplace": after("Birthplace"),
                "years_active": after("Years Active"),
                "career.start_year": start,
                "career.end_year": end,
            }
            store("iafd", urls["iafd"], html, parsed, extra)

    try:
        wiki = parse_wikidata(subject)
    except RuntimeError as exc:
        print(f"wikidata: skipped {exc}")
        wiki = None
    if wiki is not None:
        packed = claims_from_parsed(subject, {"normalize_input": wiki["normalize_input"]}, wiki["extra"])
        record = {
            "intake_date": INTAKE_DATE,
            "subject": subject,
            "source_key": "wikidata",
            "source": wiki["source"],
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "page_title": wiki["label"],
            "entity": wiki["entity"],
            "description": wiki["description"],
            "aliases": wiki["aliases"],
            "claims_raw": wiki["claims"],
            "normalized": packed["normalized"],
            "claims": packed["claims"],
        }
        folder_name, stem = FOLDERS["wikidata"]
        dest = out / folder_name
        dest.mkdir(parents=True, exist_ok=True)
        raw_path = dest / f"{stem}.raw.json"
        raw_path.write_text(json.dumps(record, indent=2), encoding="utf-8")
        (dest / f"{stem}.md").write_text(markdown_for("wikidata", record), encoding="utf-8")
        record["raw_path"] = str(raw_path)
        records.append(record)
        print(f"wikidata: {len(record['claims'])} fields <- {wiki['source']}")

    ordered = sorted(records, key=lambda row: SOURCE_ORDER.index(row["source_key"]))
    field_dir = out / "Field List"
    field_dir.mkdir(parents=True, exist_ok=True)
    (field_dir / "01_fields_by_source.md").write_text(field_list(subject, ordered), encoding="utf-8")
    write_ledger(out, subject, ordered)
    timeline = {
        "intake_date": INTAKE_DATE,
        "subject": subject,
        "slug": args.slug,
        "record": "career_timeline",
        "source": "years printed by the scraped pages on the intake date",
        "quotes": [
            {
                "source": row["source_key"],
                "start": (row.get("claims") or {}).get("career.start_year"),
                "end": (row.get("claims") or {}).get("career.end_year"),
                "status": (row.get("claims") or {}).get("career.status"),
            }
            for row in ordered
        ],
    }
    career = out / "Career Timeline"
    career.mkdir(parents=True, exist_ok=True)
    (career / "02_career_timeline.raw.json").write_text(json.dumps(timeline, indent=2), encoding="utf-8")
    (career / "02_career_timeline.md").write_text(
        "\n".join([
            f"# Career timeline — {subject}",
            "",
            "Years below are the ones printed on the scraped pages. This note does not add milestones that a page did not print.",
            "",
            "| Source | Start | End | Status |",
            "|---|---|---|---|",
            *[
                f"| {item['source']} | {item['start']} | {item['end']} | {item['status']} |"
                for item in timeline["quotes"]
            ],
            "",
        ]),
        encoding="utf-8",
    )
    print(f"Wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
