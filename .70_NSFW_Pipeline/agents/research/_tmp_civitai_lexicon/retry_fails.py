import importlib.util
import json
import time
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "fa", Path(__file__).with_name("fetch_and_analyze.py")
)
fa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fa)

fails = [
    ("crp17", "None"),
    ("crp17", "Soft"),
    ("ultra_bsy_v20", "Soft"),
    ("pony_v6", "X"),
    ("crxl_v90", "Soft"),
    ("crxl_v90", "X"),
]
summary_path = Path(__file__).with_name("analysis_summary.json")
summary = json.loads(summary_path.read_text(encoding="utf-8"))

for lane, nsfw in fails:
    ok = False
    for attempt in range(1, 6):
        print(f"retry {lane} {nsfw} attempt {attempt}", flush=True)
        try:
            rows = fa.fetch_lane(lane, nsfw)
            stats = fa.analyze_band(rows)
            summary["lanes"][lane]["bands"][nsfw] = stats
            print(
                "  OK woman=%s neg=%s dialects=%s"
                % (stats["n_woman"], stats["n_with_neg"], stats["dialects"]),
                flush=True,
            )
            ok = True
            break
        except Exception as e:
            print("  FAIL %s" % e, flush=True)
            time.sleep(3 * attempt)
    if not ok:
        summary["lanes"][lane]["bands"][nsfw] = {"error": "persistent failure"}

summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
print("updated summary")
