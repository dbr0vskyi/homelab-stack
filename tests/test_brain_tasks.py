"""Tests of the brain's background tasks (docs/specs/brain-tasks.spec.md)."""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Callable
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

import pytest

from homespeaker.brain.tasks import Task, TaskStore
from homespeaker.records import ModelCall

NOW = datetime(2027, 1, 31, 8, 30, tzinfo=UTC)


def add(store: TaskStore, conversation: str = "chat-a", name: str = "boats") -> int:
    number = store.add(conversation, name, f"tell me about {name}", f"find out about {name}")
    assert number is not None
    return number


def kept(store: TaskStore, number: int) -> Task:
    task = store.get(number)
    assert task is not None
    return task


# BLIM-AC20, AC 3
def test_the_store_holds_five_open_tasks_and_their_calls(tmp_path: Path) -> None:
    store = TaskStore(tmp_path / "tasks.sqlite")
    first, second, third, fourth, fifth = [add(store, f"chat-{n}") for n in range(5)]
    assert store.begin(first, NOW)

    assert store.add("chat-a", "trains", "request", "text") is None

    assert store.end(first, "done", None)
    sixth = add(store)
    calls = [
        ModelCall("a-model", 10, 2, 1, 2, web_searches=1),
        ModelCall("a-model", 20, 4, 3, 4, cache_read_tokens=5, cache_write_5m_tokens=6),
    ]
    for call in calls:
        store.add_call(sixth, call)

    # A store opened anew on the same file, as after a restart, holds the same.
    store = TaskStore(tmp_path / "tasks.sqlite")
    numbers = [task.number for task in store.all()]
    assert numbers == [first, second, third, fourth, fifth, sixth]
    assert store.calls(sixth) == calls

    store.delete(sixth)

    assert store.get(sixth) is None
    assert store.calls(sixth) == []
    assert add(store) > sixth


# BTASK-AC8, AC 6
def test_only_an_open_task_of_the_conversation_is_cancelled(tmp_path: Path) -> None:
    store = TaskStore(tmp_path / "tasks.sqlite")
    running = add(store)
    waiting = add(store)
    ended = add(store)
    assert store.begin(running, NOW)
    assert not store.begin(running, NOW)
    assert store.end(ended, "the answer", None)
    before = store.all()

    assert store.cancel("chat-b", running) is None
    assert store.cancel("chat-b", waiting) is None
    assert store.cancel("chat-a", ended) is None
    assert store.cancel("chat-a", ended + 100) is None
    assert store.all() == before
    assert not store.begin(ended, NOW)

    cancelled = store.cancel("chat-a", running)
    assert cancelled is not None
    assert cancelled.number == running
    assert kept(store, running).state == "cancelled"
    assert not store.end(running, "too late", None)
    assert kept(store, running).message is None
    assert not store.begin(running, NOW)
    assert store.cancel("chat-a", running) is None

    assert store.cancel("chat-a", waiting) is not None
    assert store.get(waiting) is None
    assert not store.end(waiting, "too late", None)
    assert store.open_of("chat-a") == []


def garbage(path: Path) -> None:
    path.write_bytes(b"the secret plan is not a database\n" * 200)


def another_version(path: Path) -> None:
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE tasks (words TEXT)")
        db.execute("INSERT INTO tasks VALUES ('the secret plan')")
        db.execute("PRAGMA user_version = 7")


# BTASK-AC15, AC 8
@pytest.mark.parametrize("spoil", [garbage, another_version])
def test_an_unreadable_store_is_set_aside(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, spoil: Callable[[Path], None]
) -> None:
    path = tmp_path / "tasks.sqlite"
    spoil(path)
    spoiled = path.read_bytes()

    store = TaskStore(path)

    [aside] = tmp_path.glob("tasks.sqlite.*.aside")
    assert aside.name.split(".")[2].isdigit()
    assert aside.read_bytes() == spoiled
    assert store.all() == []
    assert kept(store, add(store)).state == "waiting"
    warnings = [record for record in caplog.records if record.levelno >= logging.WARNING]
    assert len(warnings) == 1
    assert "secret plan" not in caplog.text
