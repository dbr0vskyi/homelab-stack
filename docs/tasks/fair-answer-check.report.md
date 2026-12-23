# Code report: fair-answer-check

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_brain_reply.py::test_the_reply_of_a_researched_message_holds_every_call_of_its_run` |
| AC 2 | done | `tests/test_unanswered_telegram.py::test_the_check_holds_what_the_brains_reply_holds_of_its_basis` |
| AC 3 | done | `tests/test_unanswered_telegram.py::test_the_check_holds_what_the_brains_reply_holds_of_its_basis` |
| AC 4 | done | `tests/test_unanswered_notes.py::test_the_model_is_told_what_counts_as_answered` |
| AC 5 | done | `tests/test_unanswered_eval.py::test_the_repository_holds_check_cases_of_the_smart_agent_s_answers` |
| AC 6 | open | No test can prove it, because it is the operator's measurement with the real model, 3 times, which has not been run (triage A7). |
| AC 7 | done | `tests/test_unanswered_telegram.py::test_the_basis_of_a_reply_goes_to_its_check_and_to_nobody_else` |

## Verification

- `uv run pytest`
- `make check`

The gate's run of these commands is the evidence.

An earlier gate run of `make check` had 1 failure and 1969 passes. The failing test was the timing test of TRAM-AC51 in `tests/test_trams_live.py` (see Deviations). After its change it passed 10 times in a row while other test runs and a type check ran at the same time, and it failed when `trams/web.py` was briefly changed to pause after every failure.

The phases' own test runs showed:

- Phase 1, `tests/test_brain_reply.py` and `tests/test_brain_client.py`: 25 passed; `uv run mypy` and ruff on `src/homespeaker/brain` clean
- Phase 2, `tests/test_unanswered_notes.py`: 43 passed
- Phase 3, `tests/test_unanswered_telegram.py`, `tests/test_unanswered_hand_over.py` and `tests/test_brain_noting.py`: 49 passed; ruff, the format check and mypy clean
- Phase 4, `tests/test_unanswered_eval.py`: 11 passed

After the review of the tests, `tests/test_brain_reply.py` also asserts the reply's model calls and that a short argument, result and memory text are whole, and the CASE-AC27 case of `tests/test_brain_noting.py` holds its check until the message is in the outbox. `tests/test_brain_reply.py`, `tests/test_brain_noting.py` and `tests/test_unanswered_eval.py`: 47 passed; the held-check test also passed 10 runs started together.

The AC 6 test in `tests/test_unanswered_eval.py` is support only: it runs `case-eval` on the repository's case file with a fake model. It shows that every case is checked, not how the real model judges them. For AC 6 the operator runs `uv run homespeaker case-eval` 3 times; the criterion holds when `Wrongly found` is `none` and `Misses` names no refusal.

## Deviations

- Row 1.3: the line-limit test fills the line with a researcher's 3,000 searches with long results, not with refused tool calls. Thousands of refused calls were expected, though not tried, to pass the run's own limits.
- Row 1.2: the case of an argument value that is not text calls `reply_parts.sent_calls` directly, on a call built by hand. The recorder always gives arguments as text, so no run produces such a value.
- Row 2.2: the words of CHK-AC6 are asserted in the existing test of CASE-AC8.
- Row 2.1: a message that is not text saying `none` stays proven by the existing test of CASE-AC5.
- Row 3.3: the case with no brain is asserted in the existing `test_without_a_brain_the_agents_own_answer_is_checked`.
- Row 3.5 is a guard: its test passed before the code change.
- Row 4.2: after phase 4, `ruff format --check` failed on one statement of `tests/test_unanswered_eval.py`. The join put it on one line; the test is otherwise unchanged.

- No row names `tests/test_trams_live.py`; it changed to fix the gate's failure. This task changes no tram code. `test_a_failure_beside_an_unanswered_request_brings_no_pause` measured real time between two threads with 0.02 s of room below and 0.15 s above, so a busy machine could fail it. The test now sets the 0.4 s interval to 1 s, so that the right time (1 s) and a wrong pause (0.3 s) are far apart. TRAM-AC47 and TRAM-AC50 still check the 0.4 s itself.
- The "refused at once" and "refused after 0.2 s" cases of `test_a_failed_request_is_followed_soon`, in the same file, have about 0.1 s of room and could fail in the same way. They did not fail and are unchanged.

`brain/client.py`, `brain/assistant.py` and `brain/limits.py` are unchanged.

## Specs outside the plan

The spec folder was searched for what the changed files give to someone outside: the reply, its tool calls, the check, `case-eval`, `ask_smart_agent` and the log line. The lines found in `agent-evaluation.spec.md`, `evaluation.spec.md`, `brain-limits.spec.md`, `brain-tasks.spec.md`, `text-agent.spec.md`, `voice-hand-over.spec.md`, `voice-turn.spec.md`, `conversation-memory.spec.md` and `follow-up-turn.spec.md` were read. No behaviour of them is made false.
