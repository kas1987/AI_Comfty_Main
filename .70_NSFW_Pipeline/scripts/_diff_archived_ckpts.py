"""Compare archive metadata checkpoint inventory vs current disk."""
from __future__ import annotations

import csv
import json
import re
from collections import Counter
from pathlib import Path

ARCH = Path(r"D:/.000_AI/.70_NSFW_Pipeline/archive/.01_OUT")
CKPT_ROOTS = [
    Path(r"D:/.000_AI/Models/checkpoints"),
    Path(r"D:/.000_AI/.70_NSFW_Pipeline/models/checkpoints"),
]

SAFETENSORS_RE = re.compile(r"[\w.\-\\/ ]+\.safetensors", re.I)


def norm(name: str) -> str:
    return Path(str(name).replace("\\", "/")).name.lower()


# --- current disk ---
current_files: dict[str, str] = {}
for root in CKPT_ROOTS:
    if not root.exists():
        continue
    for p in root.rglob("*.safetensors"):
        current_files[p.name.lower()] = str(p)

print("=== CURRENT CHECKPOINTS ON DISK ===")
for k in sorted(current_files):
    print(" ", current_files[k])

# --- Best Practices ---
bp = (ARCH / "00_ComfyUI_Best_Practices.md").read_text(encoding="utf-8", errors="replace")
bp_ckpts = sorted({norm(m) for m in SAFETENSORS_RE.findall(bp) if "lora" not in m.lower()})

# --- Master Registry ---
reg = json.loads((ARCH / "00_ComfyUI_Master_Registry.json").read_text(encoding="utf-8"))
reg_ckpts: set[str] = set()
for line in (reg.get("meta") or {}).get("checkpoint_lines", {}).values():
    for m in SAFETENSORS_RE.findall(str(line)):
        reg_ckpts.add(norm(m))


def walk(o):
    if isinstance(o, dict):
        for k, v in o.items():
            if k in ("checkpoint", "ckpt_name", "ckpt") and isinstance(v, str) and v.endswith(
                ".safetensors"
            ):
                reg_ckpts.add(norm(v))
            if k == "checkpoint_path" and isinstance(v, str):
                reg_ckpts.add(norm(v))
            walk(v)
    elif isinstance(o, list):
        for x in o:
            walk(x)


walk(reg)

# --- Catalog ---
cat = json.loads((ARCH / "00_ComfyUI_Catalog.json").read_text(encoding="utf-8"))
cat_ckpts: Counter = Counter()


def walk_cat(o):
    if isinstance(o, dict):
        for k, v in o.items():
            if k in ("checkpoint", "ckpt_name", "ckpt", "model") and isinstance(v, str):
                if v.lower().endswith(".safetensors"):
                    cat_ckpts[norm(v)] += 1
                elif "safetensors" in v.lower() or "pony" in v.lower() or "bsy" in v.lower():
                    cat_ckpts[norm(v) if v.endswith(".safetensors") else v.lower()] += 1
            walk_cat(v)
    elif isinstance(o, list):
        for x in o:
            walk_cat(x)


walk_cat(cat)
# also scan raw text for safetensors
raw_cat = (ARCH / "00_ComfyUI_Catalog.json").read_text(encoding="utf-8", errors="replace")
for m in SAFETENSORS_RE.findall(raw_cat):
    if "lora" not in m.lower():
        cat_ckpts[norm(m)] += 0  # ensure present

# --- CSV ---
csv_path = ARCH / "00_Folders_Metadata_Summary.csv"
csv_ckpts: set[str] = set()
csv_rows_preview = []
with csv_path.open(encoding="utf-8", errors="replace", newline="") as f:
    reader = csv.DictReader(f)
    fields = reader.fieldnames or []
    for i, row in enumerate(reader):
        blob = " ".join(str(v) for v in row.values() if v)
        for m in SAFETENSORS_RE.findall(blob):
            if "lora" not in m.lower():
                csv_ckpts.add(norm(m))
        # also folder names that look like ckpt projects
        for key in ("folder", "name", "path", "Folder", "Name", "Path", "relative_path"):
            if key in row and row[key]:
                val = row[key]
                if any(
                    x in val.lower()
                    for x in (
                        "pony",
                        "bsy",
                        "pmp",
                        "biglove",
                        "illustrious",
                        "cyber",
                        "mop",
                        "babes",
                        "realism",
                        "ultra",
                        "xxx",
                        "lucent",
                        "juggernaut",
                        "epic",
                    )
                ):
                    csv_rows_preview.append(val)
        if i > 5000:
            break

print("\nCSV fields:", fields)
print("CSV sample interesting paths:", sorted(set(csv_rows_preview))[:40])

# Also pull checkpoint table from Best Practices markdown
print("\n=== BEST PRACTICES mentioned .safetensors (non-lora heuristic) ===")
for c in bp_ckpts:
    print(" ", c)

print("\n=== REGISTRY unique checkpoints ===")
for c in sorted(reg_ckpts):
    print(" ", c)

print("\n=== CATALOG unique checkpoints ===")
for c, n in sorted(cat_ckpts.items(), key=lambda x: (-x[1], x[0])):
    if c.endswith(".safetensors") or "safetensors" in c:
        print(f"  {n:5} {c}")

print("\n=== CSV unique .safetensors ===")
for c in sorted(csv_ckpts):
    print(" ", c)

# Union of historical
historical = set(bp_ckpts) | reg_ckpts | {c for c in cat_ckpts if c.endswith(".safetensors")} | csv_ckpts

# Also parse Best Practices checkpoint table names that might not end with full filename
# From earlier read: babesByStableYogiPony_v60BF16, z_image_turbo, etc.
for m in re.findall(r"`([^`]+\.safetensors)`", bp):
    historical.add(norm(m))
for m in re.findall(r"\|\s*`([^`]+)`\s*\|\s*Pony", bp):
    historical.add(norm(m if m.endswith(".safetensors") else m + ".safetensors"))

print("\n=== HISTORICAL UNION vs CURRENT ===")
missing = []
present = []
fuzzy = []
for h in sorted(historical):
    if h in current_files:
        present.append(h)
        continue
    # fuzzy stem match
    stem = Path(h).stem.lower()
    hits = [c for c in current_files if stem in c or c.replace(".safetensors", "") in stem]
    if hits:
        fuzzy.append((h, hits[0]))
    else:
        missing.append(h)

print(f"\nPRESENT ({len(present)}):")
for x in present:
    print(" ", x, "->", current_files[x])
print(f"\nFUZZY/RENAMED? ({len(fuzzy)}):")
for h, c in fuzzy:
    print(f"  archive:{h}  ~disk:{c}")
print(f"\nMISSING FROM DISK ({len(missing)}):")
for x in missing:
    print(" ", x)

# library checkpoints.json active list for cross-check
lib = Path(r"D:/.000_AI/ComfyUI-Art/library/checkpoints.json")
if lib.exists():
    data = json.loads(lib.read_text(encoding="utf-8"))
    entries = data if isinstance(data, list) else data.get("checkpoints") or data.get("items") or []
    print(f"\n=== library/checkpoints.json entries: {len(entries)} ===")
    lib_names = []
    for e in entries:
        if isinstance(e, dict):
            n = e.get("filename") or e.get("file") or e.get("name") or e.get("slug")
            if n:
                lib_names.append(str(n))
                status = e.get("status") or e.get("lane") or e.get("archive_path") or ""
                print(f"  {n}  [{status}]")
