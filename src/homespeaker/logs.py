"""Where log lines go, and keeping audio out of them.

The program and its libraries log to standard error at `SPEAKER_LOG_LEVEL` or
higher (CFG-B8). Libraries log whole messages at DEBUG, so audio is replaced by
its size before any handler sees a line (TURN-B18). Keys are masked by
`redaction.redacted_logs`. The DEBUG lines of one question can be held back with
`HeldLines` (FUP-B13), and named loggers are silenced for a block with
`withheld` (FREQ-B19). `contents_hidden` keeps what was said out of the DEBUG
lines of libraries that quote it (BPRV-B2).
"""

from __future__ import annotations

import contextvars
import copy
import logging
import re
import threading
from collections.abc import Iterator
from contextlib import contextmanager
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


class HeldLines:
    """The DEBUG lines of one question, kept back until it is known whether to write them.

    Lines logged inside `holding()` are held, as are those of the tasks and
    `asyncio.to_thread` calls started there. `release` writes them and `drop`
    forgets them. Lines of INFO and higher are never held (FUP-B13).
    """

    def __init__(self) -> None:
        self._lines: list[tuple[logging.Handler, logging.LogRecord]] = []
        self._released = False
        self._dropped = False
        # The agent logs from a thread of its own.
        self._lock = threading.Lock()

    @contextmanager
    def holding(self) -> Iterator[None]:
        token = _held_lines.set(self)
        try:
            yield
        finally:
            _held_lines.reset(token)

    def keep(self, handler: logging.Handler, record: logging.LogRecord) -> bool:
        """Take the record if it is to wait or to be forgotten; `False` lets it pass."""
        with self._lock:
            if self._released:
                return False
            if not self._dropped:
                # A copy, as other handlers get the same record. The message is
                # finished now: what it was made from may change later.
                held = copy.copy(record)
                held.msg, held.args = record.getMessage(), ()
                self._lines.append((handler, held))
            return True

    def release(self) -> None:
        """Write the held lines, and let later ones pass. After `drop` it does nothing."""
        with self._lock:
            lines, self._lines = self._lines, []
            self._released = not self._dropped
        for handler, record in lines:
            handler.handle(record)

    def drop(self) -> None:
        """Forget the held lines and any that follow."""
        with self._lock:
            self._lines = []
            self._dropped = True


_held_lines: contextvars.ContextVar[HeldLines | None] = contextvars.ContextVar(
    "held_lines", default=None
)


class _HoldDebugLines(logging.Filter):
    """Keeps a handler from writing the lines that `HeldLines` takes."""

    def __init__(self, handler: logging.Handler) -> None:
        super().__init__()
        self._handler = handler

    def filter(self, record: logging.LogRecord) -> bool:
        held = _held_lines.get()
        if held is None or record.levelno >= logging.INFO:
            return True
        try:
            return not held.keep(self._handler, record)
        except Exception:
            # A message that does not fit its arguments: report it as a handler
            # would, and do not fail the code that logged it.
            self._handler.handleError(record)
            return False


_withholding: contextvars.ContextVar[bool] = contextvars.ContextVar("withholding", default=False)


def _pass_unless_withheld(_: logging.LogRecord) -> bool:
    return not _withholding.get()


@contextmanager
def withheld(*logger_names: str) -> Iterator[None]:
    """Keep the named loggers from writing any line inside the block (FREQ-B19).

    This holds for the code in the block and for the tasks it starts, not for
    other tasks. A logger's filter does not reach the lines of its child loggers,
    so name each logger that writes.
    """
    for name in logger_names:
        # A logger keeps one copy of a filter, however often it is added.
        logging.getLogger(name).addFilter(_pass_unless_withheld)
    token = _withholding.set(True)
    try:
        yield
    finally:
        _withholding.reset(token)


@contextmanager
def contents_hidden(*libraries: str) -> Iterator[None]:
    """Keep what was said out of the DEBUG lines of the named libraries (BPRV-B2).

    Inside the block each such line is still written, but says only where it came
    from. It is done in the record factory, as a logger's filter would not reach
    the lines of its child loggers.
    """
    make_record = logging.getLogRecordFactory()

    def make_record_without_contents(*args: object, **kwargs: object) -> logging.LogRecord:
        record = make_record(*args, **kwargs)
        if record.levelno < logging.INFO and record.name.partition(".")[0] in libraries:
            # The whole message: an earlier factory may have put the arguments into it.
            record.msg = f"Not shown, as it may quote what was said: a line of {record.funcName}"
            record.args = ()
            record.exc_info = record.exc_text = record.stack_info = None
        return record

    logging.setLogRecordFactory(make_record_without_contents)
    try:
        yield
    finally:
        logging.setLogRecordFactory(make_record)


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
    handler.addFilter(_HoldDebugLines(handler))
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
