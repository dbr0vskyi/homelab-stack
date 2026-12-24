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
| AC 11 | open | No test can show it in this run, because the new `chat` score comes only from a real-model run that is made by hand after the run, with `uv run homespeaker eval chat` and then `uv run homespeaker eval-accept chat`. |
| AC 12 | done | `tests/test_brain_feature_requests.py::test_an_unfinished_run_says_that_a_request_was_noted` |

## Verification

The plan's commands are `make check` and `uv run pytest`. The gate runs them; this report does not wait for them.

The phases' own test runs showed:

- Phase 1: `tests/test_brain_suites.py` and `tests/test_brain_manners.py`, 20 passed. In the visit that first built the phase, the 9 new manners tests failed before the prompt edits.
- Phase 2: `tests/test_brain_feature_requests.py` and `tests/test_brain_agent.py`, 47 passed. In the visit that first built the phase, they failed first for the missing tool and instructions.
- Phase 3: `tests/test_logs.py`, `tests/test_brain_feature_requests.py` and `tests/test_brain_evaluation.py`, 73 passed. The last visit of the phase found its tests and code already in place, so it did not see the tests fail.

An earlier preview of the plan's commands failed in both with one test, `tests/test_brain_limits.py::test_every_request_carries_a_short_cache_marker`. After the fix under Deviations, `tests/test_brain_limits.py` alone showed 75 passed.

## Specs outside the plan's list

Searched `docs/specs/` for what the changed files give to someone outside (log lines at `DEBUG`, the reply of an unfinished run, the note of an unfinished message, reminders and tasks named in a reply) and read the matching lines of `brain-client.spec.md` (BASK-B18), `brain-limits.spec.md` (BLIM-B10), `voice-turn.spec.md` (TURN-B20), `conversation-memory.spec.md`, `follow-up-turn.spec.md`, `weather-forecast.spec.md` and `text-agent.spec.md`. Also searched the lines about tools, feature requests and unfinished runs in `brain-limits.spec.md`, `evaluation-report.spec.md`, `owner-alerts.spec.md`, `question-journal.spec.md`, `telegram-bot.spec.md` and `dev-checks.spec.md`. No behaviour was found that the change makes false.

## Deviations

- `tests/test_brain_limits.py`, which no row names: the fake model of `test_every_request_carries_a_short_cache_marker` recognised the long messages by the word `long` anywhere in what it was sent, the instructions included. The plan's wording of `brain/instructions.md` holds "long work", so the first message got no research task. The script now looks for `long-`, which the long messages begin with. The test's assertions are unchanged.
- `src/homespeaker/brain/service.py` (row 3.13): the body of `run` moved into a new `_serve`, which `run` calls inside `contents_hidden(*QUOTING_LIBRARIES)`, so that the body is not re-indented.
- Rows 2.6 and 2.7 read narrower than the code: `feature_request_tool` also takes `changes` and `writes`, and `Assistant.run` passes them, as rows 3.10 and 3.11 say.
- The research-task test of `tests/test_brain_feature_requests.py` carries `BADDR-B1` alone, as row 2.3 says, and no criterion of the task.
- Section 0 of the plan still says that rows 2.6 to 2.8 are unmarked. They are marked now; this step changes only marks and status in the plan, so the sentence stays.
- AC 11 is not proven, as ruled: it is proven by hand after the run. The commands are `uv run homespeaker eval chat` and `uv run homespeaker eval-accept chat`; then every case of the new `evals/scores/chat.json` has `passed` equal to `runs`. Row 1.6 only guards the committed score and carries no criterion mark. This run wrote no new score.
- Until the new score is committed, `uv run homespeaker eval-check` fails for the `chat` suite (SCORE-B11). That check lets a single failed run of a case that is not must-pass through, so the owner reads the score. The pull request should say so.
- No row is left unmarked.
