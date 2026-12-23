"""A fake home speaker with the library's API, and a gateway serving it.

`FakeDevice` follows the contract with the firmware
(docs/adr/voice-connection-with-follow-up-turns.adr.md)
and uses `aioesphomeapi`'s own types and errors. It keeps 16 KiB of answer audio,
which it plays at 32000 bytes a second, and drops what does not fit.

`gateway()` starts a `GatewayService` on it with fake speech models and a fake
Claude, so that no test needs a model, a sound device or the network.
"""

from __future__ import annotations

import asyncio
import logging
import time
from array import array
from collections.abc import AsyncIterator, Callable, Coroutine
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any

from aioesphomeapi import (
    EntityInfo,
    EntityState,
    Event,
    EventInfo,
    UserService,
    VoiceAssistantAudioSettings,
    VoiceAssistantEventType,
)
from aioesphomeapi.api_pb2 import VoiceAssistantAudio  # type: ignore[attr-defined]
from aioesphomeapi.core import APIConnectionError, InvalidEncryptionKeyAPIError

from homespeaker.gateway.service import GatewayService
from homespeaker.settings import Settings
from homespeaker.voice.detector import SpeechDetector
from homespeaker.voice.speech_to_text import Transcriber
from homespeaker.voice.text_to_speech import Synthesizer
from tests.fake_speech import FakeDetector, FakeSynthesizer, FakeTranscriber, silence, speech
from tests.test_agent import FakeClaude

KEY = "ZmFrZS1kZXZpY2Uta2V5LWZvci10ZXN0cy1vbmx5ISE="  # gitleaks:allow
QUESTION = "When is the next tram from Zanzibar?"
BUFFER_BYTES = 16 * 1024
PLAYED_PER_SECOND = 32_000
_BARGE_IN_KEY = 1
_SPEAK_KEY = 2
_LISTEN_KEY = 3
_CHUNK_BYTES = 1024

# A spoken question, and the pause that ends it.
SPOKEN = speech(0.5) + silence(1.2)

_library_log = logging.getLogger("aioesphomeapi.connection")

StartHandler = Callable[
    [str, int, VoiceAssistantAudioSettings, str | None], Coroutine[Any, Any, int | None]
]
StopHandler = Callable[[bool], Coroutine[Any, Any, None]]
AudioHandler = Callable[[bytes, bytes | None], Coroutine[Any, Any, None]]


async def wait_until(condition: Callable[[], object], seconds: float = 5.0) -> None:
    async with asyncio.timeout(seconds):
        while not condition():
            await asyncio.sleep(0.005)


class FakeDevice:
    """A `DeviceClient` that behaves like the speaker."""

    def __init__(
        self, key: str = KEY, *, noise_psk: str = KEY, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self.key = key
        self.noise_psk = noise_psk
        self.clock = clock
        self.on = True
        self.connected = False
        self.has_barge_in = True
        self.has_speak = True
        self.has_listen = True
        self.listen_fails = False  # a call of `listen` raises, as on a lost link
        # What happened, in order: ("start", phrase), ("response", port),
        # ("event", name), ("audio", bytes), ("action", name), ("listen", pause).
        self.log: list[tuple[str, object]] = []
        self.event_data: dict[str, dict[str, str] | None] = {}
        self.received = bytearray()  # the audio that fitted into the buffer
        self.dropped = bytearray()
        self.most_buffered = 0.0
        self.busy = False  # a turn is under way on the device
        self.listening = False
        self._streaming = False
        self._buffered = 0.0
        self._buffered_at = clock()
        self._log_errors = True
        self._on_stop: Callable[[bool], Coroutine[Any, Any, None]] | None = None
        self._on_state: Callable[[EntityState], None] | None = None
        self._start: StartHandler | None = None
        self._stop: StopHandler | None = None
        self._audio: AudioHandler | None = None
        self._tasks: set[asyncio.Task[Any]] = set()

    # ------------------------------------------------------- the client's API

    async def connect(
        self,
        on_stop: Callable[[bool], Coroutine[Any, Any, None]] | None = None,
        login: bool = False,
        log_errors: bool = True,
    ) -> None:
        self._log_errors = log_errors
        if not self.on:
            raise self._reported(APIConnectionError("the device cannot be reached"))
        if self.noise_psk != self.key:
            raise self._reported(InvalidEncryptionKeyAPIError("Invalid encryption key"))
        self.connected = True
        self._on_stop = on_stop

    async def disconnect(self, force: bool = False) -> None:
        self._forget()

    async def list_entities_services(self) -> tuple[list[EntityInfo], list[UserService]]:
        self._check()
        # `from_dict`: mypy does not see the constructors of the library's models.
        barge_in = {"object_id": "barge_in", "key": _BARGE_IN_KEY, "event_types": ["wake_word"]}
        entities: list[EntityInfo] = [EventInfo.from_dict(barge_in)] if self.has_barge_in else []
        speak = {"name": "speak", "key": _SPEAK_KEY}
        services = [UserService.from_dict(speak)] if self.has_speak else []
        pause = {"name": "pause_ms", "type": 1}  # 1: an integer
        listen = {"name": "listen", "key": _LISTEN_KEY, "args": [pause]}
        if self.has_listen:
            services.append(UserService.from_dict(listen))
        return entities, services

    def subscribe_states(self, on_state: Callable[[EntityState], None]) -> None:
        self._check()
        self._on_state = on_state

    def subscribe_voice_assistant(
        self,
        *,
        handle_start: StartHandler,
        handle_stop: StopHandler,
        handle_audio: AudioHandler | None = None,
    ) -> Callable[[], None]:
        self._check()
        self._start, self._stop, self._audio = handle_start, handle_stop, handle_audio

        def unsubscribe() -> None:
            self._start = self._stop = self._audio = None

        return unsubscribe

    def send_voice_assistant_event(
        self, event_type: VoiceAssistantEventType, data: dict[str, str] | None
    ) -> None:
        self._check()
        name = event_type.name.removeprefix("VOICE_ASSISTANT_")
        self.log.append(("event", name))
        self.event_data[name] = data
        if name == "STT_VAD_END":
            self.listening = False
        elif name == "TTS_STREAM_START":
            self._streaming = True
        elif name == "TTS_STREAM_END":
            self._streaming = False
        elif name == "RUN_END":
            self.busy = self.listening = False

    def send_voice_assistant_audio(self, data: bytes) -> None:
        self._check()
        _library_log.debug("Sending %s", VoiceAssistantAudio(data=data))
        self.log.append(("audio", data))
        now = self.clock()
        played = (now - self._buffered_at) * PLAYED_PER_SECOND
        self._buffered, self._buffered_at = max(self._buffered - played, 0.0), now
        # Audio outside a stream is dropped, as is what does not fit.
        if not self._streaming or self._buffered + len(data) > BUFFER_BYTES:
            self.dropped += data
            return
        self._buffered += len(data)
        self.most_buffered = max(self.most_buffered, self._buffered)
        self.received += data

    async def execute_service(self, service: UserService, data: dict[str, Any]) -> None:
        self._check()
        self.log.append(("action", service.name))
        if service.key == _LISTEN_KEY:
            self.log.append(("listen", data["pause_ms"]))
            if self.listen_fails:
                raise APIConnectionError("the call did not arrive")
        # An idle device starts a turn with its microphone muted; a busy one does nothing.
        if service.key == _SPEAK_KEY and not self.busy:
            await self.wake("say")
            self._keep(asyncio.create_task(self.send_speech(silence(1.5))))

    # ------------------------------------------------- what happens to it

    async def wake(self, phrase: str = "Hey Jarvis", *, conversation_id: str = "") -> None:
        """Start a turn, on a wake word or for `say`."""
        assert self._start is not None, "nothing has subscribed to the voice assistant"
        self.busy = self.listening = True
        self._streaming = False
        self.log.append(("start", phrase))
        # As the library does: the handler runs at once, the answer to the device after it.
        task = asyncio.Task(
            self._start(conversation_id, 0, VoiceAssistantAudioSettings(), phrase),
            loop=asyncio.get_running_loop(),
            eager_start=True,
        )
        task.add_done_callback(lambda done: self.log.append(("response", done.result())))
        self._keep(task)

    async def send_speech(self, pcm: bytes) -> None:
        """Send microphone audio, for as long as the gateway listens."""
        for start in range(0, len(pcm), _CHUNK_BYTES):
            if not self.listening or self._audio is None:
                return
            chunk = pcm[start : start + _CHUNK_BYTES]
            _library_log.debug("Received %s", VoiceAssistantAudio(data=chunk))
            await self._audio(chunk, None)
            await asyncio.sleep(0)

    def barge_in(self) -> None:
        """A wake word during a turn: silence the speaker and tell the gateway."""
        self._streaming = False
        self._buffered = 0.0
        self.busy = self.listening = False
        assert self._on_state is not None
        self._on_state(Event.from_dict({"key": _BARGE_IN_KEY, "event_type": "wake_word"}))

    def wake_word_in_follow_up(self) -> None:
        """A wake word in a follow-up turn that records: the turn keeps listening."""
        assert self._on_state is not None
        event = {"key": _BARGE_IN_KEY, "event_type": "wake_word_in_follow_up"}
        self._on_state(Event.from_dict(event))

    async def stop_request(self) -> None:
        assert self._stop is not None
        await self._stop(True)

    def switch_off(self) -> None:
        self.on = False
        self.drop()

    def drop(self) -> None:
        """Lose the connection."""
        if self.connected:
            self._reported(APIConnectionError("the connection was lost"))
        on_stop = self._on_stop
        self._forget()
        if on_stop is not None:
            self._keep(asyncio.create_task(on_stop(False)))

    # ------------------------------------------------------ what it saw

    @property
    def pauses(self) -> list[object]:
        """The pause of each call of `listen`."""
        return [value for kind, value in self.log if kind == "listen"]

    @property
    def events(self) -> list[str]:
        return [str(value) for kind, value in self.log if kind == "event"]

    @property
    def sent_audio(self) -> bytes:
        return b"".join(value for kind, value in self.log if isinstance(value, bytes))

    async def turns_ended(self, count: int = 1) -> None:
        await wait_until(lambda: self.events.count("RUN_END") >= count)

    def _reported(self, error: APIConnectionError) -> APIConnectionError:
        """Log a connection's error as the library does, unless it was told not to."""
        if self._log_errors:
            _library_log.warning("speaker: Connection error occurred: %s", error)
        return error

    def _check(self) -> None:
        if not self.connected:
            raise APIConnectionError("Not connected")

    def _forget(self) -> None:
        self.connected = self.busy = self.listening = self._streaming = False
        self._on_stop = self._on_state = None
        self._start = self._stop = self._audio = None

    def _keep(self, task: asyncio.Task[Any]) -> None:
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)


def tone(text: str, seconds: float = 0.1) -> bytes:
    """Audio that says by its loudness which sentence it was made from."""
    return array("h", [len(text) * 100] * round(seconds * 16_000)).tobytes()


class LabelledVoice(FakeSynthesizer):
    """A synthesizer whose audio tells the sentences apart."""

    def __init__(self, delay: float = 0.0, seconds: float = 0.1) -> None:
        super().__init__(delay=delay)
        self.seconds = seconds
        self.fail_on: str | None = None  # a sentence that holds this fails

    async def speak(self, text: str) -> AsyncIterator[bytes]:
        for sentence in text.split(". "):
            await asyncio.sleep(self.delay)
            if self.fail_on is not None and self.fail_on in sentence:
                raise RuntimeError(f"cannot say {sentence}")
            self.spoken.append(sentence)
            yield tone(sentence, self.seconds)


@dataclass
class Gateway:
    """A gateway serving a fake device, and the fakes behind it."""

    device: FakeDevice
    service: GatewayService
    claude: FakeClaude
    transcriber: FakeTranscriber
    voice: LabelledVoice

    async def ask(self, pcm: bytes = SPOKEN) -> None:
        """A wake word followed by a question."""
        await self.device.wake()
        await self.device.send_speech(pcm)


async def serve(device: FakeDevice, service: GatewayService) -> None:
    """Connect and subscribe, as the gateway's connection does."""

    async def lost(expected: bool) -> None:
        service.connection_lost()

    def state(changed: EntityState) -> None:
        if isinstance(changed, Event) and changed.key == _BARGE_IN_KEY:
            service.barge_in(changed.event_type)

    await device.connect(on_stop=lost)
    device.subscribe_states(state)
    device.subscribe_voice_assistant(
        handle_start=service.handle_start,
        handle_stop=service.handle_stop,
        handle_audio=service.handle_audio,
    )


@asynccontextmanager
async def served(
    claude: FakeClaude,
    *,
    transcriber: Transcriber,
    synthesizer: Synthesizer,
    detector: SpeechDetector | None = None,
    answer_seconds: float = 20.0,
    clock: Callable[[], float] = time.monotonic,
) -> AsyncIterator[tuple[FakeDevice, GatewayService]]:
    """A gateway with the given speech stages, real or fake, serving a fake device."""
    device = FakeDevice()
    service = GatewayService(
        device,
        Settings(),
        transcriber=transcriber,
        synthesizer=synthesizer,
        detector=detector or FakeDetector(),
        client=claude.client,
        answer_seconds=answer_seconds,
        clock=clock,
    )
    await service.start()
    await serve(device, service)
    try:
        yield device, service
    finally:
        await service.close()


@asynccontextmanager
async def gateway(
    claude: FakeClaude,
    *,
    transcriber: FakeTranscriber | None = None,
    voice: LabelledVoice | None = None,
    answer_seconds: float = 20.0,
    clock: Callable[[], float] = time.monotonic,
) -> AsyncIterator[Gateway]:
    """A gateway with fake speech stages."""
    transcriber = transcriber or FakeTranscriber(QUESTION)
    voice = voice or LabelledVoice()
    async with served(
        claude,
        transcriber=transcriber,
        synthesizer=voice,
        answer_seconds=answer_seconds,
        clock=clock,
    ) as (device, service):
        yield Gateway(device, service, claude, transcriber, voice)
