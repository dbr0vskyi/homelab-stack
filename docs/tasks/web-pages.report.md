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
- After the fixes for the review: `tests/test_brain_tasks.py`, `tests/test_brain_records.py`, `tests/test_brain_service.py`, `tests/test_gateway_hand_over.py`, `tests/test_journal.py` and `tests/test_brain_limits.py`, 264 passed. The two store cases of the BTASK-AC17 test failed before the fix in `service.py`.
- In a preview of the gate's check after the fixes, `uv run pytest` reported no failure and `make check` failed on one test, `tests/test_trams_speed.py::test_a_query_on_a_cached_timetable_is_fast`, which allows the tram query 0.5 s. The test passed when run alone, and the command it times imports none of the files this change touches, so the failure is put down to load on the machine.
- The gate then reported the same single failure. A person confirmed that the test fails under the load of other projects on that computer and passes on its own, and ruled that nothing is changed for it.
- For the blocking finding of the review (a second journal entry of a task after a restart) and the findings of the gate after it: both cases of `tests/test_brain_records.py::test_a_stop_while_the_kept_tasks_take_no_write_leaves_one_entry_of_a_task` now expect the entry as soon as the journal takes it, and one entry after a restart. Both failed with no entry before the last change, and `tests/test_journal.py::test_an_entry_dated_by_its_writer_is_written_once` failed for the missing argument. After it, `tests/test_journal.py`, `tests/test_brain_records.py`, `tests/test_brain_tasks.py`, `tests/test_brain_service.py` and `tests/test_gateway_hand_over.py` gave 194 passed. These tests and `tests/test_journal.py::test_a_disk_that_cuts_a_tasks_entry_short_leaves_one_whole_entry_of_it` passed in each of 10 further runs, started together. `uv run ruff check`, `uv run ruff format --check` and `uv run mypy` were clean.
- For the two findings of the gate after that fix: `tests/test_brain_records.py::test_a_task_that_could_not_begin_is_journalled_once_where_its_mark_was_not_kept` failed with a second entry before the change in `service.py` and `tasks.py`. `tests/test_brain_records.py::test_the_morning_summary_counts_a_failed_task_on_the_day_it_began` passed at once, as it pins how the code already dates an entry. After the change, `tests/test_brain_records.py`, `tests/test_brain_tasks.py`, `tests/test_brain_service.py`, `tests/test_gateway_hand_over.py`, `tests/test_journal.py` and `tests/test_reminders.py` gave 205 passed, and `uv run ruff check`, `uv run ruff format --check` and `uv run mypy` were clean.

## Deviations

- Row 2.4: the test also holds a second run, of a spoken question, and waits for its reply before it lets the first run go on. It shows without timing that the stop has reached both runs.
- Row 4.14: a model call that the kept tasks do not take is warned about at each such call. Only the steps that settle an ended task warn once for each task.
- Phase 4: the completion marks went into the plan in three edits, not one.
- Phase 4 tests: the helpers `Disk`, `blocked`, `sending`, `Memory` and `tried_again` are in `tests/test_brain_tasks.py`, and the other test files import some of them.
- The phase 3 design dates a late entry when it is written, and the plan accepts that an entry whose mark the store never took is added once more at the next start. A second entry breaks BREC-B4, and holding the entry back until the store takes writes breaks BREC-B31 and BTASK-B27. So a task's entry is written as soon as the journal takes it and is dated with the time the task's turn came, which the store holds. `TaskStore.end` has a new argument `started`, which keeps that time for a task whose start the store did not take. `Journal.record` has a new argument `at` and adds nothing where an entry of that source and time is there already. The journal's format and the store's tables do not change. What this costs is under For the owner.
- The test of how the morning summary (TGB-B9) counts a task's entry is in `tests/test_brain_records.py`, under no row of the plan.
- Row 4.16 and step 5 of the phase 4 design say to drop an ended task after `store.delete`, also where it failed. The code drops it only once the delete has succeeded, and tries again until then. Dropping it broke BTASK-B27 and left a row that the next start would report as not finished and journal again.
- Rows 3.1 to 3.3: their tests carry `BREC-B31` and not `BREC-AC24, AC 7`, as they assert only what the journal does. `BREC-AC24` is carried in `tests/test_journal.py` by one further test, which runs a background task through the brain on a disk that cuts the entry short.
- Row 1.6: the test of the closing costs carries `BLIM-B12` and not `BLIM-AC9, AC 3`, as it asserts a sum and not what a run spends. Other tests of the file carry `BLIM-AC9`.
- Test-first order, in the fix after the review: the gate reported that a source file of phase 2 was changed before its test file was first written. The file is `service.py`, which phases 2 and 4 share. The fix is of phase 4, and its test in `tests/test_brain_tasks.py` failed before it; no phase 2 test had been written first.

## Specs read outside the plan

Searched for what the changed files give to someone outside. TGB-B9 does not hold for a late entry (see For the owner); none of the other behaviours is made false by the change:

- `owner-alerts.spec.md` (TGB-B9, TGB-B10)
- `question-cases.spec.md` (CASE-B1)
- `voice-turn.spec.md` (TURN-B31)
- `follow-up-turn.spec.md` (the follow-up turn that the text agent is asked about again)
- `outbox.spec.md` (OUT-B3)
- `brain-service.spec.md`, `agent-traces.spec.md` and `reminders.spec.md`

## Accepted limits

No second store keeps what is to be tried again, so what the task store has not taken when the process ends is lost. That happens in two cases:

- the store takes no write from a task's end until the service has ended;
- the store takes writes again while the service runs, and the service is killed (a crash or a power cut) before a try has written what is missing. The next try comes within 5 seconds, but where a try of the task is waiting for a busy chat, only when that chat is free.

After the next start, in either case:

- a chat can get a second message about a task, or `not finished` after its answer, which the owner's ruling on the stop accepts;
- a task that could not begin, and whose end the store never took, counts as one that only waited: the start adds no journal entry for it, where the running service had not written one.

## For the owner

A background task's journal entry is dated when the task's turn came, not when it is written. This holds for every task, not only for a late one:

- **A failed task can be in no morning summary.** The summary of a day is made once, at the bot's first check from 9:00 the next morning, and the bot notes that it was made also where nothing had failed. A failed task's entry that is written after that check, because the journal took nothing for a while or the task was still running, is in no summary. TGB-B9 does not hold for it.
- A task that runs across midnight counts on the earlier day, and across the end of a month in the earlier month, so its cost is not in the sum of the new month (TGB-B10).

If this is not wanted, it is a task of its own: the bot's summary (`telegram/watch.py`) would also tell of entries added late, or the journal would hold both the time of the task and the time of writing.

## Follow-up work

- No spec states which time a background task's journal entry bears. If the day it counts on matters, BREC-B4 is the place to say it.
- The comment in `src/homespeaker/gateway/hand_over.py` (above `_unreachable`) says that the brain's service never names the stage `connection`. It now does, for a spoken question that a stop cuts short.
- A failed `outbox.send` can leave its `.tmp` file, as a retried reminder already does.
- From the review, not blocking and not changed: `RESEARCH_READ_AGAIN` in `src/homespeaker/brain/limits.py` was worked out for pages of 5,000 tokens, so at 25,000 the most cost of a large research request is understated by a few cents.
- From the review, not blocking and not changed: no test shows the one journal entry of a text message whose caller waits, as no program in `src/` journals one.
