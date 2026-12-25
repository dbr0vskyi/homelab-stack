"""The reading of the speaker's conversations (conversation-reading.spec.md).

The gateway serves the fake device with a fake Claude. The clock is a stepping one
and the tests call `check` themselves, so that none waits for a quiet time to pass.
The brain is a handler served on the agent's real socket, under a short `HOME`.
"""

from __future__ import annotations

import asyncio
import logging
import shutil
import tempfile
from collections.abc import AsyncIterator, Iterator
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from homespeaker import tracing
from homespeaker.brain.client import Reply
from homespeaker.clock import utc_now
from homespeaker.marked.answers import Finding, Reason, SignKind, Verdict, details_of
from homespeaker.marked.store import AnswerStore
from homespeaker.records import ModelCall, ToolCall
from homespeaker.settings import Settings
from homespeaker.unanswered.cases import WayIn
from tests.fake_device import SPOKEN, Gateway, LabelledVoice, gateway, tone, wait_until
from tests.test_agent import API_KEY, FakeClaude, SteppingClock, asks, use, words
from tests.test_brain_client import Recording, serving
from tests.test_conversation_reading import SENTENCE, found, given, reading_reply
from tests.test_gateway_command import Fakes, fakes, gateway_env, running_gateway
from tests.test_gateway_follow_up import follow_up, journal, talking, turn
from tests.test_gateway_memory import SENTENCES, WAYS, answer_started, finish, wake_word
from tests.test_tracing import PHOENIX_KEY, refused
from tests.test_unanswered_notes import Held

__all__ = ["fakes", "gateway_env"]  # fixtures

QUIET = 5 * 60.0
HAND_OVER = asks(use("ask_smart_agent", {}))
SAID = "The quokka office opens at nine"


@pytest.fixture(autouse=True)
def home(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """An API key, and a home folder whose path is short enough for a Unix socket."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    folder = Path(tempfile.mkdtemp(prefix="hs-", dir="/tmp"))
    monkeypatch.setenv("HOME", str(folder))
    yield
    shutil.rmtree(folder, ignore_errors=True)


async def noted(count: int) -> None:
    """Wait until this many turns are in the journal: each has joined or not by then."""
    await wait_until(lambda: len([entry for entry in journal() if not entry.reading]) >= count)


async def quiet_time_passes(rig: Gateway, clock: SteppingClock) -> None:
    clock.advance(QUIET)
    rig.service.readings.check()


async def reading(claude: FakeClaude, number: int) -> list[dict[str, Any]]:
    """The exchanges that the model call of this number, from 0, was given to read."""
    await wait_until(lambda: len(claude.requests) > number)
    return given(claude.requests[number])


def kept_files() -> list[str]:
    return sorted(file.stem for file in (Settings().data_dir / "marked").glob("*.json"))


# READ-AC1, AC 1
def test_answered_turns_are_read_after_the_quiet_time_and_a_turn_under_way_holds_it_off() -> None:
    async def run() -> None:
        clock = SteppingClock()
        claude = FakeClaude(words("Noon."), words("Still noon."), words("One."), reading_reply())
        async with gateway(claude, clock=clock.monotonic) as rig:
            await turn(rig, "First?")
            await turn(rig, "Second?")
            await noted(2)

            clock.advance(240)
            rig.transcriber.text = "Third?"
            await rig.device.wake()
            clock.advance(120)  # 6 minutes after the last exchange
            rig.service.readings.check()
            await asyncio.sleep(0.05)  # time for a reading to begin, if one were due
            assert len(claude.requests) == 2
            await rig.device.send_speech(SPOKEN)
            await rig.device.turns_ended(3)
            await noted(3)

            await quiet_time_passes(rig, clock)
            exchanges = await reading(claude, 3)

        assert [(said["question"], said["answer"]) for said in exchanges] == [
            ("First?", "Noon."),
            ("Second?", "Still noon."),
            ("Third?", "One."),
        ]
        assert [(said["spoken"], said["interrupted"]) for said in exchanges] == [(True, False)] * 3

    asyncio.run(run())


# READ-AC1, AC 1
@pytest.mark.parametrize("kind", ["a failed turn", "a say turn"])
def test_a_turn_that_adds_nothing_starts_the_quiet_time_anew(kind: str) -> None:
    async def run() -> None:
        clock = SteppingClock()
        failed = [refused("no")] if kind == "a failed turn" else []
        claude = FakeClaude(
            words("Noon."), words("Still noon."), *failed, words("One."), reading_reply()
        )
        async with talking(claude, clock=clock.monotonic) as rig:
            await turn(rig, "First?")
            await turn(rig, "Second?")
            await noted(2)

            clock.advance(240)
            if failed:
                await turn(rig, "Failing?")
            else:
                assert await rig.service.say("Dinner is ready.") is None
            clock.advance(120)  # 6 minutes after the last exchange
            await turn(rig, "Third?")
            await noted(3 + len(failed))

            await quiet_time_passes(rig, clock)
            exchanges = await reading(claude, 3 + len(failed))

        assert [said["question"] for said in exchanges] == ["First?", "Second?", "Third?"]

    asyncio.run(run())


# READ-AC2, AC 1
def test_only_answered_turns_join_the_conversation() -> None:
    pending = Reply(text="A longer text", spoken="I will send it by Telegram", pending=True)

    async def run() -> None:
        clock = SteppingClock()
        claude = FakeClaude(
            words("Noon."),
            refused("no"),
            words("Still noon."),
            words("SILENT"),
            HAND_OVER,
            words("One."),
            reading_reply(),
        )
        async with talking(claude, clock=clock.monotonic) as rig:
            await turn(rig, "First?")
            await follow_up(rig, "Thank you.")  # words of ending: no model call
            await turn(rig, "Failing?")
            await turn(rig, "Second?")
            await follow_up(rig, "Talk that was not for the speaker")
            await turn(rig, "Slow?")  # its reply is pending
            await turn(rig, "Third?")
            await noted(5)  # the brain journals a pending question itself

            await quiet_time_passes(rig, clock)
            exchanges = await reading(claude, 6)

        assert [said["question"] for said in exchanges] == ["First?", "Second?", "Third?"]

    with serving(Recording(pending)):
        asyncio.run(run())


# READ-AC6, AC 3
@WAYS
def test_an_answer_that_a_wake_word_cuts_short_is_read_as_interrupted(way: str) -> None:
    async def run() -> None:
        clock = SteppingClock()
        voice = LabelledVoice()
        claude = FakeClaude(words("Noon."), words(SENTENCES), words("Short."), reading_reply())
        async with gateway(claude, voice=voice, clock=clock.monotonic) as rig:
            await turn(rig, "First?")
            voice.seconds = 3.0
            await answer_started(rig, "Second?")

            await wake_word(rig, way)
            await finish(rig, rig.device.events.count("RUN_END"))
            await noted(3)

            await quiet_time_passes(rig, clock)
            exchanges = await reading(claude, 3)

        assert [(said["answer"], said["interrupted"]) for said in exchanges] == [
            ("Noon.", False),
            (SENTENCES, True),
            ("Short.", False),
        ]

    asyncio.run(run())


class LongerAfterTheFirst(LabelledVoice):
    """A voice whose sentences after the first one of `SENTENCES` take 3 seconds."""

    async def speak(self, text: str) -> AsyncIterator[bytes]:
        async for audio in super().speak(text):
            yield audio
            if text == SENTENCES:
                self.seconds = 3.0


@pytest.mark.parametrize(
    ("first_seconds", "read_aloud"),
    [(3.0, ""), (0.1, "The first sentence.")],
    ids=["in the first sentence", "in the second sentence"],
)
# MARK-AC28, FIND-AC3, AC 6
def test_an_answer_cut_short_is_kept_with_the_sentences_sent_whole(
    first_seconds: float, read_aloud: str
) -> None:
    async def run() -> None:
        clock = SteppingClock()
        voice = LongerAfterTheFirst()
        claude = FakeClaude(
            words("Noon."),
            words(SENTENCES),
            words("Short."),
            reading_reply(found(1, 2), found(2, 2, kind="interrupted")),
        )
        async with gateway(claude, voice=voice, clock=clock.monotonic) as rig:
            await turn(rig, "First?")
            voice.seconds = first_seconds
            before = len(rig.device.sent_audio)
            # The audio that is sent whole before the sentence that is cut short.
            whole = len(tone("", first_seconds)) if read_aloud else 0
            await answer_started(rig, "Second?")
            await wait_until(lambda: len(rig.device.sent_audio) > before + whole)

            await wake_word(rig, "reported")
            await finish(rig, rig.device.events.count("RUN_END"))
            await noted(3)

            await quiet_time_passes(rig, clock)
            await wait_until(lambda: len(AnswerStore(Settings()).with_findings()) == 2)

    asyncio.run(run())

    kept = {one.answer: one.spoken for one in AnswerStore(Settings()).with_findings()}
    assert kept == {"Noon.": "Noon.", SENTENCES: read_aloud}


# FIND-AC3, AC 4, AC 5, AC 6, AC 9, AC 10
@pytest.mark.parametrize("every_tool_call", [True, False], ids=["all known", "not all known"])
def test_only_the_answer_with_a_finding_is_kept(
    every_tool_call: bool, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    # Of these findings only the last is one to keep (READ-B15 to READ-B18).
    reading_of_three = reading_reply(
        found(1, 9),  # no such exchange
        found(3, 2),  # the sign does not come after the answer
        found(1, 2, kind="shrugged"),  # a kind on no list
        found(1, 2, reasons=["rude"]),  # a reason on no list
        found(1, 1, kind="interrupted"),  # that answer was not interrupted
        found(2, 3, kind="thanked", reasons=["not_helpful"]),
    )
    reply = Reply(
        text="The long quokka text of the reply.",
        spoken=SAID,
        model_calls=(ModelCall("claude-brain-model", 100, 20, 0, 1),),
        tool_calls=(ToolCall("look_up", {"what": "quokka"}, "At nine.", False, 0, 1),),
        every_tool_call=every_tool_call,
    )
    started = utc_now()

    async def run() -> None:
        clock = SteppingClock()
        claude = FakeClaude(words("Noon."), HAND_OVER, words("One."), reading_of_three)
        async with gateway(claude, clock=clock.monotonic) as rig:
            await turn(rig, "First?")
            await turn(rig, "When does it open?")
            await turn(rig, "Thanks, and the time?")
            await noted(3)

            await quiet_time_passes(rig, clock)
            await wait_until(lambda: AnswerStore(Settings()).with_findings())

    with serving(Recording(reply)):
        asyncio.run(run())

    [kept] = AnswerStore(Settings()).with_findings()
    assert kept_files() == [kept.id]
    assert (kept.question, kept.answer, kept.spoken) == ("When does it open?", SAID, SAID)
    assert kept.way_in is WayIn.SPEAKER
    assert kept.chat is None
    assert started <= kept.asked_at <= utc_now()
    assert [(one.question, one.answer) for one in kept.earlier] == [("First?", "Noon.")]
    if every_tool_call:
        assert kept.tool_calls is not None
        assert [(call.name, call.result) for call in kept.tool_calls] == [
            ("ask_smart_agent", reply.text),
            ("look_up", "At nine."),
        ]
    else:
        assert kept.tool_calls is None
    assert "voice-agent" in kept.prompts
    assert kept.models == [Settings().llm_model, "claude-brain-model"]
    finding = kept.finding
    assert finding is not None
    assert (finding.verdict, finding.kind) == (Verdict.BAD, SignKind.THANKED)
    assert (finding.reasons, finding.sentence) == ([Reason.NOT_HELPFUL], SENTENCE)

    [entry] = [one for one in journal() if one.reading]
    assert entry.usage
    above_debug = "\n".join(r.getMessage() for r in caplog.records if r.levelno > logging.DEBUG)
    for said in ("When does it open?", "Thanks, and the time?", SAID, SENTENCE):
        assert said not in above_debug


@pytest.mark.parametrize("traced", [True, False], ids=["with the key", "without"])
# MARK-AC29
def test_a_spoken_answer_with_a_finding_holds_the_trace_of_its_turn(
    traced: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    exporter = InMemorySpanExporter()
    if traced:
        monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)
        monkeypatch.setattr(tracing, "make_exporter", lambda settings: exporter)
    brain = Recording(Reply(text="At nine.", spoken=SAID))

    async def run() -> None:
        clock = SteppingClock()
        claude = FakeClaude(
            words("Noon."),
            HAND_OVER,
            words("One."),
            reading_reply(found(1, 2), found(2, 3, kind="thanked", verdict="good")),
        )
        async with gateway(claude, clock=clock.monotonic) as rig:
            await turn(rig, "First?")
            await turn(rig, "When does it open?")
            await turn(rig, "Thanks, and the time?")
            await noted(3)

            await quiet_time_passes(rig, clock)
            await wait_until(lambda: len(AnswerStore(Settings()).with_findings()) == 2)

    with serving(brain):
        asyncio.run(run())

    turns = {
        span.attributes["input.value"]: f"{span.context.trace_id:032x}"
        for span in exporter.get_finished_spans()
        if span.name == "turn" and span.context and span.attributes
    }
    kept = {one.question: one.trace_id for one in AnswerStore(Settings()).with_findings()}
    asked = ("First?", "When does it open?")
    assert kept == {question: turns[question] if traced else None for question in asked}


# READ-AC11, AC 8
def test_a_question_is_answered_while_a_reading_waits_and_a_stop_does_not_wait() -> None:
    async def run() -> None:
        clock = SteppingClock()
        claude = FakeClaude(
            words("Noon."), words("Still noon."), words("One."), reading_reply(found(1, 2))
        )
        held = Held(claude)
        hold = claude.on_call

        def hold_the_reading() -> None:
            if str(claude.requests[-1]["messages"][0]["content"]).startswith('{"exchanges"'):
                hold()

        claude.on_call = hold_the_reading
        async with gateway(claude, clock=clock.monotonic) as rig:
            await turn(rig, "First?")
            await turn(rig, "Second?")
            await noted(2)
            await quiet_time_passes(rig, clock)
            await held.call(0)

            await turn(rig, "Third?")
            assert claude.requests[-1]["messages"][-1]["content"] == "Third?"

            async with asyncio.timeout(2):
                await rig.service.close()
            held.release(0)
            await asyncio.sleep(0.05)  # the late reply arrives

    asyncio.run(run())

    assert kept_files() == []


# READ-AC15, AC 11
def test_with_no_answers_kept_no_conversation_is_read(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")

    async def run() -> None:
        clock = SteppingClock()
        claude = FakeClaude(words("Noon."), words("Still noon."))
        async with gateway(claude, clock=clock.monotonic) as rig:
            await turn(rig, "First?")
            await turn(rig, "Second?")
            await noted(2)
            await quiet_time_passes(rig, clock)
            await asyncio.sleep(0.05)

        assert len(claude.requests) == 2

    asyncio.run(run())


def keep_answer(*, days_old: int, finding: bool, marked: bool = False) -> str:
    """Keep an answer of a chat from that many days ago, its finding as old."""
    at = utc_now() - timedelta(days=days_old)
    store = AnswerStore(Settings(), now=lambda: at)
    details = details_of(
        asked_at=at,
        way_in=WayIn.TELEGRAM,
        question="A question?",
        earlier=(),
        tool_calls=(),
        model_calls=(),
    )
    kept = store.keep(details, answer="An answer.", chat="1")
    assert kept is not None
    if finding:
        read = Finding(
            verdict=Verdict.BAD,
            kind=SignKind.CORRECTED,
            reasons=[],
            sentence=SENTENCE,
            read_at=at,
        )
        store.add_finding(kept, read)
    if marked:
        store.mark(kept, Verdict.GOOD)
    return kept


# FIND-AC5, AC 7
def test_the_gateway_deletes_old_findings_and_no_other_answer(fakes: Fakes) -> None:
    old = keep_answer(days_old=31, finding=True)
    recent = keep_answer(days_old=29, finding=True)
    without = keep_answer(days_old=31, finding=False)

    async def run() -> None:
        async with running_gateway(fakes):
            assert old not in kept_files()

    asyncio.run(run())

    assert kept_files() == sorted([recent, without])


# FIND-AC5, AC 11
def test_a_start_with_no_answers_kept_deletes_the_unmarked_findings(
    fakes: Fakes, monkeypatch: pytest.MonkeyPatch
) -> None:
    keep_answer(days_old=0, finding=True)
    marked = keep_answer(days_old=0, finding=True, marked=True)
    without = keep_answer(days_old=0, finding=False)
    monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")

    async def run() -> None:
        async with running_gateway(fakes):
            pass

    asyncio.run(run())

    assert kept_files() == sorted([marked, without])
