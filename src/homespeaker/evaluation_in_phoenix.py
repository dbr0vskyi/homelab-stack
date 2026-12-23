"""Show a saved evaluation report in Phoenix (evaluation-in-phoenix.spec.md).

The cases of the suite become a dataset. Phoenix is only written to: the
repository stays the source of the cases and the scores.
"""

from __future__ import annotations

import http.client
import json
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from pydantic import BaseModel, ValidationError

from homespeaker.evaluation.cases import CaseFile
from homespeaker.evaluation.fingerprints import cases_fingerprint
from homespeaker.evaluation.report import Report, read_report
from homespeaker.phoenix_http import failure_reason, send_once
from homespeaker.redaction import redact
from homespeaker.settings import Settings

REQUEST_TIMEOUT_SECONDS = 30.0


class NotSentError(Exception):
    """No request was made: the key or the report does not allow it."""


class PhoenixError(Exception):
    """Phoenix did not take what was sent; the message is one line without the key."""


# What is read from Phoenix's answers. Fields that are not named here are ignored.
class _Uploaded(BaseModel):
    dataset_id: str


class _Example(BaseModel):
    id: str  # the id of the case, as it was uploaded
    node_id: str  # Phoenix's own id


class _Examples(BaseModel):
    examples: list[_Example]


class _Answer[Data](BaseModel):
    data: Data


def _masked(value: object, settings: Settings) -> object:
    """The JSON value with every secret masked in each of its texts, keys included."""
    match value:
        case str():
            return redact(value, settings)
        case dict():
            return {_masked(k, settings): _masked(v, settings) for k, v in value.items()}
        case list():
            return [_masked(item, settings) for item in value]
    return value


class _Phoenix:
    """Sends the requests of one sending: every one of them goes through `send`."""

    def __init__(self, settings: Settings, key: str) -> None:
        self._settings = settings
        self._key = key
        self._url = str(settings.phoenix_url).rstrip("/")

    def send[Model: BaseModel](
        self, method: str, path: str, answer: type[Model], body: object = None
    ) -> Model:
        """Send one request and read its answer; any failure is a `PhoenixError`.

        The errors are raised `from None`: the one that caused them can hold the
        key or what was sent.
        """
        try:
            data = None
            if body is not None:
                data = json.dumps(_masked(body, self._settings)).encode()
            request = urllib.request.Request(  # noqa: S310 - the URL is an HttpUrl
                f"{self._url}{path}",
                data=data,
                headers={
                    "Authorization": f"Bearer {self._key}",
                    "Content-Type": "application/json",
                },
                method=method,
            )
            content = send_once(request, timeout=REQUEST_TIMEOUT_SECONDS)
        except Exception as error:
            raise PhoenixError(_reason(error)) from None
        try:
            return answer.model_validate_json(content)
        except ValidationError:
            raise PhoenixError("Phoenix's answer could not be read") from None


def _reason(error: Exception) -> str:
    """Why a request failed, in fixed words."""
    # A connection closed with no answer. `URLError` and `TimeoutError` are kinds of
    # `OSError` too, and `failure_reason` has words of their own for them.
    closed = isinstance(error, OSError) and not isinstance(
        error, urllib.error.URLError | TimeoutError
    )
    if closed or isinstance(error, http.client.HTTPException):
        return "Phoenix gave no answer"
    return failure_reason(error)


def _sendable_report(name: str, suite: CaseFile, path: Path) -> Report:
    """Read the report at `path`, if it is of the cases that the suite has now."""
    try:
        report = read_report(path)
    except FileNotFoundError:
        msg = f"there is no report at {path}: run `uv run homespeaker eval {name}` first"
        raise NotSentError(msg) from None
    # A `ValidationError` is a `ValueError`; its text would quote the file.
    except OSError, ValueError:
        msg = f"{path} cannot be read as a report"
        raise NotSentError(msg) from None
    if report.suite != name:
        msg = f"the report is not of the suite {name}"
        raise NotSentError(msg)
    if report.cases_fingerprint is None:
        msg = "the report holds no fingerprint of its cases"
        raise NotSentError(msg)
    known = {case.id for case in suite.cases}
    if report.cases_fingerprint != cases_fingerprint(suite.cases) or any(
        case.id not in known for case in report.cases
    ):
        msg = "the report's cases differ from the suite's case file"
        raise NotSentError(msg)
    return report


def _upload_dataset(phoenix: _Phoenix, name: str, suite: CaseFile) -> str:
    """Bring the suite's dataset to the cases of its file; give back the dataset's id.

    Only what the case file holds is sent, so that unchanged cases change nothing.
    """
    body = {
        "action": "update",
        "name": name,
        "inputs": [
            {"question": case.question, "earlier": [e.model_dump() for e in case.earlier]}
            for case in suite.cases
        ],
        "outputs": [
            {"expect": [item.model_dump(mode="json") for item in case.expect]}
            for case in suite.cases
        ],
        "metadata": [{"case_id": case.id} for case in suite.cases],
        "example_ids": [case.id for case in suite.cases],
    }
    path = "/v1/datasets/upload?sync=true"
    return phoenix.send("POST", path, _Answer[_Uploaded], body).data.dataset_id


def _node_ids(phoenix: _Phoenix, dataset_id: str, suite: CaseFile) -> dict[str, str]:
    """Phoenix's own id of the example of each case, by the case's id."""
    path = f"/v1/datasets/{urllib.parse.quote(dataset_id, safe='')}/examples"
    examples = phoenix.send("GET", path, _Answer[_Examples]).data.examples
    node_ids = {example.id: example.node_id for example in examples}
    if any(case.id not in node_ids for case in suite.cases):
        msg = "Phoenix's dataset lacks a case of the suite"
        raise PhoenixError(msg)
    return node_ids


def send_report(name: str, suite: CaseFile, path: Path, settings: Settings) -> None:
    """Send the report at `path` of the suite `name` to Phoenix.

    Raises `NotSentError` before any request, or `PhoenixError` at the first
    request that fails; nothing is tried again.
    """
    key = settings.phoenix_api_key
    if key is None:
        msg = "PHOENIX_API_KEY is not set"
        raise NotSentError(msg)
    # Read before the first request: a report that may not be sent sends nothing.
    _sendable_report(name, suite, path)
    phoenix = _Phoenix(settings, key.get_secret_value())
    dataset_id = _upload_dataset(phoenix, name, suite)
    _node_ids(phoenix, dataset_id, suite)
