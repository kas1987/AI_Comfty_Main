from pathlib import Path
import json

for label, catp, outp in [
    (
        "IL",
        r"D:/.000_AI/.70_NSFW_Pipeline/scripts/nsfw_illustrious_lora_catalog.json",
        r"D:/.000_AI/.20_Matrix_Seeds/_OUT/NSFW/Tests/IllustriousLoraCatalog",
    ),
    (
        "SDXL",
        r"D:/.000_AI/.70_NSFW_Pipeline/scripts/nsfw_sdxl_lora_catalog.json",
        r"D:/.000_AI/.20_Matrix_Seeds/_OUT/NSFW/Tests/SdxlLoraCatalog",
    ),
]:
    c = json.loads(Path(catp).read_text(encoding="utf-8"))
    print("====", label, "====")
    print("ckpt", c.get("checkpoints"))
    print("probes", list(c.get("probes", {}).keys()))
    for L in c["loras"]:
        print(
            f"  {L.get('status', '?'):6} {L['id']:32} cat={L.get('category')} "
            f"probe={L.get('probe_id')} str={L.get('strength_model')}"
        )
        print(f"         {L.get('rel_path')}")
    out = Path(outp)
    for p in sorted(out.rglob("*.png")):
        print(" IMG", p.relative_to(out))
