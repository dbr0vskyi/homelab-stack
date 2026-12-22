# Hand-off: short-term-memory

## Problem

Every question to the agent stands alone, so a follow-up such as "and the one after that?" cannot be answered. A conversation now keeps the latest exchanges in memory, the speaker gives them to the agent with each question, and a case of a case file can hold them.

## Gaps closed

- G1: `docs/specs/text-agent.spec.md` (AGT-B40, AGT-AC39)
- G2: `docs/specs/text-agent.spec.md` (AGT-B41, AGT-B42, AGT-AC40, AGT-AC41); the two sentences to start from and the figures are in `docs/research/earlier-exchanges-and-answer-quality.rsrch.md`
- G3: `docs/specs/conversation-memory.spec.md` (CONV-B1 to CONV-B7), named in `docs/specs/overview.spec.md`
- G4: `docs/specs/voice-turn.spec.md` (TURN-B30 to TURN-B33)
- G5: `docs/specs/voice-turn.spec.md` (TURN-B20, TURN-AC20)
- G6: `docs/adr/cut-short-answers-are-remembered-whole.adr.md`
- G7: `docs/specs/evaluation.spec.md` (EVAL-B33, EVAL-B13, EVAL-B29)
- G8: `docs/specs/agent-evaluation.spec.md` (AEV-B1, AEV-AC1)

## Uncertainties closed

- U1: Assumed: a) yes, every remembered exchange restarts the 5 minutes, one cut short by a wake word too (CONV-B3, TURN-B32). No answer of the owner was given to this step. If wrong: after interrupted answers, earlier exchanges are kept some minutes longer than wanted; one rule and its test change
- U2: Answered: the gateway gets no report of what was played. It follows only the start and stop requests, the audio and `barge_in` (`src/homespeaker/gateway/connection.py`, lines 47-54 and 70-78; `src/homespeaker/gateway/service.py`, lines 137-140), and the device fires `barge_in` only while it plays speech (SPK-B10; `firmware/speaker.yaml`, lines 340-348 and 449-461). So "had been played" is measured as "some of the answer's audio was sent" (TURN-B32, and the record of G6)
- U3: Assumed: a) no, of the cut-short turns only those cut by a wake word are remembered (TURN-B33). No answer of the owner was given to this step. If wrong: a follow-up to an answer half heard before a connection loss has to be asked in full
- U4: Assumed: a) `earlier` (EVAL-B33). No answer of the owner was given to this step. If wrong: case files and `evals/README.md` are renamed before more cases use the field

## Changed documents

- `docs/specs/conversation-memory.spec.md`: new
- `docs/specs/overview.spec.md`: the Purpose names the new spec
- `docs/specs/text-agent.spec.md`: AGT-B40 to AGT-B42 and AGT-AC39 to AGT-AC41 are new; rows under Depends on and Does not own
- `docs/specs/voice-turn.spec.md`: TURN-B20 and TURN-AC20 now cover answers; TURN-B30 to TURN-B33 and TURN-AC30 to TURN-AC34 are new; rows under Depends on and Does not own
- `docs/specs/evaluation.spec.md`: EVAL-B33, EVAL-AC33 and EVAL-AC34 are new; EVAL-B13, EVAL-B29 and EVAL-AC29 changed; a row under Depends on
- `docs/specs/agent-evaluation.spec.md`: AEV-B1 and AEV-AC1 changed
- `docs/adr/cut-short-answers-are-remembered-whole.adr.md`: new
- `docs/research/earlier-exchanges-and-answer-quality.rsrch.md`: new

## Decisions

- U1: default taken a) yes, every remembered exchange restarts the 5 minutes
- U3: default taken a) no, of the cut-short turns only those cut by a wake word are remembered
- U4: default taken a) `earlier`
- A cut-short answer is remembered whole once some of its audio was sent (G6, its record)
- A1 and A2 of the triage note change no behaviour: AGT-B5 stands, and a trace holds the turn's own question and answer only (AGT-B15, TURN-B21)
- Criterion 10 needs no new behaviour: AEV-B16 already keeps the golden cases the owner's

## Inferred behaviours

- TURN-B20 (answers): extracted from the code, tested in `tests/test_gateway_privacy.py` (lines 68-90) and read in `src/homespeaker/gateway/turn.py` (lines 346 and 371); criterion 7 asks the same of what a conversation holds
- CONV-B1: asked by the task's text (`docs/tasks/short-term-memory.task.md`, line 5), not by a criterion
- TURN-B30 (one conversation across connections and whatever conversation id the device sends): A4 and A5 of the triage note; `src/homespeaker/gateway/service.py` (lines 101-124) does not use the id today
- TURN-B32 (a turn started on a wake word ends the earlier one as a reported wake word does): read in `src/homespeaker/gateway/service.py` (lines 101-124 and 137-140) and `firmware/speaker.yaml` (lines 340-360, 394-405 and 449-501), where the speaker reports `barge_in` and then starts a turn on its wake word
- TURN-B33 (a `say` turn is no exchange): A3 of the triage note; a `say` turn finishes through the same service (`src/homespeaker/gateway/service.py`, lines 112-124 and 192-196)

## Open questions

- None

## Left to the plan

- Which moment of the next turn must fall within the 5 minutes: its wake word, the end of its speech or the agent call (U5; TURN-B30 and CONV-B3 leave it open)
- Whether an empty `earlier` list, or an exchange with an empty question or answer, is accepted in a case file, and whether the model's API takes an empty message (U6)
- How an answer that says the agent could not finish is recognised, as a turn's result carries only its text (U7; `agent.COULD_NOT_FINISH`)
- The names of the operations of a conversation and of its clock (U8)
- How the harness passes earlier exchanges to the function under test, and whether the script and the `async` wrapper in `evals/README.md` change with it (U9)
- Which clock counts the quiet time: one that does not jump when the system time is set (`src/homespeaker/gateway/pacing.py`, line 27, uses `time.monotonic`)
- A quiet time of zero or less, and one conversation used from two threads: no criterion asks about either
- The agent runs in a thread while the conversation changes on the event loop: whether it gets a copy, so that an add or an emptying does not change a turn under way
- A turn cut short has to be added before the next turn reads the conversation, although `settle` runs later (`src/homespeaker/gateway/service.py`, lines 108-124 and 187-196)
- `Turn.end` takes only `close`, not why the turn ends (`src/homespeaker/gateway/turn.py`, lines 140-148). A wake word reaches the gateway as `barge_in`, and also as a start request that carries the wake word phrase while a turn is under way. TURN-B32 counts both, so `handle_start` has to tell a start on a wake word from a `say` start when it ends the earlier turn (`src/homespeaker/gateway/service.py`, lines 101-124)
- The apology is sent through the same pacer and stream as the answer and must not count as answer audio (`src/homespeaker/gateway/turn.py`, lines 181-189 and 261-264)
- A send that fails on a lost connection is swallowed, so it still counts as sent until the loss is reported (`src/homespeaker/gateway/turn.py`, lines 292-296)
- A shielded agent call outlives its turn (`src/homespeaker/gateway/turn.py`, lines 363-366): its answer was never sent and is never added
- `TurnResult` prints its answer by default (`src/homespeaker/records.py`, lines 54-61); no log line prints one today, and CONV-B7 covers only exchanges and conversations
- Piper's lines are logged at the level they name (`src/homespeaker/voice/text_to_speech.py`, lines 67-73): check that none above DEBUG quotes the spoken text, which TURN-B20 now covers for answers
- A case may list more than 4 earlier exchanges: the limit of 4 is the conversation's, and EVAL-B33 sets none
- A golden case with earlier exchanges is the owner's to add, and AEV-B17 holds for its exchanges too; `evals/golden.yaml` stays unchanged here
- The new sentences change the fingerprint of the instructions in an evaluation report (`src/homespeaker/cli.py`, lines 137-146), as expected

## Reach

- `src/homespeaker/voice/stages.py` (lines 41-71): `answer` and `_answer` call `run_turn` and have to pass the exchanges on
- `src/homespeaker/voice/check.py` (lines 87-102): `voice-check` calls `stages.answer` and keeps no conversation
- `src/homespeaker/cli.py` (lines 69-87): `ask` calls `run_turn` without exchanges
- `src/homespeaker/agent_evaluation.py` (lines 31-51): builds the function under test that calls `run_turn`
- `src/homespeaker/evaluation/interface.py` (lines 23-24): the shape of the function under test
- `src/homespeaker/evaluation/runner.py` (lines 11-18): its one call, with `case.question` only
- `src/homespeaker/evaluation/cases.py` (lines 109-113): `Case` refuses unknown fields
- `src/homespeaker/gateway/say.py` (lines 95-107): a `say` turn also reaches the service's `_finished`
- `src/homespeaker/gateway/connection.py` (lines 47-54, 70, 117 and 125): `barge_in` and the loss of the connection reach the service
- `src/homespeaker/gateway/pacing.py` (lines 36-51): the only place that knows what audio was sent
- `src/homespeaker/tracing.py` (lines 51-76): traces the turn's question and outcome; unchanged
- `tests/fake_device.py` (lines 190-232): the fake speaker's wake word, `barge_in`, stop and dropped connection
- `tests/test_agent.py` (lines 150-187 and 246-268): the instruction tests and the exact messages of a second model call

## Reading list

- `docs/tasks/short-term-memory.task.md` (lines 5-7): the new module's path and two type names, the argument of `run_turn`, and the gateway files that other work changes
- `docs/specs/conversation-memory.spec.md` (CONV-B1 to CONV-B7, CONV-AC1 to CONV-AC7): the new module's behaviours
- `docs/specs/text-agent.spec.md` (AGT-B40 to AGT-B42, AGT-AC39 to AGT-AC41): the agent's messages and instructions
- `docs/specs/voice-turn.spec.md` (TURN-B20, TURN-B30 to TURN-B33, TURN-AC20, TURN-AC30 to TURN-AC34): the gateway's part
- `docs/specs/evaluation.spec.md` (EVAL-B13, EVAL-B29, EVAL-B33, EVAL-AC29, EVAL-AC33, EVAL-AC34): the case file, the function under test and the page
- `docs/specs/agent-evaluation.spec.md` (AEV-B1, AEV-AC1, AEV-B16): `homespeaker eval` and the golden cases
- `docs/adr/cut-short-answers-are-remembered-whole.adr.md` (all): why a cut-short answer is kept whole
- `docs/research/earlier-exchanges-and-answer-quality.rsrch.md` (F1 to F4): the two sentences for the instructions and the figures to quote
- `src/homespeaker/agent.py` (lines 28-38 and 76-152): `run_turn`, where the messages begin, and `COULD_NOT_FINISH`
- `src/homespeaker/instructions.md` (lines 1-6): the file that gets the new sentences
- `src/homespeaker/voice/stages.py` (lines 27-71): the task that asks the agent
- `src/homespeaker/gateway/turn.py` (lines 69-80, 114-148, 181-197, 261-264 and 350-372): what the turns share, how one ends, what is sent and where the answer is known
- `src/homespeaker/gateway/service.py` (lines 61-146 and 177-196): where a turn starts, is ended for each cause and finishes
- `src/homespeaker/gateway/pacing.py` (lines 16-51): the chunks and the only count of what was sent
- `src/homespeaker/records.py` (lines 54-61): `TurnResult` and its default print
- `src/homespeaker/voice/text_to_speech.py` (lines 53-73): how Piper's lines are logged
- `src/homespeaker/evaluation/cases.py` (lines 33-35, 109-117 and 246-287): the case format and its refusal
- `src/homespeaker/evaluation/interface.py` (lines 13-24): the function under test
- `src/homespeaker/evaluation/runner.py` (lines 11-47): the call of it
- `src/homespeaker/agent_evaluation.py` (lines 31-51): where `homespeaker eval` calls the agent
- `evals/README.md` (lines 7-53 and 64-109): the steps, the table of fields and the script and wrapper that take a question only
- `tests/test_agent.py` (lines 150-187 and 246-268): the instruction and message tests to extend
- `tests/fake_device.py` (lines 69-232 and 296-360): the fake speaker and gateway rig
- `tests/test_gateway_ending.py` (lines 21-70): how a wake word and a stop request are tested
- `tests/test_gateway_privacy.py` (lines 68-90): the log test that TURN-AC20 extends
- `tests/test_eval_cases.py` (lines 28-36 and 94-165): how a refused case file is tested
