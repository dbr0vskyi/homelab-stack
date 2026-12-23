# Code report: joined-traces

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_gateway_hand_over.py::test_the_run_of_a_handed_over_question_joins_the_turns_trace` |
| AC 2 | done | `tests/test_gateway_hand_over.py::test_the_run_of_a_handed_over_question_joins_the_turns_trace` |
| AC 3 | done | `tests/test_brain_records.py::test_a_background_task_and_a_telegram_message_are_in_no_session` |
| AC 4 | done | `tests/test_gateway_sessions.py::test_a_follow_up_not_meant_after_a_hand_over_leaves_nothing_in_phoenix` |
| AC 5 | done | `tests/test_gateway_sessions.py::test_the_turns_of_one_conversation_are_one_session` |
| AC 6 | done | `tests/test_gateway_sessions.py::test_two_gateways_that_begin_at_once_give_different_session_names` |
| AC 7 | done | `tests/test_gateway_hand_over.py::test_the_trace_holds_the_work_of_the_text_agent_only` |
| AC 8 | done | `tests/test_gateway_hand_over.py::test_a_handed_over_turn_is_traced_once_and_waits_for_no_trace` |
| AC 9 | done | `tests/test_brain_records.py::test_an_unusable_trace_context_or_session_name_is_left_out` |
| AC 10 | done | `tests/test_brain_client.py::test_a_request_of_an_older_program_is_answered` |
| AC 11 | done | No test can show it, because the criterion is that `make check`, which runs the whole test suite itself, passes. |

## Verification

The phases' own runs, as the phases reported them:

- `uv run pytest tests/test_tracing.py tests/test_brain_client.py tests/test_brain_records.py`: 116 passed when phase 1 built rows 1.1 to 1.16. After rows 1.17 to 1.19 were added, phase 1 ran `tests/test_brain_records.py`, `tests/test_voice_check.py` and `tests/test_agent_evaluation.py`: 95 passed, with ruff check and ruff format --check clean on them
- `uv run pytest tests/test_gateway_hand_over.py tests/test_gateway_tracing.py tests/test_gateway_sessions.py`: 68 passed in phase 2
- `make check`: not run by the phases
- `uv run pytest tests/test_agent_evaluation.py tests/test_brain_limits.py tests/test_brain_service.py tests/test_gateway_turn.py tests/test_journal.py tests/test_readme.py tests/test_stages.py tests/test_voice_check.py tests/test_unanswered_hand_over.py`: not run as a whole by the phases

An earlier visit of the join ran the tests that depend on an order 10 times in a row: the 3 tests then in `tests/test_gateway_sessions.py` and the 8 cases of the joined run, all passed. No source file and no gateway test file has changed since.

This visit's preview of the gate's check (`tempergraph self-check`) did not run: it exited 127 with `tempergraph: the engine is not installed`. So this visit ran none of the plan's four verification commands, and nothing above shows a run of `make check` or of the whole fourth command.

## Specs read outside the plan

The changed source files give others two new optional values of a request to the brain, and two new things in a trace (the run's place below a hand-over and `session.id`). The spec folder was searched for these, and the lines found in `agent-evaluation`, `brain`, `brain-limits`, `brain-service`, `brain-tasks`, `outbox`, `overview`, `question-cases`, `settings`, `speaker-setup`, `telegram-bot`, `trace-store` and `voice-gateway` were read. No behaviour found there is made false. Rows 1.17 to 1.19 changed test files only.

## Deviations

- Row 1.9: the test also asserts that the starting message's own run joins the named trace and session, so that it shows the values were given and not passed on to the task.
- Plan status: the phase that built rows 1.17 to 1.19 left it `completed`, not `in-progress`, because every row of the plan was then marked.

## For the pull request

The plan asks to name one rare path there (U7). In a follow-up turn whose brain connection breaks, or is cut by a stop, the brain may already have sent the run's trace when the gateway judges the turn from the second answer. It matters only if that answer is the word of silence.

## After the run

- `make check` passed on this branch merged with `main`: 2045 tests passed.
- Three questions about Phoenix (G8, U1, U2) stopped the run, because its judge could not open Phoenix's source. The agent that operated the run read that source at the tag `arize-phoenix-v23.2.0`, found that it confirms the findings, and let the run go on. This was an agent's decision, not the owner's.
- That reading also covers what the review calls unread: an entry whose parent is not in the trace is drawn as a top entry (`js/app/src/components/trace/utils.ts`), and `session.id` is taken from any entry (`src/phoenix/db/insertion/span.py`).
- The review's finding 4 is fixed: the test of the plain message now compares with the cancelled run too.
- The review's finding 2 stays open: Phoenix's list of sessions takes a session's first input and last output from top entries only, so an answered hand-over shows no answer there. The answer is inside the trace, on the run's own entry.
- Phoenix 23.2.0 was then run with this repository's `config/phoenix/start.py`, and made-up turns and runs were sent to it. In either order of the two parts, the run lay below the entry of `ask_smart_agent` in one trace. A cancelled run showed as an error, a run whose turn part never came stood in the conversation's session, and each cost was counted once. The list of sessions showed the empty last output that finding 2 describes.
