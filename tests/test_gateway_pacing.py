"""The pace at which answer audio is sent, as voice-turn.spec.md states it."""

from __future__ import annotations

import asyncio

from aioesphomeapi import VoiceAssistantEventType

from homespeaker.gateway.pacing import Pacer
from tests.fake_device import FakeDevice
from tests.fake_speech import speech


class Clock:
    """Time that moves only when someone sleeps."""

    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.now += seconds


def test_ten_seconds_of_audio_never_overflow_the_device() -> None:
    # TURN-AC11
    async def run() -> None:
        clock = Clock()
        device = FakeDevice(clock=clock)
        await device.connect()
        device.send_voice_assistant_event(
            VoiceAssistantEventType.VOICE_ASSISTANT_TTS_STREAM_START, None
        )
        audio = speech(10)

        await Pacer(device.send_voice_assistant_audio, clock=clock, sleep=clock.sleep).send(audio)

        assert bytes(device.received) == audio
        assert device.dropped == b""
        # Half of the device's 16 KiB is left free for delays on the network.
        assert round(device.most_buffered) <= 8192
        sizes = {len(value) for _, value in device.log if isinstance(value, bytes)}
        assert max(sizes) == 1024
        # Not slower than the audio plays: all is sent when 8192 bytes are left to play.
        assert clock.now - 100.0 <= 10 - 8192 / 32_000 + 0.01

    asyncio.run(run())
