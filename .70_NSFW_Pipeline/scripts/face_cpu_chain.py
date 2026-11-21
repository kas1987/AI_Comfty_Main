"""Run the CPU face chain for one profile, then anyone waiting.

Face lock, the portrait split, the mesh, and the taxonomy do not use the
caption model. CUDA is hidden so a caption walk can keep the GPU. A second
request while this chain is running waits in _queue/face_cpu_queue.txt and
starts when the CPU is free.

Does not write FACE_MASTER and does not change CHARACTER_PROFILE.json.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

os.environ["CUDA_VISIBLE_DEVICES"] = "-1"

PIPELINE = Path(__file__).resolve().parents[1]
ATLAS = Path(r"D:\.101_Persona_Metadata_Atlas\.01_Active_Atlas_Profiles")
QUEUE_DIR = Path(r"D:\.101_Persona_Metadata_Atlas\_queue")
LOCK = QUEUE_DIR / "face_cpu.lock"
WAITING = QUEUE_DIR / "face_cpu_queue.txt"
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}


def _alive(pid: int) -> bool:
    if pid <= 0:
        return False
    import ctypes

    handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
    if not handle:
        return False
    ctypes.windll.kernel32.CloseHandle(handle)
    return True


def _enqueue(slug: str) -> None:
    QUEUE_DIR.mkdir(parents=True, exist_ok=True)
    with WAITING.open("a", encoding="utf-8") as handle:
        handle.write(slug + "\n")
    print(f"queued {slug}", flush=True)


def _pop() -> str | None:
    if not WAITING.is_file():
        return None
    lines = [line.strip() for line in WAITING.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not lines:
        WAITING.unlink(missing_ok=True)
        return None
    rest = "\n".join(lines[1:])
    WAITING.write_text(rest + ("\n" if rest else ""), encoding="utf-8")
    return lines[0]


def _acquire() -> bool:
    QUEUE_DIR.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        try:
            pid = int(LOCK.read_text(encoding="utf-8").strip() or "0")
        except (OSError, ValueError):
            pid = 0
        if _alive(pid):
            return False
        LOCK.unlink(missing_ok=True)
        return _acquire()
    os.write(fd, str(os.getpid()).encode("ascii"))
    os.close(fd)
    return True


def _release() -> None:
    LOCK.unlink(missing_ok=True)


def _images(folder: Path) -> list[Path]:
    if not folder.is_dir():
        return []
    return [path for path in folder.glob("*") if path.is_file() and path.suffix.lower() in IMAGE_EXT]


def _run(script: str, args: list[str]) -> None:
    command = [sys.executable, "-u", str(PIPELINE / "scripts" / script), *args]
    print(" ".join(command), flush=True)
    completed = subprocess.run(command, cwd=PIPELINE, check=False)
    if completed.returncode != 0:
        raise SystemExit(completed.returncode)


def run_slug(slug: str) -> None:
    profile = ATLAS / slug
    face = profile / "media" / "images" / "lane_review" / "Face"
    tags = profile / "metadata" / "derived" / "lane_tags"
    taxonomy = profile / "metadata" / "face" / "FACE_TAXONOMY.json"
    if not face.is_dir():
        print(f"no Face folder {slug}", flush=True)
        return
    if _images(face):
        _run(
            "profile_lane_parse.py",
            ["--slug", slug, "--face-lock", "--tag-dir", str(face)],
        )
    if _images(face) or not (tags / "face_portrait.jsonl").is_file():
        _run(
            "profile_lane_parse.py",
            ["--slug", slug, "--face-portrait", "--tag-dir", str(face)],
        )
    lock = face / "Face_Lock"
    if _images(lock) and not (tags / "face_crop_geometry.jsonl").is_file():
        _run(
            "profile_lane_parse.py",
            ["--slug", slug, "--face-geometry", "--tag-dir", str(lock)],
        )
    if _images(lock) and not taxonomy.is_file():
        _run(
            "face_taxonomy_analyzer.py",
            ["--face-dir", str(lock), "--slug", slug],
        )
    print(f"face chain done {slug}", flush=True)


def main() -> None:
    slug = sys.argv[1]
    if not _acquire():
        _enqueue(slug)
        return
    try:
        current: str | None = slug
        while current:
            run_slug(current)
            current = _pop()
    finally:
        _release()
        leftover = _pop()
        if leftover:
            os.execv(sys.executable, [sys.executable, "-u", str(Path(__file__).resolve()), leftover])


if __name__ == "__main__":
    main()
