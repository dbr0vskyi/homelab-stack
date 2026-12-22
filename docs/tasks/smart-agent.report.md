# Code report: smart-agent

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_brain_service.py::test_memory_and_reminders_survive_a_new_service_in_a_private_folder` |
| AC 2 | done | `tests/test_brain_agent.py::test_research_stands_alone_and_only_its_report_is_kept` |
| AC 3 | done | `tests/test_reminders.py::test_due_reminders_reach_the_outbox_within_10_seconds` |
| AC 4 | done | `tests/test_brain_service.py::test_a_slow_run_is_pending_and_its_text_goes_to_the_outbox` |
| AC 5 | done | `tests/test_brain_service.py::test_without_an_owner_a_slow_voice_question_ends_in_time` |
| AC 6 | done | `tests/test_brain_service.py::test_a_lost_client_stops_the_work_of_a_running_and_of_a_queued_message` |
| AC 7 | done | `tests/test_brain_service.py::test_a_voice_question_and_the_memory_stay_apart` |
| AC 8 | done | `tests/test_brain_limits.py::test_a_closing_request_without_an_answer_could_not_finish` |
| AC 9 | done | `tests/test_brain_client.py::test_no_service_and_a_cancelled_handler_are_a_reply_and_no_error` |
| AC 10 | done | `tests/test_costs.py::test_both_default_models_have_every_price` |
| AC 11 | done | `tests/test_brain_records.py::test_each_run_is_one_trace_with_every_call` |
| AC 12 | done | `tests/test_brain_compose.py::test_the_scripts_start_the_brain_only_when_it_is_enabled` |
| AC 13 | done | `tests/test_brain_client.py::test_no_other_program_loads_the_agents_libraries` |
| AC 14 | done | `tests/test_brain_client.py::test_think_prints_the_answer_of_a_terminal_request` |
| AC 15 | open | `tests/test_brain_records.py::test_a_waited_reply_holds_every_call_and_is_not_journalled` |

AC 15 is open because of its clause about the spending alerts (see Not done). The named test shows that a reply's record holds the cache and search counts, the sub-agent's included.

## Not done

The clause of criterion 15 about the spending alerts, and with it TGB-AC24, which has no test.

- The shared function is in module `homespeaker.costs`: `entries_cost(entries: Iterable[Entry], prices: Mapping[str, Price] = PRICES) -> float`.
- The change left: in `src/homespeaker/telegram/watch.py`, `_check_spending` calls `entries_cost` where it calls `cost` (line 128). It is for the bot's own work, after both branches are merged.
- Until then the alerts price every input token of a brain run at the input rate, cached ones included, and count no web search.
- The rest of criterion 15 is built. The sum is shown by `tests/test_costs.py::test_each_billed_number_is_counted_once_at_its_own_price`, and the largest cost is in the decision record.

## Verification

The plan's commands are `make check` and `uv run pytest`. Their run is the preview made after this report was written, and the gate runs them itself.

The phases' own test runs showed:

- Phase 1: `tests/test_settings.py`, `tests/test_journal.py`, `tests/test_costs.py`, `tests/test_telegram_bot.py`: 58 passed. `tests/test_telegram_watch.py` and `tests/test_eval_report.py`: 35 passed.
- Phase 2: `tests/test_brain_client.py`: 8 passed. Ruff and mypy clean on the changed files.
- Phase 3: `tests/test_brain_agent.py`, `tests/test_brain_limits.py`, `tests/test_brain_records.py`: 45 passed. Mypy and `ruff check` clean.
- Phase 4: `tests/test_brain_service.py`, `tests/test_reminders.py`, `tests/test_brain_records.py`, `tests/test_tracing.py`: 63 passed. Ruff and mypy clean.
- Phase 5: `tests/test_stack.py`, `tests/test_gateway_compose.py`, `tests/test_brain_compose.py`, `tests/test_brain_memory.py`: 22 passed. Ruff and mypy clean.

After the test changes of the second visit, the nine test files with changed tests gave 121 passed and 1 failed. The failure was a mistake in the new test code of `tests/test_reminders.py`; after the fix that file gave 6 passed. `ruff check`, `ruff format --check` and `mypy` were clean.

The third visit moved the id comments of this task's parametrized tests from above the decorators to directly above `def`, because the check did not read the ids of AC 8 and AC 12 above a decorator of several lines. No test or source code changed otherwise. The six test files touched gave 99 passed; `ruff check tests` and `ruff format --check` were clean.

The fourth visit fixed the review's two findings and two smaller remarks. `tests/test_brain_limits.py`, `tests/test_brain_records.py`, `tests/test_brain_service.py` and `tests/test_brain_agent.py` gave 91 passed; `ruff check`, `ruff format --check` and `mypy` were clean. The strengthened tests of BRAIN-AC9, BRAIN-AC15, BLIM-AC6 and BREC-B1 were seen to fail with their behaviour taken away (the code was then restored), and the new tests of refused calls and of a given-up voice question failed before the fix.

The fifth visit changed comment lines in tests only: a criterion id was removed from each test that does not assert that criterion's result. These are the five the review named (BASK-AC8, BLIM-AC9, BRAIN-AC12, BLIM-AC1, BLIM-AC2) and two more of the same kind in `tests/test_brain_limits.py`: BLIM-AC16 on the paused closing reply and BLIM-AC9 on the arithmetic of the largest cost. Every one of these criteria is still carried by another test. The three files touched, `tests/test_brain_client.py`, `tests/test_brain_limits.py` and `tests/test_brain_service.py`, gave 72 passed.

The sixth visit fixed the review's finding on test ids and acted on its notes.

- Test ids removed from tests that did not show the whole of their criterion: TGB-AC19 and BREC-AC2 (the two named), BLIM-AC9 from two tests of single steps of the sum, BRAIN-AC12 from the test of a stopped run. Every one of these is still carried by another test.
- Tests strengthened to assert their criterion: BRAIN-AC10, BLIM-AC7, BASK-AC7 and AC 9 now assert the reply that `ask` returns; BLIM-AC9's voice question asserts the tram times from a fake timetable; BRAIN-AC4, BRAIN-AC8, BRAIN-AC9, BLIM-AC1 and BLIM-AC3 assert more of theirs.
- Fixed, each with a test seen to fail first: a stop could record a voice question that its caller also records; a reminder being sent could be reported as cancelled, or one cancelled after it was read as due could still be sent.
- The voice instructions no longer let the model leave out the full answer (BRAIN-B20).

`tests/test_brain_service.py`, `tests/test_reminders.py`, `tests/test_brain_limits.py`, `tests/test_brain_agent.py`, `tests/test_brain_records.py` and `tests/test_costs.py` gave 109 passed; `ruff check`, `ruff format --check` and `mypy` were clean.

## Deviations

Sixth visit:

- A cancel that arrives while its reminder is being sent waits for the sending to end and then answers that there is no such reminder. `ReminderStore` gained `send_if_due` for this.

Fourth visit:

- A tool call that the brain answers without running a tool is recorded as a failed call with the output `not run` and its arguments, redacted like those of any call: a fourth research task, a tool that does not exist and a file tool that no agent may have. A task with no room was recorded already, since it starts and fails.
- `Reply` has no `tool_calls` field, and the task fixes its fields, so no field was added. The refused calls are shown in the run's record (`tests/test_brain_limits.py`) and in the trace (`tests/test_brain_records.py`).
- A voice question given up while it waits for one of the three places now stops waiting, and the next voice question is not turned away (BRAIN-B23).

Phase 1:

- Beyond the fields of row 1.6, the Usage docstring and the size comment in `journal.py` were updated (25,000 to 20,000 questions, an estimate, since each line is now longer).

Phase 2:

- None from the plan. `ask_from_terminal` is not in `client.__all__`, which lists only the five names of row 2.4. One unwrapped line in `brain/client.py` was formatted.

Phase 3:

- The answering model's closing cost also counts the reports already finished for that reply, not only 8,000 for each missing one; else the bound could be passed.
- `cache_control` comes from the library's caching middleware on agent requests and is set by the summary call itself. `LimitMiddleware` adds none.
- The check of a current text message that is too long is `limits.check_current_message`, called by `assistant.py` before the graph. It cannot count the `task` tool that the graph makes, which `LimitMiddleware` counts before the first request. The voice check of 16,000 is in `LimitMiddleware`.
- `RunLimits` takes `voice` and `model`, not the source.
- The summary subclass calls two private helpers of the library.
- A test was added for a task that no closing request fits.

Phase 4:

- `RunRecorder.failed_call` is replaced by `failed_calls`, `all_model_calls` and `all_tool_calls`, so cancelled requests and unanswered web calls reach the trace.
- A voice question without an owner that is still queued when its wait ends is answered at once, not after its run ends, as it has no calls.
- A stop closes a still-waiting caller's connection without a reply, so the run the brain journals is not recorded twice.
- A second instance remembers sent reminders before it finds the socket taken, as the design puts that before the socket opens.
- The test files of phases 2 and 3 were not run in phase 4, although `assistant.py` changed (the hashed thread id).

Phase 5:

- The memory limit, 576M, comes from a peak of 268 MiB on an arm64 Mac, not the Pi. The check on the Pi is in the plan's list for a person.
- In `claude-sonnet-5-6-prices.rsrch.md` (row 5.14), conclusion 5 was also reworded and `costs.py` added to its sources row; else both stayed false.
- F9 of that note and `docs/setup-guide.md` say that the spending alerts still count input and output tokens only.
- The LangSmith source of the other research note named 0.18.2 in its label and kept its URL.

After the phases:

- `docs/setup-guide.md` (row 5.10): the `think` example is two questions, the second building on the first.
- `docs/research/deep-agents-and-claude-api-behaviour.rsrch.md` (row 5.13): the LangSmith source names the installed package at the version `uv.lock` pins, in place of a URL of `main`.
- Tests of rows already marked were changed so that each acceptance criterion is carried by a test (`AC <n>`) and the named one starts at `ask`, the command line or the scripts. Several that called the service's handler or the assistant now run the service and ask it over its socket, and some assert more of their criterion. `tests/fake_claude_brain.py` gained `service_on_socket` and `serving`, which replace two copies of the latter.

## For a person, after the merge

Each needs a key or the Pi; the plan's hand-off section lists them: one real request that searched twice (its bill and its count before sending), a conversation past 30,000 tokens, one real closing request while a web tool call is open, and the memory of the `brain` service on the Pi.

## Specs read for step 7

Outside the plan's front matter, no behaviour read was found false:

- `agent-evaluation.spec.md` (AEV-B18, AEV-AC21), `evaluation.spec.md` (EVAL-B32): a price was added and `Price` gained fields.
- `text-agent.spec.md`: `cli.py` gained commands and `tracing.py` a second sender.
- `tram-departures.spec.md`: `cli.py` gained commands; `trams next` is as before.
- `voice-gateway.spec.md` (GATE-B14 to GATE-B21): `docker-compose.yml` and `scripts/lib/services.sh` changed.
- `voice-turn.spec.md` (TURN-B20, TURN-B21): logging and tracing.
- `dev-checks.spec.md` (DEV-B3): a shell script changed.
