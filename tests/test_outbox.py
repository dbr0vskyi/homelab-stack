"""The outbox, as the programs that write first see it (outbox.spec.md)."""

from __future__ import annotations

import errno
import logging
import stat
from pathlib import Path

import pytest

from homespeaker import outbox
from homespeaker.settings import Settings

pytestmark = pytest.mark.usefixtures("clean_env")


# AC 5
def test_the_tests_name_the_specs_that_own_their_behaviours() -> None:
    owners = {
        "test_journal.py": "question-journal.spec.md",
        "test_outbox.py": "outbox.spec.md",
        "test_telegram_watch.py": "owner-alerts.spec.md",
    }
    for name, spec in owners.items():
        first_line = (Path(__file__).parent / name).read_text(encoding="utf-8").splitlines()[0]
        assert spec in first_line


# OUT-B9
def test_messages_wait_in_the_order_they_were_left() -> None:
    settings = Settings()
    assert list(outbox.waiting(settings)) == []
    outbox.send(settings, "One.")
    outbox.send(settings, "Two.", conversation="telegram-7")
    waiting = [message for _, message in outbox.waiting(settings)]
    assert [(m.text, m.conversation) for m in waiting] == [("One.", None), ("Two.", "telegram-7")]


# OUT-AC1
def test_a_message_waits_without_a_bot_and_names_its_chat_by_name_only() -> None:
    settings = Settings()
    outbox.send(settings, "One.")
    with pytest.raises(TypeError):
        outbox.send(settings, "Two.", "telegram-7")  # type: ignore[call-arg]
    assert [message.text for _, message in outbox.waiting(settings)] == ["One."]


# OUT-AC5
def test_a_damaged_message_does_not_hold_up_the_others(caplog: pytest.LogCaptureFixture) -> None:
    settings = Settings()
    outbox.send(settings, "One.")
    damaged = settings.data_dir / outbox.FOLDER / "0.json"
    damaged.write_text("{", encoding="utf-8")
    assert [message.text for _, message in outbox.waiting(settings)] == ["One."]
    assert not damaged.exists()
    assert [record.levelno for record in caplog.records] == [logging.WARNING]


# OUT-AC2
@pytest.mark.parametrize("text", ["", "  "], ids=["empty", "white space"])
def test_an_empty_text_is_refused(text: str) -> None:
    with pytest.raises(ValueError, match="needs a text"):
        outbox.send(Settings(), text)
    assert list(outbox.waiting(Settings())) == []


# OUT-AC3
def test_a_message_that_cannot_be_kept_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    taken = tmp_path / "a-file"
    taken.write_text("", encoding="utf-8")
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(taken))
    with pytest.raises(OSError, match="a-file"):
        outbox.send(Settings(), "One.")


# OUT-AC16
@pytest.mark.parametrize("failing", ["write_text", "replace"], ids=["writing", "renaming"])
def test_a_message_that_could_not_be_kept_leaves_no_file(
    monkeypatch: pytest.MonkeyPatch, failing: str
) -> None:
    full = OSError(errno.ENOSPC, "No space left on device")

    def refuse(*arguments: object) -> None:
        raise full

    monkeypatch.setattr(Path, failing, refuse)
    with pytest.raises(OSError, match="No space left") as raised:
        outbox.send(Settings(), "One.")
    assert raised.value is full
    assert list((Settings().data_dir / outbox.FOLDER).iterdir()) == []


# OUT-AC4
def test_only_its_owner_can_read_a_waiting_message() -> None:
    settings = Settings()
    outbox.send(settings, "One.")
    ((file, _),) = outbox.waiting(settings)
    assert stat.S_IMODE(file.stat().st_mode) == 0o600
