"""Tests for how the speech models are fetched into the data folder (voice-gateway.spec.md)."""

from __future__ import annotations

import io
import sys
import types
import urllib.request
from pathlib import Path

import pytest

from homespeaker.settings import Language
from homespeaker.voice import models


class Response(io.BytesIO):
    """What `urlopen` returns: the body and its announced length."""

    def __init__(self, body: bytes, announced: int | None = None) -> None:
        super().__init__(body)
        self.headers = {"Content-Length": str(len(body) if announced is None else announced)}


def counting_model(calls: list[Path], *, version: str = "1", fail: bool = False) -> models.Model:
    def fetch(folder: Path) -> None:
        calls.append(folder)
        (folder / "weights").write_text("half" if fail else "whole")
        if fail:
            msg = "the network went away"
            raise OSError(msg)

    return models.Model(name="a-model", version=version, fetch=fetch)


# GATE-AC19
def test_a_missing_model_is_fetched_once_and_then_read_from_disk(tmp_path: Path) -> None:
    calls: list[Path] = []
    model = counting_model(calls)

    first = models.ensure_model(tmp_path, model)
    second = models.ensure_model(tmp_path, model)

    assert first == second == tmp_path / "models" / "a-model-1"
    assert (first / "weights").read_text() == "whole"
    assert len(calls) == 1
    # It was written somewhere else and renamed when whole.
    assert calls[0] != first


# GATE-AC19
def test_a_failed_download_is_never_read_as_a_model(tmp_path: Path) -> None:
    # What an interrupted run leaves behind.
    leftover = tmp_path / "models" / "a-model-1.abc.partial"
    leftover.mkdir(parents=True)
    calls: list[Path] = []

    with pytest.raises(models.ModelError) as raised:
        models.ensure_model(tmp_path, counting_model(calls, fail=True))

    assert "a-model" in str(raised.value)
    assert not (tmp_path / "models" / "a-model-1").exists()

    folder = models.ensure_model(tmp_path, counting_model(calls))
    assert (folder / "weights").read_text() == "whole"


# GATE-AC19
def test_a_new_version_takes_a_new_folder(tmp_path: Path) -> None:
    calls: list[Path] = []

    old = models.ensure_model(tmp_path, counting_model(calls, version="1"))
    new = models.ensure_model(tmp_path, counting_model(calls, version="2"))

    assert old != new
    assert len(calls) == 2


# GATE-AC19
def test_the_english_voice_is_downloaded_once_from_pinned_addresses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    addresses: list[str] = []

    def urlopen(address: str, **_kwargs: object) -> Response:
        addresses.append(address)
        return Response(b"voice data")

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)

    voice = models.voice_for(Language.EN)
    folder = models.ensure_model(tmp_path, voice)
    models.ensure_model(tmp_path, voice)

    assert sorted(path.name for path in folder.iterdir()) == [
        "en_US-ryan-low.onnx",
        "en_US-ryan-low.onnx.json",
    ]
    assert models.voice_file(folder, Language.EN) == folder / "en_US-ryan-low.onnx"
    assert len(addresses) == 2
    assert all(a.startswith("https://") and "/resolve/v1.0.0/" in a for a in addresses)


# GATE-AC19
def test_a_download_that_ends_early_is_not_kept(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        urllib.request, "urlopen", lambda *_a, **_k: Response(b"half", announced=100)
    )

    with pytest.raises(models.ModelError):
        models.ensure_model(tmp_path, models.voice_for(Language.EN))

    assert not list((tmp_path / "models").iterdir())


# GATE-AC19
def test_the_speech_to_text_model_uses_its_engines_downloader_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fetched: list[str] = []

    def download_model(size: str, output_dir: str) -> str:
        fetched.append(size)
        (Path(output_dir) / "model.bin").write_bytes(b"weights")
        return output_dir

    engine = types.ModuleType("faster_whisper")
    engine.download_model = download_model  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "faster_whisper", engine)

    folder = models.ensure_model(tmp_path, models.WHISPER)
    models.ensure_model(tmp_path, models.WHISPER)

    assert fetched == ["base.en"]
    assert (folder / "model.bin").is_file()
