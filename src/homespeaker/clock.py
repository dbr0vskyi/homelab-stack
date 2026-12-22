"""The date and time tool (AGT-B20)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from zoneinfo import ZoneInfo


def utc_now() -> datetime:
    """Return the current moment in UTC."""
    return datetime.now(UTC)


def current_date_and_time_tool(
    timezone: str, now: Callable[[], datetime] = utc_now
) -> Callable[[], str]:
    """Make the tool for one time zone. A test passes its own `now`."""

    # The model sees this inner function's name and docstring.
    def current_date_and_time() -> str:
        """Get the current date, weekday and time where the home is."""
        return now().astimezone(ZoneInfo(timezone)).strftime("%A, %d %B %Y, %H:%M")

    return current_date_and_time
