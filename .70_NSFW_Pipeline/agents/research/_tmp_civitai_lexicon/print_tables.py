import json
from pathlib import Path

s = json.loads(Path(__file__).with_name("analysis_summary.json").read_text(encoding="utf-8"))
parts = ["quality", "camera", "subject", "act", "negatives"]
for lane, ld in s["lanes"].items():
    print("====", lane, ld["meta"]["label"])
    for band, b in ld["bands"].items():
        if "error" in b:
            print(band, "ERROR", b["error"])
            continue
        print(
            "--",
            band,
            "woman=",
            b["n_woman"],
            "raw=",
            b["n_raw"],
            "neg=",
            b["n_with_neg"],
            "dial=",
            b["dialects"],
        )
        for part in parts:
            top = [(t, c, round(p, 1)) for t, c, p in b.get(part, []) if c > 0][:12]
            print(" ", part, top)
        print("  samples", b.get("sample_urls", [])[:4])
        print("  top_neg_chunks", b.get("top_neg_raw_chunks", [])[:12])
    print()
