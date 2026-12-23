# Code report: journal-lock

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_journal.py::test_an_entry_waits_for_the_line_another_writer_is_writing` |
| AC 2 | done | `tests/test_journal.py::test_an_entry_after_a_torn_line_is_read_whole` |

## Verification

The results of `make check` and of the gate's own runs are not part of this report: the preview runs after it is written.

- `uv run pytest tests/test_journal.py tests/test_outbox.py`: passed, 36 tests, after the code change
- `uv run pytest tests/test_journal.py` before the code change: the two new tests failed (the writer did not wait; `LOCK_WAIT_SECONDS` did not exist), the other 24 passed
- `uv run pytest -q tests/test_journal.py -k "waits_for_the_line or held_locked or two_processes"`: passed in ten runs issued together, 3 tests each
- `uv run pytest tests/test_journal.py` after `test_a_journal_held_locked_holds_no_message_back` was changed to assert the message's text and chat, as BTASK-AC17 asks: passed, 26 tests
- `make check`: not run by itself; left to the preview

## Deviations

- `uv run pytest tests/test_journal.py tests/test_outbox.py`, the plan's first verification command, was run once as a test run after the phase. The code step keeps the full verification commands for the preview, and `tests/test_outbox.py` is named by no row.
- The plan asks to run the first verification command several times in a row. Instead, the three tests of two writers were repeated ten times from `tests/test_journal.py`.

## Specs read outside the plan's front matter

Searched `docs/specs/` for "journal" and for stop times. None of these is made false by the change:

- `telegram-bot.spec.md`: TGB-B41 and the stop grace period of the `telegram` service, longer than the 60 seconds the bot waits for a reply
- `brain-client.spec.md`: BASK-B15, the 10 seconds a stop gives a run
- `question-cases.spec.md`: CASE-B13, a check that fails
- `agent-traces.spec.md`, `owner-alerts.spec.md`, `case-check-evaluation.spec.md`, `follow-up-turn.spec.md`, `voice-hand-over.spec.md`, `weather-forecast.spec.md`: the lines that name the journal
