"""Eporner API v2 client and profile downloader.

Official metadata API (no API key):
  https://www.eporner.com/api/v2/
  GET /api/v2/video/search/
  GET /api/v2/video/id/
  GET /api/v2/video/removed/

v2 returns title, keywords, page URL, and embed URL. It does not return a
file URL. The embed page named by ``embed`` carries ``EP.video.player.hash``.
The same hash the site player sends to ``/xhr/video/{id}`` yields the MP4
sources. yt-dlp 2026.08.19 fails on the watch page (``Unable to extract hash``)
because that hash now lives on the embed document.

Finished files land at:
  E:\\.40_Library\\Atlas_Vids\\profiles\\Active\\{slug}\\sources\\video\\source\\
  EPORNER.COM - [{id}] {title} ({height}).mp4

Search notes land at:
  E:\\.40_Library\\Atlas_Vids\\profiles\\Active\\{slug}\\sources\\video\\eporner_index.json

Profile folders live in Active or Non-Active. A folder still sitting on
profiles\\{slug} is resolved there too.

Usage (from D:\\.000_AI\\.70_NSFW_Pipeline):
  python scripts/eporner_api.py search --query "Kira Queen" --per-page 5
  python scripts/eporner_api.py id 19KqDrvdxOF
  python scripts/eporner_api.py download --slug kira_queen --id 19KqDrvdxOF
  python scripts/eporner_api.py download --slug alina_lopez --limit 3 --min-height 1080
  python scripts/eporner_api.py download --slug kira_queen --keywords --limit 5
  python scripts/eporner_api.py self-test
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

API_ROOT = "https://www.eporner.com/api/v2/video"
SITE = "https://www.eporner.com"
PROFILES = Path(r"E:\.40_Library\Atlas_Vids\profiles")
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

ORDERS = {
    "latest",
    "longest",
    "shortest",
    "top-rated",
    "most-popular",
    "top-weekly",
    "top-monthly",
}
THUMB_SIZES = {"small", "medium", "big"}

# Skip rows whose title or keywords state an age under 18.
_MINOR_RE = re.compile(
    r"\b("
    r"underage|pre-?teen|lolicon|loli|child|"
    r"1[0-7]\s*(?:yo|y\.o\.?|years?\s*old)"
    r")\b",
    re.I,
)
_HASH_RE = re.compile(
    r"EP\.video\.player\.hash\s*=\s*['\"]([0-9a-fA-F]{32})['\"]"
)
_ILLEGAL = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def _encode_base36(num: int) -> str:
    table = "0123456789abcdefghijklmnopqrstuvwxyz"
    if num == 0:
        return "0"
    out = []
    while num:
        num, rem = divmod(num, 36)
        out.append(table[rem])
    return "".join(reversed(out))


def player_hash(hex_hash: str) -> str:
    """Site player hash: four 8-hex chunks, each written in base 36.

    Matches the transform yt-dlp used (``encode_base_n(..., 36)``).
    """
    if len(hex_hash) != 32 or any(c not in "0123456789abcdefABCDEF" for c in hex_hash):
        raise ValueError(f"player hash must be 32 hex chars, got {hex_hash!r}")
    return "".join(
        _encode_base36(int(hex_hash[i : i + 8], 16)) for i in range(0, 32, 8)
    )


def _get(url: str, *, referer: str | None = None, timeout: int = 30) -> bytes:
    headers = {"User-Agent": UA, "Accept": "*/*"}
    if referer:
        headers["Referer"] = referer
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read()
    except urllib.error.HTTPError as exc:
        body = exc.read(400).decode("utf-8", "replace")
        raise RuntimeError(f"HTTP {exc.code} for {url}: {body}") from exc


def _get_json(url: str, **kw) -> object:
    raw = _get(url, **kw)
    try:
        return json.loads(raw.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"non-JSON from {url}: {raw[:180]!r}") from exc


def search(
    query: str,
    *,
    page: int = 1,
    per_page: int = 30,
    order: str = "latest",
    gay: int = 0,
    lq: int = 1,
    thumbsize: str = "medium",
) -> dict:
    """GET /api/v2/video/search/. ``query`` may be ``all``."""
    if not 1 <= per_page <= 1000:
        raise ValueError("per_page must be 1..1000")
    if page < 1:
        raise ValueError("page must be >= 1")
    if order not in ORDERS:
        raise ValueError(f"order must be one of {sorted(ORDERS)}")
    if gay not in (0, 1, 2) or lq not in (0, 1, 2):
        raise ValueError("gay and lq must be 0, 1, or 2")
    if thumbsize not in THUMB_SIZES:
        raise ValueError(f"thumbsize must be one of {sorted(THUMB_SIZES)}")
    params = {
        "query": query,
        "per_page": str(per_page),
        "page": str(page),
        "thumbsize": thumbsize,
        "order": order,
        "gay": str(gay),
        "lq": str(lq),
        "format": "json",
    }
    url = f"{API_ROOT}/search/?" + urllib.parse.urlencode(params)
    data = _get_json(url)
    if not isinstance(data, dict) or "videos" not in data:
        raise RuntimeError(f"unexpected search payload: {str(data)[:200]}")
    return data


def video_by_id(video_id: str, *, thumbsize: str = "medium") -> dict | None:
    """GET /api/v2/video/id/. ``None`` when the id was removed (empty list)."""
    if not re.fullmatch(r"[A-Za-z0-9]{8,16}", video_id):
        raise ValueError(f"unexpected video id {video_id!r}")
    if thumbsize not in THUMB_SIZES:
        raise ValueError(f"thumbsize must be one of {sorted(THUMB_SIZES)}")
    params = {"id": video_id, "thumbsize": thumbsize, "format": "json"}
    url = f"{API_ROOT}/id/?" + urllib.parse.urlencode(params)
    data = _get_json(url)
    if data == [] or data == {}:
        return None
    if isinstance(data, dict) and data.get("id"):
        return data
    raise RuntimeError(f"unexpected id payload: {str(data)[:200]}")


def compact(video: dict) -> dict:
    """Drop thumbnail arrays. Keep the fields needed to find and file a video."""
    return {
        "id": video.get("id") or "",
        "title": video.get("title") or "",
        "keywords": video.get("keywords") or "",
        "views": video.get("views"),
        "rate": video.get("rate"),
        "url": video.get("url") or "",
        "added": video.get("added") or "",
        "length_sec": video.get("length_sec"),
        "length_min": video.get("length_min") or "",
        "embed": video.get("embed") or "",
    }


def blocked_minor(video: dict) -> bool:
    text = f"{video.get('title') or ''} {video.get('keywords') or ''}"
    return bool(_MINOR_RE.search(text))


def name_hit(video: dict, query: str, *, strict_title: bool) -> bool:
    """Require the full name as a phrase.

    Separate keyword tokens are not enough. ``Alina`` plus a different
    ``Lopez`` must not count as Alina Lopez.
    """
    phrase = re.sub(r"\s+", " ", query.strip())
    if len(phrase) < 3:
        return True
    pattern = re.compile(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", re.I)
    title = video.get("title") or ""
    if pattern.search(title):
        return True
    if strict_title:
        return False
    return bool(pattern.search(video.get("keywords") or ""))


def iter_search(
    query: str,
    *,
    per_page: int,
    order: str,
    max_pages: int,
    pause_s: float,
    strict_title: bool,
):
    page = 1
    while page <= max_pages:
        data = search(query, page=page, per_page=per_page, order=order)
        videos = data.get("videos") or []
        total_pages = int(data.get("total_pages") or 1)
        for video in videos:
            if blocked_minor(video):
                continue
            if not name_hit(video, query, strict_title=strict_title):
                continue
            yield compact(video), data
        if page >= total_pages or len(videos) < per_page:
            break
        page += 1
        time.sleep(pause_s)


def embed_url(video: dict) -> str:
    embed = (video.get("embed") or "").strip()
    if embed.startswith("http"):
        return embed if embed.endswith("/") else embed + "/"
    vid = video["id"]
    return f"{SITE}/embed/{vid}/"


def fetch_sources(video: dict) -> dict:
    """Load the embed named by the API and return the player ``sources`` object."""
    page_url = embed_url(video)
    html = _get(page_url, referer=SITE + "/").decode("utf-8", "replace")
    match = _HASH_RE.search(html)
    if not match:
        raise RuntimeError(f"embed for {video.get('id')} has no player hash")
    calc = player_hash(match.group(1))
    xhr = (
        f"{SITE}/xhr/video/{video['id']}?"
        + urllib.parse.urlencode(
            {
                "hash": calc,
                "device": "generic",
                "domain": "www.eporner.com",
                "fallback": "false",
            }
        )
    )
    payload = _get_json(xhr, referer=page_url)
    if not isinstance(payload, dict):
        raise RuntimeError(f"unexpected player payload for {video.get('id')}")
    if payload.get("available") is False:
        raise RuntimeError(payload.get("message") or f"{video.get('id')} unavailable")
    sources = payload.get("sources") or {}
    if not isinstance(sources, dict) or not sources.get("mp4"):
        raise RuntimeError(f"no mp4 sources for {video.get('id')}")
    return sources


def _height_of(label: str) -> int:
    match = re.search(r"(\d{3,4})", label)
    return int(match.group(1)) if match else 0


def pick_mp4(sources: dict, *, min_height: int) -> tuple[int, str]:
    """Highest MP4 at or above ``min_height``. Falls back to the tallest MP4."""
    mp4 = sources.get("mp4") or {}
    choices: list[tuple[int, str]] = []
    for label, info in mp4.items():
        if not isinstance(info, dict):
            continue
        src = info.get("src") or ""
        if not src.startswith("http"):
            continue
        choices.append((_height_of(str(label)), src))
    if not choices:
        raise RuntimeError("player JSON listed no mp4 urls")
    choices.sort(key=lambda item: item[0], reverse=True)
    for height, src in choices:
        if height >= min_height:
            return height, src
    return choices[0]


def slug_to_query(slug: str) -> str:
    return slug.replace("_", " ").replace("-", " ").strip()


def profile_dir(slug: str) -> Path:
    """Active first, then Non-Active, then a folder still on the profiles root."""
    for bucket in ("Active", "Non-Active", ""):
        root = PROFILES / bucket / slug if bucket else PROFILES / slug
        if root.is_dir():
            return root
    raise SystemExit(f"no profile folder: {PROFILES / slug}")


def source_dir(slug: str) -> Path:
    dest = profile_dir(slug) / "sources" / "video" / "source"
    dest.mkdir(parents=True, exist_ok=True)
    return dest


def index_path(slug: str) -> Path:
    path = profile_dir(slug) / "sources" / "video" / "eporner_index.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def load_index(slug: str) -> dict:
    path = index_path(slug)
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"slug": slug, "videos": [], "downloads": []}


def save_index(slug: str, index: dict) -> None:
    path = index_path(slug)
    path.write_text(json.dumps(index, indent=2), encoding="utf-8")


def already_have(dest: Path, video_id: str) -> Path | None:
    token = f"[{video_id}]"
    for path in dest.iterdir():
        if path.is_file() and token in path.name and path.suffix.lower() == ".mp4":
            return path
    return None


def safe_title(title: str) -> str:
    cleaned = _ILLEGAL.sub(" ", title)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    return cleaned[:120] or "video"


def output_name(video_id: str, title: str, height: int) -> str:
    return f"EPORNER.COM - [{video_id}] {safe_title(title)} ({height}).mp4"


def download_file(url: str, dest: Path, *, referer: str) -> int:
    part = dest.with_suffix(dest.suffix + ".part")
    headers = {"User-Agent": UA, "Referer": referer}
    req = urllib.request.Request(url, headers=headers)
    written = 0
    with urllib.request.urlopen(req, timeout=60) as resp, part.open("wb") as out:
        while True:
            chunk = resp.read(1024 * 1024)
            if not chunk:
                break
            out.write(chunk)
            written += len(chunk)
            if written % (32 * 1024 * 1024) < 1024 * 1024:
                print(f"    {written / (1024 * 1024):.0f} MB", flush=True)
    part.replace(dest)
    return written


def remember(index: dict, video: dict) -> None:
    videos = index.setdefault("videos", [])
    for i, row in enumerate(videos):
        if row.get("id") == video.get("id"):
            videos[i] = video
            return
    videos.append(video)


# First matching act wins. Order is most specific first.
_ACTS: list[tuple[str, tuple[str, ...]]] = [
    ("blowbang_bukkake", ("blowbang", "bukkake", "bukake")),
    ("cumwalk", ("cumwalk", "cum walk")),
    ("cumshot_facial", ("facial", "cumshot", "cum on face")),
    ("pov", ("pov", "point of view")),
    ("cowgirl", ("cowgirl", "riding")),
    ("doggy", ("doggy", "doggystyle")),
    ("anal", ("anal",)),
    ("blowjob", ("blowjob", "deepthroat")),
    ("solo", ("solo", "masturbation")),
    ("gangbang", ("gangbang", "orgy")),
]


def split_tags(keywords: str) -> list[str]:
    tags: list[str] = []
    for part in (keywords or "").split(","):
        tag = part.strip()
        if tag and tag not in tags:
            tags.append(tag)
    return tags


def best_use(video: dict, *, name_in_title: bool) -> tuple[list[str], str]:
    """One primary use, plus every act tag that hit."""
    text = f"{video.get('title') or ''} {video.get('keywords') or ''}".lower()
    acts = [name for name, keys in _ACTS if any(key in text for key in keys)]
    if any(word in text for word in ("compilation", " pmv", "pmv ")):
        return acts, "compilation"
    if acts:
        return acts, acts[0]
    if name_in_title:
        return acts, "character"
    return acts, "keyword_mention"


def local_files(slug: str) -> dict[str, dict]:
    """Map video id to the MP4 already stored for this profile."""
    folder = profile_dir(slug) / "sources" / "video" / "source"
    found: dict[str, dict] = {}
    if not folder.is_dir():
        return found
    for path in folder.iterdir():
        if not path.is_file() or path.suffix.lower() != ".mp4":
            continue
        match = re.search(r"\[([A-Za-z0-9]{8,16})\]", path.name)
        if not match:
            continue
        height = re.search(r"\((\d{3,4})\)", path.name)
        found[match.group(1)] = {
            "local_path": str(path),
            "local_bytes": path.stat().st_size,
            "local_height": int(height.group(1)) if height else None,
        }
    return found


def catalog_record(video: dict, query: str, on_disk: dict[str, dict]) -> dict:
    row = compact(video)
    title_hit = name_hit(video, query, strict_title=True)
    keyword_hit = name_hit(video, query, strict_title=False)
    acts, use = best_use(video, name_in_title=title_hit)
    row.update(
        {
            "tags": split_tags(row["keywords"]),
            "name_in_title": title_hit,
            "name_in_keywords": keyword_hit,
            "acts": acts,
            "best_use": use,
            "local_path": None,
            "local_bytes": None,
            "local_height": None,
        }
    )
    row.update(on_disk.get(row["id"], {}))
    return row


def fetch_catalog(query: str, *, pause_s: float) -> tuple[list[dict], dict]:
    """Every search page for ``query``. v2 allows 1000 rows per page."""
    rows: list[dict] = []
    page = 1
    meta: dict = {}
    while page <= 20:
        data = search(query, page=page, per_page=1000, order="most-popular", thumbsize="medium")
        meta = data
        videos = data.get("videos") or []
        rows.extend(videos)
        total_pages = int(data.get("total_pages") or 1)
        print(
            f"  page {page}/{total_pages}  +{len(videos)}  running {len(rows)}",
            flush=True,
        )
        if page >= total_pages or len(videos) < 1000:
            break
        page += 1
        time.sleep(pause_s)
    return rows, meta


def cmd_catalog(args: argparse.Namespace) -> int:
    query = args.query or slug_to_query(args.slug)
    profile_dir(args.slug)
    print(f"catalog {query!r} -> {args.slug}", flush=True)
    raw, meta = fetch_catalog(query, pause_s=args.pause)
    on_disk = local_files(args.slug)
    videos = []
    skipped = 0
    for video in raw:
        if blocked_minor(video):
            skipped += 1
            continue
        videos.append(catalog_record(video, query, on_disk))
    videos.sort(key=lambda row: int(row.get("views") or 0), reverse=True)
    title_hits = sum(1 for row in videos if row["name_in_title"])
    payload = {
        "slug": args.slug,
        "query": query,
        "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "api_total_count": meta.get("total_count"),
        "saved_count": len(videos),
        "title_matches": title_hits,
        "keyword_only": len(videos) - title_hits,
        "skipped_minor": skipped,
        "size_note": (
            "API v2 has no file size or resolution. local_bytes and local_height "
            "are filled only when that id is already an mp4 in sources/video/source."
        ),
        "videos": videos,
    }
    path = index_path(args.slug).with_name("eporner_catalog.json")
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    uses: dict[str, int] = {}
    for row in videos:
        uses[row["best_use"]] = uses.get(row["best_use"], 0) + 1
    print(f"saved {len(videos)}  title {title_hits}  keyword-only {len(videos) - title_hits}")
    print("best_use: " + ", ".join(f"{k}={v}" for k, v in sorted(uses.items(), key=lambda item: -item[1])))
    print(path)
    return 0


def cmd_search(args: argparse.Namespace) -> int:
    shown = 0
    for video, page in iter_search(
        args.query,
        per_page=args.per_page,
        order=args.order,
        max_pages=args.pages,
        pause_s=args.pause,
        strict_title=not args.keywords,
    ):
        print(
            f"{video['id']}  {video['length_min']:>8}  {video['title']}"
        )
        shown += 1
        if args.limit and shown >= args.limit:
            break
        if page.get("page") and shown == 1:
            print(
                f"  total {page.get('total_count')} across {page.get('total_pages')} pages",
                flush=True,
            )
    print(f"{shown} shown")
    return 0


def cmd_id(args: argparse.Namespace) -> int:
    video = video_by_id(args.video_id)
    if video is None:
        print(f"{args.video_id} removed or unknown")
        return 1
    print(json.dumps(compact(video), indent=2))
    return 0


def cmd_download(args: argparse.Namespace) -> int:
    query = args.query or slug_to_query(args.slug)
    dest = source_dir(args.slug)
    index = load_index(args.slug)
    index["query"] = query
    index["updated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    queue: list[dict] = []
    if args.video_id:
        video = video_by_id(args.video_id)
        if video is None:
            print(f"{args.video_id} removed or unknown")
            return 1
        if blocked_minor(video):
            print(f"skipped {args.video_id}: title or keywords indicate a minor")
            return 1
        queue.append(compact(video))
    else:
        for video, _page in iter_search(
            query,
            per_page=args.per_page,
            order=args.order,
            max_pages=args.pages,
            pause_s=args.pause,
            strict_title=not args.keywords,
        ):
            length = int(video.get("length_sec") or 0)
            if args.max_seconds and length > args.max_seconds:
                continue
            queue.append(video)
            if len(queue) >= args.limit:
                break

    if not queue:
        print(f"no videos for {query!r}")
        save_index(args.slug, index)
        return 1

    saved = 0
    for video in queue:
        remember(index, video)
        existing = already_have(dest, video["id"])
        if existing:
            print(f"have  {video['id']}  {existing.name}")
            continue
        print(f"get   {video['id']}  {video['length_min']}  {video['title']}", flush=True)
        if args.dry_run:
            continue
        sources = fetch_sources(video)
        height, src = pick_mp4(sources, min_height=args.min_height)
        name = output_name(video["id"], video["title"], height)
        target = dest / name
        print(f"    {height}p -> {target.name}", flush=True)
        nbytes = download_file(src, target, referer=embed_url(video))
        index.setdefault("downloads", []).append(
            {
                "id": video["id"],
                "path": str(target),
                "height": height,
                "bytes": nbytes,
                "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
        )
        save_index(args.slug, index)
        saved += 1
        print(f"    wrote {nbytes / (1024 * 1024):.1f} MB", flush=True)
        time.sleep(args.pause)

    save_index(args.slug, index)
    print(f"saved {saved}  index {index_path(args.slug)}")
    return 0


def cmd_self_test(_args: argparse.Namespace) -> int:
    sample = "29011756d1ebce0b26d54e01d7ae9cfd"
    got = player_hash(sample)
    expect = "bdkvva1m8ud57arw6wx1nudz3x"
    if got != expect:
        print(f"hash mismatch {got} != {expect}")
        return 1
    live = video_by_id("19KqDrvdxOF")
    if not live or live.get("title") != "Kyra":
        print(f"id lookup failed: {live}")
        return 1
    page = search("Kira Queen", per_page=3, order="latest")
    if not page.get("videos"):
        print("search returned no videos")
        return 1
    sources = fetch_sources(compact(live))
    height, _src = pick_mp4(sources, min_height=720)
    if height < 720:
        print(f"expected an HD source, got {height}")
        return 1
    print(f"ok  id={live['id']} title={live['title']!r} source={height}p  search={page.get('total_count')}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Eporner API v2 search and profile download")
    sub = parser.add_subparsers(dest="cmd", required=True)

    search_p = sub.add_parser("search", help="Print search hits")
    search_p.add_argument("--query", required=True)
    search_p.add_argument("--per-page", type=int, default=10)
    search_p.add_argument("--pages", type=int, default=1)
    search_p.add_argument("--order", default="latest", choices=sorted(ORDERS))
    search_p.add_argument("--limit", type=int, default=10)
    search_p.add_argument("--pause", type=float, default=1.0)
    search_p.add_argument(
        "--keywords",
        action="store_true",
        help="Also keep videos that only name the performer in keywords",
    )
    search_p.set_defaults(func=cmd_search)

    id_p = sub.add_parser("id", help="Look up one video id")
    id_p.add_argument("video_id")
    id_p.set_defaults(func=cmd_id)

    dl = sub.add_parser("download", help="Save MP4s under a profile")
    dl.add_argument("--slug", required=True, help="Folder name under the Atlas profiles root")
    dl.add_argument("--query", help="Search text. Defaults to the slug with spaces.")
    dl.add_argument("--id", dest="video_id", help="Download this id only")
    dl.add_argument("--limit", type=int, default=5)
    dl.add_argument("--per-page", type=int, default=30)
    dl.add_argument("--pages", type=int, default=3)
    dl.add_argument("--order", default="top-rated", choices=sorted(ORDERS))
    dl.add_argument("--min-height", type=int, default=1080)
    dl.add_argument("--max-seconds", type=int, default=0, help="Skip longer videos. 0 means no cap.")
    dl.add_argument("--pause", type=float, default=1.5)
    dl.add_argument(
        "--keywords",
        action="store_true",
        help="Also keep videos that only name the performer in keywords",
    )
    dl.add_argument("--dry-run", action="store_true")
    dl.set_defaults(func=cmd_download)

    cat = sub.add_parser("catalog", help="Save every search hit for a profile")
    cat.add_argument("--slug", required=True)
    cat.add_argument("--query", help="Defaults to the slug with spaces")
    cat.add_argument("--pause", type=float, default=1.0)
    cat.set_defaults(func=cmd_catalog)

    test_p = sub.add_parser("self-test", help="Check hash, search, id, and source resolve")
    test_p.set_defaults(func=cmd_self_test)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
