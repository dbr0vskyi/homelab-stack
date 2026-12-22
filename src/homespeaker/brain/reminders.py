"""Reminders: the agent sets them, and the service sends them when they are due.

They are kept in a small SQLite file, so that a restart loses none.
"""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from homespeaker.clock import utc_now

_TIME_SHOWN = "%A, %d %B %Y, %H:%M"


@dataclass(frozen=True)
class Reminder:
    number: int
    conversation: str
    text: str
    due: datetime


class ReminderStore:
    """The reminders of every conversation.

    A reminder is first still to come, then marked as sent, and deleted once the
    conversation's memory holds it. Each call opens the file anew: tools run in
    threads, and a SQLite connection belongs to the thread that made it.
    """

    def __init__(self, path: Path) -> None:
        self._path = path
        # Held while a reminder is sent, so that a cancel cannot come in between.
        self._sending = threading.Lock()
        with closing(self._connect()) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS reminders ("
                "number INTEGER PRIMARY KEY AUTOINCREMENT,"
                " conversation TEXT NOT NULL, text TEXT NOT NULL, due REAL NOT NULL,"
                " sent INTEGER NOT NULL DEFAULT 0)"
            )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._path)

    def add(self, conversation: str, text: str, due: datetime) -> int:
        with closing(self._connect()) as db, db:
            cursor = db.execute(
                "INSERT INTO reminders (conversation, text, due) VALUES (?, ?, ?)",
                (conversation, text, due.timestamp()),
            )
        assert cursor.lastrowid is not None  # noqa: S101 (an INSERT always sets it)
        return cursor.lastrowid

    def of(self, conversation: str) -> list[Reminder]:
        """The reminders of one conversation that are still to come, the soonest first."""
        return self._select("WHERE sent = 0 AND conversation = ?", conversation)

    def due(self, now: datetime) -> list[Reminder]:
        """Every conversation's reminders whose time has come and that are not sent."""
        return self._select("WHERE sent = 0 AND due <= ?", now.timestamp())

    def sent(self) -> list[Reminder]:
        """Those sent that no conversation's memory holds yet."""
        return self._select("WHERE sent = ?", 1)

    def send_if_due(self, number: int, send: Callable[[], object]) -> bool:
        """Send a reminder by calling `send`, unless it was cancelled or already sent.

        Say whether it was sent. It is marked only after `send`: a crash in between
        repeats a reminder but never loses one.
        """
        with self._sending:
            if not self._select("WHERE sent = 0 AND number = ?", number):
                return False
            send()
            self.mark_sent(number)
        return True

    def mark_sent(self, number: int) -> None:
        with closing(self._connect()) as db, db:
            db.execute("UPDATE reminders SET sent = 1 WHERE number = ?", (number,))

    def delete(self, number: int) -> None:
        with closing(self._connect()) as db, db:
            db.execute("DELETE FROM reminders WHERE number = ?", (number,))

    def _select(self, where: str, value: object) -> list[Reminder]:
        # `where` is one of the texts above, never anything from outside.
        query = f"SELECT number, conversation, text, due FROM reminders {where} ORDER BY due"  # noqa: S608
        with closing(self._connect()) as db:
            rows = db.execute(query, (value,)).fetchall()
        return [
            Reminder(number, conversation, text, datetime.fromtimestamp(due, UTC))
            for number, conversation, text, due in rows
        ]

    def remove(self, conversation: str, number: int) -> bool:
        """Cancel a reminder of this conversation. Say whether there was one to come."""
        with self._sending, closing(self._connect()) as db, db:
            cursor = db.execute(
                "DELETE FROM reminders WHERE number = ? AND conversation = ? AND sent = 0",
                (number, conversation),
            )
        return cursor.rowcount > 0


def reminder_tools(
    store: ReminderStore,
    conversation: str,
    timezone: str,
    now: Callable[[], datetime] = utc_now,
) -> list[Callable[..., object]]:
    """The tools for the reminders of one conversation. The model cannot name another."""
    zone = ZoneInfo(timezone)

    def set_reminder(text: str, at: datetime) -> str:
        """Set a reminder that is sent to this chat at a given time.

        Write the text as the message the person will get. Give the time as local
        time in ISO format, such as 2027-01-31T08:30:00.
        """
        due = at if at.tzinfo else at.replace(tzinfo=zone)
        if due <= now():
            raise ValueError("that time has passed")
        number = store.add(conversation, text, due)
        return f"Reminder {number} is set for {due.astimezone(zone).strftime(_TIME_SHOWN)}."

    def list_reminders() -> list[dict[str, object]]:
        """List the reminders of this chat that are still to come."""
        return [
            {
                "number": reminder.number,
                "text": reminder.text,
                "at": reminder.due.astimezone(zone).strftime(_TIME_SHOWN),
            }
            for reminder in store.of(conversation)
        ]

    def cancel_reminder(number: int) -> str:
        """Cancel a reminder of this chat by its number."""
        if not store.remove(conversation, number):
            raise ValueError("this chat has no reminder with that number")
        return f"Reminder {number} is cancelled."

    return [set_reminder, list_reminders, cancel_reminder]
