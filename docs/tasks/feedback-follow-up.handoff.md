# Hand-off: feedback-follow-up

## Problem

Eight small corrections, found by the first measurement of the reading and by the review of the background judges, with no new feature. The reading needs a plainer rule on a cut-off answer and must take the thanks that end a talk at the speaker as a remark with no answer. `reading-eval` prints its cost. The brain stops overwriting a verdict of `homespeaker rejudge`, which leaves out an answer that its trace cannot tell from a pending reply. A trace says how many earlier exchanges the assistant was given, and the mark of `rejudge` follows that number. The triage note lists no owner decision, no owner answer was given and the conversation setting was not given: this step treated it as `never`.

## Gaps closed

- G1: `docs/specs/conversation-reading.spec.md` (READ-B32, READ-B33, READ-B34; READ-B8 to READ-B12, READ-B17 and READ-B20 changed for the remark; READ-AC4, READ-AC5, READ-AC7, READ-AC18 to READ-AC20). The last sentence of criterion 4 needs no new behaviour: a held conversation never comes with a question (its Purpose, TURN-B33), a turn of words of ending is not answered (FUP-B7) and only a sent answer is chosen for judging (AJUD-B5)
- G2: `docs/specs/conversation-reading.spec.md` (READ-B35, READ-AC21). Criterion 1 is data of `evals/conversation-readings.yaml` and no behaviour: left to the plan
- G3: `docs/specs/conversation-reading-evaluation.spec.md` (RDEV-B7, RDEV-AC7)
- G4: `docs/specs/answer-judging.spec.md` (AJUD-B41, AJUD-AC22)
- G5: `docs/specs/answer-judging.spec.md` (AJUD-B42, AJUD-B30, AJUD-AC23). The behaviour that gave the judge the tool calls of a trace without the brain's run as not known is retired, with its place in AJUD-AC20: no such answer is judged any more
- G6: `docs/specs/agent-traces.spec.md` (TRACE-B22, TRACE-AC22) and `docs/specs/feedback-recording.spec.md` (FREC-B5, FREC-AC3). AJUD-B35 and AJUD-AC17 stay as they are: the judge is still given the earlier exchanges as not known, and only the mark follows the trace

## Uncertainties closed

- U1: Answered: criterion 3 says "words of ending that hold thanks" and FUP-B7 lists the words of ending as units (`docs/specs/follow-up-turn.spec.md`, lines 76-80; `src/homespeaker/voice/words.py`, lines 12-37). A transcript holds thanks when it holds the unit `thanks` or `thank you`, also in `Okay, thanks, that's all.`, and `no thanks` is a unit of its own that holds none (READ-B32)
- U2: Assumed: the notice is the pending reply (HAND-B14; `src/homespeaker/brain/service.py`, line 302), and no trace holds a marker of it or its text: a handed-over turn is sent with an empty root answer (`src/homespeaker/agent.py`, lines 235-240) and the brain's run, which holds the real answer, joins below the hand-over call (TRACE-B6). A trace "does not tell" when its question was handed over and no run of the brain joined it, which is the "not whole" trace of `docs/specs/answer-judging.spec.md` (read in `src/homespeaker/judging/traces.py`, lines 139-186), and AJUD-B42 leaves that answer out. If wrong: the condition of AJUD-B42 is rewritten, and the retired behaviour on tool calls not known comes back as a new one if such an answer is to be judged
- U3: Assumed: the remark is held in the one ordered list with the exchanges and numbered with them (READ-B10), counts towards the latest 20 (READ-B11), can be the sign of an earlier answer (READ-B12, READ-B17) and is never an answer (READ-B34); the held list is one list sorted by time and numbered from 1 (`src/homespeaker/reading/held.py`, lines 150-158; `src/homespeaker/reading/call.py`, lines 67-82 and 130-143). If wrong: where the cap counts exchanges only, READ-B11 and its scenario change; where the remark is numbered apart, READ-B10, READ-B12 and READ-B17 change
- U4: Answered: a conversation of a remark alone, or of two remarks in a row, cannot occur. A remark joins only when the turn before it added an exchange (READ-B32), and the device is asked to listen again only after a whole answer (FUP-B2; `src/homespeaker/gateway/turn.py`, lines 275-278 and 552-554), so none is asked after a turn of words of ending. READ-B8 counts one exchange and a remark as readable (`src/homespeaker/reading/held.py`, line 120)
- U5: Answered: today words of ending join nothing, because the speech stage ends the turn before a frame is pushed (`src/homespeaker/gateway/turn.py`, lines 709-713) and the join returns where nothing was remembered (lines 352-353). After a pending reply a follow-up turn is asked, because the notice is set as the turn's answer (`src/homespeaker/gateway/hand_over.py`, lines 113-118; `src/homespeaker/gateway/turn.py`, line 277), and nothing of its words joins; READ-B32 keeps it so, as the turn before it added no exchange. After a failed turn none is asked (FUP-B2)
- U6: Answered: where the brain, under the lock, reads results of the rejudging command, it skips an entry that has results and is not unfinished, and otherwise asks only the qualities with no result and writes the entry it read under the lock (`src/homespeaker/judging/brain.py`, lines 148-194). Only the collecting of unfinished entries writes outside the lock (lines 112-119), which criterion 6 changes; the rejudging command reads again and writes under the lock (`src/homespeaker/judging/rejudge.py`, lines 117-148). AJUD-B41 states the result
- U7: Answered: yes. A trace that is not whole gives the command no answer, so that answer is in neither the count nor the cost of AJUD-B31 (`src/homespeaker/judging/rejudge.py`, lines 73-96: `found` holds the answers read, and the count and the cost come from it). The third scenario of AJUD-B42 says so

## Changed documents

- `docs/specs/conversation-reading.spec.md`: edited. Purpose; READ-B1 (third scenario), READ-B8 to READ-B12, READ-B17 and READ-B20 for the remark; new READ-B32 to READ-B35; READ-AC4, READ-AC5 and READ-AC7; new READ-AC18 to READ-AC21
- `docs/specs/conversation-reading-evaluation.spec.md`: edited. New RDEV-B7 and RDEV-AC7; a `Depends on` row and a `Does not own` row for `question-journal.spec.md`
- `docs/specs/answer-judging.spec.md`: edited. Purpose and AJUD-B30; the behaviour on tool calls not known for a trace without the brain's run retired (its id is not reused) and its place taken by the new AJUD-B42; new AJUD-B41; AJUD-AC20 changed; new AJUD-AC22 and AJUD-AC23
- `docs/specs/agent-traces.spec.md`: edited. New TRACE-B22 and TRACE-AC22; a `Depends on` row for `conversation-memory.spec.md` and a `Does not own` row for the previous exchange of a chat
- `docs/specs/feedback-recording.spec.md`: edited. FREC-B5 and FREC-AC3; a `Depends on` row for `agent-traces.spec.md`
- Collateral: the third scenario of READ-B1 now shows `Never mind.`, an example only, because `Thank you.` joins as a remark; the wording of READ-B20 follows READ-B17

## Decisions

- The triage note lists no owner decision and no owner answer was given. The conversation setting was not given either: this step treated it as `never`, took the option that changes the least wherever it had to choose, and lists those choices under Open questions with their defaults
- A1 to A4 of the triage note hold as written. A1 is READ-B32 (U1). A2 is READ-B32: the remark exists at the speaker only, and READ-B2 is unchanged. A3 needs no new rule: READ-B5 counts a turn that is not remembered, and the gateway calls `heard` for every turn (`src/homespeaker/gateway/service.py`, line 180). A4 is RDEV-B7, at the held prices of JRN-B9 and JRN-B10

## Inferred behaviours

- READ-B32, that the turn before the remark added an exchange: read in `src/homespeaker/gateway/hand_over.py` (lines 113-118) and `src/homespeaker/gateway/turn.py` (lines 275-278, 352-353). The criterion names no such rule, and thanks after a pending reply would become the sign of an earlier answer that they are not about
- READ-B34: the criterion says the model is told that a remark "never gets a finding itself"; the drop is read in `src/homespeaker/reading/call.py` (lines 130-143) and `src/homespeaker/reading/held.py` (lines 158-170), which keep a finding by the number of its exchange and have no place for a finding of a remark
- READ-B17 and READ-B20: that a sign may be a remark and that the latest sign wins follow from "can be a sign for the answer before it"; read in `src/homespeaker/reading/call.py` (lines 93-143)
- AJUD-B42, the meaning of "does not tell", and the retirement of the behaviour on tool calls not known for a trace without the brain's run, which can no longer apply once no answer of a trace that is not whole is judged: see U2

## Open questions

- AJUD-B42: which answers of a handed-over question does `rejudge` leave out? Options: a) every one whose trace holds no run of the brain, which includes the text agent's own second answer after an unreachable brain (HAND-B15); b) all of them but that second answer. Until answered: a
- READ-B11: does the cap of 20 count the remark? Options: a) exchanges and remarks together; b) exchanges only. Until answered: a
- The Purpose of `docs/specs/follow-up-turn.spec.md` and SPS-B23 say that speech not meant for the speaker is "neither answered nor kept", and a turn of words of ending does not count as meant (FUP-B13, FUP-B14, FUP-B17), yet its thanks are held for the reading. Options: a) leave both as they are, reading "kept" as those three behaviours and TURN-B33 spell it (log, trace, case, memory); b) add the exception to both. Until answered: a

## Left to the plan

- U8: the name of the field that holds the number of earlier exchanges in a trace (TRACE-B22 names none): written beside `prompts` in the root `metadata` (`src/homespeaker/tracing.py`, lines 274-456) and read where the answer of a trace is read (`src/homespeaker/judging/traces.py`, lines 139-186), which gives `Answer` the number, or none for an older trace
- U9: the format of the cost line of `reading-eval`, with `_cost_line` of `src/homespeaker/evaluation/judge_command.py` (lines 223-236) as the pattern, and how a call that failed or whose reply states no tokens counts; `evaluate` in `src/homespeaker/reading/evaluation.py` drops the usage of a reply today
- Criterion 5, second sentence: the other lines and the exit code of `reading-eval` stay as they are; `tests/test_conversation_reading_evaluation.py` (lines 138-244) pins the exit codes 0, 1 and 2, and no behaviour is written for them
- Criterion 1: `interrupted-last-answer` in `evals/conversation-readings.yaml` (lines 300-393 hold the cut-off cases) expects no `bad`, and no other case changes; the cases and `evals/README.md` (lines 205-215) hold no remark, and none is asked for
- READ-B35 fixes the verdict `bad` only: the kind and the reasons that the model gives a cut-off answer stay with the model within READ-B12. The prompt file `src/homespeaker/reading/instructions.md` takes the wording of READ-B33 and READ-B35; the prompt's version follows its text (PRM-B6), so a test or a document that names it is to be looked for
- The words test for thanks: `is_ending` of `src/homespeaker/voice/words.py` gives a yes or no only, so the plan adds how to tell that the words of ending hold `thanks` or `thank you`, with `no thanks` one unit that holds none
- The join of the remark: the exchange of the turn before it joins in `settle` of `src/homespeaker/gateway/turn.py` (line 325) and must be there before the remark joins; the remark takes the time of its own turn, so that the order of READ-B10 holds; it joins nothing after a pending reply or a failed turn
- The words of a remark reach no log line at any level (FUP-B13), no trace (FUP-B14) and no case or check (FUP-B17); `held.drop()` in `settle` (lines 318-319) holds the logs of a turn not meant back. READ-B26 allows DEBUG lines for the rest of a conversation, and the reading code logs one warning only (`src/homespeaker/reading/held.py`, line 170)
- The remark is no answer and no exchange of the memory: a test pins that no answer is spoken (FUP-B7), nothing is remembered (TURN-B33), nothing is chosen for judging (AJUD-B5) and a later question comes with no remark (the Purpose of `docs/specs/conversation-reading.spec.md`, TURN-B30)
- `tests/test_gateway_reading.py` (lines 143-173): `test_only_answered_turns_join_the_conversation` ends a follow-up turn with `Thank you.` and expects the three questions only; it changes with READ-B32
- `docs/setup-guide.md` (line 237) says that a conversation is read when it "holds at least two answered questions" and that "at most the latest 20 questions are sent"; the remark changes both (READ-B29 and READ-AC16 stay true as written). `docs/speaker-guide.md` (lines 148-152), SPS-B22 and SPS-B23 stay unless the third open question is answered with b
- How the earlier exchanges of a chat are counted for TRACE-B22: the summary of a long chat memory (BRAIN-B5) and a reminder or a task result sent unasked (BRAIN-B35, third scenario) are no exchanges that the person had with the assistant, and `earlier_was_cut` of `src/homespeaker/brain/reply_parts.py` (line 76) counts the same memory
- The mark of `rejudge`: `fewer_earlier=not answer.background` (`src/homespeaker/judging/rejudge.py`, line 145) becomes the rule of FREC-B5, a background task never marked and otherwise a number above 0 or none; the history line and the annotation keep their form (`src/homespeaker/feedback/annotations.py`, line 118)
- AJUD-B42 in `src/homespeaker/judging/traces.py`: the answer of a trace that is not whole is not returned; the tests that judge a handed-over trace with no run (`tests/test_answer_judging.py`, lines 940-1050 and 1195-1264) change with the text of AJUD-AC20 and the new AJUD-AC23
- AJUD-B41: `ledger.write` does not check the lock, and `ledger.prune` (called at `src/homespeaker/judging/brain.py`, line 255) deletes ledger files with no lock; criterion 6 names the collecting of unfinished entries only, so the plan decides whether `prune` needs the lock

## Reach

- `src/homespeaker/gateway/service.py` (lines 166-207): `handle_start` calls `readings.heard` for every turn, so the turn of a remark restarts the 5 quiet minutes of READ-B5
- `src/homespeaker/gateway/hand_over.py` (lines 96-135): a pending reply is set as the turn's answer, so a follow-up turn follows it, and the unreachable-brain branch gives the second answer that AJUD-B42 leaves out
- `src/homespeaker/gateway/follow_up.py` (lines 69-88): the device is asked to listen again only after a whole answer, so none follows a remark
- `src/homespeaker/judging/answer.py` (lines 60-125): `judge_one` writes the ledger at lines 74 and 103 and relies on the lock of its caller, and it takes `fewer_earlier` into the annotation and the history line
- `src/homespeaker/feedback/report.py` (line 57): counts the results marked as judged without all earlier exchanges
- `src/homespeaker/brain/service.py` (lines 348-377): the `earlier` and `earlier_cut` of a chat run are set here, and the run's own entry can take the number
- `src/homespeaker/judging/ledger.py` (lines 100-125 and 195-205): `locked`, `write` and `prune`

## Reading list

- `docs/specs/conversation-reading.spec.md` (READ-B1, READ-B8 to READ-B12, READ-B17, READ-B20, READ-B32 to READ-B35): the remark and the prompt wording that the plan implements
- `docs/specs/conversation-reading-evaluation.spec.md` (RDEV-B7): the cost line of `reading-eval`
- `docs/specs/answer-judging.spec.md` (AJUD-B30, AJUD-B41, AJUD-B42): the write of the ledger and the answers that `rejudge` leaves out
- `docs/specs/agent-traces.spec.md` (TRACE-B22): the number in a trace
- `docs/specs/feedback-recording.spec.md` (FREC-B5): the mark of `rejudge`
- `src/homespeaker/gateway/turn.py` (lines 275-296, 298-368, 699-717): where words of ending end a turn and where an exchange joins the conversation
- `src/homespeaker/voice/words.py` (lines 12-37): the words of ending and `is_ending`
- `src/homespeaker/reading/held.py` (lines 32-34, 93-123, 150-220): the held exchange, the threshold of two, the cap of 20 and the keeping of a finding
- `src/homespeaker/reading/call.py` (lines 33-143): the numbering of the call and the drop rules
- `src/homespeaker/reading/instructions.md` (lines 1-59): the prompt: the kinds, `interrupted` and the sign
- `src/homespeaker/reading/evaluation.py` (lines 1-166): `Said`, `ReadingCase`, `Report` and `evaluate`
- `src/homespeaker/cli.py` (lines 485-503): `_reading_eval` and its exit code
- `src/homespeaker/evaluation/judge_command.py` (lines 223-236): `_cost_line`, the pattern of the cost line
- `src/homespeaker/costs.py` (lines 1-30) and `src/homespeaker/agent_evaluation.py` (line 83): `calls_cost` and `PRICES`, the held prices
- `src/homespeaker/judging/brain.py` (lines 92-194): the write outside the lock (lines 112-119) and the writes under it
- `src/homespeaker/judging/rejudge.py` (lines 73-160): the count and the cost from `found`, the lock per answer and `fewer_earlier`
- `src/homespeaker/judging/traces.py` (lines 139-186): where the answer of a trace is read
- `src/homespeaker/tracing.py` (lines 274-456): the root `metadata` that the number joins
- `evals/conversation-readings.yaml` (lines 300-393): the cut-off cases; only `interrupted-last-answer` changes
- `tests/test_gateway_reading.py` (lines 143-173): the test that ends a follow-up turn with `Thank you.`
- `tests/test_answer_judging.py` (lines 940-1050 and 1195-1264): fixtures and tests of the rejudging command
- `docs/setup-guide.md` (lines 235-240): the part on the reading that the remark makes untrue
