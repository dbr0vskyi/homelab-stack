"""Tests for the `homespeaker config` command (settings.spec.md)."""

from __future__ import annotations

from pathlib import Path

import pytest

from homespeaker.cli import EXIT_BAD_SETTINGS, EXIT_OK, main
from homespeaker.settings import MASK, NOT_SET

FAKE_SECRET = "sk-lf-test-1111111111111111"  # gitleaks:allow (fake value for tests)


# CFG-AC4
@pytest.mark.parametrize(
    ("variable", "value"),
    [("SPEAKER_LOG_LEVEL", "LOUD"), ("SPEAKER_TIMEZONE", "Mars/Olympus")],
)
@pytest.mark.usefixtures("clean_env")
def test_config_exits_2_and_names_invalid_variable(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], variable: str, value: str
) -> None:
    monkeypatch.setenv(variable, value)
    assert main(["config"]) == EXIT_BAD_SETTINGS
    assert variable in capsys.readouterr().err


# CFG-AC5
@pytest.mark.usefixtures("clean_env")
def test_failed_config_does_not_print_secret(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", FAKE_SECRET)
    monkeypatch.setenv("SPEAKER_LOG_LEVEL", "LOUD")
    assert main(["config"]) == EXIT_BAD_SETTINGS
    captured = capsys.readouterr()
    assert FAKE_SECRET not in captured.out + captured.err
    assert "LOUD" not in captured.err  # no input value is echoed at all


# CFG-AC6
def test_config_prints_masked_settings(clean_env: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (clean_env / ".env").write_text(f"LANGFUSE_PUBLIC_KEY={FAKE_SECRET}\n", encoding="utf-8")
    assert main(["config"]) == EXIT_OK
    out = capsys.readouterr().out.splitlines()
    assert f"LANGFUSE_PUBLIC_KEY={MASK}" in out
    assert f"LANGFUSE_SECRET_KEY={NOT_SET}" in out
    assert FAKE_SECRET not in "\n".join(out)
