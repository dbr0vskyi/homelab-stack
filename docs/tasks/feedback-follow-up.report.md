# Code report: feedback-follow-up

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_conversation_reading_evaluation.py::test_a_cut_off_last_answer_with_nothing_after_it_expects_no_bad_verdict` |
| AC 2 | done | `tests/test_conversation_reading.py::test_the_instructions_say_when_a_cut_off_answer_is_bad` |
| AC 3 | done | `tests/test_gateway_reading.py::test_words_of_ending_with_thanks_join_as_a_remark_and_others_join_nothing` |
| AC 4 | done | `tests/test_conversation_reading.py::test_a_remark_after_an_exchange_is_read_with_it_and_a_lone_one_is_not` |
| AC 5 | done | `tests/test_conversation_reading_evaluation.py::test_reading_eval_reads_each_case_as_the_home_does_and_leaves_nothing` |
| AC 6 | done | `tests/test_answer_judging.py::test_an_entry_whose_words_are_gone_is_finished_from_what_is_read_under_the_lock` |
| AC 7 | done | `tests/test_answer_judging.py::test_rejudge_gives_the_judge_what_the_trace_holds` |
| AC 8 | done | `tests/test_feedback_recording.py::test_a_rejudged_result_lands_on_its_trace_and_says_fewer_earlier_exchanges` |

## Verification

Each phase ran only the test files its rows name, as plain commands:

- Phase 1: `tests/test_conversation_reading.py`, `tests/test_conversation_reading_evaluation.py`: passed, 56 tests
- Phase 2: `tests/test_conversation_reading.py`, `tests/test_gateway_reading.py`: passed, 73 tests
- Phase 3: `tests/test_conversation_reading_evaluation.py`, `tests/test_judge_check.py`: passed, 83 tests
- Phase 4: `tests/test_answer_judging.py`: passed, 65 tests (the two new AJUD-AC22 tests failed before the code change, for the right reason)
- Phase 5: `tests/test_answer_judging.py`: passed, 66 tests
- Phase 6: `tests/test_tracing.py`, `tests/test_gateway_tracing.py`, `tests/test_brain_records.py`, `tests/test_answer_judging.py`, `tests/test_feedback_recording.py`: passed, 227 tests
- At the join: `uv run ruff check src tests` passed and `uv run ruff format --check src tests` reported 266 files already formatted.
- The plan's three verification commands (the two `uv run pytest` lists and `make check`) are run once through the preview after this report is written. Their result is the gate's evidence.

## Deviations

- Plan rows: all 28 rows were built and marked by the phases. The join set the plan's status to `completed`.
- Phase 2: the test with `Okay.` alone expects an answered exchange and no remark. `Okay.` alone is not words of ending (FUP-B7), so it is asked as a normal question. Following the plan's join rule, a remark joins only after a turn that added an exchange. A follow-up turn's `heard` could in principle run before the previous turn's join, so the gateway tests wait for `noted()` before the follow-up.
- Phase 3: `MODEL` in `tests/test_conversation_reading_evaluation.py` is now the priced `claude-haiku-5-5`, with `UNPRICED` for the not-known test. The plan said to change the model only in the priced tests; the effect is the same with fewer edits. Each test reply states 100,000 input tokens so the price has no long-prompt tier.
- Phase 5: in `src/homespeaker/judging/traces.py` the `tool_calls` None branch can no longer be reached, so it was folded into a plain list (inside row 5.2).
- Phase 6: in `tests/test_gateway_tracing.py` the `send_and_tell` wrapper accepts `earlier_exchanges`, because it would break once `turn.py` passes it. In `tests/test_answer_judging.py` there is a new `odd` trace (a non-integer number gives none) and an `earlier` argument on the `traced` and `brain_run` helpers. In `tests/test_feedback_recording.py` the fake judge replies were raised from 6 to 15 for five traces.
- Review fix (row 6.8, criterion 8): row 6.8 said a chat question counts 1 when `run.earlier` is set. That is not what TRACE-B22 states, because a written question is given the whole memory of its chat. `src/homespeaker/brain/reply_parts.py` has a new `earlier_given(messages)`: the questions of the memory, a summary (`lc_source` in `additional_kwargs`) left out. `_carry` in `src/homespeaker/brain/service.py` keeps the number on `_Run.earlier_given` and `_trace` sends it. `tests/test_brain_records.py::test_the_trace_of_a_run_says_how_many_earlier_exchanges_the_assistant_was_given` now asks a fourth message and expects 0, 1, 2 and 3 for the four; it failed with 1, 1 before the change. The plan row 6.8 was not edited (the code step edits only marks and status), so the row's text differs from the code. Ran `tests/test_tracing.py`, `tests/test_gateway_tracing.py`, `tests/test_brain_records.py` and `tests/test_brain_service.py`: passed, 184 tests. `mypy` and `ruff check` are clean and `ruff format --check` reports the changed files formatted.
- Review fix (ruling 3): the `# TRACE-AC22` comments of `tests/test_tracing.py` and `tests/test_gateway_tracing.py` moved from inside the test body to directly above `def` (below the decorator).
- Criterion ids: the tests named in the Rows table carried only spec ids, so the task's own id was added to the comment above each one (`AC 1`, `AC 2`, `AC 5`, `AC 6`, `AC 7`, `AC 8`; `AC 3` and `AC 4` already stood there). Only comment lines changed, in `tests/test_conversation_reading_evaluation.py`, `tests/test_conversation_reading.py`, `tests/test_answer_judging.py` and `tests/test_feedback_recording.py`. The comments stand directly above `def`.
- Formatting: `ruff format` itself was denied by the shell in every phase and again at the join, so only `ruff format --check` ran. It reports every file formatted.
- Specs read for step 7, outside the plan's front matter: `docs/specs/brain-evaluation.spec.md`, `docs/specs/answer-findings.spec.md`, `docs/specs/second-hearing.spec.md`, `docs/specs/voice-turn.spec.md`, `docs/specs/speaker-setup.spec.md`, `docs/specs/judge-check.spec.md`. I read their matching behaviours (the words of ending, earlier exchanges, the reading-eval and rejudge lines) and none is made false. TRACE-B22, FREC-B5, FREC-B27, AJUD-B35 and AJUD-B30 (the judge still gets the earlier exchanges as not known) also hold.
