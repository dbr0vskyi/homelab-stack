"""Audio and transcripts stay private, as voice-turn.spec.md states it."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from loguru import logger
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from homespeaker import tracing
from homespeaker.logs import configure_logging, forward_loguru
from tests.fake_device import QUESTION, SPOKEN, gateway, wait_until
from tests.fake_speech import FakeTranscriber, speech
from tests.test_agent import API_KEY, FakeClaude, words
from tests.test_tracing import PHOENIX_KEY, attributes, refused

# 64 bytes of the question's audio, to look for wherever it must not be.
PIECE = speech(0.002)


@pytest.fixture(autouse=True)
def settings(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)


def test_no_audio_of_the_question_leaves_the_memory(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # TURN-AC18, TURN-AC19, AC 6, AC 12
    monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)
    exporter = InMemorySpanExporter()
    monkeypatch.setattr(tracing, "make_exporter", lambda settings: exporter)
    configure_logging("DEBUG")
    forward_loguru()

    async def run() -> bytes:
        async with gateway(FakeClaude(words("It is noon."))) as rig:
            await rig.ask(SPOKEN)
            await rig.device.turns_ended()
            logger.debug("a library's line about {}", PIECE)
            await wait_until(exporter.get_finished_spans)
            return rig.device.sent_audio

    sent = asyncio.run(run())

    assert PIECE not in sent
    written = [path for path in clean_env.rglob("*") if path.is_file()]
    assert not [path for path in written if PIECE in path.read_bytes()]
    logged = capsys.readouterr().err
    # The library's lines are there, without what they carried.
    assert "aioesphomeapi" in logged
    assert "a library's line" in logged
    assert PIECE.hex() not in logged
    assert repr(PIECE)[2:-1] not in logged
    assert "\\x00" not in logged
    spans = exporter.get_finished_spans()
    [turn] = [span for span in spans if span.name == "turn"]
    assert attributes(turn)["input.value"] == QUESTION
    assert not [s for s in spans if PIECE.hex() in s.to_json() or "\\u00" in s.to_json()]


class Quoting(FakeTranscriber):
    async def transcribe(self, pcm: bytes) -> str:
        raise RuntimeError(QUESTION)


@pytest.mark.parametrize("failing", ["nothing", "speech-to-text", "model call", "text-to-speech"])
def test_no_line_above_debug_quotes_the_transcript(
    failing: str, capsys: pytest.CaptureFixture[str]
) -> None:
    # TURN-AC20, AC 7, AC 12
    configure_logging("INFO")
    forward_loguru()
    answer = words("It is a quokka.")
    reply = refused(f"cannot read {QUESTION}") if failing == "model call" else answer
    claude = FakeClaude(reply, answer)

    async def run() -> None:
        transcriber = Quoting(QUESTION) if failing == "speech-to-text" else None
        async with gateway(claude, transcriber=transcriber) as rig:
            if failing == "text-to-speech":
                rig.voice.fail_on = "quokka"
            await rig.ask()
            await rig.device.turns_ended()
            if failing == "nothing":  # the first exchange now goes with a second question
                await rig.ask()
                await rig.device.turns_ended(2)
                assert len(claude.requests[1]["messages"]) == 3

    asyncio.run(run())

    logged = capsys.readouterr().err
    assert "quokka" not in logged
    assert "Zanzibar" not in logged
    assert "next tram" not in logged
    assert ("WARNING" in logged) == (failing != "nothing")
