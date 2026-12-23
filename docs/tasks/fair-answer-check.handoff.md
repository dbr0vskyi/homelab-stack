# Hand-off: fair-answer-check

## Problem

The check of an answer gets no tool call of the smart agent and no previous exchange of a Telegram chat, and cannot tell "no tool was used" from "nobody said which", so well answered questions are kept as cases. The brain's reply is to carry both, within the client's line limit and readable across versions; the programs give them to the check, which is told how to judge with them.

## Gaps closed

- G1: `docs/specs/brain-records.spec.md` (BREC-B2, BREC-B33, BREC-B35, BREC-B37)
- G2: `docs/specs/brain-client.spec.md` (BASK-B19), with BREC-B33 and BREC-B37 for calls that are left out
- G3: `docs/specs/brain-client.spec.md` (BASK-B20)
- G4: `docs/specs/brain.spec.md` (BRAIN-B35); its texts are cut and masked by BREC-B35 and BREC-B36
- G5: `docs/specs/brain.spec.md` (BRAIN-B34, BRAIN-B35). What else the memory holds is already stated: BRAIN-B5, BRAIN-B11, BRAIN-B15, BRAIN-B24, REM-B9, BTASK-B17
- G6: `docs/specs/brain-records.spec.md` (BREC-B16 now for replies too, BREC-B33, BREC-B34, BREC-B36)
- G7: `docs/specs/case-check.spec.md` (CASE-B7, CHK-B1, CHK-B2, CHK-B3, CHK-B4), `docs/specs/question-cases.spec.md` (CASE-B20)
- G8: `docs/specs/case-check.spec.md` (CHK-B5, CASE-B35), `docs/specs/question-cases.spec.md` (CASE-B22, CASE-B38)
- G9: `docs/specs/case-check.spec.md` (CASE-B8, CHK-B6)
- G10: `docs/specs/question-cases.spec.md` (CASE-B24, CASE-AC21)
- G11: `docs/specs/case-check-evaluation.spec.md` (CEV-B3, CEV-B6)
- G12: `docs/specs/question-journal.spec.md` (JRN-B1, JRN-AC1) already states it; unchanged
- G13: `docs/specs/telegram-bot.spec.md` (TGB-B26, TGB-AC25) already states it; unchanged
- G14: `docs/specs/question-cases.spec.md` (CASE-B31, CASE-AC27) already states it

## Uncertainties closed

- U1: Assumed: a, the default, which the operator of this run confirmed. A reply that does not say that it holds every tool call leaves the tools unknown, and a current brain says so also when there are none (BREC-B37, CHK-B5, CASE-B38). If wrong: the reply needs one more way to say "none" that nobody needed
- U2: Assumed: a, the default, which the operator of this run confirmed. A background task's check gets no previous exchange (CHK-B4). If wrong: a task's answer is judged without the chat, and the exchange has to be kept with the task's note later

## Changed documents

- `docs/specs/case-check.spec.md`: new. What a check is given and told, split from `question-cases.spec.md`
- `docs/specs/question-cases.spec.md`: CASE-B20, B22, B24, the new CASE-B38 and their criteria; CASE-B7, B8, B30, B35, B36 and B37 moved out with their ids
- `docs/specs/brain-records.spec.md`: BREC-B2 and B16 changed, BREC-B33 to B37 new
- `docs/specs/brain-client.spec.md`: BASK-B19 and B20 new
- `docs/specs/brain.spec.md`: BRAIN-B34 and B35 new
- `docs/specs/case-check-evaluation.spec.md`: CEV-B3 changed, CEV-B6 new
- `docs/specs/overview.spec.md`: names `case-check.spec.md`

## Decisions

- U1: default taken a. The tools are unknown where a reply does not say that it holds every call, and a current brain says so when its run used none
- U2: default taken a. A background task's check gets nothing of its chat
- `question-cases.spec.md` was about 29 KB of its 30 KB, so what a check is given and told now has a spec of its own
- The triage note's assumptions A1 to A6 are written as they stand (BRAIN-B35; BREC-B33 and CASE-B38; CHK-B2; CASE-B22; CEV-B3; CASE-B8). A7 writes no behaviour

## Inferred behaviours

- BRAIN-B34: read in `src/homespeaker/brain/assistant.py` (lines 258 and 339-342); no test pins it. Written because criterion 2's exchange is told without that time (A1)
- BREC-B34: "no result" tested for the trace in `tests/test_brain_records.py` (lines 1201-1235); "not run" read in `src/homespeaker/brain/recorder.py` (lines 90-104) and `src/homespeaker/brain/limits.py` (lines 495-523), a refused call's place in the record tested in `tests/test_brain_limits.py` (lines 278-291)
- BREC-B16, the part about a reply: tested for the trace in `tests/test_brain_records.py` (lines 1027-1050); read in `src/homespeaker/brain/recorder.py` (lines 264-276)
- BREC-B36: tool calls are masked today (`src/homespeaker/brain/recorder.py` lines 250-261, read); for memory texts, the operator's ruling that the memory holds them unmasked
- BREC-B2, the part about tool calls: assumption A2; the pending reply is built in `src/homespeaker/brain/service.py` (line 261)

## Open questions

- None

## Left to the plan

- Run constraint from the operator: others are changing `src/homespeaker/brain/client.py`, `brain/assistant.py` and `brain/limits.py`, so leave them; read the memory through `Assistant.memory_before` and import what is needed; put new code in `brain/messages.py`, `brain/recorder.py`, `brain/service.py` or a new module; in `telegram/bot.py` change only what passes the two fields on (someone else is changing a link-preview line there). Only where a criterion cannot be met otherwise may one of the three change, in the fewest lines, and the hand-off of that step says why
- Fact from the operator, read in deepagents 0.7.55 outside this workspace: shortening a chat leaves `state["messages"]` intact (the summary sits in a private `_summarization_event` and only builds the request), so `memory_before(thread).values["messages"]` still holds the real questions and answers
- The memory holds the model's own texts, before `redact`: mask them before they go into a reply (BREC-B36)
- U3: the fixed number or numbers at which arguments, results and exchange texts are cut (BREC-B35)
- U4: how a reply is kept within `LINE_BYTES` when per-text cuts do not suffice (BASK-B19). A reply that leaves a call out must not say that it holds every one (BREC-B37). `server.py` writes a reply with no size check today
- U5: mask before cutting, so that no part of a key survives a cut (BREC-B36). The recorder masks argument values and output, not names or argument keys; the trace masks the name too (`tracing.py` line 312)
- U6, criterion 6: the operator measures and no test proves it (A7). The report lists misses, wrongly found cases and wrong abilities (CEV-B4)
- The mark that says a reply holds every call should read as "not all" when absent, so that an older brain's reply and one the client makes itself are unknown (BASK-B8, CHK-B5)
- BASK-B20: the adapters set no `extra` (`messages.py` lines 71-72), and pydantic's default is to ignore unknown keys (https://pydantic.dev/docs/validation/latest/api/pydantic/config/; version 2.14.4 in `uv.lock`). No test reads a reply with an unknown key or without a field: write both
- The check gets a tool's name and result only (`check.py` line 65). Whether the arguments, which the reply carries, also reach the model is open
- A search's or a page read's result holds titles and addresses only (BREC-B16), so the instructions must not take a result that does not show the answer as one that contradicts it (CASE-B8, CHK-B6)
- The instructions' rule that the input is data (`instructions.md` lines 60-63) has no behaviour in a spec; keep it, as web titles and more chat text now reach the check
- Which cause the model gives an answer that a tool result contradicts: `instructions.md` lines 27-31 describes causes for the other ways only
- Telling a message sent unasked from an answer: reminders and task results are AI messages with no `stop_reason` (`assistant.py` lines 298-309) and follow the last answer directly, so the walk of `_answer` (lines 442-458) cannot be reused as it is; the unfinished note has none either (lines 315-329); a paused turn is several replies in a row; after a crash the memory can end in a question with no answer or a tool call with no result (then no exchange)
- The exchange's question is told without the prefix `[%A, %d %B %Y, %H:%M] ` (`assistant.py` lines 339-342); exchanges passed in `Incoming.earlier` are stored without it (lines 276-278)
- The late result of a text message must take its exchange from the snapshot read before the run (`service.py` lines 300-315), which `_finish` and `_note_run` do not get today; memory read at noting time would hold the run's own messages
- Replies of ended runs are also built outside `_reply`: the voice "too late" reply (`service.py` lines 268-279), the stop-cut voice reply (BASK-B17) and the busy reply, which has no run (lines 247-248)
- A task's tool calls live only in memory (`service.py` lines 163-164, 527-530): after a restart `note_late_result` must be told that they are not all, not given an empty tuple (CASE-B20, CASE-B35)
- The brain's own notes take the run's calls uncut (`service.py` lines 475 and 676). Criteria 1 and 2 speak of the reply; whether these, and a late result's exchange, are cut and masked too is the plan's
- An older brain's reply brings no previous exchange: the check then gets none, with no mark, as no criterion asks for one
- A message that is not text asked no agent, so its line keeps `none` (`notes.py` lines 80-90)
- `homespeaker think` gets the new parts too and prints the text only (`cli.py` lines 221-227); the chat likewise gets the reply's text only (TGB-B25). A test should show that nothing else is sent
- A check's one-sentence explanation is kept in a case and could quote the previous exchange or a result; cases stay in the data folder (STORE-B1) and issues hold fixed words only (ISS-B8)
- Memory written before the change has the same form, so there is nothing to migrate
- Tests that pin today's output: `tests/test_unanswered_telegram.py` (lines 144, 158, 229-233, 279), `tests/test_brain_noting.py` (lines 524-556, "tools" empty after a restart) and fake brain replies in bot and gateway tests, which must say that they hold every call where a line should say `none`
- `tests/test_unanswered_eval.py` (lines 38-45) fixes the set of case kinds, so new cases take existing `kind` values unless it changes; lines 113-124 fix the JSON of a check call
- Criterion 5 also says that no existing expected verdict changes; the new cases use made-up text only, and `evals/README.md` documents the mark for unknown tool calls

## Reach

- `src/homespeaker/brain/server.py` (lines 56-75): reads a request at the line limit and writes the reply without a size check
- `src/homespeaker/brain/service.py` (lines 247-316, 464-561, 667-707): builds replies, reads the memory before a text run, keeps a task's tool calls and notes late results
- `src/homespeaker/brain/recorder.py` (lines 90-104, 194-277): the run's tool calls, refused and unfinished ones, addresses of web results, masking
- `src/homespeaker/brain/limits.py` (lines 495-523): records refused calls; not to be changed
- `src/homespeaker/tracing.py` (lines 312-323): masks the same tool calls again for a trace
- `src/homespeaker/unanswered/notes.py` (lines 31-46, 92-117, 192-205, 257-262, 278-305): `Question`, the check call, the line and `note_late_result`
- `src/homespeaker/unanswered/check.py` (lines 47-77): builds the JSON that the model gets, also for the evaluation
- `src/homespeaker/unanswered/evaluation.py` (lines 40-66, 126-141): the format of a check case and its call of the check
- `src/homespeaker/gateway/hand_over.py` (lines 53-70, 111-155): asks the brain and gives the check its calls
- `src/homespeaker/gateway/turn.py` (lines 296-338): builds the gateway's `Question`
- `src/homespeaker/cli.py` (lines 221-227): reads a reply for `think`

## Reading list

- `docs/specs/case-check.spec.md` (CASE-B7, CASE-B8, CASE-B35, CHK-B1 to CHK-B6): what a check is given and told
- `docs/specs/brain-records.spec.md` (BREC-B2, BREC-B16, BREC-B33 to BREC-B37): the tool calls of a reply
- `docs/specs/brain-client.spec.md` (BASK-B19, BASK-B20): the line limit and version differences
- `docs/specs/brain.spec.md` (BRAIN-B34, BRAIN-B35): the previous exchange
- `docs/specs/question-cases.spec.md` (CASE-B20, CASE-B22, CASE-B24, CASE-B38): late results, the line and the log
- `docs/specs/case-check-evaluation.spec.md` (CEV-B3, CEV-B6): the check cases
- `src/homespeaker/brain/messages.py` (lines 27-94): `Incoming`, `Reply` and the adapters that the new fields join
- `src/homespeaker/brain/service.py` (lines 247-316, 464-561, 667-707): where replies are built and memory is read
- `src/homespeaker/brain/assistant.py` (lines 84-91, 239-343, 442-458): the thread of a chat and what its memory holds; read only
- `src/homespeaker/brain/recorder.py` (lines 90-104, 194-277): the tool calls a reply takes
- `src/homespeaker/records.py` (lines 60-71): `ToolCall`
- `src/homespeaker/conversation.py` (lines 17-23): `Exchange`
- `src/homespeaker/redaction.py` (lines 20-26): `redact`
- `src/homespeaker/brain/client.py` (lines 30-71): `LINE_BYTES` and how a reply is read; read only
- `src/homespeaker/brain/server.py` (lines 56-75): where a reply is written
- `src/homespeaker/telegram/bot.py` (lines 107-148): the bot's `Question`
- `src/homespeaker/gateway/hand_over.py` (lines 53-70, 134-155): the brain's reply and `given`
- `src/homespeaker/gateway/turn.py` (lines 296-338): the gateway's `Question`
- `src/homespeaker/unanswered/notes.py` (lines 31-46, 80-117, 192-305): notes, checks and lines
- `src/homespeaker/unanswered/check.py` (lines 23-87): the call and its JSON
- `src/homespeaker/unanswered/instructions.md` (lines 1-63): the text that CASE-B8 and CHK-B6 change
- `src/homespeaker/unanswered/evaluation.py` (lines 35-66, 126-141): the case format
- `evals/case-checks.yaml` (33 cases): where at least 10 more go
- `evals/README.md` (lines 72-95): the documented format
- `tests/test_unanswered_eval.py` (lines 27-45, 92-127): fixed kinds and JSON
- `tests/test_unanswered_telegram.py` (lines 214-233): what the bot's check gets today
- `tests/test_brain_noting.py` (lines 524-556): the check after a restart
- `tests/test_brain_client.py` (lines 55-103): how a request and reply are tested over the socket
