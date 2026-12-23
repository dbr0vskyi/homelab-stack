"""`homespeaker say`: speak a text on the device, with no question and no model call.

The command gives the text to a gateway that runs on this computer, through its
socket. Only when none runs does it connect to the device itself. Either way the
device starts a turn with the phrase `say` once its `speak` action is called
(point 4 of the contract with the firmware), and `SayTurn` serves that turn.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import Callable

from aioesphomeapi import VoiceAssistantAudioSettings, VoiceAssistantEventType
from aioesphomeapi.core import APIConnectionError, InvalidEncryptionKeyAPIError

from homespeaker.gateway import control
from homespeaker.gateway.connection import find_controls, watch_barge_in
from homespeaker.gateway.device import DeviceClient, make_device
from homespeaker.gateway.pacing import Pacer
from homespeaker.settings import Settings
from homespeaker.voice.models import ModelError, ensure_model, voice_file, voice_for
from homespeaker.voice.text_to_speech import PiperSynthesizer, Synthesizer

# The wake word phrase of a turn that the `speak` action started.
SAY_PHRASE = "say"
# How long the device has to start that turn. A busy one starts none.
START_SECONDS = 5.0
NO_TURN = "The speaker started no turn: it is busy."
WAKE_WORD_FIRST = "A wake word came first, so the text was not spoken."
NOT_SPOKEN = "The text was not spoken to its end."
CONNECTION_LOST = "The connection to the speaker was lost, so the text was not spoken to its end."

_CONNECT_SECONDS = 10.0
# A gateway speaks the whole text before it answers.
_GATEWAY_SECONDS = 600.0
# The device still plays this long after the last audio was sent to it.
_PLAY_OUT_SECONDS = 0.5
# As in a spoken turn: the contract asks for a text and an address nobody fetches.
_TTS_TEXT = "answer"
_TTS_URL = "http://homespeaker.invalid/answer"

logger = logging.getLogger(__name__)


class SayTurn:
    """The turn that speaks a text. It ignores the audio, which is all zeros.

    Without a text it is a turn that ends unanswered (GATE-B13).
    """

    def __init__(
        self,
        device: DeviceClient,
        synthesizer: Synthesizer,
        text: str | None,
        on_finished: Callable[[SayTurn], None] = lambda turn: None,
    ) -> None:
        self.text = text
        # Why the text was not spoken; `None` once all of it has been sent.
        self.failure: str | None = NOT_SPOKEN
        self.over = False  # nothing more is sent to the device
        self.task: asyncio.Task[None] | None = None
        self._device = device
        self._synthesizer = synthesizer
        self._on_finished = on_finished
        self._pacer = Pacer(self._send_audio)
        self._stream_open = False

    def start(self) -> asyncio.Task[None]:
        self.task = asyncio.create_task(self._run())
        return self.task

    def audio(self, chunk: bytes) -> None:
        """The device's microphone is muted: nothing to hear."""

    def end_audio(self) -> None:
        """Nothing waits for the audio to end."""

    def end(self, *, close: bool) -> None:
        """End the turn now. With `close`, send the events that close it on the device."""
        if self.over:
            return
        if close:
            self._close()
        self.over = True
        if self.task is not None:
            self.task.cancel()

    async def settle(self) -> None:
        """Nothing is traced: no model was asked."""

    async def _run(self) -> None:
        try:
            # The library first tells the device that the turn is accepted.
            await asyncio.sleep(0)
            self._event(VoiceAssistantEventType.VOICE_ASSISTANT_RUN_START)
            self._event(VoiceAssistantEventType.VOICE_ASSISTANT_STT_VAD_END)
            if self.text is not None:
                await self._speak(self.text)
        finally:
            if not self.over:
                self._close()
            self.over = True
            self._on_finished(self)

    async def _speak(self, text: str) -> None:
        logger.debug("Saying: %s", text)
        try:
            async for audio in self._synthesizer.speak(text):
                self._open_stream()
                await self._pacer.send(audio, allowed=lambda: not self.over)
        except Exception as error:
            # The type only: a message could quote the text. The command reports it.
            self.failure = f"Text-to-speech failed: {type(error).__name__}"
            return
        if not self.over:
            self.failure = None

    def _open_stream(self) -> None:
        if self._stream_open:
            return
        self._stream_open = True
        self._event(VoiceAssistantEventType.VOICE_ASSISTANT_TTS_START, {"text": _TTS_TEXT})
        self._event(VoiceAssistantEventType.VOICE_ASSISTANT_TTS_STREAM_START)
        self._event(VoiceAssistantEventType.VOICE_ASSISTANT_TTS_END, {"url": _TTS_URL})

    def _close(self) -> None:
        if self._stream_open:
            self._stream_open = False
            self._event(VoiceAssistantEventType.VOICE_ASSISTANT_TTS_STREAM_END)
        self._event(VoiceAssistantEventType.VOICE_ASSISTANT_RUN_END)

    def _event(self, event: VoiceAssistantEventType, data: dict[str, str] | None = None) -> None:
        try:
            self._device.send_voice_assistant_event(event, data)
        except APIConnectionError:
            logger.debug("Not connected: %s was not sent", event.name)
            self._lose_connection()

    def _send_audio(self, chunk: bytes) -> None:
        try:
            self._device.send_voice_assistant_audio(chunk)
        except APIConnectionError:
            logger.debug("Not connected: audio was not sent")
            self._lose_connection()

    def _lose_connection(self) -> None:
        """A send failed: nothing more can arrive, and the command must say so."""
        self.failure = CONNECTION_LOST
        self.over = True


async def ask_gateway(text: str) -> str | None:
    """Give the text to the running gateway. `None` once it is spoken, else why not.

    Raises `control.NoGatewayError` when no gateway runs.
    """
    try:
        async with asyncio.timeout(_GATEWAY_SECONDS):
            answer = await control.request({"command": "say", "text": text})
    except (OSError, ValueError) as error:  # a timeout is an `OSError`
        return f"The gateway gave no answer: {type(error).__name__}"
    return None if answer == "spoken" else answer


def load_voice(settings: Settings) -> PiperSynthesizer:
    """Fetch the voice if it is missing and give its synthesizer. Tests replace it."""
    voice = ensure_model(settings.data_dir, voice_for(settings.language))
    return PiperSynthesizer(voice_file(voice, settings.language))


async def say_directly(settings: Settings, text: str) -> str | None:
    """Speak the text over a connection of its own. `None` once spoken, else why not."""
    try:
        synthesizer = load_voice(settings)
    except Exception as error:
        cause = str(error) if isinstance(error, ModelError) else type(error).__name__
        return f"The voice cannot be loaded: {cause}"
    device = make_device(settings)
    try:
        return await _say_on(device, synthesizer, text)
    except InvalidEncryptionKeyAPIError:
        return "The speaker rejected the encryption key (SPEAKER_API_KEY)."
    except (APIConnectionError, OSError) as error:  # a timeout is an `OSError`
        return f"The speaker cannot be reached: {type(error).__name__}"
    finally:
        with contextlib.suppress(APIConnectionError, OSError):
            await device.disconnect()
        await synthesizer.close()


async def _say_on(device: DeviceClient, synthesizer: Synthesizer, text: str) -> str | None:
    async with asyncio.timeout(_CONNECT_SECONDS):
        # The command reports the failure itself, in one line.
        await device.connect(log_errors=False)
        barge_in, speak, _ = await find_controls(device)
    if speak is None:
        return "The speaker has no `speak` action."

    started: asyncio.Future[SayTurn] = asyncio.get_running_loop().create_future()

    async def handle_start(
        conversation_id: str,
        flags: int,
        audio_settings: VoiceAssistantAudioSettings,
        wake_word_phrase: str | None,
    ) -> int:
        if not started.done():
            # A turn on a wake word gets no answer from this command.
            own = text if wake_word_phrase == SAY_PHRASE else None
            started.set_result(SayTurn(device, synthesizer, own))
        return 0

    def end_turn() -> None:
        if started.done() and not started.cancelled():
            started.result().end(close=True)

    async def handle_stop(abort: bool) -> None:
        if abort:
            end_turn()

    async def handle_audio(data: bytes, second_channel: bytes | None) -> None:
        pass

    if barge_in is not None:
        watch_barge_in(device, barge_in, lambda event_type: end_turn())
    device.subscribe_voice_assistant(
        handle_start=handle_start, handle_stop=handle_stop, handle_audio=handle_audio
    )
    await device.execute_service(speak, {})
    try:
        async with asyncio.timeout(START_SECONDS):
            turn = await started
    except TimeoutError:
        return NO_TURN
    await asyncio.wait([turn.start()])
    if turn.text is None:
        return WAKE_WORD_FIRST
    if turn.failure is None:
        await asyncio.sleep(_PLAY_OUT_SECONDS)
    return turn.failure
