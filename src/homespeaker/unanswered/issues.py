"""GitHub issues built from cases and feature requests (ability-issues.spec.md).

The repository is public and a question or a feature request can hold anything,
so a title and a text are made of fixed words and the names on the closed lists,
never of what anybody says in free text.

An issue is found again, whatever its title, by its marker: the whole lines of its
text that name the cause, the ability, or the stage and kind of failure. Only issues that the
token's account opened count. Nothing about them is kept here, so lost data or a
lost reply gives no second one.
"""

from __future__ import annotations

import http.client
import json
import logging
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Sequence
from datetime import datetime, timedelta
from typing import Literal

from pydantic import AwareDatetime, BaseModel, SecretStr, TypeAdapter

from homespeaker.unanswered.cases import Ability, Case, Cause, WayIn, named_failure
from homespeaker.unanswered.requests import FeatureRequest

REPOSITORY = "dbr0vskyi/homelab-stack"
_API = "https://api.github.com"
_ISSUES = f"/repos/{REPOSITORY}/issues"
_TIMEOUT_SECONDS = 30.0
_PAGE = 100
_OPENING = "The home could not answer a question."
# For an ability that only feature requests miss.
_ASKED_FOR = "The home was asked for something it cannot do yet."
# The causes that have an issue of their own: its title and its opening line.
_CAUSE_ISSUES = {
    Cause.MISUNDERSTOOD: (
        "Questions are misunderstood",
        "The home took a question for a different one.",
    ),
    Cause.CONTRADICTED: (
        "Answers are contradicted by a tool",
        "The home gave an answer that one of its own tools showed to be wrong.",
    ),
}
# A technical failure gets an issue after this many cases within this time.
_FAILURES = 3
_WITHIN = timedelta(days=7)
# What a request or its reply can raise. A reply of an unexpected shape is a `ValueError`.
_REQUEST_ERRORS = (OSError, ValueError, http.client.HTTPException)

logger = logging.getLogger(__name__)


class _User(BaseModel):
    login: str


class _Issue(BaseModel):
    number: int
    title: str
    state: Literal["open", "closed"]
    html_url: str
    # GitHub sends `null` for an issue with no text.
    body: str | None = None
    closed_at: AwareDatetime | None = None
    # Only a pull request has this key: GitHub lists them among the issues.
    pull_request: dict[str, object] | None = None


class GitHub:
    """The requests to GitHub's REST API that the issues need."""

    def __init__(self, token: SecretStr) -> None:
        self._token = token

    def login(self) -> str:
        """The name of the token's account."""
        return _User.model_validate_json(self._request("GET", "/user")).login

    def issues(self, creator: str) -> list[_Issue]:
        """Every issue that `creator` opened, open and closed."""
        found: list[_Issue] = []
        page = 1
        while True:
            query = urllib.parse.urlencode(
                {"state": "all", "creator": creator, "per_page": _PAGE, "page": page}
            )
            reply = self._request("GET", f"{_ISSUES}?{query}")
            items = TypeAdapter(list[_Issue]).validate_json(reply)
            found += [issue for issue in items if issue.pull_request is None]
            if len(items) < _PAGE:
                return found
            page += 1

    def open(self, title: str, body: str) -> str:
        """Open an issue and return its link."""
        reply = self._request("POST", _ISSUES, {"title": title, "body": body})
        return _Issue.model_validate_json(reply).html_url

    def reopen(self, number: int) -> str:
        """Reopen a closed issue and return its link."""
        change = {"state": "open", "state_reason": "reopened"}
        reply = self._request("PATCH", f"{_ISSUES}/{number}", change)
        return _Issue.model_validate_json(reply).html_url

    def _request(self, method: str, path: str, payload: dict[str, str] | None = None) -> bytes:
        headers = {
            "Authorization": f"Bearer {self._token.get_secret_value()}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "homespeaker",
        }
        data = None
        if payload is not None:
            data = json.dumps(payload).encode()
            headers["Content-Type"] = "application/json"
        # The address is fixed and `https`, which is what S310 asks to make sure of.
        request = urllib.request.Request(  # noqa: S310
            _API + path, data=data, headers=headers, method=method
        )
        with urllib.request.urlopen(request, timeout=_TIMEOUT_SECONDS) as response:  # noqa: S310
            body: bytes = response.read()
        return body


def run(
    cases: Sequence[Case], github: GitHub, requests: Sequence[FeatureRequest] = ()
) -> list[str]:
    """Open and reopen the issues the cases and feature requests call for.

    Returns their links. A request to GitHub that fails is not tried again: the
    next day's run finds the same cases and does what is still missing.
    """
    try:
        issues = github.issues(github.login())
    except _REQUEST_ERRORS as error:
        _warn(error)
        return []
    links = []
    causes: dict[Cause, list[Case]] = {}
    abilities: dict[Ability, list[Case]] = {}
    failures: dict[tuple[str, str], list[Case]] = {}
    for case in cases:
        # The cause comes first: such a case asks for no ability, whatever it names.
        if case.cause in _CAUSE_ISSUES:
            causes.setdefault(case.cause, []).append(case)
        elif case.ability is None:
            failures.setdefault(named_failure(case), []).append(case)
        elif case.ability is not Ability.OTHER:
            abilities.setdefault(case.ability, []).append(case)

    # Of a feature request only the ability and the time are read, never its words.
    asked: dict[Ability, list[datetime]] = {}
    for request in requests:
        if request.ability is not Ability.OTHER:
            asked.setdefault(request.ability, []).append(request.at)

    # Each ability once, whether cases, feature requests or both miss it.
    for ability in dict.fromkeys([*abilities, *asked]):
        title = f"Missing ability: {ability}"
        marker = f"Ability: {ability}"
        missed = abilities.get(ability, [])
        if missed:
            named = ", ".join(sorted({case.cause.value for case in missed}))
            body = "\n".join([_OPENING, "", marker, f"Causes: {named}"])
        else:
            body = "\n".join([_ASKED_FOR, "", marker])
        times = [case.at for case in missed] + asked.get(ability, [])
        if link := _open_or_reopen(github, issues, title, marker, body, times):
            links.append(link)

    for cause, noted in causes.items():
        title, opening = _CAUSE_ISSUES[cause]
        marker = f"Cause: {cause}"
        # In the order of `WayIn`, each way in once.
        ways_in = ", ".join(way for way in WayIn if any(case.way_in is way for case in noted))
        body = "\n".join([opening, "", marker, f"Ways in: {ways_in}"])
        times = [case.at for case in noted]
        if link := _open_or_reopen(github, issues, title, marker, body, times):
            links.append(link)

    for (stage, kind), noted in failures.items():
        title = f"Technical failure: {stage}, {kind}"
        lines = [f"Stage: {stage}", f"Kind of failure: {kind}"]
        body = "\n".join([_OPENING, "", *lines])
        issue = _find(issues, lines)
        try:
            if issue is None:
                if _repeated(noted):
                    links.append(github.open(title, body))
            elif (closed := _closed_at(issue)) and _repeated([c for c in noted if c.at > closed]):
                links.append(github.reopen(issue.number))
        except _REQUEST_ERRORS as error:
            _warn(error)
    return links


def _open_or_reopen(
    github: GitHub,
    issues: list[_Issue],
    title: str,
    marker: str,
    body: str,
    times: list[datetime],
) -> str | None:
    """Open the subject's issue, or reopen it for something noted after it was closed.

    `times` says when the subject's cases and feature requests were noted.

    Returns the link of an issue opened or reopened. An issue is never edited.
    """
    issue = _find(issues, [marker])
    try:
        if issue is None:
            return github.open(title, body)
        if (closed := _closed_at(issue)) and any(at > closed for at in times):
            return github.reopen(issue.number)
    except _REQUEST_ERRORS as error:
        _warn(error)
    return None


def _find(issues: list[_Issue], marker: list[str]) -> _Issue | None:
    """The issue whose text holds every line of `marker`: an open one, else the one closed last."""
    # `splitlines` also takes the CRLF line ends of a text edited on GitHub's web page.
    marked = [issue for issue in issues if set(marker) <= set((issue.body or "").splitlines())]
    return max(
        marked,
        key=lambda issue: (
            issue.state == "open",
            issue.closed_at.timestamp() if issue.closed_at else 0.0,
        ),
        default=None,
    )


def _closed_at(issue: _Issue) -> datetime | None:
    """When a closed issue was closed. An open one can carry an earlier closing."""
    return issue.closed_at if issue.state == "closed" else None


def _repeated(cases: list[Case]) -> bool:
    """Whether enough of the cases were noted within the time of one another."""
    times = sorted(case.at for case in cases)
    third = times[_FAILURES - 1 :]
    return any(last - first <= _WITHIN for first, last in zip(times, third, strict=False))


def _warn(error: Exception) -> None:
    # The status or the type only: a reply can quote what was sent.
    what = error.code if isinstance(error, urllib.error.HTTPError) else type(error).__name__
    logger.warning("A request to GitHub failed: %s", what)
