import json
import yaml
from pathlib import Path
from collections import defaultdict

# Load custom nodes catalog
with open("ComfyUI/custom_nodes/CUSTOM_NODES_CATALOG.json") as f:
    nodes_catalog = json.load(f)

# Load extra_model_paths.yaml
with open("ComfyUI/extra_model_paths.yaml") as f:
    config = yaml.safe_load(f)

# Build dependency matrix
dependency_matrix = {
    "generated": "2026-04-22",
    "node_to_models": {},
    "config_summary": {}
}

# Extract model types from config
if config and 'prism_models' in config:
    model_types = list(config['prism_models'].keys())
    dependency_matrix["config_summary"]["configured_model_types"] = model_types

# Extract workflow paths
if config and 'drive_wide_resources' in config:
    if 'workflows' in config['drive_wide_resources']:
        workflows = config['drive_wide_resources']['workflows']
        if isinstance(workflows, str):
            workflow_paths = [w.strip() for w in workflows.split('\n') if w.strip()]
        else:
            workflow_paths = [workflows]
        dependency_matrix["config_summary"]["workflow_paths"] = workflow_paths

# Analyze node dependencies based on names
node_model_mappings = {
    "Qwen": ["qwen_tts", "vision"],
    "ControlNet": ["controlnet"],
    "Upscale": ["upscale_models"],
    "Face": ["facerestore_models", "insightface"],
    "IPAdapter": ["ipadapter"],
    "CLIP": ["clip", "clip_vision"],
    "VAE": ["vae"],
    "Embedding": ["embeddings"],
    "Depth": ["diffusion_models"],
}

for node in nodes_catalog['nodes']:
    node_name = node['name']
    dependencies = []
    
    for pattern, model_types in node_model_mappings.items():
        if pattern.lower() in node_name.lower():
            dependencies.extend(model_types)
    
    if dependencies:
        dependency_matrix["node_to_models"][node_name] = {
            "model_types": list(set(dependencies)),
            "requirements_count": len(node['requirements'])
        }

# Save dependency matrix
with open("ComfyUI/DEPENDENCY_MATRIX.json", "w") as f:
    json.dump(dependency_matrix, f, indent=2)

print("✓ Dependency matrix created")
print(f"✓ Mapped {len(dependency_matrix['node_to_models'])} nodes with model dependencies")
print("\nConfig Summary:")
print(f"  - Configured model types: {dependency_matrix['config_summary'].get('configured_model_types', [])[:3]}...")
print(f"  - Workflow paths: {len(dependency_matrix['config_summary'].get('workflow_paths', []))}")

# Summary of critical nodes
critical_nodes = [
    (n['name'], dependency_matrix['node_to_models'][n['name']]) 
    for n in nodes_catalog['nodes'] 
    if n['name'] in dependency_matrix['node_to_models']
]
print(f"\nCritical nodes (with model dependencies): {len(critical_nodes)}")
for node_name, deps in critical_nodes[:5]:
    print(f"  - {node_name}: {', '.join(deps['model_types'])}")
