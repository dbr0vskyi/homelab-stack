"""Tests for settings.spec.md."""

from __future__ import annotations

import io
import logging
from pathlib import Path

import pytest
from pydantic import ValidationError

from homespeaker.redaction import redact, redacted_logs
from homespeaker.settings import MASK, NOT_SET, LogLevel, Settings, describe

FAKE_KEY = "sk-ant-test-0000000000000000"  # gitleaks:allow (fake value for tests)
FAKE_PUBLIC_KEY = "pk-lf-test-1111111111111111"  # gitleaks:allow (fake value for tests)
FAKE_SECRET_KEY = "sk-lf-test-2222222222222222"  # gitleaks:allow (fake value for tests)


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
    assert settings.llm_model == "claude-haiku-5-5"


# CFG-AC2
def test_described_model_is_the_default_or_the_one_set(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert "SPEAKER_LLM_MODEL=claude-haiku-5-5" in describe(Settings())
    monkeypatch.setenv("SPEAKER_LLM_MODEL", "claude-test-model")
    assert "SPEAKER_LLM_MODEL=claude-test-model" in describe(Settings())


# CFG-AC2: an empty value, as .env.example has it, counts as not set
def test_empty_value_is_not_set(clean_env: Path) -> None:
    write_env(clean_env, "ANTHROPIC_API_KEY=\n")
    assert Settings().anthropic_api_key is None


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


def set_all_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", FAKE_KEY)
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", FAKE_PUBLIC_KEY)
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", FAKE_SECRET_KEY)


# CFG-AC5
def test_redact_masks_every_key_in_a_text(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    text = f"{FAKE_KEY} {FAKE_PUBLIC_KEY}, {FAKE_SECRET_KEY} and again {FAKE_KEY}"
    assert redact(text, Settings()) == text
    set_all_keys(monkeypatch)
    assert redact(text, Settings()) == f"{MASK} {MASK}, {MASK} and again {MASK}"


# CFG-AC5
def test_redacted_logs_mask_keys_and_then_restore_logging(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_all_keys(monkeypatch)
    printed = io.StringIO()
    handler = logging.StreamHandler(printed)
    logger = logging.getLogger("tests.redaction")
    logger.addHandler(handler)
    factory = logging.getLogRecordFactory()
    try:
        with redacted_logs(Settings()):
            try:
                raise RuntimeError(f"rejected {FAKE_SECRET_KEY}")
            except RuntimeError:
                logger.exception("call with %s failed", FAKE_KEY)
            # makeRecord lets the test choose the stack text.
            record = logger.makeRecord(
                logger.name,
                logging.ERROR,
                __file__,
                1,
                "with a stack",
                (),
                None,
                sinfo=f"Stack: {FAKE_PUBLIC_KEY}",
            )
            logger.handle(record)
        assert logging.getLogRecordFactory() is factory

        with pytest.raises(KeyError), redacted_logs(Settings()):
            raise KeyError("left by an exception")
        assert logging.getLogRecordFactory() is factory
    finally:
        logger.removeHandler(handler)

    output = printed.getvalue()
    assert f"call with {MASK} failed" in output
    assert f"RuntimeError: rejected {MASK}" in output
    assert f"Stack: {MASK}" in output
    for key in (FAKE_KEY, FAKE_PUBLIC_KEY, FAKE_SECRET_KEY):
        assert key not in output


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
