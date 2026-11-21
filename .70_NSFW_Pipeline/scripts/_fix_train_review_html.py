#!/usr/bin/env python3
from __future__ import annotations

import html as H
import json
from pathlib import Path
from urllib.parse import quote

pack = Path(
    r"D:\.000_AI\.20_Matrix_Seeds\char_lora_datasets\kira_queen"
    r"\kira_queen_train_v2_20261012T194630Z"
)
man = json.loads((pack / "TRAIN_MANIFEST.json").read_text(encoding="utf-8"))

cards: list[str] = []
missing = 0
for f in man["files"]:
    dest = Path(f["dest"])
    img = pack / dest
    if not img.is_file():
        print("MISSING", dest)
        missing += 1
        continue
    txt = img.with_suffix(".txt")
    cap = txt.read_text(encoding="utf-8").strip() if txt.is_file() else f["caption"]
    href = "/".join(quote(part, safe="._-") for part in dest.as_posix().split("/"))
    cards.append(
        "<figure>"
        f"<img src='{href}' loading='lazy'/>"
        f"<figcaption><b>{H.escape(f['bucket'])}</b><br/>{H.escape(cap)}</figcaption>"
        "</figure>"
    )

doc = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"/>
<title>kira_queen train v2 NSFW</title>
<style>
body{{font-family:system-ui,sans-serif;background:#111;color:#eee;margin:1rem}}
h1{{font-size:1.2rem}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:12px}}
figure{{margin:0;background:#1a1a1a;padding:8px;border-radius:6px}}
img{{width:100%;height:280px;object-fit:cover;background:#000}}
figcaption{{font-size:11px;margin-top:6px;line-height:1.35;word-break:break-word}}
b{{color:#9cf}}
</style></head><body>
<h1>kira_queen train v2 NSFW ({len(cards)})</h1>
<p>nude_close / nude_far / lingerie — CRP v18. Paths URL-encoded for local file:// open.</p>
<div class="grid">
{chr(10).join(cards)}
</div></body></html>
"""
out = pack / "REVIEW.html"
out.write_text(doc, encoding="utf-8")
print(f"wrote {out} cards={len(cards)} missing={missing}")
