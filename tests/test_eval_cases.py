"""Loading a case file (evaluation.spec.md). All data is invented."""

from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

import pytest

from homespeaker.conversation import Exchange
from homespeaker.evaluation.cases import (
    AnyOf,
    Case,
    CaseFileError,
    Contains,
    EarlierExchange,
    EveryCall,
    HandedOver,
    Matches,
    MaxWords,
    NotContains,
    NotMatches,
    NoToolCall,
    ReminderCount,
    ReminderExpected,
    ResearcherAsked,
    StartedTaskCount,
    TaskCancelled,
    TaskLeft,
    TaskStarted,
    ToolCallExpected,
    load_case_file,
    load_cases,
)
from homespeaker.evaluation.interface import AgentResult, StoredReminder, StoredTask, ToolCall
from homespeaker.evaluation.runner import run_cases


def write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "cases.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def case_file(*expectations: str, extra: str = "") -> str:
    """A file with one case `a` that holds the given expectation items."""
    items = "".join(f"      - {item}\n" for item in expectations)
    return f"cases:\n  - id: a\n    question: What time is it?\n{extra}    expect:\n{items}"


GOOD = "  - id: a\n    question: What time is it?\n    expect:\n      - contains: noon\n"


# EVAL-AC1, AC 1
def test_two_cases_load_as_two(tmp_path: Path) -> None:
    text = f"cases:\n{GOOD}  - id: b\n    question: Will it rain?\n    runs: 3\n"
    text += "    expect:\n      - contains: rain\n"

    cases = load_cases(write(tmp_path, text))

    assert [(case.id, case.question, case.runs) for case in cases] == [
        ("a", "What time is it?", 1),
        ("b", "Will it rain?", 3),
    ]


# EVAL-AC2, AC 1; AC 2 and AC 3 when the loaded case runs; AC 11
def test_one_item_of_each_kind_gives_seventeen_expectations(tmp_path: Path) -> None:
    text = case_file(
        "tool_call: weather\n        args: {city: Lodz, days: [1, '1']}",
        "no_tool_call: true",
        "contains: rain",
        "not_contains: snow",
        "matches: '\\d+'",
        "max_words: 3",
        "handed_over: true",
        "not_matches: 'snow'",
        "reminder: {text: milk, at: '2026-06-03 17:45'}",
        "reminder_count: 1",
        "task_started: flights",
        "started_task_count: {at_least: 1}",
        "task_cancelled: hotels",
        "task_left: museum",
        "researcher_asked: true",
        "every_call: weather\n        args: {city: Gdynia}",
        "any_of: [[{contains: rain}]]",
    )

    [case] = load_cases(write(tmp_path, text))

    assert [type(item) for item in case.expect] == [
        ToolCallExpected,
        NoToolCall,
        Contains,
        NotContains,
        Matches,
        MaxWords,
        HandedOver,
        NotMatches,
        ReminderExpected,
        ReminderCount,
        TaskStarted,
        StartedTaskCount,
        TaskCancelled,
        TaskLeft,
        ResearcherAsked,
        EveryCall,
        AnyOf,
    ]
    # A case can also be built in code from expectation objects.
    assert Case(id=case.id, question=case.question, expect=case.expect) == case

    # Each kind holds in one of the two runs and not in the other. The first run
    # uses the second accepted value of `days`, and `Łódź` for `Lodz`.
    call = ToolCall("weather", {"city": "Łódź", "days": "1"})
    tasks = [
        StoredTask("flights", "", "", started_in_run=True, cancelled=False),
        StoredTask("hotels", "", "", started_in_run=False, cancelled=True),
        StoredTask("museum", "", "", started_in_run=False, cancelled=False),
    ]
    results = [
        AgentResult(
            answer="Rain, 5 degrees.",
            tool_calls=[call],
            seconds=1.0,
            handed_over=True,
            reminders=[StoredReminder("Buy milk", datetime(2026, 6, 3, 17, 45))],
            tasks=tasks,
            researcher_asked=True,
        ),
        AgentResult(
            answer="Snow is all there is.",
            tool_calls=[],
            seconds=1.0,
            reminders=[],
            tasks=[],
            researcher_asked=False,
        ),
    ]
    answers = iter(results)
    case = case.model_copy(update={"runs": 2})
    [ran] = run_cases([case], lambda question, earlier: next(answers)).cases
    failed_kinds = [
        [failure.expected.split(":")[0] for failure in run.failures] for run in ran.runs
    ]

    assert failed_kinds == [
        ["no_tool_call", "every_call"],
        [
            "tool_call",
            "contains",
            "not_contains",
            "matches",
            "max_words",
            "handed_over",
            "not_matches",
            "reminder",
            "reminder_count",
            "task_started",
            "started_task_count",
            "task_cancelled",
            "task_left",
            "researcher_asked",
            "any_of",
        ],
    ]


def passes(path: Path, result: AgentResult) -> bool:
    """Whether the one run of the file's one case passes with this result."""
    [ran] = run_cases(load_cases(path), lambda question, earlier: result).cases
    return ran.passed


# EVAL-B47, EVAL-AC49, AC 1, AC 2
@pytest.mark.parametrize(
    ("answer", "handed_over", "holds"),
    [
        ("Rain soon.", False, True),
        ("It may rain later today.", False, False),  # each alternative lacks something
        ("Sorry.", True, True),
    ],
)
def test_a_list_of_alternatives_holds_when_one_of_them_does(
    tmp_path: Path, answer: str, handed_over: bool, holds: bool
) -> None:
    item = "any_of: [[{contains: rain}, {max_words: 3}], [{handed_over: true}]]"
    path = write(tmp_path, case_file(item))

    result = AgentResult(answer=answer, tool_calls=[], seconds=1.0, handed_over=handed_over)

    assert passes(path, result) is holds


LODZ = ToolCall("weather", {"city": "Łódź"})


# EVAL-B50, EVAL-AC52
@pytest.mark.parametrize(
    ("calls", "holds"),
    [
        ([LODZ, ToolCall("clock", {}), ToolCall("weather", {"city": "lodz"})], True),
        ([], True),
        ([LODZ, ToolCall("weather", {"city": "Gdynia"})], False),
        ([LODZ, ToolCall("weather", {})], False),
    ],
)
def test_every_call_holds_when_no_call_of_the_tool_differs(
    tmp_path: Path, calls: list[ToolCall], holds: bool
) -> None:
    path = write(tmp_path, case_file("every_call: weather\n        args: {city: Lodz}"))

    assert passes(path, AgentResult(answer="Noon.", tool_calls=calls, seconds=1.0)) is holds


# EVAL-AC36
def test_different_alternatives_may_differ_on_the_hand_over(tmp_path: Path) -> None:
    item = "any_of: [[{handed_over: true}], [{handed_over: false}]]"

    [case] = load_cases(write(tmp_path, case_file(item)))

    assert case.id == "a"


# AC 4
def test_a_case_without_the_new_kinds_loads_and_scores_as_before(tmp_path: Path) -> None:
    text = case_file(
        "tool_call: clock\n        args: {zone: local}", "contains: noon", "max_words: 5"
    )

    [case] = load_cases(write(tmp_path, text))

    # The loaded form feeds the fingerprint of the cases, so no field may be added.
    assert case.model_dump(mode="json") == {
        "id": "a",
        "question": "What time is it?",
        "earlier": [],
        "reminders": [],
        "tasks": [],
        "report": None,
        "runs": 1,
        "expect": [
            {"tool_call": "clock", "args": {"zone": "local"}},
            {"contains": "noon", "part": None},
            {"max_words": 5, "part": None},
        ],
        "must_pass": False,
        "covers": None,
        "judge": [],
    }

    result = AgentResult("It is noon.", [ToolCall("clock", {"zone": "local"})], 1.0)
    [ran] = run_cases([case], lambda question, earlier: result).cases

    assert ran.passed
    assert [(score.name, score.score) for score in ran.runs[0].scores] == [
        ("tool_call", 1),
        ("contains", 1),
        ("max_words", 1),
    ]


# EVAL-AC33, AC 9
def test_earlier_exchanges_load_in_the_order_written(tmp_path: Path) -> None:
    earlier = (
        "    earlier:\n"
        "      - {question: Say one., answer: One.}\n"
        "      - {question: Say two., answer: Two.}\n"
    )
    text = case_file("contains: a", extra=earlier)
    text += "  - id: b\n    question: Hi?\n    expect:\n      - contains: a\n"

    with_earlier, without = load_cases(write(tmp_path, text))

    assert with_earlier.earlier == [
        EarlierExchange(question="Say one.", answer="One."),
        EarlierExchange(question="Say two.", answer="Two."),
    ]
    assert without.earlier == []


# EVAL-B37, EVAL-AC38, AC 1
def test_a_file_names_its_suite_and_prompts_or_neither(tmp_path: Path) -> None:
    named = f"suite: travel\nprompts: [travel-agent]\ncases:\n{GOOD}"

    with_names = load_case_file(write(tmp_path, named))
    without = load_case_file(write(tmp_path, f"cases:\n{GOOD}"))

    assert (with_names.suite, with_names.prompts) == ("travel", ["travel-agent"])
    assert [case.id for case in with_names.cases] == ["a"]
    assert (without.suite, without.prompts) == (None, [])


# EVAL-B37, EVAL-AC38, AC 1
def test_a_suite_that_is_not_a_text_is_refused(tmp_path: Path) -> None:
    with pytest.raises(CaseFileError, match="suite"):
        load_case_file(write(tmp_path, f"suite: 3\ncases:\n{GOOD}"))


# EVAL-B38, EVAL-AC39, AC 2
def test_a_case_keeps_how_it_counts_and_the_notes_for_a_judge(tmp_path: Path) -> None:
    extra = (
        "    must_pass: true\n"
        "    covers: saying the time\n"
        "    judge: [Says noon., Is one sentence.]\n"
    )
    text = case_file("contains: noon", extra=extra)
    text += "  - id: b\n    question: Hi?\n    expect:\n      - contains: a\n"

    full, bare = load_cases(write(tmp_path, text))

    assert (full.must_pass, full.covers, full.judge) == (
        True,
        "saying the time",
        ["Says noon.", "Is one sentence."],
    )
    assert (bare.must_pass, bare.covers, bare.judge) == (False, None, [])


# EVAL-B38, EVAL-AC39, AC 2
@pytest.mark.parametrize(
    ("extra", "field"),
    [("    judge: Says noon.\n", "judge"), ("    covers: [time]\n", "covers")],
)
def test_notes_of_the_wrong_shape_refuse_the_file(tmp_path: Path, extra: str, field: str) -> None:
    with pytest.raises(CaseFileError) as refusal:
        load_cases(write(tmp_path, case_file("contains: a", extra=extra)))

    assert f"case 'a': {field}" in str(refusal.value)


@pytest.mark.parametrize(
    ("text", "label", "problem"),
    [
        # an item names two kinds, or none
        (case_file("{contains: a, max_words: 2}"), "case 'a'", "exactly one of"),
        (case_file("{args: {city: Lodz}}"), "case 'a'", "exactly one of"),
        # unknown field, repeated id, no expectation
        (case_file("contains: a", extra="    colour: red\n"), "case 'a'", "colour"),
        (case_file("{contains: a, colour: red}"), "case 'a'", "colour"),
        (f"colour: red\ncases:\n{GOOD}", "colour", "not permitted"),
        (f"cases:\n{GOOD}{GOOD}", "case 'a'", "more than one case"),
        (f"cases:\n{GOOD}  - id: b\n    question: Hi?\n", "case 'b'", "expect"),
        (f"cases:\n{GOOD}  - id: b\n    question: Hi?\n    expect: []\n", "case 'b'", "expect"),
        (f"cases:\n{GOOD}  - question: Hi?\n    expect: []\n", "case number 2", "expect"),
        # a repeated id is named even when another case is broken too
        (f"cases:\n{GOOD}{GOOD}  - id: b\n    question: Hi?\n", "case 'a'", "more than one case"),
        # other breaks of the format
        ("cases: []\n", "cases", "at least 1"),
        ("", "", "valid dictionary"),
        (case_file("contains: a", extra="    question: Again?\n"), "case 'a'", "written twice"),
        # `cases` written twice: only the last list is loaded, so a case of the
        # first one is named by its position, never by an id of the last list
        (
            "cases:\n  - {id: a, question: q, question: r}\ncases: []\n",
            "case number 1",
            "written twice",
        ),
        (
            f"cases:\n  - {{id: z, question: q, question: r}}\ncases:\n{GOOD}",
            "case number 1",
            "written twice",
        ),
        (case_file("{tool_call: w, args: {when: 2026-01-02}}"), "case 'a'", "when"),
        # values that YAML itself cannot make: an impossible date, and tags that
        # do not fit their text, as a value or as a key
        (case_file("{tool_call: w, args: {when: 2026-13-45}}"), "case 'a'", "month"),
        (case_file("contains: !!bool foo"), "case 'a'", "foo"),
        (case_file("contains: !!timestamp soon"), "case 'a'", "soon"),
        (case_file('max_words: !!int ""'), "case 'a'", "max_words"),
        (case_file("{contains: a, !!bool foo: 1}"), "case 'a'", "foo"),
        ("cases:\n  - {question: !!bool foo}\n", "case number 1", "foo"),
        ("cases: []\ncases:\n  - {id: b, question: !!bool foo}\n", "case number 1", "foo"),
        ('cases: "\\UFFFFFFFF"\n', "", "YAML"),
        (case_file("matches: 'a{4294967296}'"), "case 'a'", "regular expression"),
        (case_file("no_tool_call: false"), "case 'a'", "no_tool_call"),
        (case_file("max_words: 0"), "case 'a'", "max_words"),
        (case_file("contains: a", extra="    runs: 0\n"), "case 'a'", "runs"),
        ("cases: [\n", "", "YAML"),
        # not a regular expression
        (case_file("matches: '('"), "case 'a'", "regular expression"),
        # a range that is in order as written, and `[z-a]` without the Polish mark
        (case_file("matches: '[z-\\u0105]'"), "case 'a'", "regular expression"),
        # EVAL-AC36, AC 11: a case that both demands and forbids a hand-over
        (
            case_file("handed_over: true", "handed_over: false"),
            "case 'a'",
            "both true and false",
        ),
        (case_file("handed_over: maybe"), "case 'a'", "handed_over"),
        # EVAL-AC50: an empty list, an empty alternative, `any_of` within an alternative
        (case_file("any_of: []"), "case 'a'", "expect.0.any_of"),
        (case_file("any_of: [[]]"), "case 'a'", "expect.0.any_of.0"),
        (
            case_file("any_of: [[{any_of: [[{contains: a}]]}]]"),
            "case 'a'",
            "an alternative cannot hold any_of",
        ),
        (case_file("any_of: [[{any_of: []}]]"), "case 'a'", "an alternative cannot hold any_of"),
        # a broken item of an alternative is named as the file writes it
        (case_file("any_of: [[{max_words: 0}]]"), "case 'a'", "expect.0.any_of.0.0.max_words"),
        # EVAL-AC52: `every_call` without an argument
        (case_file("every_call: weather"), "case 'a'", "args"),
        (case_file("{every_call: weather, args: {}}"), "case 'a'", "args"),
        # EVAL-AC36: both values across the case's list and an alternative, or in one
        (
            case_file("handed_over: false", "any_of: [[{handed_over: true}]]"),
            "case 'a'",
            "both true and false",
        ),
        (
            case_file("any_of: [[{handed_over: true}, {handed_over: false}]]"),
            "case 'a'",
            "both true and false",
        ),
        # EVAL-AC33, AC 9: an earlier exchange in a wrong format
        (
            case_file("contains: a", extra="    earlier: [{answer: One.}]\n"),
            "case 'a'",
            "earlier.0.question",
        ),
        (
            case_file("contains: a", extra="    earlier: [{question: Say one.}]\n"),
            "case 'a'",
            "earlier.0.answer",
        ),
        (
            case_file("contains: a", extra="    earlier: [{question: q, answer: a, colour: c}]\n"),
            "case 'a'",
            "earlier.0.colour",
        ),
        (
            case_file("contains: a", extra="    earlier: once\n"),
            "case 'a'",
            "earlier: Input should be a valid list",
        ),
    ],
)
# EVAL-B3, EVAL-AC3, EVAL-AC4, EVAL-AC12, EVAL-AC33, EVAL-AC36, EVAL-AC50, EVAL-AC52,
# AC 4, AC 9, AC 11
def test_broken_file_is_refused_before_any_run(
    tmp_path: Path, text: str, label: str, problem: str
) -> None:
    path = write(tmp_path, text)
    asked: list[str] = []

    def fake_answer(question: str, earlier: Sequence[Exchange]) -> AgentResult:
        asked.append(question)
        return AgentResult(answer="noon", tool_calls=[], seconds=1.0)

    with pytest.raises(CaseFileError) as refusal:
        run_cases(load_cases(path), fake_answer)

    message = str(refusal.value)
    assert label in message
    assert problem in message
    assert asked == []


# EVAL-B3, AC 4: YAML's merge key `<<` is fine in itself, so it is never blamed
def test_merge_key_is_not_named_as_a_problem(tmp_path: Path) -> None:
    good = "&good {id: a, question: 'Hi?', expect: [{contains: a}]}"
    broken = "{<<: *good, id: b, question: !!bool foo}"
    path = write(tmp_path, f"cases:\n  - {good}\n  - {broken}\n")

    with pytest.raises(CaseFileError) as refusal:
        load_cases(path)

    assert "case 'b': question" in str(refusal.value)
    assert "<<" not in str(refusal.value)


# EVAL-B3, AC 4: when the merge itself is wrong, the message gives YAML's reason
def test_wrong_merge_gives_the_reason(tmp_path: Path) -> None:
    path = write(tmp_path, "cases:\n  - {id: a, <<: 5}\n")

    with pytest.raises(CaseFileError, match="for merging"):
        load_cases(path)


# EVAL-B3, AC 4
def test_file_that_is_not_utf8_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "cases.yaml"
    path.write_bytes(b"cases: \xff\n")

    with pytest.raises(CaseFileError, match="UTF-8"):
        load_cases(path)


# EVAL-B1, AC 1: there is no file to take cases from
def test_missing_file_raises_os_error(tmp_path: Path) -> None:
    with pytest.raises(OSError, match=r"nowhere\.yaml"):
        load_cases(tmp_path / "nowhere.yaml")
