"""The repository's list of place names that speech-to-text gets as hints."""

import asyncio
from pathlib import Path

import pytest

from homespeaker.settings import Language
from homespeaker.voice.speech_to_text import make_transcriber
from tests.fake_speech import fake_faster_whisper, speech

PLACE_NAMES = Path(__file__).parents[1] / "src" / "homespeaker" / "place_names.txt"


def test_the_repositorys_places_are_given_to_speech_to_text_as_hints(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # AC 13: one name per line; `#` comments and blank lines are not names.
    lines = (line.strip() for line in PLACE_NAMES.read_text(encoding="utf-8").splitlines())
    names = {line for line in lines if line and not line.startswith("#")}
    # AC 9
    assert names >= {"Wawel", "Rondo Mogilskie"}
    assert "Bronowice" not in names

    engine = fake_faster_whisper(monkeypatch)

    async def run() -> None:
        transcriber = make_transcriber(tmp_path, Language.EN)
        await transcriber.transcribe(speech(1))
        await transcriber.close()

    asyncio.run(run())

    assert {name for name in names if name in engine.asked["initial_prompt"]} == names
