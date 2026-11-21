from pathlib import Path
import re
from collections import Counter

text = Path("scripts/_build_kira_train_v1.py").read_text(encoding="utf-8")
names = re.findall(r'"(\d{3}_[^"]+\.jpg)"', text)
print("n names", len(names), "unique", len(set(names)))
origs = []
for name in names:
    orig = name.split("_", 1)[1] if name[:3].isdigit() and "_" in name else name
    origs.append((name, orig))
c = Counter(o for _, o in origs)
print("dups", [(k, v) for k, v in c.items() if v > 1])
print("unique orig", len(c))
atlas = Path(r"D:\.101_Persona_Metadata_Atlas\.01_Active_Atlas_Profiles\kira_queen\media\images\stages\55_User_Reviewed")
print("40", len(list(atlas.glob("*.jpg"))))
for p in sorted(atlas.glob("*.jpg")):
    print(" ", p.name)
