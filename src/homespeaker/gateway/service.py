"""The gateway: its turns, one at a time, and the program that runs them.

`GatewayService` holds the models and the one turn under way. The connection
hands it what the device reports:

- a start request starts a turn, and ends an earlier one with nothing sent; a
  follow-up turn that was not asked for ends unanswered;
- a wake word during a turn (`barge_in`) or a stop request ends the turn and
  sends what closes it on the device;
- a wake word during a follow-up turn that records
  (`wake_word_in_follow_up`) goes on with it as a turn of the wake word;
- a lost connection ends it, with nobody to tell.

Each of these acts, before anything else can run, on the turn that was current
when the signal arrived, so that the signal of an old turn never ends a new one.

The turn that the device starts next after `barge_in` with the wake word follows
an interruption: if it is a turn of the wake word, it drops a scrap of sound. A
lost connection and `wake_word_in_follow_up` change nothing of this.

`run` is `homespeaker gateway`: it opens the control socket, loads the models,
connects, and keeps going until it is told to stop. Meanwhile it downloads the
day's tram timetable in the background, which a stop does not wait for.
"""

from __future__ import annotations

import asyncio
import logging
import signal
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Protocol

import anthropic
from aioesphomeapi import UserService, VoiceAssistantAudioSettings
from aioesphomeapi.core import APIConnectionError

from homespeaker import agent
from homespeaker.conversation import Conversation
from homespeaker.gateway import control, hand_over
from homespeaker.gateway import say as say_turns
from homespeaker.gateway.connection import keep_connected
from homespeaker.gateway.device import DeviceClient, make_device
from homespeaker.gateway.follow_up import FOLLOW_UP_PHRASE, FollowUps
from homespeaker.gateway.timetable_ahead import keep_timetable_ahead
from homespeaker.gateway.turn import (
    ANSWER_SECONDS,
    APOLOGY,
    CONVERSATION_KEY,
    Turn,
    TurnParts,
)
from homespeaker.journal import Journal
from homespeaker.judging import waiting
from homespeaker.marked.answers import Finding
from homespeaker.marked.store import AnswerStore, findings_tidied
from homespeaker.reading.held import ReadExchange, Readings
from homespeaker.settings import Settings
from homespeaker.unanswered import Notes, WayIn
from homespeaker.unanswered.store import tidied
from homespeaker.voice.check import OwnTranscriber, load_speech_models
from homespeaker.voice.detector import SileroDetector, SpeechDetector
from homespeaker.voice.models import ModelError
from homespeaker.voice.speech_to_text import Transcriber
from homespeaker.voice.text_to_speech import Synthesizer

# The port of a start request's answer: the audio goes over the API connection.
_AUDIO_ON_THE_CONNECTION = 0
_BUSY = "The speaker is busy with a turn."
_NOT_CONNECTED = "The speaker is not connected."
_STOP_SIGNALS = (signal.SIGTERM, signal.SIGINT)
# How long after the last remembered turn the speaker forgets what was said (TURN-B30).
CONVERSATION_QUIET_SECONDS = 5 * 60.0

logger = logging.getLogger(__name__)


@dataclass
class _SayRequest:
    """A `say` command that waits for the device to start its turn."""

    text: str
    # The turn the device started next, or `None` when the connection was lost.
    started: asyncio.Future[Turn | say_turns.SayTurn | None]
    met_follow_up: bool = False  # that turn was a follow-up turn


def _finding_keeper(settings: Settings) -> Callable[[ReadExchange, Finding], None]:
    """How a reading keeps a spoken answer that got a finding (FIND-B2)."""
    store = AnswerStore(settings)

    def keep(exchange: ReadExchange, finding: Finding) -> None:
        assert exchange.details is not None  # noqa: S101 (a turn joins with its details)
        store.keep_finding(exchange.details, answer=exchange.answer, finding=finding)

    return keep


class GatewayService:
    """Serves the turns of one device."""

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
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        journal = Journal(settings)
        self._notes = Notes(settings, client, journal)
        self.readings = Readings(
            settings,
            client,
            journal,
            WayIn.SPEAKER,
            CONVERSATION_QUIET_SECONDS,  # as long as the speaker remembers it (READ-B5)
            _finding_keeper(settings),
            clock=clock,
        )
        self._parts = TurnParts(
            device=device,
            settings=settings,
            client=client,
            transcriber=transcriber,
            synthesizer=synthesizer,
            detector=detector,
            apology=b"",
            let_me_check=b"",
            journal=journal,
            conversation=Conversation(CONVERSATION_QUIET_SECONDS, clock=clock),
            notes=self._notes,
            follow_ups=FollowUps(device, settings, clock=clock),
            readings=self.readings,
            answer_seconds=answer_seconds,
        )
        self._turn: Turn | say_turns.SayTurn | None = None
        self._connected = False
        self._interrupted = False  # `barge_in` came and no turn has started since
        self._speak_action: UserService | None = None
        self._request: _SayRequest | None = None
        self._background: set[asyncio.Task[None]] = set()

    async def start(self) -> None:
        """Make the audio that is kept for every turn and start ending conversations.

        Call it before the first turn.
        """
        apology = [audio async for audio in self._parts.synthesizer.speak(APOLOGY)]
        words = [audio async for audio in self._parts.synthesizer.speak(hand_over.WORDS)]
        self._parts = replace(self._parts, apology=b"".join(apology), let_me_check=b"".join(words))
        self.readings.start()

    def connected(self, speak: UserService | None, listen: UserService | None = None) -> None:
        """The device is connected, with its `speak` and `listen` actions if it has them."""
        self._connected = True
        self._speak_action = speak
        self._parts.follow_ups.listen = listen

    async def handle_start(
        self,
        conversation_id: str,
        flags: int,
        audio_settings: VoiceAssistantAudioSettings,
        wake_word_phrase: str | None,
    ) -> int:
        """The device starts a turn, so an earlier one is over there (TURN-B14)."""
        say = wake_word_phrase == say_turns.SAY_PHRASE
        follow_up = wake_word_phrase == FOLLOW_UP_PHRASE
        # Neither a `say` turn nor a follow-up turn starts on a wake word.
        self._end_turn(close=False, wake_word=not say and not follow_up)
        # Every turn starts the quiet time of the speaker's conversation anew, also one
        # that adds nothing to it (READ-B5).
        self.readings.heard(CONVERSATION_KEY)
        # Whatever starts, no follow-up turn is expected after it.
        asked = self._parts.follow_ups.take_asked()
        request, self._request = self._request, None
        # Only the first turn after the report follows the interruption.
        interrupted, self._interrupted = self._interrupted, False
        turn: Turn | say_turns.SayTurn
        if say or (follow_up and not asked):
            # A turn that nobody asked for ends unanswered (GATE-B13).
            text = request.text if say and request is not None else None
            turn = say_turns.SayTurn(
                self._parts.device, self._parts.synthesizer, text, on_finished=self._finished
            )
        else:
            if not follow_up:
                self._parts.follow_ups.wake_word()
            turn = Turn(
                self._parts,
                on_finished=self._finished,
                follow_up=follow_up,
                after_interruption=interrupted and not follow_up,
            )
        if request is not None and not request.started.done():
            request.met_follow_up = follow_up
            request.started.set_result(turn)
        self._turn = turn
        self._keep(turn.start())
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
            self._interrupted = True
            self._end_turn(close=True, wake_word=True)
        elif (
            event_type == "wake_word_in_follow_up"
            and isinstance(self._turn, Turn)
            and self._turn.take_over()
        ):
            self._parts.follow_ups.wake_word()

    def connection_lost(self) -> None:
        self._connected, self._speak_action = False, None
        self._parts.follow_ups.listen = None
        self._parts.follow_ups.take_asked()
        self._end_turn(close=False)
        if self._request is not None and not self._request.started.done():
            self._request.started.set_result(None)

    @property
    def is_connected(self) -> bool:
        """Whether the connection to the device is up now."""
        return self._connected

    @property
    def is_serving(self) -> bool:
        """Whether a turn is under way, or a follow-up turn is listened for."""
        return self._turn is not None or self._parts.follow_ups.listening

    async def say(self, text: str) -> str | None:
        """Have the device speak `text`. `None` once it is spoken, else why not."""
        if not self._connected:
            return _NOT_CONNECTED
        if self._turn is not None or self._request is not None:
            return _BUSY
        if self._speak_action is None:
            return "The speaker has no `speak` action."
        request = _SayRequest(text, asyncio.get_running_loop().create_future())
        self._request = request
        try:
            await self._parts.device.execute_service(self._speak_action, {})
            async with asyncio.timeout(say_turns.START_SECONDS):
                turn = await request.started
        except TimeoutError:
            return say_turns.NO_TURN
        except APIConnectionError:
            return _NOT_CONNECTED
        finally:
            if self._request is request:
                self._request = None
        if turn is None:
            return _NOT_CONNECTED
        if request.met_follow_up:
            return _BUSY
        if not isinstance(turn, say_turns.SayTurn):
            return say_turns.WAKE_WORD_FIRST
        assert turn.task is not None  # noqa: S101 (`handle_start` started it)
        await asyncio.wait([turn.task])
        return turn.failure

    def stop_turn(self) -> None:
        """End the turn under way and close it on the device."""
        self._end_turn(close=True)

    async def close(self) -> None:
        """End the turn under way and wait for what the turns still do."""
        self.stop_turn()
        while self._background:
            await asyncio.wait(self._background)
        # After the turns, which note their questions: the checks are dropped.
        await self._notes.close()
        # And the conversations they joined are dropped unread (READ-B22).
        await self.readings.close()

    def _end_turn(self, *, close: bool, wake_word: bool = False) -> None:
        turn, self._turn = self._turn, None
        if turn is not None:
            # At once, so that the turn that follows is given it (TURN-B32).
            if wake_word and isinstance(turn, Turn):
                turn.remember(wake_word=True)
            turn.end(close=close)

    def _finished(self, turn: Turn | say_turns.SayTurn) -> None:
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


# ------------------------------------------------------------------ the program


class _LoadedSynthesizer(Synthesizer, Protocol):
    """A synthesizer that the gateway started and has to close."""

    async def close(self) -> None: ...


@dataclass(frozen=True)
class Models:
    """The speech models, one copy of each for all turns (GATE-B9)."""

    transcriber: OwnTranscriber
    synthesizer: _LoadedSynthesizer
    detector: SpeechDetector


def load_models(settings: Settings) -> Models:
    """Fetch what is missing and load the three models. Tests replace it."""
    transcriber, synthesizer = load_speech_models(settings)
    return Models(transcriber, synthesizer, SileroDetector())


async def _load(settings: Settings, device: DeviceClient) -> tuple[GatewayService, Models]:
    # In a thread, so that the control socket answers while the models load.
    models = await asyncio.to_thread(load_models, settings)
    service = GatewayService(
        device,
        settings,
        transcriber=models.transcriber,
        synthesizer=models.synthesizer,
        detector=models.detector,
        client=agent.make_client(settings),
    )
    # This is where Whisper loads its model and Piper its voice.
    await models.transcriber.start()
    await service.start()
    return service, models


async def run(settings: Settings) -> int:
    """Run the gateway until SIGTERM or SIGINT, and return the exit code."""
    service: GatewayService | None = None
    models: Models | None = None

    async def answer(request: dict[str, object]) -> str:
        command = request.get("command")
        if command == "health":
            return "loading" if service is None else "ready"
        if command == "status":
            return "connected" if service is not None and service.is_connected else "not connected"
        if command == "say":
            if service is None:
                return "The gateway is still loading its speech models."
            return await service.say(str(request.get("text", ""))) or "spoken"
        return "Unknown command."

    # The socket first: it is also what keeps a second gateway out.
    try:
        server = await control.serve(answer)
    except control.GatewayRunningError:
        logger.error("A gateway is already running on this computer")
        return 1
    except OSError as error:
        logger.error(
            "Cannot make the control socket %s: %s", control.socket_path(), type(error).__name__
        )
        return 1

    # Old cases and findings are deleted while the gateway runs, with or without a question.
    with tidied(settings), findings_tidied(settings), waiting.tidied(settings):
        stop = asyncio.Event()
        loop = asyncio.get_running_loop()
        for number in _STOP_SIGNALS:
            loop.add_signal_handler(number, stop.set)
        stopped = asyncio.create_task(stop.wait())
        tasks: list[asyncio.Task[object]] = []
        try:
            device = make_device(settings)
            # Connected only once the models are there, so that no turn arrives before.
            loading = asyncio.create_task(_load(settings, device))
            tasks.append(loading)
            await asyncio.wait([loading, stopped], return_when=asyncio.FIRST_COMPLETED)
            if stop.is_set():
                return 0
            try:
                service, models = loading.result()
            except Exception as error:
                cause = str(error) if isinstance(error, ModelError) else type(error).__name__
                logger.error("The speech models cannot be loaded: %s", cause)
                return 1
            connection = asyncio.create_task(keep_connected(device, service))
            tasks.append(connection)
            # A name that is never `None`, so that mypy knows it inside the lambda.
            serving = service
            tasks.append(
                asyncio.create_task(
                    keep_timetable_ahead(settings.data_dir, busy=lambda: serving.is_serving)
                )
            )
            await asyncio.wait([connection, stopped], return_when=asyncio.FIRST_COMPLETED)
            if connection.done():
                connection.result()  # it only ends by itself on an error
            return 0
        finally:
            # The turn is closed while the device is still connected.
            if service is not None:
                service.stop_turn()
            for task in (stopped, *tasks):
                task.cancel()
            await asyncio.gather(stopped, *tasks, return_exceptions=True)
            await server.close()
            if service is not None:
                await service.close()
            if models is not None:
                await models.transcriber.close()
                await models.synthesizer.close()
            for number in _STOP_SIGNALS:
                loop.remove_signal_handler(number)
