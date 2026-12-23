"""Messages that a program of the home sends to people on its own.

Any process that shares the data folder calls `send`, and the Telegram bot
delivers (TGB-B18). Each message is one file: it appears whole, survives a
restart, and is removed once Telegram has taken it.
"""

from __future__ import annotations

import contextlib
import logging
import time
import uuid
from collections.abc import Iterator
from pathlib import Path

from pydantic import BaseModel, ConfigDict, ValidationError

from homespeaker.settings import Settings

FOLDER = "outbox"

logger = logging.getLogger(__name__)


class OutgoingMessage(BaseModel):
    """A text for one approved chat, or for the owner when none is named."""

    model_config = ConfigDict(frozen=True)

    text: str
    # The `conversation` of the messages that came from that chat.
    conversation: str | None = None


def send(settings: Settings, text: str, *, conversation: str | None = None) -> None:
    """Leave a message for the bot to deliver. Raises `OSError` when it cannot be kept."""
    if not text.strip():
        msg = "a message needs a text"
        raise ValueError(msg)
    folder = settings.data_dir / FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    # The time first, so that sorting by name gives the order of sending.
    file = folder / f"{time.time_ns():020}-{uuid.uuid4().hex}.json"
    aside = file.with_suffix(".tmp")
    try:
        aside.touch(mode=0o600)
        aside.write_text(
            OutgoingMessage(text=text, conversation=conversation).model_dump_json(), "utf-8"
        )
        aside.replace(file)
    except OSError:
        # A full disk may take the empty file and not the words. A message is tried
        # again for as long as it takes, so nothing must be left behind each time.
        with contextlib.suppress(OSError):  # the first error is the one to tell
            aside.unlink(missing_ok=True)
        raise


def waiting(settings: Settings) -> Iterator[tuple[Path, OutgoingMessage]]:
    """The messages not delivered yet, the oldest first. Delete a file once it is sent."""
    for file in sorted((settings.data_dir / FOLDER).glob("*.json")):
        try:
            message = OutgoingMessage.model_validate_json(file.read_bytes())
        except ValidationError:
            logger.warning("A message in the outbox cannot be read and is dropped")
            file.unlink(missing_ok=True)
            continue
        yield file, message
