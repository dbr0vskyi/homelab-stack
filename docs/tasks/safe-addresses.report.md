# Code report: safe-addresses

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_brain_web_addresses.py::test_research_in_a_new_chat_is_open_and_keeps_its_words` |
| AC 2 | done | `tests/test_brain_web_addresses.py::test_after_a_report_the_addresses_of_user_messages_are_refused` |
| AC 3 | done | `tests/test_brain_web_addresses.py::test_a_host_that_the_person_wrote_stays_open` |
| AC 4 | done | `tests/test_brain_web_addresses.py::test_after_a_report_the_words_lose_their_addresses_and_say_to_search` |
| AC 5 | done | `tests/test_brain_web_addresses.py::test_a_task_started_after_web_text_refuses_from_its_first_research`, `tests/test_brain_web_addresses.py::test_a_task_started_without_web_text_is_open_until_its_first_report` |
| AC 6 | done | `tests/test_brain_web_addresses.py::test_every_request_of_a_voice_question_refuses_the_addresses_of_user_messages` |
| AC 7 | done | `tests/test_brain_web_addresses.py::test_an_official_address_is_open_in_a_new_chat_and_searched_for_after_a_report` |
| AC 8 | done | The criterion is about what a decision record says, which no user or caller runs, so no test of it can start at a public entry point. |
| AC 9 | done | `tests/test_brain_client.py::test_the_client_gives_up_on_a_service_that_hangs` |
| AC 10 | done | `tests/test_brain_client.py::test_a_reply_within_the_margin_is_returned_as_it_is` |
| AC 11 | done | `tests/test_brain_client.py::test_without_a_wait_the_client_waits_for_hours` |
| AC 12 | done | `tests/test_brain_service.py::test_a_caller_that_goes_before_pending_stops_the_run_and_the_brain_journals_it` |
| AC 13 | done | `tests/test_brain_service.py::test_a_question_the_bot_gave_up_on_has_one_entry_in_the_end` |

AC 7 is met only as far as the repository can see: its test shows what the researcher may open and is told. Whether the real models answer the two questions from official pages is the operator's check. The run has not made it; the operator makes it.

## Verification

What the phases' own test runs showed. They ran single files at different points of the build.

- `uv run pytest tests/test_brain_web_addresses.py`: passed, 98 tests after phase 3, 115 tests after the fixes for the review's findings (15 of the new cases failed before them), and 117 tests after the `_www.` fix.
- `uv run pytest tests/test_brain_client.py tests/test_brain_service.py`: passed, 68 tests after phase 4, three times in parallel.
- `uv run pytest`: not run by any phase. `tests/test_brain_agent.py` passed with the new tests after phase 2; `tests/test_brain_tasks.py` was run by no phase.
- `make check`: not run by any phase. `mypy`, `ruff check` and `ruff format --check` were clean after phase 4, after the fixes for the review's findings and after the `_www.` fix.

The final run of the four commands is made after this report is written and is the gate's evidence.

After the fix for the last review's finding 1 (below): `uv run pytest tests/test_brain_web_addresses.py` passed, 441 tests; its new cases failed before the change to the code. The paragraphs below are about earlier visits.

After the change for the shared rule of where a name begins and ends (below): `uv run pytest tests/test_brain_web_addresses.py` passed, 298 tests; its new cases failed before the change to the code. `uv run pytest tests/test_gateway_compose.py` passed, 23 tests. `mypy`, `ruff check` and `ruff format --check` were clean.

After the test added for the caller's journal entry (below): `uv run pytest tests/test_brain_client.py tests/test_brain_service.py` passed, 70 tests; the new cases passed in each of 10 runs of `tests/test_brain_service.py` started side by side; `mypy` and `ruff format --check` were clean, and `ruff check` was clean once the new import was sorted.

After the review's fixes, `uv run pytest` had one failure, also at the gate: `tests/test_trams_speed.py::test_a_query_on_a_cached_timetable_is_fast` (1 failed, 2067 passed), which limits a tram query to half a second. Checked afterwards:

- The timed command is a process of its own that loads no module or dependency this change edits.
- The test file passed when run alone.
- `uv run pytest tests/test_brain_client.py tests/test_brain_service.py tests/test_brain_web_addresses.py tests/test_trams_speed.py`, a run made only for this diagnosis: 184 passed. So the new tests leave nothing behind that slows the timed one, at least without the rest of the suite.

The load of the machine during the full run is therefore the likely cause; this is not proven. The speed test and the tram code were left as they are, so the failure can return on a busy machine. The preview reused the failed result while the code was unchanged. The `_www.` fix under Deviations changes the code, so the commands run afresh on it.

## Deviations

- Row 1.6, where a name begins and ends: one rule, used for a person's hosts, for where an address ends and for the hosts that a task names. Only letters and digits of any script and `.`, `-`, `@`, `/`, `\`, `=`, `%`, `&`, `?`, `#`, `+`, `~` belong to an address or a name. `_` does too where a letter or digit stands on its other side, and a run of two or more dots never does. So `name@example.org/a` gives no person's host (U5), and `**www.example.org**` gives one. A task names a host also where an address that stays in its words leads there.
- Row 1.6, a `www.` that is cut from a task is taken more widely than one that gives a person's host: also after a single `.` or `-`, or another sign of a name, unless a letter or digit stands before the run of `.`, `-`, `_`. So `-www.example.net` and `...www.example.net` are cut. `my-www.example.net` and `my.www.example.net` are one longer name, not an address that begins with `www.`, and stay.
- Row 1.6, a person's host has at least two labels, so `http://grafana/d/x` gives none. BADDR-B4 and BADDR-AC3 of `docs/specs/brain-web-addresses.spec.md`, which no row names, say so.
- `docs/specs/telegram-bot.spec.md` (TGB-B40, TGB-AC43) and `tests/test_gateway_compose.py`, which no row names: the stop grace period is compared with the bot's wait and the client's margin together, 75 seconds. No source under `src/homespeaker/telegram/` changed.
- Row 1.6, a comma or a semicolon glued between a host and more words, as in `www.example.org,please`, does not end the address unless another address follows. A person's message written so gives no host. A task written so, with that host the person's, is kept to the host, and `,please` is taken out with the address.
- Row 1.6, the address pattern: the "start of a host" after `http://` or `https://` is a letter, a digit or one of `_ [ % @ : -`.
- Row 2.2, "memory from before": covered by the case of a memory opened anew, as nothing new is stored.
- Row 2.11: a `task` call without a string `description` is passed on unchanged, and its page reading stays refused.
- Rows 3.1 and 3.2: the new tests reuse `Gate`, `service`, `asked`, `settled` and `of_task` of `tests/test_brain_tasks.py`, and the `claude` fixture sets `SPEAKER_DATA_DIR`.
- Rows 4.4 and 4.5: the cancelled caller and the connection closed with no byte are one parametrized test, which carries BASK-AC5, AC 12, BREC-AC26 and AC 13.
- Row 4.5, a test beyond the row: the other given-up cases show only that the brain adds no entry. The added one asks through `homespeaker telegram` and finds the caller's one entry, where the service never runs the question and where it notices the give-up later. It moves the bot's clock past its limit instead of shortening the margin.
- Row 4.7: `server.py` cancels the handler once, in its `finally`, with `CLIENT_GAVE_UP` or no message, as a second bare cancel would replace the message before `BrainService.handle` sees it.
- Rows 1.6 and the design, where an address ends: besides blank space, `<`, `>`, `"` and a backtick, it ends at `|`, `“`, `”`, `„`, `«`, `»`, `‹`, `›`, `–`, `—`, `…`, at a closing bracket that it did not open, before an address that follows a comma or a semicolon, before a further `http://` or `https://` that does not follow `/`, `=` or `@`, and before a further `www.` where a name may begin. Signs after an address that cannot end one, such as a full stop, a quote, `*` or an emoji, are not part of it. Each address is judged by its own host.
- `docs/adr/brain-harness-narrowed-and-page-reading-restricted.adr.md`, which no row names (review finding 1): its risk now lists a link preview as something this decision does not prevent.


## Fixes for the last review

- Finding 1: a scheme is taken off an address only where the address begins with it, so a `://` in a path or a query no longer gives the inner host. A new test compares the host that the code reads with the one `urllib.parse.urlsplit` reads, for every way an address begins with every kind of content after the host. It calls the private `_host`, as the review asked for that comparison. The review's two addresses of the person's are new cases for the person's message and for a task, and its task address is a new case for a task.
- Finding 2: no change of code. BREC-B33 and BREC-AC26 of `docs/specs/brain-records.spec.md` now say that there are two journal entries where the brain tells the client `pending` only as, or after, the client has given up.
- Finding 3: the line under `Current state` of the decision record now says that it was so before this decision.

## Review findings not fixed

None.

## Specs outside the plan

Searched for what the changed source files give to someone outside, and read the behaviours found. None is made false.

- `docs/specs/brain-limits.spec.md`: BLIM-B6, BLIM-B9, BLIM-B35
- `docs/specs/telegram-bot.spec.md`: TGB-B24, TGB-B40 (corrected, see Deviations)
- `docs/specs/voice-hand-over.spec.md`: HAND-B8, HAND-B15, HAND-B17
- `docs/specs/brain-service.spec.md`: the health check of the service
- `docs/specs/question-cases.spec.md`: the cases of questions given up or pending

## For the pull request to tell the owner

- AC 7 is not checked by the run; the operator makes that check.
- The replaced harness record carries no mark of it, and its "Not limited" line is no longer true; an accepted record is not edited.
- `origin/main` has since merged the change that turns link previews off in the bot (pull request #50). This branch does not hold it, so the new record does not rest on it.
