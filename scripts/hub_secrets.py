"""Unified token and secret resolution and synchronization for D:\\.000_CUI.

Precedence for ``resolve_token``:
1. Environment variable(s)
2. ``<hub_root>/HuggingFace/<token_file>``
3. ``Surf.xlsx`` workbook
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

KINDS = ("civitai", "civitai2", "huggingface", "discord")
DEFAULT_SURF_PATH = Path.home() / "OneDrive" / "Desktop" / "Surf.xlsx"
DEFAULT_HUB_ROOT = Path(__file__).resolve().parent.parent

HEX32 = re.compile(r"^[a-f0-9]{32}$")
HF_PREFIX = re.compile(r"^hf_[A-Za-z0-9]+$")
DISCORD_TOKEN = re.compile(r"^[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]{20,}$")


def _cell_str(value: object) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    return str(value).strip()


def _rows(df: pd.DataFrame) -> list[list[str]]:
    return [[_cell_str(df.iloc[i, j]) for j in range(df.shape[1])] for i in range(len(df))]


def discord_bot_token(df: pd.DataFrame) -> str | None:
    """Extract a 3-segment Discord bot token from rows mentioning Discord."""
    for row in _rows(df):
        if not any("discord" in cell.lower() for cell in row):
            continue
        for cell in row:
            if DISCORD_TOKEN.match(cell):
                return cell
    return None


def civitai_tokens(df: pd.DataFrame) -> list[str]:
    """Extract 32-char hex Civitai API tokens from the Civitai block."""
    tokens: list[str] = []
    in_block = False
    for row in _rows(df):
        joined = " ".join(row).lower()
        if "civit" in joined:
            in_block = True
            for cell in row:
                if HEX32.match(cell):
                    tokens.append(cell)
            continue
        if "hugging" in joined:
            in_block = False
        if not in_block:
            continue
        for cell in row:
            if HEX32.match(cell):
                tokens.append(cell)
    return tokens


def huggingface_token(df: pd.DataFrame) -> str | None:
    """Extract an ``hf_...`` token, preferring rows mentioning HuggingFace."""
    rows = _rows(df)
    for row in rows:
        if not any("hugging" in cell.lower() for cell in row):
            continue
        for cell in row:
            if HF_PREFIX.match(cell):
                return cell
    for row in rows:
        for cell in row:
            if HF_PREFIX.match(cell):
                return cell
    return None


def _civitai_at(index: int) -> Callable[[pd.DataFrame], str | None]:
    def _extract(df: pd.DataFrame) -> str | None:
        tokens = civitai_tokens(df)
        return tokens[index] if len(tokens) > index else None

    return _extract


@dataclass(frozen=True)
class _SecretSpec:
    env_vars: tuple[str, ...]
    file_name: str
    extractor: Callable[[pd.DataFrame], str | None]


_SPECS: dict[str, _SecretSpec] = {
    "huggingface": _SecretSpec(
        env_vars=("HF_TOKEN", "HUGGINGFACE_HUB_TOKEN"),
        file_name="token",
        extractor=huggingface_token,
    ),
    "civitai": _SecretSpec(
        env_vars=("CIVITAI_API_TOKEN",),
        file_name="civitai.token",
        extractor=_civitai_at(0),
    ),
    "civitai2": _SecretSpec(
        env_vars=("CIVITAI_API_TOKEN_ALT",),
        file_name="civitai.token.alt",
        extractor=_civitai_at(1),
    ),
    "discord": _SecretSpec(
        env_vars=("DISCORD_BOT_TOKEN",),
        file_name="discord.bot.token",
        extractor=discord_bot_token,
    ),
}


def _resolve_surf_path(surf_path: Path | None, env: Mapping[str, str]) -> Path:
    if surf_path is not None:
        return Path(surf_path)
    env_path = env.get("SURF_XLSX", "").strip()
    if env_path:
        return Path(env_path)
    return DEFAULT_SURF_PATH


def _default_workbook_loader(path: Path) -> pd.DataFrame:
    return pd.read_excel(path, header=None)


def _read_token_file(path: Path) -> str | None:
    if not path.is_file():
        return None
    value = path.read_text(encoding="utf-8-sig").strip()
    return value or None


def resolve_token(
    kind: str,
    *,
    surf_path: Path | None = None,
    hub_root: Path | None = None,
    env: Mapping[str, str] | None = None,
    workbook_loader: Callable[[Path], pd.DataFrame] | None = None,
) -> str | None:
    """Resolve a token by kind using precedence: env -> HuggingFace file -> Surf.xlsx."""
    spec = _SPECS.get(kind)
    if spec is None:
        raise ValueError(f"Unknown token kind: {kind!r} (expected one of {KINDS})")

    env_map = os.environ if env is None else env
    for var_name in spec.env_vars:
        value = env_map.get(var_name, "").strip()
        if value:
            return value

    root = DEFAULT_HUB_ROOT if hub_root is None else Path(hub_root)
    file_value = _read_token_file(root / "HuggingFace" / spec.file_name)
    if file_value:
        return file_value

    resolved_surf = _resolve_surf_path(surf_path, env_map)
    if workbook_loader is None and not resolved_surf.is_file():
        return None

    loader = _default_workbook_loader if workbook_loader is None else workbook_loader
    df = loader(resolved_surf)
    return spec.extractor(df)


def sync_secret_files(
    *,
    surf_path: Path | None = None,
    hub_root: Path | None = None,
    workbook_loader: Callable[[Path], pd.DataFrame] | None = None,
) -> dict[str, str]:
    """Read Surf.xlsx once, write UTF-8 (no BOM) token files, and return synced env vars."""
    resolved_surf = _resolve_surf_path(surf_path, os.environ)
    if workbook_loader is None and not resolved_surf.is_file():
        raise FileNotFoundError(f"Surf.xlsx not found: {resolved_surf}")

    loader = _default_workbook_loader if workbook_loader is None else workbook_loader
    df = loader(resolved_surf)

    root = DEFAULT_HUB_ROOT if hub_root is None else Path(hub_root)
    hf_dir = root / "HuggingFace"
    hf_dir.mkdir(parents=True, exist_ok=True)

    synced_env: dict[str, str] = {}
    for spec in _SPECS.values():
        token = spec.extractor(df)
        if not token:
            continue
        (hf_dir / spec.file_name).write_text(token, encoding="utf-8")
        for var_name in spec.env_vars:
            synced_env[var_name] = token

    return synced_env


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "target",
        nargs="?",
        help="'sync', 'resolve', or a token kind directly",
    )
    parser.add_argument(
        "kind",
        nargs="?",
        choices=KINDS,
        help="Token kind when using 'resolve <kind>'",
    )
    parser.add_argument(
        "--sync-json",
        action="store_true",
        help="Read Surf.xlsx once, write token files, and emit synced env vars as JSON",
    )
    parser.add_argument(
        "--surf-path",
        type=Path,
        default=None,
        help=f"Path to Surf.xlsx (defaults to SURF_XLSX env var or {DEFAULT_SURF_PATH})",
    )
    parser.add_argument(
        "--hub-root",
        type=Path,
        default=None,
        help=f"Hub root containing HuggingFace/ (defaults to {DEFAULT_HUB_ROOT})",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.sync_json or args.target == "sync":
        try:
            synced = sync_secret_files(surf_path=args.surf_path, hub_root=args.hub_root)
        except FileNotFoundError as exc:
            print(str(exc), file=sys.stderr)
            return 1
        if not synced:
            print("No tokens found in Surf.xlsx", file=sys.stderr)
            return 1
        print(json.dumps(synced))
        return 0

    kind = args.kind if args.target == "resolve" else args.target
    if kind not in KINDS:
        parser.error(f"Expected 'sync', '--sync-json', or token kind in {KINDS}")

    token = resolve_token(kind, surf_path=args.surf_path, hub_root=args.hub_root)
    if not token:
        return 1
    print(token)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
