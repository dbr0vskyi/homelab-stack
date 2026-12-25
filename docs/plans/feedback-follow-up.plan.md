---
task: feedback-follow-up
complexity: complex
status: planned
specs: [docs/specs/conversation-reading.spec.md, docs/specs/conversation-reading-evaluation.spec.md, docs/specs/answer-judging.spec.md, docs/specs/agent-traces.spec.md, docs/specs/feedback-recording.spec.md, docs/specs/follow-up-turn.spec.md, docs/specs/question-journal.spec.md]
---

# Plan: small corrections to the reading of conversations and to rejudging

## 0. Hand-off

- Triage note: `docs/tasks/feedback-follow-up.triage.md`; hand-off: `docs/tasks/feedback-follow-up.handoff.md`
- Specs read: `docs/specs/conversation-reading.spec.md` (READ-B1, READ-B8 to READ-B12, READ-B17, READ-B20, READ-B32 to READ-B35), `docs/specs/conversation-reading-evaluation.spec.md` (RDEV-B7), `docs/specs/answer-judging.spec.md` (AJUD-B30, AJUD-B38, AJUD-B41, AJUD-B42), `docs/specs/agent-traces.spec.md` (TRACE-B22), `docs/specs/feedback-recording.spec.md` (FREC-B5), `docs/specs/follow-up-turn.spec.md` (FUP-B7, by the hand-off). No decision record applies.
- Extra files opened beyond the reading list, and why: `src/homespeaker/gateway/service.py` and `src/homespeaker/gateway/hand_over.py` (the hand-off's Reach: where a turn starts and where a pending reply is set), `src/homespeaker/conversation.py` (what `Turn.earlier` holds, for the count of TRACE-B22), `src/homespeaker/brain/service.py` lines 770 to 880 (where a run's trace is sent), `evals/README.md` lines 195 to 230 (it lists the lines `reading-eval` prints), `src/homespeaker/gateway/turn.py` lines 150 to 255 (what a turn knows of the turn before it), and the tests that pin what the rows change (found by search, named below).
- Why this design: the work is eight independent corrections, so it is one phase for each small group of them, in an order where no phase needs a later one. The remark is one new kind of item in the reading's ordered list: `call.py` gets a `Remark` type (its words and the time it was said) beside the exchange, numbers it with the exchanges, gives it to the model marked as one without an answer and drops a finding that names it as its answer; `held.py` holds it in the same list and counts it for the cap; `turn.py` joins it when the follow-up turn ended on words of ending that hold thanks and the turn before added an exchange. The words test is a new function in `voice/words.py` that uses the same reading of the transcript as `is_ending`. The rejudging command leaves out an answer whose trace is not whole by returning no answer from `traces.py`, which keeps the count and the cost of AJUD-B31 right with no other change.
- Open questions of the hand-off, taken with their defaults: AJUD-B42 leaves out every answer of a handed-over question whose trace holds no run of the brain, the text agent's own second answer after an unreachable brain included (option a); the cap of 20 counts exchanges and remarks together (option a); `docs/specs/follow-up-turn.spec.md` and `docs/speaker-guide.md` are left as they are (option a). A person who answers otherwise sends the run back to this step.
- Left to the plan, each line settled:
  - U8, the name of the trace field: `earlier_exchanges`, a whole number in the root `metadata` beside `prompts` (R10, R11). `tracing.py` takes it as a keyword with the default 0, so every other caller keeps working; `traces.py` gives `Answer` the number or none.
  - U9, the cost line: `Cost: $<amount to four decimals>` as `_cost_line` of `src/homespeaker/evaluation/judge_command.py` prints it, and `Cost: not known (no price is held for <model>)` for a model with no held price; a call that failed or whose reply states no tokens adds nothing (R7).
  - Criterion 5, second sentence: the existing lines and exit codes are pinned by `tests/test_conversation_reading_evaluation.py`; R7 keeps them, with no behaviour of its own.
  - Criterion 1: data of `evals/conversation-readings.yaml`, no behaviour (R1).
  - READ-B35 fixes the verdict `bad` only; the prompt wording leaves kinds and reasons to the model (R2). No test or document pins the prompt's version, which follows its text (PRM-B6; searched `tests/` and `docs/`).
  - The words test for thanks, the join of the remark, its time and its place after the exchange of the turn before it, and no remark after a pending reply or a failed turn: R3. The words reach no log, trace, case or check (FUP-B13, FUP-B14, FUP-B17): R6.
  - The remark is no answer, no exchange of the memory and not chosen for judging: R6.
  - `tests/test_gateway_reading.py` `test_only_answered_turns_join_the_conversation` changes with READ-B32: R3, R6.
  - `docs/setup-guide.md` (reading and rejudging parts) and `evals/README.md` (the printed lines): listed under Docs to update. `docs/speaker-guide.md`, SPS-B22 and SPS-B23 stay (third open question, option a).
  - The count of earlier exchanges of a chat for TRACE-B22: the chat's memory exchange that the run was given, 0 or 1, as the spec's third scenario says; the summary of a long chat memory and a reminder sent unasked are not counted (R10).
  - The mark of `rejudge`: `fewer_earlier` becomes `not answer.background and (answer.earlier is None or answer.earlier > 0)` in the one place `rejudge.py` sets it (R11); the history line and annotation keep their form.
  - AJUD-B42 and the tests that judge a handed-over trace with no run: the tests of `tests/test_answer_judging.py` that pin tool calls not known for such a trace change with AJUD-AC20 and AJUD-AC23 (R9).
  - AJUD-B41 and `ledger.prune`: criterion 6 names the brain's write of an entry. `prune` deletes entries by their age and writes no verdict, so it takes no lock and no row changes it; `judge_one` and `_leave_out` already write under their caller's lock. The one write outside the lock is the one in `_collect` that finishes an entry whose words are gone (R8).
- Tests that name or pin what the plan changes, and that the verification runs: every test file that carries an id of an edited spec (`test_conversation_reading.py`, `test_gateway_reading.py`, `test_conversation_reading_evaluation.py`, `test_answer_judging.py`, `test_tracing.py`, `test_feedback_recording.py`, `test_prompt_traces.py`, `test_gateway_tracing.py`, `test_gateway_hand_over.py`, `test_gateway_sessions.py`, `test_brain_records.py`, `test_telegram_bot.py`, `test_voice_check.py`, `test_agent_evaluation.py`), the tests that read `docs/setup-guide.md` or the prompt list (`test_dev_checks.py`, `test_gateway_compose.py`, `test_marked_answers.py`, `test_outbox.py`, `test_personal_hooks.py`, `test_readme.py`, `test_settings.py`, `test_trace_store.py`, `test_unanswered_issues.py`, `test_unanswered_requests.py`, `test_unanswered_store.py`, `test_prompts_guide.py`, `test_prompts_sent.py`) and the tests of the gateway and the command line that the rows touch (`test_gateway_follow_up.py`, `test_cli.py`). `make check` runs the whole suite, so a test that globs the spec folder runs there too. Signatures that rows widen (`call.call`, `call.findings_of`, `tracing.send_trace`, `tracing.send_run_trace`, `traces.Answer`, `evaluation.Report`) get a keyword with a default or a new field with a default; no test constructs `traces.Answer` or pins these signatures by position (searched `tests/`), and the `Said` objects of `tests/test_conversation_reading.py` stay valid exchanges.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | The case `interrupted-last-answer` of `evals/conversation-readings.yaml` expects no `bad`, and no other case of the file changes | READ-B35, RDEV-AC1 |
| R2 | AC 2 | The prompt of the reading says that an answer cut off while it played is `bad` when the person next asks for the same thing again, for less of it or for something it did not give, and that it is no sign when nothing follows or when the person had heard enough, in general words with no text of a case | READ-B35, READ-AC21 |
| R3 | AC 3 | Words of ending that hold `thanks` or `thank you`, also inside a longer run, and end a follow-up turn after a turn that added an exchange join the speaker's conversation as the person's last remark, with no answer; `no thanks`, `stop` and `okay` alone, and thanks after a pending reply or a failed turn, join nothing | READ-B32, READ-AC18, FUP-B7 |
| R4 | AC 3 | The call numbers a remark with the exchanges, marks it as one without an answer and tells the model that it can be the sign for the answer before it and never gets a finding itself; a finding that names a remark as its answer is dropped and one that names it as its sign is kept when it comes after its answer | READ-B10, READ-B12, READ-B17, READ-B20, READ-B33, READ-B34, READ-AC5, READ-AC19, READ-AC20 |
| R5 | AC 4 | A conversation of one answered question and a remark is read, one of a single question and no remark is not, and the remark counts with the exchanges towards the latest 20 | READ-B8, READ-B9, READ-B11, READ-AC4, READ-AC5 |
| R6 | AC 4 | A remark is not answered, not remembered, not chosen for judging and never comes with a later question as an earlier exchange, and its words reach no log, trace, case or check | READ-B32, FUP-B7, FUP-B13, FUP-B14, FUP-B17, READ-AC18 |
| R7 | AC 5 | `homespeaker reading-eval` prints what its calls cost in US dollars at the held prices, or says that the cost is not known for a model with no held price, and its other lines and exit codes stay | RDEV-B7, RDEV-AC7, RDEV-B3, RDEV-B4 |
| R8 | AC 6 | The brain writes a ledger entry only under the ledger's lock and from what it read under it, so that a result of `homespeaker rejudge` is never overwritten | AJUD-B41, AJUD-AC22 |
| R9 | AC 7 | `homespeaker rejudge` leaves out an answer whose trace is not whole, so that it is neither judged nor counted in what it says it will cost, and judges the answer of the run once the run has joined the trace | AJUD-B42, AJUD-B30, AJUD-B31, AJUD-AC20, AJUD-AC23 |
| R10 | AC 8 | The own entry of a traced turn and of a traced run holds the number of earlier exchanges the assistant was given, 0 where it was given none, and no word of them | TRACE-B22, TRACE-AC22 |
| R11 | AC 8 | `homespeaker rejudge` marks a verdict as judged without all earlier exchanges only when the trace's number is above 0 or missing, a background task's answer never | FREC-B5, FREC-AC3, AJUD-B35 |

## 2. Phases

### Phase 1: The prompt's rule on a cut-off answer and the case

Goal: the reading's instructions state when a cut-off answer is `bad`, and `interrupted-last-answer` expects no `bad`.
Weight: light

### Phase 2: Thanks that end a talk as a remark

Goal: words of ending with thanks join the speaker's conversation as a remark with no answer, the reading gives it to the model as such, and a conversation of one exchange and a remark is read.
Weight: heavy (many-tests)

### Phase 3: The cost of `reading-eval`

Goal: `homespeaker reading-eval` prints the cost of its calls in US dollars, or that it is not known, after its existing lines.
Weight: light

### Phase 4: The brain's ledger write under the lock

Goal: the brain finishes an entry whose words are gone only under the ledger's lock and from the entry it read under it.
Weight: light

### Phase 5: Rejudging leaves out an answer still worked on

Goal: `homespeaker rejudge` neither judges nor counts an answer whose trace is not whole.
Weight: light

### Phase 6: Earlier exchanges in a trace and the mark of `rejudge`

Goal: a trace says how many earlier exchanges the assistant was given, and `rejudge` marks a verdict as judged without all earlier exchanges only by that number.
Weight: light

## 3. Verification

- `uv run pytest tests/test_conversation_reading.py tests/test_gateway_reading.py tests/test_conversation_reading_evaluation.py tests/test_gateway_follow_up.py tests/test_cli.py tests/test_prompts_guide.py tests/test_prompts_sent.py tests/test_telegram_bot.py tests/test_voice_check.py tests/test_gateway_sessions.py`
- `uv run pytest tests/test_answer_judging.py tests/test_tracing.py tests/test_feedback_recording.py tests/test_prompt_traces.py tests/test_gateway_tracing.py tests/test_gateway_hand_over.py tests/test_brain_records.py tests/test_agent_evaluation.py tests/test_dev_checks.py tests/test_gateway_compose.py tests/test_marked_answers.py tests/test_outbox.py tests/test_personal_hooks.py tests/test_readme.py tests/test_settings.py tests/test_trace_store.py tests/test_unanswered_issues.py tests/test_unanswered_requests.py tests/test_unanswered_store.py`
- `make check`

## 4. Docs to update

- `docs/setup-guide.md`: the part on reading finished conversations says that a conversation is read when it holds at least two answered questions and that at most the latest 20 questions are sent, which the remark changes (a conversation of one answered question and thanks is read, and the 20 count remarks too); the part on `rejudge` says that it judges every real answer of the chosen days whose trace Phoenix holds, which AJUD-B42 narrows
- `evals/README.md`: the list of what `homespeaker reading-eval` prints lacks the cost line
