"""Tests for the tools part of text-agent.spec.md."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime

import pytest

from homespeaker.clock import current_date_and_time_tool
from homespeaker.tools import ToolRegistry


@dataclass(frozen=True)
class Reading:
    room: str
    degrees: int


def set_timer(minutes: int, label: str = "timer") -> str:
    """Start a timer."""
    return f"{label}: {minutes}"


def say_hello() -> str:
    """Say hello."""
    return "hello"


def undocumented(minutes: int) -> str:
    return str(minutes)


def unannotated(minutes) -> str:  # type: ignore[no-untyped-def]  # noqa: ANN001
    """Start a timer."""
    return str(minutes)


def any_number(*minutes: int) -> str:
    """Start timers."""
    return str(minutes)


def any_name(**minutes: int) -> str:
    """Start timers."""
    return str(minutes)


def by_position(minutes: int, /) -> str:
    """Start a timer."""
    return str(minutes)


# AGT-AC8, AC 3
def test_a_typed_function_describes_itself() -> None:
    [definition] = ToolRegistry([set_timer]).definitions()
    assert definition["name"] == "set_timer"
    assert definition["description"] == "Start a timer."
    schema = definition["input_schema"]
    assert isinstance(schema, dict)
    assert schema["properties"]["minutes"]["type"] == "integer"
    assert schema["required"] == ["minutes"]


# AGT-AC8
def test_the_description_follows_the_docstring() -> None:
    def ring() -> str:
        """Ring once."""
        return "rung"

    [before] = ToolRegistry([ring]).definitions()
    ring.__doc__ = "Ring twice."
    [after] = ToolRegistry([ring]).definitions()
    assert after == {**before, "description": "Ring twice."}


# AGT-AC8
@pytest.mark.parametrize("function", [undocumented, unannotated, any_number, any_name, by_position])
def test_a_function_that_cannot_describe_itself_is_refused(
    function: Callable[..., object],
) -> None:
    with pytest.raises(ValueError, match=function.__name__):
        ToolRegistry([function])


# AGT-AC9
def test_every_registered_tool_is_defined() -> None:
    definitions = ToolRegistry([set_timer, say_hello]).definitions()
    assert [definition["name"] for definition in definitions] == ["set_timer", "say_hello"]


# AGT-AC9
def test_two_tools_of_one_name_are_refused() -> None:
    with pytest.raises(ValueError, match="say_hello"):
        ToolRegistry([say_hello, say_hello])


# AGT-AC10
def test_a_tool_runs_with_the_given_arguments() -> None:
    received: list[tuple[int, str]] = []

    def remember(minutes: int, label: str) -> str:
        """Remember a timer."""
        received.append((minutes, label))
        return "done"

    result = ToolRegistry([remember]).run("remember", {"label": "tea", "minutes": 3})
    assert result == ("done", False)
    assert received == [(3, "tea")]
    assert type(received[0][0]) is int


# AGT-AC11
@pytest.mark.parametrize(
    ("value", "text"),
    [
        ('It is "warm".\nVery.', 'It is "warm".\nVery.'),
        (Reading("hall", 21), '{"room":"hall","degrees":21}'),
        ([1, 2], "[1,2]"),
        (date(2026, 6, 1), '"2026-06-01"'),
    ],
)
def test_the_result_is_the_returned_value_as_text(value: object, text: str) -> None:
    def give() -> object:
        """Give a value."""
        return value

    assert ToolRegistry([give]).run("give", {}) == (text, False)


# AGT-AC12
@pytest.mark.parametrize(
    ("arguments", "argument"),
    [
        ({"minutes": "soon"}, "minutes"),
        ({"minutes": "3"}, "minutes"),
        ({}, "minutes"),
        ({"minutes": 3, "colour": "crimson"}, "colour"),
    ],
)
def test_unfit_arguments_give_an_error_and_run_nothing(
    arguments: dict[str, object], argument: str
) -> None:
    received: list[int] = []

    def remember(minutes: int) -> str:
        """Remember a timer."""
        received.append(minutes)
        return "done"

    text, failed = ToolRegistry([remember]).run("remember", arguments)
    assert failed
    assert text.startswith(f"Error: {argument}: ")
    assert "\n" not in text
    for value in ("soon", "3", "crimson"):
        assert value not in text
    assert received == []


# AGT-AC12
def test_a_raising_tool_gives_one_line_of_error() -> None:
    def break_down() -> str:
        """Break down."""
        raise RuntimeError("no signal\nfrom the sensor")

    result = ToolRegistry([break_down]).run("break_down", {})
    assert result == ("Error: RuntimeError: no signal from the sensor", True)


# AGT-AC12
def test_a_value_that_has_no_json_form_gives_an_error() -> None:
    def give() -> object:
        """Give a value."""
        return object()

    text, failed = ToolRegistry([give]).run("give", {})
    assert failed
    assert text.startswith("Error: PydanticSerializationError: ")
    assert "\n" not in text


# AGT-AC12
def test_an_unknown_name_gives_an_error() -> None:
    result = ToolRegistry([say_hello]).run("open_door", {})
    assert result == ("Error: there is no tool named open_door", True)


# AGT-AC20
@pytest.mark.parametrize(
    ("timezone", "expected"),
    [
        ("Europe/Warsaw", "Tuesday, 02 June 2026, 01:30"),
        ("UTC", "Monday, 01 June 2026, 23:30"),
    ],
)
def test_the_date_and_time_tool_uses_the_time_zone(timezone: str, expected: str) -> None:
    def now() -> datetime:
        return datetime(2026, 6, 1, 23, 30, tzinfo=UTC)

    tools = ToolRegistry([current_date_and_time_tool(timezone, now)])
    [definition] = tools.definitions()
    assert definition["name"] == "current_date_and_time"
    schema = definition["input_schema"]
    assert isinstance(schema, dict)
    assert schema["properties"] == {}
    assert tools.run("current_date_and_time", {}) == (expected, False)
