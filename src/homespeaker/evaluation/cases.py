"""The case file: its format and how it is loaded (EVAL-B1 to EVAL-B3, EVAL-B33).

pydantic checks the shape of the YAML data: each model below is one part of
the file, and a file that does not fit is refused as a whole.
"""

import re
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path
from typing import Annotated, Literal, Self

import yaml
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Discriminator,
    Field,
    JsonValue,
    Tag,
    ValidationError,
    field_validator,
    model_validator,
)

from homespeaker.evaluation.folding import strip_polish_marks_in_pattern

_KINDS = (
    "tool_call",
    "no_tool_call",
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
    "every_call",
    "any_of",
)


class CaseFileError(ValueError):
    """The case file breaks its format; the message has one line per problem."""


class _Model(BaseModel):
    # forbid: an unknown field is an error. strict: no conversion, so `1` is not a text.
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class ToolCallExpected(_Model):
    tool_call: str
    args: dict[str, JsonValue] = Field(default_factory=dict)


class EveryCall(_Model):
    """Every call of the tool has these arguments, also when there is none (EVAL-B50)."""

    every_call: str
    args: dict[str, JsonValue] = Field(min_length=1)


class NoToolCall(_Model):
    no_tool_call: bool

    @field_validator("no_tool_call")
    @classmethod
    def _only_true(cls, value: bool) -> bool:
        if not value:
            msg = "the only value is true"
            raise ValueError(msg)
        return value


class _TextExpectation(_Model):
    # Without `part` the expectation reads the answer (EVAL-B44).
    part: Literal["spoken"] | None = None


class Contains(_TextExpectation):
    contains: str


class NotContains(_TextExpectation):
    not_contains: str


def _compiles(pattern: str) -> str:
    # The check uses the stripped form, so both forms must be regular expressions.
    try:
        re.compile(pattern)
        re.compile(strip_polish_marks_in_pattern(pattern))
    except (re.error, OverflowError, RecursionError) as error:  # as in `a{4294967296}`
        msg = f"not a regular expression: {error}"
        raise ValueError(msg) from error
    return pattern


type _Pattern = Annotated[str, AfterValidator(_compiles)]


class Matches(_TextExpectation):
    matches: _Pattern


class NotMatches(_TextExpectation):
    not_matches: _Pattern


class MaxWords(_TextExpectation):
    max_words: int = Field(ge=1)


class HandedOver(_Model):
    handed_over: bool


def _date_and_time(value: str) -> str:
    # The pattern fixes the form; fromisoformat alone accepts many others.
    # It then refuses a date that does not exist, such as 30 February.
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}", value, re.ASCII):
        msg = "not a date and time written as YYYY-MM-DD HH:MM"
        raise ValueError(msg)
    datetime.fromisoformat(value)
    return value


# Kept as the text that was written; `datetime.fromisoformat` reads it.
type _LocalDateTime = Annotated[str, AfterValidator(_date_and_time)]


class ReminderWanted(_Model):
    text: str
    at: _LocalDateTime | None = None
    # `from` is a Python keyword, so the field has another name and an alias.
    from_: _LocalDateTime | None = Field(default=None, alias="from")
    to: _LocalDateTime | None = None

    @model_validator(mode="after")
    def _one_form(self) -> Self:
        ends = (self.from_ is not None, self.to is not None)
        if ends != ((False, False) if self.at is not None else (True, True)):
            msg = "a reminder has either `at` or both `from` and `to`"
            raise ValueError(msg)
        return self


class AtLeast(_Model):
    at_least: int = Field(ge=0)


class AtMost(_Model):
    at_most: int = Field(ge=0)


# A count: exactly that many, or a bound.
type Count = Annotated[int, Field(ge=0)] | AtLeast | AtMost


class ReminderExpected(_Model):
    reminder: ReminderWanted


class ReminderCount(_Model):
    reminder_count: Count


class TaskStarted(_Model):
    task_started: str


class StartedTaskCount(_Model):
    started_task_count: Count


class TaskCancelled(_Model):
    task_cancelled: str


class TaskLeft(_Model):
    task_left: str


class ResearcherAsked(_Model):
    researcher_asked: bool


def _kind(item: object) -> str | None:
    """The one kind key an expectation has, or None when it has none or several."""
    if isinstance(item, BaseModel):
        item = dict(item)
    if not isinstance(item, Mapping):
        return None
    found = [kind for kind in _KINDS if kind in item]
    return found[0] if len(found) == 1 else None


# A "tagged union": _kind picks the model, so errors are about that model only.
type Expectation = Annotated[
    Annotated[ToolCallExpected, Tag("tool_call")]
    | Annotated[NoToolCall, Tag("no_tool_call")]
    | Annotated[Contains, Tag("contains")]
    | Annotated[NotContains, Tag("not_contains")]
    | Annotated[Matches, Tag("matches")]
    | Annotated[MaxWords, Tag("max_words")]
    | Annotated[HandedOver, Tag("handed_over")]
    | Annotated[NotMatches, Tag("not_matches")]
    | Annotated[ReminderExpected, Tag("reminder")]
    | Annotated[ReminderCount, Tag("reminder_count")]
    | Annotated[TaskStarted, Tag("task_started")]
    | Annotated[StartedTaskCount, Tag("started_task_count")]
    | Annotated[TaskCancelled, Tag("task_cancelled")]
    | Annotated[TaskLeft, Tag("task_left")]
    | Annotated[ResearcherAsked, Tag("researcher_asked")]
    | Annotated[EveryCall, Tag("every_call")]
    | Annotated[AnyOf, Tag("any_of")],
    Discriminator(
        _kind,
        custom_error_type="expectation_kind",
        custom_error_message=f"an expectation has exactly one of: {', '.join(_KINDS)}",
    ),
]

# A `type` alias is read only when it is used, so these two can name `Expectation`
# and `AnyOf` can use them before `Expectation`, which names `AnyOf`, is defined.
type _Alternative = Annotated[list[Expectation], Field(min_length=1)]


class AnyOf(_Model):
    """A list of alternatives, of which one has to hold as a whole (EVAL-B47)."""

    any_of: list[_Alternative] = Field(min_length=1)

    # `before`: the items are still what the file holds, so nesting gets its own message.
    @field_validator("any_of", mode="before")
    @classmethod
    def _no_nesting(cls, value: object) -> object:
        alternatives = value if isinstance(value, list) else []
        for alternative in alternatives:
            items = alternative if isinstance(alternative, list) else []
            if any(
                isinstance(item, AnyOf) or (isinstance(item, Mapping) and "any_of" in item)
                for item in items
            ):
                msg = "an alternative cannot hold any_of"
                raise ValueError(msg)
        return value


# Now that `Expectation` exists, pydantic can finish the model that refers to it.
AnyOf.model_rebuild()


def _hand_overs(expectations: list[Expectation]) -> set[bool]:
    """The values of `handed_over` that these expectations demand."""
    return {item.handed_over for item in expectations if isinstance(item, HandedOver)}


class EarlierExchange(_Model):
    """A question and its answer from before the case's question."""

    question: str
    answer: str


class CaseReminder(_Model):
    """A reminder that is stored before the run."""

    text: str
    due: _LocalDateTime


class CaseTask(_Model):
    """A background task that is running before the run."""

    name: str


class Case(_Model):
    id: str
    question: str
    # The oldest first.
    earlier: list[EarlierExchange] = Field(default_factory=list)
    # What exists before a run (EVST-B1); `report` is what a stand-in researcher says.
    reminders: list[CaseReminder] = Field(default_factory=list)
    tasks: list[CaseTask] = Field(default_factory=list)
    report: str | None = None
    # In a file that names a suite, `load_case_file` makes this 3 when it is not written.
    runs: int = Field(default=1, ge=1)
    expect: list[Expectation] = Field(min_length=1)
    # How the case counts and what a judge should know; no check of a run reads these.
    must_pass: bool = False
    covers: str | None = None
    judge: list[str] = Field(default_factory=list)

    @field_validator("expect")
    @classmethod
    def _one_way_only(cls, expect: list[Expectation]) -> list[Expectation]:
        # No run can be both handed over and not handed over. The case's own items
        # count with each alternative, but two alternatives may differ (EVAL-B35).
        own = _hand_overs(expect)
        alternatives = [one for item in expect if isinstance(item, AnyOf) for one in item.any_of]
        # The empty list stands for the case's own items alone.
        if any(len(own | _hand_overs(one)) > 1 for one in [[], *alternatives]):
            msg = "handed_over cannot be both true and false"
            raise ValueError(msg)
        return expect


class CaseFile(_Model):
    cases: list[Case] = Field(min_length=1)
    suite: str | None = None
    # The names of the prompts that the cases measure.
    prompts: list[str] = Field(default_factory=list)


# How often a case of a suite runs when it does not say.
_SUITE_RUNS = 3


def kind_of(expectation: Expectation) -> str:
    """The kind of an expectation, as the case file writes it: `contains`, `tool_call`, ..."""
    return str(_kind(expectation))


type _Location = tuple[int | str, ...]


def _repeated_keys(root: yaml.Node | None) -> list[tuple[_Location, str]]:
    """Find keys written twice in one mapping: `safe_load` silently keeps the last."""
    problems: list[tuple[_Location, str]] = []
    visited: set[int] = set()  # an alias can point back to a node that holds it

    def walk(node: yaml.Node, location: _Location) -> None:
        if id(node) in visited:
            return
        visited.add(id(node))
        if isinstance(node, yaml.MappingNode):
            seen: set[tuple[str, str]] = set()
            for key, value in node.value:
                if (key.tag, key.value) in seen:
                    problems.append(((*location, key.value), "key written twice"))
                seen.add((key.tag, key.value))
                walk(value, (*location, key.value))
        elif isinstance(node, yaml.SequenceNode):
            for index, item in enumerate(node.value):
                walk(item, (*location, index))

    if root is not None:
        walk(root, ())
    return problems


def _unreadable(root: yaml.Node | None) -> list[tuple[_Location, str]]:
    """Find the values PyYAML cannot make, as `!!bool foo` or the date `2026-13-45`."""
    problems: list[tuple[_Location, str]] = []
    visited: set[int] = set()

    def walk(node: yaml.Node, location: _Location) -> None:
        if id(node) in visited:
            return
        visited.add(id(node))
        found_before = len(problems)
        if isinstance(node, yaml.MappingNode):
            for key, value in node.value:
                # The merge key `<<` has meaning only inside its mapping, which is tried below.
                if key.tag != "tag:yaml.org,2002:merge":
                    walk(key, location)
                walk(value, (*location, str(key.value)))
        elif isinstance(node, yaml.SequenceNode):
            for index, item in enumerate(node.value):
                walk(item, (*location, index))
        if len(problems) > found_before:
            return  # the fault is deeper down and already noted
        try:
            yaml.SafeLoader("").construct_document(node)
        except Exception as error:
            written = repr(node.value) if isinstance(node, yaml.ScalarNode) else "a value"
            tag = node.tag.replace("tag:yaml.org,2002:", "!!")
            reason = " ".join(str(error).split())
            problems.append((location, f"{written} cannot be read as {tag}: {reason}"))

    if root is not None:
        walk(root, ())
    return problems


def _ids_from_nodes(root: yaml.Node | None) -> object:
    """What `_line` needs to name a case when the file cannot be loaded as data."""
    if not isinstance(root, yaml.MappingNode):
        return None
    lists = [value for key, value in root.value if key.value == "cases"]
    # With `cases` written twice there is no telling which list a case number is in.
    if len(lists) != 1 or not isinstance(lists[0], yaml.SequenceNode):
        return None
    ids: list[dict[str, str]] = []
    for case in lists[0].value:
        found: dict[str, str] = {}
        if isinstance(case, yaml.MappingNode):
            for key, value in case.value:
                if key.value == "id" and value.tag == "tag:yaml.org,2002:str":
                    found["id"] = value.value
        ids.append(found)
    return {"cases": ids}


def _line(data: object, location: _Location, problem: str) -> str:
    """One line of the message: the case, the field path and the problem."""
    parts: list[str] = []
    match location:
        case ("cases", int(index), *rest):
            label = f"case number {index + 1}"
            match data:
                case {"cases": list(items)}:
                    match items[index]:
                        case {"id": str(case_id)}:
                            label = f"case {case_id!r}"
            parts.append(label)
        case _:
            rest = list(location)
    if rest:
        parts.append(".".join(str(part) for part in rest))
    return ": ".join([*parts, problem])


def _without_tag(location: _Location) -> _Location:
    """pydantic puts the union tag after `expect.<n>`; the file has no such level.

    An item of an alternative is a union too, so it has a tag of its own.
    """
    match location:
        case ("cases", number, "expect", item, _, *rest):
            match rest:
                case ["any_of", alternative, inner, _, *more]:
                    rest = ["any_of", alternative, inner, *more]
            return ("cases", number, "expect", item, *rest)
    return location


def _repeated_ids(data: object) -> list[tuple[_Location, str]]:
    """Find ids used twice, in the plain data: a break elsewhere must not hide them."""
    match data:
        case {"cases": list(items)}:
            pass
        case _:
            return []
    problems: list[tuple[_Location, str]] = []
    ids: set[str] = set()
    for index, item in enumerate(items):
        match item:
            case {"id": str(case_id)}:
                if case_id in ids:
                    problems.append((("cases", index, "id"), "used by more than one case"))
                ids.add(case_id)
    return problems


def load_cases(path: Path) -> list[Case]:
    """The cases of a case file, as `load_case_file` gives them."""
    return load_case_file(path).cases


def load_case_file(path: Path) -> CaseFile:
    """Read a case file; raise CaseFileError before any case can be run."""
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as error:
        msg = f"the file is not UTF-8 text: {error}"
        raise CaseFileError(msg) from error

    # PyYAML lets plain Python errors out as well as its own (KeyError for `!!bool foo`),
    # so both steps below refuse the file on any error.
    try:
        # First only the tree of nodes: what is written, not yet turned into values.
        root = yaml.compose(text, Loader=yaml.SafeLoader)
    except Exception as error:
        msg = f"the file is not valid YAML: {' '.join(str(error).split())}"
        raise CaseFileError(msg) from error
    try:
        data: object = yaml.safe_load(text)
    except Exception as error:
        labels = _ids_from_nodes(root)
        lines = [_line(labels, location, problem) for location, problem in _unreadable(root)]
        raise CaseFileError("\n".join(lines)) from error

    repeated = _repeated_keys(root)
    # With `cases` written twice, `data` holds only the last list, so it cannot
    # say which id a repeated key belongs to: those cases are named by position.
    cases_twice = any(location == ("cases",) for location, _ in repeated)
    named = None if cases_twice else data
    problems = [_line(named, location, problem) for location, problem in repeated]
    case_file: CaseFile | None = None
    try:
        case_file = CaseFile.model_validate(data)
    except ValidationError as error:
        problems += [
            _line(data, _without_tag(detail["loc"]), detail["msg"]) for detail in error.errors()
        ]

    problems += [_line(data, location, problem) for location, problem in _repeated_ids(data)]

    # A file that did not validate has a problem line, so the second test never decides alone.
    if problems or case_file is None:
        raise CaseFileError("\n".join(problems))
    if case_file.suite is None:
        return case_file
    # `model_fields_set` holds the fields that the file wrote, so a written `runs: 1` stays.
    cases = [
        case if "runs" in case.model_fields_set else case.model_copy(update={"runs": _SUITE_RUNS})
        for case in case_file.cases
    ]
    return case_file.model_copy(update={"cases": cases})
