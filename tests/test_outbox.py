"""The outbox, as the programs that write first see it (telegram-bot.spec.md)."""

from __future__ import annotations

import pytest

from homespeaker import outbox
from homespeaker.settings import Settings

pytestmark = pytest.mark.usefixtures("clean_env")


# TGB-AC16
def test_messages_wait_in_the_order_they_were_left() -> None:
    settings = Settings()
    assert list(outbox.waiting(settings)) == []
    outbox.send(settings, "One.")
    outbox.send(settings, "Two.", conversation="telegram-7")
    waiting = [message for _, message in outbox.waiting(settings)]
    assert [(m.text, m.conversation) for m in waiting] == [("One.", None), ("Two.", "telegram-7")]


def test_a_damaged_message_does_not_hold_up_the_others() -> None:
    settings = Settings()
    outbox.send(settings, "One.")
    (settings.data_dir / outbox.FOLDER / "0.json").write_text("{", encoding="utf-8")
    assert [message.text for _, message in outbox.waiting(settings)] == ["One."]


def test_an_empty_text_is_refused() -> None:
    with pytest.raises(ValueError, match="needs a text"):
        outbox.send(Settings(), "  ")
