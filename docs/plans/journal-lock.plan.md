---
task: journal-lock
complexity: simple
status: completed
specs: [docs/specs/question-journal.spec.md, docs/specs/brain-records.spec.md, docs/specs/brain-tasks.spec.md]
---

# Plan: lock the journal file while a line is added

## 0. Hand-off

- Triage note: `docs/tasks/journal-lock.triage.md`. Hand-off: `docs/tasks/journal-lock.handoff.md`
- Specs read: `docs/specs/question-journal.spec.md`, and BTASK-B26 of `docs/specs/brain-tasks.spec.md`
- Extra files opened beyond the reading list: `docs/adr/journal-as-files-in-the-shared-data-folder.adr.md` (to see whether the lock makes it false: it does not), `tests/test_outbox.py` (it reads the first line of `tests/test_journal.py`, so verification runs it), `tests/test_brain_tasks.py` (the helpers that row 1.4 uses), `tempergraph.commands.json` (the allowed commands). Searches of `src/` for the callers of `record` and of the documents for the way a line is written
- Why this design: an exclusive `flock`, as the task names, goes between `os.open` and the look at the last byte, and the `os.close` that is already there releases it. The wait for it has a time limit, because the brain writes a task's entry before it leaves the task's message, and BTASK-B26 lets the journal hold no message back. `flock` has no time limit of its own and `signal.alarm` works in the main thread only, so the standard way is `LOCK_EX \| LOCK_NB` tried again until a deadline. The specs stay as they are.

Decisions on what the triage note and the hand-off leave to the plan:

- **How long a writer waits (U1):** at most 5 seconds (R3, rows 1.3 and 1.4). A writer holds the lock over one look and one write only, so a lock held that long is a journal that cannot be written: one warning (TGB-B13), and a background task's entry is tried again (BREC-B31) while its message is left (BTASK-B26).
- **What this costs:** a holder that is alive but stopped (a paused container, say), or a disk that needs more than 5 seconds for one entry while a second writer waits, makes that writer give up. The entry of a question or a check is then lost, with the warning. A task's entry is added later.
- **Sends after a journal write, the check's 30 seconds (CASE-B13), threads of `asyncio.to_thread` and a stop that waits for them:** covered by R3. Each waits for the lock at most 5 seconds, so `brain/service.py` and `unanswered/notes.py` stay as they are.
- **A lock that cannot be taken:** `flock` raises `OSError` inside the existing `try`, and a wait that runs out raises `TimeoutError`, which is an `OSError`. So no line is written without the lock, and `record` returns `False` and logs one warning (R1, R3; row 1.4 tests it).
- **Upgrade with one container still on the earlier code:** no row. The lock holds back only writers that take it; while the containers are replaced an empty line can still appear, which reading skips.
- **Two writers at the size limit (JRN-B6):** no row. The size is looked at before the file is opened, as before, and the task's lock covers the look at the last byte and the write only.
- **Module docstring that names two writing processes:** no row. It was so before this change and neither criterion touches it; the comment over the write, which row 1.3 rewrites, is the one the task names.
- **Torn line in a spec:** the hand-off's open question keeps its default (the specs stay as they are). AC 2 is proved by the existing test, which row 1.2 tags `AC 2`.
- **Reach** (`brain/service.py`, `gateway/turn.py`, `telegram/bot.py`, `unanswered/notes.py`, `telegram/watch.py`, `docker-compose.yml`): no row. `record` keeps its signature and result, readers take no lock (the task leaves them out), and the volume is already shared.

For the code step: run the first verification command several times in a row, since the fault this task removes showed only now and then. `test_two_processes_can_write_at_once` stays unchanged.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | A writer takes an exclusive `flock` on the journal file's descriptor before it looks at the last byte and holds it through the write, waiting while another holds it (up to the limit of R3). An entry added while another writer is in the middle of its line follows that line, with no empty line between. A writer never writes without the lock, and the comment over the write names it | JRN-B5, JRN-AC5 |
| R2 | AC 2 | With the lock held by nobody, a line that was torn before is still ended before the next entry, and that entry can be read | JRN-B2, JRN-B3 |
| R3 | AC 1 | A writer waits for the lock at most 5 seconds. Where it is still held, nothing is written and the write has failed like any other: `record` returns `False` with one warning. So a task's message is left without waiting for the journal, and the task's entry is added once the lock is free | BTASK-B26, BTASK-AC17, TGB-B13, BREC-B31 |

## 2. Phases

### Phase 1: Lock the write

Goal: two writers that meet leave no empty line, a torn line is still ended first, and a lock that stays held holds no message back.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 1.1 | test | R1 | `tests/test_journal.py` | AC 1 | Add `test_an_entry_waits_for_the_line_another_writer_is_writing`, marked `# JRN-AC5, AC 1`, with `clean_env`. The test plays the other writer: it makes the journal folder, opens `2026-12.jsonl` with `open("ab", buffering=0)`, takes `fcntl.LOCK_EX` on it and writes the first half of a valid entry line of source `speaker`. It replaces `fcntl.flock` (`monkeypatch.setattr(fcntl, "flock", ...)`, the real one saved first and used for its own lock) by a function that calls the real one and, where that raises `BlockingIOError`, sets a `threading.Event` and raises it on. It submits `journal().record("Telegram", [CALL])` to a `ThreadPoolExecutor(1)` and sets the same event when that future is done, so a writer that never asks for the lock does not leave the test waiting. After `assert event.wait(10)` and `assert not future.done()` (the writer was refused and waits) it writes the second half and closes the file, which releases the lock. The `with` of the file is inside the `with` of the pool, so a failed assert releases the lock before the pool waits for its thread. Then: the future's result is `True`, the file's `splitlines()` is exactly two lines, the first equal to the other writer's line, and the sources read for `TODAY` are `["speaker", "Telegram"]`. No sleep | ✓ 2026-12-23 | |
| 1.2 | test | R2 | `tests/test_journal.py` | AC 2 | Change the comment over `test_an_entry_after_a_torn_line_is_read_whole` from `# BREC-B31` to `# BREC-B31, AC 2`. The test's body stays | ✓ 2026-12-23 | A line torn with no lock held is still ended before the next entry, which is read |
| 1.4 | test | R3 | `tests/test_journal.py` | BTASK-AC17 | Add `test_a_journal_held_locked_holds_no_message_back`, marked `# BTASK-B26, BTASK-AC17`, with the `claude` fixture, `tmp_path`, `monkeypatch` and `caplog`. Set `homespeaker.journal.LOCK_WAIT_SECONDS` to `0.1` with `monkeypatch.setattr`. Write one entry with `Journal(Settings()).record("speaker", [CALL])` (real clock, so the task's entry goes to the same file), open that file with `open("ab")` outside the coroutine and take `fcntl.LOCK_EX` on it. In a `brain_tasks.service`, inside a `try` whose `finally` unlocks with `LOCK_UN` (so a failing run does not hang): handle `brain_tasks.asked("start:boats")`, `await brain_tasks.until(brain_tasks.left)`, and assert that `brain_tasks.journal()` holds the source `speaker` only. After the `finally`, `await brain_tasks.tried_again(running, lambda: not brain_tasks.tasks_kept())` and assert the sources are `["speaker", "Telegram"]`. At the end assert one message in `brain_tasks.left()`, and that the warnings of the logger `homespeaker.journal` are `["The journal cannot be written: TimeoutError"]` | ✓ 2026-12-23 | |
| 1.3 | code | R1, R2, R3 | `src/homespeaker/journal.py` | | `import fcntl` and `import time` (modules, called as `fcntl.flock`). Add beside `MAX_FILE_BYTES` the constants `LOCK_WAIT_SECONDS = 5.0` and `LOCK_RETRY_SECONDS = 0.01`, with a comment that a lock is held over one look and one write, so one held that long is a journal that cannot be written. Add a module function `_lock(descriptor: int) -> None` with a docstring: it takes a `time.monotonic()` deadline, then loops on `fcntl.flock(descriptor, fcntl.LOCK_EX \| fcntl.LOCK_NB)` and returns once it succeeds; on `BlockingIOError` it sleeps `LOCK_RETRY_SECONDS`, or raises `TimeoutError("the journal stays locked")` once the deadline has passed. A comment says why it polls: `flock` has no time limit of its own. In `_append`, make `_lock(descriptor)` the first statement of the `try` after `os.open`, so the `os.fstat`, the `os.pread` and the `os.write` run under the lock and the `os.close` in `finally` releases it. `record` catches the `TimeoutError` as the `OSError` it is; its docstring says that it blocks on the disk and on the file's lock. Replace the comment `O_APPEND and one write: lines of two processes never mix.` by one that says lines of two writers never mix because each holds an exclusive lock on the file from the look at its end to its one write, and that closing the file releases it. The torn-line check and its comment stay. No existing signature changes, so no test pins one | ✓ 2026-12-23 | |

## 3. Verification

- `uv run pytest tests/test_journal.py tests/test_outbox.py`
- `make check`

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_journal.py` | `uv run pytest tests/test_journal.py tests/test_outbox.py` |
| AC 2 | `tests/test_journal.py` | `uv run pytest tests/test_journal.py tests/test_outbox.py` |

## 4. Docs to update

- None
