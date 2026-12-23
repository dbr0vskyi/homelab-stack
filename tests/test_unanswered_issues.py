"""Tests for the GitHub issues of cases, as ability-issues.spec.md states them.

`FakeGitHub` takes the place of `urllib.request.urlopen`, so the requests are the
real ones and nothing reaches the network.
"""

from __future__ import annotations

import asyncio
import io
import json
import logging
import urllib.error
import urllib.request
from collections.abc import Callable, Sequence
from datetime import UTC, datetime, timedelta
from email.message import Message
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlsplit

import anthropic
import pytest
from pydantic import SecretStr

from homespeaker.journal import Journal
from homespeaker.settings import Settings
from homespeaker.telegram.watch import Watch
from homespeaker.unanswered import WayIn, issues
from homespeaker.unanswered.cases import CHECK_CAUSES, Ability, Case, Cause
from homespeaker.unanswered.requests import FeatureRequest
from homespeaker.unanswered.requests import keep as keep_request
from homespeaker.unanswered.store import CaseStore, new_case_id
from tests.conftest import REPO_ROOT

TOKEN = "github-fake-token-for-tests"  # gitleaks:allow (fake value for tests)
BOT = "home-bot"
NOW = datetime(2026, 12, 22, 12, 0, tzinfo=UTC)
WEATHER = "Missing ability: weather"
MUSIC = "Missing ability: music"
AGENT = "Technical failure: agent, TimeoutError"
MISUNDERSTOOD = "Questions are misunderstood"
CONTRADICTED = "Answers are contradicted by a tool"
CAUSE_TITLES = {MISUNDERSTOOD: Cause.MISUNDERSTOOD, CONTRADICTED: Cause.CONTRADICTED}
BOTH_CAUSES = pytest.mark.parametrize(
    ("cause", "title"),
    [(cause, title) for title, cause in CAUSE_TITLES.items()],
    ids=["misunderstood", "contradicted"],
)


def marker_of(title: str) -> str:
    """The marker lines of an issue with this title; none for a title of another form."""
    if title in CAUSE_TITLES:
        return f"Cause: {CAUSE_TITLES[title]}"
    kind, _, subject = title.partition(": ")
    if kind == "Missing ability":
        return f"Ability: {subject}"
    if kind == "Technical failure":
        stage, _, failure = subject.partition(", ")
        return f"Stage: {stage}\nKind of failure: {failure}"
    return ""


class FakeGitHub:
    """The issues of one repository, and the requests made for them."""

    def __init__(self) -> None:
        self.issues: list[dict[str, Any]] = []
        self.requests: list[urllib.request.Request] = []
        # For a method and path: an error status, 0 for no connection, or `None`.
        self.fail: Callable[[str, str], int | None] = lambda method, path: None
        # Change the issues and then lose the reply.
        self.loses_replies = False

    def add(
        self,
        title: str,
        *,
        state: str = "open",
        author: str = BOT,
        closed_at: datetime | None = None,
        pull_request: bool = False,
        body: str | None = None,
    ) -> dict[str, Any]:
        number = len(self.issues) + 1
        issue: dict[str, Any] = {
            "number": number,
            "title": title,
            # Without a text of its own, an issue holds what the bot writes under its title.
            "body": marker_of(title) if body is None else body,
            "state": state,
            "user": {"login": author},
            "closed_at": None if closed_at is None else closed_at.isoformat(),
            "html_url": f"https://github.invalid/issues/{number}",
        }
        if pull_request:
            issue["pull_request"] = {}
        self.issues.append(issue)
        return issue

    def states(self) -> list[tuple[str, str]]:
        return [(issue["title"], issue["state"]) for issue in self.issues]

    def sent(self, method: str) -> list[dict[str, Any]]:
        """The bodies of the requests of one method."""
        return [
            json.loads(request.data)  # type: ignore[arg-type]
            for request in self.requests
            if request.get_method() == method
        ]

    def __call__(self, request: urllib.request.Request, *, timeout: float) -> io.BytesIO:
        assert timeout > 0
        self.requests.append(request)
        address = urlsplit(request.full_url)
        method = request.get_method()
        status = self.fail(method, address.path)
        if status == 0:
            raise urllib.error.URLError("unreachable")
        if status is not None:
            body = io.BytesIO(b'{"message": "Quagga"}')
            raise urllib.error.HTTPError(request.full_url, status, "no", Message(), body)
        reply: object
        if address.path == "/user":
            reply = {"login": BOT}
        elif method == "GET":
            query = dict(parse_qsl(address.query))
            found = [
                issue
                for issue in self.issues
                if issue["user"]["login"] == query.get("creator", issue["user"]["login"])
                and (query.get("state") == "all" or issue["state"] == "open")
            ]
            size, page = int(query.get("per_page", 30)), int(query.get("page", 1))
            reply = found[(page - 1) * size : page * size]
        else:
            assert isinstance(request.data, bytes)
            sent = json.loads(request.data)
            if method == "POST":
                reply = self.add(sent["title"], body=sent["body"])
            else:
                assert method == "PATCH"
                reply = self.issues[int(address.path.rsplit("/", 1)[1]) - 1]
                reply.update(state=sent["state"])
            if self.loses_replies:
                raise urllib.error.URLError("the reply was lost")
        return io.BytesIO(json.dumps(reply).encode())


@pytest.fixture
def github(monkeypatch: pytest.MonkeyPatch) -> FakeGitHub:
    fake = FakeGitHub()
    monkeypatch.setattr(urllib.request, "urlopen", fake)
    return fake


def case(
    ability: Ability | None = None,
    *,
    cause: Cause | None = None,
    way_in: WayIn = WayIn.SPEAKER,
    days_ago: float = 0,
    stage: str | None = None,
    kind: str | None = None,
) -> Case:
    if cause is None:
        cause = Cause.FAILED if ability is None else Cause.LACKED
    if cause in CHECK_CAUSES:
        # A case that a check finds always names an ability.
        ability = ability or Ability.OTHER
    if cause is Cause.FAILED:
        stage, kind = stage or "agent", kind or "TimeoutError"
    at = NOW - timedelta(days=days_ago)
    return Case(
        id=new_case_id(at),
        at=at,
        way_in=way_in,
        cause=cause,
        ability=ability,
        stage=stage,
        kind=kind,
    )


def request(ability: Ability = Ability.MUSIC, *, days_ago: float = 0) -> FeatureRequest:
    at = NOW - timedelta(days=days_ago)
    return FeatureRequest(
        id=new_case_id(at),
        at=at,
        way_in=WayIn.SPEAKER,
        ability=ability,
        title="Quagga",
        what_it_should_do="Play the Quagga song.",
    )


def run(*cases: Case, requests: Sequence[FeatureRequest] = ()) -> list[str]:
    return issues.run(list(cases), issues.GitHub(SecretStr(TOKEN)), requests)


# What an issue opens with where only feature requests miss the ability.
ASKED_FOR = "The home was asked for something it cannot do yet."


# ISS-AC1, ISS-AC13, ISS-AC21, AC 3
def test_a_request_opens_the_issue_of_its_ability(github: FakeGitHub) -> None:
    links = run(requests=[request(), request()])

    assert github.states() == [(MUSIC, "open")]
    assert links == [github.issues[0]["html_url"]]
    assert github.issues[0]["body"] == f"{ASKED_FOR}\n\nAbility: music"


# ISS-AC23, ISS-AC21, AC 3
def test_a_case_and_a_request_of_one_ability_get_one_issue(github: FakeGitHub) -> None:
    run(case(Ability.MUSIC), requests=[request()])

    assert github.states() == [(MUSIC, "open")]
    assert github.issues[0]["body"] == (
        "The home could not answer a question.\n\nAbility: music\nCauses: lacked a tool or data"
    )


# ISS-AC2, AC 3
def test_a_request_opens_no_second_issue(github: FakeGitHub) -> None:
    github.add(MUSIC)

    assert run(requests=[request()]) == []
    assert github.sent("POST") == github.sent("PATCH") == []


@pytest.mark.parametrize(
    ("closed_days_ago", "state"),
    [(1, "open"), (-1, "closed")],
    ids=["later request", "earlier request"],
)
# ISS-AC3, ISS-AC20, AC 3
def test_a_closed_issue_is_reopened_for_a_later_request(
    github: FakeGitHub, closed_days_ago: int, state: str
) -> None:
    closed_at = NOW - timedelta(days=closed_days_ago)
    issue = github.add(MUSIC, state="closed", closed_at=closed_at)
    text = issue["body"]

    links = run(requests=[request()])

    assert (issue["title"], issue["state"], issue["body"]) == (MUSIC, state, text)
    assert links == ([issue["html_url"]] if state == "open" else [])


# ISS-AC4, AC 3
def test_a_request_for_other_gets_no_issue(github: FakeGitHub) -> None:
    github.add("Missing ability: other", state="closed", closed_at=NOW - timedelta(days=1))

    assert run(requests=[request(Ability.OTHER)]) == []
    assert github.states() == [("Missing ability: other", "closed")]


# ISS-AC20
def test_a_later_case_leaves_the_issue_of_a_request_as_written(github: FakeGitHub) -> None:
    run(requests=[request()])
    text = github.issues[0]["body"]

    run(case(Ability.MUSIC), requests=[request()])

    assert [(issue["title"], issue["body"]) for issue in github.issues] == [(MUSIC, text)]
    assert github.sent("PATCH") == []


# ISS-AC1, AC 8
def test_each_missing_ability_gets_one_issue(github: FakeGitHub) -> None:
    links = run(case(Ability.WEATHER), case(Ability.WEATHER), case(Ability.MUSIC))

    assert sorted(github.states()) == [(MUSIC, "open"), (WEATHER, "open")]
    assert sorted(links) == sorted(issue["html_url"] for issue in github.issues)


@pytest.mark.parametrize(
    ("title", "cases"),
    [
        (WEATHER, [case(Ability.WEATHER)]),
        (AGENT, [case(), case(), case()]),
        (MISUNDERSTOOD, [case(Ability.WEATHER, cause=Cause.MISUNDERSTOOD)] * 2),
        (CONTRADICTED, [case(Ability.WEATHER, cause=Cause.CONTRADICTED)] * 2),
    ],
    ids=["ability", "failure", "misunderstood", "contradicted"],
)
# ISS-AC2, AC 8; ISS-AC16, AC 1, AC 2
def test_an_open_issue_gets_no_second_one(
    github: FakeGitHub, title: str, cases: list[Case]
) -> None:
    # On the second page of the listing, after a closed one of the same title.
    github.add(title, state="closed", closed_at=NOW - timedelta(days=30))
    for number in range(120):
        github.add(f"Something else {number}")
    github.add(title)

    assert run(*cases) == []
    assert github.sent("POST") == github.sent("PATCH") == []


# ISS-AC1, AC 8
def test_a_pull_request_is_no_issue(github: FakeGitHub) -> None:
    github.add(WEATHER, pull_request=True)

    run(case(Ability.WEATHER))

    assert [sent["title"] for sent in github.sent("POST")] == [WEATHER]


@pytest.mark.parametrize(
    ("closed_days_ago", "state"), [(1, "open"), (-1, "closed")], ids=["later case", "earlier case"]
)
@pytest.mark.parametrize(
    ("title", "noted"),
    [
        (WEATHER, case(Ability.WEATHER)),
        (MISUNDERSTOOD, case(Ability.WEATHER, cause=Cause.MISUNDERSTOOD)),
        (CONTRADICTED, case(Ability.WEATHER, cause=Cause.CONTRADICTED)),
    ],
    ids=["ability", "misunderstood", "contradicted"],
)
# ISS-AC3, AC 8; ISS-AC17, AC 1, AC 2
def test_a_closed_issue_is_reopened_for_a_later_case(
    github: FakeGitHub, title: str, noted: Case, closed_days_ago: int, state: str
) -> None:
    issue = github.add(title, state="closed", closed_at=NOW - timedelta(days=closed_days_ago))

    links = run(noted)

    assert github.states() == [(title, state)]
    assert links == ([issue["html_url"]] if state == "open" else [])


@BOTH_CAUSES
@pytest.mark.parametrize("ability", [Ability.WEATHER, Ability.OTHER], ids=["an ability", "other"])
# ISS-AC16, ISS-AC19, AC 1, AC 2
def test_one_case_opens_the_issue_of_its_cause(
    github: FakeGitHub, ability: Ability, cause: Cause, title: str
) -> None:
    links = run(case(ability, cause=cause))

    assert github.states() == [(title, "open")]
    assert links == [github.issues[0]["html_url"]]


@BOTH_CAUSES
# ISS-AC22, AC 1, AC 2
def test_an_ability_issue_that_mentions_the_cause_does_not_stand_for_it(
    github: FakeGitHub, cause: Cause, title: str
) -> None:
    github.add(WEATHER, body=f"Ability: weather\nCauses: {cause}")

    run(case(Ability.WEATHER, cause=cause))

    assert github.states() == [(WEATHER, "open"), (title, "open")]


@BOTH_CAUSES
# ISS-AC15, ISS-AC4, AC 1, AC 2
def test_a_case_of_a_cause_asks_for_no_ability(
    github: FakeGitHub, cause: Cause, title: str
) -> None:
    run(case(Ability.WEATHER, cause=cause), case(Ability.OTHER, cause=cause))

    assert github.states() == [(title, "open")]

    github.issues.clear()
    github.add(WEATHER, state="closed", closed_at=NOW - timedelta(days=1))
    run(case(Ability.WEATHER, cause=cause))

    assert github.states() == [(WEATHER, "closed"), (title, "open")]


# ISS-AC20, AC 1
def test_reopening_the_issue_of_a_cause_keeps_its_title_and_text(github: FakeGitHub) -> None:
    text = "Cause: misunderstood\nWays in: speaker"
    issue = github.add(MISUNDERSTOOD, state="closed", closed_at=NOW - timedelta(days=1), body=text)

    run(case(cause=Cause.MISUNDERSTOOD, way_in=WayIn.TELEGRAM))

    assert (issue["title"], issue["state"], issue["body"]) == (MISUNDERSTOOD, "open", text)
    assert github.sent("PATCH") == [{"state": "open", "state_reason": "reopened"}]


# ISS-AC20
def test_a_further_case_leaves_an_open_ability_issue_as_written(github: FakeGitHub) -> None:
    text = "Ability: weather\nCauses: could not help"
    issue = github.add(WEATHER, body=text)

    run(case(Ability.WEATHER, cause=Cause.LACKED))

    assert (issue["title"], issue["body"]) == (WEATHER, text)
    assert github.sent("PATCH") == github.sent("POST") == []


@pytest.mark.parametrize(
    ("cause", "opening"),
    [
        (Cause.MISUNDERSTOOD, "The home took a question for a different one."),
        (
            Cause.CONTRADICTED,
            "The home gave an answer that one of its own tools showed to be wrong.",
        ),
    ],
    ids=["misunderstood", "contradicted"],
)
# ISS-AC18, ISS-AC13, AC 1, AC 2
def test_the_issue_of_a_cause_holds_its_cause_and_the_ways_in(
    github: FakeGitHub, cause: Cause, opening: str
) -> None:
    run(
        case(Ability.WEATHER, cause=cause, way_in=WayIn.TELEGRAM),
        case(Ability.TIMERS, cause=cause),
        case(Ability.OTHER, cause=cause),
    )

    [sent] = github.sent("POST")
    assert sent["body"] == f"{opening}\n\nCause: {cause}\nWays in: speaker, Telegram"


@pytest.mark.parametrize(
    ("other", "named"),
    [
        (Cause.MISUNDERSTOOD, ["could not help"]),
        (Cause.LACKED, ["could not help", "lacked a tool or data"]),
    ],
    ids=["beside a misunderstood case", "two causes"],
)
# ISS-AC21, AC 1
def test_the_issue_of_an_ability_names_the_causes_of_its_own_cases(
    github: FakeGitHub, other: Cause, named: list[str]
) -> None:
    run(case(Ability.WEATHER, cause=Cause.COULD_NOT_HELP), case(Ability.WEATHER, cause=other))

    [body] = [sent["body"] for sent in github.sent("POST") if sent["title"] == WEATHER]
    assert f"Causes: {', '.join(named)}" in body.splitlines()


# ISS-AC4, AC 8
def test_other_gets_no_issue(github: FakeGitHub) -> None:
    github.add("Missing ability: other", state="closed", closed_at=NOW - timedelta(days=1))

    assert run(case(Ability.OTHER), case(Ability.OTHER), case(Ability.OTHER)) == []
    assert github.states() == [("Missing ability: other", "closed")]


@pytest.mark.parametrize(
    ("days_ago", "opened"),
    [((0, 1), 0), ((0, 1, 7), 1), ((0, 4, 8), 0), ((0, 10, 11, 12), 1)],
    ids=["two", "three in 7 days", "spread over 8 days", "three earlier ones"],
)
# ISS-AC5, AC 8
def test_a_technical_failure_gets_an_issue_after_three_cases(
    github: FakeGitHub, days_ago: tuple[int, ...], opened: int
) -> None:
    run(*(case(days_ago=days) for days in days_ago))

    assert github.states() == [(AGENT, "open")] * opened


@pytest.mark.parametrize(
    ("stage", "kind"),
    [
        # A failed run of the smart agent.
        ("brain", "limit"),
        ("brain", "NoAnswerError"),
        ("brain", "NoPrice"),
        ("brain", anthropic.RateLimitError.__name__),
        ("brain", anthropic.InternalServerError.__name__),
        ("brain", anthropic.AuthenticationError.__name__),
        # The smart agent is not reached, or closes the connection with no reply.
        ("connection", "FileNotFoundError"),
        ("connection", "ConnectionRefusedError"),
        ("connection", "ValidationError"),
    ],
)
# ISS-AC5, AC 8
def test_a_failure_of_the_smart_agent_is_named(github: FakeGitHub, stage: str, kind: str) -> None:
    run(*(case(stage=stage, kind=kind) for _ in range(3)))

    assert github.states() == [(f"Technical failure: {stage}, {kind}", "open")]
    [sent] = github.sent("POST")
    assert f"Stage: {stage}" in sent["body"]
    assert f"Kind of failure: {kind}" in sent["body"]


# ISS-AC5, AC 8
def test_each_failure_of_the_smart_agent_gets_its_own_issue(github: FakeGitHub) -> None:
    run(
        *(case(stage="brain", kind="limit") for _ in range(3)),
        *(case(stage="connection", kind="ConnectionRefusedError") for _ in range(3)),
    )

    assert sorted(github.states()) == [
        ("Technical failure: brain, limit", "open"),
        ("Technical failure: connection, ConnectionRefusedError", "open"),
    ]


@pytest.mark.parametrize(
    ("days_ago", "state"),
    [((0, 1), "closed"), ((0, 1, 6), "closed"), ((0, 1, 2), "open")],
    ids=["two since", "one before the closing", "three since"],
)
# ISS-AC6, AC 8
def test_a_closed_failure_is_reopened_after_three_more_cases(
    github: FakeGitHub, days_ago: tuple[int, ...], state: str
) -> None:
    github.add(AGENT, state="closed", closed_at=NOW - timedelta(days=5))

    run(*(case(days_ago=days) for days in days_ago))

    assert github.states() == [(AGENT, state)]


@pytest.mark.parametrize(
    ("title", "noted"),
    [
        (WEATHER, case(Ability.WEATHER)),
        (MISUNDERSTOOD, case(cause=Cause.MISUNDERSTOOD)),
        (CONTRADICTED, case(cause=Cause.CONTRADICTED)),
    ],
    ids=["ability", "misunderstood", "contradicted"],
)
# ISS-AC8, AC 8, AC 1, AC 2
def test_the_bot_finds_its_own_issue_and_no_other_accounts(
    github: FakeGitHub, title: str, noted: Case
) -> None:
    github.add(title, author="a-stranger", state="closed", closed_at=NOW - timedelta(days=1))

    run(noted)
    run(noted)  # nothing is kept from the first run

    assert github.states() == [(title, "closed"), (title, "open")]
    assert github.issues[0]["user"]["login"] == "a-stranger"


@pytest.mark.parametrize("state", ["open", "closed"])
@pytest.mark.parametrize(
    ("title", "cases"),
    [
        (WEATHER, [case(Ability.WEATHER)]),
        (AGENT, [case(), case(), case()]),
        (MISUNDERSTOOD, [case(cause=Cause.MISUNDERSTOOD)]),
        (CONTRADICTED, [case(cause=Cause.CONTRADICTED)]),
    ],
    ids=["ability", "failure", "misunderstood", "contradicted"],
)
# ISS-AC8, AC 7, AC 1, AC 2
def test_an_issue_is_found_by_its_marker_whatever_its_title(
    github: FakeGitHub, title: str, cases: list[Case], state: str
) -> None:
    closed_at = NOW - timedelta(days=5) if state == "closed" else None
    stranger = github.add(
        title, author="a-stranger", state="closed", closed_at=NOW - timedelta(days=1)
    )
    github.add("Something else")["body"] = None  # as GitHub sends an issue with no text
    # GitHub's web page ends the lines of an edited text with CRLF.
    text = f"An opening.\n\n{marker_of(title)}\nMore words.".replace("\n", "\r\n")
    issue = github.add("A changed title", state=state, closed_at=closed_at, body=text)

    links = run(*cases)

    assert github.sent("POST") == []
    assert issue["state"] == "open"
    assert links == ([issue["html_url"]] if state == "closed" else [])
    assert stranger["state"] == "closed"


@pytest.mark.parametrize(
    ("body", "cases"),
    [
        ("Ability: weather and more", [case(Ability.WEATHER)]),
        ("Stage: agent\nKind of failure: TimeoutErrorToo", [case(), case(), case()]),
    ],
    ids=["ability", "failure"],
)
def test_a_marker_inside_a_longer_line_does_not_match(
    github: FakeGitHub, body: str, cases: list[Case]
) -> None:
    github.add("A changed title", body=body)

    run(*cases)

    assert len(github.sent("POST")) == 1


# ISS-AC13, AC 7
def test_an_opened_issue_holds_its_marker_as_whole_lines(github: FakeGitHub) -> None:
    unlisted = [case(kind="Quagga") for _ in range(3)]

    run(case(Ability.WEATHER), case(), case(), case(), *unlisted)

    opened = {sent["title"]: sent["body"].splitlines() for sent in github.sent("POST")}
    assert "Ability: weather" in opened[WEATHER]
    assert {"Stage: agent", "Kind of failure: TimeoutError"} <= set(opened[AGENT])
    other = opened["Technical failure: agent, other"]
    assert {"Stage: agent", "Kind of failure: other"} <= set(other)


def warnings(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [record.getMessage() for record in caplog.records if record.levelno == logging.WARNING]


@pytest.mark.parametrize("path", ["/user", f"/repos/{issues.REPOSITORY}/issues"])
@pytest.mark.parametrize("status", [0, 401], ids=["unreachable", "refused"])
# ISS-AC9, AC 10
def test_a_run_that_cannot_look_ends_and_the_next_one_opens(
    github: FakeGitHub, caplog: pytest.LogCaptureFixture, path: str, status: int
) -> None:
    github.fail = lambda method, asked: status if (method, asked) == ("GET", path) else None

    assert run(case(Ability.WEATHER)) == []
    assert github.issues == []
    assert len(warnings(caplog)) == 1

    github.fail = lambda method, asked: None
    assert len(run(case(Ability.WEATHER))) == 1


@pytest.mark.parametrize("method", ["POST", "PATCH"], ids=["open", "reopen"])
@pytest.mark.parametrize("status", [0, 401, 500], ids=["unreachable", "refused", "error"])
@pytest.mark.parametrize(
    ("titles", "cases"),
    [
        ((WEATHER, MUSIC), [case(Ability.WEATHER), case(Ability.MUSIC)]),
        (
            (MISUNDERSTOOD, CONTRADICTED),
            [case(cause=Cause.MISUNDERSTOOD), case(cause=Cause.CONTRADICTED)],
        ),
    ],
    ids=["abilities", "causes"],
)
# ISS-AC9, AC 10, AC 1, AC 2
def test_a_failed_change_waits_for_the_next_run_and_the_others_go_on(
    github: FakeGitHub,
    caplog: pytest.LogCaptureFixture,
    titles: tuple[str, str],
    cases: list[Case],
    method: str,
    status: int,
) -> None:
    if method == "PATCH":
        for title in titles:
            github.add(title, state="closed", closed_at=NOW - timedelta(days=1))
    failed: list[str] = []

    def fail_the_first(asked: str, path: str) -> int | None:
        if asked != method or failed:
            return None
        failed.append(path)
        return status

    github.fail = fail_the_first

    assert len(run(*cases)) == 1
    assert len(github.sent(method)) == 2  # one for each subject, none sent twice
    [warning] = warnings(caplog)
    assert "Quagga" not in warning
    assert TOKEN not in warning

    assert len(run(*cases)) == 1
    assert sorted(github.states()) == sorted((title, "open") for title in titles)


@pytest.mark.parametrize(
    ("title", "noted"),
    [
        (WEATHER, case(Ability.WEATHER)),
        (MISUNDERSTOOD, case(cause=Cause.MISUNDERSTOOD)),
        (CONTRADICTED, case(cause=Cause.CONTRADICTED)),
    ],
    ids=["ability", "misunderstood", "contradicted"],
)
# ISS-AC9, AC 10, AC 1, AC 2
def test_a_lost_reply_gives_no_second_issue(github: FakeGitHub, title: str, noted: Case) -> None:
    github.loses_replies = True
    assert run(noted) == []

    github.loses_replies = False
    assert run(noted) == []
    assert github.states() == [(title, "open")]


class Bot:
    """The bot's watch at a time the test sets, and what it told the owner."""

    def __init__(self) -> None:
        self.now = datetime(2026, 12, 22, 7, 59, tzinfo=UTC)  # 8:59 in Warsaw
        self.sent: list[str] = []
        self.start()

    def start(self) -> None:
        async def send(text: str) -> None:
            self.sent.append(text)

        settings = Settings()
        self.watch = Watch(settings, Journal(settings), send, now=lambda: self.now)

    def keep(
        self, ability: Ability | None = None, /, cause: Cause | None = None, **texts: str
    ) -> None:
        if cause is None:
            cause = Cause.LACKED if ability else Cause.FAILED
        CaseStore(Settings(), now=lambda: self.now).add(
            way_in=WayIn.SPEAKER, cause=cause, ability=ability, **texts
        )

    def ask(self, ability: Ability, title: str = "A wish") -> None:
        """Keep a feature request now."""
        keep_request(
            Settings(),
            title=title,
            what_it_should_do=f"{title}, every morning.",
            ability=ability,
            way_in=WayIn.SPEAKER,
            now=lambda: self.now,
        )

    def check(self, **later: float) -> None:
        self.now += timedelta(**later)
        asyncio.run(self.watch.check())


@pytest.fixture
def token(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GITHUB_ISSUES_TOKEN", TOKEN)


@pytest.mark.usefixtures("token")
# ISS-AC7, AC 9, AC 5; AC 4 (feature requests)
def test_an_issue_holds_fixed_words_and_closed_lists_only(github: FakeGitHub) -> None:
    # `Any`: mypy would else check these strings against `cause` too.
    heard: dict[str, Any] = {"question": "Quagga?", "answer": "No Quagga."}
    words: dict[str, Any] = {**heard, "explanation": "Quagga is missing."}
    github.add(MUSIC, state="closed", closed_at=NOW - timedelta(days=1))
    bot = Bot()
    bot.keep(Ability.WEATHER, **words)
    bot.keep(Ability.MUSIC, **words)
    bot.keep(Ability.WEATHER, cause=Cause.MISUNDERSTOOD, **words)
    bot.keep(Ability.WEATHER, cause=Cause.CONTRADICTED, **words)
    for _ in range(3):
        # A failed question is a case by rule: no check explains it.
        bot.keep(stage="agent", kind="QuaggaError", **heard)
        bot.keep(stage="Quagga stage", kind="QuaggaError", **heard)
    bot.ask(Ability.MUSIC, "Play Quagga")
    bot.ask(Ability.TIMERS, "Time the Quagga")

    bot.check(hours=1)

    for request in github.requests:
        whole = f"{request.full_url} {request.header_items()} {request.data!r}"
        assert "Quagga" not in whole
    opened = {sent["title"]: sent["body"] for sent in github.sent("POST")}
    failures = ["Technical failure: agent, other", "Technical failure: other, other"]
    timers = "Missing ability: timers"  # asked for by a feature request alone
    assert sorted(opened) == sorted([WEATHER, timers, *failures, MISUNDERSTOOD, CONTRADICTED])
    assert "lacked a tool or data" in opened[WEATHER]
    for title, body in opened.items():
        assert not any(character.isdigit() for character in title + body)
    assert github.sent("PATCH") == [{"state": "open", "state_reason": "reopened"}]


@pytest.mark.usefixtures("token")
@pytest.mark.parametrize("reachable", [True, False], ids=["reachable", "unreachable"])
# ISS-AC1, AC 8; ISS-AC9, AC 10; ISS-AC14
def test_the_bot_makes_one_run_a_day_from_nine(github: FakeGitHub, reachable: bool) -> None:
    if not reachable:
        github.fail = lambda method, path: 0
    bot = Bot()
    bot.keep(Ability.WEATHER)
    bot.check()
    assert github.requests == []

    bot.check(minutes=1)
    assert github.states() == ([(WEATHER, "open")] if reachable else [])
    asked = len(github.requests)
    assert asked

    github.fail = lambda method, path: None
    bot.keep(Ability.MUSIC)
    bot.check(hours=1)
    bot.start()
    bot.check(hours=1)
    assert len(github.requests) == asked

    bot.check(days=1)
    assert sorted(github.states()) == [(MUSIC, "open"), (WEATHER, "open")]


@pytest.mark.usefixtures("token")
# ALR-AC9, AC 1, AC 2
def test_the_message_about_cases_links_the_issues_of_the_causes(github: FakeGitHub) -> None:
    bot = Bot()
    bot.keep(Ability.WEATHER, cause=Cause.MISUNDERSTOOD)
    bot.keep(Ability.WEATHER, cause=Cause.CONTRADICTED)

    bot.check(hours=1)

    assert sorted(github.states()) == [(CONTRADICTED, "open"), (MISUNDERSTOOD, "open")]
    [message] = bot.sent
    for issue in github.issues:
        assert issue["html_url"] in message.splitlines()


# ISS-AC10, AC 10
def test_without_the_token_nothing_goes_to_github(clean_env: Path, github: FakeGitHub) -> None:
    bot = Bot()
    bot.keep(Ability.WEATHER)

    bot.check(hours=1)

    assert github.requests == []
    assert len(CaseStore(Settings(), now=lambda: bot.now).kept()) == 1
    [message] = bot.sent
    assert "weather" in message


@pytest.mark.usefixtures("token")
# ISS-AC12, AC 5
def test_with_no_kept_days_nothing_goes_to_github(
    github: FakeGitHub, monkeypatch: pytest.MonkeyPatch
) -> None:
    bot = Bot()
    bot.keep(Ability.WEATHER)
    monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")
    bot.start()

    bot.check(hours=1)

    assert github.requests == []
    assert bot.sent == []


@pytest.mark.usefixtures("token")
# ISS-AC12, AC 3
def test_with_no_kept_days_a_request_opens_and_reopens_its_issue(
    github: FakeGitHub, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")
    bot = Bot()
    bot.ask(Ability.MUSIC)

    bot.check(hours=1)

    assert github.states() == [(MUSIC, "open")]
    github.issues[0].update(state="closed", closed_at=bot.now.isoformat())
    bot.now += timedelta(hours=1)  # asked for after the closing
    bot.ask(Ability.MUSIC)
    bot.check(days=1)

    assert github.states() == [(MUSIC, "open")]


# ISS-AC11, AC 14
def test_the_setup_guide_says_how_to_make_the_token() -> None:
    guide = (REPO_ROOT / "docs/setup-guide.md").read_text(encoding="utf-8")
    bot_part = guide.split("\n## The Telegram bot\n")[1].split("\n## ")[0]

    for named in (
        "fine-grained",
        "this repository only",
        "Issues: Read and write",
        "GITHUB_ISSUES_TOKEN",
    ):
        assert named in bot_part
