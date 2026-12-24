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

from pydantic import (
    BaseModel,
    ConfigDict,
    ValidationError,
    ValidatorFunctionWrapHandler,
    field_validator,
)

from homespeaker.marked.answers import Details
from homespeaker.settings import Settings

FOLDER = "outbox"

logger = logging.getLogger(__name__)


class OutgoingMessage(BaseModel):
    """A text for one approved chat, or for the owner when none is named."""

    model_config = ConfigDict(frozen=True)

    text: str
    # The `conversation` of the messages that came from that chat.
    conversation: str | None = None
    # Of an answer that can be marked: what is kept beside its text.
    details: Details | None = None

    @field_validator("details", mode="wrap")
    @classmethod
    def _readable(cls, value: object, read: ValidatorFunctionWrapHandler) -> Details | None:
        """Details that cannot be read are left out: the text still arrives (OUT-B16)."""
        try:
            details: Details | None = read(value)
        except ValidationError:
            return None
        return details


def send(
    settings: Settings,
    text: str,
    *,
    conversation: str | None = None,
    details: Details | None = None,
) -> None:
    """Leave a message for the bot to deliver. Raises `OSError` when it cannot be kept.

    A message that does not fit with its details is kept without them (OUT-B17).
    """
    if not text.strip():
        msg = "a message needs a text"
        raise ValueError(msg)
    folder = settings.data_dir / FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    # The time first, so that sorting by name gives the order of sending.
    file = folder / f"{time.time_ns():020}-{uuid.uuid4().hex}.json"
    message = OutgoingMessage(text=text, conversation=conversation, details=details)
    try:
        _write(file, message)
    except OSError as error:
        if details is None:
            raise
        _write(file, message.model_copy(update={"details": None}))
        # The text will arrive without buttons, so say why. The type only: the
        # message of an OSError holds a path.
        logger.warning("An answer's details cannot be kept: %s", type(error).__name__)


def _write(file: Path, message: OutgoingMessage) -> None:
    """Write a message so that its file appears whole, or not at all."""
    aside = file.with_suffix(".tmp")
    try:
        aside.touch(mode=0o600)
        aside.write_text(message.model_dump_json(), "utf-8")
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
