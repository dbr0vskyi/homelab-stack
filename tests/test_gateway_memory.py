"""What the speaker remembers of its turns, as voice-turn.spec.md states it."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from pathlib import Path

import pytest

from tests.fake_device import (
    SPOKEN,
    Gateway,
    LabelledVoice,
    gateway,
    serve,
    tone,
    wait_until,
)
from tests.fake_speech import silence
from tests.test_agent import API_KEY, FakeClaude, SteppingClock, words
from tests.test_tracing import refused

FIRST = ["What time is it?", "It is noon."]
SENTENCES = "The first sentence. The second sentence."


@pytest.fixture(autouse=True)
def settings(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)


async def turn(rig: Gateway, question: str, *, conversation_id: str = "") -> None:
    """Ask a question and wait until its turn has ended."""
    ended = rig.device.events.count("RUN_END")
    rig.transcriber.text = question
    await rig.device.wake(conversation_id=conversation_id)
    await rig.device.send_speech(SPOKEN)
    await rig.device.turns_ended(ended + 1)


def earlier(claude: FakeClaude) -> list[str]:
    """What the last model call carried before its own question."""
    return [message["content"] for message in claude.requests[-1]["messages"][:-1]]


async def answer_started(rig: Gateway, question: str) -> None:
    """Ask a question and wait until the first audio of its answer was sent."""
    sent = len(rig.device.sent_audio)
    rig.transcriber.text = question
    await rig.ask()
    await wait_until(lambda: len(rig.device.sent_audio) > sent)


def test_a_question_comes_with_the_turns_of_the_last_5_minutes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # TURN-AC30, AC 2
    # No reading of the conversation, which would take a scripted reply after 5 minutes.
    monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")

    async def run() -> None:
        clock = SteppingClock()
        claude = FakeClaude(words("It is noon."), words("Still noon."), words("One."))
        async with gateway(claude, clock=clock.monotonic) as rig:
            await turn(rig, "What time is it?")
            assert earlier(claude) == []

            clock.advance(300)
            rig.device.drop()
            await asyncio.sleep(0.05)
            await serve(rig.device, rig.service)
            # Asked within the 5 minutes, although they are over when it has been spoken.
            rig.transcriber.text = "And now?"
            await rig.device.wake(conversation_id="another")
            clock.advance(10)
            await rig.device.send_speech(SPOKEN)
            await rig.device.turns_ended(2)
            assert earlier(claude) == FIRST

            clock.advance(301)
            await turn(rig, "And now?")
            assert earlier(claude) == []

    asyncio.run(run())


def test_only_the_last_four_exchanges_are_given_the_oldest_first() -> None:
    # TURN-AC31, AC 3
    async def run() -> None:
        claude = FakeClaude(*[words(f"Answer {number}.") for number in range(1, 7)])
        async with gateway(claude) as rig:
            for number in range(1, 7):
                await turn(rig, f"Question {number}?")

        expected = [(f"Question {number}?", f"Answer {number}.") for number in range(2, 6)]
        assert earlier(claude) == [text for exchange in expected for text in exchange]

    asyncio.run(run())


def test_a_spoken_answer_is_remembered_unless_the_agent_could_not_finish() -> None:
    # TURN-AC32, AC 4
    async def run() -> None:
        # A reply with no words: the answer says that the agent could not finish.
        claude = FakeClaude(words("It is noon."), words(""), words("Yes."))
        async with gateway(claude) as rig:
            await turn(rig, "What time is it?")
            await turn(rig, "Why?")
            assert earlier(claude) == FIRST

            await turn(rig, "Really?")
            assert earlier(claude) == FIRST

    asyncio.run(run())


async def wake_word(rig: Gateway, way: str) -> None:
    """A wake word during a turn: reported first, or only the turn that starts on it."""
    if way == "reported":
        rig.device.barge_in()
    rig.voice.seconds = 0.1
    rig.transcriber.text = "And then?"
    await rig.device.wake()


async def finish(rig: Gateway, ended: int) -> None:
    """Speak the question of the turn that a wake word started."""
    await rig.device.send_speech(SPOKEN)
    await rig.device.turns_ended(ended + 1)


WAYS = pytest.mark.parametrize("way", ["reported", "starts a turn"])


@WAYS
def test_an_answer_that_a_wake_word_cuts_short_is_remembered_whole(way: str) -> None:
    # TURN-AC33, AC 5
    async def run() -> None:
        clock = SteppingClock()
        voice = LabelledVoice()
        # The third reply has no words, so the turn that gets it is not remembered.
        claude = FakeClaude(words("It is noon."), words(SENTENCES), words(""), words("Short."))
        async with gateway(claude, voice=voice, clock=clock.monotonic) as rig:
            await turn(rig, "What time is it?")
            clock.advance(240)
            voice.seconds = 3.0
            await answer_started(rig, "What is new?")
            assert len(rig.device.sent_audio) < 2 * len(tone("", 3.0))

            await wake_word(rig, way)
            await finish(rig, rig.device.events.count("RUN_END"))
            assert earlier(claude) == [*FIRST, "What is new?", SENTENCES]

            # The cut-short exchange restarted the 5 minutes: the first is now 8 minutes old.
            clock.advance(240)
            await turn(rig, "And now?")

        assert earlier(claude) == [*FIRST, "What is new?", SENTENCES]

    asyncio.run(run())


@WAYS
def test_a_turn_cut_short_before_any_audio_is_not_remembered(way: str) -> None:
    # TURN-AC33, AC 5
    class Stalling(LabelledVoice):
        stall = False
        waiting = False

        async def speak(self, text: str) -> AsyncIterator[bytes]:
            if self.stall:
                self.stall, self.waiting = False, True
                await asyncio.sleep(30)
            async for audio in super().speak(text):
                yield audio

    async def run() -> None:
        voice = Stalling()
        claude = FakeClaude(words(SENTENCES), words("Short."))
        async with gateway(claude, voice=voice) as rig:
            voice.stall = True
            await rig.ask()
            await wait_until(lambda: voice.waiting)
            assert rig.device.sent_audio == b""

            await wake_word(rig, way)
            await finish(rig, rig.device.events.count("RUN_END"))

        assert earlier(claude) == []

    asyncio.run(run())


@WAYS
def test_a_wake_word_after_all_audio_was_sent_adds_the_exchange_once(
    way: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    # TURN-AC33, AC 5
    async def run() -> None:
        claude = FakeClaude(words("It is noon."), words("Short."))
        async with gateway(claude) as rig:
            send = rig.device.send_voice_assistant_audio
            woken: list[asyncio.Task[None]] = []
            ended_before: list[int] = []

            def wake() -> None:
                ended_before.append(rig.device.events.count("RUN_END"))
                woken.append(asyncio.create_task(wake_word(rig, way)))

            def send_then_wake(data: bytes) -> None:
                send(data)
                if not ended_before and len(rig.device.sent_audio) == len(tone("It is noon.")):
                    asyncio.get_running_loop().call_soon(wake)

            monkeypatch.setattr(rig.device, "send_voice_assistant_audio", send_then_wake)
            rig.transcriber.text = "What time is it?"
            await rig.ask()
            await wait_until(lambda: woken)
            assert ended_before == [0]  # the turn had not ended yet
            await woken[0]
            await rig.device.send_speech(SPOKEN)
            await wait_until(lambda: len(claude.requests) == 2)

        assert earlier(claude) == FIRST

    asyncio.run(run())


async def not_remembered(rig: Gateway, kind: str) -> None:
    """A turn of the given kind, none of which is to be remembered."""
    rig.transcriber.text = "Something else?"
    ended = rig.device.events.count("RUN_END")
    if kind == "failed model call":
        rig.claude.replies.append(refused("no"))
        await turn(rig, "Something else?")
    elif kind == "no speech":
        await rig.ask(silence(6.0))
        await rig.device.turns_ended(ended + 1)
    elif kind == "no words":
        await turn(rig, "")
    elif kind == "speech failure":
        rig.claude.replies.append(words(SENTENCES))
        rig.voice.fail_on = "second"
        await turn(rig, "Something else?")
        rig.voice.fail_on = None
    elif kind == "say":
        _, services = await rig.device.list_entities_services()
        [speak] = [service for service in services if service.name == "speak"]
        rig.service.connected(speak)
        assert await rig.service.say("Dinner is ready.") is None
    else:
        rig.claude.replies.append(words(SENTENCES))
        rig.voice.seconds = 3.0
        await answer_started(rig, "Something else?")
        if kind == "lost connection":
            rig.device.drop()
            await asyncio.sleep(0.05)
            await serve(rig.device, rig.service)
        elif kind == "stop request":
            await rig.device.stop_request()
        else:  # a `say` turn takes the place of the turn under way
            await rig.device.wake("say")
            await rig.device.turns_ended(ended + 1)
        rig.voice.seconds = 0.1


@pytest.mark.parametrize(
    "kind",
    [
        "failed model call",
        "no speech",
        "no words",
        "speech failure",
        "lost connection",
        "stop request",
        "say",
        "say in place of the turn",
    ],
)
@pytest.mark.parametrize(
    ("later", "expected"), [(0, FIRST), (101, [])], ids=["within", "after 5 minutes"]
)
def test_no_other_turn_is_remembered(kind: str, later: int, expected: list[str]) -> None:
    # TURN-AC34, AC 4, AC 5
    async def run() -> None:
        clock = SteppingClock()
        claude = FakeClaude(words("It is noon."))
        async with gateway(claude, clock=clock.monotonic) as rig:
            await turn(rig, "What time is it?")
            clock.advance(200)
            await not_remembered(rig, kind)

            # 301 seconds after the remembered turn when `later` is 101.
            clock.advance(later)
            claude.replies.append(words("Yes."))
            await turn(rig, "Really?")

        assert earlier(claude) == expected

    asyncio.run(run())
