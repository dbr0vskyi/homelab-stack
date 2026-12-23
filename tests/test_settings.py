"""Tests for settings.spec.md."""

from __future__ import annotations

import io
import logging
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from pydantic import ValidationError

from homespeaker.cli import EXIT_BAD_SETTINGS, main
from homespeaker.redaction import redact, redacted_logs
from homespeaker.settings import MASK, NOT_SET, LogLevel, Settings, describe
from homespeaker.trams import next_departures
from homespeaker.trams.live import LIVE_URL
from homespeaker.trams.timetable import TIMETABLE_URL
from tests.fake_feeds import FakeWeb, live_feed, timetable_zip

FAKE_KEY = "sk-ant-test-0000000000000000"  # gitleaks:allow (fake value for tests)
FAKE_PUBLIC_KEY = "pk-lf-test-1111111111111111"  # gitleaks:allow (fake value for tests)
FAKE_SECRET_KEY = "sk-lf-test-2222222222222222"  # gitleaks:allow (fake value for tests)
FAKE_DEVICE_KEY = "ZmFrZS1kZXZpY2Uta2V5LWZvci10ZXN0cy0wMDAwMDA="  # gitleaks:allow (fake value)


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


@pytest.mark.usefixtures("clean_env")
# CFG-AC2, AC 12
def test_defaults() -> None:
    settings = Settings()
    assert settings.anthropic_api_key is None
    assert settings.langfuse_public_key is None
    assert settings.langfuse_secret_key is None
    assert str(settings.langfuse_host) == "https://cloud.langfuse.com/"
    assert settings.log_level is LogLevel.INFO
    assert settings.timezone == "Europe/Warsaw"
    assert settings.llm_model == "claude-haiku-5-5"
    assert settings.data_dir == Path.home() / ".local" / "share" / "homespeaker"
    assert settings.speaker_host is None
    assert settings.speaker_api_key is None
    assert settings.place_names == ()
    assert settings.language == "en"
    assert settings.telegram_bot_token is None
    assert settings.telegram_accounts == ()
    assert settings.spend_alerts == (5.0, 10.0, 20.0)
    assert settings.follow_up_seconds == 5
    assert settings.follow_up_pause_ms == 300
    assert settings.follow_up_turns == 8


@pytest.mark.parametrize(
    ("variable", "value"),
    [
        ("SPEAKER_FOLLOW_UP_SECONDS", "16"),
        ("SPEAKER_FOLLOW_UP_SECONDS", "-1"),
        ("SPEAKER_FOLLOW_UP_SECONDS", "2.5"),
        ("SPEAKER_FOLLOW_UP_PAUSE_MS", "5001"),
        ("SPEAKER_FOLLOW_UP_PAUSE_MS", "-1"),
        ("SPEAKER_FOLLOW_UP_TURNS", "21"),
        ("SPEAKER_FOLLOW_UP_TURNS", "2.5"),
        ("SPEAKER_FOLLOW_UP_TURNS", "many"),
    ],
)
# CFG-AC12, AC 12
def test_a_follow_up_setting_outside_its_range_is_named(
    clean_env: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    variable: str,
    value: str,
) -> None:
    monkeypatch.setenv(variable, value)

    assert main(["config"]) == EXIT_BAD_SETTINGS

    assert variable in capsys.readouterr().err


@pytest.mark.parametrize(
    ("variable", "value"),
    [
        ("SPEAKER_FOLLOW_UP_SECONDS", "0"),
        ("SPEAKER_FOLLOW_UP_SECONDS", "15"),
        ("SPEAKER_FOLLOW_UP_PAUSE_MS", "0"),
        ("SPEAKER_FOLLOW_UP_PAUSE_MS", "5000"),
        ("SPEAKER_FOLLOW_UP_TURNS", "0"),
        ("SPEAKER_FOLLOW_UP_TURNS", "20"),
    ],
)
# CFG-AC12, AC 12
def test_a_follow_up_setting_takes_each_end_of_its_range(
    clean_env: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    variable: str,
    value: str,
) -> None:
    monkeypatch.setenv(variable, value)

    assert main(["config"]) == 0

    assert f"{variable}={value}" in capsys.readouterr().out.splitlines()


# CFG-AC2
def test_described_model_is_the_default_or_the_one_set(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert "SPEAKER_LLM_MODEL=claude-haiku-5-5" in describe(Settings())
    monkeypatch.setenv("SPEAKER_LLM_MODEL", "claude-test-model")
    assert "SPEAKER_LLM_MODEL=claude-test-model" in describe(Settings())


# CFG-B2: an empty value, as .env.example has it, counts as not set
def test_empty_value_is_not_set(clean_env: Path) -> None:
    write_env(clean_env, "ANTHROPIC_API_KEY=\n")
    assert Settings().anthropic_api_key is None


# CFG-AC9
def test_a_secret_file_gives_a_value_that_env_and_environment_do_not(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    secrets = clean_env / "secrets"
    secrets.mkdir()
    monkeypatch.setattr("homespeaker.settings.SECRETS_DIR", secrets)
    (secrets / "ANTHROPIC_API_KEY").write_text(f"{FAKE_KEY}\n", encoding="utf-8")
    (secrets / "LANGFUSE_PUBLIC_KEY").write_text(FAKE_PUBLIC_KEY, encoding="utf-8")
    (secrets / "LANGFUSE_SECRET_KEY").write_text("", encoding="utf-8")
    write_env(clean_env, "ANTHROPIC_API_KEY=\nLANGFUSE_PUBLIC_KEY=from-env\n")

    settings = Settings()

    assert settings.anthropic_api_key is not None
    assert settings.anthropic_api_key.get_secret_value() == FAKE_KEY
    assert settings.langfuse_public_key is not None
    assert settings.langfuse_public_key.get_secret_value() == "from-env"
    assert settings.langfuse_secret_key is None  # an empty file
    assert FAKE_KEY not in "\n".join(describe(settings))


# CFG-AC10
@pytest.mark.parametrize(
    ("accounts", "amounts", "numbers", "dollars"),
    [
        (" 1001 , ,1002, ", " 5 ,, 10 ", (1001, 1002), (5.0, 10.0)),
        (",,,", " , ", (), ()),
    ],
    ids=["spaces and empty parts", "commas only"],
)
def test_lists_are_separated_by_commas(
    clean_env: Path,
    monkeypatch: pytest.MonkeyPatch,
    accounts: str,
    amounts: str,
    numbers: tuple[int, ...],
    dollars: tuple[float, ...],
) -> None:
    monkeypatch.setenv("TELEGRAM_ACCOUNTS", accounts)
    monkeypatch.setenv("SPEAKER_SPEND_ALERTS", amounts)
    settings = Settings()
    assert settings.telegram_accounts == numbers
    assert settings.spend_alerts == dollars


@pytest.mark.parametrize("env_file", ["", "SPEAKER_DATA_DIR=\n"], ids=["not set", "empty"])
# CFG-B2
def test_data_dir_defaults_to_a_folder_in_the_home_folder(clean_env: Path, env_file: str) -> None:
    write_env(clean_env, env_file)
    assert Path.home().is_relative_to(clean_env)  # the test's HOME, not the developer's
    assert Settings().data_dir == Path.home() / ".local" / "share" / "homespeaker"


@pytest.mark.parametrize(
    ("env_file", "folder"),
    [("", ".local/share/homespeaker"), ("SPEAKER_DATA_DIR=~/x\n", "x")],
    ids=["default", "set"],
)
def test_the_timetable_is_downloaded_once_into_the_data_dir(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch, env_file: str, folder: str
) -> None:
    # CFG-B2, AC 8
    write_env(clean_env, env_file)
    now = datetime(2026, 12, 22, 10, 0, tzinfo=ZoneInfo("Europe/Warsaw"))
    monkeypatch.setattr("homespeaker.trams.board.utc_now", lambda: now)
    web = FakeWeb(monkeypatch)
    web.answers[LIVE_URL] = live_feed(timestamp=now)
    web.answers[TIMETABLE_URL] = timetable_zip(
        stops=[("a", "Rondo Mogilskie"), ("b", "Bronowice")],
        routes=[("4", "4")],
        trips=[("t1", "4", "daily", "Bronowice")],
        stop_times=[("t1", "10:05:00", "10:05:00", "a", 1), ("t1", "10:20:00", "10:20:00", "b", 2)],
        calendar=[("daily", "1111111", "20260101", "20271231")],
    )

    next_departures("Rondo Mogilskie")
    next_departures("Rondo Mogilskie")

    assert web.requests.count(TIMETABLE_URL) == 1
    assert (Path.home() / folder / "trams.sqlite3").is_file()


# CFG-B2
def test_data_dir_expands_the_home_folder(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SPEAKER_DATA_DIR", "~/x")
    settings = Settings()
    assert settings.data_dir == Path.home() / "x"
    assert f"SPEAKER_DATA_DIR={Path.home() / 'x'}" in describe(settings)


# CFG-B2
def test_relative_data_dir_stays_relative(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SPEAKER_DATA_DIR", "cache/trams")
    assert Settings().data_dir == Path("cache/trams")


# CFG-AC3
def test_compose_variables_are_ignored(clean_env: Path) -> None:
    write_env(clean_env, "POSTGRES_PASSWORD=not-a-setting\nTIMEZONE=Europe/Warsaw\n")
    settings = Settings()
    assert "not-a-setting" not in repr(settings)


@pytest.mark.parametrize(
    ("variable", "value"),
    [("SPEAKER_LOG_LEVEL", "LOUD"), ("SPEAKER_TIMEZONE", "Mars/Olympus")],
)
# CFG-B4 (at the settings level; the command is tested in test_cli.py)
def test_invalid_value_names_the_variable(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch, variable: str, value: str
) -> None:
    monkeypatch.setenv(variable, value)
    with pytest.raises(ValidationError) as caught:
        Settings()
    locations = {problem["loc"][0] for problem in caught.value.errors()}
    assert locations == {variable}


@pytest.mark.parametrize(
    "command", [["config"], ["trams", "next", "Rondo"]], ids=["config", "trams next"]
)
# CFG-B4: `~name` of a user that does not exist has no home folder.
def test_a_data_dir_of_an_unknown_user_is_named(
    clean_env: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: list[str],
) -> None:
    monkeypatch.setenv("SPEAKER_DATA_DIR", "~nosuchuser/x")

    assert main(command) == EXIT_BAD_SETTINGS

    assert "SPEAKER_DATA_DIR" in capsys.readouterr().err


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
def test_redact_masks_every_key_in_a_text(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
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


# CFG-AC5, CFG-AC6, AC 9
def test_config_shows_the_speaker_settings_and_hides_the_device_key(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("SPEAKER_HOST", "speaker.local")
    monkeypatch.setenv("SPEAKER_API_KEY", FAKE_DEVICE_KEY)

    assert main(["config"]) == 0

    captured = capsys.readouterr()
    lines = captured.out.splitlines()
    assert "SPEAKER_HOST=speaker.local" in lines
    assert f"SPEAKER_API_KEY={MASK}" in lines
    assert "SPEAKER_LANGUAGE=en" in lines
    assert f"LANGFUSE_SECRET_KEY={NOT_SET}" in lines
    assert FAKE_DEVICE_KEY not in captured.out + captured.err


# CFG-AC7
def test_a_language_other_than_english_is_named(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("SPEAKER_LANGUAGE", "pl")

    assert main(["config"]) == EXIT_BAD_SETTINGS

    assert "SPEAKER_LANGUAGE" in capsys.readouterr().err
