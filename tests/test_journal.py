"""The journal of questions, as question-journal.spec.md states it."""

from __future__ import annotations

import asyncio
import fcntl
import json
import logging
import os
import threading
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from homespeaker import agent, cli
from homespeaker.gateway import control
from homespeaker.journal import FOLDER, MAX_FILE_BYTES, Entry, Journal
from homespeaker.records import ModelCall
from homespeaker.settings import Settings
from tests import fake_claude_brain as fake_brain
from tests import test_brain_tasks as brain_tasks
from tests.fake_device import QUESTION, gateway, tone, wait_until
from tests.fake_speech import FakeTranscriber
from tests.test_agent import API_KEY, FakeClaude, words
from tests.test_brain_tasks import claude
from tests.test_gateway_command import Fakes, fakes, gateway_env, running_gateway
from tests.test_tracing import refused

__all__ = ["claude", "fakes", "gateway_env"]  # fixtures

NOON = datetime(2026, 12, 22, 12, 0, tzinfo=UTC)
TODAY = NOON.date()
CALL = ModelCall("claude-haiku-5-5", 100, 20, 0, 1)


def journal(at: datetime = NOON) -> Journal:
    return Journal(Settings(), now=lambda: at)


def files() -> list[Path]:
    return sorted((Settings().data_dir / FOLDER).iterdir())


@pytest.mark.usefixtures("clean_env")
def test_what_is_recorded_is_read_for_its_day_in_the_homes_time_zone() -> None:
    journal().record("speaker", [CALL])
    # 23:30 UTC is already the next day in Warsaw.
    journal(NOON.replace(hour=23, minute=30)).record("Telegram", failed_stage="agent", cause="X")

    (first,) = journal().read(TODAY, TODAY)
    (second,) = journal().read(TODAY + timedelta(days=1), TODAY + timedelta(days=1))
    assert (first.source, first.usage[0].input_tokens, first.failed_stage) == ("speaker", 100, None)
    assert (second.source, second.usage, second.failed_stage) == ("Telegram", (), "agent")


# JRN-AC12, AC 12
@pytest.mark.usefixtures("clean_env")
def test_only_the_entry_of_a_check_is_marked_as_one() -> None:
    journal().record("speaker", [CALL], check=True)
    journal().record("speaker", [CALL])

    marked, plain = (json.loads(line) for line in files()[0].read_text().splitlines())
    assert marked["check"] is True
    assert set(marked) == {"at", "source", "usage", "check"}
    assert marked["usage"] == plain["usage"]  # only what the call is billed for (JRN-B8)
    assert "check" not in plain
    assert [entry.check for entry in journal().read(TODAY, TODAY)] == [True, None]


# JRN-AC23, AC 9
@pytest.mark.usefixtures("clean_env")
def test_only_the_entry_of_a_reading_is_marked_as_one() -> None:
    journal().record("speaker", [CALL], reading=True)
    journal().record("speaker", [CALL])

    marked, plain = (json.loads(line) for line in files()[0].read_text().splitlines())
    assert marked["reading"] is True
    assert set(marked) == {"at", "source", "usage", "reading"}
    (usage,) = marked["usage"]
    assert (usage["model"], usage["input_tokens"], usage["output_tokens"]) == (CALL.model, 100, 20)
    assert "reading" not in plain
    assert [entry.reading for entry in journal().read(TODAY, TODAY)] == [True, None]


# JRN-AC24
@pytest.mark.usefixtures("clean_env")
def test_only_the_entry_of_a_judge_call_is_marked_as_one() -> None:
    journal().record("Telegram", [CALL], judge=True)
    journal().record("Telegram", judge=True)  # a call that got no reply
    journal().record("Telegram", [CALL])

    marked, unbilled, plain = (json.loads(line) for line in files()[0].read_text().splitlines())
    assert marked["judge"] is True
    assert set(marked) == {"at", "source", "usage", "judge"}  # no word of anybody
    assert marked["usage"] == plain["usage"]
    assert unbilled["usage"] == []
    assert "judge" not in plain
    assert [entry.judge for entry in journal().read(TODAY, TODAY)] == [True, True, None]


@pytest.mark.usefixtures("clean_env")
def test_a_damaged_line_is_skipped() -> None:
    journal().record("speaker", [CALL])
    with files()[0].open("a") as file:
        file.write('{"at": "2026-\n')
    journal().record("speaker", [CALL])
    assert len(journal().read(TODAY, TODAY)) == 2


@pytest.mark.usefixtures("clean_env")
# JRN-AC9
def test_a_call_is_read_back_with_every_billed_number() -> None:
    call = ModelCall(
        "claude-sonnet-5-6",
        1000,
        200,
        0,
        1,
        cache_read_tokens=600,
        cache_write_5m_tokens=300,
        cache_write_1h_tokens=50,
        web_searches=2,
    )
    journal().record("speaker", [call])
    # A line written before the journal held the cache and search numbers.
    with files()[0].open("a") as file:
        file.write(
            '{"at": "2026-12-22T12:00:00Z", "source": "speaker", "usage": '
            '[{"model": "claude-haiku-5-5", "input_tokens": 100, "output_tokens": 20}]}\n'
        )

    full, old = (entry.usage[0] for entry in journal().read(TODAY, TODAY))

    assert (full.model, full.input_tokens, full.output_tokens) == ("claude-sonnet-5-6", 1000, 200)
    assert (full.cache_read_tokens, full.web_searches) == (600, 2)
    assert (full.cache_write_5m_tokens, full.cache_write_1h_tokens) == (300, 50)
    assert (old.input_tokens, old.cache_read_tokens, old.web_searches) == (100, 0, 0)
    assert (old.cache_write_5m_tokens, old.cache_write_1h_tokens) == (0, 0)


# TGB-AC13
@pytest.mark.usefixtures("clean_env")
def test_a_new_month_removes_the_oldest_file() -> None:
    for month in (9, 10, 11, 12):
        journal(NOON.replace(month=month)).record("speaker", [CALL])
    assert [file.stem for file in files()] == ["2026-10", "2026-11", "2026-12"]


# TGB-AC13, AC 9
@pytest.mark.usefixtures("clean_env")
def test_old_months_are_removed_also_when_months_lie_between() -> None:
    for month in (1, 5, 12):
        journal(NOON.replace(month=month)).record("speaker", [CALL])
    assert [file.stem for file in files()] == ["2026-12"]


# JRN-AC6, AC 9
@pytest.mark.usefixtures("clean_env")
def test_a_month_over_its_size_takes_no_entry(caplog: pytest.LogCaptureFixture) -> None:
    folder = Settings().data_dir / FOLDER
    folder.mkdir(parents=True)
    file = folder / "2026-12.jsonl"
    file.write_bytes(b" " * (MAX_FILE_BYTES - 1) + b"\n")

    writer = journal()
    writer.record("speaker", [CALL])  # at exactly the size
    assert len(writer.read(TODAY, TODAY)) == 1
    full = file.stat().st_size
    writer.record("speaker", [CALL])
    writer.record("speaker", [CALL])

    assert file.stat().st_size == full
    warnings = [r.getMessage() for r in caplog.records if r.levelno >= logging.WARNING]
    assert warnings == ["The journal cannot be written: OSError"]


# BREC-B31
@pytest.mark.usefixtures("clean_env")
def test_record_says_whether_anything_is_left_to_try() -> None:
    folder = Settings().data_dir / FOLDER
    folder.parent.mkdir(parents=True, exist_ok=True)
    folder.touch()  # a file where the folder belongs
    assert journal().record("Telegram", [CALL]) is False

    folder.unlink()
    assert journal().record("Telegram", [CALL]) is True
    assert [entry.source for entry in journal().read(TODAY, TODAY)] == ["Telegram"]

    file = folder / "2026-12.jsonl"
    file.write_bytes(b" " * MAX_FILE_BYTES + b"\n")
    assert journal().record("Telegram", [CALL]) is True  # full: not to be tried again
    assert journal().record("Telegram", [CALL]) is True  # nor later
    assert journal().read(TODAY, TODAY) == []
    assert file.stat().st_size == MAX_FILE_BYTES + 1


# BREC-B31
@pytest.mark.usefixtures("clean_env")
def test_an_entry_written_only_in_part_can_be_tried_again(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write = os.write
    with monkeypatch.context() as full_disk:
        full_disk.setattr(os, "write", lambda descriptor, data: write(descriptor, data[:10]))
        assert journal().record("speaker", [CALL]) is False

    assert journal().record("speaker", [CALL]) is True
    (entry,) = journal().read(TODAY, TODAY)
    assert (entry.source, entry.usage[0].input_tokens) == ("speaker", 100)


# BREC-B31, AC 2
@pytest.mark.usefixtures("clean_env")
def test_an_entry_after_a_torn_line_is_read_whole() -> None:
    journal().record("speaker", [CALL])
    with files()[0].open("a") as file:
        file.write('{"at": "2026-')  # cut off before its newline
    journal().record("Telegram", [CALL])

    assert [entry.source for entry in journal().read(TODAY, TODAY)] == ["speaker", "Telegram"]


# JRN-AC22
@pytest.mark.usefixtures("clean_env")
def test_the_entry_of_a_task_is_written_once_whatever_month_holds_it() -> None:
    # The task's turn came in October, and its entry was written in November.
    began = datetime(2026, 10, 31, 12, 0, tzinfo=UTC)
    in_november = datetime(2026, 11, 2, 12, 0, tzinfo=UTC)

    assert journal(in_november).record("Telegram", [CALL], task_began=began) is True
    # Tried again in December, as after a restart: the journal holds it already.
    assert journal().record("Telegram", [CALL], task_began=began) is True
    assert journal().record("Telegram", [CALL], task_began=NOON) is True  # another task
    assert journal().record("Telegram", [CALL]) is True  # not a task

    entries = journal().read(date(2026, 11, 1), TODAY)
    assert [(entry.at, entry.task_began) for entry in entries] == [
        (in_november, began),
        (NOON, NOON),
        (NOON, None),
    ]
    lines = [line for file in files() for line in file.read_text().splitlines()]
    assert ["task_began" in json.loads(line) for line in lines] == [True, True, False]


# BREC-AC24, AC 7
def test_a_disk_that_cuts_a_tasks_entry_short_leaves_one_whole_entry_of_it(
    claude: fake_brain.FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tried = brain_tasks.sending(monkeypatch)
    write = os.write
    cut: list[bytes] = []

    def part(descriptor: int, data: bytes) -> int:
        if b'"source"' not in data:  # not a line of the journal
            return write(descriptor, data)
        cut.append(data)
        return write(descriptor, data[:10])

    async def scenario() -> None:
        async with brain_tasks.service(tmp_path) as running:
            with monkeypatch.context() as full_disk:
                full_disk.setattr(os, "write", part)
                await running.handle(brain_tasks.asked("start:boats"))
                await brain_tasks.until(lambda: tried and cut)
                assert brain_tasks.journal() == []
            # The disk takes files again, and the service goes on.
            await brain_tasks.tried_again(running, lambda: not brain_tasks.tasks_kept())
            assert [entry.source for entry in brain_tasks.journal()] == ["Telegram"]

    asyncio.run(scenario())

    assert len(brain_tasks.journal()) == 1


# AC 6, AC 7
def test_a_byte_that_is_not_utf_8_harms_only_its_own_line(
    claude: fake_brain.FakeClaude, tmp_path: Path
) -> None:
    # Dated by the real clock, so that they share the month of the task's entry.
    Journal(Settings()).record("speaker", [CALL])
    with files()[0].open("ab") as file:
        file.write(b'{"at": "\xff\n')  # as a damaged card leaves it
    Journal(Settings()).record("speaker", [CALL])

    async def scenario() -> None:
        async with brain_tasks.service(tmp_path) as running:
            await running.handle(brain_tasks.asked("start:boats"))
            await brain_tasks.settled()

    asyncio.run(scenario())

    assert len(brain_tasks.left()) == 1  # the task's message
    sources = [entry.source for entry in brain_tasks.journal()]
    assert sources == ["speaker", "speaker", "Telegram"]


def _write_many(number: int) -> None:
    for _ in range(200):
        journal().record(f"process {number}", [CALL])


# JRN-AC5, AC 9
@pytest.mark.usefixtures("clean_env")
def test_two_processes_can_write_at_once() -> None:
    with ProcessPoolExecutor(2) as pool:
        list(pool.map(_write_many, range(2)))
    lines = files()[0].read_text().splitlines()
    assert len([json.loads(line) for line in lines]) == 400
    assert len(journal().read(TODAY, TODAY)) == 400


# JRN-AC5, AC 1
@pytest.mark.usefixtures("clean_env")
def test_an_entry_waits_for_the_line_another_writer_is_writing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    folder = Settings().data_dir / FOLDER
    folder.mkdir(parents=True)
    file = folder / "2026-12.jsonl"
    theirs = f"{Entry(at=NOON, source='speaker').model_dump_json(exclude_none=True)}\n".encode()
    half = len(theirs) // 2
    flock = fcntl.flock
    refused_or_done = threading.Event()

    def telling(descriptor: int, operation: int) -> None:
        try:
            flock(descriptor, operation)
        except BlockingIOError:
            refused_or_done.set()
            raise

    monkeypatch.setattr(fcntl, "flock", telling)
    # The file closes before the pool waits for its thread, so a failed assert frees the lock.
    with ThreadPoolExecutor(1) as pool:
        with file.open("ab", buffering=0) as other:
            flock(other, fcntl.LOCK_EX)
            other.write(theirs[:half])
            ours = pool.submit(journal().record, "Telegram", [CALL])
            ours.add_done_callback(lambda _: refused_or_done.set())
            assert refused_or_done.wait(10)
            assert not ours.done()  # the writer was refused the lock and waits
            other.write(theirs[half:])
        assert ours.result() is True

    first, _ = file.read_bytes().splitlines(keepends=True)  # two lines and no empty one
    assert first == theirs
    assert [entry.source for entry in journal().read(TODAY, TODAY)] == ["speaker", "Telegram"]


# BTASK-B26, BTASK-AC17
def test_a_journal_held_locked_holds_no_message_back(
    claude: fake_brain.FakeClaude,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr("homespeaker.journal.LOCK_WAIT_SECONDS", 0.1)
    # Dated by the real clock, so that it shares the month of the task's entry.
    Journal(Settings()).record("speaker", [CALL])

    with files()[0].open("ab") as other:
        fcntl.flock(other, fcntl.LOCK_EX)

        async def scenario() -> None:
            async with brain_tasks.service(tmp_path) as running:
                try:
                    await running.handle(brain_tasks.asked("start:boats"))
                    await brain_tasks.until(brain_tasks.left)
                    assert [entry.source for entry in brain_tasks.journal()] == ["speaker"]
                finally:
                    fcntl.flock(other, fcntl.LOCK_UN)  # or a failing run would hang
                await brain_tasks.tried_again(running, lambda: not brain_tasks.tasks_kept())
                sources = [entry.source for entry in brain_tasks.journal()]
                assert sources == ["speaker", "Telegram"]

        asyncio.run(scenario())

    # One message, and it is the answer, not the word that the task could not be done.
    assert brain_tasks.left() == [(brain_tasks.about("boats"), "chat-1")]
    warnings = [
        record.getMessage()
        for record in caplog.records
        if record.name == "homespeaker.journal" and record.levelno >= logging.WARNING
    ]
    assert warnings == ["The journal cannot be written: TimeoutError"]


# TGB-AC12, AC 9
def test_a_journal_that_cannot_be_written_warns_once(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    (clean_env / "file").touch()
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(clean_env / "file"))

    async def run() -> None:
        async with gateway(FakeClaude(words("One."), words("Two."))) as rig:
            await rig.ask()
            await rig.device.turns_ended()
            await rig.ask()
            await rig.device.turns_ended(2)
            assert tone("One.") in rig.device.sent_audio
            assert tone("Two.") in rig.device.sent_audio

    asyncio.run(run())
    warnings = [r.getMessage() for r in caplog.records if r.levelno >= logging.WARNING]
    assert warnings == ["The journal cannot be written: NotADirectoryError"]


# JRN-AC8, AC 6
def test_a_slow_journal_write_holds_up_no_next_spoken_turn(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    writing, release = threading.Event(), threading.Event()
    released: list[bool] = []

    def held_record(*args: object, **kwargs: object) -> None:
        writing.set()
        released.append(release.wait(10))

    monkeypatch.setattr(Journal, "record", held_record)

    async def run() -> None:
        async with gateway(FakeClaude(words("One."), words("Two."))) as rig:
            try:
                await rig.ask()
                await rig.device.turns_ended()
                await wait_until(writing.is_set)
                await rig.ask()
                await rig.device.turns_ended(2)
                assert tone("Two.") in rig.device.sent_audio
                assert released == []  # no write has returned
            finally:
                release.set()  # or closing the gateway would wait for the writes

    asyncio.run(run())

    assert released == [True, True]


class Broken(FakeTranscriber):
    async def transcribe(self, pcm: bytes) -> str:
        raise RuntimeError(QUESTION)


# TGB-AC15, JRN-AC1, AC 9
@pytest.mark.parametrize("failing", [None, "agent", "speech-to-text"])
def test_a_spoken_turn_adds_one_entry_without_its_words(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch, failing: str | None
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    today = datetime.now(UTC).date()
    days = (today - timedelta(days=1), today + timedelta(days=1))
    reply = refused(f"cannot read {QUESTION}") if failing == "agent" else words("Zanzibar.")

    async def run() -> None:
        transcriber = Broken(QUESTION) if failing == "speech-to-text" else None
        async with gateway(FakeClaude(reply), transcriber=transcriber) as rig:
            await rig.ask()
            await rig.device.turns_ended()
            await wait_until(lambda: Journal(Settings()).read(*days))

    asyncio.run(run())

    (entry,) = Journal(Settings()).read(*days)
    assert (entry.source, entry.failed_stage) == ("speaker", failing)
    assert len(entry.usage) == (0 if failing else 1)
    text = files()[0].read_text()
    assert QUESTION not in text
    assert "Zanzibar" not in text
    if failing:
        assert entry.cause in {"RuntimeError", "the Claude API answered 500"}


# TGB-AC15, JRN-B1
def test_a_model_call_that_fails_after_its_turn_ended_is_journalled(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    today = datetime.now(UTC).date()
    days = (today - timedelta(days=1), today + timedelta(days=1))
    release = threading.Event()
    # A reply is taken when its call returns, so the held first call gets the refusal.
    claude = FakeClaude(words("Next."), refused(f"cannot read {QUESTION}"))

    def hold_the_first_call() -> None:
        if len(claude.requests) == 1:
            release.wait(10)

    claude.on_call = hold_the_first_call

    async def run() -> None:
        async with gateway(claude) as rig:
            await rig.ask()
            await wait_until(lambda: claude.requests)
            rig.device.barge_in()
            await rig.ask()
            await rig.device.turns_ended(2)
            release.set()
            await wait_until(lambda: len(Journal(Settings()).read(*days)) == 2)

    asyncio.run(run())

    entries = Journal(Settings()).read(*days)
    assert sorted((e.failed_stage or "", e.cause or "") for e in entries) == [
        ("", ""),
        ("agent", "the Claude API answered 500"),
    ]
    assert QUESTION not in files()[0].read_text()


# JRN-AC2
def test_a_turn_that_hears_no_words_adds_no_entry(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)

    async def run() -> None:
        async with gateway(FakeClaude(), transcriber=FakeTranscriber("")) as rig:
            await rig.ask()
            await rig.device.turns_ended()

    asyncio.run(run())

    assert not (Settings().data_dir / FOLDER).exists()


# JRN-AC4
def test_ask_adds_no_entry(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    claude = FakeClaude(words("It is Tuesday."))
    monkeypatch.setattr(agent, "make_client", lambda settings: claude.client)

    assert cli.main(["ask", "What day is it?"]) == cli.EXIT_OK

    assert not (Settings().data_dir / FOLDER).exists()


# GATE-AC22, AC 6
def test_the_gateway_tells_whether_the_speaker_is_connected(fakes: Fakes) -> None:
    async def status() -> str:
        return await control.request({"command": "status"})

    async def run() -> None:
        async with running_gateway(fakes):
            async with asyncio.timeout(5):
                while await status() != "connected":
                    await asyncio.sleep(0.01)
            await fakes.device.wake()  # a turn that is listening
            assert await status() == "connected"
            fakes.device.switch_off()
            async with asyncio.timeout(5):
                while await status() != "not connected":
                    await asyncio.sleep(0.01)

    asyncio.run(run())


def test_days_of_two_months_are_read(clean_env: Path) -> None:
    for day in (datetime(2026, 11, 30, 12, tzinfo=UTC), datetime(2026, 12, 1, 12, tzinfo=UTC)):
        journal(day).record("speaker", [CALL])
    assert len(journal().read(date(2026, 11, 30), date(2026, 12, 1))) == 2
