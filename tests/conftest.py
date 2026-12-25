"""Shared test fixtures."""

from __future__ import annotations

import logging
import urllib.request
from collections.abc import Iterator
from datetime import UTC, datetime, time, tzinfo
from pathlib import Path
from types import SimpleNamespace
from typing import NoReturn
from zoneinfo import ZoneInfo

import pytest

from homespeaker.judging import waiting
from homespeaker.settings import Settings
from homespeaker.unanswered import Notes
from homespeaker.weather.forecast import KeptAnswers

REPO_ROOT = Path(__file__).resolve().parent.parent


def set_clock(monkeypatch: pytest.MonkeyPatch, at: str) -> None:
    """Move the program's clock to `at` (`HH:MM`) of today in Warsaw, and let it run on."""
    warsaw = ZoneInfo("Europe/Warsaw")
    wanted = datetime.combine(datetime.now(warsaw).date(), time.fromisoformat(at), warsaw)
    # Taken in UTC, so that a change of daylight saving time does not move it.
    shift = wanted.astimezone(UTC) - datetime.now(UTC)

    def shifted_now(zone: tzinfo) -> datetime:
        return datetime.now(zone) + shift

    # `utc_now` looks `datetime` up at each call. Replacing the name `utc_now` instead
    # would miss the classes that already hold the function as their default.
    monkeypatch.setattr("homespeaker.clock.datetime", SimpleNamespace(now=shifted_now))


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--clock",
        metavar="HH:MM",
        action="append",
        default=[],
        help="run each test with the program's clock at this Warsaw time; may be repeated",
    )


def pytest_generate_tests(metafunc: pytest.Metafunc) -> None:
    """With `--clock`, run each test once at each given hour, through `wall_clock`."""
    hours = metafunc.config.getoption("--clock")
    if hours:
        metafunc.parametrize("wall_clock", hours, indirect=True)


@pytest.fixture(autouse=True)
def wall_clock(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """Set the program's clock to the hour of `--clock`, when the run gives one."""
    if hasattr(request, "param"):
        set_clock(monkeypatch, request.param)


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


@pytest.fixture
def picking() -> None:
    """Request this to have every sent answer picked for judging (see `no_pick`)."""


@pytest.fixture(autouse=True)
def no_pick(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """Pick no answer for judging, unless the test requests `picking`.

    A real pick is 1 in 10, so a test would depend on chance.
    """
    wanted = "picking" in request.fixturenames
    monkeypatch.setattr(waiting, "picked", lambda: wanted)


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
