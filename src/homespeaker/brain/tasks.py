"""Background tasks: long work that a chat hands over and that runs on its own.

They are kept in a small SQLite file, so that a stop or a crash loses neither a
task nor the message that is still to be sent about it.
"""

from __future__ import annotations

import json
import logging
import sqlite3
import time
from collections.abc import Callable
from contextlib import closing
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from langchain_core.tools import BaseTool, StructuredTool, ToolException

from homespeaker.brain.limits import TASKS_AT_ONCE, TASKS_PER_MESSAGE, TASKS_WAITING
from homespeaker.brain.web_addresses import WebText
from homespeaker.records import ModelCall

NAME_CHARS = 60
REQUEST_CHARS = 200  # of the request, in the first line of a message about a task
REMEMBERED_CHARS = 8_000  # of such a message, in the chat's memory

_VERSION = 1  # of the tables, kept in the file as SQLite's `user_version`
_TABLES = f"""
BEGIN;
CREATE TABLE IF NOT EXISTS tasks (
    number INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation TEXT NOT NULL,
    name TEXT NOT NULL,
    request TEXT NOT NULL,
    text TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT 'waiting',
    started REAL,
    message TEXT,
    failed TEXT,
    journalled INTEGER NOT NULL DEFAULT 0,
    sent INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS calls (task INTEGER NOT NULL, call TEXT NOT NULL);
-- What the check of an ended task needs. It outlives the task's row, so it is a table
-- of its own. A file made before it gains it here, so the version stays.
CREATE TABLE IF NOT EXISTS notes (
    task INTEGER PRIMARY KEY,
    case_id TEXT NOT NULL,
    question TEXT NOT NULL,
    answer TEXT,
    failed TEXT,
    at_limit INTEGER NOT NULL DEFAULT 0
);
PRAGMA user_version = {_VERSION};
COMMIT;
"""
# Columns that came later, as (table, column, type). A file that lacks one gains it
# when it is opened. An older service can still read the file, so the version stays.
_ADDED_COLUMNS = (("tasks", "trace_id", "TEXT"), ("notes", "began", "REAL"))
_COLUMNS = (
    "number, conversation, name, request, text, state, started, message, failed, journalled, sent,"
    " trace_id"
)
_OPEN = "state IN ('waiting', 'running')"
# Not one of the numbers that are passed as a JSON list.
_NOT_OVER = "number NOT IN (SELECT value FROM json_each(?))"

logger = logging.getLogger(__name__)

State = Literal["waiting", "running", "ended", "cancelled"]


@dataclass(frozen=True)
class Task:
    number: int  # the short id that the list and the cancel tool name it by
    conversation: str
    name: str
    request: str
    text: str
    state: State
    started: datetime | None  # none while it has not begun
    message: str | None  # what is to be sent about it, once it has ended
    failed: str | None  # the kind of failure, where it ended with one
    journalled: bool
    sent: bool
    trace_id: str | None = None  # of the trace of its run, where it is traced


@dataclass(frozen=True)
class TaskNote:
    """What is noted about an ended task, held until it has been."""

    case_id: str  # chosen in advance, so that noting it again keeps no second case
    # `repr=False`: what people said must not end up in a log (CASE-B24).
    question: str = field(repr=False)
    answer: str | None = field(repr=False)
    failed: str | None  # the kind of failure, where it ended with one
    at_limit: bool
    began: datetime | None = None  # when the task's turn came


def _task(row: sqlite3.Row) -> Task:
    """A row of the table, in which the time is stored as seconds since 1970."""
    started = row["started"]
    return Task(
        number=row["number"],
        conversation=row["conversation"],
        name=row["name"],
        request=row["request"],
        text=row["text"],
        state=row["state"],
        started=None if started is None else datetime.fromtimestamp(started, UTC),
        message=row["message"],
        failed=row["failed"],
        journalled=bool(row["journalled"]),
        sent=bool(row["sent"]),
        trace_id=row["trace_id"],
    )


def _readable(path: Path) -> bool:
    """Whether the file is sound and holds our version of the tables, or none."""
    try:
        with closing(sqlite3.connect(path)) as db:
            if db.execute("PRAGMA quick_check").fetchone() != ("ok",):
                return False
            tables = db.execute("SELECT COUNT(*) FROM sqlite_master").fetchone()[0]
            version = db.execute("PRAGMA user_version").fetchone()[0]
    except sqlite3.OperationalError:
        raise  # locked, or a disk error: that may pass, and the tasks are sound
    except sqlite3.DatabaseError:
        return False
    return not tables or version == _VERSION


def _set_aside(path: Path) -> None:
    aside = path.with_name(f"{path.name}.{time.time_ns()}.aside")
    # SQLite's journal of an unfinished write belongs to the file, so it goes too.
    journal = path.with_name(f"{path.name}-journal")
    if journal.exists():
        journal.rename(aside.with_name(f"{aside.name}-journal"))
    path.rename(aside)
    logger.warning("The kept background tasks cannot be read. Set aside as %s", aside.name)


class TaskStore:
    """The background tasks of every chat, and the model calls of each.

    A task is `waiting`, then `running`, then `ended` until its message has been
    sent and remembered. A running task that is cancelled is `cancelled` until
    its cost is recorded. Every change of state is one transaction, so that of an
    end and a cancel only one can win. Each call opens the file anew.

    A task whose run is over is no longer open, even where the file could not
    take its end. The store remembers that in memory, for this process only.
    """

    def __init__(self, path: Path) -> None:
        self._path = path
        self._over: set[int] = set()  # the numbers of the tasks whose run is over
        if path.exists() and not _readable(path):
            _set_aside(path)
        with closing(self._connect()) as db:
            db.executescript(_TABLES)
            for table, column, kind in _ADDED_COLUMNS:
                found = db.execute(
                    "SELECT 1 FROM pragma_table_info(?) WHERE name = ?", (table, column)
                ).fetchone()
                if found is None:  # the names are those above, never anything from outside
                    db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {kind}")

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self._path)
        db.row_factory = sqlite3.Row  # so that a column is read by its name
        return db

    def add(self, conversation: str, name: str, request: str, text: str) -> int | None:
        """Add a waiting task. Return its number, or `None` if too many are open."""
        with closing(self._connect()) as db, db:
            cursor = db.execute(
                "INSERT INTO tasks (conversation, name, request, text)"  # noqa: S608 (no outside text)
                " SELECT ?, ?, ?, ? WHERE"
                f" (SELECT COUNT(*) FROM tasks WHERE {_OPEN} AND {_NOT_OVER}) < ?",
                (
                    conversation,
                    name,
                    request,
                    text,
                    self._over_json(),
                    TASKS_AT_ONCE + TASKS_WAITING,
                ),
            )
        return cursor.lastrowid if cursor.rowcount else None

    def run_over(self, number: int) -> None:
        """Note that the run of a task has ended: it holds no place and cannot be cancelled."""
        self._over.add(number)

    def _over_json(self) -> str:
        return json.dumps(sorted(self._over))

    def get(self, number: int) -> Task | None:
        tasks = self._select("WHERE number = ?", number)
        return tasks[0] if tasks else None

    def all(self) -> list[Task]:
        """Every task that is kept, the oldest first."""
        return self._select("")

    def open_of(self, conversation: str) -> list[Task]:
        """The waiting and running tasks of one chat, the oldest first."""
        where = f"WHERE {_OPEN} AND conversation = ? AND {_NOT_OVER}"
        return self._select(where, conversation, self._over_json())

    def begin(self, number: int, now: datetime, trace_id: str | None = None) -> bool:
        """Mark a waiting task as running. Say whether it was waiting.

        `trace_id` is that of the trace which will hold its run.
        """
        return self._change(
            "UPDATE tasks SET state = 'running', started = ?, trace_id = ?"
            " WHERE number = ? AND state = 'waiting'",
            (now.timestamp(), trace_id, number),
        )

    def add_call(self, number: int, call: ModelCall) -> None:
        kept = asdict(call)
        # Kept calls are journalled, never traced, and older code can still read them so.
        del kept["carried"]
        self._change("INSERT INTO calls (task, call) VALUES (?, ?)", (number, json.dumps(kept)))

    def calls(self, number: int) -> list[ModelCall]:
        """The model calls of a task, in the order they were added."""
        with closing(self._connect()) as db:
            rows = db.execute(
                "SELECT call FROM calls WHERE task = ? ORDER BY rowid", (number,)
            ).fetchall()
        return [ModelCall(**json.loads(row["call"])) for row in rows]

    def end(
        self,
        number: int,
        message: str,
        failed: str | None,
        *,
        started: datetime | None = None,
        note: TaskNote | None = None,
    ) -> bool:
        """End an open task with the message to send. Say whether it was open.

        `started` is kept for a task whose start the file did not take; a kept start stays.
        A `note` is kept in the same transaction, and only for a task that was open:
        a cancelled one gets none.
        """
        with closing(self._connect()) as db, db:
            ended = (
                db.execute(
                    "UPDATE tasks SET state = 'ended', message = ?, failed = ?,"  # noqa: S608
                    f" started = COALESCE(started, ?) WHERE number = ? AND {_OPEN}",
                    (message, failed, None if started is None else started.timestamp(), number),
                ).rowcount
                > 0
            )
            if ended and note is not None:
                db.execute(
                    "INSERT INTO notes (task, case_id, question, answer, failed, at_limit, began)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        number,
                        note.case_id,
                        note.question,
                        note.answer,
                        note.failed,
                        note.at_limit,
                        None if note.began is None else note.began.timestamp(),
                    ),
                )
        return ended

    def note_of(self, number: int) -> TaskNote | None:
        """The note held for a task, or `None`."""
        with closing(self._connect()) as db:
            row = db.execute(
                "SELECT case_id, question, answer, failed, at_limit, began"
                " FROM notes WHERE task = ?",
                (number,),
            ).fetchone()
        if row is None:
            return None
        began = row["began"]
        return TaskNote(
            began=None if began is None else datetime.fromtimestamp(began, UTC),
            case_id=row["case_id"],
            question=row["question"],
            answer=row["answer"],
            failed=row["failed"],
            at_limit=bool(row["at_limit"]),
        )

    def noted(self) -> list[int]:
        """The numbers of the tasks whose note is held, the oldest first."""
        with closing(self._connect()) as db:
            rows = db.execute("SELECT task FROM notes ORDER BY task").fetchall()
        return [row["task"] for row in rows]

    def delete_note(self, number: int) -> None:
        self._change("DELETE FROM notes WHERE task = ?", (number,))

    def cancel(self, conversation: str, number: int) -> Task | None:
        """Cancel an open task of this chat. Return it, or `None` if there is none such.

        A waiting task is gone at once: it has no cost to record.
        """
        which = f"WHERE number = ? AND conversation = ? AND {_NOT_OVER}"
        values = (number, conversation, self._over_json())
        with closing(self._connect()) as db, db:
            # `RETURNING` gives back the changed row, so it needs no second query.
            rows = db.execute(
                f"DELETE FROM tasks {which} AND state = 'waiting' RETURNING {_COLUMNS}",  # noqa: S608
                values,
            ).fetchall()
            if not rows:
                rows = db.execute(
                    f"UPDATE tasks SET state = 'cancelled' {which} AND state = 'running'"  # noqa: S608
                    f" RETURNING {_COLUMNS}",
                    values,
                ).fetchall()
        return _task(rows[0]) if rows else None

    def mark_journalled(self, number: int) -> None:
        self._change("UPDATE tasks SET journalled = 1 WHERE number = ?", (number,))

    def mark_sent(self, number: int) -> None:
        self._change("UPDATE tasks SET sent = 1 WHERE number = ?", (number,))

    def delete(self, number: int) -> None:
        with closing(self._connect()) as db, db:
            db.execute("DELETE FROM calls WHERE task = ?", (number,))
            db.execute("DELETE FROM tasks WHERE number = ?", (number,))
        self._over.discard(number)  # only once the row is gone: a failed write keeps it

    def _change(self, statement: str, values: tuple[object, ...]) -> bool:
        """Run one statement that writes. Say whether it changed a row."""
        with closing(self._connect()) as db, db:
            return db.execute(statement, values).rowcount > 0

    def _select(self, where: str, *values: object) -> list[Task]:
        # `where` is one of the texts above, never anything from outside.
        query = f"SELECT {_COLUMNS} FROM tasks {where} ORDER BY number"  # noqa: S608
        with closing(self._connect()) as db:
            rows = db.execute(query, values).fetchall()
        return [_task(row) for row in rows]


class ChatTasks:
    """The background tasks of one chat, as the model answering one message has them.

    The model cannot name another chat. The tools are async, so that they run on
    the event loop, where a task can be started and stopped.
    """

    def __init__(
        self,
        store: TaskStore,
        conversation: str,
        *,
        now: Callable[[], datetime],
        begin: Callable[[int, str, str, str, WebText], None],
        halt: Callable[[int], None],
        changed: Callable[[str], None],
    ) -> None:
        self._store = store
        self._conversation = conversation
        self._now = now
        self._begin = begin  # starts the run of a task that was added
        self._halt = halt  # stops the run of a task
        self._changed = changed  # told of each change, in a sentence for the person
        self._started = 0  # by this message

    def tools(self, web: WebText) -> list[BaseTool]:
        """The task tools. `web` is what the message's run knows of the web."""

        async def start_background_task(name: str, request: str, task: str) -> str:
            """Start a long piece of work in the background. Its result comes to this chat later.

            `name` is a short name that says what it is about. `request` is what
            the person asked for, in your own words. `task` is the whole task for
            whoever does the work, who sees only this text and not the chat.
            """
            # There is no `await` in here, so two calls at once cannot both pass.
            if self._started >= TASKS_PER_MESSAGE:
                raise ToolException(
                    f"not started: this message has started {TASKS_PER_MESSAGE} tasks already"
                )
            name = name[:NAME_CHARS]
            number = self._store.add(self._conversation, name, request, task)
            if number is None:
                raise ToolException(
                    "not started: too many background tasks are running or waiting already"
                )
            self._started += 1
            # What the chat holds now, not when the task's turn comes.
            self._begin(number, self._conversation, request, task, web.for_task(task))
            self._changed(f"Task {number} is started: {name}")
            return f"Task {number} is started."

        async def list_background_tasks() -> str:
            """List the background tasks of this chat that are running or waiting."""
            listed: list[dict[str, object]] = []
            for kept in self._store.open_of(self._conversation):
                entry: dict[str, object] = {"id": kept.number, "name": kept.name}
                entry["state"] = kept.state
                if kept.started is not None:
                    seconds = (self._now() - kept.started).total_seconds()
                    entry["running_for_seconds"] = int(seconds)
                listed.append(entry)
            return json.dumps(listed, ensure_ascii=False)

        async def cancel_background_task(task_id: int) -> str:
            """Cancel one running or waiting background task of this chat.

            `task_id` is the `id` that the list of background tasks gives for it.
            """
            cancelled = self._store.cancel(self._conversation, task_id)
            if cancelled is None:
                raise ToolException("there is no such task")
            self._halt(task_id)
            self._changed(f"Task {task_id} is cancelled: {cancelled.name}")
            return f"Task {task_id} is cancelled."

        return [
            StructuredTool.from_function(coroutine=tool, handle_tool_error=True)
            for tool in (start_background_task, list_background_tasks, cancel_background_task)
        ]
