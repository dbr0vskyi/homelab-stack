---
task: journal-lock
complexity: simple
status: planned
specs: [docs/specs/question-journal.spec.md, docs/specs/brain-records.spec.md]
---

# Plan: lock the journal file while a line is added

## 0. Hand-off

- Triage note: `docs/tasks/journal-lock.triage.md`. Hand-off: `docs/tasks/journal-lock.handoff.md`
- Specs read: `docs/specs/question-journal.spec.md`, and BTASK-B26 of `docs/specs/brain-tasks.spec.md`
- Extra files opened beyond the reading list: `docs/adr/journal-as-files-in-the-shared-data-folder.adr.md` (to see whether the lock makes it false: it does not), `tests/test_outbox.py` (it reads the first line of `tests/test_journal.py`, so verification runs it), `tempergraph.commands.json` (the allowed commands). Searches of `src/` for the callers of `record` and of the documents for the way a line is written
- Why this design: a blocking `fcntl.flock(descriptor, fcntl.LOCK_EX)` is the standard way and is what the task names. It goes between `os.open` and the look at the last byte, and the `os.close` that is already there releases it. The specs stay as they are.

Decisions on what the triage note and the hand-off leave to the plan:

- **How long a writer waits (U1):** without a time limit (R1). AC 1 asks that the entry is written after the other line is complete, however long that takes, and a limit would be a new rule that no spec states. The kernel releases the lock when its holder closes the file, exits or is killed, and a writer holds it over one look and one write only.
- **What this costs:** a holder that is alive but stopped (a paused container, say) makes the other writers wait until it goes on or ends. Meanwhile their entries are not written, and what the brain sends after a journal write (a task's message, a late result) waits too, as it does today behind a disk that does not finish a write. BTASK-B26 is about a journal that cannot be read or written; a held lock raises no error.
- **Sends after a journal write, the check's 30 seconds (CASE-B13), threads of `asyncio.to_thread` and a stop that waits for them:** no change. Every writer already calls `record` off the event loop (JRN-B7), and the wait is one look and one write long except in the stopped-holder case above.
- **A lock that cannot be taken:** `flock` raises `OSError` inside the existing `try`, so no line is written without the lock, `record` returns `False` and logs one warning (R1, row 1.3; TGB-B13, BREC-B31). It is the existing error path, so it gets no test of its own.
- **Upgrade with one container still on the earlier code:** no row. The lock holds back only writers that take it; while the containers are replaced an empty line can still appear, which reading skips.
- **Two writers at the size limit (JRN-B6):** no row. The size is looked at before the file is opened, as before, and the task's lock covers the look at the last byte and the write only.
- **Module docstring that names two writing processes:** no row. It was so before this change and neither criterion touches it; the comment over the write, which row 1.3 rewrites, is the one the task names.
- **Torn line in a spec:** the hand-off's open question keeps its default (the specs stay as they are). AC 2 is proved by the existing test, which row 1.2 tags `AC 2`.
- **Reach** (`brain/service.py`, `gateway/turn.py`, `telegram/bot.py`, `unanswered/notes.py`, `telegram/watch.py`, `docker-compose.yml`): no row. `record` keeps its signature and result, readers take no lock (the task leaves them out), and the volume is already shared.

For the code step: run the first verification command several times in a row, since the fault this task removes showed only now and then. `test_two_processes_can_write_at_once` stays unchanged.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | A writer takes an exclusive `flock` on the journal file's descriptor before it looks at the last byte and holds it through the write, waiting as long as another holds it. An entry added while another writer is in the middle of its line follows that line, with no empty line between. A writer never writes without the lock, and the comment over the write names it | JRN-B5, JRN-AC5, TGB-B13 |
| R2 | AC 2 | With the lock held by nobody, a line that was torn before is still ended before the next entry, and that entry can be read | JRN-B2, JRN-B3 |

## 2. Phases

### Phase 1: Lock the write

Goal: two writers that meet leave no empty line, and a torn line is still ended first.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 1.1 | test | R1 | `tests/test_journal.py` | AC 1 | Add `test_an_entry_waits_for_the_line_another_writer_is_writing`, marked `# JRN-AC5, AC 1`, with `clean_env`. The test plays the other writer: it makes the journal folder, opens `2026-12.jsonl` with `open("ab", buffering=0)`, takes `fcntl.LOCK_EX` on it and writes the first half of a valid entry line of source `speaker`. It replaces `fcntl.flock` (`monkeypatch.setattr(fcntl, "flock", ...)`, the real one saved first and used for its own lock) by a function that sets a `threading.Event` and then calls the real one. It submits `journal().record("Telegram", [CALL])` to a `ThreadPoolExecutor(1)` and sets the same event when that future is done, so a writer that never asks for the lock does not leave the test waiting. After `assert event.wait(10)` it writes the second half and closes the file, which releases the lock. The `with` of the file is inside the `with` of the pool, so a failed assert releases the lock before the pool waits for its thread. Then: the future's result is `True`, the file's `splitlines()` is exactly two lines, the first equal to the other writer's line, and the sources read for `TODAY` are `["speaker", "Telegram"]`. No sleep | | |
| 1.2 | test | R2 | `tests/test_journal.py` | AC 2 | Change the comment over `test_an_entry_after_a_torn_line_is_read_whole` from `# BREC-B31` to `# BREC-B31, AC 2`. The test's body stays | | A line torn with no lock held is still ended before the next entry, which is read |
| 1.3 | code | R1, R2 | `src/homespeaker/journal.py` | | `import fcntl` (the module, called as `fcntl.flock`). In `_append`, make `fcntl.flock(descriptor, fcntl.LOCK_EX)` the first statement of the `try` after `os.open`, so the `os.fstat`, the `os.pread` and the `os.write` run under it and the `os.close` in `finally` releases it. Replace the comment `O_APPEND and one write: lines of two processes never mix.` by one that says lines of two writers never mix because each holds an exclusive lock on the file from the look at its end to its one write, and that closing the file releases it. The torn-line check and its comment stay. No signature changes, so no test pins one | | |

## 3. Verification

- `uv run pytest tests/test_journal.py tests/test_outbox.py`
- `make check`

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_journal.py` | `uv run pytest tests/test_journal.py tests/test_outbox.py` |
| AC 2 | `tests/test_journal.py` | `uv run pytest tests/test_journal.py tests/test_outbox.py` |

## 4. Docs to update

- None
