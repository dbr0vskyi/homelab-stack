"""Keep the keys and the home's position out of text and log records (CFG-B5).

`SecretStr` hides a key only while it stays inside the settings. A key can
still come back in other text, such as a provider's error message, so that
text is searched for the real values before it is shown.
"""

from __future__ import annotations

import logging
import traceback
from collections.abc import Iterator
from contextlib import contextmanager

from pydantic import SecretStr

from homespeaker.settings import MASK, Settings


def redact(text: str, settings: Settings) -> str:
    """Return the text with `MASK` for every key, and the home's position, that is set."""
    for name in Settings.model_fields:
        value = getattr(settings, name)
        if isinstance(value, SecretStr) and value.get_secret_value():
            text = text.replace(value.get_secret_value(), MASK)
    return text


@contextmanager
def redacted_logs(settings: Settings) -> Iterator[None]:
    """Redact every log record made inside the `with` block.

    The record factory builds each record before any handler sees it, so
    changing the record there covers every handler.
    """
    make_record = logging.getLogRecordFactory()

    def make_redacted_record(*args: object, **kwargs: object) -> logging.LogRecord:
        record = make_record(*args, **kwargs)
        try:
            message = record.getMessage()
        except Exception:
            # The arguments do not fit the message; keep both rather than fail the caller.
            message = f"{record.msg} {record.args}"
        record.msg = redact(message, settings)
        record.args = ()
        if record.exc_info and record.exc_info[0] is not None:
            # A formatter prints `exc_text` when it is filled, instead of formatting again.
            lines = traceback.format_exception(*record.exc_info)
            record.exc_text = redact("".join(lines).rstrip("\n"), settings)
        if record.stack_info:
            record.stack_info = redact(record.stack_info, settings)
        return record

    logging.setLogRecordFactory(make_redacted_record)
    try:
        yield
    finally:
        logging.setLogRecordFactory(make_record)
