"""Tests for speech-to-text and its place-name hints (voice-turn.spec.md).

The engine is a fake `faster_whisper`; the program's own transcriber runs.
"""

from __future__ import annotations

import asyncio
import wave
from pathlib import Path

import pytest

from homespeaker import agent, cli
from homespeaker.settings import Language, Settings
from homespeaker.voice.speech_to_text import PLACE_NAMES, load_transcriber
from tests.fake_device import SPOKEN, served
from tests.fake_speech import (
    FakeSynthesizer,
    FakeWhisper,
    fake_faster_whisper,
    fetched_models,
    speech,
    write_fake_piper,
)
from tests.test_agent import API_KEY, FakeClaude, words


@pytest.fixture
def engine(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> FakeWhisper:
    """Put a fake engine in place and run in an empty folder."""
    monkeypatch.chdir(tmp_path)
    return fake_faster_whisper(monkeypatch)


def transcribe(model: Path, names: Path = PLACE_NAMES) -> str:
    transcriber = load_transcriber(model, Language.EN, names)
    return asyncio.run(transcriber.transcribe(speech(1)))


def listed_names() -> list[str]:
    """The names of the repository's list, read by the test itself."""
    lines = PLACE_NAMES.read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.startswith("#")]


# TURN-AC16
def test_names_of_the_settings_are_hints_too(
    engine: FakeWhisper, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SPEAKER_PLACE_NAMES", " Nowy Kleparz, Wawel ,,")
    more = Settings().place_names
    transcriber = load_transcriber(tmp_path, Language.EN, more_names=more)
    asyncio.run(transcriber.transcribe(speech(1)))

    hints = engine.asked["hotwords"].split(", ")
    assert hints[:2] == ["Nowy Kleparz", "Wawel"]
    assert sorted(hints) == sorted({"Nowy Kleparz", *listed_names()})


# TURN-AC16, AC 13
def test_every_listed_name_is_a_hint(engine: FakeWhisper, tmp_path: Path) -> None:
    text = transcribe(tmp_path / "model")

    assert text == "When is the next tram from Wawel?"
    for name in listed_names():
        assert name in engine.asked["hotwords"]
    assert "#" not in engine.asked["hotwords"]
    assert engine.built["path"] == str(tmp_path / "model")
    assert engine.built["cpu_threads"] == 4
    assert engine.built["local_files_only"] is True
    # The settings the model was measured with: its speed and memory depend on them.
    assert engine.built["compute_type"] == "int8"
    assert engine.built["num_workers"] == 1
    assert engine.asked["condition_on_previous_text"] is False
    assert engine.asked["without_timestamps"] is True


# TURN-AC16, TURN-AC17, TURN-AC18, AC 13
def test_voice_check_hints_the_listed_names_and_speaks_english(
    engine: FakeWhisper,
    clean_env: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    data = clean_env / "data"
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(data))
    monkeypatch.setenv("SPEAKER_LANGUAGE", "en")
    monkeypatch.setenv("SPEAKER_LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    claude = FakeClaude(words("In 3 minutes."))
    monkeypatch.setattr(agent, "make_client", lambda settings: claude.client)
    fetched_models(data)
    write_fake_piper(clean_env, name="piper_tts")
    recording = clean_env / "question.wav"
    with wave.open(str(recording), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(16_000)
        out.writeframes(speech(1))

    assert cli.main(["voice-check", "question.wav"]) == cli.EXIT_OK

    assert engine.samples == 16_000
    for name in listed_names():
        assert name in engine.asked["hotwords"]
    assert engine.asked["language"] == "en"
    # The voice's process was started with the English voice and spoke the answer.
    [started] = (clean_env / "starts.txt").read_text(encoding="utf-8").splitlines()
    assert Path(started.split(" ", 1)[1]).name.startswith("en_US-")
    assert (clean_env / "lines.txt").read_text(encoding="utf-8") == "In 3 minutes.\n"
    # No file and no log line holds the recording's audio.
    piece = speech(0.002)
    written = [path for path in clean_env.rglob("*") if path.is_file() and path != recording]
    assert not [path for path in written if piece in path.read_bytes()]
    logged = capsys.readouterr().err
    assert logged  # DEBUG lines were written
    assert piece.hex() not in logged
    assert repr(piece)[2:-1] not in logged


def test_a_name_added_to_the_list_is_a_hint(engine: FakeWhisper, tmp_path: Path) -> None:
    names = tmp_path / "names.txt"
    names.write_text("# comment\n\nWawel\n  Nowy Kleparz  \n", encoding="utf-8")

    transcribe(tmp_path, names)

    assert engine.asked["hotwords"] == "Wawel, Nowy Kleparz"


def test_an_empty_list_gives_no_hints_and_a_missing_one_stops_the_start(
    engine: FakeWhisper, tmp_path: Path
) -> None:
    empty = tmp_path / "empty.txt"
    empty.write_text("# nothing yet\n", encoding="utf-8")

    transcribe(tmp_path, empty)
    assert engine.asked["hotwords"] is None

    with pytest.raises(FileNotFoundError):
        load_transcriber(tmp_path, Language.EN, tmp_path / "no-such-file.txt")


def test_the_audio_is_passed_from_memory_and_no_file_is_written(
    engine: FakeWhisper, tmp_path: Path
) -> None:
    transcribe(tmp_path)

    assert engine.samples == 16_000
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("written", ["", "  ", " ...", "[BLANK_AUDIO]", "(coughs) *music* ♪"])
def test_a_transcript_without_a_word_counts_as_no_words(
    engine: FakeWhisper, tmp_path: Path, written: str
) -> None:
    engine.text = written

    assert transcribe(tmp_path) == ""


# TURN-AC4
@pytest.mark.parametrize("written", [" [BLANK_AUDIO]", " (coughs) *music* ♪"])
def test_a_turn_from_which_only_sound_labels_are_written_gets_no_answer(
    engine: FakeWhisper, clean_env: Path, monkeypatch: pytest.MonkeyPatch, written: str
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    engine.text = written
    claude = FakeClaude()
    transcriber = load_transcriber(clean_env / "model", Language.EN)

    async def run() -> None:
        async with served(claude, transcriber=transcriber, synthesizer=FakeSynthesizer()) as (
            device,
            _service,
        ):
            await device.wake()
            await device.send_speech(SPOKEN)
            await device.turns_ended()

            assert engine.samples > 0  # the recording was transcribed
            assert device.events == ["RUN_START", "STT_VAD_END", "RUN_END"]
            assert device.sent_audio == b""

    asyncio.run(run())

    assert claude.requests == []


def test_a_transcript_with_a_number_beside_a_label_has_words(
    engine: FakeWhisper, tmp_path: Path
) -> None:
    engine.text = " (coughs) 52?"

    assert transcribe(tmp_path) == "(coughs) 52?"
