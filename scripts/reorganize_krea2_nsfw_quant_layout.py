"""One-time layout: weights at lane root; Meta/, Docs/<stem>/, Logs/ under each quant folder."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

HUB = Path(__file__).resolve().parent.parent
NSFW = HUB / "Models" / "diffusion_models" / "Krea-2" / "NSFW"
FP8 = NSFW / "FP8 (native 4070)"


def _stem_from_meta(name: str) -> str:
    return name.replace(".metadata.json", "")


def organize_weights_dir(lane: Path, *, move_logs: bool = True) -> None:
    if not lane.is_dir():
        return
    meta_dir = lane / "Meta"
    docs_dir = lane / "Docs"
    logs_dir = lane / "Logs"
    meta_dir.mkdir(exist_ok=True)
    docs_dir.mkdir(exist_ok=True)
    if move_logs:
        logs_dir.mkdir(exist_ok=True)

    for path in list(lane.iterdir()):
        name = path.name
        if path.is_dir() and name in ("Meta", "Docs", "Logs", ".cache"):
            continue
        if name.endswith(".safetensors"):
            continue
        if move_logs and name.endswith(".log"):
            shutil.move(str(path), str(logs_dir / name))
            continue
        if name.endswith(".metadata.json"):
            stem = _stem_from_meta(name)
            dst = meta_dir / name
            if path.resolve() != dst.resolve():
                shutil.move(str(path), str(dst))
            _fix_meta_paths(dst, lane, stem)
            continue
        for suffix in (".hub.json", ".README.md", ".civitai.json", ".description.md"):
            if name.endswith(suffix):
                stem = name[: -len(suffix)]
                stem_docs = docs_dir / stem
                stem_docs.mkdir(parents=True, exist_ok=True)
                shutil.move(str(path), str(stem_docs / name))
                break
        else:
            if path.is_dir() and name.endswith(".images"):
                stem = name.replace(".images", "")
                img_dst = docs_dir / stem / "images"
                img_dst.mkdir(parents=True, exist_ok=True)
                for img in path.iterdir():
                    shutil.move(str(img), str(img_dst / img.name))
                path.rmdir()


def _fix_meta_paths(meta_file: Path, lane: Path, stem: str) -> None:
    if not meta_file.is_file():
        return
    data = json.loads(meta_file.read_text(encoding="utf-8"))
    weight = lane / f"{stem}.safetensors"
    data["file_path"] = str(weight).replace("\\", "/")
    docs = lane / "Docs" / stem
    hf = data.get("huggingface")
    if isinstance(hf, dict):
        readme = docs / f"{stem}.README.md"
        hub = docs / f"{stem}.hub.json"
        if readme.is_file():
            hf["readme"] = str(readme).replace("\\", "/")
        if hub.is_file():
            hf["hub_json"] = str(hub).replace("\\", "/")
        data["huggingface"] = hf
    meta_file.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def mirror_fp8_meta_to_nvfp() -> None:
    src = FP8 / "Meta"
    dst = NSFW / "NVFP" / "Meta"
    if not src.is_dir():
        return
    dst.mkdir(parents=True, exist_ok=True)
    for meta in src.glob("*.metadata.json"):
        shutil.copy2(meta, dst / meta.name)


def copy_nvfp_meta_into_fp8(stems: list[str]) -> None:
    """Pull legacy NVFP-only metadata for FP8 hosts (gonza, SAT)."""
    nvfp_meta = NSFW / "NVFP" / "Meta"
    fp8_meta = FP8 / "Meta"
    fp8_meta.mkdir(parents=True, exist_ok=True)
    for stem in stems:
        src = nvfp_meta / f"{stem}.metadata.json"
        dst = fp8_meta / f"{stem}.metadata.json"
        if src.is_file() and not dst.exists():
            shutil.copy2(src, dst)
            _fix_meta_paths(dst, FP8, stem)


def main() -> int:
    organize_weights_dir(FP8)
    copy_nvfp_meta_into_fp8(["gonzaLomoKrea2_v50_fp8", "Krea2-SAT-DirtyUncut-fp8"])
    mirror_fp8_meta_to_nvfp()
    for lane_name in ("GGUF", "INT"):
        lane = NSFW / lane_name
        for meta in list(lane.glob("*.metadata.json")):
            meta_dir = lane / "Meta"
            meta_dir.mkdir(exist_ok=True)
            shutil.move(str(meta), str(meta_dir / meta.name))
    print("Reorganized:", FP8, NSFW / "GGUF", NSFW / "INT")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())