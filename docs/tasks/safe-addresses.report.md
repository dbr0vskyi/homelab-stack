# Code report: safe-addresses

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_brain_web_addresses.py::test_research_in_a_new_chat_is_open_and_keeps_its_words` |
| AC 2 | done | `tests/test_brain_web_addresses.py::test_after_a_report_the_addresses_of_user_messages_are_refused` |
| AC 3 | done | `tests/test_brain_web_addresses.py::test_a_host_that_the_person_wrote_stays_open` |
| AC 4 | done | `tests/test_brain_web_addresses.py::test_after_a_report_the_words_lose_their_addresses_and_say_to_search` |
| AC 5 | done | `tests/test_brain_web_addresses.py::test_a_task_started_without_web_text_is_open_until_its_first_report` `tests/test_brain_web_addresses.py::test_a_task_started_after_web_text_refuses_from_its_first_research` |
| AC 6 | done | `tests/test_brain_web_addresses.py::test_every_request_of_a_voice_question_refuses_the_addresses_of_user_messages` |
| AC 7 | done | `tests/test_brain_web_addresses.py::test_an_official_address_is_open_in_a_new_chat_and_searched_for_after_a_report` |
| AC 8 | done | The criterion is about what a decision record says, which no user or caller runs, so no test of it can start at a public entry point. |
| AC 9 | done | `tests/test_brain_client.py::test_the_client_gives_up_on_a_service_that_hangs` |
| AC 10 | done | `tests/test_brain_client.py::test_a_reply_within_the_margin_is_returned_as_it_is` |
| AC 11 | done | `tests/test_brain_client.py::test_without_a_wait_the_client_waits_for_hours` |
| AC 12 | done | `tests/test_brain_service.py::test_a_caller_that_goes_before_pending_stops_the_run_and_the_brain_journals_it` |
| AC 13 | done | `tests/test_brain_service.py::test_a_question_the_client_gave_up_on_is_left_to_the_caller` |

AC 7 is met only as far as the repository can see: its test shows what the researcher may open and is told. Whether the real models answer the two questions from official pages is the operator's check. The run has not made it; the operator makes it.

## Verification

What the phases' own test runs showed. They ran single files at different points of the build.

- `uv run pytest tests/test_brain_web_addresses.py`: passed, 98 tests after phase 3.
- `uv run pytest tests/test_brain_client.py tests/test_brain_service.py`: passed, 68 tests after phase 4, three times in parallel.
- `uv run pytest`: not run by any phase. `tests/test_brain_agent.py` passed with the new tests after phase 2; `tests/test_brain_tasks.py` was run by no phase.
- `make check`: not run by any phase. `mypy`, `ruff check` and `ruff format --check` were clean after phase 4.

The final run of the four commands is made after this report is written and is the gate's evidence.

## Deviations

- Row 1.6, `persons_hosts`: an address without a scheme (`www.` or `name.ending/path`) gives a host only at the start of the text or after blank space, an opening bracket or quote, or `,`, `;`, `:`. So `name@example.org/a` and names with other signs give none (U5).
- Row 1.6, the address pattern: the "start of a host" after `http://` or `https://` is a letter, a digit or one of `_ [ % @ : -`.
- Row 2.2, "memory from before": covered by the case of a memory opened anew, as nothing new is stored.
- Row 2.11: a `task` call without a string `description` is passed on unchanged, and its page reading stays refused.
- Rows 3.1 and 3.2: the new tests reuse `Gate`, `service`, `asked`, `settled` and `of_task` of `tests/test_brain_tasks.py`, and the `claude` fixture sets `SPEAKER_DATA_DIR`.
- Rows 4.4 and 4.5: the cancelled caller and the connection closed with no byte are one parametrized test, which carries BASK-AC5, AC 12, BREC-AC26 and AC 13.
- Row 4.7: `server.py` cancels the handler once, in its `finally`, with `CLIENT_GAVE_UP` or no message, as a second bare cancel would replace the message before `BrainService.handle` sees it.

## Specs outside the plan

Searched for what the changed source files give to someone outside, and read the behaviours found. None is made false.

- `docs/specs/brain-limits.spec.md`: BLIM-B6, BLIM-B9, BLIM-B35
- `docs/specs/telegram-bot.spec.md`: TGB-B24, TGB-B40
- `docs/specs/voice-hand-over.spec.md`: HAND-B8, HAND-B15, HAND-B17
- `docs/specs/brain-service.spec.md`: the health check of the service
- `docs/specs/question-cases.spec.md`: the cases of questions given up or pending

## For the pull request to tell the owner

- AC 7 is not checked by the run; the operator makes that check.
- The replaced harness record carries no mark of it, and its "Not limited" line is no longer true; an accepted record is not edited.
