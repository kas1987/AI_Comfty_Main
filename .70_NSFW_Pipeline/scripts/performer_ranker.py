"""
performer_ranker.py — Composite performer ranking from all internal + external sources.

Combines:
  1. models.db  → total_scenes (IAFD/AFDB), gallery_count (PornPics), votes/favorited (community)
  2. scene_taxonomy.db → training frame count + avg camera_intimacy score
  3. performer_video_index/ → Eporner video count + per-act breakdown
  4. Eporner API enrichment → fetch video count for performers not yet indexed

Outputs:
  .agents/results/performer_rank/performer_rank.csv   — full composite ranking
  .agents/results/performer_rank/top_N_acts.json      — per-act top-10 queues for top performers
  .agents/results/performer_rank/act_download_queue.txt  — yt-dlp ready, top 10 per act per performer

Usage:
    python performer_ranker.py                          # rank all, enrich top 50 via Eporner
    python performer_ranker.py --top 20                 # show top 20 with full breakdown
    python performer_ranker.py --top 50 --enrich        # fetch Eporner video counts for top 50
    python performer_ranker.py --top 20 --act-queue     # generate per-act top-10 download queue
    python performer_ranker.py --acts                   # show best performers per act category
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sqlite3
import sys
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from training_paths import SCENE_TAXONOMY_DB
from reference_media_paths import PIPELINE_RESULTS_ROOT


try:
    import cloudscraper
    _scraper = cloudscraper.create_scraper()
    def _get(url, **kw): return _scraper.get(url, **kw)
except ImportError:
    import requests
    def _get(url, **kw):
        return requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, **kw)

# ─── Paths ────────────────────────────────────────────────────────────────────
MODELS_DB   = Path("D:/.000_AI/models.db")
TAXONOMY_DB = SCENE_TAXONOMY_DB
VIDEO_IDX   = PIPELINE_RESULTS_ROOT / "performer_video_index"
OUT_DIR     = PIPELINE_RESULTS_ROOT / "performer_rank"

EP_API      = "https://www.eporner.com/api/v2/video/search/"
RATE_S      = 1.2

# ─── Act category mapping — IAFD act names → our taxonomy ────────────────────
IAFD_TO_CAT: dict[str, str] = {
    "facial":              "cumshot_facial",
    "blowjob_only":        "blowjob",
    "anal":                "anal",
    "double_penetration":  "double_penetration",
    "gangbang":            "blowbang_bukkake",
    "masturbation_only":   "onlyfans",
    "creampie":            "cowgirl",   # creampie often cowgirl/doggy
    "swallow":             "blowjob",
    "ass_to_mouth":        "anal",
    "squirt":              "onlyfans",
    "lesbian_only":        None,        # excluded from LORA targets
    "non_sexual":          None,
}

# Acts we actually care about for LORA training
TRAINABLE_ACTS = {
    "cumshot_facial", "blowbang_bukkake", "cumwalk", "blowjob",
    "anal", "cowgirl", "doggy", "pov", "onlyfans", "step_scenario",
    "blonde_natural", "double_penetration", "gangbang",
}

# ─── Composite scoring weights ─────────────────────────────────────────────────
# All inputs normalized 0–1, then weighted sum → composite 0–100
W_SCENES     = 0.35   # total career scenes (IAFD)
W_GALLERIES  = 0.20   # PornPics gallery count
W_FRAMES     = 0.20   # training frames in scene_taxonomy.db
W_CAM_SCORE  = 0.15   # avg camera_intimacy of training frames
W_EP_VIDS    = 0.10   # Eporner video count


# ─── DB helpers ───────────────────────────────────────────────────────────────

def load_models_data() -> dict[int, dict]:
    """Load all performers from models.db with scene counts, gallery counts, acts."""
    conn = sqlite3.connect(str(MODELS_DB))
    conn.row_factory = sqlite3.Row
    performers: dict[int, dict] = {}

    # Base model info
    for r in conn.execute("""
        SELECT model_id, model_name, model_slug, gallery_count, total_images,
               votes, favorited, priority_score, years_active_start
        FROM models
    """):
        performers[r["model_id"]] = {
            "model_id":    r["model_id"],
            "name":        r["model_name"],
            "slug":        r["model_slug"] or re.sub(r"[^\w]", "_", r["model_name"].lower()),
            "gallery_cnt": r["gallery_count"] or 0,
            "total_imgs":  r["total_images"] or 0,
            "votes":       r["votes"] or 0,
            "favorited":   r["favorited"] or 0,
            "priority":    r["priority_score"] or 0.0,
            "yr_start":    r["years_active_start"],
            "total_scenes": 0,
            "acts":        {},
            "trainable_acts": [],
            "frame_count": 0,
            "cam_intimacy": 0.0,
            "ep_video_cnt": 0,
            "ep_act_breakdown": {},
        }

    # Scene counts + act breakdown from model_acts (IAFD/AFDB data)
    for r in conn.execute("""
        SELECT model_id, total_scenes, acts_json FROM model_acts
        WHERE total_scenes > 0 AND acts_json IS NOT NULL
    """):
        p = performers.get(r["model_id"])
        if not p:
            continue
        p["total_scenes"] = r["total_scenes"]
        try:
            acts_raw = json.loads(r["acts_json"]) if isinstance(r["acts_json"], str) else {}
            acts_mapped: dict[str, int] = {}
            for act_name, cnt in (acts_raw.items() if isinstance(acts_raw, dict) else []):
                cat = IAFD_TO_CAT.get(act_name)
                if cat:
                    acts_mapped[cat] = acts_mapped.get(cat, 0) + cnt
                elif act_name in TRAINABLE_ACTS:
                    acts_mapped[act_name] = acts_mapped.get(act_name, 0) + cnt
            p["acts"] = acts_mapped
            p["trainable_acts"] = [a for a in acts_mapped if a in TRAINABLE_ACTS and acts_mapped[a] >= 5]
        except Exception:
            pass

    conn.close()
    return performers


def load_taxonomy_frames() -> dict[str, tuple[int, float]]:
    """Returns {model_name_lower: (frame_count, avg_camera_intimacy)}."""
    if not TAXONOMY_DB.exists():
        return {}
    conn = sqlite3.connect(str(TAXONOMY_DB))
    result = {}
    for r in conn.execute("""
        SELECT lower(fm.model_name), COUNT(*) cnt, AVG(fs.camera_intimacy) cam
        FROM frame_model fm
        LEFT JOIN frame_score fs ON fm.frame_id = fs.frame_id
        GROUP BY lower(fm.model_name)
    """):
        result[r[0]] = (r[1], r[2] or 0.0)
    conn.close()
    return result


def load_eporner_index() -> dict[str, dict]:
    """Returns {name_lower: {video_cnt, act_breakdown}} from cached JSON files."""
    result = {}
    if not VIDEO_IDX.exists():
        return result
    for f in VIDEO_IDX.glob("*.json"):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            name = data.get("performer", "").lower()
            if not name:
                continue
            videos = data.get("videos", [])
            act_counts: dict[str, int] = {}
            for v in videos:
                for act in v.get("acts", []):
                    act_counts[act] = act_counts.get(act, 0) + 1
            result[name] = {
                "video_cnt":     len(videos),
                "act_breakdown": act_counts,
                "videos":        videos,
            }
        except Exception:
            pass
    return result


def enrich_from_eporner(performers: list[dict], already_indexed: set[str]) -> None:
    """Fetch Eporner video count for performers not yet in the local index."""
    for p in performers:
        name_lower = p["name"].lower()
        if name_lower in already_indexed:
            continue
        try:
            r = _get(EP_API, params={"query": p["name"], "per_page": 1, "page": 1, "format": "json"}, timeout=15)
            data = r.json()
            count = data.get("count", 0)
            p["ep_video_cnt"] = int(count) if count else 0
        except Exception:
            pass
        time.sleep(RATE_S)


# ─── Scoring ─────────────────────────────────────────────────────────────────

def compute_composite(performers: list[dict]) -> list[dict]:
    """Normalize all signals and compute composite score 0–100."""
    max_scenes   = max((p["total_scenes"] for p in performers), default=1) or 1
    max_galleries = max((p["gallery_cnt"] for p in performers), default=1) or 1
    max_frames   = max((p["frame_count"] for p in performers), default=1) or 1
    max_ep       = max((p["ep_video_cnt"] for p in performers), default=1) or 1

    for p in performers:
        n_scenes   = p["total_scenes"] / max_scenes
        n_gal      = p["gallery_cnt"] / max_galleries
        n_frames   = p["frame_count"] / max_frames
        n_cam      = min(p["cam_intimacy"] / 10.0, 1.0)  # cam_intimacy is 0–10
        n_ep       = p["ep_video_cnt"] / max_ep

        p["composite"] = round(
            (n_scenes  * W_SCENES   +
             n_gal     * W_GALLERIES +
             n_frames  * W_FRAMES   +
             n_cam     * W_CAM_SCORE +
             n_ep      * W_EP_VIDS) * 100, 2
        )

    return sorted(performers, key=lambda x: -x["composite"])


# ─── Output writers ───────────────────────────────────────────────────────────

def save_rank_csv(ranked: list[dict]) -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / "performer_rank.csv"
    fields = [
        "rank", "name", "composite", "total_scenes", "gallery_cnt",
        "frame_count", "cam_intimacy", "ep_video_cnt",
        "trainable_acts", "votes", "favorited"
    ]
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for i, p in enumerate(ranked, 1):
            w.writerow({
                "rank":          i,
                "name":          p["name"],
                "composite":     p["composite"],
                "total_scenes":  p["total_scenes"],
                "gallery_cnt":   p["gallery_cnt"],
                "frame_count":   p["frame_count"],
                "cam_intimacy":  f"{p['cam_intimacy']:.2f}",
                "ep_video_cnt":  p["ep_video_cnt"],
                "trainable_acts": "|".join(p["trainable_acts"]),
                "votes":         p["votes"],
                "favorited":     p["favorited"],
            })
    return out


_4K_RE = re.compile(r'\b(4k|4K|2160p|1440p|2k|2K|uhd|UHD|QHD)\b')


def _is_hires(v: dict) -> bool:
    return bool(_4K_RE.search(v.get("title", "") + " " + " ".join(v.get("tags", []))))


def save_act_queue(top_performers: list[dict], ep_index: dict) -> tuple[Path, Path]:
    """For each top performer, write top-10 per act from Eporner index — 2K+ only."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # JSON: full per-act breakdown — 2K+ videos only
    act_data: dict[str, dict] = {}
    for p in top_performers:
        name = p["name"]
        ep = ep_index.get(name.lower(), {})
        videos = ep.get("videos", [])
        if not videos:
            continue

        per_act: dict[str, list] = defaultdict(list)
        for v in videos:
            if not _is_hires(v):
                continue  # strict 2K+ gate — no fallback
            for act in v.get("acts", []):
                if act in TRAINABLE_ACTS:
                    per_act[act].append(v)

        # Top 10 per act by views
        act_tops: dict[str, list] = {}
        for act, vids in per_act.items():
            top10 = sorted(vids, key=lambda v: v.get("views", 0), reverse=True)[:10]
            act_tops[act] = [{"title": v["title"], "url": v["url"],
                              "views": v.get("views", 0), "length_s": v.get("length_s", 0)} for v in top10]
        if act_tops:
            act_data[name] = act_tops

    json_out = OUT_DIR / "top_acts.json"
    json_out.write_text(json.dumps(act_data, indent=2, ensure_ascii=False), encoding="utf-8")

    # Text: yt-dlp ready queue — strict 2K+ only, no fallback
    lines = [
        "# Per-Act Download Queue — 2K/4K ONLY (title must contain 4k/2k/2160p/1440p/UHD/QHD)",
        "# yt-dlp: yt-dlp --batch-file act_download_queue.txt -f 'bestvideo[height>=1440]+bestaudio/best'",
        f"# Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
    ]
    total = 0
    for name, acts in act_data.items():
        if not acts:
            continue
        lines.append(f"## {name}  ({len(acts)} trainable acts)")
        for act in sorted(acts.keys()):
            vids = acts[act]
            lines.append(f"# --- {act} ({len(vids)} 2K+ available, queuing {len(vids)}) ---")
            for v in vids:
                lines.append(v["url"])
                lines.append(f"# {v['title'][:80]}  views={v['views']}")
            total += len(vids)
        lines.append("")

    txt_out = OUT_DIR / "act_download_queue.txt"
    txt_out.write_text("\n".join(lines), encoding="utf-8")

    return json_out, txt_out


# ─── Display helpers ──────────────────────────────────────────────────────────

def print_rank_table(ranked: list[dict], n: int):
    print(f"\n{'#':>4}  {'Performer':28}  {'Score':>6}  {'Scenes':>7}  {'Gals':>5}  "
          f"{'Frames':>6}  {'CamInt':>6}  {'EP_Vids':>7}  Trainable Acts")
    print("-" * 110)
    for i, p in enumerate(ranked[:n], 1):
        acts = ", ".join(sorted(p["trainable_acts"])[:5])
        if len(p["trainable_acts"]) > 5:
            acts += f" +{len(p['trainable_acts'])-5}"
        print(
            f"  {i:3d}  {p['name']:28}  {p['composite']:6.1f}  {p['total_scenes']:7d}  "
            f"{p['gallery_cnt']:5d}  {p['frame_count']:6d}  {p['cam_intimacy']:6.2f}  "
            f"{p['ep_video_cnt']:7d}  {acts}"
        )


def print_acts_breakdown(ranked: list[dict], ep_index: dict):
    """Show best performers per trainable act."""
    act_leaders: dict[str, list] = defaultdict(list)
    for p in ranked:
        ep = ep_index.get(p["name"].lower(), {})
        for act, cnt in ep.get("act_breakdown", {}).items():
            if act in TRAINABLE_ACTS:
                act_leaders[act].append((p["name"], cnt, p["composite"]))

    print(f"\n{'Act Category':25}  Top Performers")
    print("-" * 90)
    for act in sorted(act_leaders.keys()):
        leaders = sorted(act_leaders[act], key=lambda x: -x[1])[:4]
        names = "  |  ".join(f"{n} ({c} vids)" for n, c, _ in leaders)
        print(f"  {act:25}  {names}")


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    p = argparse.ArgumentParser(description="Composite performer ranker")
    p.add_argument("--top",        type=int, default=30,  help="Show top N performers (default 30)")
    p.add_argument("--min-scenes", type=int, default=20,  help="Minimum career scenes to include")
    p.add_argument("--enrich",     action="store_true",   help="Fetch Eporner video counts for top performers")
    p.add_argument("--act-queue",  action="store_true",   help="Generate per-act top-10 download queue")
    p.add_argument("--acts",       action="store_true",   help="Show best performers per act")
    p.add_argument("--no-csv",     action="store_true",   help="Skip CSV output")
    args = p.parse_args()

    print("Loading models.db...", flush=True)
    performers_map = load_models_data()

    print(f"  {len(performers_map)} total performers in DB")

    print("Loading scene_taxonomy.db frame data...", flush=True)
    frame_data = load_taxonomy_frames()
    for p_data in performers_map.values():
        fd = frame_data.get(p_data["name"].lower())
        if fd:
            p_data["frame_count"], p_data["cam_intimacy"] = fd

    print("Loading Eporner video index...", flush=True)
    ep_index = load_eporner_index()
    already_indexed = set(ep_index.keys())
    print(f"  {len(ep_index)} performers indexed from Eporner")

    for p_data in performers_map.values():
        ep = ep_index.get(p_data["name"].lower())
        if ep:
            p_data["ep_video_cnt"] = ep["video_cnt"]
            p_data["ep_act_breakdown"] = ep["act_breakdown"]

    # Filter to performers with any meaningful data
    candidates = [
        p for p in performers_map.values()
        if p["total_scenes"] >= args.min_scenes
           or p["gallery_cnt"] >= 10
           or p["frame_count"] > 0
           or p["ep_video_cnt"] > 0
    ]
    print(f"  {len(candidates)} performers meet minimum threshold")

    # Optional Eporner enrichment for top candidates
    if args.enrich:
        # Quick-enrich: fetch video count (page 1 only) for top candidates without EP data
        top_candidates = sorted(candidates, key=lambda x: -(x["total_scenes"] + x["gallery_cnt"] * 3))
        to_enrich = [p for p in top_candidates[:args.top * 2] if p["name"].lower() not in already_indexed]
        print(f"\nEnriching {len(to_enrich)} performers from Eporner API...", flush=True)
        enrich_from_eporner(to_enrich, already_indexed)

    # Compute composite score
    ranked = compute_composite(candidates)

    print_rank_table(ranked, args.top)

    if args.acts:
        print_acts_breakdown(ranked, ep_index)

    if args.act_queue:
        top_with_ep = [p for p in ranked[:args.top] if p["name"].lower() in already_indexed]
        if not top_with_ep:
            print("\nNo Eporner video index found for top performers. Run performer_video_scraper.py first.")
        else:
            print(f"\nGenerating per-act queues for {len(top_with_ep)} performers...", flush=True)
            json_out, txt_out = save_act_queue(top_with_ep, ep_index)
            print(f"  Act breakdown JSON → {json_out}")
            print(f"  Download queue    → {txt_out}")
            # Print summary
            act_data = json.loads(json_out.read_text(encoding="utf-8"))
            total_queued = sum(
                sum(len(vids) for vids in acts.values())
                for acts in act_data.values()
            )
            print(f"  Total videos queued: {total_queued} across {sum(len(v) for v in act_data.values())} act-performer pairs")

    if not args.no_csv:
        csv_out = save_rank_csv(ranked)
        print(f"\nFull rank CSV → {csv_out}")

    print(f"\nTop {args.top} performers identified. "
          f"Run with --enrich to fetch Eporner counts for unindexed performers, "
          f"--act-queue to build per-act download queues.")


if __name__ == "__main__":
    main()
