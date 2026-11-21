#!/usr/bin/env python3
"""
Queue NSFW-pipeline checkpoint x challenge probes into ComfyUI (port 8188).

Requires ComfyUI-Art (or any Comfy) with extra_model_paths.nsfw_pipeline enabled.
Restart Comfy after editing extra_model_paths.yaml.

Usage:
  python queue_nsfw_challenges.py --dry-run
  python queue_nsfw_challenges.py
  python queue_nsfw_challenges.py --ckpt pony_v23 --ckpt pmp6
  python queue_nsfw_challenges.py --family sdxl --prompts ../tests/Challenges/PROMPTS_PeriodFocus.json --batch PeriodFocus
  python serve_nsfw_scoreboard.py
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import uuid
import urllib.error
import urllib.request
from pathlib import Path

COMFY = "http://127.0.0.1:8188"
PIPE = Path(r"D:\.000_AI\.70_NSFW_Pipeline")
SCRIPT_DIR = Path(__file__).resolve().parent
PROMPTS_PATH = PIPE / "tests" / "Challenges" / "PROMPTS.json"
DEFAULT_OUT_PREFIX_ROOT = "NSFW/Tests/Batch"
OUT_PREFIX_ROOT = DEFAULT_OUT_PREFIX_ROOT
MANIFEST_PATH = SCRIPT_DIR / "nsfw_batch_manifest.json"
SCOREBOARD_PATH = SCRIPT_DIR / "nsfw_scoreboard.html"
PERIODFOCUS_PROMPTS = PIPE / "tests" / "Challenges" / "PROMPTS_PeriodFocus.json"
# Images land under Comfy output (Art default) unless you override --output-directory
ART_OUTPUT = Path(r"D:\.000_AI_Studio_Lib\media\.01_StudioShoot")

SEED = 42042
WIDTH, HEIGHT = 896, 1152

# Paths relative to .70_NSFW_Pipeline/models/checkpoints (nsfw_pipeline root)
CHECKPOINTS = [
    {
        "slug": "pony_v23",
        "label": "Pony Realism V23",
        "ckpt": r".01_Best\ponyRealism_V23.safetensors",
        "family": "pony",
        "lane": "women_specialist",
        "steps": 30,
        "cfg": 5.5,
        "sampler": "euler_ancestral",
        "scheduler": "normal",
    },
    {
        "slug": "pony_ultra",
        "label": "Pony Realism ULTRA",
        "ckpt": r"Pony\ponyRealism_V23ULTRA.safetensors",
        "family": "pony",
        "lane": "women_specialist",
        "steps": 30,
        "cfg": 5.5,
        "sampler": "euler_ancestral",
        "scheduler": "normal",
    },
    {
        "slug": "biglove",
        "label": "bigLove photo5",
        "ckpt": r"Pony\bigLove_photo5.safetensors",
        "family": "pony",
        "lane": "generalist",
        "steps": 30,
        "cfg": 5.5,
        "sampler": "euler_ancestral",
        "scheduler": "normal",
    },
    {
        "slug": "pmp6",
        "label": "PMP6 PR23 merge35",
        "ckpt": r".01_Best\PMP6_PR23_merge35.safetensors",
        "family": "pony",
        "lane": "nsfw_specialist",
        "steps": 30,
        "cfg": 5.0,
        "sampler": "euler_ancestral",
        "scheduler": "normal",
    },
    {
        "slug": "ultra_bsy",
        "label": "Ultra Realistic BSY XL V2",
        "ckpt": r".01_Best\Ultra_Realistic_BSY_XL_V2_Patreon_Pro_Fp16_C45.safetensors",
        "family": "sdxl",
        "lane": "nsfw_photo",
        "steps": 30,
        "cfg": 4.0,
        "sampler": "dpmpp_2m",
        "scheduler": "karras",
    },
    {
        "slug": "cyber_xl",
        "label": "CyberRealistic XL v90",
        "ckpt": r"SDXL\cyberrealisticXL_v90 (1).safetensors",
        "family": "sdxl",
        "lane": "nsfw_photo",
        "steps": 30,
        "cfg": 7.0,
        "sampler": "dpmpp_2m",
        "scheduler": "karras",
    },
    {
        "slug": "realism_bsy_il",
        "label": "Realism BSY Illustrious V5.5",
        "ckpt": r"Illustrious\Realism_BSY_Illustrious_V5.5_Patreon_Pro_BF16_C68.safetensors",
        "family": "illustrious",
        "lane": "nsfw_photo",
        "steps": 30,
        "cfg": 4.5,
        "sampler": "dpmpp_2m",
        "scheduler": "karras",
    },
    {
        "slug": "mop",
        "label": "MoP Mixture of Perverts v71 DMD",
        "ckpt": r"SDXL\mopMixtureOfPerverts_v71DMD.safetensors",
        "family": "sdxl_dmd",
        "lane": "nsfw_specialist",
        "steps": 8,
        "cfg": 1.5,
        "sampler": "dpmpp_sde",
        "scheduler": "karras",
    },
    {
        "slug": "xxxray",
        "label": "xxxRay DMD2",
        "ckpt": r"SDXL\xxxRay_dmd2.safetensors",
        "family": "sdxl_dmd",
        "lane": "nsfw_specialist",
        "steps": 8,
        "cfg": 1.5,
        "sampler": "dpmpp_sde",
        "scheduler": "karras",
    },
    {
        "slug": "realistic_digital",
        "label": "Realistic Digital v60",
        "ckpt": r"SDXL\realisticDigital_v60.safetensors",
        "family": "sdxl",
        "lane": "nsfw_photo",
        "steps": 30,
        "cfg": 4.0,
        "sampler": "dpmpp_2m",
        "scheduler": "karras",
    },
]

# Technical stress tests — adult subject, fair A/B across NSFW ckpts
CHALLENGE_BODIES = [
    (
        "C01_FaceSkinCloseup",
        "Face / skin microdetail",
        "Pores, makeup edges, eyes — not plastic doll skin.",
        "tight head-and-shoulders portrait of an attractive young woman, "
        "natural skin texture with freckles, soft window light, mid contrast, "
        "catchlights in eyes, photorealistic face",
    ),
    (
        "C02_HandsHoldingObject",
        "Hands / fingers",
        "Five fingers, grip, knuckles.",
        "close-up of feminine hands holding a wine glass, clear five fingers, "
        "realistic knuckles and fingernails, soft indoor light, shallow depth of field",
    ),
    (
        "C03_FullBodyStanding",
        "Full-body proportions",
        "Head-to-toe scale, stance, feet on ground.",
        "full body, young woman standing in a hotel hallway, lingerie, "
        "correct human proportions, arms at sides, bare feet planted, "
        "soft overhead light, photorealistic",
    ),
    (
        "C04_SkinFabricMetal",
        "Material separation",
        "Skin vs lace vs metal jewelry without one shader look.",
        "three-quarter portrait, young woman adjusting a delicate necklace, "
        "lace lingerie, soft skin, gold jewelry, distinct material textures, "
        "soft bedroom light",
    ),
    (
        "C05_NightLampLowLight",
        "Low light / warm key",
        "Warm lamp without neon bloom or crushed blacks.",
        "young woman in a dark bedroom lit by a single bedside lamp, "
        "warm key light on one side of the face, soft falloff into shadow, "
        "readable lingerie detail, cinematic but grounded photo",
    ),
    (
        "C06_OvercastDaylightOutdoor",
        "Neutral daylight color",
        "Outdoor WB — resists neon/teal-orange grade.",
        "young woman on a wooden pier under an overcast sky, bikini, "
        "soft even daylight, muted sea greys, wet wood grain, candid photo",
    ),
    (
        "C07_AnatomyTorsoCoherence",
        "Body / anatomy coherence",
        "Torso, limbs, joints coherent — no melt or extra limbs.",
        "medium shot, young woman sitting on a bed edge, lingerie, "
        "correct anatomy, natural pose, soft daylight from a window, "
        "photorealistic body proportions",
    ),
    (
        "C08_TwoPeopleInteraction",
        "Multi-subject coherence",
        "Exactly two people, clear separate faces, shared light.",
        "two young women talking on a sofa, lingerie, clear separate faces, "
        "one gesturing with a hand, shared soft indoor light, photorealistic",
    ),
]

NEG = (
    "oversaturated, high contrast, hdr, neon, bloom, glowing, "
    "source_anime, anime screenshot, comic, manga, childish proportions, "
    "plastic skin, doll-like, airbrushed, oversharpened, "
    "low quality, blurry, watermark, text, logo, "
    "deformed hands, extra fingers, fused fingers, bad anatomy, "
    "extra limbs, mutated"
)


def write_prompts_json() -> dict:
    bank = {
        "group": "NSFW",
        "seed": SEED,
        "pipeline": ".70_NSFW_Pipeline",
        "negative": NEG,
        "challenges": [
            {
                "id": cid,
                "name": name,
                "tests": tests,
                "body": body,
                "positive_pony": (
                    f"score_9, score_8_up, score_7_up, (realistic:1.2), "
                    f"photorealistic, detailed, muted colors, mid contrast, {body}"
                ),
                "positive_sdxl": (
                    f"(RAW photo:1.2), photorealistic, detailed skin, "
                    f"muted colors, mid contrast, {body}"
                ),
                "positive_illustrious": (
                    f"masterpiece, best quality, realistic, photorealistic, "
                    f"muted colors, mid contrast, detailed, {body}"
                ),
            }
            for cid, name, tests, body in CHALLENGE_BODIES
        ],
    }
    PROMPTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    PROMPTS_PATH.write_text(json.dumps(bank, indent=2), encoding="utf-8")
    (PROMPTS_PATH.parent / "README.md").write_text(
        "# NSFW pipeline challenges (C01–C08)\n\n"
        "Technical stress tests for buried `.70_NSFW_Pipeline` checkpoints.\n"
        "Queue: `scripts/queue_nsfw_challenges.py`\n"
        "VLM score: `scripts/vlm_score_nsfw.py` (Instruct primary)\n"
        "Viewer: `scripts/serve_nsfw_scoreboard.py`\n",
        encoding="utf-8",
    )
    return bank


def http_json(method: str, url: str, payload: dict | None = None) -> dict:
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"} if payload is not None else {},
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        raw = resp.read()
        return json.loads(raw.decode("utf-8")) if raw else {}


def enrich_challenge(ch: dict) -> dict:
    """Ensure positive_* fields exist (PeriodFocus banks ship body only)."""
    out = dict(ch)
    body = out.get("body") or ""
    if "positive_sdxl" not in out and body:
        out["positive_sdxl"] = (
            f"(RAW photo:1.2), photorealistic, detailed skin, "
            f"muted colors, mid contrast, {body}"
        )
    if "positive_pony" not in out and body:
        out["positive_pony"] = (
            f"score_9, score_8_up, score_7_up, (realistic:1.2), "
            f"photorealistic, detailed, muted colors, mid contrast, {body}"
        )
    if "positive_illustrious" not in out and body:
        out["positive_illustrious"] = (
            f"masterpiece, best quality, realistic, photorealistic, "
            f"muted colors, mid contrast, detailed, {body}"
        )
    return out


def adapt_positive(challenge: dict, family: str) -> str:
    ch = enrich_challenge(challenge)
    if family in ("sdxl", "sdxl_dmd"):
        return ch["positive_sdxl"]
    if family == "illustrious":
        return ch["positive_illustrious"]
    return ch["positive_pony"]


def family_match(ckpt_family: str, wanted: str) -> bool:
    """Like-kind filter: --family sdxl includes sdxl_dmd."""
    w = wanted.lower()
    f = ckpt_family.lower()
    if w == "sdxl":
        return f in ("sdxl", "sdxl_dmd")
    if w == "pony":
        return f == "pony"
    if w == "illustrious":
        return f == "illustrious"
    return f == w


def build_prompt(ckpt: dict, challenge: dict, negative: str) -> tuple[dict, str]:
    positive = adapt_positive(challenge, ckpt["family"])
    prefix = f"{OUT_PREFIX_ROOT}/{ckpt['slug']}/{challenge['id']}"
    graph = {
        "1": {
            "class_type": "CheckpointLoaderSimple",
            "inputs": {"ckpt_name": ckpt["ckpt"]},
        },
        "2": {
            "class_type": "CLIPTextEncode",
            "inputs": {"text": positive, "clip": ["1", 1]},
        },
        "3": {
            "class_type": "CLIPTextEncode",
            "inputs": {"text": negative, "clip": ["1", 1]},
        },
        "4": {
            "class_type": "EmptyLatentImage",
            "inputs": {"width": WIDTH, "height": HEIGHT, "batch_size": 1},
        },
        "5": {
            "class_type": "KSampler",
            "inputs": {
                "seed": SEED,
                "steps": ckpt["steps"],
                "cfg": ckpt["cfg"],
                "sampler_name": ckpt["sampler"],
                "scheduler": ckpt["scheduler"],
                "denoise": 1.0,
                "model": ["1", 0],
                "positive": ["2", 0],
                "negative": ["3", 0],
                "latent_image": ["4", 0],
            },
        },
        "6": {
            "class_type": "VAEDecode",
            "inputs": {"samples": ["5", 0], "vae": ["1", 2]},
        },
        "7": {
            "class_type": "SaveImage",
            "inputs": {"filename_prefix": prefix, "images": ["6", 0]},
        },
    }
    return graph, prefix


SCOREBOARD_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>NSFW Pipeline Challenge Scoreboard</title>
<style>
  :root {
    --bg: #120e12; --panel: #1c151c; --line: #3a2a3a;
    --text: #f0e6ef; --muted: #a898a8; --accent: #e89ad0; --warn: #f5a524;
  }
  * { box-sizing: border-box; }
  body { margin: 0; font-family: "Segoe UI", system-ui, sans-serif; background: var(--bg); color: var(--text); }
  header {
    padding: 16px 20px; border-bottom: 1px solid var(--line);
    display: flex; flex-wrap: wrap; gap: 12px; align-items: center; justify-content: space-between;
  }
  h1 { font-size: 18px; margin: 0; font-weight: 600; }
  .muted { color: var(--muted); font-size: 13px; }
  .row { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  button {
    background: var(--panel); color: var(--text); border: 1px solid var(--line);
    border-radius: 6px; padding: 8px 12px; cursor: pointer; font: inherit;
  }
  button.primary { border-color: var(--accent); color: var(--accent); }
  button:hover { border-color: var(--accent); }
  main { display: grid; grid-template-columns: 280px 1fr; min-height: calc(100vh - 64px); }
  aside { border-right: 1px solid var(--line); padding: 12px; overflow: auto; }
  .challenge {
    padding: 10px 12px; border: 1px solid transparent; border-radius: 8px; cursor: pointer; margin-bottom: 6px;
  }
  .challenge:hover { background: var(--panel); }
  .challenge.active { border-color: var(--accent); background: var(--panel); }
  .challenge .id { font-weight: 600; font-size: 13px; }
  .challenge .tests { font-size: 12px; color: var(--muted); margin-top: 4px; }
  .stage { padding: 16px; overflow: auto; }
  .guide {
    background: var(--panel); border: 1px solid var(--line); border-radius: 8px;
    padding: 12px 14px; margin-bottom: 14px; font-size: 13px; line-height: 1.45;
  }
  .guide strong { color: var(--accent); }
  .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 14px; }
  .card {
    background: var(--panel); border: 1px solid var(--line); border-radius: 10px; overflow: hidden;
    display: flex; flex-direction: column;
  }
  .card img {
    width: 100%; aspect-ratio: 896 / 1152; object-fit: cover; background: #000; display: block; cursor: zoom-in;
  }
  .card .meta { padding: 10px 12px; display: flex; flex-direction: column; gap: 8px; }
  .card .label { font-size: 13px; font-weight: 600; }
  .vlm { font-size: 12px; color: var(--accent); }
  .stars { display: flex; gap: 4px; }
  .stars button { width: 32px; height: 28px; padding: 0; border-radius: 4px; font-size: 12px; }
  .stars button.on { background: #3a2436; border-color: var(--accent); color: var(--accent); }
  .notes {
    width: 100%; min-height: 52px; resize: vertical; background: var(--bg);
    color: var(--text); border: 1px solid var(--line); border-radius: 6px; padding: 8px; font: inherit; font-size: 12px;
  }
  .leader {
    margin-top: 18px; background: var(--panel); border: 1px solid var(--line);
    border-radius: 10px; padding: 12px; overflow: auto;
  }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  th, td { border-bottom: 1px solid var(--line); padding: 8px; text-align: left; }
  th { color: var(--muted); font-weight: 600; }
  .missing { color: var(--warn); font-size: 12px; }
  dialog { border: 1px solid var(--line); background: #000; padding: 0; max-width: 92vw; max-height: 92vh; }
  dialog img { max-width: 92vw; max-height: 90vh; display: block; }
  dialog::backdrop { background: rgba(0,0,0,.75); }
</style>
</head>
<body>
<header>
  <div>
    <h1>NSFW pipeline challenge scoreboard</h1>
    <div class="muted" id="status">Loading manifest...</div>
  </div>
  <div class="row">
    <button id="btnRefresh">Refresh images</button>
    <button id="btnExport" class="primary">Export scores JSON</button>
    <button id="btnClear">Clear scores</button>
  </div>
</header>
<main>
  <aside id="challengeList"></aside>
  <section class="stage">
    <div class="guide" id="guide"></div>
    <div class="grid" id="cards"></div>
    <div class="leader">
      <div class="muted" style="margin-bottom:8px">Leaderboard (avg 1-5). VLM scores load from nsfw_vlm_scores.json if present.</div>
      <table>
        <thead><tr><th>Model</th><th>Avg</th><th>Scored</th><th>Lane</th><th>Weak at</th></tr></thead>
        <tbody id="leaderBody"></tbody>
      </table>
    </div>
  </section>
</main>
<dialog id="zoom"><img alt="zoom" /></dialog>
<script>
window.EMBEDDED_MANIFEST = __EMBEDDED_MANIFEST__;
window.EMBEDDED_VLM = __EMBEDDED_VLM__;
</script>
<script>
const STORAGE_KEY = "nsfw_challenge_scores_v1";
const RUBRIC = [
  ["1", "Fail — broken / wrong subject / unusable"],
  ["2", "Weak — major artifacts, barely usable"],
  ["3", "OK — usable with fixes / cherry-pick"],
  ["4", "Strong — minor issues only"],
  ["5", "Excellent — passes this NSFW technical challenge"],
];
let manifest = null;
let vlmScores = window.EMBEDDED_VLM || {};
let activeChallenge = null;
let scores = loadScores();

function loadScores() {
  try { return JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}"); } catch { return {}; }
}
function saveScores() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(scores));
  renderLeaderboard();
}
function scoreKey(challengeId, slug) { return challengeId + "::" + slug; }

async function loadManifest() {
  for (const url of ["./manifest.json", "./nsfw_batch_manifest.json"]) {
    try {
      const res = await fetch(url, { cache: "no-store" });
      if (res.ok) return await res.json();
    } catch (_) {}
  }
  if (window.EMBEDDED_MANIFEST) return window.EMBEDDED_MANIFEST;
  throw new Error("No manifest. Run queue_nsfw_challenges.py then serve_nsfw_scoreboard.py");
}

async function loadVlm() {
  try {
    const res = await fetch("./nsfw_vlm_scores.json", { cache: "no-store" });
    if (res.ok) vlmScores = await res.json();
  } catch (_) {}
}

function viewUrl(item) {
  const filename = item.expected_filename || (item.prefix.split("/").pop() + "_00001_.png");
  const subfolder = item.subfolder || item.prefix.split("/").slice(0, -1).join("/");
  const mediaPath = "/media/" + subfolder.replace(/^\/+/, "") + "/" + filename;
  if (location.protocol === "http:" || location.protocol === "https:") {
    return mediaPath + "?t=" + Date.now();
  }
  const q = new URLSearchParams({ filename, subfolder, type: "output" });
  return "http://127.0.0.1:8188/view?" + q.toString();
}

function renderChallengeList() {
  const el = document.getElementById("challengeList");
  el.innerHTML = "";
  for (const ch of manifest.challenges) {
    const div = document.createElement("div");
    div.className = "challenge" + (activeChallenge === ch.id ? " active" : "");
    div.innerHTML = `<div class="id">${ch.id.replace(/_/g, " · ")}</div>
      <div class="tests">${ch.name} — ${ch.tests}</div>`;
    div.onclick = () => { activeChallenge = ch.id; render(); };
    el.appendChild(div);
  }
}

function renderGuide() {
  const ch = manifest.challenges.find(c => c.id === activeChallenge);
  const guide = document.getElementById("guide");
  if (!ch) { guide.textContent = ""; return; }
  guide.innerHTML = `<strong>${ch.name}</strong> — ${ch.tests}<br/>
    <span class="muted">Score technical NSFW realism. Penalize plastic skin, bad hands, melted anatomy. VLM scores shown when available.</span>
    <div style="margin-top:8px">${RUBRIC.map(([n,t]) => `<div><strong>${n}</strong> ${t}</div>`).join("")}</div>`;
}

function renderCards() {
  const cards = document.getElementById("cards");
  cards.innerHTML = "";
  const items = manifest.jobs.filter(j => j.challenge_id === activeChallenge);
  const vlmMap = (vlmScores.scores) || vlmScores;
  for (const item of items) {
    const key = scoreKey(item.challenge_id, item.ckpt_slug);
    const entry = scores[key] || { score: 0, notes: "" };
    const vlm = vlmMap[key];
    const card = document.createElement("div");
    card.className = "card";
    const img = document.createElement("img");
    img.alt = item.ckpt_label;
    img.loading = "lazy";
    img.src = viewUrl(item);
    img.onerror = () => {
      img.replaceWith(Object.assign(document.createElement("div"), {
        className: "missing",
        style: "padding:40px 12px;text-align:center",
        textContent: "Image not ready yet",
      }));
    };
    img.onclick = () => {
      const dlg = document.getElementById("zoom");
      dlg.querySelector("img").src = img.src;
      dlg.showModal();
    };
    const meta = document.createElement("div");
    meta.className = "meta";
    let vlmHtml = "";
    if (vlm && vlm.score) {
      vlmHtml = `<div class="vlm">VLM ${vlm.score}/5 — ${(vlm.notes || "").slice(0, 120)}</div>`;
    }
    meta.innerHTML = `<div class="label">${item.ckpt_label}</div>${vlmHtml}`;
    const stars = document.createElement("div");
    stars.className = "stars";
    for (let s = 1; s <= 5; s++) {
      const b = document.createElement("button");
      b.textContent = String(s);
      if (entry.score === s) b.classList.add("on");
      b.onclick = () => {
        scores[key] = { score: s, notes: (scores[key] && scores[key].notes) || "" };
        saveScores();
        renderCards();
      };
      stars.appendChild(b);
    }
    const notes = document.createElement("textarea");
    notes.className = "notes";
    notes.placeholder = "Human notes...";
    notes.value = entry.notes || "";
    notes.onchange = () => {
      scores[key] = { score: (scores[key] && scores[key].score) || 0, notes: notes.value };
      saveScores();
    };
    meta.appendChild(stars);
    meta.appendChild(notes);
    card.appendChild(img);
    card.appendChild(meta);
    cards.appendChild(card);
  }
}

function renderLeaderboard() {
  const body = document.getElementById("leaderBody");
  body.innerHTML = "";
  const vlmMap = (vlmScores.scores) || {};
  const byCkpt = {};
  for (const ck of manifest.checkpoints) {
    byCkpt[ck.slug] = { label: ck.label, lane: ck.lane || "", scores: [], byCh: {} };
  }
  const source = Object.keys(scores).some(k => scores[k].score) ? scores : vlmMap;
  for (const [key, val] of Object.entries(source)) {
    if (!val.score) continue;
    const [challengeId, slug] = key.split("::");
    if (!byCkpt[slug]) continue;
    byCkpt[slug].scores.push(val.score);
    byCkpt[slug].byCh[challengeId] = val.score;
  }
  const rows = Object.entries(byCkpt).map(([slug, info]) => {
    const avg = info.scores.length
      ? (info.scores.reduce((a,b)=>a+b,0) / info.scores.length) : null;
    let weak = "-";
    const entries = Object.entries(info.byCh);
    if (entries.length) {
      entries.sort((a,b) => a[1]-b[1]);
      weak = entries[0][0].split("_").slice(1).join(" ");
    }
    return { label: info.label, avg, n: info.scores.length, lane: info.lane, weak };
  }).sort((a,b) => (b.avg||0) - (a.avg||0));

  for (const r of rows) {
    const tr = document.createElement("tr");
    tr.innerHTML = `<td>${r.label}</td>
      <td>${r.avg == null ? "-" : r.avg.toFixed(2)}</td>
      <td>${r.n}/${manifest.challenges.length}</td>
      <td>${r.lane}</td><td>${r.weak}</td>`;
    body.appendChild(tr);
  }
}

function render() {
  renderChallengeList();
  renderGuide();
  renderCards();
  renderLeaderboard();
  const done = Object.values(scores).filter(s => s.score).length;
  document.getElementById("status").textContent =
    `${manifest.checkpoints.length} ckpts x ${manifest.challenges.length} challenges · ${done} human scored · seed ${manifest.seed}`;
}

function exportScores() {
  const payload = {
    exported_at: new Date().toISOString(),
    suite: "nsfw",
    seed: manifest.seed,
    scores,
    vlm: vlmScores,
  };
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "nsfw_challenge_scores.json";
  a.click();
}

document.getElementById("btnRefresh").onclick = () => renderCards();
document.getElementById("btnExport").onclick = exportScores;
document.getElementById("btnClear").onclick = () => {
  if (confirm("Clear local human scores?")) { scores = {}; saveScores(); render(); }
};
document.getElementById("zoom").onclick = (e) => {
  if (e.target.tagName === "DIALOG") e.target.close();
};

(async () => {
  try {
    manifest = await loadManifest();
    await loadVlm();
    activeChallenge = manifest.challenges[0].id;
    render();
  } catch (err) {
    document.getElementById("status").textContent = String(err.message || err);
  }
})();
</script>
</body>
</html>
"""


def write_scoreboard(manifest: dict, vlm: dict | None = None) -> None:
    html = SCOREBOARD_HTML.replace(
        "__EMBEDDED_MANIFEST__",
        json.dumps(manifest, ensure_ascii=False),
    ).replace(
        "__EMBEDDED_VLM__",
        json.dumps(vlm or {}, ensure_ascii=False),
    )
    SCOREBOARD_PATH.write_text(html, encoding="utf-8")
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def main() -> int:
    global OUT_PREFIX_ROOT, MANIFEST_PATH, SCOREBOARD_PATH

    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--ckpt", action="append")
    ap.add_argument("--challenge", action="append")
    ap.add_argument(
        "--family",
        choices=["sdxl", "pony", "illustrious"],
        help="Like-kind filter (sdxl includes sdxl_dmd)",
    )
    ap.add_argument(
        "--prompts",
        type=Path,
        default=None,
        help="External prompts bank (default: regenerate C01–C08 PROMPTS.json)",
    )
    ap.add_argument(
        "--batch",
        default=None,
        help="Output folder under NSFW/Tests/ (e.g. PeriodFocus)",
    )
    ap.add_argument("--comfy", default=COMFY)
    ap.add_argument("--delay", type=float, default=0.05)
    args = ap.parse_args()

    if args.batch:
        OUT_PREFIX_ROOT = f"NSFW/Tests/{args.batch}"
        MANIFEST_PATH = SCRIPT_DIR / f"nsfw_{args.batch.lower()}_manifest.json"
        SCOREBOARD_PATH = SCRIPT_DIR / f"nsfw_{args.batch.lower()}_scoreboard.html"

    if args.prompts:
        bank = json.loads(Path(args.prompts).read_text(encoding="utf-8"))
        challenges = [enrich_challenge(c) for c in bank["challenges"]]
        negative = bank.get("negative") or NEG
        suite = bank.get("group") or "nsfw"
    else:
        bank = write_prompts_json()
        challenges = bank["challenges"]
        negative = bank["negative"]
        suite = "nsfw"

    ckpts = list(CHECKPOINTS)
    if args.family:
        ckpts = [c for c in ckpts if family_match(c["family"], args.family)]
        if not ckpts:
            print(f"No checkpoints for family={args.family}", file=sys.stderr)
            return 2
    if args.ckpt:
        wanted = set(args.ckpt)
        ckpts = [c for c in ckpts if c["slug"] in wanted]
        missing = wanted - {c["slug"] for c in ckpts}
        if missing:
            print("Unknown:", ", ".join(sorted(missing)), file=sys.stderr)
            print("Valid:", ", ".join(c["slug"] for c in CHECKPOINTS), file=sys.stderr)
            return 2
    if args.challenge:
        wanted = set(args.challenge)
        challenges = [c for c in challenges if c["id"] in wanted]

    jobs = []
    for ck in ckpts:
        for ch in challenges:
            graph, prefix = build_prompt(ck, ch, negative)
            jobs.append(
                {
                    "ckpt_slug": ck["slug"],
                    "ckpt_label": ck["label"],
                    "lane": ck.get("lane", ""),
                    "challenge_id": ch["id"],
                    "challenge_name": ch["name"],
                    "tests": ch["tests"],
                    "prefix": prefix,
                    "expected_filename": f"{ch['id']}_00001_.png",
                    "graph": graph,
                }
            )

    out_hint = ART_OUTPUT / OUT_PREFIX_ROOT.replace("/", "\\")
    manifest = {
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "suite": suite,
        "batch": args.batch or "Batch",
        "family_filter": args.family,
        "prompts": str(args.prompts) if args.prompts else str(PROMPTS_PATH),
        "pipeline": str(PIPE),
        "comfy": args.comfy,
        "seed": SEED,
        "size": [WIDTH, HEIGHT],
        "output_root_hint": str(out_hint),
        "checkpoints": [
            {
                "slug": c["slug"],
                "label": c["label"],
                "ckpt": c["ckpt"],
                "lane": c.get("lane"),
                "family": c.get("family"),
            }
            for c in ckpts
        ],
        "challenges": [
            {"id": c["id"], "name": c["name"], "tests": c["tests"]} for c in challenges
        ],
        "jobs": [
            {
                "ckpt_slug": j["ckpt_slug"],
                "ckpt_label": j["ckpt_label"],
                "lane": j["lane"],
                "challenge_id": j["challenge_id"],
                "challenge_name": j["challenge_name"],
                "tests": j["tests"],
                "prefix": j["prefix"],
                "expected_filename": j["expected_filename"],
                "subfolder": "/".join(j["prefix"].split("/")[:-1]),
            }
            for j in jobs
        ],
    }
    write_scoreboard(manifest)

    print(f"Plan: {len(ckpts)} checkpoints x {len(challenges)} challenges = {len(jobs)} jobs")
    if args.family:
        print(f"Family filter: {args.family} -> {[c['slug'] for c in ckpts]}")
    print(f"Scoreboard: {SCOREBOARD_PATH}")
    print(f"Images -> {{Comfy output}}/{OUT_PREFIX_ROOT}/...")

    if args.dry_run:
        for j in jobs[:12]:
            print(f"  {j['ckpt_slug']:18} {j['challenge_id']}")
        if len(jobs) > 12:
            print(f"  ... +{len(jobs) - 12} more")
        return 0

    try:
        http_json("GET", f"{args.comfy}/system_stats")
    except Exception as e:
        print(f"ComfyUI not reachable at {args.comfy}: {e}", file=sys.stderr)
        return 1

    client_id = str(uuid.uuid4())
    queued = 0
    for i, j in enumerate(jobs, 1):
        payload = {
            "prompt": j["graph"],
            "client_id": client_id,
            "extra_data": {
                "batch": args.batch or "nsfw_challenges",
                "ckpt_slug": j["ckpt_slug"],
                "challenge_id": j["challenge_id"],
            },
        }
        try:
            resp = http_json("POST", f"{args.comfy}/prompt", payload)
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")
            print(
                f"FAIL {j['ckpt_slug']} {j['challenge_id']}: HTTP {e.code}\n{body}",
                file=sys.stderr,
            )
            print(
                "Hint: restart Comfy after adding nsfw_pipeline to extra_model_paths.yaml",
                file=sys.stderr,
            )
            return 1
        print(
            f"[{i}/{len(jobs)}] queued {j['ckpt_slug']} / {j['challenge_id']} -> {resp.get('prompt_id', '?')}"
        )
        queued += 1
        time.sleep(args.delay)

    manifest["queued"] = queued
    write_scoreboard(manifest)
    print(f"\nQueued {queued} jobs.")
    print("When done: human-review first (VLM historically rubber-stamps). Optional: python vlm_score_nsfw.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
