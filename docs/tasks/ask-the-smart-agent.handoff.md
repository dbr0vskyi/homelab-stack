# Hand-off: ask-the-smart-agent

## Problem

The text agent (the task's "quick agent") answers "I can't look that up" to anything current that it has no tool for. It gets a hand-over tool, `ask_smart_agent`: the gateway asks the brain, says "Let me check." and speaks the reply. Beside it, one instruction line stops "minus zero". The task file holds the exact tool description and both lines (`docs/tasks/ask-the-smart-agent.task.md`, lines 15-19, 23 and 63); the plan copies them from there, the specs state only what they say.

## Gaps closed

- G1: `docs/specs/text-agent.spec.md` (AGT-B45 to AGT-B47; AGT-B5, AGT-B11, AGT-B14)
- G2: `docs/specs/voice-hand-over.spec.md` (HAND-B1 to HAND-B8, HAND-B13 to HAND-B18); not in `voice-turn.spec.md`, which the hand-over would put over 400 lines
- G3: `docs/specs/voice-hand-over.spec.md` (HAND-B9 to HAND-B12, HAND-B24) and `docs/specs/voice-turn.spec.md` (TURN-B12)
- G4: `docs/specs/voice-turn.spec.md` (Purpose, TURN-B31, TURN-B32)
- G5: `docs/specs/question-journal.spec.md` (JRN-B2, JRN-B11 to JRN-B13)
- G6: `docs/specs/text-agent.spec.md` (AGT-B47) and `docs/specs/voice-hand-over.spec.md` (HAND-B19)
- G7: `docs/specs/voice-hand-over.spec.md` (HAND-B20)
- G8: `docs/specs/voice-hand-over.spec.md` (HAND-B21) and `docs/specs/voice-turn.spec.md` (TURN-B21)
- G9: `docs/specs/agent-evaluation.spec.md` (AEV-B3, AEV-B4, AEV-B18 to AEV-B21)
- G10: `docs/specs/evaluation.spec.md` (EVAL-B2, EVAL-B13, EVAL-B28, EVAL-B34, EVAL-B35)
- G11: `docs/specs/text-agent.spec.md` (AGT-B48 to AGT-B50)
- G12: `docs/specs/voice-hand-over.spec.md` (HAND-B22, HAND-B23)
- G13: `docs/specs/voice-gateway.spec.md` (GATE-B24, GATE-B25)
- G14: no document: `docs/specs/brain-service.spec.md` covers it (BSVC-B9, BSVC-AC6)

## Uncertainties closed

- U1: Assumed: the default, a, since no owner answer reached this step: a failed reply whose own sentence is spoken is named in the gateway's entry (JRN-B13); a brain that cannot be reached is not, and the entry counts as the text agent's answer. If wrong: the morning's error message misses the questions the brain was not there for, or, on a home without the brain, should have reported every handed-over question.
- U2: Assumed: the default, a: handed over and failed (HAND-B19). If wrong: the later list of questions nobody could answer lacks these, or holds questions that need no follow-up.
- U3: Assumed: the default, a: an expectation of its own, `handed_over: true` or `handed_over: false` (EVAL-B34, EVAL-B35). If wrong: the proposed cases and any the owner added are rewritten and the format changes.

## Changed documents

- `docs/specs/voice-hand-over.spec.md`: new
- `docs/specs/text-agent.spec.md`
- `docs/specs/voice-turn.spec.md`
- `docs/specs/question-journal.spec.md`
- `docs/specs/agent-evaluation.spec.md`
- `docs/specs/evaluation.spec.md`
- `docs/specs/voice-gateway.spec.md`
- `docs/specs/overview.spec.md`: names the new spec
- `docs/tasks/ask-the-smart-agent.handoff.md`: this note

## Decisions

- U1: default taken a
- U2: default taken a
- U3: default taken a
- The hand-over's rules are a spec of their own because `voice-turn.spec.md` has no room for them
- No decision record and no research note: the triage note lists no such gap

## Inferred behaviours

- HAND-B16: criterion 5 asks that the failure is logged; a warning with stage and kind is how the gateway logs failures (read: `src/homespeaker/gateway/turn.py` lines 11-12, 241-248)
- HAND-B18: triage assumption A7; the text agent's turn goes on after the spoken turn ends (read: `src/homespeaker/gateway/turn.py` lines 420-421)
- HAND-B20: the task's line 53, no criterion
- HAND-B21: the task's line 51, triage A4 and BREC-B5; no criterion
- HAND-B23: the task's line 51, no criterion
- AGT-B48: the instructions already ask for units in words (read: `src/homespeaker/instructions.md` line 10; tested: `tests/test_agent.py` lines 210-223)
- AEV-B19: the task's line 27 and triage A2
- GATE-B24, GATE-B25: the task's line 72; read: `docker-compose.yml` lines 274-278 and 373-374, both mount the folder and the gateway has no `depends_on`
- AEV-B18, as changed: a handed-over run has a result with tokens (EVAL-B32) and no answer (AEV-B21), so its tokens count
- AGT-B12, AGT-B46, where a hand-over meets a failed call: the turn ends at a hand-over also when another call of the reply failed, and a hand-over tool that raises an error does not end it (read: `src/homespeaker/agent.py` lines 149-182)

## Open questions

- The task says the ring shows thinking again while the brain works (line 46). By reading, the firmware keeps showing speaking from the first audio to the end of the turn (`firmware/speaker.yaml` lines 449-458, 503-510, 645-654). No spec says otherwise and no criterion names the ring. Options: a) leave the firmware as it is, as the task's limits say; b) change it in a later task. Until answered: a

## Left to the plan

- U4: one reply that asks for `ask_smart_agent` with other tools (they run, AGT-B10, and a failed one does not keep the turn going, AGT-B12), or with arguments (AGT-B12 continues the turn)
- No test holds a hand-over beside a failed call, or a hand-over tool that raises an error (AGT-B12, AGT-B46); `src/homespeaker/agent.py` (lines 149-182) does both
- U5: the time kept for speaking when the wait is cut, and what happens when nothing is left of the 20 seconds
- U6: "pass or fail as before" (criterion 11) cannot be tested without a model; a golden case with `no_tool_call` now fails if the model hands over (EVAL-B8)
- U7: the documents of HAND-B22: `README.md`, `docs/setup-guide.md` (line 152 says the gateway does not ask the brain; lines 60-62 describe its answers), `docs/speaker-guide.md` (section 5)
- The task's limit "only its client and messages": BSVC-B9 rules out only the agent libraries
- `eval` gets the tool without the gateway's line (A2), so a proposed `handed_over: true` case is judged without it: say so in the report that lists the proposed cases
- A case with `handed_over: true` and `no_tool_call: true` can never pass, and nothing refuses it
- A brain that never replies and keeps the connection open: the client has no time limit (`src/homespeaker/brain/client.py` lines 61-71), so the 20 seconds end the turn, JRN-B11 gives no entry and TGB-B9 hears nothing
- A turn that fails after a pending reply, or by the 20 seconds while the brain works: no entry of the gateway, and the brain's entry does not hold the gateway's failure
- A turn that fails by itself after a failed reply of the brain: which failure the entry names (today the turn's, `turn.py` lines 193-196)
- A connection broken mid-run: the brain journals the run and the gateway writes its entry too (triage A6), two entries for one question
- What the record says of pending and of a failed hand-over for a question cancelled before its reply, and what it says of one not handed over because the turn had ended (HAND-B18; the agent's own record still says handed over, AGT-B47)
- A wake word while the brain works, then a new hand-over at once: the brain must see the cancel first, else it says it is busy (`src/homespeaker/brain/service.py` lines 139-140, 156-159)
- A home without the brain (no setting switches the hand-over off): each handed-over question says "Let me check." and asks the text agent a second time
- The audio of "Let me check." made at start: a text-to-speech that fails then fails the start, as for the apology (`src/homespeaker/gateway/service.py` lines 100-103)
- Gateway traps: `play` lifts the 20 seconds at first audio (`turn.py` lines 231-239); any audio sent sets the flag `remember` checks (lines 176-185, 343-350); the text agent runs shielded, so the question to the brain must not (lines 420-421); `Pacer` has no lock against two senders (`pacing.py` lines 36-51)
- `tracing.py` may not change and `TurnResult.answer` is typed `str` (`records.py` line 63): how a handed-over turn has no answer (AGT-B14, HAND-B21)
- The change to `gateway/turn.py` stays small, the hand-over in a module of its own: another run edits that file

## Reach

- `src/homespeaker/brain/assistant.py` (line 394): the brain takes `default_tools`, so a hand-over tool added there would reach it (BRAIN-B17)
- `src/homespeaker/telegram/brain.py` (line 58) and `src/homespeaker/voice/check.py` (line 90): ask through `stages.answer` and get no hand-over (HAND-B6); `telegram/` may not change
- `src/homespeaker/voice/stages.py` (lines 42-86): one function builds the tools for the gateway, `voice-check` and the bot
- `src/homespeaker/cli.py` (lines 73-77, 138): `ask` uses `default_tools`; `eval` fingerprints the instructions file
- `src/homespeaker/brain/service.py` (lines 139-176, 249-295): the busy, pending, too-late and failed replies, and what the brain journals itself
- `src/homespeaker/telegram/watch.py` (lines 171-178): the cost alerts add input and output tokens only, so a hand-over's web searches do not reach them

## Reading list

- `docs/tasks/ask-the-smart-agent.task.md` (lines 15-23, 59-73): the exact tool description, both instruction lines and the limits
- `docs/specs/voice-hand-over.spec.md` (HAND-B1 to HAND-B24): the hand-over itself
- `docs/specs/text-agent.spec.md` (AGT-B5, B11, B12, B14, B45 to B50): the agent's side
- `docs/specs/voice-turn.spec.md` (Purpose, TURN-B12, B20, B21, B31, B32): 20 seconds, log, trace and memory
- `docs/specs/question-journal.spec.md` (JRN-B2, B11 to B13): the entry
- `docs/specs/agent-evaluation.spec.md` (AEV-B3, B4, B18 to B21): the stand-in
- `docs/specs/evaluation.spec.md` (EVAL-B2, B13, B28, B34, B35): the new expectation
- `docs/specs/voice-gateway.spec.md` (GATE-B24, B25): the socket and no dependency
- `src/homespeaker/agent.py` (lines 67-192): the tools, the instructions read and the loop, which ends at a hand-over
- `src/homespeaker/records.py` (lines 38-93): the record of a turn
- `src/homespeaker/tools.py` (lines 26-102): how a function becomes a tool; no mark for ending a turn
- `src/homespeaker/instructions.md` (line 10): the line that is replaced
- `src/homespeaker/voice/stages.py` (lines 42-86): where the gateway asks the agent
- `src/homespeaker/gateway/turn.py` (lines 73-86, 171-248, 343-350, 404-429): turn parts, memory, journal, trace, deadline, the agent stage
- `src/homespeaker/gateway/service.py` (lines 82-103, 202-214): audio made at start and how a turn is ended
- `src/homespeaker/gateway/pacing.py` (lines 20-51): sending audio
- `src/homespeaker/brain/client.py` (lines 29-71): `ask`, the socket and the unreachable reply
- `src/homespeaker/brain/messages.py` (lines 27-57, 91-93): the question and the reply
- `src/homespeaker/tracing.py` (lines 58-93, 182-185): what a trace takes from a record; not to change
- `src/homespeaker/journal.py` (lines 72-101): what an entry takes
- `src/homespeaker/agent_evaluation.py` (lines 38-62): where the stand-in goes
- `src/homespeaker/evaluation/interface.py` (lines 16-22): the result of a run
- `src/homespeaker/evaluation/cases.py` (lines 26-122): the kinds of expectation
- `src/homespeaker/evaluation/checks.py` (lines 65-100): one branch per kind
- `evals/sample.yaml` (lines 4-27): must use every kind
- `evals/README.md` (lines 54-63): the table of kinds
- `docker-compose.yml` (lines 241-295): the gateway service
- `tests/test_agent.py` (lines 161-258, 296-309, 431-450): the instructions, the hand-over tool and failed tool calls
- `tests/test_agent_evaluation.py` (lines 235-242): asserts that `eval` has exactly the tools of `ask`
- `tests/test_eval_cases.py` (lines 53-94): one case with every kind
- `tests/test_eval_sample.py` (lines 31-43): the sample's kinds
- `tests/test_journal.py` (lines 203-285): the gateway's entries
- `tests/test_gateway_memory.py` (lines 97-195, 278): what is remembered
- `tests/test_gateway_tracing.py` (lines 65-106): one trace per turn
- `tests/test_gateway_privacy.py` (lines 69-97): no words above DEBUG
- `tests/test_brain_client.py` (lines 19-22, 125, 158-202): a service run in a test, and what the gateway may load
- `tests/test_gateway_compose.py` (lines 131-160): checks of the gateway service
- `README.md` (lines 6, 63-80): what is said of the gateway and the brain
- `docs/setup-guide.md` (lines 60-62, 146-152, 184): the gateway, its cost and the brain
- `docs/speaker-guide.md` (lines 103-105): using the speaker
