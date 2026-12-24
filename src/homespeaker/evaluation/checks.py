"""Checking a run against an expectation, in plain code (EVAL-B4 to EVAL-B12)."""

import re
import unicodedata
from bisect import bisect_left
from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime

from pydantic import JsonValue

from homespeaker.evaluation.cases import (
    AnyOf,
    AtLeast,
    AtMost,
    Contains,
    Count,
    EveryCall,
    Expectation,
    HandedOver,
    Matches,
    MaxWords,
    NotContains,
    NotMatches,
    NoToolCall,
    ReminderCount,
    ReminderExpected,
    ReminderWanted,
    ResearcherAsked,
    StartedTaskCount,
    TaskCancelled,
    TaskLeft,
    TaskStarted,
    ToolCallExpected,
)
from homespeaker.evaluation.folding import (
    fold,
    strip_polish_marks,
    strip_polish_marks_in_pattern,
)
from homespeaker.evaluation.interface import AgentResult, StoredReminder, StoredTask, ToolCall
from homespeaker.evaluation.report import Failure


@dataclass(frozen=True)
class AnswerCheck:
    """A check made on every answer of a suite, whatever its case expects."""

    name: str  # also the name of its score
    check: Callable[[AgentResult], Failure | None]


# These patterns are the check's own. It shares no code with the brain's removal of
# formatting signs, so that it can find what the removal misses.

# The middle of a link, two or more `#` before a word, or a line that begins, after
# spaces or tabs, as a heading, a quotation, a list item with an asterisk, a table
# or a code fence does.
_MARKDOWN_LINE = re.compile(r"\]\(|(?<!\S)##+ |^[ \t]*(?:#+ |> |\* |\||```)", re.MULTILINE)
# One sign: a whole run of one to three `*` or `_`, or one backtick. A cluster is
# signs side by side, as in `**_`, which are judged together.
_SIGN = re.compile(r"(?<!\*)\*{1,3}(?!\*)|(?<!_)_{1,3}(?!_)|(?<!`)`(?!`)")
_CLUSTER = re.compile(rf"(?:{_SIGN.pattern})+")
# What may stand beside a cluster (EVAL-B51), besides letters, digits, white space
# and currency signs. `\u2013` is the shorter dash, `\u2212` the minus sign.
_QUOTATION_MARKS = "\"'\u2018\u2019\u201a“”„«»\u2039\u203a"
_LEADS_IN = "([{</-\u2013—\"'\u2018\u201a“„«\u2039"  # before an opening sign
_BEGINS_WORDS = "([{<-\u2013\u2212+#" + _QUOTATION_MARKS  # after an opening sign
_ENDS_WORDS = ")]}>+#%°.,;:!?…" + _QUOTATION_MARKS  # before a closing sign
_LEADS_OUT = ")]}>/-\u2013—.,;:!?…" + _QUOTATION_MARKS  # after a closing sign
# What stands between white space and the marks that a sentence puts around an
# address: brackets of angle, quotation marks, bars, dashes and the ellipsis.
_UNBROKEN = re.compile(r"""[^\s<>"'|\u2018\u2019“”„«»\u2039\u203a\u2013—…]+""")
# An address begins with `http://`, `https://` or `www.`, or is a name with an
# ending of letters and a path. Underscores before such a name are not part of it.
_ADDRESS_START = re.compile(
    r"https?://|www\.|(?<![\w.-])_*(?P<name>(?![_-])(?:[\w-]+\.)+[^\W\d_]+/)",
    re.IGNORECASE,
)

_UNFINISHED = ("could not finish", "was not finished")


def _texts(result: AgentResult) -> list[tuple[str, str]]:
    """The answer and the spoken part, where there is one, each with its name."""
    texts = [("answer", result.answer)]
    if result.spoken is not None:
        texts.append(("spoken", result.spoken))
    return texts


def _addresses(line: str) -> list[range]:
    """The positions that each address of the line takes up (EVAL-B52)."""
    addresses = []
    for piece in _UNBROKEN.finditer(line):
        begins = _ADDRESS_START.search(line, piece.start(), piece.end())
        if begins:
            start = begins.start("name") if begins["name"] else begins.start()
            addresses.append(range(start, piece.end()))
    return addresses


def _is_money(character: str) -> bool:
    return unicodedata.category(character) == "Sc"


def _holds_a_pair(line: str) -> bool:
    """Whether the line holds words between two like signs (EVAL-B51, EVAL-B52)."""
    letters = [position for position, sign in enumerate(line) if sign.isalnum()]
    addresses = _addresses(line)
    # For each sign as written, where the ones that can still be closed stand.
    openers: defaultdict[str, list[int]] = defaultdict(list)
    for cluster in _CLUSTER.finditer(line):
        # An end of the line counts as white space.
        before = line[cluster.start() - 1 : cluster.start()] or " "
        after = line[cluster.end() : cluster.end() + 1] or " "
        may_open = (before.isspace() or before in _LEADS_IN) and (
            after.isalnum() or after in _BEGINS_WORDS or _is_money(after)
        )
        follows_words = before.isalnum() or before in _ENDS_WORDS or _is_money(before)
        leads_out = after.isspace() or after in _LEADS_OUT

        for found in _SIGN.finditer(line, cluster.start(), cluster.end()):
            sign = found[0]
            start, end = found.span()
            address = next((each for each in addresses if start in each), None)
            may_close = follows_words
            if address is not None:
                # A sign within an address closes only where it ends the address.
                later = bisect_left(letters, end)
                may_close = later == len(letters) or letters[later] not in address

            # The nearest opening sign with a letter or digit between it and this one.
            earlier = bisect_left(letters, start)
            usable = bisect_left(openers[sign], letters[earlier - 1]) if earlier else 0
            if usable and may_close and leads_out:
                opening = openers[sign].pop(usable - 1)
                # Two underscores around one word are a name of code, as `__init__` is.
                if sign != "__" or not re.fullmatch(r"\w+", line[opening + len(sign) : start]):
                    return True
            elif may_open and address is None:
                openers[sign].append(start)
    return False


def _no_markdown(result: AgentResult) -> Failure | None:
    for part, text in _texts(result):
        if _MARKDOWN_LINE.search(text) or any(map(_holds_a_pair, text.split("\n"))):
            return Failure(expected="no_markdown: no Markdown sign", seen=f"{part} {text!r}")
    return None


def _finished(result: AgentResult) -> Failure | None:
    for part, text in _texts(result):
        if any(fold(sentence) in fold(text) for sentence in _UNFINISHED):
            return Failure(expected="finished: a finished run", seen=f"{part} {text!r}")
    return None


# The checks of every answer of every suite (EVAL-B45, EVAL-B46).
ANSWER_CHECKS = (
    AnswerCheck("no_markdown", _no_markdown),
    AnswerCheck("finished", _finished),
)


def values_equal(expected: object, seen: object) -> bool:
    """Whether two values are of one kind and equal (EVAL-B7)."""
    match expected:
        # bool comes before the numbers: in Python `True` is also an int equal to 1.
        case bool():
            return isinstance(seen, bool) and expected == seen
        case str():
            return isinstance(seen, str) and fold(expected) == fold(seen)
        case int() | float():
            return isinstance(seen, int | float) and not isinstance(seen, bool) and expected == seen
        case None:
            return seen is None
        case list() | tuple():
            return (
                isinstance(seen, list | tuple)
                and len(expected) == len(seen)
                and all(values_equal(a, b) for a, b in zip(expected, seen, strict=True))
            )
        case Mapping():
            return (
                isinstance(seen, Mapping)
                and expected.keys() == seen.keys()
                and all(values_equal(value, seen[key]) for key, value in expected.items())
            )
    return False


def _has_arguments(call: ToolCall, args: Mapping[str, JsonValue]) -> bool:
    """Whether the call has every argument with an accepted value (EVAL-B6)."""
    for name, expected in args.items():
        # A list is a choice of accepted values; anything else is the only one.
        accepted = expected if isinstance(expected, list) else [expected]
        if name not in call.arguments:
            return False
        if not any(values_equal(value, call.arguments[name]) for value in accepted):
            return False
    return True


def _call_holds(expectation: ToolCallExpected, call: ToolCall) -> bool:
    return call.name == expectation.tool_call and _has_arguments(call, expectation.args)


def _describe_calls(result: AgentResult) -> str:
    calls = [f"{call.name} {dict(call.arguments)}" for call in result.tool_calls]
    return ", ".join(calls) or "no tool call"


def _found(pattern: str, text: str) -> bool:
    # IGNORECASE rather than lower case: `\S` lower-cased would be `\s`.
    found = re.search(
        strip_polish_marks_in_pattern(pattern), strip_polish_marks(text), re.IGNORECASE
    )
    return found is not None


def _check_text(
    expectation: Contains | NotContains | Matches | NotMatches | MaxWords, result: AgentResult
) -> Failure | None:
    """The expectations that read the answer, or the spoken part (EVAL-B44)."""
    text = result.answer if expectation.part is None else result.spoken
    part = "" if expectation.part is None else " (spoken part)"
    seen = "no spoken part" if text is None else f"{expectation.part or 'answer'} {text!r}"
    match expectation:
        case Contains(contains=wanted):
            holds = text is not None and fold(wanted) in fold(text)
            expected = f"contains: {wanted}"
        case NotContains(not_contains=unwanted):
            holds = text is not None and fold(unwanted) not in fold(text)
            expected = f"not_contains: {unwanted}"
        case Matches(matches=pattern):
            holds = text is not None and _found(pattern, text)
            expected = f"matches: {pattern}"
        case NotMatches(not_matches=pattern):
            holds = text is not None and not _found(pattern, text)
            expected = f"not_matches: {pattern}"
        case MaxWords(max_words=limit):
            words = None if text is None else len(text.split())
            holds = words is not None and words <= limit
            expected = f"max_words: {limit}"
            if words is not None:
                seen = f"{seen} ({words} words)"
    return None if holds else Failure(expected=expected + part, seen=seen)


def _fits(count: Count, number: int) -> bool:
    match count:
        case AtLeast(at_least=least):
            return number >= least
        case AtMost(at_most=most):
            return number <= most
        case _:
            return number == count


def _describe_count(count: Count) -> str:
    match count:
        case AtLeast(at_least=least):
            return f"at least {least}"
        case AtMost(at_most=most):
            return f"at most {most}"
        case _:
            return str(count)


def _is_due(wanted: ReminderWanted, reminder: StoredReminder) -> bool:
    """Whether the reminder is due at the time, or in the range, to the minute."""
    # The case names wall clock times, so a time zone of the stored time is dropped.
    due = reminder.due.replace(second=0, microsecond=0, tzinfo=None)
    # One exact time is a range that begins and ends there; a loaded item has both ends.
    first = wanted.at or wanted.from_
    last = wanted.at or wanted.to
    if first is None or last is None:
        return False
    return datetime.fromisoformat(first) <= due <= datetime.fromisoformat(last)


def _describe_reminders(reminders: Sequence[StoredReminder]) -> str:
    stored = [f"{item.text!r} at {item.due:%Y-%m-%d %H:%M}" for item in reminders]
    return f"stored reminders: {', '.join(stored) or 'none'}"


def _describe_tasks(tasks: Sequence[StoredTask]) -> str:
    stored = [
        f"{task.name!r} ({'started in the run' if task.started_in_run else 'given'}"
        f"{', cancelled' if task.cancelled else ''})"
        for task in tasks
    ]
    return f"stored tasks: {', '.join(stored) or 'none'}"


def _check_reminders(
    expectation: ReminderExpected | ReminderCount, result: AgentResult
) -> Failure | None:
    reminders = result.reminders
    match expectation:
        case ReminderExpected(reminder=wanted):
            times = f"at {wanted.at}" if wanted.at else f"from {wanted.from_} to {wanted.to}"
            expected = f"reminder: {wanted.text!r} {times}"
            holds = reminders is not None and any(
                fold(wanted.text) in fold(item.text) and _is_due(wanted, item) for item in reminders
            )
        case ReminderCount(reminder_count=count):
            expected = f"reminder_count: {_describe_count(count)}"
            holds = reminders is not None and _fits(count, len(reminders))
    if holds:
        return None
    seen = "nothing said of reminders" if reminders is None else _describe_reminders(reminders)
    return Failure(expected=expected, seen=seen)


def _check_tasks(
    expectation: TaskStarted | StartedTaskCount | TaskCancelled | TaskLeft, result: AgentResult
) -> Failure | None:
    tasks = result.tasks
    # With nothing said of the tasks, no expectation on them holds (EVST-B10).
    known = tasks or ()
    started = [task for task in known if task.started_in_run]
    given = [task for task in known if not task.started_in_run]
    match expectation:
        case TaskStarted(task_started=text):
            expected = f"task_started: {text}"
            holds = any(
                fold(text) in fold(part)
                for task in started
                for part in (task.name, task.request, task.text)
            )
        case StartedTaskCount(started_task_count=count):
            expected = f"started_task_count: {_describe_count(count)}"
            holds = tasks is not None and _fits(count, len(started))
        case TaskCancelled(task_cancelled=text):
            expected = f"task_cancelled: {text}"
            holds = any(fold(text) in fold(task.name) and task.cancelled for task in given)
        case TaskLeft(task_left=text):
            expected = f"task_left: {text}"
            holds = any(fold(text) in fold(task.name) and not task.cancelled for task in given)
    if holds:
        return None
    seen = "nothing said of tasks" if tasks is None else _describe_tasks(tasks)
    return Failure(expected=expected, seen=seen)


def _check_alternatives(
    alternatives: Sequence[Sequence[Expectation]], result: AgentResult
) -> Failure | None:
    """Hold when one alternative does, else say what each one lacked (EREP-B20)."""
    lacked: list[str] = []
    for number, alternative in enumerate(alternatives, start=1):
        checked = [check(item, result) for item in alternative]
        failures = [failure for failure in checked if failure is not None]
        if not failures:
            return None
        lacked += [
            f"alternative {number}: expected {failure.expected}, seen {failure.seen}"
            for failure in failures
        ]
    expected = "any_of: every expectation of at least one alternative"
    return Failure(expected=expected, seen="; ".join(lacked))


def check(expectation: Expectation, result: AgentResult) -> Failure | None:
    """Return None when the expectation holds, else what was expected and seen."""
    answer = result.answer
    seen = f"answer {answer!r}"
    match expectation:
        case ToolCallExpected(tool_call=name, args=args):
            holds = any(_call_holds(expectation, call) for call in result.tool_calls)
            expected = f"tool_call: {name} with {args}"
            seen = _describe_calls(result)
        case EveryCall(every_call=name, args=args):
            # `all` of nothing is true, so it holds when the tool was not called.
            holds = all(
                _has_arguments(call, args) for call in result.tool_calls if call.name == name
            )
            expected = f"every_call: {name} with {args}"
            seen = _describe_calls(result)
        case AnyOf(any_of=alternatives):
            return _check_alternatives(alternatives, result)
        case NoToolCall():
            holds = not result.tool_calls
            expected = "no_tool_call"
            seen = _describe_calls(result)
        case Contains() | NotContains() | Matches() | NotMatches() | MaxWords():
            return _check_text(expectation, result)
        case ReminderExpected() | ReminderCount():
            return _check_reminders(expectation, result)
        case TaskStarted() | StartedTaskCount() | TaskCancelled() | TaskLeft():
            return _check_tasks(expectation, result)
        case ResearcherAsked(researcher_asked=wanted):
            holds = result.researcher_asked == wanted
            expected = f"researcher_asked: {str(wanted).lower()}"
            seen = {
                True: "the researcher was given a task",
                False: "the researcher was given no task",
                None: "nothing said of the researcher",
            }[result.researcher_asked]
        case HandedOver(handed_over=wanted):
            holds = result.handed_over == wanted
            # `true` or `false`, as written in the case file.
            expected = f"handed_over: {str(wanted).lower()}"
            seen = "handed over" if result.handed_over else "not handed over"
    return None if holds else Failure(expected=expected, seen=seen)
