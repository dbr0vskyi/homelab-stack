"""Tests for speech-to-text and its place-name hints (voice-turn.spec.md).

The engine is a fake `faster_whisper`; the program's own transcriber runs.
"""

from __future__ import annotations

import asyncio
import logging
import os
import sys
import time
import wave
from collections.abc import Awaitable, Callable
from pathlib import Path

import pytest

from homespeaker import agent, cli
from homespeaker.settings import Language, Settings
from homespeaker.voice.speech_to_text import (
    PLACE_NAMES,
    SpeechToTextError,
    WhisperTranscriber,
    make_transcriber,
)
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
    return use(make_transcriber(model, Language.EN, names), lambda made: made.transcribe(speech(1)))


def use[T](
    transcriber: WhisperTranscriber, work: Callable[[WhisperTranscriber], Awaitable[T]]
) -> T:
    async def run() -> T:
        try:
            return await work(transcriber)
        finally:
            await transcriber.close()

    return asyncio.run(run())


def listed_names() -> list[str]:
    """The names of the repository's list, read by the test itself."""
    lines = PLACE_NAMES.read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.startswith("#")]


# TURN-AC16, TURN-AC36, TURN-AC37, AC 8
def test_names_of_the_settings_are_hints_too(
    engine: FakeWhisper, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SPEAKER_PLACE_NAMES", " Nowy Kleparz, Wawel ,,")
    more = Settings().place_names
    use(
        make_transcriber(tmp_path, Language.EN, more_names=more),
        lambda made: made.transcribe(speech(1)),
    )

    # The names of the settings first, and none twice.
    others = [name for name in listed_names() if name != "Wawel"]
    hinted = ", ".join(["Nowy Kleparz", "Wawel", *others])
    assert engine.asked["initial_prompt"] == f"When is the next tram? Tram 8 leaves {hinted}."


# TURN-AC16, AC 13
def test_every_listed_name_is_a_hint(engine: FakeWhisper, tmp_path: Path) -> None:
    text = transcribe(tmp_path / "model")

    assert text == "When is the next tram from Wawel?"
    for name in listed_names():
        assert name in engine.asked["initial_prompt"]
    assert "#" not in engine.asked["initial_prompt"]
    [built] = engine.builds
    assert built["path"] == str(tmp_path / "model")
    assert built["cpu_threads"] == 2
    assert built["local_files_only"] is True
    # The settings the model was measured with: its speed and memory depend on them.
    assert built["compute_type"] == "int8"
    assert built["num_workers"] == 1
    assert engine.asked["condition_on_previous_text"] is False
    assert engine.asked["without_timestamps"] is True
    assert engine.asked["temperature"] == 0.0
    assert engine.asked["max_new_tokens"] == 120


# TURN-AC16, TURN-AC17, TURN-AC18, TURN-AC35, TURN-AC36, AC 8, AC 13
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
    monkeypatch.setenv("SPEAKER_PLACE_NAMES", "Nowy Kleparz")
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

    assert engine.asked["samples"] == 16_000
    hinted = ", ".join(["Nowy Kleparz", *listed_names()])
    assert engine.asked["initial_prompt"] == f"When is the next tram? Tram 8 leaves {hinted}."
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


# TURN-AC35, TURN-AC36, AC 8: the list alone, in its order.
def test_a_name_added_to_the_list_is_a_hint(engine: FakeWhisper, tmp_path: Path) -> None:
    names = tmp_path / "names.txt"
    names.write_text("# comment\n\nWawel\n  Nowy Kleparz  \n", encoding="utf-8")

    transcribe(tmp_path, names)

    assert engine.asked["initial_prompt"] == (
        "When is the next tram? Tram 8 leaves Wawel, Nowy Kleparz."
    )


@pytest.mark.parametrize(
    ("more_names", "listed", "hinted"),
    [
        ((), "Wierzbowa\n", "Wierzbowa"),
        (("Wierzbowa", "Brzezina"), "# nothing yet\n", "Wierzbowa, Brzezina"),
        (("wierzbowa",), "Wierzbowa\n", "wierzbowa, Wierzbowa"),
    ],
    ids=["one name", "the settings' names only", "written in another way"],
)
# TURN-AC35, TURN-AC36, TURN-AC37, AC 8
def test_the_hint_lists_the_names_after_the_question(
    engine: FakeWhisper,
    tmp_path: Path,
    more_names: tuple[str, ...],
    listed: str,
    hinted: str,
) -> None:
    names = tmp_path / "names.txt"
    names.write_text(listed, encoding="utf-8")

    use(
        make_transcriber(tmp_path, Language.EN, names, more_names),
        lambda made: made.transcribe(speech(1)),
    )

    assert engine.asked["initial_prompt"] == f"When is the next tram? Tram 8 leaves {hinted}."


# TURN-AC38, AC 8
def test_an_empty_list_gives_no_hints_and_a_missing_one_stops_the_start(
    engine: FakeWhisper, tmp_path: Path
) -> None:
    empty = tmp_path / "empty.txt"
    empty.write_text("# nothing yet\n", encoding="utf-8")

    transcribe(tmp_path, empty)
    assert engine.asked["initial_prompt"] is None

    with pytest.raises(FileNotFoundError):
        make_transcriber(tmp_path, Language.EN, tmp_path / "no-such-file.txt")


def test_the_audio_is_passed_from_memory_and_no_file_is_written(
    engine: FakeWhisper, tmp_path: Path
) -> None:
    transcribe(tmp_path)

    assert engine.asked["samples"] == 16_000
    assert engine.asked["loudest"] == pytest.approx(20_000 / 32_768)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("written", ["", "  ", " ...", "[BLANK_AUDIO]", "(coughs) *music* ♪"])
# TURN-AC43
def test_a_transcript_without_a_word_counts_as_no_words(
    engine: FakeWhisper, tmp_path: Path, written: str
) -> None:
    engine.answer(written)

    assert transcribe(tmp_path) == ""


@pytest.mark.parametrize("written", ["(laughs) 17?", "[door] a *music*"])
# TURN-AC43
def test_a_word_beside_sound_labels_keeps_the_whole_text(
    engine: FakeWhisper, tmp_path: Path, written: str
) -> None:
    engine.answer(written)

    assert transcribe(tmp_path) == written


# TURN-AC4
@pytest.mark.parametrize("written", [" [BLANK_AUDIO]", " (coughs) *music* ♪"])
def test_a_turn_from_which_only_sound_labels_are_written_gets_no_answer(
    engine: FakeWhisper, clean_env: Path, monkeypatch: pytest.MonkeyPatch, written: str
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    engine.answer(written)
    claude = FakeClaude()
    transcriber = make_transcriber(clean_env / "model", Language.EN)

    async def run() -> None:
        async with served(claude, transcriber=transcriber, synthesizer=FakeSynthesizer()) as (
            device,
            _service,
        ):
            await device.wake()
            await device.send_speech(SPOKEN)
            await device.turns_ended()

            assert engine.asked["samples"] > 0  # the recording was transcribed
            assert device.events == ["RUN_START", "STT_VAD_END", "RUN_END"]
            assert device.sent_audio == b""
        await transcriber.close()

    asyncio.run(run())

    assert claude.requests == []


def test_a_transcript_with_a_number_beside_a_label_has_words(
    engine: FakeWhisper, tmp_path: Path
) -> None:
    engine.answer(" (coughs) 52?")

    assert transcribe(tmp_path) == "(coughs) 52?"


@pytest.mark.parametrize(("seconds", "frames"), [(1, 750), (2.6, 900), (15, 2_150), (26, 3_000)])
def test_the_model_reads_the_recording_and_six_seconds_more(
    engine: FakeWhisper, tmp_path: Path, seconds: float, frames: int
) -> None:
    made = make_transcriber(tmp_path, Language.EN)
    use(made, lambda transcriber: transcriber.transcribe(speech(seconds)))

    assert engine.asked["frames"] == frames


# TURN-AC29
@pytest.mark.parametrize(("nobody_spoke", "words"), [(0.07, "Tram 8 leaves."), (0.62, "")])
def test_words_that_the_model_made_up_from_noise_are_dropped(
    engine: FakeWhisper, tmp_path: Path, nobody_spoke: float, words: str
) -> None:
    engine.answer(" Tram 8 leaves.", no_speech_prob=nobody_spoke)

    assert transcribe(tmp_path) == words


# TURN-AC28
@pytest.mark.parametrize("trouble", ["hang", "die"])
def test_a_stuck_or_dead_process_is_replaced_before_the_next_recording(
    engine: FakeWhisper, tmp_path: Path, trouble: str
) -> None:
    async def work(transcriber: WhisperTranscriber) -> str:
        await transcriber.start()
        engine.answer(trouble)
        started = time.monotonic()
        with pytest.raises(SpeechToTextError):
            await transcriber.transcribe(speech(1))
        assert time.monotonic() - started < 5
        # The new process loads the model with nothing asked of it.
        while len(engine.builds) < 2:
            await asyncio.sleep(0.02)
        engine.answer(" What time is it?")
        return await transcriber.transcribe(speech(1))

    config = make_transcriber(tmp_path, Language.EN).config
    text = use(WhisperTranscriber(config, recording_seconds=1), work)

    assert text == "What time is it?"
    first, second = (build["pid"] for build in engine.builds)
    assert len({first, second, os.getpid()}) == 3


def test_the_reply_to_a_cancelled_recording_is_not_taken_for_the_next(
    engine: FakeWhisper, tmp_path: Path
) -> None:
    async def work(transcriber: WhisperTranscriber) -> str:
        await transcriber.start()
        old = asyncio.create_task(transcriber.transcribe(speech(1)))
        await asyncio.sleep(0)
        old.cancel()
        while not (engine.folder / "asked.json").exists():
            await asyncio.sleep(0.01)
        engine.answer(" The next one.")
        return await transcriber.transcribe(speech(2))

    assert use(make_transcriber(tmp_path, Language.EN), work) == "The next one."
    assert len(engine.builds) == 1


def test_an_engine_that_cannot_load_is_an_error(tmp_path: Path, clean_env: Path) -> None:
    # Without the `speech` extra there is no engine to import.
    with pytest.raises(SpeechToTextError, match="ended with code"):
        use(
            WhisperTranscriber(
                make_transcriber(tmp_path, Language.EN).config,
                command=[sys.executable, "-c", "raise SystemExit(1)"],
            ),
            lambda made: made.start(),
        )


# TURN-AC20
def test_what_the_process_prints_is_logged_at_debug_only(
    engine: FakeWhisper, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    engine.answer(" What time is it?")

    assert transcribe(tmp_path) == "What time is it?"

    quoting = [record for record in caplog.records if "What time" in record.getMessage()]
    assert quoting
    assert {record.levelname for record in quoting} == {"DEBUG"}
