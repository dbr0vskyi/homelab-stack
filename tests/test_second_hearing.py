"""Tests for the second hearing, as second-hearing.spec.md states it.

The engine is a fake `faster_whisper`; the program's own transcriber runs. The
busy stops are a list of the test's own or those of an invented timetable. A time
limit is crossed by a hang or by a delay far above it, never by a close race.
"""

from __future__ import annotations

import asyncio
import logging
import re
import sys
import threading
import wave
from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime, timedelta
from functools import partial
from pathlib import Path

import pytest

from homespeaker import agent, cli
from homespeaker.gateway.service import GatewayService
from homespeaker.gateway.turn import APOLOGY
from homespeaker.journal import Journal
from homespeaker.logs import configure_logging, forward_loguru
from homespeaker.settings import Language, Settings
from homespeaker.trams.board import busiest_stops
from homespeaker.trams.timetable import FILE_NAME, TIMETABLE_URL, load
from homespeaker.voice import check
from homespeaker.voice.speech_to_text import (
    Transcriber,
    WhisperTranscriber,
    make_transcriber,
)
from homespeaker.voice.whisper_program import Config
from tests.fake_device import SPOKEN, FakeDevice, served, tone
from tests.fake_feeds import FakeWeb, timetable_zip
from tests.fake_speech import (
    FakeSynthesizer,
    FakeWhisper,
    fake_faster_whisper,
    fetched_models,
    louder,
    silence,
    speech,
    write_fake_piper,
)
from tests.test_agent import API_KEY, FakeClaude, words
from tests.test_gateway_tracing import Phoenix, phoenix

__all__ = ["phoenix"]  # a fixture

LOGGER = "homespeaker.voice.speech_to_text"
NAMES = ["Wierzbowa", "Brzezina"]
BUSY = ["Stara Olszyna", "Lipowa"]
FIRST = "Next train from Brezina?"
SECOND = "Next tram from Brzezina?"
# A second recording of a turn, which the fake engine does not take for the first.
ASKED_AGAIN = louder(0.5) + silence(1.2)
TRAM_WORDS = [
    "tram",
    "trams",
    "train",
    "trains",
    "line",
    "stop",
    "stops",
    "leave",
    "leaves",
    "rondo",
]


@pytest.fixture
def engine(monkeypatch: pytest.MonkeyPatch, clean_env: Path) -> FakeWhisper:
    """A fake engine, in an empty folder with none of the settings set."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    return fake_faster_whisper(monkeypatch)


def hint(names: Sequence[str]) -> str:
    """The text of TURN-B34."""
    return f"When is the next tram? Tram 8 leaves {', '.join(names)}."


def transcriber(
    names: Sequence[str] = NAMES,
    busy: Sequence[str] = BUSY,
    *,
    busy_stops: Callable[[], Sequence[str]] | None = None,
    first_seconds: float = 30.0,
    second_seconds: float = 30.0,
) -> WhisperTranscriber:
    config = Config(model="model", language="en", prompt=hint(names) if names else None)
    return WhisperTranscriber(
        config,
        names=names,
        busy_stops=busy_stops or (lambda: busy),
        first_seconds=first_seconds,
        second_seconds=second_seconds,
    )


def use[T](made: WhisperTranscriber, work: Callable[[WhisperTranscriber], Awaitable[T]]) -> T:
    async def run() -> T:
        try:
            return await work(made)
        finally:
            await made.close()

    return asyncio.run(run())


def hear(made: WhisperTranscriber, pcm: bytes | None = None) -> str:
    return use(made, lambda one: one.transcribe(pcm or speech(1)))


def scripted(engine: FakeWhisper, first: str = FIRST, second: str = SECOND) -> None:
    engine.answer(first)
    engine.answer_again(second)


def hints(engine: FakeWhisper) -> list[str | None]:
    """The hint of each hearing."""
    return [call["hint"] for call in engine.calls]


def messages(caplog: pytest.LogCaptureFixture, level: int = logging.WARNING) -> list[str]:
    """What the transcriber itself logged at `level`."""
    return [r.getMessage() for r in caplog.records if r.name == LOGGER and r.levelno == level]


def asked(claude: FakeClaude, request: int = -1) -> str:
    content: str = claude.requests[request]["messages"][-1]["content"]
    return content


@asynccontextmanager
async def served_by(
    claude: FakeClaude, made: Transcriber, synthesizer: FakeSynthesizer | None = None
) -> AsyncIterator[tuple[FakeDevice, GatewayService]]:
    """A gateway with the real transcriber, whose device can be asked to listen."""
    async with served(claude, transcriber=made, synthesizer=synthesizer or FakeSynthesizer()) as (
        device,
        service,
    ):
        _, services = await device.list_entities_services()
        actions = {one.name: one for one in services}
        service.connected(actions["speak"], actions["listen"])
        yield device, service


async def turn(device: FakeDevice, *, follow_up: bool = False, pcm: bytes = SPOKEN) -> None:
    ended = device.events.count("RUN_END")
    if follow_up:
        await device.wake("follow-up")
    else:
        await device.wake()
    await device.send_speech(pcm)
    await device.turns_ended(ended + 1)


def turn_of(claude: FakeClaude, made: WhisperTranscriber) -> FakeSynthesizer:
    """One turn of the wake word; the synthesizer says what was spoken."""
    voice = FakeSynthesizer()

    async def run() -> None:
        try:
            async with served_by(claude, made, voice) as (device, _service):
                await turn(device)
                assert tone(APOLOGY) not in device.sent_audio
        finally:
            await made.close()

    asyncio.run(run())
    return voice


def cache_timetable(web: FakeWeb, data_dir: Path, day: date) -> None:
    """Cache an invented timetable: Stara Olszyna has the most calls, then Lipowa."""
    web.answers[TIMETABLE_URL] = timetable_zip(
        stops=[("o", "Stara Olszyna"), ("l", "Lipowa")],
        routes=[("4", "4")],
        trips=[("t1", "4", "daily", "Lipowa"), ("t2", "4", "daily", "Lipowa")],
        stop_times=[
            ("t1", "10:00:00", "10:00:00", "o", 1),
            ("t1", "10:05:00", "10:05:00", "l", 2),
            ("t2", "11:00:00", "11:00:00", "o", 1),
        ],
        calendar=[("daily", "1111111", "20260101", "20261231")],
    )
    load(data_dir, day)
    web.requests.clear()


def yesterday() -> date:
    return datetime.now(UTC).date() - timedelta(days=1)


@pytest.fixture
def speech_models(engine: FakeWhisper, clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """What the real `load_speech_models` needs, with a cached timetable."""
    data = clean_env / "data"
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(data))
    cache_timetable(FakeWeb(monkeypatch), data, yesterday())
    fetched_models(data)
    write_fake_piper(clean_env, name="piper_tts")
    with wave.open(str(clean_env / "question.wav"), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(16_000)
        out.writeframes(speech(1))
    return data


def printed_seconds(out: str) -> float:
    found = re.search(r"^speech-to-text: (\d+\.\d\d) s$", out, re.MULTILINE)
    assert found
    return float(found[1])


# HEAR-AC1, AC 1
def test_a_text_with_a_tram_word_is_heard_twice(engine: FakeWhisper) -> None:
    again = [f"Is there a {word} soon?" for word in TRAM_WORDS]
    again += [f"{word.upper()} now?" for word in TRAM_WORDS]
    again += ["(coughs) Tram?", "(train horn) What now?"]
    once = [
        "Is the trampoline broken?",
        "I stopped.",
        "Go online.",
        "What time is it?",
        "(train horn)",
        " [tram bell] ♪",
        "",
    ]

    async def work(made: WhisperTranscriber) -> None:
        for index, text in enumerate([*again, *once]):
            engine.answer(text)
            (engine.folder / "calls.txt").unlink(missing_ok=True)
            await made.transcribe(speech(1 + index / 100))
            assert len(engine.calls) == (2 if text in again else 1), text

    use(transcriber(), work)


# HEAR-AC2, AC 1
def test_words_of_ending_alone_are_heard_once(engine: FakeWhisper) -> None:
    scripted(engine, "Okay, stop.", SECOND)
    claude = FakeClaude(words("Stopping."))

    turn_of(claude, transcriber())

    assert len(engine.calls) == 1
    assert asked(claude) == "Okay, stop."

    engine.answer("Stop the tram.")
    (engine.folder / "calls.txt").unlink()
    hear(transcriber())

    assert len(engine.calls) == 2


# HEAR-AC6, AC 2
def test_the_second_hint_adds_the_busiest_stops(engine: FakeWhisper, clean_env: Path) -> None:
    names = clean_env / "names.txt"
    names.write_text("Brzezina\n", encoding="utf-8")
    scripted(engine)
    made = make_transcriber(
        clean_env,
        Language.EN,
        names,
        ["Wierzbowa"],
        busy_stops=lambda: ["Brzezina", "brzezina", "Stara Olszyna"],
    )

    hear(made)

    # A stop written in another way than a first name is one of its own.
    assert hints(engine) == [
        hint(["Wierzbowa", "Brzezina"]),
        hint(["Wierzbowa", "Brzezina", "brzezina", "Stara Olszyna"]),
    ]


@pytest.mark.parametrize(("first_names", "added"), [(7, 18), (0, 20), (2, 20)])
# HEAR-AC6, AC 2
def test_the_second_hint_holds_at_most_20_stops_and_25_names(
    engine: FakeWhisper, first_names: int, added: int
) -> None:
    names = [f"Name {index}" for index in range(first_names)]
    busy = [f"Stop {index}" for index in range(30)]
    scripted(engine)

    hear(transcriber(names, busy))

    assert hints(engine) == [hint(names) if names else None, hint(names + busy[:added])]


# HEAR-AC4, AC 2
def test_a_full_first_hint_rules_out_a_second_hearing(engine: FakeWhisper) -> None:
    names = [f"Name {index}" for index in range(25)]
    scripted(engine)

    assert hear(transcriber(names)) == FIRST
    assert len(engine.calls) == 1

    (engine.folder / "calls.txt").unlink()
    hear(transcriber(names[:24]))

    assert hints(engine) == [hint(names[:24]), hint([*names[:24], BUSY[0]])]


@pytest.mark.parametrize(
    ("copy", "hearings"), [("none", 1), ("unreadable", 1), ("from an earlier day", 2)]
)
# HEAR-AC5, AC 3
def test_the_busy_stops_come_from_the_cached_timetable(
    engine: FakeWhisper,
    clean_env: Path,
    monkeypatch: pytest.MonkeyPatch,
    copy: str,
    hearings: int,
) -> None:
    data = clean_env / "data"
    web = FakeWeb(monkeypatch)
    if copy == "unreadable":
        data.mkdir()
        (data / FILE_NAME).write_bytes(b"not a database" * 100)
    elif copy == "from an earlier day":
        cache_timetable(web, data, yesterday())
    names = clean_env / "names.txt"
    names.write_text("Wierzbowa\n", encoding="utf-8")
    scripted(engine)
    made = make_transcriber(clean_env, Language.EN, names, busy_stops=partial(busiest_stops, data))

    assert hear(made) == (SECOND if hearings == 2 else FIRST)

    assert len(engine.calls) == hearings
    assert web.requests == []


@pytest.mark.parametrize("fails", [True, False], ids=["raises", "gives none"])
# HEAR-AC5, AC 3
def test_without_busy_stops_the_first_text_is_the_transcript(
    engine: FakeWhisper, caplog: pytest.LogCaptureFixture, fails: bool
) -> None:
    caplog.set_level(logging.INFO)
    scripted(engine)

    def busy_stops() -> list[str]:
        if fails:
            raise RuntimeError(f"no stops for {FIRST}")
        return []

    async def work(made: WhisperTranscriber) -> list[str]:
        return [await made.transcribe(speech(1)), await made.transcribe(speech(2))]

    assert use(transcriber(busy_stops=busy_stops), work) == [FIRST, FIRST]

    assert len(engine.calls) == 2
    assert len(engine.builds) == 1  # the same process
    warning = "No second hearing, the busy stops could not be read: RuntimeError"
    assert messages(caplog) == ([warning, warning] if fails else [])


# HEAR-AC5
def test_a_slow_reading_of_the_busy_stops_is_not_waited_for(
    engine: FakeWhisper, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    scripted(engine)
    released = threading.Event()

    def busy_stops() -> list[str]:
        released.wait(30)
        return BUSY

    async def work(made: WhisperTranscriber) -> str:
        try:
            return await made.transcribe(speech(1))
        finally:
            assert not released.is_set()
            released.set()

    assert use(transcriber(busy_stops=busy_stops, second_seconds=0.2), work) == FIRST

    assert len(engine.calls) == 1
    assert messages(caplog) == ["No second hearing, the busy stops could not be read: TimeoutError"]


# HEAR-AC3, HEAR-AC8, AC 5
def test_the_gateway_and_voice_check_use_limits_of_4_seconds(tmp_path: Path) -> None:
    made = make_transcriber(tmp_path, Language.EN, busy_stops=lambda: BUSY)

    assert (made._first_seconds, made._second_seconds) == (4.0, 4.0)


# A program whose line for a recording comes well after its reply.
LATE_LINES = """
import struct, sys, time
from homespeaker.voice.whisper_program import END_OF_RECORDING
into, out = sys.stdin.buffer, sys.stdout.buffer
def reply(text):
    out.write(struct.pack(">I", len(text)) + text)
    out.flush()
into.readline()
reply(b"")
number = 0
while header := into.read(4):
    into.read(struct.unpack(">I", header)[0])
    into.read(struct.unpack(">I", into.read(4))[0])
    number += 1
    reply(b"What time is it?")
    time.sleep(0.3)
    print(f"late line {number}", END_OF_RECORDING, sep="\\n", file=sys.stderr, flush=True)
"""


# FUP-AC13, AC 8
def test_a_recordings_late_lines_are_logged_before_its_text_is_given(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG, logger="whisper")
    config = Config(model="model", language="en", prompt=None)
    made = WhisperTranscriber(config, command=(sys.executable, "-c", LATE_LINES))

    async def work(made: WhisperTranscriber) -> list[list[str]]:
        logged = []
        for _ in range(2):
            await made.transcribe(speech(0.1))
            logged.append([r.getMessage() for r in caplog.records if r.name == "whisper"])
        return logged

    assert use(made, work) == [["late line 1"], ["late line 1", "late line 2"]]


@pytest.mark.parametrize(
    ("first_seconds", "delay", "hearings"), [(0.3, 1.5, 1), (30.0, 0.0, 2)], ids=["slow", "quick"]
)
# HEAR-AC3, AC 5
def test_a_slow_first_hearing_is_the_only_one(
    engine: FakeWhisper, first_seconds: float, delay: float, hearings: int
) -> None:
    engine.answer(FIRST, delay=delay)
    engine.answer_again(SECOND)

    assert hear(transcriber(first_seconds=first_seconds)) == (SECOND if hearings == 2 else FIRST)

    assert len(engine.calls) == hearings


@pytest.mark.parametrize(
    ("trouble", "error"), [("hang", "TimeoutError"), ("die", "SpeechToTextError")]
)
# HEAR-AC8, AC 5
def test_a_second_hearing_that_fails_or_is_late_is_given_up(
    engine: FakeWhisper, caplog: pytest.LogCaptureFixture, trouble: str, error: str
) -> None:
    caplog.set_level(logging.INFO)
    scripted(engine, second=trouble)
    claude = FakeClaude(words("Soon."))

    voice = turn_of(claude, transcriber(second_seconds=2.0))

    assert asked(claude) == FIRST
    assert voice.spoken[-1] == "Soon."
    assert messages(caplog) == [f"The second hearing was given up: {error}"]
    assert not [r for r in caplog.records if "The turn failed" in r.getMessage()]


@pytest.mark.parametrize("trouble", ["hang", "die"])
# HEAR-AC9, AC 5
def test_after_a_given_up_second_hearing_a_new_process_transcribes(
    engine: FakeWhisper, trouble: str
) -> None:
    scripted(engine, second=trouble)

    async def work(made: WhisperTranscriber) -> str:
        assert await made.transcribe(speech(1)) == FIRST
        engine.answer("What time is it?")
        return await made.transcribe(speech(2))

    assert use(transcriber(second_seconds=2.0), work) == "What time is it?"

    first, second = (build["pid"] for build in engine.builds)
    assert first != second


@pytest.mark.parametrize(
    ("second", "counts"),
    [
        (SECOND, SECOND),
        ("Next one from Brzezina?", FIRST),
        ("", FIRST),
        (" (train horn) [BLANK_AUDIO]", FIRST),
    ],
    ids=["a tram word", "no tram word", "empty", "labels alone"],
)
# HEAR-AC7, AC 4
def test_the_second_text_counts_only_with_a_tram_word(
    engine: FakeWhisper, phoenix: Phoenix, second: str, counts: str
) -> None:
    scripted(engine, second=second)
    claude = FakeClaude(words("Soon."), words("Noon."))
    made = transcriber()

    async def run() -> None:
        try:
            async with served_by(claude, made) as (device, _service):
                await turn(device)
                engine.answer("What time is it?")
                await turn(device, pcm=ASKED_AGAIN)
        finally:
            await made.close()

    asyncio.run(run())

    assert asked(claude, 0) == counts
    # The conversation holds it, as the next turn's model call shows.
    assert claude.requests[1]["messages"][0]["content"] == counts
    [first_turn, _] = phoenix.named("turn")
    assert (first_turn.attributes or {})["input.value"] == counts


# HEAR-AC7, AC 4
def test_a_second_text_of_words_of_ending_ends_a_follow_up_turn(engine: FakeWhisper) -> None:
    engine.answer("What time is it?")
    claude = FakeClaude(words("Noon."))
    made = transcriber()

    async def run() -> None:
        try:
            async with served_by(claude, made) as (device, _service):
                await turn(device)
                scripted(engine, "The tram, stop.", "Okay, stop.")
                await turn(device, follow_up=True, pcm=ASKED_AGAIN)
        finally:
            await made.close()

    asyncio.run(run())

    assert len(engine.calls) == 3
    assert len(claude.requests) == 1


@pytest.mark.parametrize("second", [SECOND, "die"], ids=["heard twice", "given up"])
# HEAR-AC14, HEAR-AC6, AC 2, AC 6
def test_the_gateway_and_voice_check_hear_a_tram_question_twice(
    engine: FakeWhisper,
    speech_models: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    second: str,
) -> None:
    counts = FIRST if second == "die" else SECOND
    claude = FakeClaude(words("Soon."), words("Later."), words("Then."))
    monkeypatch.setattr(agent, "make_client", lambda settings: claude.client)
    made, synthesizer = check.load_speech_models(Settings())
    scripted(engine, second=second)

    async def run() -> None:
        try:
            async with served_by(claude, made) as (device, _service):
                await turn(device)
                await turn(device, follow_up=True, pcm=ASKED_AGAIN)
        finally:
            await made.close()
            await synthesizer.close()

    asyncio.run(run())

    assert [asked(claude, 0), asked(claude, 1)] == [counts, counts]
    assert len(engine.calls) == 4
    # After the first names come the timetable's stops, the most calls first.
    first_hint = engine.calls[0]["hint"]
    assert engine.calls[1]["hint"] == f"{first_hint.removesuffix('.')}, Stara Olszyna, Lipowa."
    capsys.readouterr()

    assert cli.main(["voice-check", "question.wav"]) == cli.EXIT_OK

    assert f"Transcript: {counts}\n" in capsys.readouterr().out
    assert len(engine.calls) == 6
    assert "Stara Olszyna" in engine.calls[-1]["hint"]


# HEAR-AC10, AC 6
def test_the_printed_time_covers_both_hearings(
    engine: FakeWhisper,
    speech_models: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    claude = FakeClaude(words("Soon."))
    monkeypatch.setattr(agent, "make_client", lambda settings: claude.client)
    engine.answer(FIRST, delay=0.5)
    engine.answer_again(SECOND, delay=0.5)

    assert cli.main(["voice-check", "question.wav"]) == cli.EXIT_OK

    assert printed_seconds(capsys.readouterr().out) >= 1.0


@pytest.mark.parametrize(
    ("second", "second_seconds", "at_least"),
    [(SECOND, 30.0, 1.0), ("hang", 2.0, 2.5)],
    ids=["both hearings", "given up"],
)
# HEAR-AC10, AC 6
def test_the_traced_time_covers_both_hearings(
    engine: FakeWhisper, phoenix: Phoenix, second: str, second_seconds: float, at_least: float
) -> None:
    engine.answer(FIRST, delay=0.5)
    engine.answer_again(second, delay=0.5 if second == SECOND else 0.0)

    turn_of(FakeClaude(words("Soon.")), transcriber(second_seconds=second_seconds))

    [span] = phoenix.named("speech-to-text")
    assert span.start_time
    assert span.end_time
    assert (span.end_time - span.start_time) / 1e9 >= at_least


@pytest.mark.parametrize("second", [SECOND, "A wombat?"], ids=["replaced", "discarded"])
# TURN-AC20, AC 8
def test_the_texts_are_logged_at_debug_only(
    engine: FakeWhisper,
    phoenix: Phoenix,
    caplog: pytest.LogCaptureFixture,
    second: str,
) -> None:
    caplog.set_level(logging.DEBUG)
    first = "Next quokka tram?"
    scripted(engine, first, second)
    replaced = second == SECOND
    counts = second if replaced else first
    claude = FakeClaude(words("Soon."), words("Noon."))
    made = transcriber()

    async def run() -> None:
        try:
            async with served_by(claude, made) as (device, _service):
                await turn(device)
                engine.answer("What time is it?")
                await turn(device, pcm=ASKED_AGAIN)
        finally:
            await made.close()

    asyncio.run(run())

    assert not [
        r
        for r in caplog.records
        if r.levelno >= logging.INFO and any(text in r.getMessage() for text in (first, second))
    ]
    own = [r.getMessage() for r in caplog.records if r.name.startswith("homespeaker")]
    assert own.count(f"Replaced first text: {first}") == int(replaced)
    if not replaced:
        assert not [line for line in own if "wombat" in line]
    dropped = "quokka" if replaced else "wombat"
    assert asked(claude, 0) == counts
    assert dropped not in str(claude.requests)
    assert dropped not in "".join(span.to_json() for span in phoenix.spans)
    today = datetime.now(UTC).date()
    journal = Journal(Settings()).read(today - timedelta(days=1), today + timedelta(days=1))
    assert journal
    assert dropped not in str(journal)


@pytest.mark.parametrize("meant", [True, False], ids=["meant", "not meant"])
# FUP-AC13, AC 8
def test_the_lines_of_a_follow_up_turn_wait_until_it_is_meant(
    engine: FakeWhisper, capsys: pytest.CaptureFixture[str], meant: bool
) -> None:
    configure_logging("DEBUG")
    forward_loguru()
    engine.answer("What time is it?")
    claude = FakeClaude(words("Noon."), words("Soon." if meant else "SILENT"))
    made = transcriber()
    first, second = "Next quokka tram?", "Next wombat tram?"

    async def run() -> None:
        try:
            async with served_by(claude, made) as (device, _service):
                await turn(device)
                capsys.readouterr()  # from here on: the lines of the follow-up turn alone
                scripted(engine, first, second)
                await turn(device, follow_up=True, pcm=ASKED_AGAIN)
        finally:
            await made.close()

    asyncio.run(run())

    logged = capsys.readouterr().err
    assert len(engine.calls) == 3
    if meant:
        assert logged.count(f"Replaced first text: {first}") == 1
        assert f"whisper: a library that prints: {first}" in logged
        assert f"whisper: a library that prints: {second}" in logged
    else:
        assert "quokka" not in logged
        assert "wombat" not in logged


@pytest.mark.parametrize(
    ("meant", "second"),
    [(True, SECOND), (False, SECOND), (False, "hang")],
    ids=["meant", "not meant", "not meant, given up"],
)
# CFG-AC8, AC 8
def test_a_line_that_quotes_nothing_waits_with_its_follow_up_turn(
    engine: FakeWhisper, capsys: pytest.CaptureFixture[str], meant: bool, second: str
) -> None:
    configure_logging("DEBUG")
    forward_loguru()
    engine.answer("What time is it?")
    claude = FakeClaude(words("Noon."), words("Soon." if meant else "SILENT"))
    made = transcriber(second_seconds=2.0 if second == "hang" else 30.0)
    logged: list[str] = []  # the lines after the first turn

    async def run() -> None:
        try:
            async with served_by(claude, made) as (device, _service):
                await turn(device)
                capsys.readouterr()
                scripted(engine, FIRST, second)
                await turn(device, follow_up=True, pcm=ASKED_AGAIN)
                if second == "hang":
                    # The new process loads after the hearing that was given up.
                    async with asyncio.timeout(30):
                        while "a library that loads" not in "".join(logged):
                            await asyncio.sleep(0.05)
                            logged.append(capsys.readouterr().err)
        finally:
            await made.close()

    asyncio.run(run())
    # A turn writes or drops its held lines as it settles, which may be after the
    # device saw it end; closing the gateway waits for that.
    logged.append(capsys.readouterr().err)

    assert ("a library that quotes nothing" in "".join(logged)) == meant
