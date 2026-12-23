"""A Phoenix that keeps datasets in memory, in place of the real one.

It answers the requests of `evaluation_in_phoenix` as the research note
`phoenix-datasets-and-experiments.rsrch.md` (F1 to F3) says Phoenix does.
"""

from __future__ import annotations

import io
import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from email.message import Message
from typing import Any

import pytest

from homespeaker import evaluation_in_phoenix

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


# PHX-AC3: the dataset that the criterion's test reads is the one kept here.
class FakePhoenix:
    """Stands in for `send_once`: keeps what it is sent and answers as Phoenix."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.requests: list[Sent] = []
        self.datasets: dict[str, Dataset] = {}
        self._fault: int | Exception | bytes | None = None
        self._fault_after = 0
        monkeypatch.setattr(evaluation_in_phoenix, "send_once", self.send_once)

    def fail(self, fault: int | Exception | bytes, *, after: int = 0) -> None:
        """Fail every request after the first `after` ones.

        A number refuses with that HTTP status, an exception is raised, and bytes
        are given back as the body of the answer.
        """
        self._fault = fault
        self._fault_after = len(self.requests) + after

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
        if self._fault is not None and len(self.requests) > self._fault_after:
            if isinstance(self._fault, bytes):
                return self._fault
            if isinstance(self._fault, Exception):
                raise self._fault
            raise self._refusal(request, self._fault)
        answer = self._answer(request)
        return json.dumps({"data": answer}).encode()

    def _refusal(self, request: urllib.request.Request, status: int) -> urllib.error.HTTPError:
        body = io.BytesIO(REFUSAL_BODY.encode())
        return urllib.error.HTTPError(request.full_url, status, "Reason", Message(), body)

    def _answer(self, request: urllib.request.Request) -> dict[str, Any]:
        url = urllib.parse.urlsplit(request.full_url)
        parts = [urllib.parse.unquote(part) for part in url.path.strip("/").split("/")]
        match request.get_method(), parts:
            case "POST", ["v1", "datasets", "upload"] if url.query == "sync=true":
                return self._upload(self.requests[-1].body)
            case "GET", ["v1", "datasets", dataset_id, "examples"]:
                return self._examples(dataset_id)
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
