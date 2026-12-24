"""Show a saved evaluation report in Phoenix (evaluation-in-phoenix.spec.md).

The cases of the suite become a dataset and the report an experiment of it, with
its runs and their scores. No case and no score is taken from Phoenix: the
repository stays their source. Only ids are read, so that a report that is sent
again adds nothing twice.
"""

from __future__ import annotations

import hashlib
import http.client
import json
import shutil
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterator, Sequence
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError

from homespeaker.evaluation.cases import CaseFile
from homespeaker.evaluation.fingerprints import cases_fingerprint
from homespeaker.evaluation.report import Report, RunResult, Score, read_report
from homespeaker.phoenix_http import failure_reason, send_once
from homespeaker.redaction import redact
from homespeaker.settings import Settings

REQUEST_TIMEOUT_SECONDS = 30.0


class NotSentError(Exception):
    """No request was made: the key, the case file or the report does not allow it."""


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


class _Experiment(BaseModel):
    id: str
    # An experiment made by hand can hold anything here.
    metadata: dict[str, object] = Field(default_factory=dict)


class _Run(BaseModel):
    id: str
    dataset_example_id: str
    repetition_number: int


class _Id(BaseModel):
    id: str


class _Answer[Data](BaseModel):
    data: Data


class _Page[Item](BaseModel):
    data: list[Item]
    next_cursor: str | None = None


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

    def listed[Item: BaseModel](self, path: str, item: type[Item]) -> Iterator[Item]:
        """Every item of a list that Phoenix gives in pages."""
        query = ""
        while True:
            page = self.send("GET", f"{path}{query}", _Page[item])  # type: ignore[valid-type]
            yield from page.data
            if page.next_cursor is None:
                return
            query = f"?cursor={urllib.parse.quote(page.next_cursor, safe='')}"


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


def _check_tracked(suite_file: Path) -> None:
    """Refuse a case file that git does not track: its cases may not be made up (PHX-B22).

    Only whether git tracks the file is asked, so changes that are not committed
    are sent.
    """
    cannot_ask = f"git cannot be asked whether it tracks {suite_file}"
    git = shutil.which("git")
    if git is None:
        raise NotSentError(cannot_ask)
    # `--literal-pathspecs`: a `*` in the name is no pattern that another file could fit.
    command = [git, "--literal-pathspecs", "ls-files", "--error-unmatch", "--", str(suite_file)]
    # S603: no shell runs, and the path comes after `--`.
    done = subprocess.run(command, capture_output=True, check=False)  # noqa: S603
    # 1 is git's answer for a file that it does not track; other codes are failures.
    if done.returncode == 1:
        msg = f"git does not track {suite_file}"
        raise NotSentError(msg)
    if done.returncode != 0:
        raise NotSentError(cannot_ask)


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
            # As the file has them: its own names, and only the fields that it gives.
            {
                "expect": [
                    item.model_dump(mode="json", by_alias=True, exclude_unset=True)
                    for item in case.expect
                ]
            }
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


def _identity(report: Report) -> str:
    """What makes two reports the same experiment: all but the added scores.

    Values that are a field's default are left out, so that the identity stays when
    a run gets its first score and when the report gains a field with a default.
    """
    measured = report.model_copy(deep=True)
    for case in measured.cases:
        for run in case.runs:
            run.scores = [score for score in run.scores if score.annotator_kind == "CODE"]
    content = json.dumps(
        measured.model_dump(mode="json", exclude_defaults=True),
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(content.encode()).hexdigest()


def _experiment_id(phoenix: _Phoenix, dataset_id: str, report: Report) -> str:
    """The id of the dataset's experiment of this report, made if there is none."""
    path = f"/v1/datasets/{urllib.parse.quote(dataset_id, safe='')}/experiments"
    identity = _identity(report)
    for experiment in phoenix.listed(path, _Experiment):
        if experiment.metadata.get("report") == identity:
            return experiment.id
    prompts = ", ".join(f"{name} {digest[:12]}" for name, digest in report.prompts.items())
    body = {
        "name": f"{report.suite}: {prompts}" if prompts else report.suite,
        "metadata": {
            "prompts": report.prompts,
            "models": report.models,
            "cost_usd": report.cost_dollars,
            "share_passed": report.share_passed,
            "stopped_at_limit": report.stopped_at_limit,
            "report": identity,
        },
        "repetitions": max([1, *(len(case.runs) for case in report.cases)]),
    }
    return phoenix.send("POST", path, _Answer[_Id], body).data.id


def _score_names(scores: Sequence[Score]) -> list[str]:
    """A name for each score of a run that no other score of the run has.

    A name does not change when scores are appended, so that a later sending
    updates the evaluations that Phoenix holds.
    """
    counts: dict[str, int] = {}
    names: list[str] = []
    for score in scores:
        number = counts.get(score.name, 0) + 1
        name = score.name if number == 1 else f"{score.name} {number}"
        while name in names:
            number += 1
            name = f"{score.name} {number}"
        counts[score.name] = number
        names.append(name)
    return names


def _times(made_on: date | None, run: RunResult) -> tuple[str, str]:
    """A run's start and end, from the report alone, so that they never differ."""
    start = datetime.combine(made_on or date(1970, 1, 1), time(), tzinfo=UTC)
    end = start + timedelta(seconds=run.seconds or 0)
    return start.isoformat(), end.isoformat()


def _send_runs(
    phoenix: _Phoenix, experiment_id: str, report: Report, node_ids: dict[str, str]
) -> None:
    """Send every run that the experiment lacks, and every score of every run."""
    path = f"/v1/experiments/{urllib.parse.quote(experiment_id, safe='')}/runs"
    held = {
        (run.dataset_example_id, run.repetition_number): run.id
        for run in phoenix.listed(path, _Run)
    }
    for case in report.cases:
        for number, run in enumerate(case.runs, start=1):
            start, end = _times(report.made_on, run)
            run_id = held.get((node_ids[case.id], number))
            # A held run is not sent again: Phoenix refuses it, or, with an
            # error, replaces it and deletes its evaluations.
            if run_id is None:
                body: dict[str, object] = {
                    "dataset_example_id": node_ids[case.id],
                    "repetition_number": number,
                    "output": run.answer,
                    "start_time": start,
                    "end_time": end,
                }
                if run.error is not None:
                    body["error"] = run.error
                run_id = phoenix.send("POST", path, _Answer[_Id], body).data.id
            _send_scores(phoenix, run_id, run.scores, end)


def _send_scores(phoenix: _Phoenix, run_id: str, scores: Sequence[Score], at: str) -> None:
    """Send each score of a run; Phoenix updates the evaluation of the same name."""
    for name, score in zip(_score_names(scores), scores, strict=True):
        body = {
            "experiment_run_id": run_id,
            "name": name,
            "annotator_kind": score.annotator_kind,
            "start_time": at,
            "end_time": at,
            "result": score.model_dump(
                include={"score", "label", "explanation"}, exclude_none=True
            ),
            "metadata": score.metadata,
        }
        phoenix.send("POST", "/v1/experiment_evaluations", _Answer[_Id], body)


def send_report(
    name: str, suite: CaseFile, suite_file: Path, path: Path, settings: Settings
) -> None:
    """Send the report at `path` of the suite `name` to Phoenix.

    `suite_file` is the case file that `suite` was read from. Raises `NotSentError`
    before any request, or `PhoenixError` at the first request that fails; nothing
    is tried again.
    """
    key = settings.phoenix_api_key
    if key is None:
        msg = "PHOENIX_API_KEY is not set"
        raise NotSentError(msg)
    # Both before the first request: what may not be sent sends nothing.
    _check_tracked(suite_file)
    report = _sendable_report(name, suite, path)
    phoenix = _Phoenix(settings, key.get_secret_value())
    dataset_id = _upload_dataset(phoenix, name, suite)
    node_ids = _node_ids(phoenix, dataset_id, suite)
    experiment_id = _experiment_id(phoenix, dataset_id, report)
    _send_runs(phoenix, experiment_id, report, node_ids)
