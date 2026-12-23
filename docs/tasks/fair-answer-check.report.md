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

The visit after the gate's finding on two tests changed `tests/test_brain_reply.py` only, and `uv run pytest tests/test_brain_reply.py` showed 19 passed. The test of a long argument (BREC-AC28) now asserts the first characters that are kept, not only their number. A new test carries BREC-AC11 for a reply: the address of a page read, the code of a refused search and no words of a page. It passed at once, because no source changed for it. After that change `uv run ruff check src tests`, `uv run ruff format --check src tests` and `uv run mypy` found nothing. The preview command failed again with `the engine is not installed`, so neither `uv run pytest` nor `make check` ran in this visit, and the gate's run of them is the only evidence.

The visit after the second review showed:

- `uv run pytest tests/test_brain_reply.py`: 18 passed
- The new test of a call that the time limit cuts off failed before the fix for a research task, on the output `CancelledError`. It passed already for a function tool: such a tool runs in a thread, which reports only when it ends, so the call was still open. After the fix both cases passed 10 times in a row
- The new test of BRAIN-AC27 passed at once: no source changed for it
- `uv run ruff check src tests`, `uv run ruff format --check src tests` and `uv run mypy` found nothing after the last change

The phases' own test runs showed:

- Phase 1, `tests/test_brain_reply.py` and `tests/test_brain_client.py`: 26 passed. The test of row 1.9 was seen failing on the output `_NoRoomForTaskError` before row 1.10
- Phase 2, `tests/test_unanswered_notes.py`: 43 passed
- Phase 3, `tests/test_unanswered_telegram.py`, `tests/test_unanswered_hand_over.py` and `tests/test_brain_noting.py`: 49 passed
- Phase 4, `tests/test_unanswered_eval.py`: 11 passed

Rows 1.1 to 1.4, 1.8, 3.4 to 3.7 and 4.1 to 4.3 were marked again after a check of their files, where their changes already were; their tests were not seen failing at that check.

The AC 6 test in `tests/test_unanswered_eval.py` is support only: it runs `case-eval` on the repository's case file with a fake model. It shows that every case is checked, not how the real model judges them. For AC 6 the operator runs `uv run homespeaker case-eval` 3 times; the criterion holds when `Wrongly found` is `none` and `Misses` names no refusal.

## Reviews

The first review's finding 1 is what rows 1.9 and 1.10 change, and its finding 4 is done: `Question.earlier` and `Reply.earlier` are left out of the printed form. Of the second review (`docs/tasks/fair-answer-check.review.md`):

- Finding 1: a tool call that the run's end cuts off stays open in `brain/recorder.py`, so the reply and the trace say `no result`
- Finding 2: `evals/case-checks.yaml` still names the tool `research` where the program sends `task`. The operator changes it after this run, because another branch changes that file now
- Finding 3: `tests/test_brain_reply.py` has a test that carries BRAIN-AC27
- Finding 4: the wider margin of the tram test stays (see Deviations)
- Finding 5: the reading of an argument that is not text, and its test, are taken out

## Deviations

- Row 1.3: the line-limit test fills the line with a researcher's 3,000 searches with long results, not with refused tool calls. Thousands of refused calls were expected, though not tried, to pass the run's own limits.
- Rows 1.2 and 1.7 name an argument value that is not text. Its own reading in `brain/reply_parts.py` and its test are taken out, as the reason of the last visit says: the recorder gives every argument as text, and no spec asks for more.
- A function tool whose thread ends after its run was cut off, but before the reply is made, would still give its late result in place of `no result`. This needs the tool to end within that short time; no test covers it and it is unchanged.
- Row 2.2: the words of CHK-AC6 are asserted in the existing test of CASE-AC8.
- Row 2.1: a message that is not text saying `none` stays proven by the existing test of CASE-AC5.
- Row 3.3: the case with no brain is asserted in the existing `test_without_a_brain_the_agents_own_answer_is_checked`.
- Row 3.5 is a guard: its test passed before the code change.
- Row 4.2: after phase 4, `ruff format --check` failed on one statement of `tests/test_unanswered_eval.py`. It was put on one line; the test is otherwise unchanged.
- No row names `tests/test_trams_live.py`; it changed to fix a failure of the gate's `make check`. This task changes no tram code. `test_a_failure_beside_an_unanswered_request_brings_no_pause` (TRAM-AC51) measured real time between two threads with 0.02 s of room below and 0.15 s above, so a busy machine could fail it. The test now sets the 0.4 s interval to 1 s, so that the right time (1 s) and a wrong pause (0.3 s) are far apart. TRAM-AC47 and TRAM-AC50 still check the 0.4 s itself. After the change it passed 10 times in a row under load, and it failed when `trams/web.py` was briefly changed to pause after every failure.
- The "refused at once" and "refused after 0.2 s" cases of `test_a_failed_request_is_followed_soon`, in the same file, have about 0.1 s of room and could fail in the same way. They did not fail and are unchanged.

`brain/client.py`, `brain/assistant.py` and `brain/limits.py` are unchanged.

## Specs outside the plan

The spec folder was searched for what the changed files give to someone outside: the reply, its tool calls, the check, `case-eval`, `ask_smart_agent`, the log line and the result of a refused research task, which also shows in the run's trace. The lines found in `agent-evaluation.spec.md`, `evaluation.spec.md`, `brain-limits.spec.md`, `brain-tasks.spec.md`, `text-agent.spec.md`, `voice-hand-over.spec.md`, `voice-turn.spec.md`, `conversation-memory.spec.md`, `follow-up-turn.spec.md`, `agent-traces.spec.md` and `trace-store.spec.md` were read. No behaviour of them is made false.
