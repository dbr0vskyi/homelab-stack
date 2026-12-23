"""GitHub issues built from cases (ability-issues.spec.md).

The repository is public and a question can hold anything, so a title and a text
are made of fixed words and the names on the closed lists, never of what a case
says in free text.

An issue is found again by its title among those the token's account opened.
Nothing about it is kept here, so lost data or a lost reply gives no second one.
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

from homespeaker.unanswered.cases import Ability, Case, named_failure

REPOSITORY = "dbr0vskyi/homelab-stack"
_API = "https://api.github.com"
_ISSUES = f"/repos/{REPOSITORY}/issues"
_TIMEOUT_SECONDS = 30.0
_PAGE = 100
_OPENING = "The home could not answer a question."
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


def run(cases: Sequence[Case], github: GitHub) -> list[str]:
    """Open and reopen the issues the cases call for, and return their links.

    A request that fails is not tried again: the next day's run finds the same
    cases and does what is still missing.
    """
    try:
        issues = github.issues(github.login())
    except _REQUEST_ERRORS as error:
        _warn(error)
        return []
    links = []
    abilities: dict[Ability, list[Case]] = {}
    failures: dict[tuple[str, str], list[Case]] = {}
    for case in cases:
        if case.ability is None:
            failures.setdefault(named_failure(case), []).append(case)
        elif case.ability is not Ability.OTHER:
            abilities.setdefault(case.ability, []).append(case)

    for ability, noted in abilities.items():
        title = f"Missing ability: {ability}"
        causes = ", ".join(sorted({case.cause.value for case in noted}))
        body = f"{_OPENING}\n\nAbility: {ability}\nCauses: {causes}"
        issue = _find(issues, title)
        try:
            if issue is None:
                links.append(github.open(title, body))
            elif (closed := _closed_at(issue)) and any(case.at > closed for case in noted):
                links.append(github.reopen(issue.number))
        except _REQUEST_ERRORS as error:
            _warn(error)

    for (stage, kind), noted in failures.items():
        title = f"Technical failure: {stage}, {kind}"
        body = f"{_OPENING}\n\nStage: {stage}\nKind of failure: {kind}"
        issue = _find(issues, title)
        try:
            if issue is None:
                if _repeated(noted):
                    links.append(github.open(title, body))
            elif (closed := _closed_at(issue)) and _repeated([c for c in noted if c.at > closed]):
                links.append(github.reopen(issue.number))
        except _REQUEST_ERRORS as error:
            _warn(error)
    return links


def _find(issues: list[_Issue], title: str) -> _Issue | None:
    """The issue with exactly this title: an open one, else the one closed last."""
    named = [issue for issue in issues if issue.title == title]
    return max(
        named,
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
