import json
import time
import urllib.request
from pathlib import Path

root = Path(r"D:/.000_AI/.20_Matrix_Seeds/_OUT/NSFW/Tests/PonyGroupLoraMatrix")
need = 96

for i in range(200):
    q = json.load(urllib.request.urlopen("http://127.0.0.1:8188/queue"))
    run = len(q.get("queue_running", []))
    pend = len(q.get("queue_pending", []))
    n = len(list(root.rglob("*.png"))) if root.exists() else 0
    print(f"t={i*20}s run={run} pend={pend} png={n}/{need}", flush=True)
    if run == 0 and pend == 0 and n >= need:
        break
    time.sleep(20)

print("DONE_POLL", n)
