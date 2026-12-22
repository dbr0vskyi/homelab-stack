"""The speech models on disk, fetched once (GATE-B19).

Each model has a folder of its own, `<SPEAKER_DATA_DIR>/models/<name>-<version>/`.
A folder that is there is whole: a download goes into a temporary folder beside
it, which is renamed only when every file has arrived. So a new version is a new
folder, and `python -m homespeaker.voice.models` fetches whatever is missing.

The speech detector needs nothing here: its model comes inside Pipecat.
"""

from __future__ import annotations

import logging
import shutil
import tempfile
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from homespeaker.logs import configure_logging
from homespeaker.settings import Language, Settings

log = logging.getLogger(__name__)


class ModelError(Exception):
    """A model that could not be fetched. The message is one line."""


@dataclass(frozen=True)
class Model:
    """A model's name, its version, and how its files get into an empty folder."""

    name: str
    version: str
    fetch: Callable[[Path], None]


_VOICE_NAMES = {Language.EN: "en_US-ryan-low"}
# A tag of the voices' repository, so that the files never change under us.
_VOICE_ADDRESS = "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/en/en_US/ryan/low/"


def _download(address: str, target: Path) -> None:
    """Fetch one file and check that all of it arrived."""
    # The address is one of the https constants above, never input.
    with urllib.request.urlopen(address, timeout=60) as response:  # noqa: S310
        announced = response.headers["Content-Length"]
        with target.open("wb") as out:
            shutil.copyfileobj(response, out)
    # A connection that closes early ends the read without an error.
    if announced is not None and target.stat().st_size != int(announced):
        msg = "the download ended early"
        raise OSError(msg)


def _fetch_voice(folder: Path) -> None:
    for suffix in (".onnx", ".onnx.json"):
        file = _VOICE_NAMES[Language.EN] + suffix
        _download(_VOICE_ADDRESS + file, folder / file)


def _fetch_whisper(folder: Path) -> None:
    # Imported here: the engine is part of the optional `speech` extra.
    from faster_whisper import download_model

    download_model("base.en", output_dir=str(folder))


WHISPER = Model(name="faster-whisper-base.en", version="1", fetch=_fetch_whisper)
_VOICES = {Language.EN: Model(name="piper-en_US-ryan-low", version="v1.0.0", fetch=_fetch_voice)}


def voice_for(language: Language) -> Model:
    """The Piper voice that speaks `language` (TURN-B17)."""
    return _VOICES[language]


def voice_file(folder: Path, language: Language) -> Path:
    """The voice's model file in its folder; Piper finds the `.json` beside it."""
    return folder / f"{_VOICE_NAMES[language]}.onnx"


def ensure_model(data_dir: Path, model: Model) -> Path:
    """The model's folder, fetching the model first when it is not there."""
    target = data_dir / "models" / f"{model.name}-{model.version}"
    if target.is_dir():
        return target

    log.info("fetching the model %s", model.name)
    partial: Path | None = None
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        # A name of its own: two programs may fetch at the same time.
        partial = Path(
            tempfile.mkdtemp(dir=target.parent, prefix=f"{target.name}.", suffix=".partial")
        )
        model.fetch(partial)
        partial.rename(target)
    except Exception as error:
        # The other program got there first: its folder is whole.
        if not target.is_dir():
            msg = f"cannot fetch the model {model.name}: {type(error).__name__}"
            raise ModelError(msg) from error
    finally:
        if partial is not None:
            shutil.rmtree(partial, ignore_errors=True)
    return target


def main() -> None:
    """Fetch every model that is missing."""
    settings = Settings()
    configure_logging(settings.log_level)
    for model in (WHISPER, voice_for(settings.language)):
        ensure_model(settings.data_dir, model)


if __name__ == "__main__":
    main()
