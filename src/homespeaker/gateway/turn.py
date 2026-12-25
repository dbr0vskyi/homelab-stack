"""One spoken turn, from its start to the end of its answer (voice-turn.spec.md).

A turn starts on the wake word, or, as a follow-up turn, because the gateway
asked the device to listen again (follow-up-turn.spec.md). Each turn is one
Pipecat pipeline of its own:

    recorder -> speech-to-text -> agent -> text-to-speech -> device

Cancelling the pipeline is what ends a turn early. The events the device gets are
those of the contract with the firmware
(docs/adr/voice-connection-with-follow-up-turns.adr.md).

Words that were said or are to be said are logged at DEBUG only, and a warning
names the stage and the kind of failure, never an error's message (TURN-B20).
What a follow-up turn hears may not be meant for the speaker: its DEBUG lines
wait until the agent has ended, and unless it was meant they are dropped and
nothing is traced or noted (FUP-B13, FUP-B14, FUP-B17). Until it has answered or called a tool, a
follow-up turn also fails without a sound (FUP-B11).
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncGenerator, Callable
from contextlib import aclosing, nullcontext
from dataclasses import dataclass, field
from functools import partial
from typing import ClassVar, cast

import anthropic
from aioesphomeapi import VoiceAssistantEventType
from aioesphomeapi.core import APIConnectionError

from homespeaker import agent, tracing
from homespeaker.brain.client import Reply
from homespeaker.clock import utc_now
from homespeaker.conversation import Conversation, Exchange
from homespeaker.gateway import hand_over
from homespeaker.gateway.device import DeviceClient
from homespeaker.gateway.follow_up import FollowUps, is_silence
from homespeaker.gateway.pacing import Pacer
from homespeaker.hand_over_tool import ask_smart_agent
from homespeaker.journal import Journal
from homespeaker.judging import waiting
from homespeaker.logs import HeldLines, forward_loguru
from homespeaker.marked.answers import Details, details_of
from homespeaker.reading.held import ReadExchange, Readings
from homespeaker.records import AskedFrom, FailedTurn, StageTime, TurnResult
from homespeaker.settings import Settings
from homespeaker.spoken_lines import SPOKEN_LINES
from homespeaker.unanswered import Notes, Question, WayIn
from homespeaker.voice import stages
from homespeaker.voice.audio import RATE, rms
from homespeaker.voice.detector import NO_SPEECH_SECONDS, Recorder, SpeechDetector
from homespeaker.voice.speech_to_text import Transcriber
from homespeaker.voice.text_to_speech import Synthesizer, split_sentences
from homespeaker.voice.words import holds_thanks, is_ending

# Pipecat logs with loguru, already while it is imported.
forward_loguru()

from pipecat.frames.frames import (  # noqa: E402
    DataFrame,
    Frame,
    OutputAudioRawFrame,
    TextFrame,
    TranscriptionFrame,
)
from pipecat.pipeline.pipeline import Pipeline  # noqa: E402
from pipecat.pipeline.worker import PipelineWorker  # noqa: E402
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor  # noqa: E402
from pipecat.workers.runner import WorkerRunner  # noqa: E402

APOLOGY = "Sorry, I cannot answer that at the moment."
# From the end of the speech to the first audio of the answer (TURN-B12).
ANSWER_SECONDS = 20.0

# The contract asks for a text that is not the answer and an address that is not
# empty. Nothing fetches the address.
_TTS_TEXT = "answer"
_TTS_URL = "http://homespeaker.invalid/answer"
# What the journal calls a spoken question.
_SOURCE = "speaker"
# The one conversation that is held for reading here (conversation-reading.spec.md).
CONVERSATION_KEY = "speaker"
# How many chunks of microphone audio wait for the recorder at most: about 30 s.
_INPUT_CHUNKS = 1024

logger = logging.getLogger(__name__)


class SpokenSessions:
    """Names the spoken conversations: each one is a session in Phoenix (TRACE-B8)."""

    def __init__(self) -> None:
        self._name: str | None = None

    def name_for(self, earlier: tuple[Exchange, ...]) -> str:
        """The session of a turn that is given these earlier exchanges.

        With nothing remembered a new conversation begins (TRACE-B9).
        """
        if not earlier or self._name is None:
            self._name = tracing.new_session_name()
        return self._name


@dataclass(frozen=True)
class TurnParts:
    """What every turn uses, loaded once for all of them."""

    device: DeviceClient
    settings: Settings
    client: anthropic.Anthropic
    transcriber: Transcriber
    synthesizer: Synthesizer
    detector: SpeechDetector
    journal: Journal
    apology: bytes  # its audio, made at start, so that a broken voice can say it
    let_me_check: bytes  # the words of a hand-over, made at start too (HAND-B9)
    conversation: Conversation  # what the earlier turns said (TURN-B30)
    notes: Notes  # where the turn's question is noted (question-cases.spec.md)
    follow_ups: FollowUps
    readings: Readings  # holds the conversation until it ends, to read it
    answer_seconds: float = ANSWER_SECONDS
    sessions: SpokenSessions = field(default_factory=SpokenSessions)


@dataclass(repr=False)
class _ListenFrame(DataFrame):
    """Start recording."""


# `repr=False`: a frame must not show its audio where it is printed.
@dataclass(repr=False)
class _RecordingFrame(DataFrame):
    audio: bytes


@dataclass(repr=False)
class _DoneFrame(DataFrame):
    """Follows the order to listen: a stage gets it when it has done its work."""


def _kind(failed: FailedTurn) -> str:
    """The kind of the failure of a model call, fit for the log and the journal."""
    # Only what comes before the colon: after it may be a provider's message.
    return failed.failed_call.cause.split(":", 1)[0]


class Turn:
    """One turn under way. `end` may be called at any moment."""

    def __init__(
        self,
        parts: TurnParts,
        on_finished: Callable[[Turn], None],
        *,
        follow_up: bool = False,
        after_interruption: bool = False,
    ) -> None:
        self.parts = parts
        self._on_finished = on_finished
        self.follow_up = follow_up  # false again once the wake word takes over
        wait = parts.settings.follow_up_seconds if follow_up else NO_SPEECH_SECONDS
        self.recorder = Recorder(parts.detector, no_speech=wait, drop_scraps=after_interruption)
        self.recording = False  # the recorder has begun
        # What tells whether a follow-up turn may fail aloud.
        self._answered = False
        self._tool_called = False
        self._quiet = False  # it failed early: no apology (FUP-B11)
        self._sent_whole = False  # all of a finished answer has been sent
        # The DEBUG lines of a follow-up turn, until it is known whether it was meant.
        self.held = HeldLines()
        self.chunks: asyncio.Queue[bytes | None] = asyncio.Queue(_INPUT_CHUNKS)
        self.pacer = Pacer(self._send_audio)
        # What the trace holds.
        self.question = ""
        # The words of ending with thanks that ended a follow-up turn, for the reading only.
        self.thanks: str | None = None
        self.heard: StageTime | None = None
        self.agent: asyncio.Task[stages.Answered] | None = None
        self.speech_times: list[StageTime] = []
        # A hand-over (hand_over.py): the question to the brain, the agent asked
        # again without a brain, and what became of it (HAND-B19).
        self.brain: asyncio.Task[Reply] | None = None
        self.second: asyncio.Task[stages.Answered] | None = None
        self.hand_over_record = hand_over.HandOverRecord()
        self._words: asyncio.Task[None] | None = None  # `Let me check.` being sent
        # Read now, as the question is being asked: the time it takes to speak and
        # transcribe it does not count towards the quiet time (TURN-B30).
        self.earlier = parts.conversation.exchanges()
        # The conversation's session in Phoenix, and where a hand-over told the
        # brain this turn's trace would be.
        self.session = parts.sessions.name_for(self.earlier)
        self.trace_context: tracing.TraceContext | None = None
        # What `remember` needs: the finished answer, and that some of it was sent.
        self._answer: str | None = None
        self._audio_sent = False
        self._sentences_sent = 0  # how many of the answer's sentences were sent whole
        # For the reading: this turn joins the conversation with what was remembered
        # and whether a wake word cut that.
        self.asked_at = utc_now()  # set again when the agent is asked
        self._remembered: tuple[Exchange, bool] | None = None
        # Whether the whole answer reached the device, and whether a part was lost.
        self.answer_sent = False
        self._audio_lost = False

        # The stage that failed and why, for the journal.
        self.failure: tuple[str, str] | None = None

        self.over = False  # nothing more is sent to the device
        self._listening = True
        self._stream_open = False
        self._answer_closed = False  # no more of the answer, but maybe the apology
        self._failed = asyncio.Event()
        self.stages_done = asyncio.Event()  # every stage has done its work
        self._deadline: asyncio.Timeout | None = None
        self._pipeline: asyncio.Task[None] | None = None
        self.task: asyncio.Task[None] | None = None

    # ------------------------------------------------- what the service calls

    def start(self) -> asyncio.Task[None]:
        self.task = asyncio.create_task(self._run())
        return self.task

    def audio(self, chunk: bytes) -> None:
        """Take a chunk of microphone audio. Ignored once listening has ended."""
        if self._listening and not self.chunks.full():
            self.chunks.put_nowait(chunk)

    def end_audio(self) -> None:
        """The device has no more audio for this turn."""
        if self._listening and not self.chunks.full():
            self.chunks.put_nowait(None)

    def take_over(self) -> bool:
        """The wake word during a follow-up turn that records: record anew as its turn.

        `False`, with nothing changed, when this is no such turn.
        """
        if self.over or not self.follow_up or not self._listening:
            return False
        self.follow_up = False
        # What was said before the wake word is not part of the question.
        while not self.chunks.empty():
            self.chunks.get_nowait()
        if self.recording:
            self.recorder.start_over(NO_SPEECH_SECONDS)
            self.chunks.put_nowait(b"")  # wakes the recorder
        else:
            self.recorder = Recorder(self.parts.detector)
        return True

    def end(self, *, close: bool) -> None:
        """End the turn now. With `close`, send the events that close it on the device."""
        if self.over:
            return
        if close:
            self._close()
        self.over = True
        if self.task is not None:
            self.task.cancel()

    def answer_is(self, answer: str) -> None:
        """Note the answer, unless it only says that the agent could not finish."""
        if answer != agent.COULD_NOT_FINISH:
            self._answer = answer
            self._answered = True

    def tool_called(self) -> None:
        """Note that the agent runs a tool. Called from the agent's thread."""
        self._tool_called = True

    def sent(self) -> None:
        """All the audio of the answer has been sent."""
        self._sent_whole = self._answer is not None and self._audio_sent
        self.remember()

    def all_sent(self) -> None:
        """Every stage is done: note whether the whole answer reached the device."""
        if not self.over and not self._failed.is_set():
            self.answer_sent = not self._audio_lost

    def remember(self, *, wake_word: bool = False) -> None:
        """Add the question and its whole answer to the conversation, at most once.

        Nothing is added for a failed turn, or when no part of a finished answer
        has been sent to the device (TURN-B31 to TURN-B33).
        """
        if self._answer is None or not self._audio_sent or self._failed.is_set():
            return
        exchange = Exchange(self.question, self._answer)
        self.parts.conversation.add(exchange)
        self._remembered = (exchange, wake_word)
        self._answer = None

    async def settle(self) -> None:
        """Wait for what the turn started, note it, and trace what the agent did (TURN-B21).

        Of a follow-up turn not meant for the speaker only the journal is written.
        """
        if self._pipeline is not None:
            await asyncio.wait([self._pipeline])
        answered = None if self.agent is None else await self.agent
        done: TurnResult | FailedTurn | None = None
        agent_times: list[StageTime] = []
        reply: Reply | None = None
        if answered is not None:
            done, agent_times, reply = await hand_over.outcome(self, answered)
        meant = not self.follow_up or (done is not None and self.meant(done))
        if self.follow_up:
            if meant:
                logger.debug("Transcript: %s", self.question)
                self.held.release()
                if isinstance(done, TurnResult) and not done.handed_over:
                    logger.debug("Answer: %s", done.answer)
            else:
                self.held.drop()
        # The trace's id is chosen before the answer joins the conversation, so that a
        # finding's kept answer names it. A hand-over has chosen it already.
        if self.trace_context is None and self.parts.settings.phoenix_api_key is not None:
            self.trace_context = tracing.new_trace_context()
        # Before the noting and the trace, which may wait.
        self._join_conversation(done, reply, meant=meant)
        if self.thanks is not None and self.agent is None and done is None:
            # `say` joins it only after a turn that added an exchange (READ-B32).
            self.parts.readings.say(CONVERSATION_KEY, self.thanks, self.asked_at)
        on_case = await self._choose_for_judging(done, reply, meant=meant)
        if done is not None or self.failure is not None:
            await self._note(done, reply, meant=meant, on_case=on_case)
        if done is None or not meant:
            return
        times = [self.heard, *agent_times, *self.speech_times]
        # In a thread: sending waits for Phoenix for some seconds at worst.
        await asyncio.to_thread(
            tracing.send_trace,
            self.question,
            done,
            self.parts.settings,
            stages=[time for time in times if time is not None],
            source=AskedFrom.VOICE,
            session=self.session,
            context=self.trace_context,
            earlier_exchanges=len(self.earlier),
        )

    def _join_conversation(
        self, done: TurnResult | FailedTurn | None, reply: Reply | None, *, meant: bool
    ) -> None:
        """Add what was remembered to the conversation that will be read (READ-B1).

        Nothing is added when nothing was remembered, or for a pending reply.
        """
        pending = reply is not None and reply.pending
        if self._remembered is None or done is None or not meant or pending:
            return
        exchange, interrupted = self._remembered
        read_aloud = self._sent_sentences(exchange.answer) if interrupted else exchange.answer
        details = self._details(done, reply, spoken=read_aloud)
        self.parts.readings.join(
            CONVERSATION_KEY,
            ReadExchange(
                question=exchange.question,
                answer=exchange.answer,
                spoken=True,
                interrupted=interrupted,
                asked_at=self.asked_at,
                details=details,
                kept_id=None,  # kept only once it has a finding (FIND-B2)
            ),
        )

    def _details(
        self, done: TurnResult | FailedTurn, reply: Reply | None, *, spoken: str
    ) -> Details:
        """What is kept of the turn's answer, `spoken` being what was read aloud."""
        _, tool_calls = hand_over.given(done, reply)
        model_calls = done.model_calls + (() if reply is None else reply.model_calls)
        return details_of(
            asked_at=self.asked_at,
            way_in=WayIn.SPEAKER,
            question=self.question,
            earlier=self.earlier,
            tool_calls=tool_calls if hand_over.every_call_known(done, reply) else None,
            model_calls=model_calls,
            spoken=spoken,
            trace_id=None if self.trace_context is None else f"{self.trace_context.trace_id:032x}",
        )

    async def _choose_for_judging(
        self, done: TurnResult | FailedTurn | None, reply: Reply | None, *, meant: bool
    ) -> Callable[[], None] | None:
        """Leave a real answer to be judged when chance picks it (AJUD-B5).

        Returns what a case of the question does with it, or `None` when the turn
        sent no answer: not to its end and not up to a wake word.
        """
        if done is None or isinstance(done, FailedTurn) or not meant or self.failure is not None:
            return None
        # A brain that is not there is no failure: the agent answered.
        if reply is not None and (
            reply.pending or (reply.failure and reply.failure.stage != "connection")
        ):
            return None
        cut = self._remembered is not None and self._remembered[1]  # by a wake word
        answer, _ = hand_over.given(done, reply)
        if answer is None or not (self.answer_sent or cut):
            return None
        spoken = self._sent_sentences(answer) if cut else answer
        details = self._details(done, reply, spoken=spoken)
        leave = partial(waiting.leave, self.parts.settings, details, answer)
        if waiting.picked():
            # In a thread: a slow disk must not hold up the next turn's audio.
            await asyncio.to_thread(leave, waiting.ChosenFor.RANDOM)
        return partial(leave, waiting.ChosenFor.BAD_SIGN)

    def _sent_sentences(self, answer: str) -> str:
        """The sentences of an answer cut short that were sent whole (MARK-B44).

        Whole sentences, because the gateway cannot know at which word the speaker
        stopped. The audio comes in one piece for each sentence, so the pieces sent
        whole are counted.
        """
        return " ".join(split_sentences(answer)[: self._sentences_sent])

    async def _note(
        self,
        done: TurnResult | FailedTurn | None,
        reply: Reply | None,
        *,
        meant: bool,
        on_case: Callable[[], None] | None,
    ) -> None:
        """Add the ended turn to the journal and note its question, each at most once.

        What was not meant for the speaker is not noted (FUP-B17).
        """
        stage, cause = self.failure or (None, None)
        # A turn ended before its model call failed: nothing was said about it.
        if self.failure is None and isinstance(done, FailedTurn):
            stage, cause = stages.AGENT, _kind(done)
        model_calls = () if done is None else done.model_calls
        if reply is not None:
            model_calls += reply.model_calls
            # A brain that is not there is no failure: the agent answered.
            if stage is None and reply.failure and reply.failure.stage != "connection":
                stage, cause = reply.failure.stage, reply.failure.kind
        # A question the brain still works on, or gave up on, is journalled by
        # the brain itself (JRN-B14).
        if self.brain is None or (reply is not None and not reply.pending):
            # In a thread: a slow disk must not hold up the next turn's audio.
            await asyncio.to_thread(
                self.parts.journal.record,
                _SOURCE,
                model_calls,
                failed_stage=stage,
                cause=cause,
            )
        if not meant:
            return
        answer, tool_calls = hand_over.given(done, reply)
        await self.parts.notes.note(
            Question(
                way_in=WayIn.SPEAKER,
                question=self.question or None,
                answer=answer,
                tool_calls=tool_calls,
                earlier=self.earlier[-1] if self.earlier else None,
                failure=None if stage is None or cause is None else (stage, cause),
                sent=self.answer_sent,
                pending=reply is not None and reply.pending,
                every_tool_call=hand_over.every_call_known(done, reply),
                on_case=on_case,
            )
        )

    def meant(self, turn: TurnResult | FailedTurn) -> bool:
        """Whether what a follow-up turn heard was meant for the speaker."""
        if isinstance(turn, FailedTurn):
            return self._tool_called
        if is_silence(turn.answer):
            return False
        return self._tool_called or turn.answer != agent.COULD_NOT_FINISH

    # ------------------------------------------------------ what stages call

    @property
    def answer_closed(self) -> bool:
        return self.over or self._answer_closed

    def recording_ended(self, trailing_silence: float | None) -> None:
        """Tell the device to stop listening and, for a question, start the deadline."""
        self._end_listening()
        if trailing_silence is None or self._deadline is None or self._deadline.expired():
            return
        left = self.parts.answer_seconds - trailing_silence
        self._deadline.reschedule(asyncio.get_running_loop().time() + left)

    def seconds_left(self) -> float:
        """How long the turn still has for the first audio of its answer."""
        when = None if self._deadline is None else self._deadline.when()
        if when is None:
            return self.parts.answer_seconds
        return when - asyncio.get_running_loop().time()

    def say_first(self, audio: bytes) -> None:
        """Start to send words that come before the answer and are no part of it.

        The deadline stays as it is: these words do not meet it (TURN-B12).
        """
        self._open_stream()
        self._words = asyncio.create_task(self.pacer.send(audio, allowed=lambda: not self.over))

    async def play(self, audio: bytes) -> None:
        """Send a piece of the answer, one sentence, at the pace the device plays it."""
        await self._words_sent()
        if self.answer_closed or (self._deadline is not None and self._deadline.expired()):
            return
        # Answer audio is on its way: the deadline is met.
        if self._deadline is not None:
            self._deadline.reschedule(None)
        self._open_stream()
        await self.pacer.send(audio, allowed=lambda: not self.answer_closed)
        if not self.answer_closed:  # else the sending may have stopped within it
            self._sentences_sent += 1

    def fail(self, stage: str, cause: str) -> None:
        """Give up on the answer: the apology follows."""
        if self.over or self._failed.is_set():
            return
        self._answer_closed = True
        # Decided now and not again: what the agent does later is never spoken.
        self._quiet = self.follow_up and not (self._answered or self._tool_called)
        logger.warning("The turn failed at %s: %s", stage, cause)
        self.failure = (stage, cause)
        self._failed.set()

    # ---------------------------------------------------------------- inside

    async def _words_sent(self) -> None:
        """Wait until the words of `say_first` are sent: the pacer has one sender."""
        if self._words is not None:
            # Shielded: a stage that is cancelled must not cut the words off.
            await asyncio.shield(self._words)

    async def _run(self) -> None:
        try:
            # The library first tells the device that the turn is accepted.
            await asyncio.sleep(0)
            self._event(VoiceAssistantEventType.VOICE_ASSISTANT_RUN_START)
            await self._run_stages()
            if self._failed.is_set():
                if not self._quiet:
                    await self._apologise()
            elif self._sent_whole and not self.over:
                # Before the end of the turn, which the device waits for (FUP-B1).
                await self.parts.follow_ups.ask(follow_up=self.follow_up)
            await self._words_sent()
            if not self.over:
                self._close()
        finally:
            self.over = True
            self._on_finished(self)

    async def _run_stages(self) -> None:
        """Run the pipeline until it is done, a stage fails or the answer is too late."""
        pipeline = self._pipeline = asyncio.create_task(self._run_pipeline())
        done = asyncio.create_task(self.stages_done.wait())
        failed = asyncio.create_task(self._failed.wait())
        try:
            # No limit yet: it is set when the recording has ended.
            async with asyncio.timeout(None) as self._deadline:
                await asyncio.wait([pipeline, done, failed], return_when=asyncio.FIRST_COMPLETED)
            # A pipeline ends only when it is cancelled, so this one broke down.
            if pipeline.done():
                error = pipeline.exception()
                self.fail("the pipeline", type(error).__name__ if error else "it stopped")
        except TimeoutError:
            self.fail("the deadline", "no answer audio in time")
        finally:
            done.cancel()
            failed.cancel()
            # Not waited for: the apology need not wait for the stages to stop.
            self._answer_closed = True
            pipeline.cancel()
            # A question nobody waits for any more (HAND-B17). One that has had
            # its reply, a pending one too, is done and is left as it is.
            if self.brain is not None:
                self.brain.cancel()

    async def _run_pipeline(self) -> None:
        pipeline = Pipeline(
            [
                _RecorderStage(self),
                _SpeechToTextStage(self),
                _AgentStage(self),
                _TextToSpeechStage(self),
                _DeviceStage(self),
            ]
        )
        worker = PipelineWorker(
            pipeline,
            # A turn has its own limits, and no client that speaks Pipecat's protocol.
            idle_timeout_secs=None,
            enable_rtvi=False,
            enable_turn_tracking=False,
            check_dangling_tasks=False,
        )
        # No `EndFrame`: Pipecat would hold a later cancel back until it had passed.
        await worker.queue_frames([_ListenFrame(), _DoneFrame()])
        runner = WorkerRunner(handle_sigint=False, check_dangling_tasks=False)
        await runner.add_workers(worker)
        await runner.run()

    async def _apologise(self) -> None:
        self._end_listening()
        self._open_stream()
        await self._words_sent()
        await self.pacer.send(self.parts.apology, allowed=lambda: not self.over)

    def _close(self) -> None:
        self._end_listening()
        if self._stream_open:
            self._stream_open = False
            self._event(VoiceAssistantEventType.VOICE_ASSISTANT_TTS_STREAM_END)
        self._event(VoiceAssistantEventType.VOICE_ASSISTANT_RUN_END)

    def _end_listening(self) -> None:
        if self._listening:
            self._listening = False
            self._event(VoiceAssistantEventType.VOICE_ASSISTANT_STT_VAD_END)

    def _open_stream(self) -> None:
        if self._stream_open:
            return
        self._stream_open = True
        self._event(VoiceAssistantEventType.VOICE_ASSISTANT_TTS_START, {"text": _TTS_TEXT})
        self._event(VoiceAssistantEventType.VOICE_ASSISTANT_TTS_STREAM_START)
        self._event(VoiceAssistantEventType.VOICE_ASSISTANT_TTS_END, {"url": _TTS_URL})

    def _event(self, event: VoiceAssistantEventType, data: dict[str, str] | None = None) -> None:
        try:
            self.parts.device.send_voice_assistant_event(event, data)
        except APIConnectionError:  # the connection logs its own loss
            logger.debug("Not connected: %s was not sent", event.name)

    def _send_audio(self, chunk: bytes) -> None:
        try:
            self.parts.device.send_voice_assistant_audio(chunk)
        except APIConnectionError:
            logger.debug("Not connected: audio was not sent")
            self._answer = None  # it does not arrive whole
            self._audio_lost = True
            self.answer_sent = False
        else:
            # The words of a hand-over are no part of the answer (TURN-B32).
            if self._words is None or self._words.done():
                self._audio_sent = True


class _Stage(FrameProcessor):
    """A step of the pipeline: it takes one kind of frame and passes the others on.

    It catches its own errors, so that Pipecat never logs one, with its message.
    """

    stage: ClassVar[str]
    takes: ClassVar[type[Frame]]

    def __init__(self, turn: Turn) -> None:
        super().__init__()
        self._turn = turn

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if not isinstance(frame, self.takes):
            await self.push_frame(frame, direction)
            return
        try:
            await self.handle(frame)
        except Exception as error:
            self._turn.fail(self.stage, type(error).__name__)

    async def handle(self, frame: Frame) -> None:
        raise NotImplementedError


class _RecorderStage(_Stage):
    stage = "recording"
    takes = _ListenFrame

    async def handle(self, frame: Frame) -> None:
        self._turn.recording = True
        recording = await self._turn.recorder.record(self._turn.chunks)
        self._turn.recording_ended(recording.trailing_silence if recording.audio else None)
        if recording.audio:
            if self._turn.follow_up:  # FUP-B15
                logger.debug("The level of the follow-up recording: %.0f", rms(recording.audio))
            await self.push_frame(_RecordingFrame(audio=recording.audio))


class _SpeechToTextStage(_Stage):
    stage = stages.SPEECH_TO_TEXT
    takes = _RecordingFrame

    async def handle(self, frame: Frame) -> None:
        assert isinstance(frame, _RecordingFrame)  # noqa: S101 (see `takes`)
        transcriber = self._turn.parts.transcriber
        # What speech-to-text logs of a follow-up turn waits with the turn (FUP-B13).
        with self._turn.held.holding() if self._turn.follow_up else nullcontext():
            transcript, self._turn.heard = await stages.transcribe(transcriber, frame.audio)
        if self._turn.follow_up:
            # Noise written as punctuation is no word, and words of ending end
            # the turn here: neither is asked (FUP-B6, FUP-B7).
            if not any(c.isalnum() for c in transcript) or is_ending(transcript):
                # Thanks among them are kept for the reading, and logged nowhere (READ-B32).
                if holds_thanks(transcript):
                    self._turn.thanks = transcript
                return
        elif transcript:
            logger.debug("Transcript: %s", transcript)
        if transcript:
            await self.push_frame(TranscriptionFrame(text=transcript, user_id="", timestamp=""))


class _AgentStage(_Stage):
    stage = stages.AGENT
    takes = TranscriptionFrame

    async def handle(self, frame: Frame) -> None:
        assert isinstance(frame, TranscriptionFrame)  # noqa: S101 (see `takes`)
        turn = self._turn
        if turn.over:
            return
        turn.question = frame.text
        turn.asked_at = utc_now()
        # The agent's task and its thread take the holding over from here.
        with turn.held.holding() if turn.follow_up else nullcontext():
            turn.agent = stages.answer(
                frame.text,
                settings=turn.parts.settings,
                client=turn.parts.client,
                earlier=turn.earlier,
                hand_over=ask_smart_agent,
                lines=SPOKEN_LINES,
                follow_up=turn.follow_up,
                on_tool_call=turn.tool_called,
            )
        # Shielded: the agent goes on when the turn ends, and is traced.
        answered = await asyncio.shield(turn.agent)
        handed_over = isinstance(answered.turn, TurnResult) and answered.turn.handed_over
        # A turn that is over asks no brain (HAND-B18).
        if handed_over and not turn.answer_closed:
            said = await hand_over.reply_to(turn, frame.text)
            if not isinstance(said, stages.Answered):
                if said:
                    await self.push_frame(TextFrame(text=said))
                return
            # No brain: the agent's second answer is taken as a first one is.
            answered = said
        if turn.answer_closed:  # too late: nothing of it is spoken (TURN-B15)
            return
        if isinstance(answered.turn, FailedTurn):
            turn.fail(self.stage, _kind(answered.turn))
            return
        if not turn.follow_up:  # a follow-up turn logs it once it is settled
            logger.debug("Answer: %s", answered.turn.answer)
        if is_silence(answered.turn.answer):  # never spoken or remembered (FUP-B8)
            return
        if turn.follow_up and not turn.meant(answered.turn):  # FUP-B16
            logger.warning("A follow-up turn ends at %s: no finished answer", self.stage)
            return
        turn.answer_is(answered.turn.answer)
        await self.push_frame(TextFrame(text=answered.turn.answer))


class _TextToSpeechStage(_Stage):
    stage = stages.TEXT_TO_SPEECH
    takes = TextFrame

    async def handle(self, frame: Frame) -> None:
        assert isinstance(frame, TextFrame)  # noqa: S101 (see `takes`)
        speaking = cast(
            "AsyncGenerator[bytes]",  # what `speak` is, though it promises only an iterator
            stages.speak(self._turn.parts.synthesizer, frame.text, times=self._turn.speech_times),
        )
        # `aclosing`: the stage's time is noted also when the turn is cancelled.
        async with aclosing(speaking) as pieces:
            async for audio in pieces:
                await self.push_frame(
                    OutputAudioRawFrame(audio=audio, sample_rate=RATE, num_channels=1)
                )


class _DeviceStage(_Stage):
    stage = "sending the answer"
    takes = OutputAudioRawFrame

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        # The last stage: what follows the work of all the others has arrived.
        if isinstance(frame, _DoneFrame):
            if not self._turn.over:  # all the audio of the answer has been sent
                self._turn.sent()
                self._turn.all_sent()
            self._turn.stages_done.set()

    async def handle(self, frame: Frame) -> None:
        assert isinstance(frame, OutputAudioRawFrame)  # noqa: S101 (see `takes`)
        await self._turn.play(frame.audio)
