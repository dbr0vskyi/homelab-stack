# Triage: short-term-memory

## Task

`docs/tasks/short-term-memory.task.md`: give the speaker's agent a short memory of the latest questions and answers, so that follow-up questions can be answered, and let an evaluation case hold earlier exchanges.

The task also says, outside its criteria:

- The memory is a module of its own, `src/homespeaker/conversation.py`, with two types. `Exchange` has a `question` and an `answer`, both text (another program reads exactly these two names). `Conversation` keeps the latest exchanges in memory; the caller sets its quiet time, and tests replace its clock. A chat program will use it too, with one conversation for each chat.
- `agent.run_turn` gets one optional argument, `earlier: Sequence[Exchange] = ()`, the oldest first. The speaker's gateway has one conversation with a quiet time of 5 minutes. `homespeaker ask` and `homespeaker voice-check` have none.
- Other work changes `src/homespeaker/gateway/turn.py`, `service.py` and `control.py` at the same time: the change to `turn.py` and `service.py` stays small and `control.py` stays as it is.
- The cut-short answer is a decision to record. Proposal: it is remembered with its question, whole, once some of it has been played, because the user has heard part of it and may ask about it, and answers are two short sentences at most. An answer of which nothing was played is not remembered.
- Tests never touch the network, a sound device or a real model.
- The golden cases are the owner's: `evals/golden.yaml` and what it demands stay exactly as they are.

Measurements the documents are to quote, saying that they come from a try before the change was built (the run cannot call the real model; the operator measures the finished change). The try was 8 runs of each of 10 questions with an earlier exchange:

- Without a word about earlier answers in the instructions, 64 of 80 answers were right. The model apologised for earlier answers that it "did not check", also when asked for seven times six, because the tool calls of an earlier turn are not kept.
- With these two sentences in the instructions, 80 of 80 were right: "Use the earlier questions and answers only to understand a question that refers to them, such as "and the one after that?" or "what about line 4?". A question that names its own stop or line, or is about something else, stands on its own." and "Trams have left since an earlier answer, so call the tool again for every question about trams, and never repeat a time from an earlier answer." These two sentences are the starting point for the instructions.
- With 1 or 3 unrelated exchanges before the one that the question refers to, 80 of 80 were right; with 5 it was 77 and with 9 it was 78. The time did not change, and an exchange costs about 50 input tokens. So the conversation keeps 4 exchanges.

## Acceptance criteria

1. A turn that is given earlier exchanges sends them to the model before the question, as the user's questions and the agent's answers, the oldest first; a turn without them sends what it sends today.
2. On the speaker, a question asked within 5 minutes of the end of an answered turn is given that turn's question and answer; after 5 minutes without an answered turn it is given none.
3. At most the 4 latest exchanges are given.
4. A turn that failed, a turn in which nobody spoke or no words were heard, and an answer that says the agent could not finish are not remembered.
5. An answer that was cut short by a wake word is remembered with its question when some of it had been played, and not when none had.
6. The agent's instructions say that earlier exchanges serve only to understand a question that refers to them, that a question with its own stop or line or about something else stands on its own, and that the tool is called again for every question about trams, without repeating a time from an earlier answer.
7. A conversation exists in memory only: no file holds it, no log line above DEBUG quotes it, and printing an exchange or a conversation does not show what was said.
8. Two conversations share nothing, and a conversation can be emptied at once.
9. A case of a case file may list earlier exchanges, each with a question and an answer; `homespeaker eval` gives them to the agent's turn, a case without them runs as today, and a wrong format is refused like any other. `evals/README.md` explains the field with an example.
10. `evals/golden.yaml` is unchanged.

## Intent

- Goal: a person at the speaker can ask a follow-up such as "and the one after that?" or "what about line 4?" and get a right, freshly looked-up answer, without the memory spoiling questions that stand alone or keeping what was said
- In scope: the conversation module; earlier exchanges in the agent's turn and its instructions; one conversation in the speaker's gateway; earlier exchanges in case files and in `homespeaker eval`; the README of the evals; a decision record on the cut-short answer
- Out of scope: the chat program; memory for `homespeaker ask` or `voice-check`; memory kept over a restart of the gateway; a spoken or command-line way to forget; keeping the tool calls or tool results of earlier turns; adding or changing golden cases; a run against the real model; changes to `control.py`
- Assumptions:
  - A1: "sends what it sends today" (criterion 1) is about the messages of a model call; the instructions, which are one file sent on every call (AGT-B5), carry the new sentences with and without earlier exchanges. If wrong: the instructions have to be built per turn and AGT-B5 changes
  - A2: a trace keeps holding only the turn's own question and answer, not the earlier exchanges it was given. If wrong: the trace behaviours AGT-B15 and TURN-B21 and the tracing code change
  - A3: a `say` turn is no exchange: it adds nothing, empties nothing and does not restart the quiet time. If wrong: the rule of what the speaker remembers changes
  - A4: the conversation outlives a lost and remade connection to the device and ends only with the quiet time or the gateway process. If wrong: the gateway has to empty it on a loss
  - A5: the gateway has one conversation whatever `conversation_id` the device sends with a start request (`src/homespeaker/gateway/service.py`, `handle_start`). If wrong: memory is split by that id
  - A6: "emptied at once" (criterion 8) is an operation of the conversation itself; nothing on the speaker calls it in this task. If wrong: a command or a trigger is missing

## Existing documents

- `docs/specs/text-agent.spec.md`: covers the agent's turn, its instructions, tools and traces (AGT-B5 to AGT-B7, AGT-B14, AGT-B15, AGT-B34, AGT-B35); says nothing about earlier exchanges
- `docs/specs/voice-turn.spec.md`: covers the spoken turn, failures, interruption by a wake word (TURN-B12 to TURN-B15) and logging of transcripts (TURN-B20); says nothing about remembering a turn
- `docs/specs/evaluation.spec.md`: covers the case file, its refusal and the function under test (EVAL-B1, EVAL-B3, EVAL-B13, EVAL-B29); a case holds one question
- `docs/specs/agent-evaluation.spec.md`: covers `homespeaker eval`; a run is one turn with the case's question (AEV-B1), golden cases are the owner's (AEV-B16)
- `docs/specs/voice-gateway.spec.md`: covers the gateway program, lost connections (GATE-B8) and `say`; says nothing about memory between turns
- `docs/specs/speaker-voice.spec.md`: covers what the device does on a wake word during an answer (SPK-B9 to SPK-B11)
- `docs/adr/voice-connection-between-gateway-and-speaker.adr.md`: the messages between gateway and device (not read in this step)

## Uncertainties

- U1 terms: does an answer that a wake word cut short, and that is remembered, count as an "answered turn" (criterion 2), so that the 5 minutes start again at its end? Shapes when the conversation is forgotten. Route: owner
- U2 existing behaviour: how can the gateway tell that some of an answer "had been played" (criterion 5), when it paces the audio it sends and may know nothing of what the device played? Shapes what criterion 5 is measured by. Route: code
- U3 failures: is an answer of which some had been played remembered when the turn is cut short by something other than a wake word, such as a lost connection (GATE-B8)? Shapes which endings are remembered. Route: owner
- U4 names: what is the field of a case that lists the earlier exchanges called? Shapes the case file format that its behaviour names and that case authors write. Route: owner
- U5 limits: which moment of the next turn must fall within the 5 minutes: its wake word, the end of its speech or the agent call? Detail of the boundary. Route: plan
- U6 data: is an empty `earlier` list, or an exchange with an empty question or answer, accepted in a case file? Detail of the format. Route: plan
- U7 failures: how is "an answer that says the agent could not finish" recognised, as a turn's result carries only its text (`src/homespeaker/agent.py`, `COULD_NOT_FINISH`)? Detail of the implementation. Route: plan
- U8 names: what are the operations of `Conversation` (add, read, empty, clock) called? Detail, as the task fixes only the type and field names. Route: plan
- U9 dependencies: how does the evaluation harness, which knows nothing of the agent, pass earlier exchanges to the function under test, and does the script in `evals/README.md` that takes only a question change with it? Detail of the harness interface. Route: plan

## Gaps

- G1 spec gap: an agent turn given earlier exchanges. Owner `docs/specs/text-agent.spec.md`. Searched `docs/specs/` for "earlier", "exchange", "conversation", "follow-up": only comparisons of reports and unrelated uses. Findable
- G2 spec update: what the instructions say about earlier exchanges and repeated tram times. Owner `docs/specs/text-agent.spec.md`, whose instruction behaviours (AGT-B6, AGT-B7, AGT-B34) say nothing of it. Findable
- G3 spec gap: a short-term conversation memory: the latest 4 exchanges, a quiet time set by the caller, memory only, nothing shown when printed, conversations independent and emptiable. No spec owns it (a new capability, such as conversation memory). Searched the capability list and `docs/specs/` for "memory", "conversation", "exchange": only process memory limits. Findable
- G4 spec gap: the spoken turn gives the agent the conversation and decides which turns are remembered, with a quiet time of 5 minutes. Owner `docs/specs/voice-turn.spec.md`. Searched it for "earlier", "remember", "conversation": nothing. Findable
- G5 existing behaviour: answers are logged at DEBUG only (`src/homespeaker/gateway/turn.py` line 371, `say.py` line 110); TURN-B20 states this for transcripts only, and criterion 7 needs it for what a conversation holds. Owner `docs/specs/voice-turn.spec.md`. Findable
- G6 decision needed: the record of why a cut-short answer is remembered whole once some of it was played. Searched `docs/adr/` for "conversation", "interrupt", "cut short", "earlier": nothing on it. The task gives the proposal and criterion 5 fixes the outcome. Findable
- G7 spec update: a case of a case file may list earlier exchanges, a wrong format is refused, the function under test receives them and the page on adding a case explains the field. Owner `docs/specs/evaluation.spec.md` (EVAL-B1, EVAL-B3, EVAL-B13, EVAL-B29 know only a question). Findable
- G8 spec update: `homespeaker eval` gives a case's earlier exchanges to the agent's turn. Owner `docs/specs/agent-evaluation.spec.md` (AEV-B1 gives a turn the question only). Findable

## Owner decisions

- U1: When a wake word cuts an answer short and it is remembered, do the 5 minutes before the conversation is forgotten start again from that moment?
  - Options: a) yes, every remembered exchange restarts the 5 minutes; b) no, only an answer played to its end restarts them
  - Default: a
  - If wrong: after interrupted answers, earlier exchanges are kept up to some minutes longer than wanted; one rule and its test change
- U3: If the connection to the speaker is lost after part of an answer was played, is that question and answer remembered?
  - Options: a) no, of the cut-short turns only those cut by a wake word are remembered; b) yes, the same as for a wake word
  - Default: a
  - If wrong: a follow-up to an answer half heard before a connection loss is not understood and has to be asked in full
- U4: What should the field of an evaluation case that lists the earlier exchanges be called?
  - Options: a) `earlier`, as the argument of the agent's turn; b) `history`; c) `exchanges`
  - Default: a
  - If wrong: case files and `evals/README.md` have to be renamed before more cases use the field

## Route

- Deliver: code
- Route: discovery
