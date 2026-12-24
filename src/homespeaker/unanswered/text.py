"""The cases and feature requests as `homespeaker unanswered` prints them."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from zoneinfo import ZoneInfo

from homespeaker.unanswered.cases import Case
from homespeaker.unanswered.requests import FeatureRequest


def listing(cases: Sequence[Case], zone: ZoneInfo) -> list[str]:
    """One line per group with its number of cases, then one line per case of it."""
    lines: list[str] = []
    for group in sorted({case.group for case in cases}):
        members = [case for case in cases if case.group == group]
        lines.append(f"{group} ({len(members)})")
        lines.extend(
            f"  {case.id}  {_local(case.at, zone)}  {case.way_in}  {case.cause}" for case in members
        )
    return lines


def in_full(records: Sequence[Case | FeatureRequest], zone: ZoneInfo) -> list[str]:
    """Every field that each record holds, with an empty line between records."""
    lines: list[str] = []
    for record in records:
        if lines:
            lines.append("")
        for name, value in record.model_dump(exclude_none=True).items():
            shown = _local(record.at, zone) if name == "at" else str(value)
            lines.append(f"{name.replace('_', ' ')}: {shown}")
    return lines


def _local(at: datetime, zone: ZoneInfo) -> str:
    return at.astimezone(zone).strftime("%Y-%m-%d %H:%M")
