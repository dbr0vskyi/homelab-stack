"""Fingerprints of what was measured (EREP-B4, EREP-B5).

A fingerprint is the SHA-256 of the data written as canonical JSON: keys sorted,
no spaces. The same data then gives the same text, and so the same fingerprint.
"""

import hashlib
import json
from collections.abc import Mapping, Sequence
from typing import Any

from homespeaker.evaluation.cases import Case


def _fingerprint(data: object) -> str:
    text = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()


def cases_fingerprint(cases: Sequence[Case]) -> str:
    """The fingerprint of every field of every case; their order does not count."""
    ordered = sorted(cases, key=lambda case: case.id)
    return _fingerprint([case.model_dump(mode="json") for case in ordered])


def tools_fingerprint(definitions: Sequence[Mapping[str, Any]]) -> str:
    """The fingerprint of the tools as the model is told of them, in any order."""
    ordered = sorted(definitions, key=lambda definition: str(definition["name"]))
    return _fingerprint([dict(definition) for definition in ordered])
