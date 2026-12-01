import os
from pathlib import Path

config = {
    "prism_models": {
        "checkpoints": r"D:\.000_CUI\Models\checkpoints",
        "loras": r"D:\.000_CUI\Models\loras",
        "vae": r"D:\.000_CUI\Models\vae",
        "clip": r"D:\.000_CUI\Models\clip",
        "text_encoders": r"D:\.000_CUI\Models\text_encoders",
        "controlnet": r"D:\.000_CUI\Models\controlnet",
        "upscale_models": r"D:\.000_CUI\Models\upscale_models",
        "ipadapter": r"D:\.000_CUI\Models\ipadapter",
        "facerestore_models": r"D:\.000_CUI\Models\facerestore_models",
        "insightface": r"D:\.000_CUI\Models\insightface",
        "diffusion_models": r"D:\.000_CUI\Models\diffusion_models",
        "embeddings": r"D:\.000_CUI\Models\embeddings",
        "sams": r"D:\.000_CUI\Models\sams",
    },
    "workflows": [
        r"D:\.04_Prism\Image-Prism\apps\metachromatic\comfy\workflows",
        r"D:\.01_Downloads\.01_ComftyUI_Outputs\Workflows",
        r"D:\Fusion Core\resources\workflows",
        r"D:\.000_CUI\workflows",
        r"D:\.04_Prism\TTS-Qwen\workflows",
        r"D:\.04_Prism\Image-Prism\docs\workflows",
    ]
}

print("CHECKING COMFYUI RESOURCE PATHS\n")
missing = []
exists = []

for category, paths in config.items():
    if isinstance(paths, dict):
        for name, path in paths.items():
            p = Path(path)
            status = "✓" if p.exists() else "✗"
            print(f"{status} {category}/{name}: {path}")
            if not p.exists():
                missing.append(path)
            else:
                exists.append(path)
    elif isinstance(paths, list):
        for path in paths:
            p = Path(path)
            status = "✓" if p.exists() else "✗"
            print(f"{status} {category}: {path}")
            if not p.exists():
                missing.append(path)
            else:
                exists.append(path)

print(f"\n✓ Accessible: {len(exists)}")
print(f"✗ Missing: {len(missing)}")
if missing:
    print("\nMissing paths to create:")
    for m in missing:
        print(f"  - {m}")
