"""The real speech models: does speech-to-text write the place names the voice says?

Left out of the checks, as it needs the `speech` extra and the fetched models:

    uv sync --extra speech
    uv run python -m homespeaker.voice.models
    uv run pytest -m real_models
"""

from __future__ import annotations

import asyncio

import pytest

from homespeaker.settings import Settings
from homespeaker.trams.stops import fold
from homespeaker.voice.models import WHISPER, ensure_model, voice_file, voice_for
from homespeaker.voice.speech_to_text import PLACE_NAMES, make_transcriber, read_place_names
from homespeaker.voice.text_to_speech import PIPER, PiperSynthesizer

pytestmark = pytest.mark.real_models


async def _hear_back(names: list[str]) -> dict[str, str]:
    """What speech-to-text writes when the voice asks about each name."""
    settings = Settings()
    voice = ensure_model(settings.data_dir, voice_for(settings.language))
    transcriber = make_transcriber(
        ensure_model(settings.data_dir, WHISPER), language=settings.language
    )
    # Piper varies its speech at random; without that, each run says the same.
    steady = [*PIPER, "--noise-scale", "0", "--noise-w-scale", "0"]
    synthesizer = PiperSynthesizer(voice_file(voice, settings.language), command=steady)
    heard = {}
    try:
        for name in names:
            question = f"When is the next tram from {name}?"
            audio = b"".join([piece async for piece in synthesizer.speak(question)])
            heard[name] = await transcriber.transcribe(audio)
    finally:
        await transcriber.close()
        await synthesizer.close()
    return heard


def test_each_place_name_is_heard() -> None:
    heard = asyncio.run(_hear_back(read_place_names(PLACE_NAMES)))
    assert {name: text for name, text in heard.items() if fold(name) not in fold(text)} == {}
