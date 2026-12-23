"""Tests for `homespeaker voice-check`, as voice-turn.spec.md states it.

The command runs as a whole: the speech models are fakes, the model is replaced
at HTTP level and Phoenix by an exporter that keeps the spans.
"""

from __future__ import annotations

import json
import re
import wave
from collections.abc import Callable
from pathlib import Path

import pytest
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from homespeaker import agent, cli, tracing
from homespeaker.settings import Settings
from homespeaker.voice import check
from tests.fake_speech import FakeSynthesizer, FakeTranscriber, noise
from tests.test_agent import API_KEY, FakeClaude, words
from tests.test_tracing import PHOENIX_KEY, attributes, refused

QUESTION = "What time is it?"
RECORDING = noise(1.0)
STAGES = ["speech-to-text", "agent", "text-to-speech"]


class Synthesizer(FakeSynthesizer):
    async def close(self) -> None:
        pass


class BrokenTranscriber(FakeTranscriber):
    async def transcribe(self, pcm: bytes) -> str:
        raise RuntimeError(f"the model is gone: {self.text}")


class Voice:
    """The fakes behind one run of the command."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.transcriber: FakeTranscriber = FakeTranscriber(QUESTION)
        self.synthesizer = Synthesizer()
        self.claude = FakeClaude(words("It is noon."))
        self.exported = InMemorySpanExporter()
        monkeypatch.setattr(
            check, "load_speech_models", lambda settings: (self.transcriber, self.synthesizer)
        )
        monkeypatch.setattr(agent, "make_client", lambda settings: self.claude.client)
        monkeypatch.setattr(tracing, "make_exporter", lambda settings: self.exported)


@pytest.fixture
def voice(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Voice:
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    monkeypatch.setenv("SPEAKER_LOG_LEVEL", "WARNING")
    return Voice(monkeypatch)


def keep_traces(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)


def wav(path: Path, pcm: bytes = RECORDING, *, width: int = 2) -> Path:
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(width)
        out.setframerate(16_000)
        out.writeframes(pcm)
    return path


def voice_check(path: Path) -> int:
    return cli.main(["voice-check", str(path)])


def test_a_recording_is_transcribed_answered_and_timed(
    voice: Voice, clean_env: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # TURN-AC24, TURN-AC25, AC 10: no device setting is set.
    # AC 3: no Phoenix key is set, so nothing is sent.
    assert Settings().speaker_host is None
    assert Settings().speaker_api_key is None

    assert voice_check(wav(clean_env / "question.wav")) == cli.EXIT_OK

    out, err = capsys.readouterr()
    assert err == ""
    lines = out.splitlines()
    assert lines[:2] == [f"Transcript: {QUESTION}", "Answer: It is noon."]
    timed = [re.fullmatch(r"(.+): \d+\.\d\d s", line) for line in lines[2:]]
    assert [found[1] for found in timed if found] == STAGES
    assert len(lines) == 5
    assert voice.transcriber.heard == [RECORDING]
    assert voice.synthesizer.spoken == ["It is noon."]
    assert voice.exported.get_finished_spans() == ()


def test_the_audio_stays_in_memory_and_off_the_network(
    voice: Voice,
    clean_env: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # TURN-AC18, TURN-AC19, TURN-AC21, AC 1
    # TRACE-AC1, AC 3: `voice-check` is run at a terminal.
    keep_traces(monkeypatch)
    monkeypatch.setenv("SPEAKER_LOG_LEVEL", "DEBUG")
    recording = wav(clean_env / "question.wav")

    assert voice_check(recording) == cli.EXIT_OK

    piece = RECORDING[:64]
    written = [path for path in clean_env.rglob("*") if path.is_file() and path != recording]
    assert not [path for path in written if piece in path.read_bytes()]
    logged = capsys.readouterr().err
    assert logged  # DEBUG lines were written
    assert piece.hex() not in logged
    assert repr(piece)[2:-1] not in logged

    [request] = voice.claude.requests
    assert request["messages"] == [{"role": "user", "content": QUESTION}]
    spans = voice.exported.get_finished_spans()
    assert len({span.context.trace_id for span in spans if span.context}) == 1
    assert sorted(span.name for span in spans) == sorted(["turn", "model-call", *STAGES])
    [turn] = [span for span in spans if span.name == "turn"]
    assert attributes(turn)["input.value"] == QUESTION
    assert json.loads(attributes(turn)["metadata"])["source"] == "terminal"
    assert not [s for s in spans if piece.hex() in s.to_json() or "\\u00" in s.to_json()]


def test_the_trace_is_one_of_its_own_in_no_session(
    voice: Voice, clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # TRACE-AC10, AC 3
    keep_traces(monkeypatch)

    assert voice_check(wav(clean_env / "question.wav")) == cli.EXIT_OK

    spans = voice.exported.get_finished_spans()
    [turn] = [span for span in spans if span.name == "turn"]
    assert turn.parent is None
    assert not [span for span in spans if "session.id" in attributes(span)]


def test_a_recording_without_words_asks_nothing(
    voice: Voice,
    clean_env: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # TURN-AC22
    keep_traces(monkeypatch)
    voice.transcriber.text = ""

    assert voice_check(wav(clean_env / "question.wav")) == cli.EXIT_MODEL_FAILED

    out, err = capsys.readouterr()
    assert out == ""
    assert err.count("\n") == 1
    assert voice.claude.requests == []
    assert voice.exported.get_finished_spans() == ()


@pytest.mark.parametrize(
    "make",
    [
        lambda folder: folder / "missing.wav",
        lambda folder: folder,
        lambda folder: wav(folder / "8-bit.wav", width=1),
    ],
    ids=["missing", "unreadable", "unsupported"],
)
def test_a_file_that_is_no_recording_is_refused(
    voice: Voice,
    clean_env: Path,
    capsys: pytest.CaptureFixture[str],
    make: Callable[[Path], Path],
) -> None:
    assert voice_check(make(clean_env)) == cli.EXIT_BAD_SETTINGS

    out, err = capsys.readouterr()
    assert out == ""
    assert err.count("\n") == 1
    assert voice.claude.requests == []


def test_a_missing_claude_key_is_named(
    voice: Voice,
    clean_env: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY")

    assert voice_check(wav(clean_env / "question.wav")) == cli.EXIT_BAD_SETTINGS

    assert capsys.readouterr() == ("", "Missing setting: ANTHROPIC_API_KEY\n")
    assert voice.transcriber.heard == []


@pytest.mark.parametrize("stage", STAGES)
def test_a_failed_stage_is_one_line_and_traced_once_the_agent_was_asked(
    voice: Voice,
    clean_env: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    stage: str,
) -> None:
    # TURN-AC21
    keep_traces(monkeypatch)
    if stage == "speech-to-text":
        voice.transcriber = BrokenTranscriber(QUESTION)
    elif stage == "agent":
        voice.claude = FakeClaude(refused(f"no {API_KEY}"))
    else:
        voice.synthesizer.failure = RuntimeError("the voice is gone")

    assert voice_check(wav(clean_env / "question.wav")) == cli.EXIT_MODEL_FAILED

    err = capsys.readouterr().err
    assert err.startswith(f"{stage} failed: ")
    assert err.count("\n") == 1
    assert API_KEY not in err
    assert "gone" not in err

    ran = [] if stage == "speech-to-text" else STAGES[: STAGES.index(stage) + 1]
    spans = voice.exported.get_finished_spans()
    assert sorted(span.name for span in spans if span.name in STAGES) == sorted(ran)
    traced = [attributes(span) for span in spans if span.name == "turn"]
    assert [turn["input.value"] for turn in traced] == ([QUESTION] if ran else [])


@pytest.mark.parametrize("failing", [None, "agent", "text-to-speech"])
def test_the_result_is_printed_before_the_trace_is_sent(
    voice: Voice,
    clean_env: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    failing: str | None,
) -> None:
    # TURN-AC40
    keep_traces(monkeypatch)
    if failing == "agent":
        voice.claude = FakeClaude(refused("overloaded"))
    elif failing == "text-to-speech":
        voice.synthesizer.failure = RuntimeError("the voice is gone")
    printed: list[tuple[str, str]] = []

    def start_sending(settings: Settings) -> InMemorySpanExporter:
        written = capsys.readouterr()
        printed.append((written.out, written.err))
        return voice.exported

    monkeypatch.setattr(tracing, "make_exporter", start_sending)
    voice_check(wav(clean_env / "question.wav"))

    [(out, err)] = printed
    if failing is None:
        lines = out.splitlines()
        assert lines[1] == "Answer: It is noon."
        assert [line.split(":")[0] for line in lines[2:]] == STAGES
    else:
        assert err.startswith(f"{failing} failed: ")
