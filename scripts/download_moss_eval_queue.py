"""Download the MOSS eval queue, skipping Stable Yogi (already in Downloads).

Checkpoints land in Models\\diffusion_models\\MOSS\\INT\\.
LoRAs land in Models\\loras\\MOSS\\.
Uses scripts/weights_fetch.py transports and hub token resolution.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

SCRIPTS_DIR = Path(__file__).resolve().parent
HUB_ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from weights_fetch import (  # noqa: E402
    GIB,
    DefaultTransport,
    FetchResult,
    HfCliAdapter,
    WeightTarget,
    _load_sibling_module,
    default_token_resolver,
    fetch_weights,
)


class CivitaiQueryTokenAdapter:
    """Download Civitai files with curl and query-token auth.

    Civitai redirects to a signed R2 URL. urllib forwards Authorization on that
    redirect, and R2 rejects the request with HTTP 400 because two auth
    mechanisms are present. Query-token auth avoids that header clash. curl
    also streams large files more reliably than urllib on this machine.
    """

    def download_civitai(
        self, target: WeightTarget, tmp_path: Path, token: str
    ) -> None:
        url = (
            f"https://civitai.com/api/download/models/{target.version_id}"
            f"?fileId={target.file_id}&token={token}"
        )
        tmp_path.parent.mkdir(parents=True, exist_ok=True)
        cfg_fd, cfg_name = tempfile.mkstemp(prefix="moss_dl_", suffix=".curl")
        os.close(cfg_fd)
        cfg_path = Path(cfg_name)
        try:
            cfg_path.write_text(
                "\n".join(
                    [
                        f'url = "{url}"',
                        'user-agent = "Mozilla/5.0"',
                        "location",
                        "fail",
                        "retry = 3",
                        "retry-delay = 2",
                        f'output = "{tmp_path.as_posix()}"',
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            proc = subprocess.run(
                ["curl.exe", "--config", str(cfg_path)],
                check=False,
            )
        finally:
            cfg_path.unlink(missing_ok=True)
        if proc.returncode != 0:
            tmp_path.unlink(missing_ok=True)
            raise RuntimeError(
                f"curl download failed (exit {proc.returncode}) for {target.local_name}"
            )


def resolve_token(kind: str) -> str | None:
    """Resolve Civitai/HF tokens even if hub_secrets fails to import."""
    try:
        tok = default_token_resolver(kind)
        if tok:
            return tok
    except Exception:
        pass

    if kind == "civitai":
        env_tok = os.environ.get("CIVITAI_API_TOKEN", "").strip()
        if env_tok:
            return env_tok
        token_file = HUB_ROOT / "HuggingFace" / "civitai.token"
        if token_file.is_file():
            tok = token_file.read_text(encoding="utf-8").strip()
            if tok:
                return tok
        return None

    if kind == "huggingface":
        for key in ("HF_TOKEN", "HUGGINGFACE_HUB_TOKEN"):
            env_tok = os.environ.get(key, "").strip()
            if env_tok:
                return env_tok
        token_file = HUB_ROOT / "HuggingFace" / "token"
        if token_file.is_file():
            tok = token_file.read_text(encoding="utf-8").strip()
            if tok:
                return tok
    return None


def sidecar_hook(target: WeightTarget, dest: Path) -> None:
    try:
        module = _load_sibling_module("sidecar")
        if module is None:
            raise RuntimeError("sidecar module unavailable")
        subtype = "lora" if dest == LORA_DIR else "checkpoint"
        module.fetch_sidecar_for_target(target, dest, mirror_dir=None, sub_type=subtype)
    except Exception as exc:
        print(f"    sidecar skipped: {exc}", flush=True)

CHECKPOINT_DIR = HUB_ROOT / "Models" / "diffusion_models" / "MOSS" / "INT"
LORA_DIR = HUB_ROOT / "Models" / "loras" / "MOSS"
ART_SCRIPTS = HUB_ROOT / "ComfyUI-Art" / ".venv" / "Scripts"
YOGI_SKIP = (
    "Stable Yogi Realism Moss v2.5 is skipped; the user already downloaded it to Downloads."
)


@dataclass(frozen=True)
class MossItem:
    """One queue row: fetch target plus destination and expected hash."""

    list_id: int
    label: str
    dest: Path
    target: WeightTarget
    sha256: str = ""


def _ensure_hf_on_path() -> None:
    hf_dir = str(ART_SCRIPTS)
    path = os.environ.get("PATH", "")
    if hf_dir.lower() not in path.lower():
        os.environ["PATH"] = hf_dir + os.pathsep + path


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest().upper()


# INT8 ConvRot checkpoints sit near 5.04 GB. Moody V7.2 INT8 is 4.74 GB.
CKPT_BAND = (4.60, 5.30)
MOODY_BAND = (4.40, 5.00)
LORA_SMALL = (0.04, 0.12)
LORA_EDIT = (0.40, 0.55)

QUEUE: tuple[MossItem, ...] = (
    MossItem(
        list_id=2,
        label="Juggernaut Moss Version 1 INT8",
        dest=CHECKPOINT_DIR,
        target=WeightTarget(
            kind="civitai",
            model_id=3042282,
            version_id=3458135,
            file_id=3359503,
            local_name="juggernaut_moss_v1_int8_convrot.safetensors",
            min_gb=CKPT_BAND[0],
            max_gb=CKPT_BAND[1],
        ),
        sha256="5D114E08684CE9E069C3812DF8A51AA97C0FBE14BA7B9C8ECD4367AA8559F429",
    ),
    MossItem(
        list_id=3,
        label="IntoRealism Moss v2.0 INT8",
        dest=CHECKPOINT_DIR,
        target=WeightTarget(
            kind="civitai",
            model_id=3036405,
            version_id=3518507,
            file_id=3436168,
            local_name="IntoRealismMossV2_int8_convrot.safetensors",
            min_gb=CKPT_BAND[0],
            max_gb=CKPT_BAND[1],
            gated_note=(
                "IntoRealism v2 is Civitai Early Access until 2026-12-22. "
                "If the download is an HTML page, the account needs access."
            ),
        ),
        sha256="BD72BB965E03906FE85F7BCC75C044900EB4B587D3B6683E9F67053247075248",
    ),
    MossItem(
        list_id=4,
        label="[Moss] Realism Enhancer LoRA",
        dest=LORA_DIR,
        target=WeightTarget(
            kind="civitai",
            model_id=3023438,
            version_id=3433342,
            file_id=3329740,
            local_name="Moss-RealismEnhancer-V1.safetensors",
            min_gb=LORA_SMALL[0],
            max_gb=LORA_SMALL[1],
        ),
        sha256="4A187913365A862503A4297D26248D95B440636B68E60239E68FFC952B737E70",
    ),
    MossItem(
        list_id=5,
        label="Lenovo UltraReal v1.0 Moss LoRA",
        dest=LORA_DIR,
        target=WeightTarget(
            kind="civitai",
            model_id=1662740,
            version_id=3410543,
            file_id=3302604,
            local_name="lenovo_moss.safetensors",
            min_gb=LORA_SMALL[0],
            max_gb=LORA_SMALL[1],
        ),
        sha256="F28AB12E33E60146C8740A86730385CF5BA488E9F6EDA50B14383D6DDBF300FB",
    ),
    MossItem(
        list_id=6,
        label="PornMaster Moss MIX_V3 INT8",
        dest=CHECKPOINT_DIR,
        target=WeightTarget(
            kind="civitai",
            model_id=3008033,
            version_id=3486789,
            file_id=3394985,
            local_name="PornMaster_Moss_MIX_V3_int8_convrot.safetensors",
            min_gb=CKPT_BAND[0],
            max_gb=CKPT_BAND[1],
            gated_note=(
                "PornMaster MIX_V3 may require Civitai paid access on this account."
            ),
        ),
        sha256="A009EF17A709EF873036B1E756C7448561506BB603CA441ABD8A0647D72F2663",
    ),
    MossItem(
        list_id=6,
        label="PornMaster Moss SFT_V2 INT8",
        dest=CHECKPOINT_DIR,
        target=WeightTarget(
            kind="civitai",
            model_id=3008033,
            version_id=3435059,
            file_id=3331835,
            local_name="PornMaster_Moss_SFT_V2_int8_convrot.safetensors",
            min_gb=CKPT_BAND[0],
            max_gb=CKPT_BAND[1],
            gated_note=(
                "PornMaster SFT_V2 may require Civitai paid access on this account."
            ),
        ),
        sha256="66FB371B046251106088CCEC663BF13507C391B6147BC06603FBCF05C3A031F7",
    ),
    MossItem(
        list_id=7,
        label="Official MOSS Image SFT INT8",
        dest=CHECKPOINT_DIR,
        target=WeightTarget(
            kind="hf",
            repo="Comfy-Org/MOSS-Image",
            remote_name="diffusion_models/moss_image_sft_int8_convrot.safetensors",
            local_name="moss_image_sft_int8_convrot.safetensors",
            min_gb=CKPT_BAND[0],
            max_gb=CKPT_BAND[1],
        ),
        sha256="B4D1475BC7EEFFD7B809E82EA13A1FBA1FB85C4E18365AF3813722FAA5C0FE4F",
    ),
    MossItem(
        list_id=8,
        label="MOSS-Image-Edit-HQ armV5 Comfy LoRA",
        dest=LORA_DIR,
        target=WeightTarget(
            kind="hf",
            repo="akhaliq/MOSS-Image-Edit-HQ",
            remote_name="armV5-moss-edit-lora.safetensors",
            local_name="armV5-moss-edit-lora.safetensors",
            min_gb=LORA_EDIT[0],
            max_gb=LORA_EDIT[1],
        ),
        sha256="5F17FD0A8E7EF3080601E5CD161B70288A635659A5F9AFB6B27AAF3D1B895273",
    ),
    MossItem(
        list_id=8,
        label="MOSS-Image-Edit-HQ armV5 native LoRA",
        dest=LORA_DIR,
        target=WeightTarget(
            kind="hf",
            repo="akhaliq/MOSS-Image-Edit-HQ",
            remote_name="weights/armV5/armV5.safetensors",
            local_name="moss_image_edit_hq_armV5.safetensors",
            min_gb=LORA_EDIT[0],
            max_gb=LORA_EDIT[1],
        ),
        sha256="1FBFAE4EAAAFC62C66A298E63E16FC5211566E1E3DE1C58F83C35C6BC226C9F9",
    ),
    MossItem(
        list_id=9,
        label="Moody Moss Mix V7.2 INT8",
        dest=CHECKPOINT_DIR,
        target=WeightTarget(
            kind="civitai",
            model_id=3007871,
            version_id=3512901,
            file_id=3428882,
            local_name="Moody-Moss-Mix-V7.2_int8_convrot.safetensors",
            min_gb=MOODY_BAND[0],
            max_gb=MOODY_BAND[1],
        ),
        sha256="0B3EB61AA9A960165E2F43CF7B09DD281503A6D1315F30B1169384168D7EE096",
    ),
    MossItem(
        list_id=10,
        label="Ray Moss Artshoot v1.2 INT8",
        dest=CHECKPOINT_DIR,
        target=WeightTarget(
            kind="civitai",
            model_id=3018302,
            version_id=3495038,
            file_id=3405819,
            local_name="Ray_Moss_Artshoot_v1Re2_int8convrot.safetensors",
            min_gb=CKPT_BAND[0],
            max_gb=CKPT_BAND[1],
        ),
        sha256="585E70BA0FD9253F58A564264645B5A0F8D2D1CE539B8E27E2F07F699B61CC75",
    ),
    MossItem(
        list_id=11,
        label="Moss-PaxSinica V3 INT8",
        dest=CHECKPOINT_DIR,
        target=WeightTarget(
            kind="civitai",
            model_id=3042397,
            version_id=3478139,
            file_id=3383846,
            local_name="Moss-PaxSinica_V3_int8_convrot.safetensors",
            min_gb=CKPT_BAND[0],
            max_gb=CKPT_BAND[1],
        ),
        sha256="40D640FBF6AF4979D9B39BB733CB686D1DC2997A1126A1C3C70ED8E33FCEB096",
    ),
)


def _filter_queue(only_arg: str) -> list[MossItem]:
    if not only_arg.strip():
        return list(QUEUE)
    wanted = {part.strip().lower() for part in only_arg.split(",") if part.strip()}
    selected: list[MossItem] = []
    for item in QUEUE:
        keys = {
            str(item.list_id),
            item.target.local_name.lower(),
            item.target.stem.lower(),
            item.label.lower(),
        }
        if keys & wanted:
            selected.append(item)
    return selected


def _print_item(item: MossItem) -> None:
    target = item.target
    source = (
        f"civitai {target.model_id}/{target.version_id} file {target.file_id}"
        if target.kind == "civitai"
        else f"hf {target.repo} :: {target.remote_name}"
    )
    print(
        f"[{item.list_id}] {item.label}\n"
        f"    {source}\n"
        f"    -> {item.dest / target.local_name}"
    )


def _verify_hash(item: MossItem, result: FetchResult) -> FetchResult:
    if result.status == "failed" or not item.sha256:
        return result
    path = item.dest / item.target.local_name
    if not path.is_file():
        return result
    actual = _sha256_file(path)
    if actual != item.sha256.upper():
        return FetchResult(
            local_name=result.local_name,
            status="failed",
            path=path,
            size_bytes=path.stat().st_size,
            detail=f"sha256 mismatch: got {actual}",
        )
    detail = result.detail if result.detail else "ok"
    if result.status == "skipped":
        detail = f"{detail}; sha256 ok"
    elif result.status == "downloaded":
        detail = "ok; sha256 ok"
    return FetchResult(
        local_name=result.local_name,
        status=result.status,
        path=path,
        size_bytes=path.stat().st_size,
        detail=detail,
    )


def run_queue(
    items: Sequence[MossItem],
    *,
    pause_seconds: float,
    sidecar: bool,
) -> list[FetchResult]:
    results: list[FetchResult] = []
    hook = sidecar_hook if sidecar else None
    for idx, item in enumerate(items):
        print(f"\n== {item.label} ==", flush=True)
        existing = item.dest / item.target.local_name
        if existing.is_file() and _sha256_file(existing) == item.sha256.upper():
            verified = FetchResult(item.target.local_name, "skipped", existing, existing.stat().st_size, "sha256 ok")
        else:
            item.dest.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix="moss_fetch_", dir=item.dest) as staging:
                stage = Path(staging)
                fetched = fetch_weights(
                    [item.target], stage, pause_seconds=0,
                    transport=DefaultTransport(hf_adapter=HfCliAdapter(), civitai_adapter=CivitaiQueryTokenAdapter()),
                    token_resolver=resolve_token, sidecar_hook=None,
                )[0]
                staged_item = MossItem(item.list_id, item.label, stage, item.target, item.sha256)
                verified = _verify_hash(staged_item, fetched)
                if verified.status == "skipped" and not (stage / item.target.local_name).is_file():
                    verified = FetchResult(item.target.local_name, "failed", existing, 0, verified.detail)
                if verified.status == "downloaded":
                    (stage / item.target.local_name).replace(existing)
                    verified = FetchResult(item.target.local_name, "downloaded", existing, existing.stat().st_size, verified.detail)
                    if hook:
                        hook(item.target, item.dest)
        results.append(verified)
        gb = verified.size_bytes / GIB if verified.size_bytes else 0.0
        print(
            f"[{verified.status.upper()}] {verified.local_name} "
            f"({gb:.2f} GB) - {verified.detail}",
            flush=True,
        )
        if verified.status == "failed" and item.target.gated_note:
            print(f"    note: {item.target.gated_note}", flush=True)
        if pause_seconds > 0 and idx < len(items) - 1:
            import time

            time.sleep(pause_seconds)
    return results


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--only",
        default="",
        help="Comma-separated list ids, stems, or filenames",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the queue and exit without downloading",
    )
    parser.add_argument(
        "--pause-seconds",
        type=float,
        default=15.0,
        help="Seconds to sleep between downloads",
    )
    parser.add_argument(
        "--no-sidecar",
        action="store_true",
        help="Skip metadata sidecar files after download",
    )
    args = parser.parse_args(argv)

    print(YOGI_SKIP)
    items = _filter_queue(args.only)
    if not items:
        print("No matching targets in queue.", file=sys.stderr)
        return 1

    if args.dry_run:
        for item in items:
            _print_item(item)
        print(f"\n{len(items)} files queued. Stable Yogi is not in this list.")
        return 0

    _ensure_hf_on_path()
    results = run_queue(
        items,
        pause_seconds=args.pause_seconds,
        sidecar=not args.no_sidecar,
    )
    failed = [r for r in results if r.status == "failed"]
    print(
        f"\nDone. downloaded={sum(r.status == 'downloaded' for r in results)} "
        f"skipped={sum(r.status == 'skipped' for r in results)} "
        f"failed={len(failed)}"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
