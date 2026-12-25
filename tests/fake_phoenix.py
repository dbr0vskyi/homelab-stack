"""A Phoenix that keeps datasets and experiments in memory, in place of the real one.

It answers the requests of `evaluation_in_phoenix` as the research note
`phoenix-datasets-and-experiments.rsrch.md` (F1 to F8) says Phoenix does.
"""

from __future__ import annotations

import io
import json
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from email.message import Message
from typing import Any

import pytest

from homespeaker import evaluation_in_phoenix
from homespeaker.feedback import annotations as feedback_annotations
from homespeaker.judging import traces

# What the body of a refusal holds, so that a test can look for it.
REFUSAL_BODY = "body-of-the-refusal"


@dataclass(frozen=True)
class Sent:
    """One request that reached the fake."""

    method: str
    url: str
    authorization: str | None
    body: Any
    timeout: float


@dataclass
class Dataset:
    id: str
    name: str
    # Each version maps the id of an example to its input, output and metadata.
    versions: list[dict[str, dict[str, Any]]] = field(default_factory=list)
    # Phoenix's own id of every example the dataset ever had.
    node_ids: dict[str, str] = field(default_factory=dict)

    @property
    def examples(self) -> dict[str, dict[str, Any]]:
        """The examples of the latest version."""
        return self.versions[-1]


@dataclass
class Experiment:
    id: str
    dataset_id: str
    name: str
    metadata: dict[str, Any]
    repetitions: int
    # The examples of the version it was made of, by Phoenix's own id (F5).
    examples: dict[str, dict[str, Any]]
    # Each run by its example and number (F6).
    runs: dict[tuple[str, int], dict[str, Any]] = field(default_factory=dict)
    # Each evaluation by its run and name (F7).
    evaluations: dict[tuple[str, str], dict[str, Any]] = field(default_factory=dict)


# PHX-AC3: the dataset that the criterion's test reads is the one kept here.
# PHX-AC15: so are the experiments, their runs and their evaluations.
class FakePhoenix:
    """Stands in for `send_once`: keeps what it is sent and answers as Phoenix."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.requests: list[Sent] = []
        self.datasets: dict[str, Dataset] = {}
        self.experiments: list[Experiment] = []  # oldest first
        # Small, so that every list has several pages.
        self.page_size = 2
        self._fault: int | Exception | bytes | None = None
        self._fault_after = 0
        monkeypatch.setattr(evaluation_in_phoenix, "send_once", self.send_once)

    def fail(self, fault: int | Exception | bytes, *, after: int = 0) -> None:
        """Fail every request after the first `after` ones.

        A number refuses with that HTTP status, an exception is raised, and bytes
        are given back as the body of the answer. 507, a full storage, does not
        refuse evaluations (F8). A request that fails changes nothing here, so this
        is also how a sending breaks off.
        """
        self._fault = fault
        self._fault_after = len(self.requests) + after

    def mend(self) -> None:
        """Answer every request again."""
        self._fault = None

    def send_once(self, request: urllib.request.Request, *, timeout: float) -> bytes:
        data = request.data
        assert data is None or isinstance(data, bytes)
        self.requests.append(
            Sent(
                method=request.get_method(),
                url=request.full_url,
                authorization=request.get_header("Authorization"),
                body=None if data is None else json.loads(data),
                timeout=timeout,
            )
        )
        takes_data = self._fault == 507 and request.full_url.endswith("/experiment_evaluations")
        if self._fault is not None and len(self.requests) > self._fault_after and not takes_data:
            if isinstance(self._fault, bytes):
                return self._fault
            if isinstance(self._fault, Exception):
                raise self._fault
            raise self._refusal(request, self._fault)
        return json.dumps(self._answer(request)).encode()

    def _refusal(self, request: urllib.request.Request, status: int) -> urllib.error.HTTPError:
        body = io.BytesIO(REFUSAL_BODY.encode())
        return urllib.error.HTTPError(request.full_url, status, "Reason", Message(), body)

    def _answer(self, request: urllib.request.Request) -> dict[str, Any]:
        url = urllib.parse.urlsplit(request.full_url)
        parts = [urllib.parse.unquote(part) for part in url.path.strip("/").split("/")]
        cursor = urllib.parse.parse_qs(url.query).get("cursor", [None])[0]
        body = self.requests[-1].body
        match request.get_method(), parts:
            case "POST", ["v1", "datasets", "upload"] if url.query == "sync=true":
                return {"data": self._upload(body)}
            case "GET", ["v1", "datasets", dataset_id, "examples"]:
                return {"data": self._examples(dataset_id)}
            case "GET", ["v1", "datasets", dataset_id, "experiments"]:
                listed = [
                    {
                        "id": each.id,
                        "name": each.name,
                        "metadata": each.metadata,
                        "repetitions": each.repetitions,
                    }
                    for each in self.experiments
                    if each.dataset_id == dataset_id
                ]
                return self._page(listed, cursor)
            case "POST", ["v1", "datasets", dataset_id, "experiments"]:
                return {"data": self._create_experiment(dataset_id, body)}
            case "GET", ["v1", "experiments", experiment_id, "runs"]:
                return self._page(list(self._experiment(experiment_id).runs.values()), cursor)
            case "POST", ["v1", "experiments", experiment_id, "runs"]:
                return {"data": self._add_run(request, self._experiment(experiment_id), body)}
            case "POST", ["v1", "experiment_evaluations"]:
                return {"data": self._evaluate(request, body)}
        raise self._refusal(request, 404)

    def _page(self, items: list[dict[str, Any]], cursor: str | None) -> dict[str, Any]:
        start = 0 if cursor is None else int(cursor.removeprefix("after:"))
        end = start + self.page_size
        next_cursor = f"after:{end}" if end < len(items) else None
        return {"data": items[start:end], "next_cursor": next_cursor}

    def _experiment(self, experiment_id: str) -> Experiment:
        [experiment] = [each for each in self.experiments if each.id == experiment_id]
        return experiment

    def _create_experiment(self, dataset_id: str, body: dict[str, Any]) -> dict[str, Any]:
        [dataset] = [each for each in self.datasets.values() if each.id == dataset_id]
        experiment = Experiment(
            id=f"Experiment:{len(self.experiments) + 1}=",
            dataset_id=dataset_id,
            name=body["name"],
            metadata=body["metadata"],
            repetitions=body["repetitions"],
            examples={
                dataset.node_ids[example_id]: content
                for example_id, content in dataset.examples.items()
            },
        )
        self.experiments.append(experiment)
        return {"id": experiment.id, "dataset_id": dataset_id}

    def _add_run(
        self, request: urllib.request.Request, experiment: Experiment, body: dict[str, Any]
    ) -> dict[str, Any]:
        dataset_node_ids = {
            node_id for each in self.datasets.values() for node_id in each.node_ids.values()
        }
        if body["dataset_example_id"] not in dataset_node_ids:
            raise self._refusal(request, 404)
        key = (body["dataset_example_id"], body["repetition_number"])
        held = experiment.runs.get(key)
        if held is None:
            count = sum(len(each.runs) for each in self.experiments)
            run_id = f"Run:{count + 1}="
        elif held.get("error") is None:
            raise self._refusal(request, 409)
        else:
            # Replaced under its id; its evaluations that are not HUMAN go (F6).
            run_id = held["id"]
            experiment.evaluations = {
                (of_run, name): evaluation
                for (of_run, name), evaluation in experiment.evaluations.items()
                if of_run != run_id or evaluation["annotator_kind"] == "HUMAN"
            }
        experiment.runs[key] = {"id": run_id, **body}
        return {"id": run_id}

    def _evaluate(self, request: urllib.request.Request, body: dict[str, Any]) -> dict[str, Any]:
        run_id = body["experiment_run_id"]
        for experiment in self.experiments:
            if any(run["id"] == run_id for run in experiment.runs.values()):
                experiment.evaluations[(run_id, body["name"])] = body
                return {"id": f"Evaluation:{run_id}:{body['name']}"}
        raise self._refusal(request, 404)

    def _upload(self, body: dict[str, Any]) -> dict[str, Any]:
        assert body["action"] == "update"
        examples = {
            example_id: {"input": inputs, "output": outputs, "metadata": metadata}
            for example_id, inputs, outputs, metadata in zip(
                body["example_ids"],
                body["inputs"],
                body["outputs"],
                body["metadata"],
                strict=True,
            )
        }
        name = body["name"]
        dataset = self.datasets.get(name)
        if dataset is None:
            dataset = Dataset(id=f"Dataset:{len(self.datasets) + 1}=", name=name)
            self.datasets[name] = dataset
        # A new version only when something changed (F2).
        if not dataset.versions or dataset.examples != examples:
            dataset.versions.append(examples)
        for example_id in examples:
            dataset.node_ids.setdefault(example_id, f"Example:{len(dataset.node_ids) + 1}=")
        return {"dataset_id": dataset.id, "version_id": f"Version:{len(dataset.versions)}="}

    def _examples(self, dataset_id: str) -> dict[str, Any]:
        [dataset] = [each for each in self.datasets.values() if each.id == dataset_id]
        examples = [
            {"id": example_id, "node_id": dataset.node_ids[example_id], **content}
            for example_id, content in dataset.examples.items()
        ]
        return {"dataset_id": dataset.id, "examples": examples}


class FakeSpans:
    """Stands in for `send_once` of the reading of traces: lists the spans it holds.

    As `phoenix-reading-traces-and-annotations.rsrch.md` (F1, F3) says: a span has
    flat dotted attributes, `start_time` is included and `end_time` is not,
    `parent_id=null` gives the root spans, and a list goes on behind a `cursor`.
    """

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.requests: list[Sent] = []
        self.spans: list[dict[str, Any]] = []
        # Small, so that every list has several pages.
        self.page_size = 2
        # Phoenix names the ids in `context`; without it they stand on the span.
        self.ids_in_context = True
        self.fault: int | Exception | None = None
        monkeypatch.setattr(traces, "send_once", self.send_once)

    def add(
        self,
        trace_id: str,
        span_id: str,
        name: str,
        *,
        started: datetime,
        kind: str = "AGENT",
        parent: str | None = None,
        attributes: dict[str, Any] | None = None,
    ) -> None:
        self.spans.append(
            {
                "trace_id": trace_id,
                "span_id": span_id,
                "parent_id": parent,
                "name": name,
                "span_kind": kind,
                "start_time": started.isoformat(),
                "attributes": attributes or {},
            }
        )

    def send_once(self, request: urllib.request.Request, *, timeout: float) -> bytes:
        self.requests.append(
            Sent(
                method=request.get_method(),
                url=request.full_url,
                authorization=request.get_header("Authorization"),
                body=None,
                timeout=timeout,
            )
        )
        if isinstance(self.fault, Exception):
            raise self.fault
        if self.fault is not None:
            body = io.BytesIO(REFUSAL_BODY.encode())
            raise urllib.error.HTTPError(request.full_url, self.fault, "Reason", Message(), body)
        url = urllib.parse.urlsplit(request.full_url)
        assert url.path == "/v1/projects/homespeaker/spans"
        return json.dumps(self._page(urllib.parse.parse_qs(url.query))).encode()

    def _page(self, query: dict[str, list[str]]) -> dict[str, Any]:
        found = self.spans
        if "start_time" in query:
            first = datetime.fromisoformat(query["start_time"][0])
            found = [one for one in found if datetime.fromisoformat(one["start_time"]) >= first]
        if "end_time" in query:
            end = datetime.fromisoformat(query["end_time"][0])
            found = [one for one in found if datetime.fromisoformat(one["start_time"]) < end]
        if "parent_id" in query:
            assert query["parent_id"] == ["null"]
            found = [one for one in found if one["parent_id"] is None]
        if "trace_id" in query:
            found = [one for one in found if one["trace_id"] in query["trace_id"]]
        start = int(query.get("cursor", ["0"])[0])
        end_at = start + min(self.page_size, int(query["limit"][0]))
        data = [self._shown(one) for one in found[start:end_at]]
        return {"data": data, "next_cursor": str(end_at) if end_at < len(found) else None}

    def _shown(self, span: dict[str, Any]) -> dict[str, Any]:
        if not self.ids_in_context:
            return span
        ids = {"trace_id": span["trace_id"], "span_id": span["span_id"]}
        return {key: value for key, value in span.items() if key not in ids} | {"context": ids}


class FakeAnnotations:
    """Stands in for `send_once` of the annotations: keeps the trace annotations.

    As `phoenix-reading-traces-and-annotations.rsrch.md` (F4, F5, F7) says: the same
    trace, name and identifier overwrite one another, a trace that has not arrived
    is 404, and a deletion narrows by name and identifier.
    """

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.requests: list[Sent] = []
        # The annotations held, by trace, name and identifier.
        self.held: dict[tuple[str, str, str], dict[str, Any]] = {}
        self.not_arrived: set[str] = set()
        self.fault: int | Exception | None = None
        # Run while a request is under way, before it is answered.
        self.during: Callable[[], None] = lambda: None
        monkeypatch.setattr(feedback_annotations, "send_once", self.send_once)

    def on(self, trace_id: str) -> dict[str, dict[str, Any]]:
        """The annotations of a trace by their name, where each name stands once."""
        found = [item for key, item in self.held.items() if key[0] == trace_id]
        by_name = {item["name"]: item for item in found}
        assert len(by_name) == len(found)
        return by_name

    def send_once(self, request: urllib.request.Request, *, timeout: float) -> bytes:
        data = request.data
        assert data is None or isinstance(data, bytes)
        sent = Sent(
            method=request.get_method(),
            url=request.full_url,
            authorization=request.get_header("Authorization"),
            body=None if data is None else json.loads(data),
            timeout=timeout,
        )
        self.requests.append(sent)
        self.during()
        if isinstance(self.fault, Exception):
            raise self.fault
        if self.fault is not None:
            raise self._refusal(request, self.fault)
        url = urllib.parse.urlsplit(request.full_url)
        query = urllib.parse.parse_qs(url.query)
        if sent.method == "POST" and url.path == "/v1/trace_annotations" and url.query:
            assert query == {"sync": ["true"]}
            for item in sent.body["data"]:
                if item["trace_id"] in self.not_arrived:
                    raise self._refusal(request, 404)
                self.held[item["trace_id"], item["name"], item["identifier"]] = item
            return b'{"data": []}'
        assert sent.method == "DELETE"
        assert url.path == "/v1/projects/homespeaker/trace_annotations"
        assert query["delete_all"] == ["true"]
        [name], [identifier] = query["name"], query["identifier"]
        self.held = {key: item for key, item in self.held.items() if key[1:] != (name, identifier)}
        return b""

    def _refusal(self, request: urllib.request.Request, status: int) -> urllib.error.HTTPError:
        body = io.BytesIO(REFUSAL_BODY.encode())
        return urllib.error.HTTPError(request.full_url, status, "Reason", Message(), body)
