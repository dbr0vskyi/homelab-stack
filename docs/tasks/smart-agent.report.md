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

The clause of criterion 15 about the spending alerts, and with it TGB-B10's full cost, which has no test.

- The shared function is in module `homespeaker.costs`: `entries_cost(entries: Iterable[Entry], prices: Mapping[str, Price] = PRICES) -> float`.
- The change left: in `src/homespeaker/telegram/watch.py`, `_check_spending` calls `entries_cost` where it calls `cost` (line 128). It is for the bot's own work, after both branches are merged.
- Until then the alerts price every input token of a brain run at the input rate, cached ones included, and count no web search.
- The rest of criterion 15 is built. The sum is shown by `tests/test_costs.py::test_each_billed_number_is_counted_once_at_its_own_price`, and the largest cost is in the decision record.

## Verification

The plan's commands are `make check` and `uv run pytest`. The gate runs them itself.

- `make check`: a person reported that it failed on one test of this change, `tests/test_brain_memory.py::test_three_researched_messages_at_once_fit_the_memory_limit` (1,070 others passed), so the failure was not the environment's. The cause and the fix are below.
- `uv run pytest`: the gate runs it.

In the last visit, after the review's finding on the `pending` test (no plan row was open):

- `tests/test_brain_records.py`, `test_brain_service.py`, `test_brain_agent.py`, `test_brain_limits.py`, `test_reminders.py`, `test_brain_memory.py`: 118 passed. `uv run mypy`, `uv run ruff check` and `uv run ruff format --check` passed.
- With a `pending` reply made to carry the run's calls for one run, the `pending` test failed. The line is restored.
- The two tests whose cases changed ran 10 times each in one command, with a type check asked for beside them: 20 passed.

After the fix of the memory test:

- The memory test ran 10 times in a row, while two type checks and repeated runs of other brain tests loaded the machine: 10 passed. The peak was 221 MiB, 222 MiB and then 232 MiB eight times.
- At the same time `tests/test_brain_limits.py`, `tests/test_brain_service.py` and `tests/test_brain_records.py`, three times each: 276 passed.
- With a fourth request required, the hold of the memory test failed with "after 30 s only 3 of 4 requests were under way".
- With the one-request-at-a-time lock of `limits.py` removed for one run, both tests that require no overlap failed. The lock is restored.
- `uv run ruff check` and `uv run ruff format --check` passed.

The phases of this round showed, in their own test runs:

- Phase 1: `tests/test_settings.py`, `tests/test_journal.py`, `tests/test_costs.py`, `tests/test_telegram_bot.py`: 58 passed, with 9 deprecation warnings from libraries.
- Phase 2: `tests/test_brain_client.py`: 8 passed.
- Phase 3: `tests/test_brain_agent.py`, `tests/test_brain_limits.py`, `tests/test_brain_records.py`: 61 passed. Ruff, format check and mypy passed on the two changed files.
- Phase 4: `tests/test_brain_service.py`, `tests/test_brain_records.py`, `tests/test_reminders.py`, `tests/test_tracing.py`: 72 passed.
- Phase 5: `tests/test_stack.py`, `tests/test_gateway_compose.py`, `tests/test_brain_compose.py`, `tests/test_brain_memory.py`: 22 passed. The measured memory peak was 232 MiB on an arm64 Mac, under the Compose limit of 576M.
- Phase 6: `tests/test_brain_limits.py`: 46 passed. `tests/test_brain_agent.py`, `tests/test_brain_service.py`, `tests/test_brain_records.py`, `tests/test_reminders.py`, `tests/test_brain_memory.py`: 68 passed. `ruff check`, `ruff format --check` and `mypy` were clean.
- Phase 7: `tests/test_reminders.py`, `tests/test_brain_service.py`: 44 passed. `ruff check`, `ruff format --check` and `mypy` were clean.

## Deviations

The last visit (no source file changed):

- The `pending` case of BREC-AC1 asserted an empty `model_calls` before any request had a reply. Each run of that test now asks for the time first, one request is answered and the next is held, and the event loop's clock ends the caller's wait. The cancelled and the stopped run now have one call each in their journal entry (BREC-AC3).
- The BRAIN-AC13 voice test now keeps a reminder under the same conversation name and asserts that the voice request holds nothing of it.
- `moving_clock` moved from `tests/test_brain_service.py` to `tests/fake_claude_brain.py`, so that two test files use it.
- The decision record's constraint C4 now names a direction of the agents that operate this run as its source (ruling).
- Seen by reading, not changed: a reminder tool runs in a thread, so a run cancelled between the store's write and the tool's next line could leave that reminder out of the note (BRAIN-B24). No test shows it.

The fix of the tests that depended on chance (test files only):

- The fake API answered at once, so whether requests overlapped was chance. The memory test now holds each answer until all three messages have a request under way. The count and the memory limit are unchanged.
- The two tests that require no overlap (`tests/test_brain_limits.py`) now make each answer take 0.1 s, so that a second request would be seen.
- Two tests of a voice question given up, in `tests/test_brain_service.py`, had 0.5 s for two requests. They now move the event loop's clock after both have arrived.
- The test of a lost caller there waited 0.5 s for the service to stop a request. It now waits until the request is cancelled.
- The test that waiting is not counted gave a whole run 0.6 s. That part now uses the normal 300 s and moves the clock.
- The trace and log test in `tests/test_brain_records.py` slept 6 s and did not see whether the reminder was sent. It now waits until it is.
- Left as they are, with real time to spare on a normal machine but not without a limit: reminders due 2 and 3 s ahead (`tests/test_reminders.py`), the time limits tried 2 s before their end (`tests/test_brain_limits.py`, `tests/test_brain_service.py`), and short waits of 0.2 s that check that nothing more is sent or let a message reach the service.
- The memory limit stays at 576M, set from an earlier reading of 268 MiB. Twice today's 232 MiB would give 512M.

The round before:

- Phases 1 and 2: rows 1.3, 2.1, 2.2 and 2.6 were built on an earlier visit, so no test was seen failing first. They were checked against their files and marked.
- Phase 3: a review note on row 3.9 was fixed, test first: `limits.py` gained `closing_after_cost` and `answering_closing_after`, with a test of their figures.
- Phase 3: an earlier attempt at this phase changed `limits.py` (the cache marker of row 3.10) before it wrote its test files, which cannot be reordered now. `test_every_request_carries_a_short_cache_marker` covers that marker and passed without the line, as the library adds it.
- Phases 3 and 4: criterion comments that stood above decorators were moved to directly above `def test_`.
- Phase 5: the marks were written in two edits of the plan, not one.
- Phase 6: the tests of five more files were run than the rows name, because row 6.1 puts every user of the fake under its new rule.
- After the phases: the id BLIM-AC9 was removed from `test_the_cost_kept_for_the_closing_requests_is_that_of_the_decision_record` in `tests/test_brain_limits.py`, which shows single steps of the sum and not what the criterion states. Other tests still carry BLIM-AC9.

Earlier visits, still true of the code:

- A cancel that arrives while its reminder is being sent waits for the sending to end and then answers that there is no such reminder. `ReminderStore` gained `send_if_due` for this.
- A tool call that the brain answers without running a tool is recorded as a failed call with the output `not run` and its arguments, redacted like those of any call: a fourth research task, a tool that does not exist and a file tool that no agent may have. A task with no room was recorded already, since it starts and fails.
- `Reply` has no `tool_calls` field, and the task fixes its fields, so no field was added. The refused calls are shown in the run's record (`tests/test_brain_limits.py`) and in the trace (`tests/test_brain_records.py`).
- A voice question given up while it waits for one of the three places stops waiting, and the next voice question is not turned away (BRAIN-B23).
- Beyond the fields of row 1.6, the Usage docstring and the size comment in `journal.py` were updated (25,000 to 20,000 questions, an estimate, since each line is now longer).
- `ask_from_terminal` is not in `client.__all__`, which lists only the five names of row 2.4. One unwrapped line in `brain/client.py` was formatted.
- The answering model's closing cost also counts the reports already finished for that reply, not only 8,000 for each missing one; else the bound could be passed.
- `cache_control` comes from the library's caching middleware on agent requests and is set by the summary call itself. `LimitMiddleware` adds it only where a request has none.
- The check of a current text message that is too long is `limits.check_current_message`, called by `assistant.py` before the graph. It cannot count the `task` tool that the graph makes, which `LimitMiddleware` counts before the first request. The voice check of 16,000 is in `LimitMiddleware`.
- `RunLimits` takes `voice` and `model`, not the source.
- The summary subclass calls two private helpers of the library.
- A test was added for a task that no closing request fits.
- `RunRecorder.failed_call` is replaced by `failed_calls`, `all_model_calls` and `all_tool_calls`, so cancelled requests and unanswered web calls reach the trace.
- A voice question without an owner that is still queued when its wait ends is answered at once, not after its run ends, as it has no calls.
- A stop closes a still-waiting caller's connection without a reply, so the run the brain journals is not recorded twice.
- A second instance remembers sent reminders before it finds the socket taken, as the design puts that before the socket opens.
- The memory limit, 576M, comes from a peak of 268 MiB on an arm64 Mac, not the Pi. The check on the Pi is in the plan's list for a person.
- In `claude-sonnet-5-6-prices.rsrch.md` (row 5.14), conclusion 5 was also reworded and `costs.py` added to its sources row; else both stayed false.
- F9 of that note and `docs/setup-guide.md` say that the spending alerts still count input and output tokens only.
- The LangSmith source of `deep-agents-and-claude-api-behaviour.rsrch.md` (row 5.13) names the installed package at the version `uv.lock` pins, in place of a URL of `main`.
- `docs/setup-guide.md` (row 5.10): the `think` example is two questions, the second building on the first.
- Tests of rows already marked were changed so that each acceptance criterion is carried by a test and the named one starts at `ask`, the command line or the scripts. `tests/fake_claude_brain.py` gained `service_on_socket` and `serving`.

## For a person, after the merge

Each needs a key or the Pi; the plan's hand-off section lists them: one real request that searched twice (its bill and its count before sending), a conversation past 30,000 tokens, one real closing request behind a paused reply with an open web call, and the memory of the `brain` service on the Pi.

## Specs read for step 7

Outside the plan's front matter, no behaviour read was found false. The fixes of Phases 6 and 7 change only files under `src/homespeaker/brain/` and their tests, whose commands and messages the brain's own specs state.

- `agent-evaluation.spec.md` (AEV-B18, AEV-AC21), `evaluation.spec.md` (EVAL-B32): a price was added and `Price` gained fields.
- `text-agent.spec.md`: `cli.py` gained commands and `tracing.py` a second sender.
- `tram-departures.spec.md`: `cli.py` gained commands; `trams next` is as before.
- `voice-gateway.spec.md` (GATE-B14 to GATE-B21): `docker-compose.yml` and `scripts/lib/services.sh` changed.
- `voice-turn.spec.md` (TURN-B20, TURN-B21): logging and tracing.
- `dev-checks.spec.md` (DEV-B3): a shell script changed.
