"""Fetch Civitai image meta and count PromptRecipe-part vocabulary.

Primary: REST /api/v1/images (nsfw + withMeta). MCP search_images used for IDs/discovery.
"""
from __future__ import annotations

import json
import re
import time
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

OUT = Path(__file__).resolve().parent
UA = "Mozilla/5.0 (research; prompt-lexicon)"

LANES = {
    "crp17": {"modelVersionId": 2727742, "label": "CyberRealistic Pony v17", "modelId": 443821},
    "ultra_bsy_v20": {"modelVersionId": 1992752, "label": "Ultra Realistic BSY Pony v2.0", "modelId": 167318},
    "pony_v6": {"modelVersionId": 290640, "label": "Pony Diffusion V6 XL", "modelId": 257749},
    "crxl_v90": {"modelVersionId": 2611295, "label": "CyberRealistic XL v9.0", "modelId": 312530},
    "crxl_v100": {"modelVersionId": 2840768, "label": "CyberRealistic XL v10.0", "modelId": 312530},
}

NSFW_BANDS = ("None", "Soft", "X")
TARGET_PER_BAND = 220

WOMAN_RE = re.compile(
    r"\b(1girl|1woman|2girls|woman|women|girl|female|lady|she|her|"
    r"actress|milf|waifu|girlfriend|bride)\b",
    re.I,
)

# PromptRecipe-aligned token lists (substring / phrase hits)
CAMERA = [
    "from below", "from above", "from side", "from behind", "side view",
    "low angle", "high angle", "dutch angle", "eye level", "worms eye", "worm's eye",
    "close-up", "closeup", "close up", "extreme close-up", "medium shot", "medium close-up",
    "full body", "full-body", "cowboy shot", "upper body", "portrait", "headshot",
    "wide shot", "establishing shot", "looking at viewer", "looking away", "eye contact",
    "over the shoulder", "pov", "selfie", "35mm", "50mm", "85mm", "135mm", "24mm",
    "depth of field", "bokeh", "shallow depth", "shot on", "film grain",
    "cinematic", "dramatic lighting", "soft lighting", "studio lighting", "natural light",
    "rim light", "backlighting", "golden hour", "blurry background", "blurry foreground",
]

SUBJECT = [
    "1girl", "1woman", "solo", "woman", "girl", "female",
    "blonde", "brunette", "redhead", "black hair", "brown hair", "white hair", "pink hair",
    "long hair", "short hair", "ponytail", "braid", "messy hair",
    "blue eyes", "brown eyes", "green eyes", "hazel eyes",
    "pale skin", "dark skin", "tan skin", "olive skin", "freckles",
    "nude", "naked", "completely nude", "topless", "bottomless",
    "dress", "shirt", "jeans", "skirt", "bikini", "lingerie", "sweater", "jacket",
    "suit", "uniform", "gown", "tank top", "crop top", "hoodie",
    "18", "20", "21", "22", "23", "24", "25", "young", "adult", "mature",
    "20s", "30s", "teen", "milf",
]

ACT = [
    "standing", "sitting", "kneeling", "lying", "walking", "running", "leaning",
    "squatting", "crouching", "posing", "smile", "smiling", "laughing", "grin",
    "closed mouth", "open mouth", "parted lips", "looking at viewer",
    "arms crossed", "hands on hips", "hand on hip", "arms up", "hands behind back",
    "crossed legs", "legs apart", "spread legs", "all fours", "on back", "on side",
    "straddling", "hug", "kiss", "embrace", "dancing", "stretching", "yoga",
    "cooking", "reading", "holding", "selfie", "waving",
]

QUALITY = [
    "score_9", "score_8_up", "score_7_up", "score_6_up", "score_8", "score_7",
    "source_real", "source_photo", "source_pony", "source_anime",
    "rating_safe", "rating_questionable", "rating_explicit",
    "masterpiece", "best quality", "high quality", "ultra detailed", "highly detailed",
    "photorealistic", "photo realistic", "raw photo", "realistic photo", "photograph",
    "8k", "4k", "ultra high resolution", "high resolution", "intricate details",
    "sharp focus", "detailed face", "beautiful", "absurdres", "newest",
]

NEG_COMMON = [
    "score_6", "score_5", "score_4", "worst quality", "low quality", "normal quality",
    "bad anatomy", "bad hands", "extra fingers", "missing fingers", "mutated",
    "deformed", "blurry", "jpeg artifacts", "watermark", "text", "logo", "signature",
    "ugly", "disfigured", "poorly drawn", "extra limbs", "fused fingers",
    "long neck", "username", "artist name", "censored", "mosaic",
    "child", "loli", "shota", "young", "teen", "underage",
    "cartoon", "anime", "3d", "cgi", "painting", "illustration",
    "monochrome", "grayscale", "oversaturated", "underexposed",
    "plastic", "doll", "mannequin", "airbrushed", "makeup",
    "source_furry", "source_pony", "source_cartoon", "source_anime",
]


def fetch_page(url: str) -> dict:
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_lane(lane_key: str, nsfw: str, target: int = TARGET_PER_BAND) -> list[dict]:
    vid = LANES[lane_key]["modelVersionId"]
    base = (
        f"https://civitai.com/api/v1/images?modelVersionId={vid}"
        f"&sort=Most%20Reactions&period=AllTime&nsfw={nsfw}&withMeta=true&limit=100"
    )
    out: list[dict] = []
    url = base
    seen: set[int] = set()
    pages = 0
    while url and len(out) < target and pages < 8:
        data = fetch_page(url)
        pages += 1
        for it in data.get("items") or []:
            iid = it.get("id")
            if iid in seen:
                continue
            seen.add(iid)
            meta = it.get("meta") or {}
            prompt = (meta.get("prompt") or "").strip()
            if not prompt:
                continue
            out.append(
                {
                    "id": iid,
                    "username": it.get("username"),
                    "nsfwLevel": it.get("nsfwLevel") or it.get("nsfw"),
                    "browsingLevel": it.get("browsingLevel"),
                    "prompt": prompt,
                    "negative": (meta.get("negativePrompt") or "").strip(),
                    "url": f"https://civitai.com/images/{iid}",
                    "reactions": (it.get("stats") or {}).get("likeCount", 0)
                    + (it.get("stats") or {}).get("heartCount", 0),
                }
            )
            if len(out) >= target:
                break
        next_page = (data.get("metadata") or {}).get("nextPage")
        url = next_page
        time.sleep(0.35)
    path = OUT / f"{lane_key}_{nsfw.lower()}.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def hit(text: str, token: str) -> bool:
    t = token.lower()
    tl = text.lower()
    if re.search(r"[A-Za-z0-9_]", token):
        # word-ish boundary for alphanumeric tokens
        return re.search(rf"(?<![A-Za-z0-9_]){re.escape(t)}(?![A-Za-z0-9_])", tl) is not None
    return t in tl


def count_tokens(prompts: list[str], tokens: list[str]) -> list[tuple[str, int, float]]:
    n = len(prompts) or 1
    rows = []
    for tok in tokens:
        c = sum(1 for p in prompts if hit(p, tok))
        rows.append((tok, c, 100.0 * c / n))
    rows.sort(key=lambda x: (-x[1], x[0]))
    return rows


def woman_filter(rows: list[dict]) -> list[dict]:
    return [r for r in rows if WOMAN_RE.search(r["prompt"])]


def dialect_of(prompt: str) -> str:
    p = prompt.lower()
    pony_score = sum(
        1
        for t in ("score_9", "score_8_up", "1girl", "solo", "looking at viewer", "source_")
        if t in p
    )
    # NL heuristic: longer prose clauses, fewer commas relative to length, "a woman", "photo of"
    nl_score = sum(1 for t in ("a woman", "photo of", "photograph of", "wearing a", "standing in") if t in p)
    if pony_score >= 2 and nl_score == 0:
        return "pony_tags"
    if nl_score >= 1 and pony_score <= 1:
        return "sdxl_nl"
    if pony_score >= 1:
        return "mixed_pony"
    return "mixed_other"


def analyze_band(rows: list[dict]) -> dict:
    women = woman_filter(rows)
    prompts = [r["prompt"] for r in women]
    negs = [r["negative"] for r in women if r["negative"]]
    dialects = Counter(dialect_of(p) for p in prompts)
    return {
        "n_raw": len(rows),
        "n_with_prompt": len(rows),
        "n_woman": len(women),
        "n_with_neg": len(negs),
        "dialects": dict(dialects),
        "camera": count_tokens(prompts, CAMERA)[:40],
        "subject": count_tokens(prompts, SUBJECT)[:40],
        "act": count_tokens(prompts, ACT)[:40],
        "quality": count_tokens(prompts, QUALITY)[:40],
        "negatives": count_tokens(negs, NEG_COMMON)[:40] if negs else [],
        "sample_urls": [r["url"] for r in women[:8]],
        "top_neg_raw_chunks": top_neg_chunks(negs, 25),
    }


def top_neg_chunks(negs: list[str], k: int = 25) -> list[tuple[str, int]]:
    c: Counter[str] = Counter()
    for n in negs:
        for chunk in re.split(r"[,\\n]+", n):
            ch = " ".join(chunk.strip().lower().split())
            if 2 <= len(ch) <= 40:
                c[ch] += 1
    return c.most_common(k)


def main() -> None:
    summary: dict = {"lanes": {}, "method": {
        "sort": "Most Reactions",
        "period": "AllTime",
        "withMeta": True,
        "target_per_band": TARGET_PER_BAND,
        "woman_filter": WOMAN_RE.pattern,
    }}
    for lane_key in LANES:
        summary["lanes"][lane_key] = {"meta": LANES[lane_key], "bands": {}}
        for nsfw in NSFW_BANDS:
            print(f"fetch {lane_key} nsfw={nsfw} ...", flush=True)
            try:
                rows = fetch_lane(lane_key, nsfw)
            except Exception as e:
                print(f"  FAIL {e}", flush=True)
                summary["lanes"][lane_key]["bands"][nsfw] = {"error": str(e)}
                continue
            stats = analyze_band(rows)
            summary["lanes"][lane_key]["bands"][nsfw] = stats
            print(
                f"  raw={stats['n_raw']} woman={stats['n_woman']} neg={stats['n_with_neg']} "
                f"dialects={stats['dialects']}",
                flush=True,
            )
    out_path = OUT / "analysis_summary.json"
    out_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", out_path)


if __name__ == "__main__":
    main()
