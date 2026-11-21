import json
import time
import urllib.request
from pathlib import Path

roots = {
    "T2": Path(r"D:/.000_AI/.20_Matrix_Seeds/_OUT/NSFW/Tests/T2_Bare"),
    "T3": Path(r"D:/.000_AI/.20_Matrix_Seeds/_OUT/NSFW/Tests/T3_Bare"),
    "T4": Path(r"D:/.000_AI/.20_Matrix_Seeds/_OUT/NSFW/Tests/T4_Bare"),
}

for i in range(120):
    q = json.load(urllib.request.urlopen("http://127.0.0.1:8188/queue"))
    run = len(q.get("queue_running", []))
    pend = len(q.get("queue_pending", []))
    counts = {}
    for ck in ("pmp6", "cyber_xl"):
        n = 0
        for r in roots.values():
            d = r / ck
            if d.exists():
                n += len(list(d.glob("*.png")))
        counts[ck] = n
    print(
        f"t={i*20}s run={run} pend={pend} pmp6={counts['pmp6']} cyber={counts['cyber_xl']}",
        flush=True,
    )
    if run == 0 and pend == 0 and counts["pmp6"] >= 28 and counts["cyber_xl"] >= 28:
        break
    time.sleep(20)

print("DONE_POLL", counts)
