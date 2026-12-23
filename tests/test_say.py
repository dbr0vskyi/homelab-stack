"""`homespeaker say`, with and without a running gateway (voice-gateway.spec.md)."""

from __future__ import annotations

import asyncio
import threading
from pathlib import Path

import pytest

from homespeaker import agent, cli
from homespeaker.gateway import say
from tests.fake_device import SPOKEN, tone, wait_until
from tests.test_agent import FakeClaude
from tests.test_gateway_command import (
    CountingDevice,
    Fakes,
    Voice,
    fakes,
    gateway_env,
    running_gateway,
)

__all__ = ["fakes", "gateway_env"]  # fixtures

TEXT = "Dinner is ready"


class Alone:
    """The device and the voice that `say` gets when no gateway runs."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.device = CountingDevice()
        self.voice = Voice()
        monkeypatch.setattr(say, "make_device", lambda settings: self.device)
        monkeypatch.setattr(say, "load_voice", lambda settings: self.voice)


@pytest.fixture
def alone(gateway_env: Path, monkeypatch: pytest.MonkeyPatch) -> Alone:
    return Alone(monkeypatch)


async def run_say(text: str = TEXT) -> int:
    return await asyncio.to_thread(cli.main, ["say", text])


def test_say_goes_through_a_running_gateway(fakes: Fakes, alone: Alone) -> None:
    # GATE-AC10, GATE-AC11, AC 10
    async def run() -> None:
        async with running_gateway(fakes):
            assert await run_say() == cli.EXIT_OK
            await fakes.device.turns_ended()

    asyncio.run(run())

    assert fakes.device.sent_audio.endswith(tone(TEXT))
    assert fakes.device.events == [
        "RUN_START",
        "STT_VAD_END",
        "TTS_START",
        "TTS_STREAM_START",
        "TTS_END",
        "TTS_STREAM_END",
        "RUN_END",
    ]
    assert fakes.device.connections == 1
    assert alone.device.connections == 0
    assert fakes.transcriber.heard == []
    assert fakes.claude.requests == []


def test_say_connects_by_itself_without_a_gateway(
    alone: Alone, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # GATE-AC10, AC 10
    claude = FakeClaude()
    monkeypatch.setattr(agent, "make_client", lambda settings: claude.client)

    assert cli.main(["say", TEXT]) == cli.EXIT_OK

    assert claude.requests == []
    assert alone.device.sent_audio == tone(TEXT)
    assert alone.device.events[-1] == "RUN_END"
    assert alone.device.connections == 1
    assert not alone.device.connected
    assert capsys.readouterr() == ("", "")


def test_say_during_a_turn_is_refused_and_the_answer_plays_on(
    fakes: Fakes, capsys: pytest.CaptureFixture[str]
) -> None:
    # GATE-AC12
    fakes.voice.seconds = 1.0

    async def run() -> None:
        async with running_gateway(fakes):
            await fakes.device.wake()
            await fakes.device.send_speech(SPOKEN)
            await wait_until(lambda: fakes.device.received)
            assert await run_say() == cli.EXIT_MODEL_FAILED
            await fakes.device.turns_ended()

    asyncio.run(run())

    assert TEXT not in fakes.voice.spoken
    assert fakes.device.sent_audio == tone("It is noon.", 1.0)
    err = capsys.readouterr().err
    assert "busy" in err
    assert err.count("\n") == 1


def test_a_say_turn_nobody_asked_for_ends_unanswered(fakes: Fakes) -> None:
    # GATE-AC13
    async def run() -> None:
        async with running_gateway(fakes):
            await fakes.device.wake("say")
            await fakes.device.send_speech(SPOKEN)
            await fakes.device.turns_ended()

    asyncio.run(run())

    assert fakes.device.events == ["RUN_START", "STT_VAD_END", "RUN_END"]
    assert fakes.device.sent_audio == b""
    assert fakes.transcriber.heard == []
    assert fakes.claude.requests == []


@pytest.mark.parametrize("arguments", [[""], ["  \n "]], ids=["empty", "blank"])
def test_blank_text_is_refused(
    alone: Alone, capsys: pytest.CaptureFixture[str], arguments: list[str]
) -> None:
    assert cli.main(["say", *arguments]) == cli.EXIT_BAD_SETTINGS

    assert capsys.readouterr().err.count("\n") == 1
    assert alone.device.connections == 0


def test_without_a_gateway_the_missing_device_settings_are_named(
    alone: Alone, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("SPEAKER_HOST")
    monkeypatch.delenv("SPEAKER_API_KEY")

    assert cli.main(["say", TEXT]) == cli.EXIT_BAD_SETTINGS

    err = capsys.readouterr().err
    assert err == "Missing setting: SPEAKER_HOST\nMissing setting: SPEAKER_API_KEY\n"
    assert alone.device.connections == 0


@pytest.mark.parametrize("why", ["unreachable", "rejected key", "no speak action", "busy"])
def test_say_alone_fails_with_one_line(
    alone: Alone,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    why: str,
) -> None:
    # GATE-AC25
    monkeypatch.setattr(say, "START_SECONDS", 0.2)
    if why == "unreachable":
        alone.device.on = False
    elif why == "rejected key":
        alone.device.noise_psk = "another key"
    elif why == "no speak action":
        alone.device.has_speak = False
    else:
        alone.device.busy = True  # its action then does nothing

    assert cli.main(["say", TEXT]) == cli.EXIT_MODEL_FAILED

    out, err = capsys.readouterr()
    assert out == ""
    assert err.count("\n") == 1
    assert alone.device.sent_audio == b""
    assert not alone.device.connected


def test_say_alone_fails_when_the_connection_drops_during_the_text(
    alone: Alone, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    send = alone.device.send_voice_assistant_audio

    def send_then_drop(data: bytes) -> None:
        send(data)
        alone.device.drop()

    monkeypatch.setattr(alone.device, "send_voice_assistant_audio", send_then_drop)

    assert cli.main(["say", TEXT]) == cli.EXIT_MODEL_FAILED

    assert 0 < len(alone.device.sent_audio) < len(tone(TEXT))
    out, err = capsys.readouterr()
    assert out == ""
    assert err.count("\n") == 1


def test_a_wake_word_that_comes_first_is_not_answered_by_say(
    alone: Alone, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    async def woken(service: object, data: object) -> None:
        await alone.device.wake()

    monkeypatch.setattr(alone.device, "execute_service", woken)

    assert cli.main(["say", TEXT]) == cli.EXIT_MODEL_FAILED

    assert capsys.readouterr().err.count("\n") == 1
    assert alone.device.events == ["RUN_START", "STT_VAD_END", "RUN_END"]
    assert alone.voice.spoken == []


@pytest.mark.parametrize("why", ["loading models", "no turn", "no speak action"])
def test_say_through_a_gateway_fails_with_one_line(
    fakes: Fakes,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    why: str,
) -> None:
    # GATE-AC25
    monkeypatch.setattr(say, "START_SECONDS", 0.2)
    loaded = threading.Event()
    if why == "loading models":
        fakes.load_gate = lambda: loaded.wait(10)
    elif why == "no speak action":
        fakes.device.has_speak = False

    async def run() -> None:
        async with running_gateway(fakes, connected=why != "loading models"):
            fakes.device.busy = why == "no turn"
            capsys.readouterr()  # what the gateway logged while it connected
            try:
                assert await run_say() == cli.EXIT_MODEL_FAILED
            finally:
                loaded.set()
            assert capsys.readouterr().err.count("\n") == 1

    asyncio.run(run())

    assert TEXT not in fakes.voice.spoken
    assert fakes.device.sent_audio == b""
