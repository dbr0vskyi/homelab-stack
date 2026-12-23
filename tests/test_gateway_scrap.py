"""A scrap of sound after an interruption (question-recording.spec.md).

Speech comes in whole pieces of 0.032 s: 0.256 s of it is a scrap, 0.288 s is not.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from homespeaker.journal import Entry, Journal
from homespeaker.logs import configure_logging, forward_loguru
from homespeaker.settings import Settings
from homespeaker.unanswered.store import CaseStore
from tests.fake_device import SPOKEN, Gateway, LabelledVoice, gateway, serve, wait_until
from tests.fake_speech import louder, peak, silence, speech
from tests.test_agent import API_KEY, FakeClaude, words
from tests.test_gateway_follow_up import FOLLOW_UP, offer_listen

SCRAP = speech(0.256)
SHORT = speech(0.288)
END = silence(1.2)  # the end pause
NOTHING = silence(6.0)  # longer than the wait for speech


@pytest.fixture(autouse=True)
def settings(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)


def claude() -> FakeClaude:
    return FakeClaude(*(words("It is noon.") for _ in range(4)))


async def turn(rig: Gateway, pcm: bytes, phrase: str = "Hey Jarvis") -> None:
    """A whole turn: start it, send the audio and wait until it has ended."""
    ended = rig.device.events.count("RUN_END")
    await rig.device.wake(phrase)
    await rig.device.send_speech(pcm)
    await rig.device.turns_ended(ended + 1)


def journal() -> list[Entry]:
    today = datetime.now(UTC).date()
    return Journal(Settings()).read(today - timedelta(days=1), today + timedelta(days=1))


async def interrupt(rig: Gateway, voice: LabelledVoice, interrupted: str) -> int:
    """Report an interruption; the number of questions the interrupted turn asked."""
    before = 0
    if interrupted == "an answer":
        await rig.ask()
        await wait_until(lambda: rig.device.received)
        rig.device.barge_in()
        await wait_until(lambda: len(journal()) == 1)
        before = 1
    else:
        rig.device.barge_in()
    voice.seconds = 0.1
    return before


# QREC-AC2, AC 5
@pytest.mark.parametrize("interrupted", ["an answer", "no turn"])
def test_a_scrap_after_an_interruption_is_no_question(interrupted: str) -> None:
    async def run() -> None:
        voice = LabelledVoice(seconds=3.0)
        async with gateway(claude(), voice=voice) as rig:
            before = await interrupt(rig, voice, interrupted)

            await turn(rig, SCRAP + NOTHING)

            assert len(rig.transcriber.heard) == before
            assert len(rig.claude.requests) == before

            rig.transcriber.text = "And the one after that?"
            await turn(rig, SPOKEN)
            await wait_until(lambda: len(journal()) == before + 1)

            # The interrupted question, if any, and this one: nothing of the scrap.
            assert len(rig.transcriber.heard) == before + 1
            earlier = rig.claude.requests[-1]["messages"][:-1]
            assert len(earlier) <= 2 * before
            assert CaseStore(Settings()).kept() == []

    asyncio.run(run())


# QREC-AC2, AC 5, AC 6
@pytest.mark.parametrize("interrupted", ["an answer", "no turn"])
def test_speech_that_is_over_after_the_limit_is_answered(interrupted: str) -> None:
    async def run() -> None:
        voice = LabelledVoice(seconds=3.0)
        async with gateway(claude(), voice=voice) as rig:
            before = await interrupt(rig, voice, interrupted)

            await turn(rig, SHORT + END)

            assert len(rig.transcriber.heard) == before + 1
            assert len(rig.claude.requests) == before + 1

    asyncio.run(run())


# QREC-AC5, AC 5
def test_a_question_after_a_scrap_is_recorded_from_its_first_word() -> None:
    async def run() -> None:
        async with gateway(claude()) as rig:
            rig.device.barge_in()
            scrap = louder(0.256)

            await turn(rig, scrap + silence(4 - 0.256) + speech(0.5) + END)

            [heard] = rig.transcriber.heard
            assert peak(heard) == peak(speech(0.5))  # nothing of the louder scrap
            lead = next(i for i in range(0, len(heard), 2) if heard[i : i + 2] != bytes(2))
            assert lead <= len(silence(1.0))
            assert heard[lead:].startswith(speech(0.5))
            assert len(rig.claude.requests) == 1

    asyncio.run(run())


# QREC-AC5, AC 5
def test_with_only_a_scrap_the_turn_ends_when_the_wait_for_speech_does() -> None:
    async def run() -> None:
        async with gateway(claude()) as rig:
            rig.device.barge_in()
            ended = rig.device.events.count("RUN_END")
            await rig.device.wake()
            await rig.device.send_speech(louder(0.256) + silence(4.6))
            await asyncio.sleep(0.05)
            assert rig.device.listening

            await rig.device.send_speech(silence(0.3))
            await rig.device.turns_ended(ended + 1)

            assert rig.transcriber.heard == []
            assert rig.claude.requests == []

    asyncio.run(run())


# QREC-AC3, AC 6
@pytest.mark.parametrize(
    "kind", ["no report", "second turn", "follow-up", "used by follow-up", "used by say"]
)
def test_short_speech_in_a_turn_that_follows_no_interruption_is_transcribed(kind: str) -> None:
    async def run() -> None:
        async with gateway(claude()) as rig:
            await offer_listen(rig)
            phrase = "Hey Jarvis"
            if kind == "second turn":
                rig.device.barge_in()
                await turn(rig, SPOKEN)
            elif kind == "follow-up":
                await turn(rig, SPOKEN)  # asks the device to listen again
                rig.device.barge_in()
                phrase = FOLLOW_UP
            elif kind == "used by follow-up":
                await turn(rig, SPOKEN)
                rig.device.barge_in()
                await turn(rig, SPOKEN, FOLLOW_UP)
            elif kind == "used by say":
                rig.device.barge_in()
                assert await rig.service.say("Dinner is ready.") is None
            before = len(rig.transcriber.heard)

            await turn(rig, SCRAP + END, phrase)

            assert len(rig.transcriber.heard) == before + 1

    asyncio.run(run())


# QREC-AC3, AC 6
def test_a_wake_word_that_takes_over_a_follow_up_turn_is_no_interruption() -> None:
    async def run() -> None:
        async with gateway(claude()) as rig:
            await offer_listen(rig)
            await turn(rig, SPOKEN)
            ended = rig.device.events.count("RUN_END")
            await rig.device.wake(FOLLOW_UP)
            rig.device.wake_word_in_follow_up()
            await rig.device.send_speech(SCRAP + END)
            await rig.device.turns_ended(ended + 1)
            assert len(rig.transcriber.heard) == 2

            await turn(rig, SCRAP + END)

            assert len(rig.transcriber.heard) == 3

    asyncio.run(run())


# QREC-AC2, AC 5
def test_a_lost_connection_leaves_the_interruption_to_the_next_turn() -> None:
    async def run() -> None:
        async with gateway(claude()) as rig:
            rig.device.barge_in()
            rig.device.drop()
            await asyncio.sleep(0)  # the gateway is told of the loss
            await serve(rig.device, rig.service)

            await turn(rig, SCRAP + NOTHING)

            assert rig.transcriber.heard == []
            assert rig.claude.requests == []

    asyncio.run(run())


# QREC-AC4, AC 6
def test_a_question_soon_after_a_short_sound_is_one_recording_with_it() -> None:
    async def run() -> None:
        async with gateway(claude()) as rig:
            rig.device.barge_in()
            question = speech(0.192) + silence(0.3) + speech(0.5)

            await turn(rig, question + END)

            [heard] = rig.transcriber.heard
            assert heard.startswith(question)

    asyncio.run(run())


# QREC-AC6, AC 7
@pytest.mark.parametrize("level", ["DEBUG", "INFO"])
@pytest.mark.parametrize("dropped", ["after the end pause", "when the audio ends"])
def test_a_dropped_scrap_is_logged_at_debug(
    capsys: pytest.CaptureFixture[str], level: str, dropped: str
) -> None:
    configure_logging(level)
    forward_loguru()

    async def run() -> None:
        async with gateway(claude()) as rig:
            rig.transcriber.text = "wombat"
            rig.device.barge_in()
            if dropped == "after the end pause":
                await turn(rig, SCRAP + NOTHING)
            else:
                await rig.device.wake()
                await rig.device.send_speech(SCRAP)
                await rig.service.handle_stop(False)
                await rig.device.turns_ended()
            assert rig.transcriber.heard == []

    asyncio.run(run())

    logged = capsys.readouterr().err
    if level == "INFO":
        assert "0.26" not in logged
        assert "20000" not in logged
    else:
        lines = [line for line in logged.splitlines() if "homespeaker.voice.detector" in line]
        [line] = [line for line in lines if "0.26" in line]
        assert "20000" in line
        assert "wombat" not in line
