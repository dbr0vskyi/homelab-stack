"""Keep the gateway connected to the speaker (voice-gateway.spec.md).

The gateway connects out and listens on nothing. A lost connection or a failed
try is followed by another one, at most 30 seconds later, and a loss is logged
once, however many tries it takes. `aioesphomeapi` has a reconnect helper of its
own, which needs mDNS and logs each try, so the loop is written here.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING

from aioesphomeapi import EntityState, Event, EventInfo, UserService
from aioesphomeapi.core import InvalidEncryptionKeyAPIError

from homespeaker.gateway.device import DeviceClient

if TYPE_CHECKING:  # the service imports this module
    from homespeaker.gateway.service import GatewayService

# A try and the wait after it take 30 seconds at most together (GATE-B4).
TRY_SECONDS = 10.0
_DELAYS = (1, 2, 4, 8, 16, 20)
# A rejected key stays rejected until somebody changes it (GATE-B7).
_REJECTED_DELAY = 30

# The names the contract with the firmware adds to ESPHome.
_BARGE_IN = "barge_in"
_SPEAK = "speak"
_LISTEN = "listen"

logger = logging.getLogger(__name__)


async def find_controls(
    device: DeviceClient,
) -> tuple[int | None, UserService | None, UserService | None]:
    """The `barge_in` event entity's key and the `speak` and `listen` actions, if there."""
    entities, services = await device.list_entities_services()
    barge_in = next(
        (e.key for e in entities if isinstance(e, EventInfo) and e.object_id == _BARGE_IN), None
    )
    speak = next((service for service in services if service.name == _SPEAK), None)
    listen = next((service for service in services if service.name == _LISTEN), None)
    return barge_in, speak, listen


def watch_barge_in(device: DeviceClient, key: int, on_event: Callable[[str], None]) -> None:
    """Call `on_event` with the type of each `barge_in` event."""

    def state(changed: EntityState) -> None:
        if isinstance(changed, Event) and changed.key == key:
            on_event(changed.event_type)

    device.subscribe_states(state)


async def _connect(device: DeviceClient, service: GatewayService, lost: asyncio.Event) -> None:
    """Connect, and take the speaker's voice assistant."""

    async def stopped(expected: bool) -> None:
        lost.set()

    # The library would log each failed try and each loss itself; the gateway
    # writes the one line about them (GATE-B5, GATE-B6).
    await device.connect(on_stop=stopped, log_errors=False)
    barge_in, speak, listen = await find_controls(device)
    if barge_in is None:
        logger.warning("The speaker has no `%s` event: an answer cannot be interrupted", _BARGE_IN)
    else:
        watch_barge_in(device, barge_in, service.barge_in)
    if speak is None:
        logger.warning("The speaker has no `%s` action: `say` cannot be used", _SPEAK)
    # No warning without `listen`: older firmware is served as before (GATE-B28).
    service.connected(speak, listen)
    device.subscribe_voice_assistant(
        handle_start=service.handle_start,
        handle_stop=service.handle_stop,
        handle_audio=service.handle_audio,
    )


async def keep_connected(
    device: DeviceClient,
    service: GatewayService,
    *,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    try_seconds: float = TRY_SECONDS,
) -> None:
    """Connect, and connect again after every loss, until cancelled."""
    loss_logged = rejection_logged = False  # since the last connection
    failures = 0
    try:
        while True:
            lost = asyncio.Event()
            try:
                async with asyncio.timeout(try_seconds):
                    await _connect(device, service, lost)
            except InvalidEncryptionKeyAPIError:  # a malformed key raises it too
                delay = _REJECTED_DELAY
                if not rejection_logged:
                    logger.error("The speaker rejected the encryption key (SPEAKER_API_KEY)")
                    loss_logged = rejection_logged = True
            except Exception as error:
                # The library may turn a cancellation into an error of its own.
                if (task := asyncio.current_task()) is not None and task.cancelling():
                    raise asyncio.CancelledError from error
                delay = _DELAYS[min(failures, len(_DELAYS) - 1)]
                failures += 1
                if not loss_logged:
                    # The type only, as for the other warnings of the gateway.
                    logger.warning(
                        "Cannot connect to the speaker (%s); trying again", type(error).__name__
                    )
                    loss_logged = True
            else:
                logger.info("Connected to the speaker")
                await lost.wait()
                service.connection_lost()
                logger.warning("Lost the connection to the speaker; connecting again")
                loss_logged, rejection_logged = True, False
                delay, failures = _DELAYS[0], 1
            # Whatever a failed try left open.
            await device.disconnect(force=True)
            await sleep(delay)
    finally:
        service.connection_lost()
        await device.disconnect()
