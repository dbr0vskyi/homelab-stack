# Hand-off: joined-traces

## Problem

A spoken question that is handed to the brain leaves two traces in Phoenix, and nothing groups the turns of one spoken conversation. The specs now say that the brain's run joins the turn's trace below the entry of the hand-over, that a spoken conversation is one session with the brain's part in it, and that either program works with the other's older version.

## Gaps closed

- G1: `docs/specs/agent-traces.spec.md` (TRACE-B6), with what the gateway gives the brain in `docs/specs/voice-hand-over.spec.md` (HAND-B25). Other runs stay traces of their own (BREC-B5), each call is costed once (TRACE-B7), and a follow-up turn not meant for the speaker is FUP-B14, unchanged.
- G2: `docs/specs/agent-traces.spec.md` (TRACE-B8 to TRACE-B13), with `docs/specs/voice-hand-over.spec.md` (HAND-B26). The quiet time of TURN-B30 is linked, and `voice-turn.spec.md` is unchanged.
- G3: `docs/specs/brain-client.spec.md` (BASK-B1)
- G4: `docs/specs/brain-client.spec.md` (BASK-B19, BASK-B20), extracted from the code
- G5: `docs/specs/brain-records.spec.md` (BREC-B5, BREC-B33, BREC-AC4, BREC-AC26). BREC-AC10 still holds and is unchanged: only a message of Telegram starts a background task, and it comes with no trace context.
- G6: `docs/specs/voice-hand-over.spec.md` (HAND-B21, HAND-AC17, HAND-B25, HAND-B26). HAND-B7 and HAND-AC4 are unchanged: what they list is still given.
- G7: `docs/specs/agent-traces.spec.md` (TRACE-B7, TRACE-AC7). TRACE-B4 is unchanged.
- G8: `docs/research/phoenix-traces-in-parts-and-sessions.rsrch.md`

Criteria that need no new behaviour: criterion 4 is FUP-B14 (see U7 under Left to the plan); criterion 8 is AGT-B18, AGT-B19, AGT-B25, TURN-B38, BREC-B22, BREC-B23 and TRACE-B5; criterion 11 is `make check`.

## Uncertainties closed

- U1: Answered: Phoenix stores a span whose parent has not arrived and hangs it below the parent once that is stored; one whose parent never arrives stays a top-level entry of its trace, drawn as a root with no mark (`docs/research/phoenix-traces-in-parts-and-sessions.rsrch.md`, F1 and F3; read, nothing run).
- U2: Answered: one span with `session.id` puts its whole trace in that session, and the first name stored wins, so no particular entry is needed; the brain's part names it too, so that it is in the session when the turn's part is never stored (same note, F4; TRACE-B8 to TRACE-B10).
- U3: Assumed: a turn that starts with nothing remembered always begins a new session, option a, the note's default (TRACE-B9). If wrong: a failed or unfinished first turn stands alone in a session of its own, apart from the retry that follows it.
- U4: Assumed: the brain leaves out a session name that is not of the form the gateway makes, option a, the note's default (BREC-B33). If wrong: a caller that names sessions another way has its runs traced outside any session.

## Changed documents

- `docs/specs/agent-traces.spec.md`: Purpose with the terms, TRACE-B6 to TRACE-B13, TRACE-AC6 to TRACE-AC12, `Depends on` and `Does not own`
- `docs/specs/brain-records.spec.md`: BREC-B5 reworded and renamed, BREC-B33 and BREC-AC26 new, BREC-AC4 reworded, `Depends on` and `Does not own`
- `docs/specs/brain-client.spec.md`: BASK-B1 reworded, BASK-B19 and BASK-B20 new, BASK-AC1 reworded, BASK-AC16 and BASK-AC17 new, `Depends on` and `Does not own`
- `docs/specs/voice-hand-over.spec.md`: HAND-B21 renamed with its scenarios, HAND-AC17 reworded, HAND-B25, HAND-B26, HAND-AC20 and HAND-AC21 new, `Depends on`
- `docs/research/phoenix-traces-in-parts-and-sessions.rsrch.md`: new

## Decisions

- U3: default taken a
- U4: default taken a
- The run lies below the entry of the call that handed the question over, the first choice of criterion 1: the gateway can choose that entry's id before it asks, so the fallback to the turn's own entry is not used (triage assumption A1).
- A trace context is a version `00` W3C `traceparent`, the way the task suggests.
- A session name is 32 lower case hexadecimal digits. The brain checks exactly that form (U4).

## Inferred behaviours

- TRACE-B11: triage assumption A3 and "a session for Telegram chats" under its `Out of scope` (`docs/tasks/joined-traces.triage.md`); no criterion says that other traces hold no session.
- BASK-B19: read in `src/homespeaker/brain/messages.py` (lines 27-36 and 60-80): no configuration forbids extra values, and pydantic ignores them by default (https://pydantic.dev/docs/validation/latest/api/pydantic/config/). No test sends one.
- BASK-B20: read in `src/homespeaker/brain/messages.py` (lines 27-36 and 64-68): every value of a request but the message's text, conversation and source has a default. No test sends a line that lacks one.

## Open questions

- None

## Left to the plan

- U5: whether the gateway gives a trace context and a session name when its own trace will not be sent (no `PHOENIX_API_KEY` in the gateway, or a gateway stopped before the turn is settled). HAND-B25 and HAND-B26 speak only of a gateway that has the key. A part whose parent never arrives shows as a root (research F3).
- U6: the new values must be typed so that a value of any JSON kind leaves the request readable (BREC-B33). Today the whole line is validated at once, a failed validation gets no reply (`src/homespeaker/brain/server.py`, lines 47-67), and the gateway then takes the brain for unreachable and asks the text agent again (`src/homespeaker/gateway/hand_over.py`, lines 94-102).
- U7: in a follow-up turn whose brain connection breaks or is cut by a stop, the brain may have sent the run's trace before the gateway judges the turn from the text agent's second answer (`src/homespeaker/gateway/turn.py`, lines 340-346). Were that answer the word of silence, FUP-B14 would not hold for the run's part. The second asking is not told that the message was heard without the wake word (FUP-B9), and only that instruction names the word (`src/homespeaker/agent.py`, lines 41-53). Counting such a turn as meant would change what `follow-up-turn.spec.md` calls meant, so that spec changes first.
- U8: the entry of the hand-over call and the turn's entry end before a pending or slow run does. The "latest end" of AGT-AC46 is that of the turn's own entries, which keep their times.
- A trace context carries a flag that says whether the trace is recorded. The library's default sampler follows the parent's flag (`parentbased_always_on`, https://opentelemetry-python.readthedocs.io/en/latest/sdk/trace.sampling.html), so a run below a context that says it is not recorded would be dropped, against TRACE-B6 and BREC-B5. The gateway's context must say recorded, and the brain must not drop a run for that flag.
- The run's own entry and the turn's are both named `turn` today (`src/homespeaker/tracing.py`, lines 297-299); no spec names either, and a joined trace would hold two.
- A turn can hold several calls of `ask_smart_agent` (a failed one and then one that hands over, or two in one reply); the run goes below one that handed the question over (HAND-B25).
- A turn's session must follow the exchanges that the turn was given, read once at its start (`src/homespeaker/gateway/turn.py`, lines 161-163), not a later reading: the conversation forgets only when it is read and gives no sign (`src/homespeaker/conversation.py`, lines 44-55). A turn can also start while the one before it is still being ended (`src/homespeaker/gateway/service.py`, lines 235-241).
- No run starts when the brain already works on two voice questions (`src/homespeaker/brain/service.py`, lines 247-248) or is stopping (lines 244-245), so there is nothing to join.
- A gateway stopped or a brain killed between the two sendings, or a Phoenix that refuses one part (507, 503), leaves one part alone; neither program sends twice (`src/homespeaker/tracing.py`, lines 191-213). Research F3 and F5 say how it shows.
- The other callers of the trace sending, `ask`, `voice-check` and `eval`, must get no session (TRACE-B11).
- A request whose line is longer than the socket's 4 MiB, or that is not JSON, is not read at all, whatever holds it (`src/homespeaker/brain/client.py`, line 31).

## Reach

- `src/homespeaker/tracing.py` (lines 113-188 and 250-391): builds and sends both programs' entries; every root starts from an empty context, ids are made when the spans are built, and no `session.id` is set
- `src/homespeaker/brain/messages.py` (lines 27-36 and 60-80): `Incoming`, `Request` and how a line is read
- `src/homespeaker/brain/server.py` (lines 47-67): a request that fails validation gets no reply
- `src/homespeaker/brain/client.py` (lines 39-71): passes `Incoming` on; any read failure is an unreachable brain
- `src/homespeaker/brain/service.py` (lines 370-384): a background task builds an `Incoming` of its own, with nothing of the chat's but the task text
- `src/homespeaker/gateway/service.py` (lines 57-59, 89-105 and 243-247): the device's one conversation, and `settle` after each turn
- `src/homespeaker/telegram/bot.py` (line 121): builds an `Incoming` with neither value
- `src/homespeaker/voice/check.py` (line 102): calls `send_trace`
- `src/homespeaker/cli.py` (line 89): calls `send_trace`
- `src/homespeaker/agent_evaluation.py` (lines 62-64): calls `send_trace`
- `tests/test_gateway_hand_over.py` (lines 195-212): compares the whole `Incoming` for equality

## Reading list

- `docs/specs/agent-traces.spec.md` (Purpose, TRACE-B6 to TRACE-B13, TRACE-AC6 to TRACE-AC12): the terms, the joining, the sessions and the cost
- `docs/specs/voice-hand-over.spec.md` (HAND-B21, HAND-B25, HAND-B26, HAND-AC17, HAND-AC20, HAND-AC21): the gateway's share
- `docs/specs/brain-records.spec.md` (BREC-B5, BREC-B33, BREC-AC4, BREC-AC26): the brain's share and its check
- `docs/specs/brain-client.spec.md` (BASK-B1, BASK-B19, BASK-B20): what is passed and what older programs do with it
- `docs/research/phoenix-traces-in-parts-and-sessions.rsrch.md` (F1 to F5): how Phoenix puts the parts together
- `docs/specs/follow-up-turn.spec.md` (Purpose, FUP-B9, FUP-B14): what counts as meant for the speaker, which U7 turns on
- `src/homespeaker/tracing.py` (lines 113-189 and 250-391): where both roots and the tool entries are built, and where ids and `session.id` would be set
- `src/homespeaker/gateway/turn.py` (lines 151-172, 259-294 and 340-346): the earlier exchanges read at the start, the turn's sending and the follow-up judgement
- `src/homespeaker/gateway/hand_over.py` (lines 53-108 and 111-131): where the brain is asked, before the turn's trace exists, and where the second asking joins the turn
- `src/homespeaker/gateway/service.py` (lines 89-105 and 124-155): where the device's conversation is made and each turn starts
- `src/homespeaker/brain/messages.py` (lines 27-36 and 60-80): where the two optional values go
- `src/homespeaker/brain/service.py` (lines 239-266, 370-384 and 719-746): where a request becomes a run and where the run is traced
- `tests/test_gateway_hand_over.py` (lines 144-149, 195-212 and 652-704): the exporter fixture, the equality of `Incoming` and the trace tests
- `tests/test_tracing.py` (lines 102-160 and 361-437): the helpers and the tests of a turn's and a run's trace
