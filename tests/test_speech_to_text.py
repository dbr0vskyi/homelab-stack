"""Tests for speech-to-text and its place-name hints (voice-turn.spec.md)."""

from __future__ import annotations

import asyncio
import sys
import types
import wave
from collections.abc import Iterator, Sized
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from homespeaker import cli
from homespeaker.settings import Language
from homespeaker.voice.models import WHISPER, voice_for
from homespeaker.voice.speech_to_text import PLACE_NAMES, load_transcriber
from tests.fake_speech import speech


@dataclass
class Segment:
    text: str


@dataclass
class Engine:
    """What the fake engine was given, and what it writes."""

    text: str = " When is the next tram from Salwator?"
    built: dict[str, Any] = field(default_factory=dict)
    asked: dict[str, Any] = field(default_factory=dict)
    samples: int = 0


@pytest.fixture
def engine(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Engine:
    """Put a fake `faster_whisper` in place and run in an empty folder."""
    state = Engine()

    class WhisperModel:
        def __init__(self, path: str, **options: object) -> None:
            state.built = {"path": path, **options}

        def transcribe(self, audio: Sized, **options: object) -> tuple[Iterator[Segment], None]:
            state.asked = options
            state.samples = len(audio)
            return iter([Segment(state.text)]), None

    module = types.ModuleType("faster_whisper")
    module.WhisperModel = WhisperModel  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "faster_whisper", module)
    monkeypatch.chdir(tmp_path)
    return state


def transcribe(model: Path, names: Path = PLACE_NAMES) -> str:
    transcriber = load_transcriber(model, Language.EN, names)
    return asyncio.run(transcriber.transcribe(speech(1)))


# TURN-AC16, TURN-AC17, AC 13
def test_every_listed_name_is_a_hint_and_the_language_is_english(
    engine: Engine, tmp_path: Path
) -> None:
    text = transcribe(tmp_path / "model")

    assert text == "When is the next tram from Salwator?"
    for name in ("Salwator", "Rondo Mogilskie", "Bronowice"):
        assert name in engine.asked["hotwords"]
    assert "#" not in engine.asked["hotwords"]
    assert engine.asked["language"] == "en"
    assert engine.built["path"] == str(tmp_path / "model")
    assert engine.built["cpu_threads"] == 4
    assert engine.built["local_files_only"] is True
    # The settings the model was measured with: its speed and memory depend on them.
    assert engine.built["compute_type"] == "int8"
    assert engine.built["num_workers"] == 1
    assert engine.asked["condition_on_previous_text"] is False
    assert engine.asked["without_timestamps"] is True


# TURN-AC16, AC 13
def test_voice_check_gives_speech_to_text_the_listed_names(
    engine: Engine, clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = clean_env / "data"
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(data))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-real-key")
    # A model folder that is there counts as fetched, so nothing is downloaded.
    for model in (WHISPER, voice_for(Language.EN)):
        (data / "models" / f"{model.name}-{model.version}").mkdir(parents=True)
    with wave.open(str(clean_env / "question.wav"), "wb") as recording:
        recording.setnchannels(1)
        recording.setsampwidth(2)
        recording.setframerate(16_000)
        recording.writeframes(speech(1))
    # No words, so the run ends before the agent and the voice.
    engine.text = ""

    assert cli.main(["voice-check", "question.wav"]) == cli.EXIT_MODEL_FAILED

    assert engine.samples == 16_000
    for name in ("Salwator", "Rondo Mogilskie", "Bronowice"):
        assert name in engine.asked["hotwords"]


# TURN-AC16
def test_a_name_added_to_the_list_is_a_hint(engine: Engine, tmp_path: Path) -> None:
    names = tmp_path / "names.txt"
    names.write_text("# comment\n\nSalwator\n  Nowy Kleparz  \n", encoding="utf-8")

    transcribe(tmp_path, names)

    assert engine.asked["hotwords"] == "Salwator, Nowy Kleparz"


def test_an_empty_list_gives_no_hints_and_a_missing_one_stops_the_start(
    engine: Engine, tmp_path: Path
) -> None:
    empty = tmp_path / "empty.txt"
    empty.write_text("# nothing yet\n", encoding="utf-8")

    transcribe(tmp_path, empty)
    assert engine.asked["hotwords"] is None

    with pytest.raises(FileNotFoundError):
        load_transcriber(tmp_path, Language.EN, tmp_path / "no-such-file.txt")


# TURN-AC18
def test_the_audio_is_passed_from_memory_and_no_file_is_written(
    engine: Engine, tmp_path: Path
) -> None:
    transcribe(tmp_path)

    assert engine.samples == 16_000
    assert list(tmp_path.iterdir()) == []


# TURN-AC4
@pytest.mark.parametrize("written", ["", "  ", " ...", "[BLANK_AUDIO]", "(coughs) *music* ♪"])
def test_a_transcript_without_a_word_counts_as_no_words(
    engine: Engine, tmp_path: Path, written: str
) -> None:
    engine.text = written

    assert transcribe(tmp_path) == ""


# TURN-AC4
def test_a_transcript_with_a_number_beside_a_label_has_words(
    engine: Engine, tmp_path: Path
) -> None:
    engine.text = " (coughs) 52?"

    assert transcribe(tmp_path) == "(coughs) 52?"
