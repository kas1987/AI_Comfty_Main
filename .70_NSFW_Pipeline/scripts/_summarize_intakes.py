import json
import re
import sys
from pathlib import Path

sys.path[:0] = [r"D:\.000_AI\.70_NSFW_Pipeline", r"D:\.000_AI\.70_NSFW_Pipeline\scripts"]
from atlas_source_probe import fetch

root = Path(r"D:\.101_Persona_Metadata_Atlas\.01_Active_Atlas_Profiles")
slugs = [
    "madison_wilde",
    "aaliyah_love",
    "tanya_tate",
    "coco_lovelock",
    "kimmy_kimm",
    "zazie_skymm",
    "isabella_nice",
    "harmony_wonder",
    "natalia_starr",
    "nikki_sims",
]
for slug in slugs:
    base = root / slug / "metadata" / "New Process" / "Scraped Intake"
    led = json.loads((base / "Ledger" / "canonical_view.json").read_text(encoding="utf-8"))
    sources = sorted(path.parent.name for path in base.rglob("*.raw.json"))
    fields = led["fields"]
    wiki = base / "Wikidata" / "01_wikidata.raw.json"
    desc = "none"
    if wiki.is_file():
        row = json.loads(wiki.read_text(encoding="utf-8"))
        desc = f"{row.get('entity')} | {row.get('description')}"
    print(slug)
    print("  sources:", ", ".join(sources))
    print(
        "  born", fields.get("life.birth_date"),
        "|", fields.get("origin.birthplace"),
        "|", fields.get("body.height_cm"), "cm |",
        fields.get("body.bra_band"), fields.get("body.bra_cup"), fields.get("body.boobs"),
    )
    print("  wiki", desc)

from scraped_intake import iafd_url
print("resolver", iafd_url("Madison Wilde"))
