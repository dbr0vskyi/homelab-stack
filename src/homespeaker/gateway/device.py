"""The home speaker as the gateway uses it: ESPHome's native API.

`DeviceClient` names the methods of `aioesphomeapi.APIClient` that are used, so
that tests can put a fake device in its place and mypy checks that the real
library fits the same shape.
"""

from __future__ import annotations

from collections.abc import Callable, Coroutine
from typing import Any, Protocol

from aioesphomeapi import (
    EntityInfo,
    EntityState,
    UserService,
    VoiceAssistantAudioSettings,
    VoiceAssistantEventType,
)
from aioesphomeapi.client import APIClient

from homespeaker.settings import Settings

API_PORT = 6053

# Called with the conversation id, flags, audio settings and the wake word's
# phrase. Returns the port for audio: 0 means this connection.
StartHandler = Callable[
    [str, int, VoiceAssistantAudioSettings, str | None], Coroutine[Any, Any, int | None]
]
# Called with True when the device stops the turn, False when its audio has ended.
StopHandler = Callable[[bool], Coroutine[Any, Any, None]]
# Called with a chunk of microphone audio, and that of a second channel if any.
AudioHandler = Callable[[bytes, bytes | None], Coroutine[Any, Any, None]]


class DeviceClient(Protocol):
    """The part of `APIClient` the gateway uses."""

    async def connect(
        self,
        on_stop: Callable[[bool], Coroutine[Any, Any, None]] | None = None,
        login: bool = False,
        log_errors: bool = True,
    ) -> None: ...

    async def disconnect(self, force: bool = False) -> None: ...

    async def list_entities_services(self) -> tuple[list[EntityInfo], list[UserService]]: ...

    def subscribe_states(self, on_state: Callable[[EntityState], None]) -> None: ...

    def subscribe_voice_assistant(
        self,
        *,
        handle_start: StartHandler,
        handle_stop: StopHandler,
        handle_audio: AudioHandler | None = None,
    ) -> Callable[[], None]: ...

    def send_voice_assistant_event(
        self, event_type: VoiceAssistantEventType, data: dict[str, str] | None
    ) -> None: ...

    def send_voice_assistant_audio(self, data: bytes) -> None: ...

    async def execute_service(self, service: UserService, data: dict[str, Any]) -> object: ...


def make_device(settings: Settings) -> DeviceClient:
    """A client for the speaker that the settings name, with its encryption key."""
    if settings.speaker_host is None or settings.speaker_api_key is None:
        msg = "the speaker's address and encryption key are needed"
        raise ValueError(msg)
    return APIClient(
        settings.speaker_host,
        API_PORT,
        None,
        noise_psk=settings.speaker_api_key.get_secret_value(),
    )
