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
- For the two findings of the gate after that fix: `tests/test_brain_records.py::test_a_task_that_could_not_begin_is_journalled_once_where_its_mark_was_not_kept` failed with a second entry before the change in `service.py` and `tasks.py`.
- For the person's ruling on the time of an entry and on `RESEARCH_READ_AGAIN` (rows 1.14 to 1.17, 3.6 to 3.8, 4.20 and 4.21): four tests failed before the change in the source files, one in `tests/test_journal.py`, two in `tests/test_brain_records.py` and the new case of the test of BLIM-AC26 in `tests/test_brain_limits.py`. After it, `tests/test_journal.py`, `tests/test_brain_records.py`, `tests/test_brain_limits.py`, `tests/test_brain_tasks.py`, `tests/test_brain_service.py` and `tests/test_gateway_hand_over.py` gave 272 passed, and the new tests passed in each of 10 runs, some started together. `uv run ruff check`, `uv run ruff format --check` and `uv run mypy` were clean.
- For the gate's finding on two tests that named criteria they do not assert: `BREC-AC24`, `BREC-B31` and `AC 7` came off the test of the morning summary, and `BREC-AC9` off the test of the month's end. A repeat of the full-month case came out of `tests/test_journal.py`. After it, `tests/test_brain_records.py` and `tests/test_journal.py` gave 71 passed.
- For the gate's finding that the test of the month's end also named `ALR-AC1`, which it does not prove: the id came off its comment. `tests/test_telegram_watch.py` carries that criterion. After it, `tests/test_brain_records.py`, run alone, gave 48 passed.

- For the review's second set of findings: `tests/test_journal.py::test_a_byte_that_is_not_utf_8_harms_only_its_own_line` failed with `UnicodeDecodeError` out of `record` before the change in `journal.py`. After it, `tests/test_journal.py` gave 24 passed.
- For the review's third set of findings, each test failed before its fix:
  - both cases of `tests/test_brain_tasks.py::test_a_restart_does_not_remember_a_result_a_second_time`: after two restarts the model was sent the answer three times;
  - both cases of `tests/test_outbox.py::test_a_message_that_could_not_be_kept_leaves_no_file`: the `.tmp` file stayed;
  - `tests/test_brain_records.py::test_a_stop_adds_an_entry_only_for_a_waiting_question_of_think`, with the order that breaks it forced (the spoken question at its second request before the others start) and requests still held by count: it timed out.
- After those fixes `tests/test_brain_records.py` gave 48 passed, and `tests/test_brain_tasks.py`, `tests/test_brain_service.py`, `tests/test_gateway_hand_over.py`, `tests/test_outbox.py` and `tests/test_reminders.py` gave 147 passed. The five new or changed test cases passed in each of 10 further runs, started together. `uv run ruff check`, `uv run ruff format --check` and `uv run mypy` were clean.

## Deviations

- After the third review, a result is remembered under a fixed id made from the task's number and the time its turn came (without one, its number and request), so the memory holds it once; the store has no new column. The notice that the work was not finished has an id of its own, ending in `-unfinished`. With the result's id, a start after a store that never took the end would replace the answer in the chat's memory with that notice.
- After the third review, `outbox.send` removes its `.tmp` file when writing or renaming it fails, and raises the same error. `outbox.spec.md` says so in OUT-B14 and OUT-AC16. No plan row names `outbox.py`, its spec or its test, and the phase 4 design had accepted the leftover file. `assistant.py` is changed for the id, and no plan row names it either.

- After the review, `journal.py` reads a journal file with `errors="replace"`, so a damaged byte harms only its own line. No plan row names this change or its test.
- Rows 1.13 and 1.17 ask for a line above the decision record's table that says what its figures count. As the run's review ruled, that line is gone and the figures are rewritten for 25,000 tokens a page: the research column and its sums, three research requests (1.92), the cost with PDFs (2.10) and, under A1, the cost if a request's own tool uses are billed as input (3.80, being 1.06 and seven more bills of 165,000 tokens at 2.50 per million, less the 0.11 already counted). The record also says that with a dearer researcher model a first research request after a long chat can be a closing one.
- A scenario of BREC-B31 and one of BASK-B14 say the two accepted limits of having no second store. No code changed for them.
- Row 4.20 names `BREC-AC24` and `BREC-AC9` in its Proves cell, but its two tests no longer carry them. Other tests of `tests/test_brain_records.py` prove both. The cell is unchanged, as the code step edits only marks and status.
- Row 2.4: the test also holds a second run, of a spoken question, and waits for its reply before it lets the first run go on. It shows without timing that the stop has reached both runs.
- Row 4.14: a model call that the kept tasks do not take is warned about at each such call. Only the steps that settle an ended task warn once for each task.
- Phase 4: the completion marks went into the plan in three edits, not one.
- Phase 4 tests: the helpers `Disk`, `blocked`, `sending`, `Memory` and `tried_again` are in `tests/test_brain_tasks.py`, and the other test files import some of them.
- The phase 4 design accepts that an entry whose mark the store never took is added once more at the next start. A second entry breaks BREC-B4, and holding the entry back until the store takes writes breaks BREC-B31 and BTASK-B27. So, as a person ruled, an entry is dated when it is written, and a background task's entry also holds when the task's turn came, as `task_began` (JRN-B19). `Journal.record` adds nothing where an entry of that source and `task_began` is in a kept month from that of `task_began` on. `TaskStore.end` has a new argument `started`, which keeps that time for a task whose start the store did not take. The store's tables do not change. The plan rows for this are 3.6 to 3.8, 4.20 and 4.21.
- Rows 1.14 to 1.17 replace "everything else stays" of row 1.12: `RESEARCH_READ_AGAIN` is 0.11 dollars, worked out for pages of 25,000 tokens by the method of the decision record.
- Row 4.16 and step 5 of the phase 4 design say to drop an ended task after `store.delete`, also where it failed. The code drops it only once the delete has succeeded, and tries again until then. Dropping it broke BTASK-B27 and left a row that the next start would report as not finished and journal again.
- Rows 3.1 to 3.3: their tests carry `BREC-B31` and not `BREC-AC24, AC 7`, as they assert only what the journal does. `BREC-AC24` is carried in `tests/test_journal.py` by one further test, which runs a background task through the brain on a disk that cuts the entry short.
- Row 1.6: the test of the closing costs carries `BLIM-B12` and not `BLIM-AC9, AC 3`, as it asserts a sum and not what a run spends. Other tests of the file carry `BLIM-AC9`.
- Test-first order, in the fix after the review: the gate reported that a source file of phase 2 was changed before its test file was first written. The file is `service.py`, which phases 2 and 4 share. The fix is of phase 4, and its test in `tests/test_brain_tasks.py` failed before it; no phase 2 test had been written first.
- Test-first order, in the fixes for the third review: the gate reported the same for `service.py`. The change there is the fixed id of a remembered message, whose test is also in `tests/test_brain_tasks.py`, of phase 4. The fixes are committed as they are; no source or test file was changed after that report.

## Specs read outside the plan

Searched for what the changed files give to someone outside. None of these behaviours is made false by the change:

- `owner-alerts.spec.md` (TGB-B9, TGB-B10)
- `question-cases.spec.md` (CASE-B1)
- `voice-turn.spec.md` (TURN-B31)
- `follow-up-turn.spec.md` (the follow-up turn that the text agent is asked about again)
- `outbox.spec.md` (OUT-B3; edited after the third review, see Deviations)
- `brain-service.spec.md`, `agent-traces.spec.md` and `reminders.spec.md`

## Accepted limits

No second store keeps what is to be tried again, so what the task store has not taken when the process ends is lost. That happens in two cases:

- the store takes no write from a task's end until the service has ended;
- the store takes writes again while the service runs, and the service is killed (a crash or a power cut) before a try has written what is missing. The next try comes within 5 seconds, but where a try of the task is waiting for a busy chat, only when that chat is free.

After the next start, in either case:

- a chat can get a second message about a task, or `not finished` after its answer, which the owner's ruling on the stop accepts;
- a task that could not begin, and whose end the store never took, counts as one that only waited: the start adds no journal entry for it, where the running service had not written one.

## Follow-up work

- The comment in `src/homespeaker/gateway/hand_over.py` (above `_unreachable`) says that the brain's service never names the stage `connection`. It now does, for a spoken question that a stop cuts short.
- From the review, not blocking and not changed: no test shows the one journal entry of a text message whose caller waits, as no program in `src/` journals one.
