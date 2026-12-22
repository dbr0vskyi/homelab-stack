"""Where log lines go, and keeping audio out of them.

The program and its libraries log to standard error at `SPEAKER_LOG_LEVEL` or
higher (CFG-B8). Libraries log whole messages at DEBUG, so audio is replaced by
its size before any handler sees a line (TURN-B18). Keys are masked by
`redaction.redacted_logs`.
"""

from __future__ import annotations

import logging
import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from loguru import Message

_HANDLER_NAME = "homespeaker"
_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"

# Bytes up to this length are short protocol values, not audio.
_LONGEST_BYTES_SHOWN = 32
# `aioesphomeapi`'s two kinds of message that hold audio. Compared by name, so
# that the commands without a device do not have to import the library.
_AUDIO_MESSAGES = {"VoiceAssistantAudio", "VoiceAssistantAudioData"}
# Bytes that a library has already turned into text: a hex dump, as in
# `aioesphomeapi`'s "Sending frame" line, or a `b'...'` inside an error message.
_LONG_HEX = re.compile(rf"\b(?:[0-9a-f]{{2}}){{{_LONGEST_BYTES_SHOWN + 1},}}\b")
_LONG_BYTES_TEXT = re.compile(rf"""\bb(['"])(?:\\.|(?!\1)[^\\]){{{_LONGEST_BYTES_SHOWN + 1},}}\1""")


def _without_audio(value: object) -> object:
    """The value as it may be logged: audio and long bytes replaced by a size."""
    if type(value).__name__ in _AUDIO_MESSAGES:
        # A second microphone channel arrives as `data2`.
        size = len(getattr(value, "data", b"")) + len(getattr(value, "data2", None) or b"")
        return f"<{size} bytes of audio>"
    if isinstance(value, bytes | bytearray | memoryview):
        size = memoryview(value).nbytes
        return f"<{size} bytes>" if size > _LONGEST_BYTES_SHOWN else value
    if isinstance(value, str | BaseException):
        text = str(value)
        shortened = _LONG_HEX.sub(lambda found: f"<{len(found.group()) // 2} bytes>", text)
        shortened = _LONG_BYTES_TEXT.sub("<bytes not shown>", shortened)
        return shortened if shortened != text else value
    return value


def _wrap_record_factory() -> None:
    """Make every log record without audio, whichever handler writes it."""
    make_record = logging.getLogRecordFactory()
    if getattr(make_record, "removes_audio", False):
        return

    def make_record_without_audio(*args: object, **kwargs: object) -> logging.LogRecord:
        record = make_record(*args, **kwargs)
        record.msg = _without_audio(record.msg)
        # `args` is a tuple, or a dict when the message uses `%(name)s`.
        if isinstance(record.args, dict):
            record.args = {key: _without_audio(value) for key, value in record.args.items()}
        elif record.args:
            record.args = tuple(_without_audio(value) for value in record.args)
        return record

    make_record_without_audio.removes_audio = True  # type: ignore[attr-defined]
    logging.setLogRecordFactory(make_record_without_audio)


def configure_logging(level: str) -> None:
    """Write log lines of `level` or higher to standard error.

    Calling it again replaces the handler it added before and leaves any other
    handler alone.
    """
    _wrap_record_factory()
    root = logging.getLogger()
    root.setLevel(level)
    for handler in list(root.handlers):
        if handler.get_name() == _HANDLER_NAME:
            root.removeHandler(handler)
    handler = logging.StreamHandler()
    handler.set_name(_HANDLER_NAME)
    handler.setFormatter(logging.Formatter(_FORMAT))
    root.addHandler(handler)


def _pass_to_logging(message: Message) -> None:
    record = message.record
    error = record["exception"]
    logging.getLogger(record["name"]).log(
        record["level"].no,
        "%s",
        record["message"],
        # The exception carries its own type and traceback.
        exc_info=error.value if error else None,
    )


def forward_loguru() -> None:
    """Send loguru's lines, which Pipecat writes, through `logging`.

    Call it before the first import of `pipecat`, which logs while it is
    imported.
    """
    from loguru import logger

    # Removes loguru's own output to standard error, which has its own level.
    logger.remove()
    # `diagnose` and `backtrace` would add the values of variables to a traceback.
    logger.add(_pass_to_logging, level=0, format="{message}", diagnose=False, backtrace=False)
