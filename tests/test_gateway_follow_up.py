"""Talking on without the wake word, as follow-up-turn.spec.md states it."""

from __future__ import annotations

import asyncio
import logging
import re
import threading
import time
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from aioesphomeapi import UserService

from homespeaker import agent
from homespeaker.gateway.turn import APOLOGY
from homespeaker.hand_over_tool import INSTRUCTION_LINE
from homespeaker.journal import Entry, Journal
from homespeaker.logs import configure_logging, forward_loguru
from homespeaker.settings import Settings
from tests.fake_device import (
    SPOKEN,
    Gateway,
    LabelledVoice,
    gateway,
    serve,
    tone,
    wait_until,
)
from tests.fake_speech import FakeTranscriber, louder, peak, silence
from tests.test_agent import API_KEY, FakeClaude, asks, use, words
from tests.test_agent_evaluation import SPEECH_LINE
from tests.test_gateway_tracing import STAGES, Phoenix, phoenix
from tests.test_tracing import refused

__all__ = ["phoenix"]  # a fixture

FOLLOW_UP = "follow-up"
QUESTION = "What time is it?"
FIRST = ["What time is it?", "It is noon."]
BUSY = "The speaker is busy with a turn."
SORRY = tone(APOLOGY)


@pytest.fixture(autouse=True)
def settings(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)


async def offer_listen(rig: Gateway) -> None:
    """Hand the service the device's actions, `listen` among them."""
    _, services = await rig.device.list_entities_services()
    actions: dict[str, UserService] = {service.name: service for service in services}
    rig.service.connected(actions["speak"], actions["listen"])


@asynccontextmanager
async def talking(
    claude: FakeClaude,
    *,
    transcriber: FakeTranscriber | None = None,
    voice: LabelledVoice | None = None,
    answer_seconds: float = 20.0,
    clock: Callable[[], float] = time.monotonic,
) -> AsyncIterator[Gateway]:
    """A gateway serving a device that can be asked to listen."""
    async with gateway(
        claude,
        transcriber=transcriber,
        voice=voice,
        answer_seconds=answer_seconds,
        clock=clock,
    ) as rig:
        await offer_listen(rig)
        yield rig


async def turn(
    rig: Gateway, question: str = QUESTION, *, phrase: str = "Hey Jarvis", pcm: bytes = SPOKEN
) -> None:
    """A whole turn: start it, say something and wait until it has ended."""
    ended = rig.device.events.count("RUN_END")
    rig.transcriber.text = question
    await rig.device.wake(phrase)
    await rig.device.send_speech(pcm)
    await rig.device.turns_ended(ended + 1)


async def follow_up(rig: Gateway, question: str = "And now?", *, pcm: bytes = SPOKEN) -> None:
    await turn(rig, question, phrase=FOLLOW_UP, pcm=pcm)


def earlier(claude: FakeClaude, request: int = -1) -> list[str]:
    """What a model call carried before its own question."""
    return [message["content"] for message in claude.requests[request]["messages"][:-1]]


def journal() -> list[Entry]:
    today = datetime.now(UTC).date()
    return Journal(Settings()).read(today - timedelta(days=1), today + timedelta(days=1))


def warnings(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.levelno >= logging.WARNING]


def hold_call(claude: FakeClaude, number: int) -> threading.Event:
    """Make the model call of that number, from 1, wait until the event is set."""
    release = threading.Event()

    def held() -> None:
        if len(claude.requests) == number:
            release.wait(10)

    claude.on_call = held
    return release


@pytest.mark.parametrize("pause", [None, 800], ids=["default pause", "set pause"])
def test_after_a_whole_answer_the_device_is_asked_to_listen_before_the_turn_ends(
    monkeypatch: pytest.MonkeyPatch, pause: int | None
) -> None:
    # FUP-AC1, AC 1
    if pause is not None:
        monkeypatch.setenv("SPEAKER_FOLLOW_UP_PAUSE_MS", str(pause))
    expected = pause or 300

    async def run() -> None:
        async with talking(FakeClaude(words("It is noon."), words("Still noon."))) as rig:
            await turn(rig)
            assert rig.device.pauses == [expected]
            log = rig.device.log
            assert log.index(("listen", expected)) < log.index(("event", "RUN_END"))

            await follow_up(rig)
            assert rig.device.pauses == [expected, expected]
            assert bytes(rig.device.received) == tone("It is noon.") + tone("Still noon.")

    asyncio.run(run())


@pytest.mark.parametrize(
    "kind",
    [
        "say",
        "failed turn",
        "could not finish",
        "no speech",
        "cut by the wake word",
        "stop request",
        "lost connection",
        "no seconds",
        "no turns",
    ],
)
def test_a_turn_without_a_whole_answer_asks_for_nothing(
    monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    # FUP-AC2, FUP-AC4, AC 1
    if kind == "no seconds":
        monkeypatch.setenv("SPEAKER_FOLLOW_UP_SECONDS", "0")
    if kind == "no turns":
        monkeypatch.setenv("SPEAKER_FOLLOW_UP_TURNS", "0")
    reply = words("" if kind == "could not finish" else "It is noon.")
    cut = kind in ("cut by the wake word", "stop request", "lost connection")

    async def run() -> None:
        voice = LabelledVoice(seconds=3.0 if cut else 0.1)
        claude = FakeClaude(refused("no") if kind == "failed turn" else reply)
        async with talking(claude, voice=voice) as rig:
            if kind == "say":
                assert await rig.service.say("Dinner is ready.") is None
            elif kind == "no speech":
                await turn(rig, pcm=silence(6.0))
            elif cut:
                await rig.ask()
                await wait_until(lambda: rig.device.received)
                if kind == "cut by the wake word":
                    rig.device.barge_in()
                elif kind == "stop request":
                    await rig.device.stop_request()
                else:
                    rig.device.drop()
                await asyncio.sleep(0.1)
            else:
                await turn(rig)
            assert rig.device.pauses == []

    asyncio.run(run())


def test_a_failed_call_of_listen_is_one_warning_and_the_turn_still_ends(
    caplog: pytest.LogCaptureFixture,
) -> None:
    # A call that does not reach the device (FUP-B1) does not fail the turn.
    async def run() -> None:
        async with talking(FakeClaude(words("It is noon."))) as rig:
            rig.device.listen_fails = True
            await turn(rig)
            assert rig.device.events[-1] == "RUN_END"

    asyncio.run(run())

    [line] = warnings(caplog)
    assert "APIConnectionError" in line
    assert "did not arrive" not in line


def test_follow_up_turns_in_a_row_are_limited_and_the_wake_word_starts_anew(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # FUP-AC3, AC 4
    monkeypatch.setenv("SPEAKER_FOLLOW_UP_TURNS", "2")

    async def run() -> None:
        async with talking(FakeClaude(*[words("Yes.") for _ in range(7)])) as rig:
            await turn(rig)
            await follow_up(rig)
            assert len(rig.device.pauses) == 2
            await follow_up(rig)
            assert len(rig.device.pauses) == 2

            await turn(rig)
            await follow_up(rig)
            assert len(rig.device.pauses) == 4

            # The wake word takes over the next follow-up turn: the count starts anew.
            ended = rig.device.events.count("RUN_END")
            await rig.device.wake(FOLLOW_UP)
            rig.device.wake_word_in_follow_up()
            await rig.device.send_speech(SPOKEN)
            await rig.device.turns_ended(ended + 1)
            assert len(rig.device.pauses) == 5
            await follow_up(rig)
            assert len(rig.device.pauses) == 6

    asyncio.run(run())


def test_a_follow_up_question_is_answered_with_the_earlier_exchanges_and_remembered(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # FUP-AC5, AC 3, AC 4: the set window bounds where speech begins (FUP-B6)
    monkeypatch.setenv("SPEAKER_FOLLOW_UP_SECONDS", "10")
    claude = FakeClaude(words("It is noon."), words("Still noon."), words("Yes."))

    async def run() -> None:
        async with talking(claude) as rig:
            await turn(rig)
            # Within the window, although longer than a wake word's 5 seconds.
            await follow_up(rig, pcm=silence(8.0) + SPOKEN)
            assert earlier(claude) == FIRST
            await turn(rig, "Really?")

        assert earlier(claude) == [*FIRST, "And now?", "Still noon."]

    asyncio.run(run())


@pytest.mark.parametrize(
    ("transcript", "pcm"),
    [("And now?", silence(6.0)), ("", SPOKEN), (" ...?!", SPOKEN)],
    ids=["no speech", "no word", "no letter or digit"],
)
def test_a_follow_up_turn_without_words_ends_without_a_sound(
    phoenix: Phoenix, transcript: str, pcm: bytes
) -> None:
    # FUP-AC6, AC 3
    claude = FakeClaude(words("It is noon."))

    async def run() -> None:
        async with talking(claude) as rig:
            await turn(rig)
            await follow_up(rig, transcript, pcm=pcm)
            assert bytes(rig.device.received) == tone("It is noon.")
            assert len(rig.device.pauses) == 1

    asyncio.run(run())

    assert len(claude.requests) == 1
    assert len(phoenix.named("turn")) == 1
    assert len(journal()) == 1


def not_heard(rig: Gateway, claude: FakeClaude) -> tuple[int, int, int]:
    return len(rig.transcriber.heard), len(rig.device.sent_audio), len(claude.requests)


@pytest.mark.parametrize("why", ["never asked", "another turn", "lost connection", "failed call"])
def test_a_follow_up_turn_that_was_not_asked_for_ends_unanswered(why: str) -> None:
    # GATE-AC13
    claude = FakeClaude(words("It is noon."))

    async def run() -> None:
        async with talking(claude) as rig:
            if why != "never asked":
                rig.device.listen_fails = why == "failed call"
                await turn(rig)
            if why == "another turn":
                await turn(rig, pcm=silence(6.0))
            elif why == "lost connection":
                rig.device.drop()
                await asyncio.sleep(0.05)
                await serve(rig.device, rig.service)
                await offer_listen(rig)
            before = not_heard(rig, claude)
            await follow_up(rig)
            assert not_heard(rig, claude) == before

    asyncio.run(run())


def test_say_in_the_pause_is_spoken_and_no_follow_up_is_kept() -> None:
    # GATE-AC10, GATE-AC13
    claude = FakeClaude(words("It is noon."))

    async def run() -> None:
        async with talking(claude) as rig:
            await turn(rig)
            assert await rig.service.say("Dinner is ready.") is None
            assert tone("Dinner is ready.") in rig.device.sent_audio
            assert len(claude.requests) == 1  # `say` asks no model
            before = not_heard(rig, claude)
            await follow_up(rig)
            assert not_heard(rig, claude) == before

    asyncio.run(run())


@pytest.mark.parametrize("when", ["during the turn", "before the device started it"])
def test_say_that_meets_a_follow_up_turn_is_answered_busy(
    monkeypatch: pytest.MonkeyPatch, when: str
) -> None:
    # GATE-AC12
    async def run() -> None:
        async with talking(FakeClaude(words("It is noon."), words("Still noon."))) as rig:
            await turn(rig)
            if when == "during the turn":
                await rig.device.wake(FOLLOW_UP)
                assert await rig.service.say("Dinner is ready.") == BUSY
            else:

                async def follow_up_first(service: UserService, data: dict[str, Any]) -> None:
                    await rig.device.wake(FOLLOW_UP)

                with monkeypatch.context() as patched:
                    patched.setattr(rig.device, "execute_service", follow_up_first)
                    assert await rig.service.say("Dinner is ready.") == BUSY
            await rig.device.send_speech(SPOKEN)
            await rig.device.turns_ended(2)
            assert bytes(rig.device.received) == tone("It is noon.") + tone("Still noon.")
            assert tone("Dinner is ready.") not in rig.device.sent_audio

    asyncio.run(run())


@pytest.mark.parametrize(
    "transcript",
    ["Okay, thanks, that's all.", "Okay, thanks, that\u2019s all.", "OK, thanks.", "Nevermind."],
)
def test_words_of_ending_end_the_conversation_without_a_sound(transcript: str) -> None:
    # FUP-AC7, TURN-AC5, AC 5
    claude = FakeClaude(words("It is noon."))

    async def run() -> None:
        async with talking(claude) as rig:
            await turn(rig)
            await follow_up(rig, transcript)
            assert bytes(rig.device.received) == tone("It is noon.")
            assert len(rig.device.pauses) == 1

    asyncio.run(run())

    assert len(claude.requests) == 1


@pytest.mark.parametrize(
    ("transcript", "phrase"),
    [
        ("No.", FOLLOW_UP),
        ("Okay.", FOLLOW_UP),
        ("OK.", FOLLOW_UP),
        ("OK, okay.", FOLLOW_UP),
        ("Thanks, and tomorrow?", FOLLOW_UP),
        ("Thank you.", "Hey Jarvis"),
    ],
)
def test_every_other_transcript_is_asked(transcript: str, phrase: str) -> None:
    # FUP-AC7, TURN-AC5, AC 5
    claude = FakeClaude(words("It is noon."), words("Yes."))

    async def run() -> None:
        async with talking(claude) as rig:
            await turn(rig)
            await turn(rig, transcript, phrase=phrase)

    asyncio.run(run())

    assert claude.requests[-1]["messages"][-1]["content"] == transcript


SILENCES = ["SILENT", '"Silent."', "I stay SILENT now."]


@pytest.mark.parametrize("answer", SILENCES)
@pytest.mark.parametrize("phrase", [FOLLOW_UP, "Hey Jarvis"])
def test_the_word_of_silence_is_not_spoken_or_remembered_and_asks_for_nothing(
    answer: str, phrase: str
) -> None:
    # FUP-AC8, TURN-AC6, AC 6
    claude = FakeClaude(words("It is noon."), words(answer), words("Yes."))

    async def run() -> None:
        async with talking(claude) as rig:
            await turn(rig)
            await turn(rig, "Did you see that?", phrase=phrase)
            assert bytes(rig.device.received) == tone("It is noon.")
            assert len(rig.device.pauses) == 1
            await turn(rig, "Really?")

    asyncio.run(run())

    assert earlier(claude) == FIRST


def test_a_sentence_about_being_silent_is_spoken() -> None:
    # TURN-AC6: `silent` as an ordinary word is not the word of silence (FUP-B8)
    sentence = "Please be silent in the library."

    async def run() -> None:
        async with talking(FakeClaude(words(sentence))) as rig:
            await turn(rig)
            assert bytes(rig.device.received) == tone(sentence)

    asyncio.run(run())


def test_a_wake_word_turn_answered_with_silence_is_traced_and_journalled(
    phoenix: Phoenix,
) -> None:
    # FUP-AC8, TURN-AC6
    async def run() -> None:
        async with talking(FakeClaude(words("SILENT"))) as rig:
            await turn(rig)
            assert bytes(rig.device.received) == b""

    asyncio.run(run())

    assert len(phoenix.named("turn")) == 1
    assert len(journal()) == 1


def test_only_a_follow_up_turn_tells_the_model_that_no_wake_word_was_said() -> None:
    # FUP-AC9, TURN-AC41, AC 13
    claude = FakeClaude(words("One."), words("Two."), words("Three."))

    async def run() -> None:
        async with talking(claude) as rig:
            await turn(rig)
            await follow_up(rig)
            await rig.device.wake(FOLLOW_UP)
            rig.device.wake_word_in_follow_up()
            await rig.device.send_speech(SPOKEN)
            await rig.device.turns_ended(3)

    asyncio.run(run())

    plain = (
        agent.INSTRUCTIONS_PATH.read_text(encoding="utf-8") + f"{SPEECH_LINE}\n{INSTRUCTION_LINE}\n"
    )
    assert [request["system"] for request in claude.requests] == [
        plain,
        plain + agent.FOLLOW_UP_INSTRUCTIONS,
        plain,
    ]


ASKED_ON = "Is the quokka asleep?"


@pytest.mark.parametrize("kind", ["silent", "failed", "ended while the agent works"])
def test_a_follow_up_turn_not_meant_for_the_speaker_leaves_no_line_that_quotes_it(
    capsys: pytest.CaptureFixture[str], kind: str
) -> None:
    # FUP-AC13, CFG-AC8, AC 6
    configure_logging("DEBUG")
    forward_loguru()
    reply = refused("cannot read the quokka wombat") if kind == "failed" else words("SILENT wombat")
    claude = FakeClaude(words("It is noon."), reply)

    async def run() -> None:
        async with talking(claude) as rig:
            await turn(rig)
            capsys.readouterr()  # from here on: the lines of the follow-up turn alone
            if kind == "ended while the agent works":
                release = hold_call(claude, 2)
                rig.transcriber.text = ASKED_ON
                await rig.device.wake(FOLLOW_UP)
                await rig.device.send_speech(SPOKEN)
                await wait_until(lambda: len(claude.requests) == 2)
                await rig.device.stop_request()
                release.set()
            else:
                await follow_up(rig, ASKED_ON)

    asyncio.run(run())

    logged = capsys.readouterr().err
    assert "DEBUG" in logged
    assert "quokka" not in logged
    assert "wombat" not in logged
    # The Claude client's line that quotes nothing is dropped with the rest (CFG-B8).
    assert "Sending HTTP Request" not in logged


@pytest.mark.parametrize("level", ["DEBUG", "INFO"])
def test_a_follow_up_turn_meant_for_the_speaker_is_logged_at_debug(
    capsys: pytest.CaptureFixture[str], level: str
) -> None:
    # CFG-AC8; TURN-AC20 at INFO; at DEBUG a turn meant for the speaker is quoted (FUP-B13)
    configure_logging(level)
    forward_loguru()

    async def run() -> None:
        async with talking(FakeClaude(words("It is noon."), words("A wombat."))) as rig:
            await turn(rig)
            capsys.readouterr()
            await follow_up(rig, ASKED_ON)

    asyncio.run(run())

    logged = capsys.readouterr().err
    if level == "INFO":
        assert "quokka" not in logged
        assert "wombat" not in logged
    else:
        assert f"Transcript: {ASKED_ON}" in logged
        assert "Answer: A wombat." in logged
        assert [line for line in logged.splitlines() if "Request options" in line]
        assert "Sending HTTP Request" in logged


@pytest.mark.parametrize("reply", ["silent", "failed"])
def test_a_follow_up_turn_not_meant_for_the_speaker_is_not_traced_but_counted(
    phoenix: Phoenix, reply: str
) -> None:
    # FUP-AC14, TURN-AC21, JRN-AC18
    second = words("SILENT", (7, 3)) if reply == "silent" else refused("no")

    async def run() -> None:
        async with talking(FakeClaude(words("It is noon."), second)) as rig:
            await turn(rig)
            await follow_up(rig)

    asyncio.run(run())

    # The only trace is that of the answered turn of the wake word.
    [traced] = phoenix.named("turn")
    assert QUESTION in traced.to_json()
    assert [span.name for span in phoenix.spans if span.name in STAGES] == STAGES
    entries = journal()
    assert len(entries) == 2
    if reply == "silent":  # each entry is written on its own, so in either order
        used = [(u.input_tokens, u.output_tokens) for entry in entries for u in entry.usage]
        assert sorted(used) == [(7, 3), (10, 5)]


def test_a_follow_up_turn_that_ran_out_of_time_and_is_then_answered_is_traced(
    phoenix: Phoenix,
) -> None:
    # FUP-B14: a finished answer makes the turn one meant for the speaker, also when late
    claude = FakeClaude(words("It is noon."), words("Too late."))

    async def run() -> None:
        # A second more than the pause that ends the speech: time for the first answer.
        async with talking(claude, answer_seconds=2.0) as rig:
            await turn(rig)
            release = hold_call(claude, 2)
            await follow_up(rig, ASKED_ON)
            await wait_until(lambda: len(phoenix.named("turn")) == 1)
            release.set()

    asyncio.run(run())

    [_, late] = phoenix.named("turn")
    assert ASKED_ON in late.to_json()
    # The turn that ran out of time sent nothing to text-to-speech.
    names = [span.name for span in phoenix.spans if span.name in STAGES]
    assert names == STAGES + STAGES[:2]


class Breaks(FakeTranscriber):
    broken = False

    async def transcribe(self, pcm: bytes) -> str:
        if self.broken:
            raise RuntimeError(ASKED_ON)
        return await super().transcribe(pcm)


@pytest.mark.parametrize(
    ("failing", "stage", "cause"),
    [
        ("model call", "agent", "500"),
        ("speech-to-text", "speech-to-text", "RuntimeError"),
        ("deadline", "the deadline", "no answer audio in time"),
    ],
)
@pytest.mark.parametrize(
    ("phrase", "spoken"), [(FOLLOW_UP, b""), ("Hey Jarvis", SORRY)], ids=["follow-up", "wake word"]
)
def test_an_early_failure_is_silent_in_a_follow_up_turn_only(
    caplog: pytest.LogCaptureFixture,
    phrase: str,
    spoken: bytes,
    failing: str,
    stage: str,
    cause: str,
) -> None:
    # FUP-AC11, FUP-AC12, TURN-AC12, JRN-AC17, AC 7
    second = refused("quokka") if failing == "model call" else words("Too late.")
    claude = FakeClaude(words("It is noon."), second)
    transcriber = Breaks(QUESTION)

    async def run() -> None:
        seconds = 2.0 if failing == "deadline" else 20.0
        async with talking(claude, transcriber=transcriber, answer_seconds=seconds) as rig:
            await turn(rig)
            release = hold_call(claude, 2 if failing == "deadline" else 0)
            transcriber.broken = failing == "speech-to-text"
            await turn(rig, ASKED_ON, phrase=phrase)
            release.set()
            assert bytes(rig.device.received) == tone("It is noon.") + spoken
            assert len(rig.device.pauses) == 1

    asyncio.run(run())

    [line] = warnings(caplog)
    assert stage in line
    assert cause in line
    assert "quokka" not in line
    assert len(journal()) == 2
    [failed] = [entry for entry in journal() if entry.failed_stage]
    assert failed.failed_stage == stage
    assert failed.cause is not None
    assert cause in failed.cause
    assert "quokka" not in failed.cause


@pytest.mark.parametrize("after", ["a tool call", "an answer"])
def test_a_follow_up_turn_that_fails_later_is_apologised_for(after: str) -> None:
    # FUP-AC11, AC 7
    replies = (
        [asks(use("say_hello", {})), refused("no")]
        if after == "a tool call"
        else [words("A wombat.")]
    )

    async def run() -> None:
        async with talking(FakeClaude(words("It is noon."), *replies)) as rig:
            await turn(rig)
            if after == "an answer":
                rig.voice.fail_on = "wombat"
            await follow_up(rig)
            assert bytes(rig.device.received) == tone("It is noon.") + SORRY

    asyncio.run(run())


@pytest.mark.parametrize("tool", [False, True], ids=["no tool", "a tool call"])
def test_a_follow_up_answer_that_could_not_finish_is_spoken_only_after_a_tool_call(
    caplog: pytest.LogCaptureFixture, tool: bool
) -> None:
    # FUP-AC2, FUP-AC16: `listen` is not called for it in either case
    replies = [asks(use("say_hello", {})), words("")] if tool else [words("")]

    async def run() -> None:
        async with talking(FakeClaude(words("It is noon."), *replies)) as rig:
            await turn(rig)
            await follow_up(rig)
            expected = tone("It is noon.") + (tone(agent.COULD_NOT_FINISH) if tool else b"")
            assert bytes(rig.device.received) == expected
            assert len(rig.device.pauses) == 1

    asyncio.run(run())

    told = [line for line in warnings(caplog) if "no finished answer" in line]
    assert len(told) == (0 if tool else 1)


@pytest.mark.parametrize("queued", [False, True], ids=["heard", "still queued"])
def test_the_wake_word_takes_over_a_follow_up_turn_and_records_from_the_report(
    monkeypatch: pytest.MonkeyPatch, queued: bool
) -> None:
    # FUP-AC10, AC 8: after the report the wait is a wake word's 5 seconds, not the window
    monkeypatch.setenv("SPEAKER_FOLLOW_UP_SECONDS", "3")
    claude = FakeClaude(words("It is noon."), words("You are welcome."))

    async def run() -> None:
        async with talking(claude) as rig:
            await turn(rig)
            rig.transcriber.text = "Thanks."
            await rig.device.wake(FOLLOW_UP)
            # 2 of the window's 3 seconds pass, and then words before the wake word.
            await rig.device.send_speech(silence(2.0))
            if queued:
                await rig.service.handle_audio(louder(0.5), None)
            else:
                await rig.device.send_speech(louder(0.5))
            rig.device.wake_word_in_follow_up()
            await rig.device.send_speech(silence(4.0) + SPOKEN)
            await rig.device.turns_ended(2)
            assert peak(rig.transcriber.heard[-1]) == peak(SPOKEN)
            assert bytes(rig.device.received) == tone("It is noon.") + tone("You are welcome.")

    asyncio.run(run())

    assert claude.requests[-1]["messages"][-1]["content"] == "Thanks."


def test_a_report_before_the_recording_began_takes_over_too(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # FUP-AC10
    monkeypatch.setenv("SPEAKER_FOLLOW_UP_SECONDS", "1")
    claude = FakeClaude(words("It is noon."), words("Yes."))

    async def run() -> None:
        async with talking(claude) as rig:
            await turn(rig)
            await rig.device.wake(FOLLOW_UP)
            rig.device.wake_word_in_follow_up()
            await rig.device.send_speech(silence(3.0) + SPOKEN)
            await rig.device.turns_ended(2)

    asyncio.run(run())

    assert len(claude.requests) == 2


def test_a_taken_over_turn_that_fails_is_apologised_for() -> None:
    # FUP-AC10
    async def run() -> None:
        async with talking(FakeClaude(words("It is noon."), refused("no"))) as rig:
            await turn(rig)
            await rig.device.wake(FOLLOW_UP)
            rig.device.wake_word_in_follow_up()
            await rig.device.send_speech(SPOKEN)
            await rig.device.turns_ended(2)
            assert bytes(rig.device.received) == tone("It is noon.") + SORRY

    asyncio.run(run())


def test_a_report_after_the_recording_ended_changes_nothing() -> None:
    # FUP-B10: only a turn that records is taken over
    claude = FakeClaude(words("It is noon."), words("Still noon."))

    async def run() -> None:
        async with talking(claude) as rig:
            await turn(rig)
            release = hold_call(claude, 2)
            await rig.device.wake(FOLLOW_UP)
            await rig.device.send_speech(SPOKEN)
            await wait_until(lambda: len(claude.requests) == 2)
            rig.device.wake_word_in_follow_up()
            release.set()
            await rig.device.turns_ended(2)
            assert bytes(rig.device.received) == tone("It is noon.") + tone("Still noon.")

    asyncio.run(run())

    assert claude.requests[1]["system"].endswith(agent.FOLLOW_UP_INSTRUCTIONS)


@pytest.mark.parametrize("level", ["DEBUG", "INFO"])
def test_the_level_of_a_follow_up_recording_is_logged_at_debug(
    capsys: pytest.CaptureFixture[str], level: str
) -> None:
    # FUP-AC15
    configure_logging(level)
    forward_loguru()
    line = re.compile(r"level of the follow-up recording: \d+")

    async def run() -> None:
        async with talking(FakeClaude(words("It is noon."), words("Yes."))) as rig:
            await turn(rig)
            assert not line.search(capsys.readouterr().err)
            await follow_up(rig)

    asyncio.run(run())

    assert bool(line.search(capsys.readouterr().err)) == (level == "DEBUG")
