# Code report: web-pages

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_brain_agent.py::test_both_answering_models_are_told_to_give_the_complete_address_of_a_page` |
| AC 2 | done | `tests/test_brain_limits.py::test_the_sixth_request_of_a_research_task_closes_and_its_words_are_the_report` |
| AC 3 | done | `tests/test_brain_limits.py::test_billed_at_the_most_a_message_and_its_two_tasks_stay_within_their_spending` |
| AC 4 | done | No test of the repository may ask the real models, so the operator checks the two answers after the run, and that check is still open. |
| AC 5 | done | `tests/test_brain_tasks.py::test_a_task_whose_run_is_over_holds_no_place_where_the_kept_tasks_failed` |
| AC 6 | done | `tests/test_brain_tasks.py::test_the_running_service_sends_a_message_once_the_outbox_takes_it` |
| AC 7 | done | `tests/test_brain_records.py::test_a_tasks_entry_is_added_once_the_journal_takes_it` |
| AC 8 | done | `tests/test_gateway_hand_over.py::test_a_question_that_a_stop_of_the_brain_cuts_short_is_answered_and_journalled_once` |
| AC 9 | done | `tests/test_brain_records.py::test_work_that_no_caller_records_is_journalled_once` |

The tests that name AC 4 show only what the operator's check rests on: the shipped instructions and the page limit.

## Verification

The plan's commands are `uv run pytest` and `make check`. No phase ran either of them; they are run once after this report is written, and the gate's run is the evidence.

The phases' own runs showed:

- Phase 1: `tests/test_brain_agent.py` and `tests/test_brain_limits.py`, 96 passed; 5 had failed before the change, for the old page limit, the missing instruction line and the old money figures (the guard tests of rows 1.2, 1.5, 1.8 and 1.9 were not among them). `ruff check` and `ruff format --check` ran on both files.
- Phase 2: `tests/test_brain_service.py`, `tests/test_brain_records.py` and `tests/test_gateway_hand_over.py`, 128 passed; the new tests had failed before the change. `ruff` and `mypy` were not run.
- Phase 3: `tests/test_journal.py`, 21 passed; the 3 new tests had failed first. `mypy` and `ruff` ran on the two changed files.
- Phase 4: `tests/test_brain_tasks.py`, `tests/test_brain_records.py` and `tests/test_brain_service.py`, 125 passed, also repeated file by file under concurrent runs. `ruff check`, `ruff format --check` and `mypy` were clean.

## Deviations

- Row 2.4: the test also holds a second run, of a spoken question, and waits for its reply before it lets the first run go on. It shows without timing that the stop has reached both runs.
- Row 4.14: a model call that the kept tasks do not take is warned about at each such call. Only the steps that settle an ended task warn once for each task.
- Phase 4: the completion marks went into the plan in three edits, not one.
- Phase 4 tests: the helpers `Disk`, `blocked`, `sending`, `Memory` and `tried_again` are in `tests/test_brain_tasks.py`, and the other test files import two of them.

## Specs read outside the plan

Searched for what the changed files give to someone outside; none of these behaviours is made false by the change:

- `owner-alerts.spec.md` (TGB-B9, TGB-B10)
- `question-cases.spec.md` (CASE-B1)
- `voice-turn.spec.md` (TURN-B31)
- `follow-up-turn.spec.md` (the follow-up turn that the text agent is asked about again)
- `outbox.spec.md` (OUT-B3)
- `brain-service.spec.md`, `agent-traces.spec.md` and `reminders.spec.md`

## Accepted limits

No second store keeps what is to be tried again, so where the task store takes no write until after a restart:

- a chat can get a second message about a task, or `not finished` after its answer;
- a journal entry that was written, but not marked so in the store, is added once more at that start;
- a task that could not begin, and whose end the store never took, counts as one that only waited.

## Follow-up work

- The comment in `src/homespeaker/gateway/hand_over.py` (above `_unreachable`) says that the brain's service never names the stage `connection`. It now does, for a spoken question that a stop cuts short.
- A failed `outbox.send` can leave its `.tmp` file, as a retried reminder already does.
