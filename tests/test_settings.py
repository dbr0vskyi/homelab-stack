"""Tests for settings.spec.md."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from homespeaker.settings import MASK, NOT_SET, LogLevel, Settings, describe

FAKE_KEY = "sk-ant-test-0000000000000000"  # gitleaks:allow (fake value for tests)


def write_env(directory: Path, text: str) -> None:
    (directory / ".env").write_text(text, encoding="utf-8")


# CFG-AC1
def test_environment_wins_over_env_file(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_env(clean_env, "SPEAKER_LOG_LEVEL=WARNING\n")
    monkeypatch.setenv("SPEAKER_LOG_LEVEL", "DEBUG")
    assert Settings().log_level is LogLevel.DEBUG


# CFG-AC1
def test_env_file_wins_over_default(clean_env: Path) -> None:
    write_env(clean_env, "SPEAKER_LOG_LEVEL=WARNING\n")
    assert Settings().log_level is LogLevel.WARNING


# CFG-AC4 boundary: case does not make a log level invalid
def test_log_level_ignores_case(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SPEAKER_LOG_LEVEL", "debug")
    assert Settings().log_level is LogLevel.DEBUG


# CFG-AC2
@pytest.mark.usefixtures("clean_env")
def test_defaults() -> None:
    settings = Settings()
    assert settings.anthropic_api_key is None
    assert settings.langfuse_public_key is None
    assert settings.langfuse_secret_key is None
    assert str(settings.langfuse_host) == "https://cloud.langfuse.com/"
    assert settings.log_level is LogLevel.INFO
    assert settings.timezone == "Europe/Warsaw"


# CFG-AC2: an empty value, as .env.example has it, counts as not set
def test_empty_value_is_not_set(clean_env: Path) -> None:
    write_env(clean_env, "ANTHROPIC_API_KEY=\n")
    assert Settings().anthropic_api_key is None


# CFG-AC2, AC 8
@pytest.mark.parametrize("env_file", ["", "SPEAKER_DATA_DIR=\n"], ids=["not set", "empty"])
def test_data_dir_defaults_to_a_folder_in_the_home_folder(clean_env: Path, env_file: str) -> None:
    write_env(clean_env, env_file)
    assert Path.home().is_relative_to(clean_env)  # the test's HOME, not the developer's
    assert Settings().data_dir == Path.home() / ".local" / "share" / "homespeaker"


# CFG-AC2, AC 8
def test_data_dir_expands_the_home_folder(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SPEAKER_DATA_DIR", "~/x")
    settings = Settings()
    assert settings.data_dir == Path.home() / "x"
    assert f"SPEAKER_DATA_DIR={Path.home() / 'x'}" in describe(settings)


# CFG-AC2, AC 8
def test_relative_data_dir_stays_relative(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SPEAKER_DATA_DIR", "cache/trams")
    assert Settings().data_dir == Path("cache/trams")


# CFG-AC3
def test_compose_variables_are_ignored(clean_env: Path) -> None:
    write_env(clean_env, "POSTGRES_PASSWORD=not-a-setting\nTIMEZONE=Europe/Warsaw\n")
    settings = Settings()
    assert "not-a-setting" not in repr(settings)


# CFG-AC4 (at the settings level; the command is tested in test_cli.py)
@pytest.mark.parametrize(
    ("variable", "value"),
    [("SPEAKER_LOG_LEVEL", "LOUD"), ("SPEAKER_TIMEZONE", "Mars/Olympus")],
)
def test_invalid_value_names_the_variable(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch, variable: str, value: str
) -> None:
    monkeypatch.setenv(variable, value)
    with pytest.raises(ValidationError) as caught:
        Settings()
    locations = {problem["loc"][0] for problem in caught.value.errors()}
    assert locations == {variable}


# CFG-AC5
def test_printed_settings_hide_secrets(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", FAKE_KEY)
    settings = Settings()
    for text in (repr(settings), str(settings), str(settings.model_dump())):
        assert FAKE_KEY not in text
    assert MASK in repr(settings)
    # The real value is still there for the code that needs it.
    assert settings.anthropic_api_key is not None
    assert settings.anthropic_api_key.get_secret_value() == FAKE_KEY


# CFG-AC6 (at the settings level)
def test_describe_masks_set_and_marks_missing_secrets(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", FAKE_KEY)
    lines = describe(Settings())
    assert f"ANTHROPIC_API_KEY={MASK}" in lines
    assert f"LANGFUSE_SECRET_KEY={NOT_SET}" in lines
    assert "LANGFUSE_HOST=https://cloud.langfuse.com" in lines
    assert len(lines) == len(Settings.model_fields)
