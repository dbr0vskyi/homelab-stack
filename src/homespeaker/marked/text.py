"""The marked answers as `homespeaker marked` prints them."""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import datetime
from zoneinfo import ZoneInfo

from homespeaker.marked.answers import KeptAnswer


def listing(answers: Sequence[KeptAnswer], zone: ZoneInfo) -> list[str]:
    """One line per marked answer, with none of its words."""
    lines = []
    for answer in answers:
        line = f"{answer.id}  {_local(answer.asked_at, zone)}  {answer.verdict}"
        if answer.reasons:
            line += f"  {', '.join(answer.reasons)}"
        lines.append(line)
    return lines


def in_full(answers: Sequence[KeptAnswer], zone: ZoneInfo) -> list[str]:
    """`name: value` for every shown field, with an empty line between answers."""
    lines: list[str] = []
    for answer in answers:
        if lines:
            lines.append("")
        for name, value in answer.shown().items():
            if name in ("asked_at", "marked_at") and isinstance(value, str):
                value = _local(datetime.fromisoformat(value), zone)
            # A text is printed as it is; a list, an object and `null` as JSON.
            printed = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
            lines.append(f"{name}: {printed}")
    return lines


def findings_listing(answers: Sequence[KeptAnswer], zone: ZoneInfo) -> list[str]:
    """One line per answer with a finding, with no words."""
    return [
        f"{answer.id}  {_local(answer.asked_at, zone)}  {answer.way_in}"
        f"  {answer.finding.verdict}  {answer.finding.kind}"
        for answer in answers
        if answer.finding is not None
    ]


def findings_in_full(answer: KeptAnswer, zone: ZoneInfo) -> list[str]:
    """The answer as `in_full` prints it, its mark only where it has one, and its finding."""
    lines = in_full([answer], zone)
    if answer.verdict is None:
        # Each item is one whole field, also where its text has several lines.
        mark = ("verdict: ", "marked_at: ", "signal: ", "reasons: ")
        lines = [line for line in lines if not line.startswith(mark)]
    if answer.finding is not None:
        finding = answer.finding.model_dump(mode="json")
        finding["read_at"] = _local(answer.finding.read_at, zone)
        lines.append(f"finding: {json.dumps(finding, ensure_ascii=False)}")
    return lines


def _local(at: datetime, zone: ZoneInfo) -> str:
    return at.astimezone(zone).strftime("%Y-%m-%d %H:%M")
