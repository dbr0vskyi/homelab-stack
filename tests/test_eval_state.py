"""What a case gives before a run and requires after it (evaluation-state.spec.md).

All data is invented.
"""

from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

import pytest

from homespeaker.conversation import Exchange
from homespeaker.evaluation.cases import Case, CaseFileError, load_cases
from homespeaker.evaluation.checks import check
from homespeaker.evaluation.interface import (
    AgentResult,
    Before,
    StoredReminder,
    StoredTask,
    WithBefore,
)
from homespeaker.evaluation.runner import run_cases
from tests import test_brain_evaluation as of_the_brain
from tests.fake_claude_brain import FakeClaude, reply, tool_results, use
from tests.fake_claude_brain import task as research_task

GIVEN = """\
    reminders:
      - {text: Water the plants, due: "2026-06-03 17:45"}
    tasks:
      - {name: flight prices}
      - {name: hotel list}
    report: I searched and found nothing.
"""


def load(tmp_path: Path, expect: str = "contains: a", extra: str = "") -> Case:
    """The one case `a` of a file with one expectation and any further fields."""
    path = tmp_path / "cases.yaml"
    text = f"cases:\n  - id: a\n    question: Hi?\n{extra}    expect:\n      - {expect}\n"
    path.write_text(text, encoding="utf-8")
    [case] = load_cases(path)
    return case


def holds(case: Case, result: AgentResult) -> bool:
    return check(case.expect[0], result) is None


def stored(
    reminders: Sequence[StoredReminder] | None = (),
    tasks: Sequence[StoredTask] | None = (),
    researcher_asked: bool | None = False,
) -> AgentResult:
    return AgentResult(
        answer="Done.",
        tool_calls=[],
        seconds=1.0,
        reminders=reminders,
        tasks=tasks,
        researcher_asked=researcher_asked,
    )


def reminder(text: str = "Buy the milk", hour: int = 17, minute: int = 45) -> StoredReminder:
    return StoredReminder(text, datetime(2026, 6, 3, hour, minute))


def task(
    name: str,
    *,
    request: str = "",
    text: str = "",
    started: bool = False,
    cancelled: bool = False,
) -> StoredTask:
    return StoredTask(name, request, text, started_in_run=started, cancelled=cancelled)


# EVST-AC1
def test_a_case_loads_what_exists_before_its_run(tmp_path: Path) -> None:
    case = load(tmp_path, extra=GIVEN)

    assert [(item.text, item.due) for item in case.reminders] == [
        ("Water the plants", "2026-06-03 17:45")
    ]
    assert [item.name for item in case.tasks] == ["flight prices", "hotel list"]
    assert case.report == "I searched and found nothing."
    with pytest.raises(CaseFileError, match=r"case 'a': reminders\.0\.due"):
        load(tmp_path, extra='    reminders:\n      - {text: x, due: "tomorrow"}\n')


@pytest.mark.parametrize(
    "due",
    ["2026-06-03", "2026-06-03T17:45", "2026-06-03 17:45:00", "2026-02-30 10:00"],
)
# EVST-B1
def test_a_due_that_is_no_date_and_time_refuses_the_file(tmp_path: Path, due: str) -> None:
    with pytest.raises(CaseFileError, match=r"case 'a': reminders\.0\.due"):
        load(tmp_path, extra=f'    reminders:\n      - {{text: x, due: "{due}"}}\n')


# EVST-AC2, AC 5
def test_the_function_is_given_what_the_case_states(tmp_path: Path) -> None:
    earlier = "    earlier:\n      - {question: Say one., answer: One.}\n"
    full = load(tmp_path, extra=earlier + GIVEN)
    found = full.model_copy(update={"id": "c", "report": "The pool opens at 07:00."})
    bare = load(tmp_path).model_copy(update={"id": "b"})
    given: list[tuple[str, Sequence[Exchange], Before]] = []

    def answer(question: str, earlier: Sequence[Exchange], before: Before) -> AgentResult:
        given.append((question, earlier, before))
        return stored()

    run_cases([full, found, bare], WithBefore(answer))

    said = (Exchange("Say one.", "One."),)
    nothing = Before(
        reminders=(reminder("Water the plants"),),
        tasks=("flight prices", "hotel list"),
        report="I searched and found nothing.",
    )
    something = Before(nothing.reminders, nothing.tasks, "The pool opens at 07:00.")
    assert given == [("Hi?", said, nothing), ("Hi?", said, something), ("Hi?", (), Before())]


# EVST-B2
def test_a_function_of_two_arguments_is_still_called_with_two(tmp_path: Path) -> None:
    def answer(question: str, earlier: Sequence[Exchange]) -> AgentResult:
        return AgentResult(answer="a", tool_calls=[], seconds=1.0)

    report = run_cases([load(tmp_path, extra=GIVEN)], answer)

    assert report.cases[0].passed


AT = 'reminder: {text: MILK, at: "2026-06-03 17:45"}'
RANGE = 'reminder: {text: milk, from: "2026-06-03 08:00", to: "2026-06-03 10:00"}'


@pytest.mark.parametrize(
    ("expect", "found", "wanted"),
    [
        (AT, reminder(), True),
        (AT, reminder(minute=44), False),
        (AT, reminder(minute=46), False),
        (AT, reminder("Buy the bread"), False),
        (AT, StoredReminder("Buy the milk", datetime(2026, 6, 3, 17, 45, 30)), True),
        (RANGE, reminder(hour=8, minute=0), True),
        (RANGE, reminder(hour=10, minute=0), True),
        (RANGE, reminder(hour=7, minute=59), False),
        (RANGE, reminder(hour=10, minute=1), False),
        (RANGE, reminder("Buy the bread", 9, 0), False),
    ],
)
# EVST-AC3
def test_a_reminder_needs_the_text_and_the_time(
    tmp_path: Path, expect: str, found: StoredReminder, wanted: bool
) -> None:
    result = stored(reminders=[reminder("Feed the cat", 6, 0), found])

    assert holds(load(tmp_path, expect), result) is wanted


@pytest.mark.parametrize(
    "form",
    [
        "{text: x}",
        '{text: x, from: "2026-06-03 08:00"}',
        '{text: x, to: "2026-06-03 08:00"}',
        '{text: x, at: "2026-06-03 08:00", from: "2026-06-03 08:00", to: "2026-06-03 09:00"}',
        '{text: x, at: "2026-06-03 08:00", to: "2026-06-03 09:00"}',
    ],
)
# EVST-B3
def test_a_reminder_has_exactly_one_of_the_two_forms(tmp_path: Path, form: str) -> None:
    with pytest.raises(CaseFileError, match="case 'a'"):
        load(tmp_path, f"reminder: {form}")


@pytest.mark.parametrize(
    ("count", "number", "wanted"),
    [
        ("0", 0, True),
        ("2", 2, True),
        ("2", 3, False),
        ("{at_least: 2}", 1, False),
        ("{at_least: 2}", 2, True),
        ("{at_most: 2}", 2, True),
        ("{at_most: 2}", 3, False),
    ],
)
# EVST-B4, EVST-B5, EVST-B7
def test_a_count_is_a_number_or_a_bound(
    tmp_path: Path, count: str, number: int, wanted: bool
) -> None:
    reminders = [reminder()] * number
    # A task that existed before the run is not one of the started tasks.
    tasks = [task("x", started=True)] * number + [task("given")]

    assert holds(load(tmp_path, f"reminder_count: {count}"), stored(reminders=reminders)) is wanted
    assert holds(load(tmp_path, f"started_task_count: {count}"), stored(tasks=tasks)) is wanted


@pytest.mark.parametrize(
    "count",
    ["true", "'2'", "{}", "{at_least: 1, at_most: 2}", "{at_least: -1}", "{at_most: -1}"],
)
# EVST-B5
def test_a_count_of_another_form_refuses_the_file(tmp_path: Path, count: str) -> None:
    with pytest.raises(CaseFileError, match="case 'a'"):
        load(tmp_path, f"reminder_count: {count}")


# EVST-AC4
def test_a_reminder_count_includes_the_given_reminders(tmp_path: Path) -> None:
    given = '    reminders:\n      - {text: Water the plants, due: "2026-06-03 17:45"}\n'

    def answer(question: str, earlier: Sequence[Exchange], before: Before) -> AgentResult:
        return stored(reminders=[*before.reminders, reminder()])  # the run sets one more

    both = load(tmp_path, "reminder_count: 2", given)
    new_alone = load(tmp_path, "reminder_count: 1", given)

    assert run_cases([both], WithBefore(answer)).cases[0].passed
    assert not run_cases([new_alone], WithBefore(answer)).cases[0].passed
    with pytest.raises(CaseFileError, match="case 'a'"):
        load(tmp_path, "reminder_count: -1")


@pytest.mark.parametrize(
    ("found", "wanted"),
    [
        (task("Flights to Rome", started=True), True),
        (task("trip", request="Find FLIGHTS", started=True), True),
        (task("trip", text="Search for flights in May", started=True), True),
        (task("trip", request="hotels", text="hotels", started=True), False),
        # It existed before the run.
        (task("flights"), False),
    ],
)
# EVST-AC5
def test_a_started_task_holds_the_text(tmp_path: Path, found: StoredTask, wanted: bool) -> None:
    result = stored(tasks=[found])
    counted = load(tmp_path, "started_task_count: 1")

    assert holds(load(tmp_path, "task_started: flights"), result) is wanted
    assert holds(counted, result) is found.started_in_run


@pytest.mark.parametrize(
    ("expect", "wanted"),
    [
        ("task_cancelled: FLIGHT", True),
        ("task_left: hotel", True),
        ("task_cancelled: hotel", False),
        ("task_left: flight", False),
        # A task started in the run is neither: only given tasks are read.
        ("task_cancelled: boats", False),
        ("task_left: trains", False),
        # Only the name is read.
        ("task_left: rooms", False),
    ],
)
# EVST-AC6
def test_a_given_task_is_cancelled_or_left(tmp_path: Path, expect: str, wanted: bool) -> None:
    result = stored(
        tasks=[
            task("flight prices", cancelled=True),
            task("hotel list", request="rooms", text="rooms"),
            task("boats", started=True, cancelled=True),
            task("trains", started=True),
        ]
    )

    assert holds(load(tmp_path, expect), result) is wanted


@pytest.mark.parametrize("asked", [True, False])
@pytest.mark.parametrize("wanted", [True, False])
# EVST-B9
def test_researcher_asked_is_judged_both_ways(tmp_path: Path, wanted: bool, asked: bool) -> None:
    case = load(tmp_path, f"researcher_asked: {str(wanted).lower()}")

    assert holds(case, stored(researcher_asked=asked)) is (wanted == asked)


# Whether a refused task counts is up to what runs the agent, so the brain runs it here.
# EVST-AC7
def test_a_task_counts_as_asked_unless_it_was_refused(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", of_the_brain.KEY)
    claude = FakeClaude(monkeypatch)
    of_the_brain.write_suite(
        "chat",
        of_the_brain.BRAIN_PROMPTS["chat"],
        of_the_brain.case("refused", "Look it up.", {"researcher_asked": False}),
        of_the_brain.case("received", "Look it up.", {"researcher_asked": True}),
    )
    # Three calls for an agent that does not exist use up the research tasks of a
    # message, so the only task for the researcher is refused at that limit.
    nobody: dict[str, object] = {"description": "Look.", "subagent_type": "nobody"}
    elsewhere = [use("task", nobody, call=str(number)) for number in range(3)]
    first = [reply(*elsewhere), reply(research_task(call="3")), reply("Fine.")]
    replies = iter([*first, reply(research_task()), reply("Fine.")])
    claude.script = lambda body: next(replies)

    code, report = of_the_brain.evaluate("chat")

    assert tool_results(claude.bodies[2])[-1]["is_error"] is True
    runs = [of_the_brain.one_run(report, name) for name in ("refused", "received")]
    assert [run["failures"] for run in runs] == [[], []]
    assert code == 0


# Each would hold if nothing said were read as nothing stored and nobody asked.
@pytest.mark.parametrize("expect", ["started_task_count: 0", "researcher_asked: false"])
# EVST-B10
def test_a_function_that_says_nothing_holds_no_state_expectation(
    tmp_path: Path, expect: str
) -> None:
    result = AgentResult(answer="Done.", tool_calls=[], seconds=1.0)

    assert not holds(load(tmp_path, expect), result)


@pytest.mark.parametrize(
    ("expect", "seen"),
    [
        (AT, ["Buy the milk", "2026-06-03 18:45"]),
        ("reminder_count: 0", ["Buy the milk", "2026-06-03 18:45"]),
        ("task_started: boats", ["flight prices"]),
        ("started_task_count: 2", ["flight prices"]),
        ("task_cancelled: flight", ["flight prices"]),
        ("task_left: boats", ["flight prices"]),
    ],
)
# EVST-AC8
def test_a_failed_expectation_shows_what_is_stored(
    tmp_path: Path, expect: str, seen: list[str]
) -> None:
    result = stored(reminders=[reminder(hour=18)], tasks=[task("flight prices")])
    case = load(tmp_path, expect)

    # Without what is stored it does not hold either.
    assert not holds(case, AgentResult(answer="Done.", tool_calls=[], seconds=1.0))
    failure = check(case.expect[0], result)

    assert failure is not None
    for part in seen:
        assert part in failure.seen


# EVST-B3, EVST-B4, EVST-B6, EVST-B7, EVST-B8, AC 4
def test_a_case_states_what_must_be_stored_after_its_run(tmp_path: Path) -> None:
    expect = [
        AT,
        RANGE,
        "reminder_count: 2",
        "task_started: boats",
        "started_task_count: 1",
        "task_cancelled: flight",
        "task_left: hotel",
    ]
    case = load(tmp_path, "\n      - ".join(expect))
    kept = stored(
        reminders=[reminder(), reminder(hour=9, minute=0)],
        tasks=[
            task("flight prices", cancelled=True),
            task("hotel list"),
            task("boats", started=True),
        ],
    )

    [met] = run_cases([case], lambda question, earlier: kept).cases[0].runs
    [missed] = run_cases([case], lambda question, earlier: stored()).cases[0].runs

    assert met.failures == []
    assert len(missed.failures) == len(expect)
