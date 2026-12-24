# Code report: chat-manners

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_brain_manners.py::test_a_matter_of_the_persons_is_asked_back_once` |
| AC 2 | done | `tests/test_brain_manners.py::test_a_direct_request_is_not_asked_back` |
| AC 3 | done | `tests/test_brain_feature_requests.py::test_a_chat_is_told_when_to_offer_and_note_a_feature_request` |
| AC 4 | done | `tests/test_brain_feature_requests.py::test_a_chat_message_is_offered_the_tool_with_the_closed_list_of_abilities` |
| AC 5 | done | `tests/test_brain_feature_requests.py::test_a_call_keeps_one_feature_request` |
| AC 6 | done | `tests/test_brain_feature_requests.py::test_the_model_is_told_that_a_request_is_noted_and_that_it_was_wished_for_before` |
| AC 7 | done | `tests/test_brain_feature_requests.py::test_at_debug_the_libraries_write_their_lines_without_the_words_of_a_request` |
| AC 8 | done | `tests/test_brain_evaluation.py::test_a_noted_request_of_a_run_stays_with_the_run` |
| AC 9 | done | `tests/test_brain_manners.py::test_numbers_come_with_their_meaning_and_the_tone_is_set` |
| AC 10 | done | `tests/test_brain_manners.py::test_the_researcher_reports_only_what_this_task_found` |
| AC 11 | open | No test can show it in this run, because the new `chat` score comes only from a real-model run with an API key, which the task leaves to the owner to make by hand afterwards. |
| AC 12 | done | `tests/test_brain_feature_requests.py::test_an_unfinished_run_says_that_a_request_was_noted` |

## Verification

The plan's commands are `make check` and `uv run pytest`. The gate runs them; this report does not wait for them.

The phases' own test runs showed:

- Phase 1: `tests/test_brain_manners.py` and `tests/test_brain_suites.py`, 20 passed. The 9 new manners tests failed before the prompt edits.
- Phase 2: `tests/test_brain_feature_requests.py` and `tests/test_brain_agent.py` failed first for the missing tool and instructions, then 36 passed. `tests/test_prompts.py` and `tests/test_brain_manners.py`, 56 passed. `ruff check`, `ruff format --check` and `mypy` on the changed brain files and tests were clean.
- Phase 3: `tests/test_logs.py`, `tests/test_brain_feature_requests.py` and `tests/test_brain_evaluation.py`, 73 passed. `ruff check`, `ruff format --check` and `mypy` were clean.

The first preview of the plan's commands, after the phases, failed in both with one test of 3232 (1 deselected): `tests/test_brain_limits.py::test_every_request_carries_a_short_cache_marker`. After the fix under Deviations, `tests/test_brain_limits.py` alone showed 75 passed.

## Specs outside the plan's list

Searched `docs/specs/` for what the changed files give to someone outside (log lines at `DEBUG`, the reply of an unfinished run, the note of an unfinished message, reminders and tasks named in a reply) and read the matching lines of `brain-client.spec.md` (BASK-B18), `brain-limits.spec.md` (BLIM-B10), `voice-turn.spec.md` (TURN-B20), `conversation-memory.spec.md`, `follow-up-turn.spec.md`, `weather-forecast.spec.md` and `text-agent.spec.md`. Also searched, after the preview's leads, the lines about tools, feature requests and unfinished runs in `brain-limits.spec.md`, `evaluation-report.spec.md`, `owner-alerts.spec.md`, `question-journal.spec.md`, `telegram-bot.spec.md` and `dev-checks.spec.md`. No behaviour was found that the change makes false.

## Deviations

- `tests/test_brain_limits.py`, which no row names: the fake model of `test_every_request_carries_a_short_cache_marker` recognised the long messages by the word `long` anywhere in what it was sent, the instructions included. The plan's wording of `brain/instructions.md` holds "long work", so the first message got no research task. The script now looks for `long-`, which the long messages begin with. The test's assertions are unchanged.
- `src/homespeaker/brain/service.py` (row 3.13): the body of `run` moved into a new `_serve`, which `run` calls inside `contents_hidden(*QUOTING_LIBRARIES)`, so that the body is not re-indented.
- Rows 2.3 and 3.4 say their tests carry the criterion ids. Two do not, because neither asserts what the criterion states: the research-task test of `tests/test_brain_feature_requests.py` carries only `BADDR-B1`, and the test of a call that kept nothing carries the behaviour `BFRQ-B15`. Other tests carry `BFRQ-AC6` and `BFRQ-AC10`.
- AC 11 is not proven. Row 1.6 is built as the plan says, but it only guards the committed `chat` score: the score lists the suite's cases and holds no failed run of a must-pass case. This run wrote no new score.
- The merge check fails for the `chat` suite until the owner runs it with the real model and commits the new score (SCORE-B11). The pull request should say so.
- No row is left unmarked.
