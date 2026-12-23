"""Tests for scripts.hub_secrets and resolve_surf_token."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import pytest

_HUB_ROOT = Path(__file__).resolve().parents[2]
if str(_HUB_ROOT) not in sys.path:
    sys.path.insert(0, str(_HUB_ROOT))

from scripts import hub_secrets as secrets, resolve_surf_token  # noqa: E402

CIV_1 = "0123456789abcdef0123456789abcdef"
CIV_2 = "fedcba9876543210fedcba9876543210"
HF_TOK = "hf_TestTokenValue1234567890"
DISCORD_NON_MT = "AbCdEfGhIjKlMnOpQrStUv.WxYz12.AbCdEfGhIjKlMnOpQrStUvWxYz1234"


def _sample_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            ["Civitai", CIV_1, "primary"],
            ["backup", CIV_2, "secondary"],
            ["HuggingFace", HF_TOK, ""],
            ["Ignored", "00000000000000000000000000000000", "outside block"],
            ["Discord Bot", DISCORD_NON_MT, ""],
        ]
    )


def test_resolve_token_precedence_env_over_file_over_workbook(tmp_path: Path) -> None:
    hf_dir = tmp_path / "HuggingFace"
    hf_dir.mkdir(parents=True)
    (hf_dir / "civitai.token").write_text("file_token_value", encoding="utf-8")

    loader_calls = 0

    def loader(_path: Path) -> pd.DataFrame:
        nonlocal loader_calls
        loader_calls += 1
        return _sample_df()

    # 1. Env wins over file and workbook
    tok_env = secrets.resolve_token(
        "civitai",
        hub_root=tmp_path,
        surf_path=tmp_path / "Surf.xlsx",
        env={"CIVITAI_API_TOKEN": "env_token_value"},
        workbook_loader=loader,
    )
    assert tok_env == "env_token_value"
    assert loader_calls == 0

    # 2. File wins over workbook when env is absent
    tok_file = secrets.resolve_token(
        "civitai",
        hub_root=tmp_path,
        surf_path=tmp_path / "Surf.xlsx",
        env={},
        workbook_loader=loader,
    )
    assert tok_file == "file_token_value"
    assert loader_calls == 0

    # 3. Workbook used when env and file are absent
    (hf_dir / "civitai.token").unlink()
    tok_wb = secrets.resolve_token(
        "civitai",
        hub_root=tmp_path,
        surf_path=tmp_path / "Surf.xlsx",
        env={},
        workbook_loader=loader,
    )
    assert tok_wb == CIV_1
    assert loader_calls == 1


def test_resolve_token_huggingface_fallback_env_and_surf_xlsx_env(tmp_path: Path) -> None:
    captured_paths: list[Path] = []

    def loader(path: Path) -> pd.DataFrame:
        captured_paths.append(path)
        return _sample_df()

    # HUGGINGFACE_HUB_TOKEN works when HF_TOKEN is absent
    tok = secrets.resolve_token(
        "huggingface",
        hub_root=tmp_path,
        env={"HUGGINGFACE_HUB_TOKEN": "hf_FromHubEnv"},
        workbook_loader=loader,
    )
    assert tok == "hf_FromHubEnv"
    assert captured_paths == []

    # SURF_XLSX env var is used when surf_path is None
    custom_surf = tmp_path / "CustomSurf.xlsx"
    tok_wb = secrets.resolve_token(
        "huggingface",
        hub_root=tmp_path,
        env={"SURF_XLSX": str(custom_surf)},
        workbook_loader=loader,
    )
    assert tok_wb == HF_TOK
    assert captured_paths == [custom_surf]


def test_resolve_token_unknown_kind_raises(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Unknown token kind"):
        secrets.resolve_token("invalid_kind", hub_root=tmp_path, env={})


def test_sync_secret_files_reads_workbook_once_and_writes_utf8_no_bom(tmp_path: Path) -> None:
    loader_calls = 0

    def loader(_path: Path) -> pd.DataFrame:
        nonlocal loader_calls
        loader_calls += 1
        return _sample_df()

    synced = secrets.sync_secret_files(
        surf_path=tmp_path / "Surf.xlsx",
        hub_root=tmp_path,
        workbook_loader=loader,
    )

    assert loader_calls == 1
    assert synced == {
        "HF_TOKEN": HF_TOK,
        "HUGGINGFACE_HUB_TOKEN": HF_TOK,
        "CIVITAI_API_TOKEN": CIV_1,
        "CIVITAI_API_TOKEN_ALT": CIV_2,
        "DISCORD_BOT_TOKEN": DISCORD_NON_MT,
    }

    hf_dir = tmp_path / "HuggingFace"
    expected_files = {
        "token": HF_TOK,
        "civitai.token": CIV_1,
        "civitai.token.alt": CIV_2,
        "discord.bot.token": DISCORD_NON_MT,
    }
    for filename, expected_val in expected_files.items():
        raw = (hf_dir / filename).read_bytes()
        assert not raw.startswith(b"\xef\xbb\xbf"), f"{filename} must not have UTF-8 BOM"
        assert raw.decode("utf-8") == expected_val


def test_token_parsers_civitai_hf_discord() -> None:
    df = _sample_df()
    assert secrets.civitai_tokens(df) == [CIV_1, CIV_2]
    assert secrets.huggingface_token(df) == HF_TOK
    assert secrets.discord_bot_token(df) == DISCORD_NON_MT

    # Discord token on a row without "discord" is ignored
    df_no_label = pd.DataFrame([["Other Service", DISCORD_NON_MT]])
    assert secrets.discord_bot_token(df_no_label) is None

    # HF token fallback when no row mentions "hugging"
    df_hf_fallback = pd.DataFrame([["Misc", HF_TOK]])
    assert secrets.huggingface_token(df_hf_fallback) == HF_TOK


def test_cli_sync_json_and_resolve_wrapper(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    surf_file = tmp_path / "Surf.xlsx"
    surf_file.write_bytes(b"placeholder")
    monkeypatch.setattr(pd, "read_excel", lambda *_args, **_kwargs: _sample_df())

    rc = secrets.main(["--sync-json", "--surf-path", str(surf_file), "--hub-root", str(tmp_path)])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["DISCORD_BOT_TOKEN"] == DISCORD_NON_MT
    assert payload["CIVITAI_API_TOKEN_ALT"] == CIV_2

    monkeypatch.setattr(secrets, "DEFAULT_HUB_ROOT", tmp_path)
    monkeypatch.setenv("DISCORD_BOT_TOKEN", "env_discord_override")
    rc_wrap = resolve_surf_token.main(["discord", "--surf-path", str(surf_file)])
    assert rc_wrap == 0
    assert capsys.readouterr().out.strip() == "env_discord_override"
