# Triage: joined-traces

## Task

Source: `docs/tasks/joined-traces.task.md`. Join the two traces of a handed-over spoken question (the gateway's turn and the brain's run) into one, and group the traces of one spoken conversation into one Phoenix session.

## Acceptance criteria

1. A spoken question that is handed over is one trace: the brain's run, with everything in it, lies below the turn's entry for the hand-over, or below the turn's own entry where that entry cannot be known in time.
2. This also holds when the brain answers later by Telegram (a pending reply), when it fails and when the question is cancelled, in whichever order the two programs send their parts.
3. A question that is not handed over, a message of Telegram, a question of the terminal and a background task are traces of their own, as before.
4. A follow-up turn that was not meant for the speaker still leaves nothing in Phoenix (FUP-B14), from either program.
5. The turns of one spoken conversation, with the follow-ups meant for the speaker, are one session in Phoenix, and the brain's part of a handed-over question is in the same session. A new conversation, after the quiet time after which the speaker forgets what was said, is a new session.
6. The session's name is random. It is made from no name, chat, account, device or time, and is in no log line above DEBUG.
7. What the turn's own entry says of its cost counts each model call once over the whole trace: the turn's entry its own calls and the run's entry the run's. The spec says so.
8. With no `PHOENIX_API_KEY`, or with a Phoenix that is down, slow or refuses the key, answers, their time and the hand-over are as before.
9. What the brain gets from its caller as a trace context is checked: a malformed one is left out and the run is traced as its own trace; it never fails a run.
10. An older gateway works with a newer brain and the other way round: the question is answered and traced as today.
11. `make check` passes.

## Intent

- Goal: the owner reads in Phoenix, in one place, what a spoken question cost and did, also what the brain did for it, and reads the turns of one spoken conversation together.
- In scope: joining the brain's run of a handed-over question to the turn's trace; a random session name for spoken conversations on the turns' traces and on the brain's part; checking what the brain gets from its caller; either program working with the other's older version; the specs that state these.
- Out of scope: joining or grouping Telegram messages, terminal questions, background tasks or evaluations; a session for Telegram chats; a change of what the brain journals, what a reply holds or what either agent is told; a change of the times that existing entries show; new Phoenix settings or a new Phoenix version; regrouping traces already stored.
- Assumptions:
  - A1: "the turn's entry for the hand-over" is the entry of the `ask_smart_agent` tool call in the turn's trace (AGT-B17). If wrong: the brain's run is put below another entry and the behaviour that names the place is rewritten.
  - A2: a new conversation begins only when the speaker has forgotten what was said (TURN-B30, CONV-B3) or the gateway has restarted (CONV-B6). A wake word and words of ending (FUP-B7), which clear nothing today, do not begin one. If wrong: the session boundary follows other events and its behaviour is rewritten.
  - A3: `voice-check`, `homespeaker ask` and `say` belong to no spoken conversation and get no session. If wrong: their traces need a session name too.
  - A4: "traced as today" in criterion 10 means that with one program old the turn and the run are two traces as now; a newer gateway may still give its own turns a session. If wrong: the gateway must learn the brain's version before it adds a session.
  - A5: the session name goes to the brain as an optional part of `Incoming`, beside the trace context, and an older brain ignores fields it does not know. If wrong: a newer gateway's question fails at an older brain and criterion 10 needs another way of passing them.

## Existing documents

- `docs/specs/agent-traces.spec.md`: what holds for every trace of a turn and a run (source, cached tokens, searches, cost TRACE-B4, a trace that cannot be built); says nothing about joining or sessions
- `docs/specs/voice-hand-over.spec.md`: asking the brain (HAND-B7), cancelling (HAND-B17, HAND-B18), what the gateway gives its trace (HAND-B21, HAND-AC17)
- `docs/specs/brain-records.spec.md`: each run is one trace (BREC-B5), its entries, the run's entry, the conversation's name written nowhere (BREC-B8), no reply waits for a trace (BREC-B23)
- `docs/specs/brain-client.spec.md`: what the client passes to the brain (BASK-B1), pending, cancelled and failed replies; says nothing about unknown fields
- `docs/specs/voice-turn.spec.md`: when a spoken turn is traced (TURN-B21, TURN-B22, TURN-B38) and the device's one conversation with a quiet time of 5 minutes (TURN-B30)
- `docs/specs/conversation-memory.spec.md`: the quiet time counts from the last exchange added (CONV-B3); a conversation has no name
- `docs/specs/follow-up-turn.spec.md`: a follow-up turn not meant for the speaker is not traced (FUP-B14)
- `docs/specs/text-agent.spec.md`: the turn's trace, its entries, kinds and times (AGT-B15, AGT-B17, AGT-B46), waiting for Phoenix (AGT-B25)
- `docs/adr/phoenix-replaces-langfuse.adr.md`: traces are kept in Phoenix; no criterion contradicts it
- `docs/research/phoenix-limits-keys-and-cost.rsrch.md`: Phoenix's limits, keys and cost; nothing on sessions or on entries that arrive before the one above them

## Uncertainties

- U1 existing behaviour: how does Phoenix show a trace whose lower entries arrive before the entry above them, or whose upper entry never arrives (the turn's trace lost or refused)? Shapes what can be promised for a pending, cancelled or undelivered part (criteria 1 and 2). Route: source
- U2 dependencies: which entries of a trace must carry `session.id` for Phoenix 23.2.0 to put the whole trace in that session, also when the brain's part arrives first? Shapes whether the run's entry, and each program's part, has to say the session. Route: source
- U3 life cycle: when does a new session begin while nothing is remembered, for example after a first turn that failed or ended unfinished, since the quiet time counts only from a remembered exchange (CONV-B3)? Shapes the behaviour of the session boundary (criterion 5). Route: owner
- U4 failures: is a session name that the brain gets from its caller checked like the trace context, or put on the run's trace as given? Criterion 9 names the trace context only. Shapes what the brain writes into Phoenix from outside input. Route: owner
- U5 failures: does the gateway still give the brain a trace context when its own trace will not be sent (no `PHOENIX_API_KEY` in the gateway but one in the brain, or a gateway stopped before the turn is settled)? Detail of a setup that shares one `.env`; the run then lies below an entry that never arrives. Route: plan
- U6 failures: a value of the wrong JSON type in the new fields must not make the whole request unreadable (criterion 9), and `Incoming` is checked as a whole by pydantic today. Detail of how the fields are typed and checked. Route: plan
- U7 failures: a follow-up question whose brain connection breaks is asked of the text agent again, and the gateway then judges from that second answer whether the turn was meant; if it were the word of silence, the brain's part could be sent while the turn's is not (criterion 4). Detail of one rare path. Route: plan
- U8 limits: the hand-over tool call's entry and the turn's entry end before a pending or slow run does, so a lower entry outlasts the one above it. Detail of how the trace looks; no criterion asks for other times. Route: plan

## Gaps

- G1 spec gap: joining a run to the trace of the turn that handed its question over (the run's entries below the hand-over's entry, also pending, failed and cancelled; other runs stay their own traces; each model call costed once; nothing for a follow-up not meant). Owner: `docs/specs/agent-traces.spec.md`. Searched `docs/specs/` and `src/` for "traceparent", "trace context": nothing. Findable
- G2 spec gap: the session of a spoken conversation in traces (random name, in no log above DEBUG, the brain's part in it, a new one after the quiet time). Owner: `docs/specs/agent-traces.spec.md`, with the conversation and its quiet time in `docs/specs/voice-turn.spec.md` (TURN-B30). Searched `docs/specs/` and `src/` for "session.id", "SessionAttributes": nothing. Findable
- G3 spec update: what the client passes to the brain. BASK-B1 lists `text`, `conversation`, `source` and `earlier`, with no trace context or session, both optional for an older program. `docs/specs/brain-client.spec.md`. Findable
- G4 existing behaviour: the brain ignores a field of a request that it does not know, and takes a missing optional field as its default (`src/homespeaker/brain/messages.py`, no configuration that forbids extra fields); criterion 10 rests on it. Owner: `docs/specs/brain-client.spec.md`. Searched `docs/specs/brain-client.spec.md` for "unknown", "older": nothing. Findable
- G5 spec update: each run is one trace of its own (BREC-B5, BREC-AC4, BREC-AC10), which no longer holds for the run of a handed-over question; also the brain's check of a malformed trace context, which never fails a run. `docs/specs/brain-records.spec.md`. Findable
- G6 spec update: the trace of a handed-over turn "holds the text agent's work only" (HAND-B21, HAND-AC17), while the joined trace also holds the brain's run with its answer (BREC-B29); what the gateway itself gives the trace stays. Also what the gateway gives the brain (HAND-B7, HAND-AC4). `docs/specs/voice-hand-over.spec.md`. Findable
- G7 spec update: the cost on a turn's own entry counts the turn's calls only and the run's entry the run's, so that each call is counted once over a joined trace. TRACE-B4 states the cost of each own entry but not of a joined trace; `src/homespeaker/gateway/turn.py` already leaves the reply's calls out of the trace. `docs/specs/agent-traces.spec.md`. Findable
- G8 research needed: how Phoenix 23.2.0 puts together a trace whose parts two programs send in either order, and how it reads `session.id` (U1, U2). Owner: `docs/specs/agent-traces.spec.md`, note in `docs/research/`. Searched `docs/research/` for "session", "parent", "orphan": nothing that answers it. Findable

## Owner decisions

- U3: When the speaker remembers nothing (for example after a first turn that failed), does the next turn start a new session?
  - Options: a) yes, a turn that starts with nothing remembered always begins a new session; b) no, the session lasts until 5 minutes after the last traced turn, remembered or not
  - Default: a
  - If wrong: a failed or unfinished first turn stands alone in a session of its own, apart from the retry that follows it
- U4: Should the brain check the session name it gets from its caller, as it checks the trace context?
  - Options: a) yes, a name that is not of the form the gateway makes is left out and the run is traced without it; b) no, any text is put on the trace with keys masked
  - Default: a
  - If wrong: a caller that names sessions another way has its runs traced outside any session

## Route

- Deliver: code
- Route: discovery
