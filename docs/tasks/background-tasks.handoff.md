# Hand-off: background-tasks

## Problem

The smart agent works on one message of a chat at a time, so long work keeps the chat waiting and nobody can see or stop it. The task moves long work into background tasks that the chat can list and cancel, lets two spoken questions run at once, and keeps limits, cost records and the service's memory bounded. A new spec owns the tasks, and the brain's other specs change where a task meets them.

## Gaps closed

- G1: `docs/specs/brain-tasks.spec.md` (BTASK-B1 to BTASK-B4, BTASK-B7 to BTASK-B10, BTASK-B15, BTASK-B16, BTASK-B19)
- G2: `docs/specs/brain-tasks.spec.md` (BTASK-B5, BTASK-B6, BTASK-B11 to BTASK-B14)
- G3: `docs/specs/brain.spec.md` (BRAIN-B7 and BRAIN-AC6, which now state the order of waiting messages too)
- G4: `docs/specs/brain-tasks.spec.md` (BTASK-B17, BTASK-B18), as REM-B9 owns it for reminders; `docs/specs/brain.spec.md` narrows BRAIN-B11 to the research of a message and names the owner of a task's memory under Does not own (BTASK-B18)
- G5: `docs/specs/brain.spec.md` (BRAIN-B23); the voice tools stay as BRAIN-B17 states them, which leaves out every tool of background tasks
- G6: `docs/specs/brain-limits.spec.md` (BLIM-B10, BLIM-B11, BLIM-B20, BLIM-B23, BLIM-B25 to BLIM-B32)
- G7: `docs/specs/brain-client.spec.md` (BASK-B7, BASK-B13, BASK-B14)
- G8: `docs/specs/brain-records.spec.md` (BREC-B1, BREC-B4, BREC-B11, BREC-B10)
- G9: `docs/specs/brain-service.spec.md` (BSVC-B2, BSVC-B7, BSVC-AC7)
- G10: `docs/specs/brain-client.spec.md` (BASK-B15)
- G11: `docs/specs/brain-client.spec.md` (BASK-B16)
- G12: `docs/research/deep-agents-and-claude-api-behaviour.rsrch.md` (F20 to F22: they need a server) and `docs/adr/brain-runs-background-tasks-itself.adr.md` (so they are not used)

## Uncertainties closed

"The ruling" is the one given with this run: decisions on the owner's questions, taken by the agent that operates the run on the owner's direction.

- U1: Owner: d, by the ruling: a task has the limits of one text message, except 900 seconds of work, waiting not counted; one message starts at most 2 tasks (BLIM-B29 to BLIM-B32)
- U2: Owner: a, by the ruling: 2 tasks at once over all chats, fixed, both may be of one chat (BLIM-B27)
- U3: Owner: a, by the ruling: a task beyond that waits, at most 3 wait, one more is not started and the reply says so (BLIM-B28, BTASK-B5)
- U4: Owner: b, by the ruling: a crash or a power cut is a stop too; a task is kept in the data folder until it has ended, its chat is told once, and it is not started again (BASK-B14, BTASK-B19)
- U5: Owner: a, by the ruling: `homespeaker think` starts no background task (BTASK-B2)
- U6: Owner: b, by the ruling: spoken questions have two places of their own beside the three of text messages, tasks their own two, seven runs at most (BRAIN-B23, BLIM-B11, BLIM-B26, BSVC-AC7)
- U7: Answered: `send_run_trace` takes a question, times, records and an answer and no name or tag, and each call is a trace of its own (`src/homespeaker/tracing.py`, lines 96-122 and 176-189), so only the content tells two traces apart (BREC-B11)

## Changed documents

- `docs/specs/brain-tasks.spec.md`: new
- `docs/specs/brain-limits.spec.md`: Purpose, Depends on, Does not own, BLIM-B10, BLIM-B11, BLIM-B20, BLIM-B23, BLIM-B25, new BLIM-B26 to BLIM-B32, BLIM-AC7, BLIM-AC8, BLIM-AC13, BLIM-AC16, BLIM-AC18, new BLIM-AC19 to BLIM-AC23
- `docs/specs/brain.spec.md`: Does not own, BRAIN-B7, BRAIN-B11, BRAIN-B23, BRAIN-AC6, BRAIN-AC16
- `docs/specs/brain-client.spec.md`: Depends on, Does not own, BASK-B7, BASK-B9, BASK-B13, new BASK-B14 to BASK-B16, BASK-AC6, new BASK-AC11 to BASK-AC13
- `docs/specs/brain-records.spec.md`: Depends on, BREC-B1, BREC-B4, new BREC-B11 and BREC-B10, BREC-AC1, BREC-AC3, new BREC-AC10 and BREC-AC9
- `docs/specs/brain-service.spec.md`: Depends on, BSVC-B2, BSVC-B7, BSVC-AC4, new BSVC-AC7
- `docs/specs/overview.spec.md`: Purpose
- `docs/research/deep-agents-and-claude-api-behaviour.rsrch.md`: sources, F20 to F22, conclusion 10
- `docs/adr/brain-runs-background-tasks-itself.adr.md`: new
- `docs/adr/smart-agent-on-a-narrowed-deep-agents-harness.adr.md`: pointer line only

## Decisions

- U1: answered d, by the ruling.
- U2: answered a, by the ruling.
- U3: answered a, by the ruling.
- U4: answered b, by the ruling.
- U5: answered a, by the ruling.
- U6: answered b, by the ruling.
- The brain runs tasks itself, not as Deep Agents' asynchronous sub-agents (`docs/adr/brain-runs-background-tasks-itself.adr.md`).
- One message can now cause 3.18 US dollars (BLIM-B32). Constraint C4 of the harness record, about 1 dollar a message, is read as bounding the message's own run; each task is a run of its own with that same bound. Both figures hold while no PDF is read, as for a message today (the record's Risks, BLIM-AC9, BLIM-AC21).
- A task cut off by a crash or a power cut is journalled at the next start with its answered calls (BREC-B10), because criterion 12 counts the cost of every task and U4 makes a crash a stop.
- A task's trace is told apart by its input, `Background task: ` and then the task text (BREC-B11). Nothing in `tracing.py` changes, so a trace name or tag of its own is left to the tracing work, for the report.

## Inferred behaviours

- BTASK-B4 (only long work is handed over): assumption A2 of the triage note and the task's starting point that the agent decides
- BTASK-B7 (only the task text): assumption A3; BRAIN-B10
- BTASK-B8 (no reminder tool; the researcher): assumption A4; the research tasks of U1; read in `src/homespeaker/brain/assistant.py` (lines 322-357)
- BTASK-B9 (the form of an answer): BRAIN-B2; what a task is told of sources, data and the weather follows from BRAIN-B12, BRAIN-B14 and BRAIN-B25, which hold for any answering model
- BTASK-B15 (a failed task and one that a limit leaves without an answer are told too): BASK-B4, BASK-B9 and BLIM-B10 for messages
- BTASK-B16 and BTASK-B17 for failures and stop notices (criterion 7 speaks of results): REM-B9
- BTASK-B18 (a task's work stays out of memory): gap G1's memory of its own; BRAIN-B11
- BLIM-B23 for tasks (the last 60 seconds): BLIM-B23 for text messages, whose limits U1 gives a task
- BASK-B15: read in `src/homespeaker/brain/service.py` (lines 44-45, 367-381 and 431-437); no test pins the 10 seconds
- BASK-B16: read in `src/homespeaker/brain/service.py` (lines 297-305) and `src/homespeaker/outbox.py` (lines 35-49); no test pins it
- BSVC-B7 (tasks kept in the private folder): BSVC-B7 for memory and reminders; a stored task holds what a person asked

## Open questions

- Should a result that cannot be written to the outbox be kept and tried again, as a reminder is (REM-B8)? Options: a) no, it is dropped with a warning, as a late answer is today; b) yes. Until answered: a (BASK-B16).

## Left to the plan

- Who gives a task its name, and in what form a message about a task names its request (U8; BTASK-B11, BTASK-B16)
- How "asks which task is meant" is proved: the instructions, a cancel tool that takes one task only, or both (U9; BTASK-B6)
- U10 is settled by U1: waiting for a place does not count (BLIM-B31)
- How much of a long result stays in a chat's memory, given BLIM-B14 and BRAIN-B5 (U11; BTASK-B17)
- The sentences a chat gets for a task that fails or reaches a limit (U12; BTASK-B15)
- A message's run that fails, reaches a limit, is cancelled or is cut short after it started or cancelled a task: the reply and the memory note name reminders only (BRAIN-B24), so criterion 1's sentence is missing and the task goes on unannounced
- A caller that gives up its message before `pending` after a task was started (BASK-B6): no criterion says whether the task goes on
- BREC-B10 needs the answered calls of a running task kept with it as they arrive (`src/homespeaker/brain/recorder.py`, where they arrive; the change stays small), and no second entry when the service dies between writing one and recording that the task ended
- A crash or a power cut: the task sends no trace, as a message's run sends none, since a trace is sent when a run ends (BREC-B5); BREC-B10 covers the cost only
- A crash between leaving a task's message in the outbox and recording that the task ended or adding it to memory: a second "not finished" after a result, or a result the memory misses (reminders keep until remembered, `src/homespeaker/brain/service.py`, lines 342-357)
- The request under way at a cancel or a stop has no known cost, as for a message (`tests/test_brain_records.py`, lines 304-305)
- A cancel that meets a task as it ends: the chat must not get both "cancelled" and the result (criterion 5; BTASK-B13, BTASK-B14)
- What the model is given when the chat has no task; what a cancel names a task by, also with two of one name
- The order in which waiting tasks begin; the same work started twice
- Whether a waiting task may begin during the 10 seconds a stop gives (BASK-B15, BLIM-B27), only to be cut short after it has spent money
- The first start with no stored tasks, tasks stored by an older version, a damaged store; a service switched off or removed keeps its tasks until it next starts
- A task's journal entry counts as one question in the owner's daily failure summary (`src/homespeaker/telegram/watch.py`, lines 157-168; not to be changed)
- A stop cuts almost any task, which may run 900 seconds; all notices have to be written within the 45 seconds of `stop_grace_period`
- Tests that stop being true: a second voice question refused (`tests/test_brain_service.py`, lines 196-198 and 246-264), a voice question that waits for a place (lines 270-302), BRAIN-AC6 with two messages and a 0.2 s sleep (lines 158-180)
- The measurement of BSVC-AC7 has seven runs, each researching; `tests/test_brain_memory.py` has three, and the Compose comment's rule is twice the peak, rounded up to 64M

## Reach

- `src/homespeaker/brain/assistant.py` (lines 228-394): builds each run's limits, graph and tools; voice takes `_shared_tools`, so a task tool put there would reach voice
- `src/homespeaker/brain/limits.py` (lines 98-142, 260-312 and 454-492): roles, the limits of one run, and the context variable of a research task, which a task started inside a tool call would take over
- `src/homespeaker/brain/service.py` (lines 111-247 and 320-391): places, the conversation's lock, the voice slot, the stop and the work kept in the background
- `src/homespeaker/brain/recorder.py` (lines 23-67 and 79-104): the calls of one run, which the reply, the journal, the trace and the money limit read; a call is added in `on_llm_end`
- `src/homespeaker/brain/reminders.py` (lines 35-173): the nearest pattern of a conversation's stored items and their tools
- `src/homespeaker/journal.py` (lines 72-107): called once for each task
- `src/homespeaker/tracing.py` (lines 96-122): called for each task; not changed
- `src/homespeaker/telegram/watch.py` (lines 157-168): counts journal entries as questions
- `docker-compose.yml` (lines 368-383): the stop's grace and the memory limit

## Reading list

- `docs/specs/brain-tasks.spec.md` (BTASK-B1 to BTASK-B19, BTASK-AC1 to BTASK-AC11): the behaviours of a task
- `docs/specs/brain-limits.spec.md` (BLIM-B11, BLIM-B20, BLIM-B23, BLIM-B25 to BLIM-B32): places, waiting, amounts, time and the limit sentence
- `docs/specs/brain.spec.md` (BRAIN-B7, BRAIN-B11, BRAIN-B17, BRAIN-B23, BRAIN-B24): order of messages, research in memory, voice tools, two voice questions, unfinished runs
- `docs/specs/brain-client.spec.md` (BASK-B7, BASK-B9, BASK-B13 to BASK-B16): stops, crashes, failures and the outbox
- `docs/specs/brain-records.spec.md` (BREC-B1, BREC-B4, BREC-B11, BREC-B10): replies, journal, trace and the crash entry
- `docs/specs/brain-service.spec.md` (BSVC-B2, BSVC-B7): the measured limit and the private folder
- `docs/adr/brain-runs-background-tasks-itself.adr.md` (Decision, Risks): own runs, and the context a task must not take over
- `src/homespeaker/brain/service.py` (lines 44-130, 131-275, 297-391, 402-442): runs, places, endings, stop and start
- `src/homespeaker/brain/assistant.py` (lines 87-94, 228-312, 322-394): threads, memory writes, graphs and tools
- `src/homespeaker/brain/limits.py` (lines 43-64, 98-142, 253-320, 454-492): the amounts, roles and research tasks
- `src/homespeaker/brain/recorder.py` (lines 23-67, 79-104): what a run records and where an answered call arrives; changes here stay small
- `src/homespeaker/brain/reminders.py` (lines 35-173): a SQLite store opened per call and tools bound to one conversation
- `src/homespeaker/brain/instructions.md` (lines 3-19): where the text model is told about tasks
- `src/homespeaker/journal.py` (lines 72-107): one entry, written in a thread
- `src/homespeaker/tracing.py` (lines 96-122): the one function a task's trace goes through
- `src/homespeaker/outbox.py` (lines 35-49): how a message is left, and what it raises
- `docker-compose.yml` (lines 341-388): the service's limit, its comment and the stop's grace
- `tests/test_brain_service.py` (lines 100-155, 158-302, 593-666): the held fake, and the tests of order, voice, stop and kill
- `tests/test_brain_records.py` (lines 235-372): journal and trace tests to extend
- `tests/test_brain_memory.py` (lines 24-117): the measurement to widen to seven runs
- `tests/test_brain_compose.py` (lines 53-68): what the limit's comment must hold
- `tests/fake_claude_brain.py` (lines 205-262): the barrier that holds requests until all are under way
