# Hand-off: web-pages

## Problem

The smart agent's researcher cuts an official page before the fact and is given no address of one, so its answers do not rest on the pages. A background task whose store or journal fails keeps its place and loses its result and cost until a restart, and a question that a stop cuts short while its caller waits is journalled twice. The task mends all three inside `src/homespeaker/brain/`.

## Gaps closed

- G1: `docs/specs/brain.spec.md` (BRAIN-B33, BRAIN-AC25)
- G2: `docs/specs/brain.spec.md` (BRAIN-B10, BRAIN-AC26); the ruling confirms that the library passes the text unchanged and asks for a test of the role and exact content of the researcher's first message
- G3: `docs/specs/brain-limits.spec.md` (BLIM-B18, BLIM-AC12)
- G4: `docs/specs/brain-limits.spec.md` (BLIM-B39, BLIM-AC29)
- G5: `docs/specs/brain-limits.spec.md`, unchanged here; BLIM-B12 and BLIM-AC9 already state the bound for any researcher model, whatever the page limit
- G6: `docs/specs/brain-limits.spec.md`; BLIM-B30 already gives a task the bound, and BLIM-AC21 now also says that the task is still answered
- G7: `docs/specs/brain-limits.spec.md` (BLIM-B40, BLIM-AC30)
- G8: `docs/specs/brain-tasks.spec.md` (BTASK-B24, BTASK-AC16)
- G9: `docs/specs/brain-tasks.spec.md` (BTASK-B15, BTASK-B17, BTASK-B21, BTASK-B25 to BTASK-B27, BTASK-AC17, BTASK-AC18); `docs/specs/brain-client.spec.md` (BASK-B14, BASK-B16)
- G10: `docs/specs/brain-records.spec.md` (BREC-B31, BREC-B10, BREC-AC24, BREC-AC9)
- G11: `docs/specs/brain-records.spec.md` (BREC-B32, BREC-AC25)
- G12: `docs/specs/brain-client.spec.md` (BASK-B17, BASK-B18, BASK-AC14, BASK-AC15); `docs/specs/voice-hand-over.spec.md` (Purpose, HAND-AC11)
- G13: `docs/specs/brain-records.spec.md` (BREC-B4, BREC-AC3)

## Uncertainties closed

"The ruling" is the one given with this run: decisions on the owner's questions, taken by the agent that operates the run on the owner's direction to decide alone.

- U1: Owner: by the ruling, `homespeaker think` gets the failed reply too, and its one journal entry stays the brain's (BASK-B18, BREC-B4)
- U2: Owner: b, by the ruling: the text agent answers as today; the caller gets a failed reply of stage `connection` with the run's model calls, the gateway adds its one entry and counts no failure, and nothing changes in `gateway/` (BASK-B17)
- U3: Owner: by the ruling: a spoken question gets stage `connection`, kind `CancelledError` and the text for a brain that cannot be reached; a text message or `think` gets the could-not-finish sentence with the reminders and tasks changed, stage `brain`, kind `CancelledError`; neither holds the text of an error, both hold the model calls (BASK-B17, BASK-B18)
- U4: Owner: by the ruling, a task's message is tried again whether the store, the journal or only the outbox failed; the late result of a message and reminders stay as they are (BTASK-B25, BTASK-B26, BASK-B16)
- U5: Owner: by the ruling, the same later try remembers what was sent if that needs no second mechanism, else the next start does, as today (BTASK-B17 states the outcome that holds either way)
- U6: Owner: by the ruling, a stop tries once more; if the disk still takes nothing, the chat is told after the next start that the task was not finished; no second store (BTASK-B27, BASK-B14, BTASK-B21)
- U7: Owner: by the ruling, an entry that a full month's file refuses counts as written and is not tried again (BREC-B31)

## Changed documents

- `docs/specs/brain.spec.md`: Depends on, BRAIN-B10, new BRAIN-B33, new BRAIN-AC25 and BRAIN-AC26
- `docs/specs/brain-limits.spec.md`: BLIM-B18, new BLIM-B39 and BLIM-B40, BLIM-AC12, BLIM-AC21, new BLIM-AC29 and BLIM-AC30
- `docs/specs/brain-tasks.spec.md`: Depends on, BTASK-B15, BTASK-B17, BTASK-B21, new BTASK-B24 to BTASK-B27, BTASK-AC10, BTASK-AC13, new BTASK-AC16 to BTASK-AC18
- `docs/specs/brain-client.spec.md`: Depends on, Does not own, BASK-B14, BASK-B16, new BASK-B17 and BASK-B18, BASK-AC11, BASK-AC13, new BASK-AC14 and BASK-AC15
- `docs/specs/brain-records.spec.md`: BREC-B4, BREC-B10, new BREC-B31 and BREC-B32, BREC-AC3, BREC-AC9, new BREC-AC24 and BREC-AC25
- `docs/specs/voice-hand-over.spec.md`: Purpose (when the brain cannot be reached), HAND-AC11

## Decisions

- U2: answered b) as today, the text agent's own answer, with the brain's model calls still counted once
- Complete addresses in the research task, a limit of 25,000 tokens a page and direct calls are stated by the task; direct calls are already decided in `docs/adr/smart-agent-on-a-narrowed-deep-agents-harness.adr.md`, so no new record

## Inferred behaviours

- BRAIN-B10, how the researcher gets the task: read in `src/homespeaker/brain/assistant.py` (lines 356-376) and confirmed for the library by the ruling; criterion 1 asks for "a user message, unchanged"
- BLIM-B39: the researcher's two tools are tested in `tests/test_brain_agent.py` (lines 203-217), the spoken question's are read in `src/homespeaker/brain/assistant.py` (lines 129-142, 391-408); criterion 2 names the researcher's page reading only
- BLIM-B40, the background task's part: follows from BLIM-B30 and the money check of `src/homespeaker/brain/limits.py` (lines 359-472); criterion 3 names the message's first request only
- BREC-B32: read in `src/homespeaker/brain/recorder.py` (lines 166-168); criterion 7 asks for the known calls
- BASK-B14 and BTASK-B21, the same rules after an orderly stop as after a crash: read in `src/homespeaker/brain/service.py` (lines 358-408)
- BTASK-B17, the scenario of a memory that takes no write: read in `src/homespeaker/brain/service.py` (lines 402-408)

## Open questions

- None

## Left to the plan

- U8: how often the service tries again. No behaviour fixes it; TGB-B11 (at most one minute apart) and the reminder check of 5 seconds are the precedents
- U9: the setup of the test of BLIM-B40. Worked from the constants of `src/homespeaker/brain/limits.py` and the held prices: a first Sonnet request of 50,000 input and 8,000 output tokens, a first Haiku research request at long-prompt prices and the closing requests after it come to about 0.73 of 1.06 dollars with one task handed over and 0.77 with three. A Sonnet summary at its most adds 0.16, so the highest is about 0.93; the test includes a run with a summary
- U10: the cost table of `docs/adr/smart-agent-on-a-narrowed-deep-agents-harness.adr.md` (lines 71-84) counts 15,000 tokens of pages; an accepted record takes no edit beyond a pointer line
- U11: which failure kind the journal entry of a task with a failing store and the warnings name
- `Journal.record` returns nothing, never raises and warns once; a full month and a disk that takes nothing raise the same error inside it, and BREC-B31 has to tell them apart
- The journal ignores the count of bytes its write returns, so a write on a nearly full disk can leave a torn line that a later try must not count as the entry
- A late entry is dated when it is written, so it can fall into a later month than the task
- Not verified: whether the library swallows an error of the store raised while a model call is kept (`src/homespeaker/brain/recorder.py`, lines 166-168); no library source is in this worktree
- A store that takes the new row and then fails to read it in `_begin_task` leaves a waiting row with no run (BTASK-B24, BTASK-B15)
- A cancel of a task whose end was not kept finds no such task and must not stop its message (BTASK-B14, BTASK-B24)
- A start while the disk still takes nothing: the recovery of tasks writes before the socket opens, so an error there ends the service and Compose restarts it
- A store that fails while the outbox works can, after a restart, leave a second message of the task or the word that it was not finished after its answer
- An entry written whose mark in the store then fails can be added once more at the next start, against "one entry"
- A task whose run could not begin gets no entry at a later start (BREC-B10) if the service ends before the entry is written
- A run that had already failed on its own, and has not yet reached its ending, is still marked as stopped (`src/homespeaker/brain/service.py`, lines 558-562): it was not cut short, so it keeps its own failed reply, and a caller who gets it must leave no entry of the brain (BREC-B4)
- A caller that goes away after the brain has decided to leave the entry to it and before it reads the reply leaves no entry, as today
- The reply of a stopped run has to be on the socket before the process ends
- As the code stands, the trace of a voice run cut by a stop names stage `brain` (`src/homespeaker/brain/service.py`, line 479) while its reply is to say `connection`; the second scenario of BREC-B9 asks only for a stage and a kind there
- Criterion 8, a text message: no shipped program waits for a text reply of the brain but `homespeaker think`, whose entry is the brain's, so the test plays the caller
- The comment of `src/homespeaker/gateway/hand_over.py` (lines 48-50) that the brain's service never names the stage becomes untrue: follow-up for the report
- The ruling's test through the gateway's own code: one entry and the text agent's answer (BASK-AC14, HAND-AC11)
- The ruling's test of the researcher's first request: its role and exact content (BRAIN-AC26)
- An address that the answering model writes into a task counts as given to the researcher, which the record's risk about page addresses relies on; web text that steered that model could put chat content into an address. A full address could do so before; no behaviour is written
- A PDF is not cut to the page limit; BLIM-AC9 and BLIM-AC21 leave it out already
- Criterion 4 is the operator's check with the real models, so no test carries it
- After the upgrade, tasks that the old code left in the store are handled by BASK-B14 and BTASK-B21
- While the outbox keeps failing, the tries have no end in number; two tasks failing at once each get their own message

## Reach

- `src/homespeaker/brain/limits.py` (lines 43-68, 126-202, 359-472): the page limit, and the money check that both the bound and the first research request come from
- `src/homespeaker/brain/recorder.py` (lines 140-168): keeps each model call in the run and hands it to the store
- `src/homespeaker/journal.py` (lines 75-146): the write of an entry, which swallows its failure
- `src/homespeaker/outbox.py` (lines 35-49): raises when the disk takes no file
- `src/homespeaker/brain/tasks.py` (lines 138-207, 233-309): counts the places from the store's rows, and the chat's tools list and cancel from them
- `src/homespeaker/brain/server.py` (lines 61-80): closes the connection of a cancelled run without a reply
- `src/homespeaker/brain/client.py` (lines 39-71): makes the reply for a brain that cannot be reached
- `src/homespeaker/brain/messages.py` (lines 17, 91-93): that reply's text and the shape of a failed reply
- `src/homespeaker/gateway/hand_over.py` (lines 48-108): asks the text agent on stage `connection`
- `src/homespeaker/gateway/turn.py` (lines 296-338): journals the reply's model calls and any failure
- `src/homespeaker/cli.py` (lines 210-228): prints the failed reply of `think`

## Reading list

- `docs/specs/brain.spec.md` (BRAIN-B10, BRAIN-B33, BRAIN-AC25, BRAIN-AC26): what the researcher is given and the instruction on addresses
- `docs/specs/brain-limits.spec.md` (BLIM-B12, BLIM-B18, BLIM-B30, BLIM-B39, BLIM-B40, BLIM-AC12, BLIM-AC21, BLIM-AC29, BLIM-AC30): the limits and the bounds
- `docs/specs/brain-tasks.spec.md` (BTASK-B15, BTASK-B17, BTASK-B21, BTASK-B24 to BTASK-B27, BTASK-AC16 to BTASK-AC18): the end of a task on a failing disk
- `docs/specs/brain-records.spec.md` (BREC-B4, BREC-B10, BREC-B31, BREC-B32, BREC-AC3, BREC-AC9, BREC-AC24, BREC-AC25): who journals what, and the later tries
- `docs/specs/brain-client.spec.md` (BASK-B14, BASK-B16 to BASK-B18, BASK-AC11, BASK-AC13 to BASK-AC15): the replies on a stop and the word at a start
- `docs/specs/voice-hand-over.spec.md` (HAND-B15, HAND-AC11): what the speaker does with the reply
- `src/homespeaker/brain/service.py` (lines 141-480, 544-634): the run, the end of a task, the journal, the stop and the start
- `src/homespeaker/brain/tasks.py` (lines 117-230, 233-309): the task store and the chat's tools
- `src/homespeaker/brain/limits.py` (lines 43-68, 126-202, 359-472): the page limit and the money check
- `src/homespeaker/brain/assistant.py` (lines 129-142, 282-296, 346-408): the web tools, the run of a task and the two graphs
- `src/homespeaker/brain/recorder.py` (lines 50-89, 140-168): how a model call is kept
- `src/homespeaker/journal.py` (lines 75-146): what a failed write looks like from outside
- `src/homespeaker/outbox.py` (lines 35-49): how a message that the disk refuses fails
- `src/homespeaker/brain/messages.py` (lines 17, 91-93): the text and the failed reply that BASK-B17 gives
- `src/homespeaker/brain/server.py` (lines 61-80): how a reply reaches the caller, or the connection closes without one
- `src/homespeaker/brain/instructions.md` (line 7): the researcher line of a message's model
- `src/homespeaker/brain/background_instructions.md` (line 6): the researcher line of a task's model
- `src/homespeaker/brain/researcher_instructions.md` (lines 1-10): what the researcher is told about addresses
- `src/homespeaker/gateway/hand_over.py` (lines 48-108): the stage that sends a question to the text agent
- `src/homespeaker/gateway/turn.py` (lines 296-338): the gateway's one entry
- `tests/test_brain_limits.py` (lines 436-613, 1110-1149): money figures that move with the page limit
- `tests/test_brain_agent.py` (lines 180-217, 300-366): asserts the page limit of 5,000 and the researcher's rules
- `tests/test_brain_service.py` (lines 575-684, 1183-1211): stops, and a test that expects a task's message dropped
- `tests/test_brain_records.py` (lines 377-438, 1530-1600): who journals a run
- `tests/test_brain_tasks.py` (lines 660-741): restarts with kept tasks
- `tests/fake_claude_brain.py` (lines 120-209): the fake API and its bill at the most
- `docs/adr/smart-agent-on-a-narrowed-deep-agents-harness.adr.md` (lines 46-54, 71-84, 100-103): the direct calls, the cost table and the risk about addresses
