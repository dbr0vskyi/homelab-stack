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
from tests.conftest import REPO_ROOT
from tests.fake_feeds import FakeWeb, live_feed, timetable_zip

FAKE_KEY = "sk-ant-test-0000000000000000"  # gitleaks:allow (fake value for tests)
FAKE_PHOENIX_KEY = "phoenix-test-1111111111111111"  # gitleaks:allow (fake value for tests)
FAKE_DEVICE_KEY = "ZmFrZS1kZXZpY2Uta2V5LWZvci10ZXN0cy0wMDAwMDA="  # gitleaks:allow (fake value)
FAKE_GITHUB_TOKEN = "github-token-made-up-for-tests"  # gitleaks:allow (fake value)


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


@pytest.mark.parametrize(
    ("days", "exit_code"), [("-1", EXIT_BAD_SETTINGS), ("1.5", EXIT_BAD_SETTINGS), ("0", 0)]
)
# CFG-AC14, AC 5
def test_case_days_is_a_whole_number_that_is_not_negative(
    clean_env: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    days: str,
    exit_code: int,
) -> None:
    monkeypatch.setenv("SPEAKER_CASE_DAYS", days)

    assert main(["config"]) == exit_code

    assert ("SPEAKER_CASE_DAYS" in capsys.readouterr().err) is (exit_code != 0)


# CFG-AC6, AC 10
def test_config_hides_the_github_token(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("GITHUB_ISSUES_TOKEN", FAKE_GITHUB_TOKEN)

    assert main(["config"]) == 0

    captured = capsys.readouterr()
    assert f"GITHUB_ISSUES_TOKEN={MASK}" in captured.out.splitlines()
    assert FAKE_GITHUB_TOKEN not in captured.out + captured.err


@pytest.mark.usefixtures("clean_env")
# CFG-AC2, AC 12
def test_defaults() -> None:
    settings = Settings()
    assert settings.anthropic_api_key is None
    assert settings.phoenix_api_key is None
    assert str(settings.phoenix_url) == "http://127.0.0.1:6006/"
    assert settings.log_level is LogLevel.INFO
    assert settings.timezone == "Europe/Warsaw"
    assert settings.llm_model == "claude-haiku-5-5"
    assert settings.brain_model == "claude-sonnet-5-6"
    assert settings.researcher_model == "claude-haiku-5-5"
    assert settings.judge_model == "claude-opus-5-6"
    assert settings.data_dir == Path.home() / ".local" / "share" / "homespeaker"
    assert settings.speaker_host is None
    assert settings.speaker_api_key is None
    assert settings.place_names == ()
    assert settings.language == "en"
    assert settings.home_position is None
    assert settings.telegram_bot_token is None
    assert settings.telegram_accounts == ()
    assert settings.spend_alerts == (5.0, 10.0, 20.0)
    assert settings.follow_up_seconds == 5
    assert settings.follow_up_pause_ms == 300
    assert settings.follow_up_turns == 8
    assert settings.case_days == 30
    assert settings.github_issues_token is None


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
# CFG-AC15, AC 12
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
# CFG-AC15, AC 12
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


# CFG-AC2, AC 1
def test_described_model_is_the_default_or_the_one_set(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def shown() -> list[str]:
        assert main(["config"]) == 0
        return capsys.readouterr().out.splitlines()

    assert "SPEAKER_LLM_MODEL=claude-haiku-5-5" in shown()
    monkeypatch.setenv("SPEAKER_LLM_MODEL", "claude-test-model")
    assert "SPEAKER_LLM_MODEL=claude-test-model" in shown()
    assert "SPEAKER_BRAIN_MODEL=claude-sonnet-5-6" in shown()
    monkeypatch.setenv("SPEAKER_BRAIN_MODEL", "claude-other-test-model")
    assert "SPEAKER_BRAIN_MODEL=claude-other-test-model" in shown()
    assert "SPEAKER_RESEARCHER_MODEL=claude-haiku-5-5" in shown()
    monkeypatch.setenv("SPEAKER_RESEARCHER_MODEL", "claude-third-test-model")
    assert "SPEAKER_RESEARCHER_MODEL=claude-third-test-model" in shown()


@pytest.mark.parametrize(
    ("variable", "default", "work"),
    [
        ("SPEAKER_BRAIN_MODEL", "claude-sonnet-5-6", "answers"),
        ("SPEAKER_RESEARCHER_MODEL", "claude-haiku-5-5", "research"),
        ("SPEAKER_JUDGE_MODEL", "claude-opus-5-6", "judge"),
    ],
)
# CFG-AC16 (CFG-B17), AC 11
def test_the_documents_say_what_each_model_of_the_smart_agent_does(
    variable: str, default: str, work: str
) -> None:
    example = (REPO_ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
    at = example.index(f"{variable}={default}")
    comment: list[str] = []
    for line in reversed(example[:at]):
        if not line.startswith("#"):
            break
        comment.insert(0, line)
    assert work in " ".join(comment)

    guide = (REPO_ROOT / "docs" / "setup-guide.md").read_text(encoding="utf-8")
    [row] = [line for line in guide.splitlines() if line.strip().startswith(f"| `{variable}` |")]
    assert work in row
    assert f"`{default}`" in row
    if variable == "SPEAKER_JUDGE_MODEL":
        for text in (" ".join(comment), row):
            assert "saved" in text
            assert "real answers" in text


# CFG-AC17 (CFG-B18)
def test_the_documents_say_how_to_turn_the_judging_of_real_answers_off() -> None:
    example = (REPO_ROOT / ".env.example").read_text(encoding="utf-8")
    block = example.split("\nSPEAKER_CASE_DAYS=")[0].split("\n# How many days")[1]
    comment = " ".join(line.removeprefix("# ") for line in block.splitlines())
    assert "0 turns" in comment
    assert "judging of real answers off" in comment

    guide = (REPO_ROOT / "docs" / "setup-guide.md").read_text(encoding="utf-8")
    part = guide.split("\n## Judging real answers\n")[1].split("\n## ")[0]
    assert "`SPEAKER_CASE_DAYS=0`" in part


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
    (secrets / "PHOENIX_API_KEY").write_text(FAKE_PHOENIX_KEY, encoding="utf-8")
    (secrets / "SPEAKER_API_KEY").write_text(FAKE_DEVICE_KEY, encoding="utf-8")
    write_env(clean_env, "ANTHROPIC_API_KEY=\nSPEAKER_API_KEY=from-env\n")

    settings = Settings()

    assert settings.anthropic_api_key is not None
    assert settings.anthropic_api_key.get_secret_value() == FAKE_KEY
    assert settings.phoenix_api_key is not None
    assert settings.phoenix_api_key.get_secret_value() == FAKE_PHOENIX_KEY
    assert settings.speaker_api_key is not None
    assert settings.speaker_api_key.get_secret_value() == "from-env"
    assert FAKE_KEY not in "\n".join(describe(settings))

    (secrets / "PHOENIX_API_KEY").write_text("", encoding="utf-8")
    assert Settings().phoenix_api_key is None  # an empty file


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


# AC 6: the rule keeps its wording, the lines of BTN-B24 included. This asserts the
# words of the rule and nothing about which lines are written, which test_logs.py proves.
def test_the_log_level_rule_keeps_its_wording() -> None:
    expected = (
        "WHEN `homespeaker` or a library it uses logs lines THE program SHALL write exactly "
        "those whose level is `SPEAKER_LOG_LEVEL` or higher, save that a DEBUG line of the "
        "hearing or of the agent's turn in a follow-up turn, whatever it holds, is not written "
        "when that turn does not count as meant for the speaker (FUP-B13), and that no line the "
        "Telegram library logs about the requests that send an alert, or about a message that "
        "quotes or pins another, or that would quote a pressed or changed message (BTN-B24), "
        "is written at any level (FREQ-B19)."
    )
    spec = (REPO_ROOT / "docs" / "specs" / "settings.spec.md").read_text(encoding="utf-8")
    rule = spec.split("### CFG-B8 The log level picks the log lines\n\n")[1].splitlines()[0]
    assert rule == expected


# CFG-AC3
def test_compose_variables_are_ignored(clean_env: Path) -> None:
    write_env(clean_env, "POSTGRES_PASSWORD=not-a-setting\nTIMEZONE=Europe/Warsaw\n")
    settings = Settings()
    assert "not-a-setting" not in repr(settings)


# CFG-AC3: an old `.env` still holds the settings of the earlier trace store.
def test_the_old_trace_settings_are_ignored(clean_env: Path) -> None:
    write_env(
        clean_env,
        "LANGFUSE_PUBLIC_KEY=old-public\nLANGFUSE_SECRET_KEY=old-secret\n"
        "LANGFUSE_HOST=https://old.example.test\n",
    )
    settings = Settings()
    shown = repr(settings) + str(settings.model_dump()) + "\n".join(describe(settings))
    for value in ("old-public", "old-secret", "old.example.test"):
        assert value not in shown
    assert settings.phoenix_api_key is None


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
    monkeypatch.setenv("PHOENIX_API_KEY", FAKE_PHOENIX_KEY)
    monkeypatch.setenv("SPEAKER_API_KEY", FAKE_DEVICE_KEY)


# CFG-AC5
def test_redact_masks_every_key_in_a_text(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    text = f"{FAKE_KEY} {FAKE_PHOENIX_KEY}, {FAKE_DEVICE_KEY} and again {FAKE_KEY}"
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
                raise RuntimeError(f"rejected {FAKE_DEVICE_KEY}")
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
                sinfo=f"Stack: {FAKE_PHOENIX_KEY}",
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
    for key in (FAKE_KEY, FAKE_PHOENIX_KEY, FAKE_DEVICE_KEY):
        assert key not in output


# CFG-AC6 (at the settings level)
def test_describe_masks_set_and_marks_missing_secrets(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", FAKE_KEY)
    lines = describe(Settings())
    assert f"ANTHROPIC_API_KEY={MASK}" in lines
    assert f"PHOENIX_API_KEY={NOT_SET}" in lines
    assert "PHOENIX_URL=http://127.0.0.1:6006" in lines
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
    assert f"PHOENIX_API_KEY={NOT_SET}" in lines
    assert "PHOENIX_URL=http://127.0.0.1:6006" in lines
    assert FAKE_DEVICE_KEY not in captured.out + captured.err


# CFG-AC12
@pytest.mark.parametrize(
    "position",
    ["52.52,13.41", " 52.52 , 13.41 ", "+52.52,-13.41", "-90,-180", "90,180"],
    ids=["plain", "spaces", "signs", "lowest", "highest"],
)
def test_config_accepts_a_position(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch, position: str
) -> None:
    monkeypatch.setenv("SPEAKER_HOME_POSITION", position)

    assert main(["config"]) == 0


# CFG-AC12, CFG-AC13. The values hold digits that no error message holds by chance.
@pytest.mark.parametrize(
    "value",
    [
        "91.4321,13.3777",
        "52.5163,181.7349",
        "52.5163",
        "52.5163,13.3777,7.7495",
        "nan,13.3777",
        "inf,13.3777",
        "5263e-2,13.3777",  # 52.63, in range: refused for how it is written
        "52.5163;13.3777",
    ],
    ids=[
        "latitude",
        "longitude",
        "one number",
        "three numbers",
        "nan",
        "inf",
        "exponent",
        "no comma",
    ],
)
def test_a_value_that_is_no_position_is_refused_and_not_shown(
    clean_env: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    value: str,
) -> None:
    monkeypatch.setenv("SPEAKER_HOME_POSITION", value)

    assert main(["config"]) == EXIT_BAD_SETTINGS
    with pytest.raises(ValidationError) as caught:
        Settings()

    captured = capsys.readouterr()
    assert "SPEAKER_HOME_POSITION" in captured.err
    # The whole value and each of its numbers. `inf` alone is also in "information",
    # a word of pydantic's own error text.
    numbers = [part for part in value.replace(";", ",").split(",") if any(map(str.isdigit, part))]
    parts = [value, *numbers]
    for text in (captured.out + captured.err, str(caught.value)):
        for part in parts:
            assert part not in text


# CFG-AC6, CFG-AC5
def test_the_home_position_is_masked_wherever_settings_are_printed(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["config"]) == 0
    assert f"SPEAKER_HOME_POSITION={NOT_SET}" in capsys.readouterr().out.splitlines()
    monkeypatch.setenv("SPEAKER_HOME_POSITION", "52.52,13.41")

    assert main(["config"]) == 0

    captured = capsys.readouterr()
    assert f"SPEAKER_HOME_POSITION={MASK}" in captured.out.splitlines()
    settings = Settings()
    for text in (captured.out + captured.err, repr(settings), str(settings.model_dump())):
        assert MASK in text
        assert "52.52" not in text
        assert "13.41" not in text
    assert redact("at 52.52,13.41 now", settings) == f"at {MASK} now"


# CFG-AC7
def test_a_language_other_than_english_is_named(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("SPEAKER_LANGUAGE", "pl")

    assert main(["config"]) == EXIT_BAD_SETTINGS

    assert "SPEAKER_LANGUAGE" in capsys.readouterr().err
