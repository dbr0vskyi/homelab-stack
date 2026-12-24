"""`homespeaker gateway` as a program, as voice-gateway.spec.md states it.

The command runs as a whole against the fake device, with fake speech models and
a fake Claude. The helpers here are also those of the health and `say` tests.
"""

from __future__ import annotations

import asyncio
import os
import shutil
import signal
import socket
import tempfile
import threading
import time
from collections.abc import AsyncIterator, Callable, Coroutine, Iterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from homespeaker import agent, cli
from homespeaker.gateway import control, service
from homespeaker.journal import Journal
from homespeaker.settings import Settings
from homespeaker.voice.models import ModelError
from tests.fake_device import KEY, QUESTION, SPOKEN, FakeDevice, LabelledVoice, tone, wait_until
from tests.fake_speech import (
    FakeDetector,
    FakeTranscriber,
    fake_faster_whisper,
    fetched_models,
    peak,
    write_fake_piper,
)
from tests.test_agent import API_KEY, FakeClaude, words
from tests.test_gateway_tracing import Phoenix, hold, phoenix  # noqa: F401 (a fixture)

HOST = "speaker.invalid"


class Voice(LabelledVoice):
    async def close(self) -> None:
        pass


class CountingDevice(FakeDevice):
    """A fake device that counts the connections made to it."""

    connections = 0

    async def connect(
        self,
        on_stop: Callable[[bool], Coroutine[Any, Any, None]] | None = None,
        login: bool = False,
        log_errors: bool = True,
    ) -> None:
        await super().connect(on_stop, login, log_errors)
        self.connections += 1


async def _no_download(*args: object, **kwargs: object) -> None:
    """In place of the background download, which returns at once."""


def without_background_download(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep a whole gateway from downloading a timetable.

    `raising=False`: the tests that guard how the gateway stops also run where
    `service` has no such name.
    """
    monkeypatch.setattr(service, "keep_timetable_ahead", _no_download, raising=False)


class Fakes:
    """What the gateway gets in place of the device, the models and Claude."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.device: CountingDevice = CountingDevice()
        self.transcriber = FakeTranscriber(QUESTION)
        self.voice = Voice()
        self.claude = FakeClaude(*[words("It is noon.")] * 5)
        self.loads = 0
        self.connections_at_load: list[int] = []
        self.load_error: Exception | None = None
        self.load_gate: Callable[[], object] = lambda: None
        monkeypatch.setattr(service, "make_device", lambda settings: self.device)
        monkeypatch.setattr(service, "load_models", self.load)
        monkeypatch.setattr(agent, "make_client", lambda settings: self.claude.client)
        without_background_download(monkeypatch)

    def load(self, settings: Settings) -> service.Models:
        self.loads += 1
        self.connections_at_load.append(self.device.connections)
        self.load_gate()
        if self.load_error is not None:
            raise self.load_error
        return service.Models(self.transcriber, self.voice, FakeDetector())


@pytest.fixture
def gateway_env(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """All settings, and a home folder whose path is short enough for a Unix socket."""
    home = Path(tempfile.mkdtemp(prefix="hs-", dir="/tmp"))
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("SPEAKER_HOST", HOST)
    monkeypatch.setenv("SPEAKER_API_KEY", KEY)
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    yield home
    shutil.rmtree(home, ignore_errors=True)


@pytest.fixture
def fakes(gateway_env: Path, monkeypatch: pytest.MonkeyPatch) -> Fakes:
    return Fakes(monkeypatch)


@asynccontextmanager
async def running_gateway(fakes: Fakes, *, connected: bool = True) -> AsyncIterator[asyncio.Task]:  # type: ignore[type-arg]
    """The gateway as `homespeaker gateway` runs it, until the block ends."""
    task = asyncio.create_task(service.run(Settings()))
    try:
        if connected:
            await wait_until(lambda: fakes.device.connected)
        else:
            await wait_until(lambda: control.socket_path().exists())
        yield task
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


@pytest.mark.parametrize("missing", ["SPEAKER_HOST", "SPEAKER_API_KEY", "ANTHROPIC_API_KEY"])
def test_a_missing_setting_is_named_and_nothing_is_connected(
    fakes: Fakes,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    missing: str,
) -> None:
    # GATE-AC1, AC 9
    monkeypatch.delenv(missing)

    assert cli.main(["gateway"]) == cli.EXIT_BAD_SETTINGS

    assert capsys.readouterr() == ("", f"Missing setting: {missing}\n")
    assert fakes.device.connections == 0
    assert fakes.loads == 0


def stop_once_connected(fakes: Fakes, number: signal.Signals) -> list[bool]:
    """Send the signal shortly after the gateway has connected.

    Returns a list that gets whether the control socket was there at that moment.
    """
    seen: list[bool] = []

    class Stopped(CountingDevice):
        async def connect(
            self,
            on_stop: Callable[[bool], Coroutine[Any, Any, None]] | None = None,
            login: bool = False,
            log_errors: bool = True,
        ) -> None:
            await super().connect(on_stop, login, log_errors)

            def stop() -> None:
                seen.append(control.socket_path().exists())
                os.kill(os.getpid(), number)

            asyncio.get_running_loop().call_later(0.1, stop)

    fakes.device = Stopped()
    return seen


# GATE-AC32, AC 8
def test_it_runs_until_sigterm_then_disconnects_and_removes_its_socket(fakes: Fakes) -> None:
    seen = stop_once_connected(fakes, signal.SIGTERM)

    assert cli.main(["gateway"]) == cli.EXIT_OK

    assert seen == [True]
    assert not fakes.device.connected
    assert not control.socket_path().exists()


# GATE-AC32, AC 8
def test_sigint_disconnects_and_exits_0(fakes: Fakes) -> None:
    seen = stop_once_connected(fakes, signal.SIGINT)

    assert cli.main(["gateway"]) == cli.EXIT_OK

    assert seen == [True]
    assert not fakes.device.connected
    assert not control.socket_path().exists()


@pytest.mark.parametrize("number", [signal.SIGTERM, signal.SIGINT])
# GATE-AC32, AC 8
def test_a_stop_while_the_models_load_exits_0_and_connects_nothing(
    fakes: Fakes, number: signal.Signals
) -> None:
    socket_gone: list[bool] = []

    def stop_and_hold() -> None:
        """Runs in the loading thread: stop, and go on loading until the socket is gone."""
        os.kill(os.getpid(), number)
        deadline = time.monotonic() + 5
        while control.socket_path().exists() and time.monotonic() < deadline:
            time.sleep(0.005)
        socket_gone.append(not control.socket_path().exists())

    fakes.load_gate = stop_and_hold

    assert cli.main(["gateway"]) == cli.EXIT_OK

    assert socket_gone == [True]
    assert fakes.device.connections == 0


@pytest.mark.parametrize("number", [signal.SIGTERM, signal.SIGINT])
# GATE-AC30, AC 8
def test_a_stop_during_an_answer_ends_the_turn_on_the_device(
    fakes: Fakes, number: signal.Signals
) -> None:
    fakes.voice.seconds = 3.0  # an answer that is still playing when the signal comes

    async def run() -> None:
        async with running_gateway(fakes) as task:
            await fakes.device.wake()
            await fakes.device.send_speech(SPOKEN)
            await wait_until(lambda: fakes.device.received)
            os.kill(os.getpid(), number)
            assert await asyncio.wait_for(task, 10) == 0

    asyncio.run(run())

    log = fakes.device.log
    ended = log.index(("event", "RUN_END"))
    assert ("event", "TTS_STREAM_END") in log[:ended]
    assert not [kind for kind, _ in log[ended:] if kind == "audio"]
    assert 0 < len(fakes.device.sent_audio) < len(tone("It is noon.", fakes.voice.seconds))


@pytest.mark.parametrize("number", [signal.SIGTERM, signal.SIGINT])
# GATE-AC31, AC 8
def test_a_stop_waits_for_the_journal_entry_and_the_trace_of_a_turn(
    fakes: Fakes,
    phoenix: Phoenix,  # noqa: F811 (the fixture imported above)
    number: signal.Signals,
) -> None:
    release = threading.Event()
    fakes.claude.on_call = lambda: hold(release)

    async def run() -> None:
        async with running_gateway(fakes) as task:
            await fakes.device.wake()
            await fakes.device.send_speech(SPOKEN)
            await wait_until(lambda: fakes.claude.requests)
            os.kill(os.getpid(), number)
            await wait_until(lambda: not control.socket_path().exists())
            # The model has not answered yet, so the gateway does not exit.
            done, _ = await asyncio.wait([task], timeout=0.2)
            assert not done
            release.set()
            assert await asyncio.wait_for(task, 10) == 0

    try:
        asyncio.run(run())
    finally:
        release.set()

    today = datetime.now(UTC).date()
    day = timedelta(days=1)
    assert len(Journal(Settings()).read(today - day, today + day)) == 1
    assert len(phoenix.named("turn")) == 1


@pytest.mark.filterwarnings("ignore:A test tried to use socket.socket")  # tried on purpose
def test_a_running_gateway_opens_no_tcp_listener(fakes: Fakes) -> None:
    # GATE-AC3: the tests block every TCP socket, so a gateway that made one
    # could not reach this state, in which it has served a turn.
    async def run() -> None:
        with pytest.raises(Exception, match=r"socket\.socket"):
            socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        async with running_gateway(fakes) as task:
            await fakes.device.wake()
            await fakes.device.send_speech(SPOKEN)
            await fakes.device.turns_ended()
            assert not task.done()

    asyncio.run(run())


def test_the_models_are_loaded_before_the_device_is_connected(fakes: Fakes) -> None:
    async def run() -> None:
        async with running_gateway(fakes):
            pass

    asyncio.run(run())

    assert fakes.connections_at_load == [0]


# GATE-AC9
def test_after_several_turns_each_speech_model_has_been_loaded_once(
    gateway_env: Path, clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from pipecat.audio.vad.silero import SileroVADAnalyzer

    # The program loads its real stages: only the engine, the Piper program and
    # what the detector's model hears are stood in for.
    engine = fake_faster_whisper(monkeypatch)
    fetched_models(Settings().data_dir)
    write_fake_piper(clean_env, name="piper_tts")
    detectors: list[object] = []
    load_detector = SileroVADAnalyzer.__init__

    def counting(self: SileroVADAnalyzer, **options: object) -> None:
        detectors.append(self)
        load_detector(self, **options)  # type: ignore[arg-type]

    monkeypatch.setattr(SileroVADAnalyzer, "__init__", counting)
    monkeypatch.setattr(
        SileroVADAnalyzer,
        "voice_confidence",
        lambda _self, buffer: 1.0 if peak(buffer) >= 10_000 else 0.0,
    )
    device = CountingDevice()
    claude = FakeClaude(*[words("It is noon.")] * 3)
    monkeypatch.setattr(service, "make_device", lambda settings: device)
    monkeypatch.setattr(agent, "make_client", lambda settings: claude.client)
    without_background_download(monkeypatch)

    async def run() -> None:
        task = asyncio.create_task(service.run(Settings()))
        try:
            await wait_until(lambda: device.connected)
            for turn in range(1, 4):
                await device.wake()
                await device.send_speech(SPOKEN)
                await device.turns_ended(turn)
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    asyncio.run(run())

    assert len(claude.requests) == 3
    assert len(engine.builds) == 1
    assert len(detectors) == 1
    # One Piper process loaded the voice and spoke the apology, `Let me check.`
    # and three answers.
    assert len((clean_env / "starts.txt").read_text(encoding="utf-8").splitlines()) == 1
    assert len((clean_env / "lines.txt").read_text(encoding="utf-8").splitlines()) == 5


def test_a_model_that_cannot_be_loaded_is_logged_once_and_exits_1(
    fakes: Fakes, capsys: pytest.CaptureFixture[str]
) -> None:
    fakes.load_error = ModelError("cannot fetch the model x: URLError")

    assert cli.main(["gateway"]) == cli.EXIT_MODEL_FAILED

    err = capsys.readouterr().err
    assert err.count("\n") == 1
    assert "cannot fetch the model x" in err
    assert fakes.device.connections == 0
    assert not control.socket_path().exists()


def test_a_stale_socket_is_replaced_and_a_second_gateway_exits(
    fakes: Fakes, capsys: pytest.CaptureFixture[str]
) -> None:
    path = control.socket_path()
    path.parent.mkdir(parents=True)
    with socket.socket(socket.AF_UNIX) as stale:
        stale.bind(str(path))

    async def run() -> None:
        async with running_gateway(fakes) as first:
            assert await asyncio.to_thread(cli.main, ["gateway"]) == 1
            assert not first.done()
            assert await control.request({"command": "health"}) == "ready"

    asyncio.run(run())

    assert "already running" in capsys.readouterr().err
    assert fakes.device.connections == 1
