"""The gateway's turns: one at a time, started and ended by the device.

`GatewayService` holds the models and the one turn under way. The connection
hands it what the device reports:

- a start request starts a turn, and ends an earlier one with nothing sent;
- a wake word during a turn (`barge_in`) or a stop request ends the turn and
  sends what closes it on the device;
- a lost connection ends it, with nobody to tell.

Each of these acts, before anything else can run, on the turn that was current
when the signal arrived, so that the signal of an old turn never ends a new one.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import replace

import anthropic
from aioesphomeapi import VoiceAssistantAudioSettings

from homespeaker.gateway.device import DeviceClient
from homespeaker.gateway.turn import ANSWER_SECONDS, APOLOGY, Turn, TurnParts
from homespeaker.settings import Settings
from homespeaker.voice.detector import SpeechDetector
from homespeaker.voice.speech_to_text import Transcriber
from homespeaker.voice.text_to_speech import Synthesizer

# The port of a start request's answer: the audio goes over the API connection.
_AUDIO_ON_THE_CONNECTION = 0

logger = logging.getLogger(__name__)


class GatewayService:
    """Serves the spoken turns of one device."""

    def __init__(
        self,
        device: DeviceClient,
        settings: Settings,
        *,
        transcriber: Transcriber,
        synthesizer: Synthesizer,
        detector: SpeechDetector,
        client: anthropic.Anthropic,
        answer_seconds: float = ANSWER_SECONDS,
    ) -> None:
        self._parts = TurnParts(
            device=device,
            settings=settings,
            client=client,
            transcriber=transcriber,
            synthesizer=synthesizer,
            detector=detector,
            apology=b"",
            answer_seconds=answer_seconds,
        )
        self._turn: Turn | None = None
        self._background: set[asyncio.Task[None]] = set()

    async def start(self) -> None:
        """Make the apology's audio. Call it before the first turn."""
        pieces = [audio async for audio in self._parts.synthesizer.speak(APOLOGY)]
        self._parts = replace(self._parts, apology=b"".join(pieces))

    async def handle_start(
        self,
        conversation_id: str,
        flags: int,
        audio_settings: VoiceAssistantAudioSettings,
        wake_word_phrase: str | None,
    ) -> int:
        """The device starts a turn, so an earlier one is over there (TURN-B14)."""
        self._end_turn(close=False)
        self._turn = Turn(self._parts, on_finished=self._finished)
        self._keep(self._turn.start())
        return _AUDIO_ON_THE_CONNECTION

    async def handle_stop(self, abort: bool) -> None:
        """A stop request (`abort`) ends the turn; the end of the audio only the recording."""
        if abort:
            self._end_turn(close=True)
        elif self._turn is not None:
            self._turn.end_audio()

    async def handle_audio(self, data: bytes, second_channel: bytes | None) -> None:
        if self._turn is not None:
            self._turn.audio(data)

    def barge_in(self, event_type: str) -> None:
        """The device's `barge_in` event: a wake word while a turn is under way."""
        if event_type == "wake_word":
            self._end_turn(close=True)

    def connection_lost(self) -> None:
        self._end_turn(close=False)

    async def close(self) -> None:
        """End the turn under way and wait for what the turns still do."""
        self._end_turn(close=True)
        while self._background:
            await asyncio.wait(self._background)

    def _end_turn(self, *, close: bool) -> None:
        turn, self._turn = self._turn, None
        if turn is not None:
            turn.end(close=close)

    def _finished(self, turn: Turn) -> None:
        if self._turn is turn:
            self._turn = None
        # Apart from the turns, so that the next one does not wait for the trace.
        self._keep(asyncio.create_task(turn.settle()))

    def _keep(self, task: asyncio.Task[None]) -> None:
        self._background.add(task)
        task.add_done_callback(self._forget)

    def _forget(self, task: asyncio.Task[None]) -> None:
        self._background.discard(task)
        if not task.cancelled() and (error := task.exception()) is not None:
            # The type only: a message could quote what was said (TURN-B20).
            logger.warning("A turn's task failed: %s", type(error).__name__)
