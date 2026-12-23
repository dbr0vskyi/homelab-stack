"""Shared test fixtures."""

from __future__ import annotations

import logging
import urllib.request
from collections.abc import Iterator
from pathlib import Path
from typing import NoReturn

import pytest

from homespeaker.settings import Settings
from homespeaker.unanswered import Notes
from homespeaker.weather.forecast import KeptAnswers

REPO_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def noting() -> None:
    """Request this to keep the noting of questions as it is (see `no_noting`)."""


@pytest.fixture(autouse=True)
def no_noting(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """Note no question, unless the test requests `noting`.

    Noting an answered question makes a second model call and may send a message
    about cases, which the tests of the gateway and the bot do not expect.
    """
    if "noting" in request.fixturenames:
        return

    async def nothing(*_args: object) -> None:
        pass

    monkeypatch.setattr(Notes, "note", nothing)
    monkeypatch.setattr(Notes, "note_message", nothing)
    # The brain notes late results with a client of its own, which would call the API.
    monkeypatch.setattr(Notes, "note_late", nothing)


@pytest.fixture(autouse=True)
def no_web(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make every web fetch fail unless the test gives a fake feed (DEV-B7).

    pytest-socket already blocks connections, but code that treats a network
    error as "feed unavailable" would swallow its error. An `AssertionError`
    is not a network error, so it still fails the test.
    """

    def refuse(*_args: object, **_kwargs: object) -> NoReturn:
        msg = "a test tried to fetch from the web without a fake feed"
        raise AssertionError(msg)

    monkeypatch.setattr(urllib.request, "urlopen", refuse)
    monkeypatch.setattr("homespeaker.trams.web.look_up", refuse)


@pytest.fixture(autouse=True)
def nothing_kept(monkeypatch: pytest.MonkeyPatch) -> None:
    """Give each test an empty weather memory, so no answer passes between tests."""
    monkeypatch.setattr("homespeaker.weather.forecast.KEPT", KeptAnswers())


@pytest.fixture(autouse=True)
def restore_logging() -> Iterator[None]:
    """Put logging back after each test.

    A command configures logging for the whole process: the root logger's level
    and handlers and the log record factory. Without this, one test's log level
    would still be in force in the next.
    """
    root = logging.getLogger()
    level, handlers, factory = root.level, list(root.handlers), logging.getLogRecordFactory()
    yield
    root.setLevel(level)
    root.handlers[:] = handlers
    logging.setLogRecordFactory(factory)


@pytest.fixture
def clean_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """An empty working directory with none of the settings' variables set.

    Without this a developer's real `.env` or shell variables would leak into
    the tests and make them pass or fail depending on the machine. `HOME` moves
    too, so that the default data folder is never the developer's own.
    """
    for field in Settings.model_fields.values():
        assert field.alias is not None
        monkeypatch.delenv(field.alias, raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.chdir(tmp_path)
    return tmp_path
