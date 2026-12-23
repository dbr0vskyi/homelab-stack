"""Tests for the `homespeaker` commands: `config` (settings.spec.md) and `ask` (text-agent.spec.md).

For `ask`, the model is replaced by replacing `agent.make_client`, so no test
needs a real key or the network.
"""

from __future__ import annotations

import email.message
import io
import logging
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

# The SDK is built on `httpx2`, the successor of `httpx`.
import httpx2 as httpx
import pytest
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from homespeaker import agent, tracing
from homespeaker.cli import EXIT_BAD_SETTINGS, EXIT_MODEL_FAILED, EXIT_OK, main
from homespeaker.settings import MASK, NOT_SET, Settings
from homespeaker.tools import ToolRegistry
from tests.test_agent import API_KEY, FakeClaude, asks, use, words
from tests.test_tracing import PHOENIX_KEY


@pytest.fixture
def api_key(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    # At INFO the HTTP client's request lines go to standard error (CFG-B8), and
    # these tests compare all of it.
    monkeypatch.setenv("SPEAKER_LOG_LEVEL", "WARNING")


def answer_with(monkeypatch: pytest.MonkeyPatch, claude: FakeClaude) -> None:
    """Make the next `ask` talk to `claude` instead of the Claude API."""
    monkeypatch.setattr(agent, "make_client", lambda settings: claude.client)


@pytest.mark.parametrize(
    "command", [["config"], ["ask", "What day is it?"], ["eval"]], ids=["config", "ask", "eval"]
)
@pytest.mark.parametrize(
    ("variable", "value"),
    [("SPEAKER_LOG_LEVEL", "LOUD"), ("SPEAKER_TIMEZONE", "Mars/Olympus")],
)
@pytest.mark.usefixtures("clean_env")
# CFG-AC4, AC 8
def test_command_exits_2_and_names_invalid_variable(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: list[str],
    variable: str,
    value: str,
) -> None:
    monkeypatch.setenv(variable, value)
    assert main(command) == EXIT_BAD_SETTINGS
    assert variable in capsys.readouterr().err


# CFG-AC11
@pytest.mark.parametrize(
    ("variable", "value"),
    [("TELEGRAM_ACCOUNTS", "abc"), ("SPEAKER_SPEND_ALERTS", "0")],
    ids=["account not a number", "amount of 0"],
)
@pytest.mark.usefixtures("clean_env")
def test_config_names_the_variable_of_an_invalid_list_item(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    variable: str,
    value: str,
) -> None:
    monkeypatch.setenv(variable, value)
    assert main(["config"]) == EXIT_BAD_SETTINGS
    assert variable in capsys.readouterr().err


# CFG-AC5
@pytest.mark.usefixtures("clean_env")
def test_failed_config_does_not_print_secret(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)
    monkeypatch.setenv("SPEAKER_LOG_LEVEL", "LOUD")
    assert main(["config"]) == EXIT_BAD_SETTINGS
    captured = capsys.readouterr()
    assert PHOENIX_KEY not in captured.out + captured.err
    assert "LOUD" not in captured.err  # no input value is echoed at all


# CFG-AC6
def test_config_prints_masked_settings(clean_env: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (clean_env / ".env").write_text(f"PHOENIX_API_KEY={PHOENIX_KEY}\n", encoding="utf-8")
    assert main(["config"]) == EXIT_OK
    out = capsys.readouterr().out.splitlines()
    assert f"PHOENIX_API_KEY={MASK}" in out
    assert "PHOENIX_URL=http://127.0.0.1:6006" in out
    assert f"SPEAKER_API_KEY={NOT_SET}" in out
    assert PHOENIX_KEY not in "\n".join(out)


# AGT-AC1, AC 1
@pytest.mark.usefixtures("api_key")
def test_ask_prints_the_answer(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    claude = FakeClaude(words("It is Tuesday."))
    answer_with(monkeypatch, claude)
    assert main(["ask", "What day is it?"]) == EXIT_OK
    assert capsys.readouterr() == ("It is Tuesday.\n", "")
    assert claude.requests[0]["messages"] == [{"role": "user", "content": "What day is it?"}]


# AGT-B1, AGT-AC37
@pytest.mark.parametrize("question", ["", "   "], ids=["empty", "only spaces"])
@pytest.mark.usefixtures("api_key")
def test_ask_refuses_an_empty_question(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], question: str
) -> None:
    claude = FakeClaude()
    answer_with(monkeypatch, claude)
    assert main(["ask", question]) == EXIT_BAD_SETTINGS
    assert capsys.readouterr() == ("", "The question is empty.\n")
    assert claude.requests == []


# AGT-AC2, AC 13
def test_ask_without_the_api_key_exits_2_and_names_it(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    (clean_env / ".env").write_text("ANTHROPIC_API_KEY=\n", encoding="utf-8")
    made: list[Settings] = []
    monkeypatch.setattr(agent, "make_client", made.append)
    assert main(["ask", "What day is it?"]) == EXIT_BAD_SETTINGS
    assert "Missing setting: ANTHROPIC_API_KEY" in capsys.readouterr().err
    assert made == []


# AGT-AC3
@pytest.mark.parametrize(
    ("reply", "cause"),
    [
        (
            httpx.Response(401, json={"type": "error", "error": {"message": API_KEY}}),
            "the Claude API rejected the key",
        ),
        (httpx.ConnectError("no route"), "the Claude API cannot be reached"),
    ],
    ids=["rejected key", "unreachable"],
)
@pytest.mark.usefixtures("api_key")
def test_ask_exits_1_with_one_line_when_the_model_call_fails(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    reply: httpx.Response | Exception,
    cause: str,
) -> None:
    answer_with(monkeypatch, FakeClaude(reply))
    assert main(["ask", "What day is it?"]) == EXIT_MODEL_FAILED
    assert capsys.readouterr() == ("", f"Model call failed: {cause}\n")


class StallingClaude:
    """Stand in for the network below the real client: stall, then give the replies.

    A stalled try ends at once here, as if its time limit had passed, so no
    test waits. What is kept shows how long the try would have waited.
    """

    def __init__(self, monkeypatch: pytest.MonkeyPatch, *replies: dict[str, Any] | None) -> None:
        self.replies = list(replies)
        self.limits: list[dict[str, float]] = []
        self.slept: list[float] = []
        # The transport is the part of the HTTP client that opens connections.
        monkeypatch.setattr(httpx.HTTPTransport, "handle_request", self._handle)
        # The client pauses between two tries.
        monkeypatch.setattr(time, "sleep", self.slept.append)

    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.limits.append(request.extensions["timeout"])
        reply = self.replies.pop(0)
        if reply is None:
            raise httpx.ReadTimeout("stalled", request=request)
        return httpx.Response(200, json=reply, request=request)


FIFTEEN_SECONDS = {"connect": 15.0, "read": 15.0, "write": 15.0, "pool": 15.0}


# AGT-AC21
@pytest.mark.usefixtures("api_key")
def test_ask_gives_up_on_a_stalled_api_after_two_tries_of_15_seconds(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    claude = StallingClaude(monkeypatch, None, None, None)
    assert main(["ask", "What day is it?"]) == EXIT_MODEL_FAILED
    assert capsys.readouterr() == ("", "Model call failed: the Claude API cannot be reached\n")
    assert claude.limits == [FIFTEEN_SECONDS] * 2
    assert sum(claude.slept) <= 1  # the whole wait is then at most 31 seconds


# AGT-B22
@pytest.mark.usefixtures("api_key")
def test_ask_answers_when_only_the_first_try_stalls(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    claude = StallingClaude(monkeypatch, None, words("It is Tuesday."))
    assert main(["ask", "What day is it?"]) == EXIT_OK
    assert capsys.readouterr() == ("It is Tuesday.\n", "")
    assert len(claude.limits) == 2


# CFG-AC5, AC 14
@pytest.mark.usefixtures("api_key")
def test_ask_shows_no_key_in_its_output_or_logs(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    def look_up() -> str:
        """Look something up."""
        logging.getLogger("a.tool").warning("calling with %s", API_KEY)
        return "found"

    refused = httpx.Response(500, json={"type": "error", "error": {"message": f"bad {API_KEY}"}})
    answer_with(monkeypatch, FakeClaude(asks(use("look_up", {})), refused))
    monkeypatch.setattr(agent, "default_tools", lambda settings: ToolRegistry([look_up]))

    assert main(["ask", "Look it up."]) == EXIT_MODEL_FAILED

    captured = capsys.readouterr()
    assert MASK in captured.err
    assert f"calling with {MASK}" in caplog.messages
    assert API_KEY not in captured.out + captured.err + caplog.text


# AGT-AC19, AGT-B19, AC 5
@pytest.mark.parametrize(
    "error",
    [
        urllib.error.URLError(ConnectionRefusedError("no route to Phoenix")),
        urllib.error.HTTPError(
            "http://127.0.0.1:6006/v1/traces", 401, "no", email.message.Message(), None
        ),
    ],
    ids=["unreachable", "refused key"],
)
@pytest.mark.parametrize(
    ("reply", "code", "output"),
    [
        (words("It is Tuesday."), EXIT_OK, ("It is Tuesday.\n", "")),
        (
            httpx.ConnectError("no route"),
            EXIT_MODEL_FAILED,
            ("", "Model call failed: the Claude API cannot be reached\n"),
        ),
    ],
    ids=["answer", "failed call"],
)
@pytest.mark.usefixtures("api_key")
def test_ask_ends_as_ever_when_phoenix_does_not_take_the_trace(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    error: Exception,
    reply: dict[str, Any] | Exception,
    code: int,
    output: tuple[str, str],
) -> None:
    monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)
    requested: list[object] = []

    def fail(request: object, **_kwargs: object) -> None:
        requested.append(request)
        raise error

    monkeypatch.setattr(urllib.request, "urlopen", fail)
    answer_with(monkeypatch, FakeClaude(reply))
    assert main(["ask", "What day is it?"]) == code
    assert capsys.readouterr() == output
    assert requested  # the trace was tried


# AGT-AC23
@pytest.mark.parametrize(
    ("reply", "stream", "line"),
    [
        (words("It is Tuesday."), "stdout", "It is Tuesday.\n"),
        (
            httpx.ConnectError("no route"),
            "stderr",
            "Model call failed: the Claude API cannot be reached\n",
        ),
    ],
    ids=["answer", "failed call"],
)
@pytest.mark.usefixtures("api_key")
def test_ask_has_written_and_flushed_its_line_when_sending_starts(
    monkeypatch: pytest.MonkeyPatch,
    reply: dict[str, Any] | Exception,
    stream: str,
    line: str,
) -> None:
    monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)
    answer_with(monkeypatch, FakeClaude(reply))
    # Like a pipe or a file: text stays in the wrapper until it is flushed, and
    # only then reaches `arrived`.
    arrived = io.BytesIO()
    monkeypatch.setattr(sys, stream, io.TextIOWrapper(arrived, encoding="utf-8"))
    arrived_before_sending: list[str] = []

    def start_sending(settings: Settings) -> InMemorySpanExporter:
        arrived_before_sending.append(arrived.getvalue().decode())
        return InMemorySpanExporter()

    monkeypatch.setattr(tracing, "make_exporter", start_sending)
    main(["ask", "What day is it?"])
    assert arrived_before_sending == [line]
