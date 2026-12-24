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


def _local(at: datetime, zone: ZoneInfo) -> str:
    return at.astimezone(zone).strftime("%Y-%m-%d %H:%M")
