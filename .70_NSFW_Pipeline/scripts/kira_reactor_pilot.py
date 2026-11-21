"""3-image ReActor face-swap pilot: Kira face → local training dataset stills."""
from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from training_paths import TRAINING_ROOT
from urllib import request

import requests

COMFY = "http://127.0.0.1:8188"

ANAL = TRAINING_ROOT / "anal"
KIRA_SRC = Path(
    r"D:\.101_Persona_Metadata_Atlas\.01_Active_Atlas_Profiles\kira_queen\media\images\sources\19567987_008_d23e.jpg"
)
TARGETS = [
    ANAL / "00090_40830683_006_44bc.jpg",
    ANAL / "00148_78889445_005_c504.jpg",
    ANAL / "00106_58050219_058_aa7b.jpg",
]
OUT_PREFIX = "NSFW/kira_reactor_pilot"
CLIENT_ID = str(uuid.uuid4())


def upload(path: Path) -> str:
    with path.open("rb") as f:
        r = requests.post(
            f"{COMFY}/upload/image",
            files={"image": (path.name, f, "image/jpeg")},
            data={"overwrite": "true", "type": "input"},
            timeout=120,
        )
    r.raise_for_status()
    data = r.json()
    name = data.get("name") or path.name
    print(f"uploaded {path.name} -> {name}")
    return name


def graph(target_name: str, source_name: str, stem: str) -> dict:
    return {
        "1": {
            "class_type": "LoadImage",
            "inputs": {"image": target_name},
        },
        "2": {
            "class_type": "LoadImage",
            "inputs": {"image": source_name},
        },
        "3": {
            "class_type": "ReActorFaceSwap",
            "inputs": {
                "enabled": True,
                "input_image": ["1", 0],
                "source_image": ["2", 0],
                "swap_model": "inswapper_128.onnx",
                "facedetection": "retinaface_resnet50",
                "face_restore_model": "GFPGANv1.4.pth",
                "face_restore_visibility": 0.75,
                "codeformer_weight": 0.5,
                "detect_gender_input": "female",
                "detect_gender_source": "female",
                "input_faces_index": "0",
                "source_faces_index": "0",
                "console_log_level": 1,
            },
        },
        "4": {
            "class_type": "SaveImage",
            "inputs": {
                "images": ["3", 0],
                "filename_prefix": f"{OUT_PREFIX}/{stem}",
            },
        },
    }


def queue(prompt: dict) -> str:
    payload = {"prompt": prompt, "client_id": CLIENT_ID}
    r = requests.post(f"{COMFY}/prompt", json=payload, timeout=60)
    r.raise_for_status()
    data = r.json()
    if "error" in data:
        raise RuntimeError(data)
    pid = data["prompt_id"]
    print(f"queued {pid}")
    return pid


def wait(prompt_id: str, timeout: float = 300.0) -> dict:
    t0 = time.time()
    while time.time() - t0 < timeout:
        with request.urlopen(f"{COMFY}/history/{prompt_id}", timeout=30) as resp:
            hist = json.loads(resp.read().decode("utf-8"))
        if prompt_id in hist:
            entry = hist[prompt_id]
            status = entry.get("status") or {}
            if status.get("completed") or entry.get("outputs"):
                return entry
            if status.get("status_str") == "error":
                raise RuntimeError(json.dumps(status, indent=2)[:2000])
        time.sleep(1.5)
    raise TimeoutError(prompt_id)


def main() -> None:
    assert KIRA_SRC.is_file(), KIRA_SRC
    for t in TARGETS:
        assert t.is_file(), t

    src_name = upload(KIRA_SRC)
    results = []
    for target in TARGETS:
        tname = upload(target)
        stem = target.stem
        pid = queue(graph(tname, src_name, stem))
        entry = wait(pid)
        outs = entry.get("outputs") or {}
        images = []
        for node in outs.values():
            for im in node.get("images") or []:
                images.append(im)
        print(f"done {stem}: {images}")
        results.append({"target": target.name, "prompt_id": pid, "images": images})

    report = TRAINING_ROOT / "anal" / "refs" / "KIRA_REACTOR_PILOT.json"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"wrote {report}")


if __name__ == "__main__":
    main()
