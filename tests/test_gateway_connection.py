"""The gateway's connection to the device, as voice-gateway.spec.md states it.

The waits between tries are not slept: a fake `sleep` notes them and lets the
test change the device before the next try.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Callable, Coroutine
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import pytest

from homespeaker.gateway import connection
from homespeaker.gateway import device as device_module
from homespeaker.gateway.service import GatewayService
from homespeaker.settings import Settings
from tests.fake_device import KEY, QUESTION, SPOKEN, FakeDevice, LabelledVoice, wait_until
from tests.fake_speech import FakeDetector, FakeTranscriber
from tests.test_agent import API_KEY, FakeClaude, words


@pytest.fixture(autouse=True)
def settings(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)


class Device(FakeDevice):
    """A fake device that counts its connections, or hangs when asked to connect."""

    connections = 0
    hangs = 0

    async def connect(
        self,
        on_stop: Callable[[bool], Coroutine[Any, Any, None]] | None = None,
        login: bool = False,
        log_errors: bool = True,
    ) -> None:
        if self.hangs:
            self.hangs -= 1
            await asyncio.Event().wait()
        await super().connect(on_stop, login, log_errors)
        self.connections += 1


class Waits:
    """Stands for `asyncio.sleep`: notes each wait and runs what the test set for it."""

    def __init__(self) -> None:
        self.seconds: list[float] = []
        self.at: dict[int, Callable[[], object]] = {}  # by the number of the wait
        self.limit = 1000

    async def __call__(self, seconds: float) -> None:
        self.seconds.append(seconds)
        if action := self.at.get(len(self.seconds)):
            action()
        # Real time passes only a little, and not without end.
        await asyncio.sleep(0.001 if len(self.seconds) < self.limit else 3600)


def make_service(device: FakeDevice, voice: LabelledVoice | None = None) -> GatewayService:
    return GatewayService(
        device,
        Settings(),
        transcriber=FakeTranscriber(QUESTION),
        synthesizer=voice or LabelledVoice(),
        detector=FakeDetector(),
        client=FakeClaude(words("It is noon.")).client,
    )


@asynccontextmanager
async def keeping(
    device: FakeDevice,
    waits: Waits,
    *,
    service: GatewayService | None = None,
    try_seconds: float = connection.TRY_SECONDS,
) -> AsyncIterator[GatewayService]:
    service = service or make_service(device)
    await service.start()
    task = asyncio.create_task(
        connection.keep_connected(device, service, sleep=waits, try_seconds=try_seconds)
    )
    try:
        yield service
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        await service.close()


def lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    """Every warning and error, whoever wrote it: the client library's count too."""
    return [r.getMessage() for r in caplog.records if r.levelno >= logging.WARNING]


def test_it_connects_once_with_the_key_and_takes_the_turns(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # GATE-AC2: the device is made from the settings, with the library's client
    # replaced by one that accepts only the key.
    monkeypatch.setenv("SPEAKER_HOST", "speaker.invalid")
    monkeypatch.setenv("SPEAKER_API_KEY", KEY)
    made: list[tuple[str, Device]] = []

    def client(host: str, port: int, password: str | None, *, noise_psk: str) -> Device:
        made.append((f"{host}:{port}", Device(noise_psk=noise_psk)))
        return made[-1][1]

    monkeypatch.setattr(device_module, "APIClient", client)

    async def run() -> None:
        device_module.make_device(Settings())
        [(address, device)], waits = made, Waits()
        assert address == "speaker.invalid:6053"
        async with keeping(device, waits):
            await wait_until(lambda: device.connected)
            await device.wake()
            await device.send_speech(SPOKEN)
            await device.turns_ended()
        assert device.connections == 1
        assert waits.seconds == []
        assert not device.connected

    asyncio.run(run())


def test_tries_slow_down_to_one_in_30_seconds_and_leave_one_line(
    caplog: pytest.LogCaptureFixture,
) -> None:
    # GATE-AC4, GATE-AC5, AC 8: a device that is off at start and comes back.
    async def run() -> None:
        device, waits = Device(), Waits()
        device.on = False
        waits.at[10] = lambda: setattr(device, "on", True)
        async with keeping(device, waits):
            await wait_until(lambda: device.connected)
        assert waits.seconds == [1, 2, 4, 8, 16, 20, 20, 20, 20, 20]
        assert max(waits.seconds) + connection.TRY_SECONDS <= 30

    asyncio.run(run())

    assert len(lines(caplog)) == 1


def test_each_loss_is_logged_once_and_a_return_once(caplog: pytest.LogCaptureFixture) -> None:
    # GATE-AC4, GATE-AC5, AC 8
    caplog.set_level(logging.INFO)

    async def run() -> None:
        device, waits = Device(), Waits()
        waits.at[3] = waits.at[6] = lambda: setattr(device, "on", True)
        async with keeping(device, waits):
            await wait_until(lambda: device.connections == 1)
            device.switch_off()
            await wait_until(lambda: device.connections == 2)
            device.switch_off()
            await wait_until(lambda: device.connections == 3)
        # Each loss starts the waits over.
        assert waits.seconds == [1, 2, 4, 1, 2, 4]

    asyncio.run(run())

    assert len(lines(caplog)) == 2
    restored = [r for r in caplog.records if r.name == connection.__name__]
    assert [r.levelname for r in restored].count("INFO") == 3


def test_a_try_that_hangs_is_given_up(caplog: pytest.LogCaptureFixture) -> None:
    # GATE-AC4
    async def run() -> None:
        device, waits = Device(), Waits()
        device.hangs = 1
        async with keeping(device, waits, try_seconds=0.05):
            await wait_until(lambda: device.connected)
        assert waits.seconds == [1]

    asyncio.run(run())

    assert len(lines(caplog)) == 1


@pytest.mark.parametrize("key", ["YW5vdGhlciBrZXk=", "not a key"], ids=["wrong", "malformed"])
def test_a_rejected_key_is_one_line_and_tried_every_30_seconds(
    caplog: pytest.LogCaptureFixture, key: str
) -> None:
    # GATE-AC6, GATE-AC7
    async def run() -> None:
        device, waits = Device(noise_psk=key), Waits()
        waits.limit = 5
        async with keeping(device, waits):
            await wait_until(lambda: len(waits.seconds) >= 5)
        assert waits.seconds == [30] * 5

    asyncio.run(run())

    [line] = lines(caplog)
    assert "key" in line
    assert "rejected" in line
    assert key not in caplog.text
    assert KEY not in caplog.text


def test_a_key_rejected_after_a_loss_adds_one_line(caplog: pytest.LogCaptureFixture) -> None:
    async def run() -> None:
        device, waits = Device(), Waits()
        waits.limit = 5

        def return_with_another_key() -> None:
            device.on, device.key = True, "new"

        waits.at[1] = return_with_another_key
        async with keeping(device, waits):
            await wait_until(lambda: device.connected)
            device.switch_off()
            await wait_until(lambda: len(waits.seconds) >= 5)
        assert waits.seconds == [1, 30, 30, 30, 30]

    asyncio.run(run())

    loss, rejected = lines(caplog)
    assert "rejected" not in loss
    assert "rejected" in rejected


@pytest.mark.parametrize("missing", ["barge_in", "speak"])
def test_a_missing_control_is_a_warning(caplog: pytest.LogCaptureFixture, missing: str) -> None:
    # GATE-AC23
    async def run() -> None:
        device, waits = Device(), Waits()
        setattr(device, f"has_{missing}", False)
        async with keeping(device, waits):
            await wait_until(lambda: device.connected)
            # Questions are still answered.
            await device.wake()
            await device.send_speech(SPOKEN)
            await device.turns_ended()

    asyncio.run(run())

    [line] = lines(caplog)
    assert missing in line


@pytest.mark.parametrize("has_listen", [True, False], ids=["with listen", "without"])
def test_only_a_device_with_listen_is_asked_to_listen_again(
    caplog: pytest.LogCaptureFixture, has_listen: bool
) -> None:
    # GATE-AC24
    async def run() -> None:
        device, waits = Device(), Waits()
        device.has_listen = has_listen
        async with keeping(device, waits):
            await wait_until(lambda: device.connected)
            await device.wake()
            await device.send_speech(SPOKEN)
            await device.turns_ended()
            assert device.received
            assert device.pauses == ([300] if has_listen else [])

    asyncio.run(run())

    assert lines(caplog) == []


def test_the_barge_in_event_reaches_the_turn() -> None:
    # The wake word during an answer arrives on the same connection.
    async def run() -> None:
        device, waits = Device(), Waits()
        voice = LabelledVoice(seconds=3.0)
        async with keeping(device, waits, service=make_service(device, voice)):
            await wait_until(lambda: device.connected)
            await device.wake()
            await device.send_speech(SPOKEN)
            await wait_until(lambda: device.received)
            device.barge_in()
            assert device.events[-2:] == ["TTS_STREAM_END", "RUN_END"]

    asyncio.run(run())


def test_a_turn_under_way_at_a_drop_is_not_resumed() -> None:
    # GATE-AC8
    async def run() -> None:
        device, waits = Device(), Waits()
        voice = LabelledVoice(seconds=3.0)
        async with keeping(device, waits, service=make_service(device, voice)):
            await wait_until(lambda: device.connected)
            await device.wake()
            await device.send_speech(SPOKEN)
            await wait_until(lambda: device.received)
            device.drop()
            await wait_until(lambda: device.connections == 2)
            sent, events = len(device.sent_audio), len(device.events)
            await asyncio.sleep(0.3)
            assert len(device.sent_audio) == sent
            assert len(device.events) == events

    asyncio.run(run())
