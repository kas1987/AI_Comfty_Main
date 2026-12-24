"""Unified weight downloader and queue runner for Krea-2 FP8 and similar checkpoints."""

from __future__ import annotations

import argparse
import importlib.util
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath
from typing import Callable, Literal, Protocol, Sequence

HUB_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FP8_DIR = (
    HUB_ROOT / "Models" / "diffusion_models" / "Krea-2" / "NSFW" / "FP8 (native 4070)"
)
GIB = 1024**3


@dataclass(frozen=True)
class WeightTarget:
    """Specification for a single model weight to fetch."""

    kind: Literal["hf", "civitai"]
    local_name: str
    repo: str = ""
    remote_name: str = ""
    model_id: int = 0
    version_id: int = 0
    file_id: int = 0
    min_gb: float = 11.0
    max_gb: float = 13.5
    gated_note: str = ""

    @property
    def stem(self) -> str:
        return self.local_name.removesuffix(".safetensors")


@dataclass(frozen=True)
class FetchResult:
    """Outcome of fetching a single WeightTarget."""

    local_name: str
    status: Literal["skipped", "downloaded", "failed"]
    path: Path
    size_bytes: int
    detail: str = ""


class Transport(Protocol):
    """Transport interface for downloading HF and Civitai weights."""

    def download_hf(self, target: WeightTarget, dest: Path, workers: int) -> Path: ...

    def download_civitai(
        self, target: WeightTarget, tmp_path: Path, token: str
    ) -> None: ...


class HfCliAdapter:
    """Download Hugging Face weights using the `hf` CLI."""

    def download_hf(self, target: WeightTarget, dest: Path, workers: int) -> Path:
        cmd = [
            "hf",
            "download",
            target.repo,
            target.remote_name,
            "--local-dir",
            str(dest),
            "--max-workers",
            str(workers),
        ]
        proc = subprocess.run(cmd, check=False)
        if proc.returncode != 0:
            raise RuntimeError(
                f"hf download failed (exit {proc.returncode}) for {target.repo} ({target.remote_name})"
            )

        candidate = dest / target.remote_name
        if candidate.is_file():
            return candidate

        leaf = Path(target.remote_name).name
        flat = dest / leaf
        if flat.is_file():
            return flat

        found = next((p for p in dest.rglob(leaf) if p.is_file()), None)
        if found is not None:
            return found

        raise FileNotFoundError(
            f"Download finished but file not found: {target.remote_name}"
        )


class CivitaiHttpAdapter:
    """Download Civitai weights via HTTP with Bearer auth into a `.partial` file."""

    def __init__(self, timeout: int = 120, chunk_size: int = 1024 * 1024) -> None:
        self._timeout = timeout
        self._chunk_size = chunk_size

    def download_civitai(
        self, target: WeightTarget, tmp_path: Path, token: str
    ) -> None:
        url = (
            f"https://civitai.com/api/download/models/{target.version_id}"
            f"?fileId={target.file_id}"
        )
        req = urllib.request.Request(
            url,
            headers={
                "Authorization": f"Bearer {token}",
                "User-Agent": "Mozilla/5.0",
            },
        )

        class _NoAuthRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                redir = super().redirect_request(req, fp, code, msg, headers, newurl)
                if redir is not None:
                    redir.remove_header("Authorization")
                    redir.unredirected_hdrs.pop("Authorization", None)
                return redir

        tmp_path.parent.mkdir(parents=True, exist_ok=True)
        opener = urllib.request.build_opener(_NoAuthRedirect())
        with opener.open(req, timeout=self._timeout) as resp:
            with tmp_path.open("wb") as fh:
                while True:
                    chunk = resp.read(self._chunk_size)
                    if not chunk:
                        break
                    fh.write(chunk)


class DefaultTransport:
    """Composite transport delegating HF and Civitai downloads to adapters."""

    def __init__(
        self,
        hf_adapter: HfCliAdapter | None = None,
        civitai_adapter: CivitaiHttpAdapter | None = None,
    ) -> None:
        self._hf = hf_adapter or HfCliAdapter()
        self._civitai = civitai_adapter or CivitaiHttpAdapter()

    def download_hf(self, target: WeightTarget, dest: Path, workers: int) -> Path:
        return self._hf.download_hf(target, dest, workers)

    def download_civitai(
        self, target: WeightTarget, tmp_path: Path, token: str
    ) -> None:
        self._civitai.download_civitai(target, tmp_path, token)


DEFAULT_KREA2_FP8_TARGETS: tuple[WeightTarget, ...] = (
    WeightTarget(
        kind="hf",
        repo="Raxephion/Krea2-Ronin-V1",
        remote_name="Ronin-V1-Fp8-UNET.safetensors",
        local_name="Krea2-Ronin-V1-fp8.safetensors",
    ),
    WeightTarget(
        kind="hf",
        repo="Raxephion/Krea2-Serendipity-V3",
        remote_name="Serendipity-V3-Fp8.safetensors",
        local_name="Krea2-Serendipity-V3-fp8.safetensors",
    ),
    WeightTarget(
        kind="civitai",
        model_id=573152,
        version_id=3112728,
        file_id=2997637,
        local_name="lustify-v10-krea-turbo-fp8.safetensors",
    ),
    WeightTarget(
        kind="hf",
        repo="colosslabs/Krea-2-Coloss-Turbo-Quantized-NSFW",
        remote_name="diffusion_models/krea2_coloss_turbo_nsfw_fp8_scaled.safetensors",
        local_name="krea2_coloss_turbo_nsfw_fp8_scaled.safetensors",
        gated_note=(
            "Coloss is gated — accept access at "
            "https://huggingface.co/colosslabs/Krea-2-Coloss-Turbo-Quantized-NSFW "
            "then re-run."
        ),
    ),
)


def _in_size_band(path: Path, target: WeightTarget) -> bool:
    if not path.is_file():
        return False
    gb = path.stat().st_size / GIB
    return target.min_gb <= gb <= target.max_gb


def _safe_name(name: str, *, nested: bool = False) -> bool:
    # Reject Windows drive-relative paths and alternate streams even on POSIX.
    path = PureWindowsPath(name)
    return (
        bool(path.parts)
        and not path.anchor
        and ":" not in name
        and (nested or name == path.name)
        and all(part.strip() and not part.endswith((" ", ".")) for part in path.parts)
    )


def _locate_hf_output(dest: Path, target: WeightTarget, returned: Path | None) -> Path | None:
    if returned is not None and returned.is_file():
        return returned
    candidate = dest / target.remote_name
    if candidate.is_file():
        return candidate
    leaf = Path(target.remote_name).name
    flat = dest / leaf
    if flat.is_file():
        return flat
    return next((p for p in dest.rglob(leaf) if p.is_file()), None)


def _load_sibling_module(name: str):
    path = Path(__file__).resolve().parent / f"{name}.py"
    if not path.is_file():
        return None
    spec = importlib.util.spec_from_file_location(f"_hub_scripts_{name}", path)
    if spec is None or spec.loader is None:
        return None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    try:
        spec.loader.exec_module(mod)
    except BaseException:
        sys.modules.pop(spec.name, None)
        raise
    return mod


def default_token_resolver(kind: str) -> str | None:
    """Resolve API tokens lazily via `scripts/hub_secrets.py` or standard hub fallbacks."""
    secrets_mod = _load_sibling_module("hub_secrets")
    if secrets_mod is not None:
        for attr in ("resolve_token", "get_token"):
            fn = getattr(secrets_mod, attr, None)
            if callable(fn):
                tok = fn(kind)
                if tok:
                    return str(tok).strip()

    if kind == "civitai":
        env_tok = os.environ.get("CIVITAI_API_TOKEN", "").strip()
        if env_tok:
            return env_tok
        token_file = HUB_ROOT / "HuggingFace" / "civitai.token"
        if token_file.is_file():
            tok = token_file.read_text(encoding="utf-8").strip()
            if tok:
                return tok
        surf_script = Path(__file__).resolve().parent / "resolve_surf_token.py"
        if surf_script.is_file():
            proc = subprocess.run(
                [sys.executable, str(surf_script), "civitai"],
                capture_output=True,
                text=True,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                return proc.stdout.strip()
        return None

    if kind == "huggingface":
        env_tok = os.environ.get("HF_TOKEN", "").strip()
        if env_tok:
            return env_tok
        token_file = HUB_ROOT / "HuggingFace" / "token"
        if token_file.is_file():
            tok = token_file.read_text(encoding="utf-8").strip()
            if tok:
                return tok
    return None


def default_sidecar_hook(target: WeightTarget, dest: Path) -> None:
    """Fetch checkpoint metadata sidecar lazily via `scripts/sidecar.py` or legacy scripts."""
    sidecar_mod = _load_sibling_module("sidecar")
    if sidecar_mod is not None:
        fn = getattr(sidecar_mod, "fetch_sidecar_for_target", None)
        if callable(fn):
            fn(target, dest)
            return

    scripts_dir = Path(__file__).resolve().parent
    if target.kind == "hf":
        script = scripts_dir / "fetch_hf_checkpoint_sidecar.py"
        if script.is_file():
            subprocess.run(
                [
                    sys.executable,
                    str(script),
                    target.repo,
                    target.remote_name,
                    target.stem,
                    "--dest",
                    str(dest),
                ],
                check=False,
            )
    elif target.kind == "civitai":
        script = scripts_dir / "fetch_civitai_checkpoint_sidecar.py"
        if script.is_file():
            subprocess.run(
                [
                    sys.executable,
                    str(script),
                    "--model-id",
                    str(target.model_id),
                    "--version-id",
                    str(target.version_id),
                    "--file-id",
                    str(target.file_id),
                    "--stem",
                    target.stem,
                    "--dest",
                    str(dest),
                ],
                check=False,
            )


def fetch_weights(
    targets: Sequence[WeightTarget],
    dest: Path,
    *,
    max_items: int = 0,
    pause_seconds: float = 45.0,
    transport: Transport | None = None,
    token_resolver: Callable[[str], str | None] | None = None,
    sidecar_hook: Callable[[WeightTarget, Path], None] | None = None,
    workers: int = 12,
) -> list[FetchResult]:
    """Download a queue of model weights idempotently into `dest`."""
    dest.mkdir(parents=True, exist_ok=True)
    active_transport = transport or DefaultTransport()
    queue = list(targets)[:max_items] if max_items > 0 else list(targets)
    results: list[FetchResult] = []

    for idx, target in enumerate(queue):
        if (
            target.kind not in ("hf", "civitai")
            or not _safe_name(target.local_name)
            or (target.kind == "hf" and not _safe_name(target.remote_name, nested=True))
        ):
            results.append(FetchResult(target.local_name, "failed", dest, 0, "invalid target path or kind"))
            continue
        out_path = dest / target.local_name
        if out_path.is_symlink() or (out_path.exists() and not out_path.is_file()):
            results.append(FetchResult(target.local_name, "failed", out_path, 0, "unsafe output path"))
            continue
        if _in_size_band(out_path, target):
            results.append(
                FetchResult(
                    local_name=target.local_name,
                    status="skipped",
                    path=out_path,
                    size_bytes=out_path.stat().st_size,
                    detail="already in size band",
                )
            )
            continue

        if target.kind == "civitai":
            result = _fetch_civitai_target(
                target, out_path, active_transport, token_resolver
            )
        else:
            result = _fetch_hf_target(
                target, dest, out_path, workers, active_transport
            )

        if result.status == "downloaded" and sidecar_hook is not None:
            sidecar_hook(target, dest)

        results.append(result)

        if pause_seconds > 0 and idx < len(queue) - 1:
            time.sleep(pause_seconds)

    return results


def _fetch_civitai_target(
    target: WeightTarget,
    out_path: Path,
    transport: Transport,
    token_resolver: Callable[[str], str | None] | None,
) -> FetchResult:
    token = token_resolver("civitai") if token_resolver else None
    if not token:
        return FetchResult(
            local_name=target.local_name,
            status="skipped",
            path=out_path,
            size_bytes=0,
            detail="missing civitai token",
        )

    tmp_path = out_path.parent / f"{target.local_name}.partial"
    if tmp_path.is_symlink() or tmp_path.exists():
        tmp_path.unlink()

    try:
        transport.download_civitai(target, tmp_path, token)
    except Exception as exc:
        tmp_path.unlink(missing_ok=True)
        return FetchResult(
            local_name=target.local_name,
            status="failed",
            path=out_path,
            size_bytes=0,
            detail=str(exc),
        )

    if not _in_size_band(tmp_path, target):
        size = tmp_path.stat().st_size if tmp_path.is_file() else 0
        tmp_path.unlink(missing_ok=True)
        return FetchResult(
            local_name=target.local_name,
            status="failed",
            path=out_path,
            size_bytes=size,
            detail=f"size out of band ({size} bytes)",
        )

    tmp_path.replace(out_path)
    return FetchResult(
        local_name=target.local_name,
        status="downloaded",
        path=out_path,
        size_bytes=out_path.stat().st_size,
        detail="ok",
    )


def _fetch_hf_target(
    target: WeightTarget,
    dest: Path,
    out_path: Path,
    workers: int,
    transport: Transport,
) -> FetchResult:
    # A private staging directory keeps fallback searches away from existing
    # weights, including when the remote and final filenames are identical.
    with tempfile.TemporaryDirectory(dir=dest, prefix=".hf-") as staging:
        stage = Path(staging)
        try:
            returned = transport.download_hf(target, stage, workers)
        except Exception as exc:
            detail = target.gated_note or str(exc)
            return FetchResult(target.local_name, "failed", out_path, 0, detail)

        dl_path = _locate_hf_output(stage, target, returned)
        if dl_path is None:
            return FetchResult(target.local_name, "failed", out_path, 0,
                               f"downloaded file not found: {target.remote_name}")
        if dl_path.is_symlink() or stage.resolve() not in dl_path.resolve().parents:
            return FetchResult(target.local_name, "failed", out_path, 0, "unsafe download path")
        if not _in_size_band(dl_path, target):
            size = dl_path.stat().st_size
            return FetchResult(target.local_name, "failed", out_path, size,
                               f"size out of band ({size} bytes)")
        dl_path.replace(out_path)

    return FetchResult(
        local_name=target.local_name,
        status="downloaded",
        path=out_path,
        size_bytes=out_path.stat().st_size,
        detail="ok",
    )


def _filter_targets(
    targets: Sequence[WeightTarget], only_arg: str
) -> list[WeightTarget]:
    if not only_arg.strip():
        return list(targets)
    wanted = {part.strip().lower() for part in only_arg.split(",") if part.strip()}
    return [
        t
        for t in targets
        if t.local_name.lower() in wanted or t.stem.lower() in wanted
    ]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--only",
        default="",
        help="Comma-separated stems or filenames to fetch from the default queue",
    )
    parser.add_argument(
        "--max-items",
        type=int,
        default=0,
        help="Maximum number of queue items to process (0 = all)",
    )
    parser.add_argument(
        "--dest",
        type=Path,
        default=DEFAULT_FP8_DIR,
        help="Destination directory for downloaded weights",
    )
    parser.add_argument(
        "--pause-seconds",
        type=float,
        default=45.0,
        help="Seconds to sleep between downloads",
    )
    parser.add_argument(
        "--no-sidecar",
        action="store_true",
        help="Skip fetching metadata sidecar files after download",
    )
    args = parser.parse_args(argv)

    targets = _filter_targets(DEFAULT_KREA2_FP8_TARGETS, args.only)
    if not targets:
        print("No matching targets in queue.", file=sys.stderr)
        return 1

    results = fetch_weights(
        targets,
        args.dest,
        max_items=args.max_items,
        pause_seconds=args.pause_seconds,
        token_resolver=default_token_resolver,
        sidecar_hook=None if args.no_sidecar else default_sidecar_hook,
    )

    for res in results:
        gb = res.size_bytes / GIB if res.size_bytes else 0.0
        print(f"[{res.status.upper()}] {res.local_name} ({gb:.2f} GB) - {res.detail}")

    return 1 if any(r.status == "failed" for r in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
