"""The outbox, as the programs that write first see it (outbox.spec.md)."""

from __future__ import annotations

import errno
import json
import logging
import stat
from datetime import UTC, datetime
from pathlib import Path

import pytest

from homespeaker import outbox
from homespeaker.marked.answers import Details, details_of
from homespeaker.settings import Settings
from homespeaker.unanswered import WayIn
from tests.conftest import REPO_ROOT

pytestmark = pytest.mark.usefixtures("clean_env")


def details(question: str = "What time is it?") -> Details:
    return details_of(
        asked_at=datetime(2027, 1, 31, 8, 30, tzinfo=UTC),
        way_in=WayIn.TELEGRAM,
        question=question,
        earlier=(),
        tool_calls=(),
        model_calls=(),
    )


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


# OUT-AC1, AC 1
def test_a_message_waits_without_a_bot_and_names_its_chat_by_name_only() -> None:
    settings = Settings()
    outbox.send(settings, "One.")
    with pytest.raises(TypeError):
        outbox.send(settings, "Two.", "telegram-7")  # type: ignore[call-arg]
    outbox.send(settings, "Three.", details=details())
    waiting = [(message.text, message.details) for _, message in outbox.waiting(settings)]
    assert waiting == [("One.", None), ("Three.", details())]


@pytest.mark.parametrize(
    "unreadable",
    ["words", {"question": "Half of it."}, {**details().model_dump(mode="json"), "new": 1}],
    ids=["no object", "fields missing", "an unknown field"],
)
# OUT-AC18
def test_details_that_cannot_be_read_do_not_hold_a_message_back(
    unreadable: object, caplog: pytest.LogCaptureFixture
) -> None:
    settings = Settings()
    outbox.send(settings, "One.", conversation="telegram-7", details=details())
    ((file, _),) = outbox.waiting(settings)
    written = {**json.loads(file.read_text("utf-8")), "details": unreadable}
    file.write_text(json.dumps(written), "utf-8")

    [(kept, message)] = outbox.waiting(settings)

    assert (message.text, message.conversation, message.details) == ("One.", "telegram-7", None)
    assert kept.exists()
    assert caplog.records == []


@pytest.mark.parametrize("room", [1_000, 0], ids=["for the text alone", "for nothing"])
# OUT-AC19, AC 10, OUT-AC20, AC 7
def test_a_message_is_kept_without_details_that_do_not_fit(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, room: int
) -> None:
    write = Path.write_text

    def short_of_room(path: Path, data: str, encoding: str | None = None) -> int:
        if len(data) > room:
            raise OSError(errno.ENOSPC, "No space left on device")
        return write(path, data, encoding)

    monkeypatch.setattr(Path, "write_text", short_of_room)
    long = details("long " * 1_000)

    if room:
        outbox.send(Settings(), "One.", details=long)
        waiting = [(m.text, m.details) for _, m in outbox.waiting(Settings())]
        assert waiting == [("One.", None)]
        # The answer will arrive without buttons: one warning says why, by type only.
        assert [(r.levelno, r.getMessage()) for r in caplog.records] == [
            (logging.WARNING, "An answer's details cannot be kept: OSError")
        ]
    else:
        with pytest.raises(OSError, match="No space left"):
            outbox.send(Settings(), "One.", details=long)
        assert list((Settings().data_dir / outbox.FOLDER).iterdir()) == []
        assert caplog.records == []  # the caller is told by the error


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


# OUT-AC21
def test_the_setup_guide_says_to_update_the_brain_and_the_bot_together() -> None:
    guide = (REPO_ROOT / "docs" / "setup-guide.md").read_text(encoding="utf-8")

    [part] = [text for text in guide.split("\n\n") if "without buttons" in text]

    for needed in ("build and start", "brain", "bot", "together", "outbox"):
        assert needed in part
