"""Tests for what reaches the log (settings.spec.md, and TURN-B18's "no audio")."""

from __future__ import annotations

import asyncio
import contextvars
import io
import logging
from pathlib import Path

import pytest

# Generated protobuf code: mypy cannot see the classes it creates.
from aioesphomeapi.api_pb2 import VoiceAssistantAudio  # type: ignore[attr-defined]
from loguru import logger as loguru_logger

from homespeaker.logs import (
    HeldLines,
    configure_logging,
    contents_hidden,
    forward_loguru,
    withheld,
)
from homespeaker.redaction import redacted_logs
from homespeaker.settings import MASK, LogLevel, Settings

FAKE_KEY = "sk-ant-test-0000000000000000"  # gitleaks:allow (fake value for tests)


# CFG-AC8 (CFG-B8)
@pytest.mark.parametrize("configured", list(LogLevel))
def test_the_log_level_picks_the_lines_of_the_program_and_its_libraries(
    capsys: pytest.CaptureFixture[str], configured: LogLevel
) -> None:
    configure_logging(configured)
    forward_loguru()

    for level in LogLevel:
        number = logging.getLevelNamesMapping()[level]
        logging.getLogger("homespeaker.test").log(number, "program %s line", level)
        logging.getLogger("a.library").log(number, "library %s line", level)
        loguru_logger.log(level.value, "loguru {} line", level.value)

    err = capsys.readouterr().err
    lowest = logging.getLevelNamesMapping()[configured]
    for level in LogLevel:
        expected = 1 if logging.getLevelNamesMapping()[level] >= lowest else 0
        for source in ("program", "library", "loguru"):
            assert err.count(f"{source} {level} line") == expected, (source, level)


# CFG-B8
def test_configuring_twice_writes_a_line_once_and_keeps_other_handlers(
    capsys: pytest.CaptureFixture[str],
) -> None:
    other = io.StringIO()
    handler = logging.StreamHandler(other)
    logging.getLogger().addHandler(handler)

    configure_logging(LogLevel.INFO)
    configure_logging(LogLevel.INFO)
    forward_loguru()
    forward_loguru()
    logging.getLogger("homespeaker.test").info("from the program")
    loguru_logger.info("from loguru")

    err = capsys.readouterr().err
    assert err.count("from the program") == 1
    assert err.count("from loguru") == 1
    assert "from the program" in other.getvalue()


# TURN-B18, AC 12: the line is written (CFG-B8), its audio is not
def test_audio_in_a_log_line_is_written_as_its_size(
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging(LogLevel.DEBUG)
    log = logging.getLogger("a.library")

    log.debug("got %s", VoiceAssistantAudio(data=b"SPEECH" * 100))
    log.debug("sending %s and %s", b"SOUND" * 40, "more")
    log.debug(VoiceAssistantAudio(data=b"SPEECH" * 100))
    log.debug("a short value %r", b"x" * 32)

    err = capsys.readouterr().err
    assert "SPEECH" not in err
    assert "SOUND" not in err
    assert "got <600 bytes of audio>" in err
    assert "sending <200 bytes> and more" in err
    assert repr(b"x" * 32) in err


# TURN-B18, AC 12: the two ways `aioesphomeapi` puts bytes into a text
def test_bytes_written_out_as_text_are_not_logged(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging(LogLevel.DEBUG)
    log = logging.getLogger("a.library")

    log.debug("Sending frame: [%s]", (b"SOUND" * 40).hex())
    log.debug("error: %s", ValueError(f"invalid message: data={b'SPEECH' * 10!r}"))

    err = capsys.readouterr().err
    assert (b"SOUND" * 40).hex()[:20] not in err
    assert "SPEECH" not in err
    assert "Sending frame: [<200 bytes>]" in err
    assert "error: invalid message: data=" in err


# FUP-AC13, CFG-AC8
@pytest.mark.parametrize("released", [True, False], ids=["released", "dropped"])
def test_the_debug_lines_of_one_question_are_held_until_released_or_dropped(
    capsys: pytest.CaptureFixture[str], released: bool
) -> None:
    configure_logging(LogLevel.DEBUG)
    program = logging.getLogger("homespeaker.test")
    library = logging.getLogger("a.library")
    held = HeldLines()
    said = ["the question"]

    async def from_a_task() -> None:
        library.debug("held in a task")
        await asyncio.to_thread(library.debug, "held in a thread")

    async def another_question() -> None:
        program.debug("another context")

    async def run() -> None:
        with held.holding():
            program.debug("held by the program: %s", said)
            # It quotes nothing that was said, and waits all the same.
            library.debug("Sending HTTP Request")
            await asyncio.create_task(from_a_task())
            program.info("info at once")
            library.warning("warning at once")
            await asyncio.create_task(another_question(), context=contextvars.Context())
        program.debug("after the question")

    asyncio.run(run())
    said[0] = "changed since"

    before = capsys.readouterr().err
    for line in ("info at once", "warning at once", "another context", "after the question"):
        assert line in before
    assert "held" not in before
    assert "Sending HTTP Request" not in before

    if released:
        held.release()
        held.release()
    else:
        held.drop()
        held.release()
    after = capsys.readouterr().err

    for line in (
        "held by the program: ['the question']",
        "held in a task",
        "held in a thread",
        "Sending HTTP Request",
    ):
        assert after.count(line) == int(released), line


# FREQ-AC19 (FREQ-B19), CFG-AC8 (CFG-B8)
def test_a_withheld_logger_writes_nothing_inside_the_block(
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging(LogLevel.DEBUG)
    library = logging.getLogger("a.library")

    async def another_chat() -> None:
        library.debug("from another context")

    async def run() -> None:
        outside = contextvars.copy_context()
        with withheld("a.library"):
            for level in LogLevel:
                library.log(logging.getLevelNamesMapping()[level], "kept back")
            logging.getLogger("another.library").debug("from another logger")
            await asyncio.create_task(another_chat(), context=outside)
        library.debug("after the block")
        with withheld("a.library"):
            library.debug("kept back")

    asyncio.run(run())

    err = capsys.readouterr().err
    assert "kept back" not in err
    for line in ("from another context", "from another logger", "after the block"):
        assert line in err
    assert len(library.filters) == 1


# BPRV-AC2, CFG-AC8, AC 7
def test_a_quoting_librarys_debug_line_is_written_without_its_words(
    clean_env: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    configure_logging(LogLevel.DEBUG)
    # A child logger, which is where a library's lines come from.
    library = logging.getLogger("quoting.client")

    def send() -> None:
        try:
            raise ValueError("SAID in the error")
        except ValueError:
            library.debug("sent %s", "SAID in the arguments", exc_info=True, stack_info=True)

    # The order of `homespeaker eval`: the words are already in the message then.
    with redacted_logs(Settings()), contents_hidden("quoting"):
        send()
        library.info("an info line, %s", "kept")
        logging.getLogger("another").debug("another library, %s", "kept")
    library.debug("after the block, %s", "kept")

    err = capsys.readouterr().err
    assert "SAID" not in err
    assert "Traceback" not in err
    assert "DEBUG quoting.client: Not shown, as it may quote what was said" in err
    assert "a line of send" in err
    for line in ("an info line, kept", "another library, kept", "after the block, kept"):
        assert line in err


# CFG-AC5 (CFG-B5)
def test_a_key_is_masked_in_a_written_line(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", FAKE_KEY)
    configure_logging(LogLevel.INFO)
    forward_loguru()

    with redacted_logs(Settings()):
        logging.getLogger("a.library").warning("calling with %s", FAKE_KEY)
        loguru_logger.warning("loguru calling with {}", FAKE_KEY)

    err = capsys.readouterr().err
    assert f"calling with {MASK}" in err
    assert f"loguru calling with {MASK}" in err
    assert FAKE_KEY not in err
