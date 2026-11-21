import json
import os
from pathlib import Path
from collections import defaultdict

models_dir = Path("Models")
model_audit = {
    "total_models": 0,
    "subdirectories": {},
    "orphaned_models": [],
    "config_mismatches": []
}

# Scan model subdirectories
for subdir in sorted(models_dir.iterdir()):
    if not subdir.is_dir() or subdir.name.startswith('.'):
        continue
    
    model_count = 0
    total_size = 0
    models = []
    
    for file in subdir.rglob('*'):
        if file.is_file() and file.suffix in ['.safetensors', '.ckpt', '.pth', '.pt', '.bin', '.onnx']:
            model_count += 1
            total_size += file.stat().st_size
            models.append({
                "name": file.name,
                "size_mb": round(file.stat().st_size / (1024*1024), 2),
                "path": str(file.relative_to(models_dir))
            })
    
    if model_count > 0:
        model_audit["subdirectories"][subdir.name] = {
            "count": model_count,
            "total_size_gb": round(total_size / (1024**3), 2),
            "models": models[:5]  # First 5 for summary
        }
        model_audit["total_models"] += model_count

# Load extra_model_paths.yaml to check for config mismatches
import yaml

config_file = Path("ComfyUI/extra_model_paths.yaml")
if config_file.exists():
    with open(config_file) as f:
        config = yaml.safe_load(f)
    
    # Check which config paths exist
    if config and 'prism_models' in config:
        for model_type, path in config['prism_models'].items():
            p = Path(path)
            if not p.exists():
                model_audit["config_mismatches"].append({
                    "config_path": path,
                    "type": model_type,
                    "exists": False
                })

# Save audit report
audit_output = {
    "audit_date": "2026-04-22",
    "summary": {
        "total_models": model_audit["total_models"],
        "subdirectories": len(model_audit["subdirectories"])
    },
    "details": model_audit
}

with open("ComfyUI/MODEL_AUDIT.json", "w") as f:
    json.dump(audit_output, f, indent=2)

print(f"DONE: Audited {model_audit['total_models']} models across {len(model_audit['subdirectories'])} categories")
print("\nModel breakdown:")
for cat, info in sorted(model_audit["subdirectories"].items()):
    print(f"  {cat}: {info['count']} models ({info['total_size_gb']} GB)")

if model_audit["config_mismatches"]:
    print(f"\nWARNING: Config mismatches: {len(model_audit['config_mismatches'])}")
else:
    print("\nDONE: All config paths verified")
