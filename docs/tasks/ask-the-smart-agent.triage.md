# Triage: ask-the-smart-agent

## Task

Source: `docs/tasks/ask-the-smart-agent.task.md`. The speaker's quick agent gets a tool, `ask_smart_agent`, that hands a question needing current information to the brain, speaks "Let me check." while it waits, and speaks the brain's reply. Beside it, one line of the instructions changes so that no answer says "minus zero". The task file holds the exact tool description and both instruction lines, with the measurements behind them; later steps copy them from there.

## Acceptance criteria

1. The voice gateway offers the quick agent the hand-over tool with the description and the line of the instructions above; no other program's model is offered it.
2. When the model calls it, the brain is asked once, with the question as heard, the earlier exchanges and the source `voice`, and the quick agent's model is not called again.
3. "Let me check." starts at once after the decision, without waiting for the brain and without delaying the question to it, and only for a question that is handed over. The answer follows it whole: not before it has ended, and directly after it when the answer is ready by then.
4. The `spoken` of the reply is spoken as it is. With `pending` it is what the reply says about it, and nothing more is spoken when the result comes later.
5. When the brain is not running, the question is answered as today, without the tool, and the failure is logged without a word of the question. Any other failure is said with the reply's own sentence.
6. The answer or the apology begins within the 20 seconds that a turn has, "Let me check." not counted as an answer; the brain is given 12 seconds, or less when less is left.
7. "Hey Jarvis" and the end of the turn for any other reason before the reply cancel the question to the brain; nothing of its answer is spoken afterwards. After a pending reply the work goes on.
8. An answered and a pending question are in the conversation for the next question; a failed or cancelled one is not.
9. The gateway writes one journal entry for a handed-over turn whose reply it waited for, with the calls of both agents, failed replies included, and none for a pending one or one cancelled while the brain worked on it.
10. The turn's record says whether it was handed over, pending or failed, and no log line at INFO or above holds a word of the question or the answer.
11. An evaluation case can demand that a question is handed over or is not, is refused when it demands both, and the evaluation asks no brain. The golden cases stay as they are and pass or fail as before.
12. The documents that describe the speaker's answers, the README among them, say what is handed over, that its text then goes to the brain and to web searches, and what it costs.
13. The instructions of the quick agent hold the new line about units and minus, in place of the old one, and nothing else about the weather changes.

## Intent

- Goal: a spoken question that needs current information gets an answer instead of "I can't look that up", without anyone having to foresee each kind of question, and without quick questions getting slower or dearer
- In scope: the hand-over tool and its instruction line in the voice gateway; asking the brain through its client; "Let me check."; speaking, remembering, journalling, logging and recording the outcome; the fallback when the brain cannot be reached; the evaluation's stand-in tool and the way a case demands or forbids a hand-over; the documents; the new units line of the instructions, which holds for every program that asks the quick agent
- Out of scope: any change to `src/homespeaker/brain/`, `src/homespeaker/tracing.py`, `src/homespeaker/telegram/`, `firmware/` or `evals/golden.yaml`; changes to the signatures in `gateway/control.py` or to `Exchange.question` and `Exchange.answer`; handing over wishes to do something; the tool in `ask`, `voice-check` or the bot; a setting that switches the hand-over off; the later work that notes unanswered questions; talking on without the wake word (another run); new dependencies or a higher memory limit
- Assumptions:
  - A1: "no other program's model is offered it" (criterion 1) allows the evaluation's stand-in of criterion 11, which has the same name and description. If wrong: the evaluation cannot show a hand-over and criterion 11 cannot be met
  - A2: the evaluation gets the tool but not the gateway's extra instruction line, since the task says that only the gateway's instructions hold the line. If wrong: the evaluation sends other instructions, and its report's fingerprint covers them
  - A3: in an evaluation run that hands over, the turn ends at the call as in the gateway, so the run's answer holds no words of a brain. If wrong: the checks on the answer of such a case see another text
  - A4: the quick agent's trace of a handed-over turn holds the question and the tool call and not the brain's answer, which the brain traces itself (BREC-B5); `tracing.py` stays as it is. If wrong: the trace needs a change the task forbids
  - A5: an answered or pending question of the brain is remembered under the same conditions as any other answer (TURN-B31 to TURN-B33), and "Let me check." alone is no part of an answer. If wrong: a question whose reply was never heard is, or is not, given with the next one
  - A6: a connection that breaks while the brain works (also a stop of its service) is the stage `connection` to the client, so the quick agent is asked again and the gateway writes its entry, although the brain also journals that run (BREC-B4). If wrong: the gateway needs to tell these apart, which the client does not let it do today
  - A7: a turn that ends before the quick agent has decided never asks the brain. If wrong: the brain works on a question nobody waits for
  - A8: the text spoken for a pending reply is its `spoken`, or its `text` when `spoken` is empty, as the task's section on the reply says (criterion 4). If wrong: a pending turn is silent or says too much

## Existing documents

- `docs/specs/voice-turn.spec.md`: the spoken turn, its 20 seconds and apology, wake word, what is remembered, logging and tracing; says nothing about a hand-over
- `docs/specs/text-agent.spec.md`: the quick agent's tools, instructions, turn and record; every requested tool returns its result to the model
- `docs/specs/brain-client.spec.md`: asking over the socket, `pending`, cancelling, the failure replies
- `docs/specs/brain.spec.md`: what a voice question gets (BRAIN-B16 to BRAIN-B23)
- `docs/specs/brain-limits.spec.md`: limits of a voice question
- `docs/specs/brain-records.spec.md`: model calls in replies, what the brain journals and traces itself
- `docs/specs/brain-service.spec.md`: the client loads no agent libraries (BSVC-B9)
- `docs/specs/question-journal.spec.md`: one entry for each spoken turn (JRN-B2) and for each question of the bot (JRN-B3)
- `docs/specs/conversation-memory.spec.md`: what an exchange and a conversation hold
- `docs/specs/voice-gateway.spec.md`: the gateway service, its memory limit and profile
- `docs/specs/agent-evaluation.spec.md`: AEV-B3 gives the evaluated agent the tools of `ask` and no other
- `docs/specs/evaluation.spec.md`: the case file and its kinds of expectation (EVAL-B2)
- `docs/specs/overview.spec.md`: the services and what the README explains
- `docs/adr/voice-connection-between-gateway-and-speaker.adr.md`: the events of a turn; no criterion contradicts it
- `docs/adr/cut-short-answers-are-remembered-whole.adr.md`: what a wake word leaves in the conversation; no criterion contradicts it
- `docs/adr/journal-as-files-in-the-shared-data-folder.adr.md`, `docs/adr/smart-agent-on-a-narrowed-deep-agents-harness.adr.md`: the journal's form and the brain's build; no criterion contradicts them

## Uncertainties

- U1 data: does the journal entry of a handed-over turn name a failure (stage and kind) when the brain's reply failed, including the case where the brain cannot be reached and the quick agent then answers? Shapes the journal behaviour and what the owner is told the next morning (TGB-B9). Route: owner
- U2 data: when the brain cannot be reached and the quick agent is asked again, does the turn's record say handed over and failed, although an answer was spoken? Shapes the record behaviour that later work reads. Route: owner
- U3 names: how does a case file say that a question is to be handed over or is not to be? The task names no field or kind, and the owner writes the golden cases with it. Shapes the case-file behaviour. Route: owner
- U4 failures: what happens when one model reply asks for `ask_smart_agent` together with other tools, or asks for it with arguments? Detail of the turn's end; AGT-B10 and AGT-B12 say how other tools are treated. Route: plan
- U5 limits: how much time is kept for speaking when the wait is cut, and what happens when nothing is left of the 20 seconds? Detail of criterion 6. Route: plan
- U6 terms: how is "pass or fail as before" (criterion 11) seen, when the real model now has one more tool in `homespeaker eval`? Detail: tests cannot call a model (the golden file and the checks stay unchanged; a real run is the owner's). Route: plan
- U7 scope: which files are "the documents that describe the speaker's answers" (criterion 12) beside the README? `docs/setup-guide.md` says the gateway does not ask the brain yet. Detail of the document change. Route: plan

## Gaps

- G1 spec update: a tool call that ends the quick agent's turn with no result back to the model and no second model call, and a program that adds its own tool and instruction line. Owner `docs/specs/text-agent.spec.md` (AGT-B5, AGT-B9 to AGT-B11, AGT-B14 state the general loop only). Searched `docs/specs/` for "hand", "smart agent": only the brain's side of voice questions. Findable
- G2 spec gap: handing a spoken question over: which tool and line the gateway offers, what the brain is asked with and how often, speaking its reply or pending sentence, the fallback without the tool, cancelling when the turn ends (the quick agent's turn today goes on after that, TURN-B21). Owner `docs/specs/voice-turn.spec.md`. Searched `docs/specs/voice-turn.spec.md` for "brain", "hand": nothing. Findable
- G3 spec update: speech said while an answer is awaited, "Let me check.", and its relation to the 20 seconds and the 12 second wait. `docs/specs/voice-turn.spec.md` (TURN-B7, TURN-B12) knows only the answer and the apology. Findable
- G4 spec update: which handed-over questions are remembered: answered, pending, failed, cancelled. `docs/specs/voice-turn.spec.md` (TURN-B31 to TURN-B33) covers a finished answer of the text agent only. Findable
- G5 spec update: the journal entry of a handed-over turn: both agents' calls, none for pending or cancelled, and the accepted loss of the quick agent's calls there. `docs/specs/question-journal.spec.md` (JRN-B2) says one entry for every turn that asked the agent. Findable
- G6 spec update: the turn's record says handed over, pending, failed, in no words of its own. `docs/specs/text-agent.spec.md` (AGT-B14) lists what a turn returns. Findable
- G7 spec update: an INFO line that a question was handed over, how long it took and how it ended. `docs/specs/voice-turn.spec.md` (TURN-B20) only forbids the words. Findable
- G8 spec update: the trace of a handed-over turn, which may hold no answer. `docs/specs/voice-turn.spec.md` (TURN-B21). Findable
- G9 spec update: the evaluation offers a stand-in tool that notes the hand-over and asks no brain. `docs/specs/agent-evaluation.spec.md` (AEV-B3) allows the tools of `ask` only. Findable
- G10 spec update: a case demands or forbids a hand-over and is refused when it demands both. `docs/specs/evaluation.spec.md` (EVAL-B2, EVAL-B3). Findable
- G11 spec gap: how the model is told to say units and temperatures below and at zero. Owner `docs/specs/text-agent.spec.md`. Searched `docs/specs/` for "minus", "degrees": no behaviour about the instruction. Findable
- G12 spec gap: the documents say what is handed over, where its text goes and what it costs. Owner `docs/specs/voice-turn.spec.md`. Searched `docs/specs/` for "README": trams, evaluations, weather sources and the home's position only. Findable
- G13 spec update: the gateway reaches the brain's socket, does not depend on the brain's service and starts without it. `docs/specs/voice-gateway.spec.md` (GATE-B14, GATE-B15) says nothing of the brain; `docker-compose.yml` already shares the socket's folder. Findable
- G14 spec update: the gateway loads only the brain's client and messages. `docs/specs/brain-service.spec.md`. Covered by BSVC-B9 and BSVC-AC6

## Owner decisions

- U1: Which failed replies of the brain does the gateway's journal entry record as a failure of the turn?
  - Options: a) those whose own sentence is spoken, and not a brain that cannot be reached, where the quick agent's answer counts as today; b) every failed reply, an unreachable brain included; c) none, the entry holds the calls only
  - Default: a
  - If wrong: the morning's error message misses questions the brain was not there for, or, on a home without the brain, reports every handed-over question
- U2: When the brain cannot be reached and the quick agent answers instead, what does the turn's record say?
  - Options: a) handed over and failed; b) handed over, not failed; c) neither, as a turn that was never handed over
  - Default: a
  - If wrong: the later list of questions nobody could answer lacks these, or holds questions that need no follow-up
- U3: How should a case in a case file demand or forbid a hand-over?
  - Options: a) an expectation of its own, `handed_over: true` or `handed_over: false`; b) `tool_call: ask_smart_agent` to demand and a new expectation `no_tool_call_of: ask_smart_agent` to forbid; c) a field of the case, `handed_over`, with `true` or `false`
  - Default: a
  - If wrong: the proposed cases and any the owner has added are rewritten and the format changes

## Route

- Deliver: code
- Route: discovery
