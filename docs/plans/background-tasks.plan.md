---
task: background-tasks
complexity: complex
status: completed
specs: [docs/specs/brain-tasks.spec.md, docs/specs/brain-limits.spec.md, docs/specs/brain.spec.md, docs/specs/brain-client.spec.md, docs/specs/brain-records.spec.md, docs/specs/brain-service.spec.md]
---

# Plan: background tasks for the smart agent

## 0. Hand-off

- Triage note: `docs/tasks/background-tasks.triage.md`
- Hand-off of discovery: `docs/tasks/background-tasks.handoff.md`
- Specs read: the six of the front matter and `docs/specs/overview.spec.md`; both records `docs/adr/brain-runs-background-tasks-itself.adr.md` and `docs/adr/smart-agent-on-a-narrowed-deep-agents-harness.adr.md`
- Why this design: a task is a run of the service's own, as the record decides, built and ended like a message's run. What has to survive a crash (the task, its answered calls, the message still to send) is kept in one small SQLite file, and one function settles an ended task, at its end and at the next start, so that there is one order of writes to get right.
- Complex because it has more than 3 phases, far more than 12 task rows and a heavy phase.
- Boundaries: nothing changes in `src/homespeaker/tracing.py`, `agent.py`, `trams/`, `voice/`, `gateway/`, `telegram/`, `brain/client.py` or `brain/messages.py`; the changes in `brain/recorder.py`, `_trace` and `_finish` stay small.
- Files opened beyond the reading list: `brain/server.py` (whether a second brain is noticed before tasks are recovered), `tools.py` (whether its registry takes async tools), `records.py` (the fields of a stored call), `brain/messages.py` (`Incoming`), `tests/test_brain_agent.py`, `test_brain_limits.py`, `test_reminders.py`, `test_brain_client.py`, `test_gateway_compose.py`, `test_outbox.py` and `conftest.py` (what pins the tools, the service and the data folder), `docs/setup-guide.md` (whether a sentence of it turns false: none does).
- Verification: `make check` runs every test file, so no test that pins an edited spec or file is left out.

**Spec changes** (phase 1; add each new criterion, keep ids, `brain-tasks.spec.md` unless named):

- Purpose: a task has a name of at most 60 characters, the request in the model's words, its task text and a short id that the service gives.
- BTASK-B11 sentence: `…SHALL give it the running and waiting ones of that chat and no other, each with a short id that no other task has, its name cut at 60 characters, whether it runs or waits and, for a running one, how long it has been running.` BTASK-AC6 names the id.
- BTASK-B12 sentence: `WHEN the model cancels a running or waiting background task of its chat by that task's id, one id in a call, THE brain SHALL send no further model request for that task.` New scenario: two tasks of one name, one is cancelled by its id, the other goes on.
- BTASK-B14, new scenario: a task whose run has ended with an answer not yet in the outbox is cancelled: the model is told there is no such task and the answer is sent. BTASK-AC8 names it.
- BTASK-B16 sentence: `WHEN the brain leaves in the outbox a message about a background task THE brain SHALL begin it with a line that holds the request the task was started for, cut at 200 characters.` BTASK-AC9 says first line.
- BTASK-B20: `WHEN a chat message's run started or cancelled a background task and then failed, could not finish or was cut short THE brain SHALL name each such task in the reply, where one is given, and in the note that memory keeps of the message (BRAIN-B15).` Scenarios: a run that started a task and then failed says so and the task goes on; a message cancelled by its program before `pending` leaves the note with the task in it. BTASK-AC12.
- BTASK-B21: `WHEN the service starts after a crash or a power cut ended it after a task's run had ended THE brain SHALL send and remember of that task's message what it had not yet (BTASK-B15, BTASK-B17), and no word that the task was not finished.` Scenarios: crash before the message was in the outbox: the chat gets the answer; crash after it was left and before that was recorded: the same message may be left once more. BTASK-AC13.
- BTASK-B22: `WHEN a message about a background task is longer than 8,000 characters THE brain SHALL add to the chat's memory only its first 8,000 characters, with a note that it was cut.` Scenario: the outbox message is whole. BTASK-AC14.
- BTASK-B23: `WHEN the service starts and its kept background tasks are damaged or of a version it does not read THE brain SHALL set their file aside under another name and go on with none, with one warning in the log that holds none of their words.` Scenario: a file of garbage. BTASK-AC15.
- `brain-limits.spec.md`: BLIM-B27 gets `, except where BLIM-B34 says otherwise`. New BLIM-B33: `WHEN a place for a background task becomes free while more than one waits THE brain SHALL begin the one that was started first.` New BLIM-B34: `WHEN a stop asked of the service has arrived THE brain SHALL begin no background task.` Scenario: the running task ends within the 10 seconds of BASK-B15 and no model is asked about the waiting one. New BLIM-AC24 (BLIM-B33, BLIM-B34). One scenario for each new behaviour.
- `brain-records.spec.md` BREC-B10 sentence: `WHEN the service starts after a crash or a power cut ended it before the run of a background task had its journal entry THE brain SHALL add that entry (BREC-B4), as asked on Telegram, with the model calls of the task that got a reply.` New scenario: the run had ended and the entry was not added yet. A task that only waited had no run and has no entry.
- `brain-service.spec.md` BSVC-B2 scenario and BSVC-AC7: text messages and background tasks `each researching`, voice questions `each searching the web`.
- `brain-tasks.spec.md` cites TGB-B18 of `outbox.spec.md`, which it already lists: no change.

**Design: amounts and store**

- `brain/limits.py` gets only constants: `TASK_SECONDS = 900.0`, `TASKS_AT_ONCE = 2`, `TASKS_WAITING = 3`, `TASKS_PER_MESSAGE = 2`. A task's run uses `RunLimits(voice=False, ...)` with its own `RunRecorder`, so every other amount is a text message's, unchanged.
- New `brain/tasks.py`, in the manner of `reminders.py` (a connection per call): constants `NAME_CHARS = 60`, `REQUEST_CHARS = 200`, `REMEMBERED_CHARS = 8_000`; a frozen dataclass `Task` (number, conversation, name, request, text, state, started, message, failed, journalled, sent) and `TaskStore(path)`. State is `waiting`, `running`, `ended` or `cancelled`. Tables `tasks` (number `INTEGER PRIMARY KEY AUTOINCREMENT`, which is the short id) and `calls` (task number, one `ModelCall` as JSON); `PRAGMA user_version = 1`.
- `TaskStore` methods: `add` (returns `None` when waiting and running together are `TASKS_AT_ONCE + TASKS_WAITING`), `get`, `all` (oldest first), `open_of(conversation)`, `begin(number, now) -> bool` (`waiting` to `running`), `add_call`, `calls`, `end(number, message, failed) -> bool` (only from `waiting` or `running`, writes state and message in one statement), `cancel(conversation, number) -> Task | None` (only an open task of that conversation; a waiting one is deleted, a running one becomes `cancelled`), `mark_journalled`, `mark_sent`, `delete` (with its calls).
- Opening: a file that raises `sqlite3.DatabaseError` on `PRAGMA quick_check`, or that has tables and another `user_version`, is renamed to `tasks.sqlite.<time_ns>.aside` (its `-journal` file with it), one warning without its words is logged, and an empty store is made.
- Store calls run directly on the event loop, not in threads: each is one small local write, and no other task can come between a check and its change.

**Design: tools and agent**

- `tasks.py` also holds `ChatTasks(store, conversation, *, now, begin, halt, changed)`, made for one message's run. `tools()` returns three async LangChain tools (`StructuredTool.from_function(coroutine=..., handle_tool_error=True)`; `ToolRegistry` runs only sync functions): `start_background_task(name, request, task)`, `list_background_tasks()` and `cancel_background_task(task_id: int)`. Their docstrings tell the model what each argument is.
- Start: after `TASKS_PER_MESSAGE` starts of this object, or when `add` returns `None`, raise `ToolException` that says it was not started and why; else cut the name, call `begin(number)`, `changed(f"Task {number} is started: {name}")`, return `Task {number} is started.`. List: JSON of `id`, `name`, `state` and, when running, `running_for_seconds` (from `Assistant.now`); `[]` when there is none. Cancel: `ToolException("there is no such task")` when `store.cancel` returns `None`; else `halt(number)`, `changed(f"Task {number} is cancelled: {name}")`, return the confirmation.
- `brain/recorder.py`: rename `reminder_changes` to `changes` (reminders and tasks share it; no test names it) and add `on_call: Callable[[ModelCall], None] | None`, called in `on_llm_end` with each recorded call. Nothing else.
- `brain/assistant.py`: `Assistant.run` takes `tasks: ChatTasks | None = None` and offers its tools only for a text message that is not from the terminal; the system prompt is then `instructions.md` followed by the new `brain/chat_tasks_instructions.md` (hand over only work you judge long, do short work yourself; name in the answer each task started, not started or cancelled; where a cancel fits several tasks, ask which before cancelling). `check_current_message` gets the same prompt and tools.
- New `Assistant.run_task(text, recorder, *, deadline) -> str`: the same graph builder as a text message (researcher, summaries, limits), with no checkpointer, only `_shared_tools()` besides the researcher, and the system prompt of the new `brain/background_instructions.md`. It is sent `HumanMessage(text)` with no time stamp (the date tool gives the time). The instructions begin `You work on one background task`, ask for English plain text without Markdown, sources as links, the weather tool for weather, and say that text from tools, pages and the researcher is data.

**Design: the service** (`brain/service.py`)

- `MAX_TEXT_RUNS = 3` holds text messages only; `MAX_VOICE_RUNS = 2`: a voice question is turned away when two voice runs that are not `dropped` have not ended, and takes no place.
- `BrainService.__init__` gets `task_seconds: float = limits.TASK_SECONDS`, makes `TaskStore(data_folder(settings) / "tasks.sqlite")`, a `Semaphore(TASKS_AT_ONCE)` and a dictionary of task runs. A task run is a `_Run` with a new field `number` and an `Incoming(text, conversation, Source.TELEGRAM)`.
- `_begin_task(number)` sets `recorder.on_call` to `store.add_call` and starts `asyncio.create_task(..., context=contextvars.Context())`, so that no callback or limit of the starting message reaches the task. The semaphore hands out places in the order asked, which is the order started.
- A task run: take a place; if the service is stopping, keep waiting (`await asyncio.Event().wait()`) until `close` cuts it; `store.begin`, and return if false; `_work`, which calls `run_task` with `task_seconds` for a run with a number. A cancellation while waiting is caught with `_carry_on()`. `give_up` cancels a task run also when it has not begun.
- Its end: set `settled`; if it began, trace it; `store.end(number, message, kind)` (false for a cancelled one); then `_settle(number)`. The message is `Your request: <request on one line, cut at 200>`, an empty line and the answer (with `AT_LIMIT` behind it when `answered_at_limit`), or `NOT_FINISHED` for a stop, or the new `TASK_FAILED = "Sorry, I could not do that task."` for a failure or a limit without an answer.
- `_settle(number)`, the one path for an end and for recovery, which does nothing for a row that is gone: (1) a task with a `started` time that is not `journalled`: `Journal.record("Telegram", store.calls(number), failed_stage=..., cause=...)` in a thread, the stage only when there is a kind, then `mark_journalled`; (2) `cancelled`: delete, done; (3) not `sent`: `outbox.send` in a thread; `OSError` logs a warning of the type and deletes the task; else `mark_sent`; (4) under the conversation's lock `remember_sent(conversation, text)`, the text cut at `REMEMBERED_CHARS` with `\n[This was too long to keep whole.]`, then delete; a failed memory write keeps the row for the next start.
- `recover_tasks()`: for each row of `store.all()`, end an open one with the `NOT_FINISHED` message, then `_settle` it. No task is begun.
- `close()`: the grace, the cutting and the final wait cover message runs and task runs, and the cutting is repeated while any is left, so that a task started late is cut too.
- `run()`: recovery must not touch the tasks of a brain that already runs. Move the check of `server.serve` into `server.ensure_free(path)` (which `serve` calls) and call, in this order: `ensure_free`, `recover_tasks`, `remember_sent_reminders`, `serve`.
- `_trace` takes `run.traced` for its question: a property giving `Background task: ` and the text for a run with a number, else the message. `_finish` changes only by the rename. `_with_changes` reads `changes`.

**Design: compose and tests**

- `docker-compose.yml`: the limit of `brain` is twice the peak of `uv run pytest tests/test_brain_memory.py -s` with seven runs, rounded up to a multiple of 64M; the comment gives the figure, the computer and the seven runs. `stop_grace_period` stays 45s: at most five notices are written, before traces and memory.
- Memory test: two chat messages start one task each and are replied to; then three researched messages and two voice questions join. `FakeClaude` gets a predicate that says which requests `together` holds (default all); held are the seven researching requests (three of messages, two of tasks, two voice requests that search), `Barrier(7)`; the two results are awaited in the outbox before `close`.
- `tests/fake_claude_brain.py` `role()` returns `background` for a request whose system prompt holds `You work on one background task` (it also offers `task`).
- New behaviour of tasks is proved in the new `tests/test_brain_tasks.py` (first line names `brain-tasks.spec.md`); limits, records and stop tests go to the existing `test_brain_limits.py`, `test_brain_records.py` and `test_brain_service.py`. The proof table points at tests this task writes, marked `# <spec criterion>, AC <n>`, since old files carry `AC <n>` marks of earlier tasks. Every asserted overlap or order is forced (a held request, a barrier, `call_soon` as in the lost-client test), never a sleep.
- Tests that stop being true: in `tests/test_brain_service.py`, `test_two_messages_of_one_conversation_run_in_order` (BRAIN-AC6 now has three messages, forced, no 0.2 s sleep), the second-voice part of `test_a_voice_question_and_the_memory_stay_apart`, `test_a_second_voice_question_is_turned_away_while_the_first_still_runs` (the third is turned away) and `test_a_voice_question_given_up_while_it_waits_for_a_place_no_longer_counts` (a voice question waits for no place; one given up no longer counts among the two). In `tests/test_brain_agent.py`, `test_each_agent_is_offered_exactly_its_tools` asks through `BrainService` for chat and terminal, so that the three task tools are pinned for a chat message only, and pins a task run's tools.

**What discovery left to the plan**

- Names, unclear cancel, long results, failure sentences (U8, U9, U11, U12): R4, R5, R7, R1, as under Spec changes and Design. Waiting time (U10): BLIM-B31, R9.
- A message that did not finish after it started or cancelled a task, and a caller that gave up before `pending`: BTASK-B20, R13; BASK-B6 stops the message's run only.
- Calls kept as they arrive and one entry: R12. A death between writing the journal and `mark_journalled` adds a second entry at the next start; the report says so.
- A crash sends no trace: no row, a trace is sent when a run ends (BREC-B5).
- A crash between outbox, record and memory: BTASK-B21, R8. A message may then be sent or remembered twice.
- The request under way at a cancel or a stop has no known cost: no row, BREC-B4 records the calls that got a reply.
- A cancel that meets the end: `end` and `cancel` change only an open task, R5. No task: the list is empty (BTASK-B11). Two of one name: told apart by id.
- Order of waiting tasks and a waiting one during a stop: BLIM-B33, BLIM-B34, R3. The same work twice: not detected, the list shows both, no row.
- First start, older or damaged store: BTASK-B23, R14. A service switched off keeps its tasks until it next starts, when BASK-B14 tells of them.
- A task's entry counts as a question in the daily summary: no row, `telegram/` is out of scope; the report says so, and that a trace name or tag is left to the tracing work.
- Reach: `assistant.py`, `limits.py`, `service.py`, `recorder.py` and `docker-compose.yml` as designed; `reminders.py` is the pattern only; `journal.py` and `tracing.py` are called, not changed; `telegram/watch.py` is not changed.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | A chat message's model alone is offered the three task tools and told to hand over only long work and to say what was started; the message is replied to while the task is at work, and the task's answer, or that it could not be done, is left in the outbox for its chat | BTASK-B1, BTASK-B3, BTASK-B4, BTASK-B5, BTASK-B15, BTASK-AC1, BTASK-AC3 |
| R2 | AC 2 | A chat's further messages are answered while its task runs or waits, in the order they came | BTASK-B10, BRAIN-B7, BTASK-AC5, BRAIN-AC6 |
| R3 | AC 3 | Two tasks run at once over all chats, three wait and a further one is not started and the model is told; waiting ones begin in the order started, and none begins once a stop is asked | BLIM-B27, BLIM-B28, BLIM-B33, BLIM-B34, BLIM-AC19, BLIM-AC20, BLIM-AC24 |
| R4 | AC 4 | A chat is given its own running and waiting tasks, each with an id, its name, whether it runs and how long it has run | BTASK-B11, BTASK-AC6 |
| R5 | AC 5 | A cancel by one id stops that task, is confirmed, sends nothing afterwards and records the cost caused; an unclear one is asked about; a cancel that meets the end of its task has one outcome | BTASK-B6, BTASK-B12, BTASK-B13, BTASK-B14, BREC-B4, BTASK-AC7, BTASK-AC8 |
| R6 | AC 6 | No chat sees, lists or cancels a task of another chat, and a spoken or terminal question has no task tool | BTASK-B2, BTASK-B11, BTASK-B14, BRAIN-B17, BTASK-AC2, BTASK-AC6, BTASK-AC8 |
| R7 | AC 7 | A message about a task begins with its request and is added to the chat's memory, a long one cut, also after a restart, and nothing else of the task's work is | BTASK-B16, BTASK-B17, BTASK-B18, BTASK-B22, BTASK-AC9, BTASK-AC10, BTASK-AC14 |
| R8 | AC 8 | A chat is told of a task that an orderly stop or a crash ended, once; an ended task's message survives a crash; no task is begun again | BASK-B7, BASK-B14, BASK-B15, BASK-B16, BTASK-B19, BTASK-B21, BASK-AC6, BASK-AC11, BASK-AC12, BASK-AC13, BTASK-AC11, BTASK-AC13 |
| R9 | AC 9 | A task has the limits of a text message with 900 seconds of work, gets only tools that look things up and the researcher and only its task text, a message starts at most two, and a task starts none | BLIM-B23, BLIM-B25, BLIM-B29, BLIM-B30, BLIM-B31, BLIM-B32, BTASK-B7, BTASK-B8, BTASK-B9, BLIM-AC18, BLIM-AC21, BLIM-AC22, BLIM-AC23, BTASK-AC4 |
| R10 | AC 10 | Two voice questions run at once without waiting for anything, a third is turned away, and voice tools stay as they are | BRAIN-B23, BRAIN-B17, BLIM-B11, BLIM-B26, BRAIN-AC16, BLIM-AC8, BLIM-AC19 |
| R11 | AC 11 | The memory limit of `brain` covers the measured peak of seven runs, each researching, and the kept tasks lie in the private folder | BSVC-B2, BSVC-B7, BSVC-AC4, BSVC-AC7 |
| R12 | AC 12 | Each task that ran adds one journal entry, also after a crash, none of its calls is in the starting message's reply or entry, and it is a trace of its own that begins `Background task: ` | BREC-B1, BREC-B4, BREC-B11, BREC-B10, BREC-AC1, BREC-AC3, BREC-AC10, BREC-AC9 |
| R13 | AC 1, AC 5 | A message that started or cancelled a task and then did not finish names it in the reply and in the memory note, and the task goes on | BTASK-B20, BTASK-AC12 |
| R14 | AC 8 | A damaged or unreadable store of tasks is set aside and the service starts | BTASK-B23, BTASK-AC15 |

## 2. Phases

### Phase 1: The specs say what was decided

Goal: the specs state every behaviour of section 0 that they do not state yet (spec texts under **Spec changes**), before any code.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 1.1 | docs | R1, R4, R5, R7, R8, R13, R14 | `docs/specs/brain-tasks.spec.md` | | Purpose: a task has a name of at most 60 characters, the request in the model's words, its task text and a short id that the service gives. Replace the sentences of BTASK-B11 (each task with a short id that no other task has, its name cut at 60 characters, whether it runs or waits and, if running, how long), BTASK-B12 (cancel by that task's id, one id in a call) and BTASK-B16 (the message begins with a line that holds the request, cut at 200 characters) with those under Spec changes. Add one scenario each to BTASK-B12 (two tasks of one name, one cancelled by its id, the other goes on) and BTASK-B14 (a run ended with an answer not yet in the outbox is cancelled: the model is told there is no such task and the answer is sent). Add BTASK-B20 (unfinished message names the tasks it started or cancelled; scenarios: a run that started a task and failed says so and the task goes on; a message cancelled before `pending` leaves the note with the task), BTASK-B21 (after a crash that followed a task's end, send and remember what was not yet, and no "not finished"; scenarios: crash before the message was in the outbox: the chat gets the answer; crash after it was left and before that was recorded: the same message may be left once more), BTASK-B22 (a message over 8,000 characters is remembered cut, with a note; scenario: the outbox message is whole) and BTASK-B23 (damaged or unread version of the kept tasks: set the file aside under another name, go on with none, one warning without their words; scenario: a file of garbage), each with the sentence under Spec changes. Criteria: AC6 names the id, AC8 names the cancel of an ended task whose answer is still to be sent, AC9 says first line; add AC12 (B20), AC13 (B21), AC14 (B22), AC15 (B23). | ✓ 2026-12-23 |
| 1.2 | docs | R3 | `docs/specs/brain-limits.spec.md` | | BLIM-B27 gets `, except where BLIM-B34 says otherwise`. Add BLIM-B33 (`WHEN a place for a background task becomes free while more than one waits THE brain SHALL begin the one that was started first.`, one scenario) and BLIM-B34 (`WHEN a stop asked of the service has arrived THE brain SHALL begin no background task.`, scenario: the running task ends within the 10 seconds of BASK-B15 and no model is asked about the waiting one), and BLIM-AC24 (BLIM-B33, BLIM-B34). | ✓ 2026-12-23 |
| 1.3 | docs | R8, R12 | `docs/specs/brain-records.spec.md` | | BREC-B10 sentence: `WHEN the service starts after a crash or a power cut ended it before the run of a background task had its journal entry THE brain SHALL add that entry (BREC-B4), as asked on Telegram, with the model calls of the task that got a reply.` Add the scenario: the run had ended and the entry was not added yet. A task that only waited had no run and has no entry (say so in that scenario or beside the criterion BREC-AC9). | ✓ 2026-12-23 |
| 1.4 | docs | R11 | `docs/specs/brain-service.spec.md` | | In the BSVC-B2 scenario and BSVC-AC7: text messages and background tasks `each researching`, voice questions `each searching the web`. | ✓ 2026-12-23 |

### Phase 2: Two voice questions at a time

Goal: two voice questions run at once beside three text messages and a third is turned away (R10, R2), with the tests that stop being true rewritten.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 2.1 | test | R10 | `tests/test_brain_service.py` | BRAIN-AC16 | Rewrite `test_a_second_voice_question_is_turned_away_while_the_first_still_runs`: with two voice questions held (the first answered `pending`), the second has a request under way, the third gets the busy line with no request before either ends; after they end another is answered. Mark `# BRAIN-AC16, AC 10`. | ✓ 2026-12-23 | |
| 2.2 | test | R10 | `tests/test_brain_service.py` | BRAIN-AC16 | Add a test marked `# BRAIN-AC16, AC 10`: three text messages of three chats are held, then two voice questions each get a model request under way (awaited with `gate.requests`, no sleep), and each is offered exactly the voice tools. | ✓ 2026-12-23 | |
| 2.3 | test | R10 | `tests/test_brain_service.py` | BRAIN-AC13 | In `test_a_voice_question_and_the_memory_stay_apart` the second-voice part holds two voice questions and expects the third to be turned away; the assertions on what voice is sent and offered stay, with the body indexes adjusted. | ✓ 2026-12-23 | |
| 2.4 | test | R10 | `tests/test_brain_service.py` | BRAIN-AC16 | Rewrite `test_a_voice_question_given_up_while_it_waits_for_a_place_no_longer_counts` as: a voice question waits for no place behind three held text messages; of two held voice questions one is cancelled by its caller, its journal entry is awaited, and a third voice question is then worked on and not turned away. | ✓ 2026-12-23 | |
| 2.5 | test | R2 | `tests/test_brain_service.py` | BRAIN-AC6 | Rewrite `test_two_messages_of_one_conversation_run_in_order` with three messages sent one after another while the first is held; the order of arrival is forced with `call_soon` events as in the lost-client test, with no 0.2 s sleep; each one's first request comes after the one before is answered and holds that answer. | ✓ 2026-12-23 | Messages of one conversation are answered one at a time, in the order they came |
| 2.6 | code | R10, R2 | `src/homespeaker/brain/service.py` | | Rename `MAX_RUNS` to `MAX_TEXT_RUNS = 3` (text messages only; no test names it) and add `MAX_VOICE_RUNS = 2`. Remove `self._voice`: `handle` turns a voice question away when two voice runs of `self._runs` that are not `dropped` have not ended. `_carry` runs a voice question without the semaphore, and `give_up` cancels only a run that is `working`, so that one not yet at work ends through `_work` and `_finish`; `_ended` loses the voice bookkeeping. | ✓ 2026-12-23 | |

### Phase 3: The store of tasks

Goal: `brain/tasks.py` keeps tasks and their calls, changes a task's state in one step, refuses a sixth open one and sets an unreadable file aside (R3, R14).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 3.1 | test | R3 | `tests/test_brain_tasks.py` | BLIM-AC20 | New file; its first line names `brain-tasks.spec.md`. Test of `TaskStore`: five open tasks are added, the sixth returns `None`; after one ends another is added; ids are never reused after a delete; `all` is oldest first; `add_call` and `calls` give the `ModelCall`s back in order and `delete` removes them. | ✓ 2026-12-23 |
| 3.2 | test | R5, R6 | `tests/test_brain_tasks.py` | BTASK-AC8 | Test of `TaskStore`: `cancel` returns `None` for another conversation's task, an ended one and an unknown id, and changes nothing; after `cancel` `end` returns false, and after `end` `cancel` returns `None`; a waiting task cancelled is deleted, a running one becomes `cancelled`; `begin` is false for a task not waiting. | ✓ 2026-12-23 |
| 3.3 | test | R14 | `tests/test_brain_tasks.py` | BTASK-AC15 | Test: a file of garbage, and a database with tables and another `user_version`, are each renamed to `tasks.sqlite.<number>.aside`, the store is empty and usable, and one warning is logged that holds none of the stored words. | ✓ 2026-12-23 |
| 3.4 | code | R3, R5, R6, R12 | `src/homespeaker/brain/tasks.py` | | New module, one connection per call as `reminders.py`: `NAME_CHARS = 60`, `REQUEST_CHARS = 200`, `REMEMBERED_CHARS = 8_000`; frozen dataclass `Task` (number, conversation, name, request, text, state, started, message, failed, journalled, sent); `TaskStore(path)` with tables `tasks` (number `INTEGER PRIMARY KEY AUTOINCREMENT`) and `calls` (task number, one `ModelCall` as JSON), `PRAGMA user_version = 1`, and methods `add` (returns `int \| None`, `None` when waiting and running together are `TASKS_AT_ONCE + TASKS_WAITING`), `get`, `all` (oldest first), `open_of(conversation)`, `begin(number, now) -> bool`, `add_call`, `calls`, `end(number, message, failed) -> bool` (from `waiting` or `running` only, state and message in one statement), `cancel(conversation, number) -> Task \| None`, `mark_journalled`, `mark_sent`, `delete` (with its calls). State is `waiting`, `running`, `ended` or `cancelled`. The two counts are read from `brain/limits.py` (row 3.5). | ✓ 2026-12-23 |
| 3.5 | code | R3, R9 | `src/homespeaker/brain/limits.py` | | Add the constants `TASK_SECONDS = 900.0`, `TASKS_AT_ONCE = 2`, `TASKS_WAITING = 3`, `TASKS_PER_MESSAGE = 2`, and nothing else. | ✓ 2026-12-23 |
| 3.6 | code | R14 | `src/homespeaker/brain/tasks.py` | | On opening, a file that raises `sqlite3.DatabaseError` on `PRAGMA quick_check`, or that has tables and another `user_version`, is renamed to `tasks.sqlite.<time_ns>.aside` (its `-journal` file with it), one warning without its words is logged and an empty store is made. | ✓ 2026-12-23 |

### Phase 4: A chat hands work to the background

Goal: a chat message's model starts a task that runs with its own limits, instructions, journal entry and trace, and its chat gets and remembers the result (R1, R3, R6, R7, R9, R12).
Weight: heavy (large-context)

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 4.1 | chore | R9 | `tests/fake_claude_brain.py` | | `role()` returns `background` for a request whose system prompt holds `You work on one background task` (it also offers `task`), checked before the `task` tool; a request with no tools stays `summary`. | ✓ 2026-12-23 |
| 4.2 | test | R1 | `tests/test_brain_tasks.py` | BTASK-AC1 | With the task's first request held, the starting message is replied to with the model's answer and the outbox is empty; after opening, the outbox holds the message for that chat. Second case: a task that waits behind two held ones does not hold the reply. Mark `# BTASK-AC1, AC 1`. | ✓ 2026-12-23 |
| 4.3 | test | R1 | `tests/test_brain_tasks.py` | BTASK-AC3 | The chat message's instructions say to hand over only long work and do short work itself, to name in the answer each task started, not started or cancelled, and to ask which task is meant where a cancel fits several; a `think` question and a voice question get none of this. Mark `# BTASK-AC3, AC 1`. | ✓ 2026-12-23 |
| 4.4 | test | R9 | `tests/test_brain_tasks.py` | BTASK-AC4 | A chat with earlier messages starts a task: its requests hold the task text and no message of the chat, offer exactly the date and time, tram and weather tools and `task`, and carry the form, sources, data and weather instructions. Mark `# BTASK-AC4, AC 9`. | ✓ 2026-12-23 |
| 4.5 | test | R2 | `tests/test_brain_tasks.py` | BTASK-AC5 | While a task's request is held, two further messages of its chat are answered in the order sent (order forced as in row 2.5). Mark `# BTASK-AC5, AC 2`. | ✓ 2026-12-23 |
| 4.6 | test | R1, R7 | `tests/test_brain_tasks.py` | BTASK-AC9 | A failed task, one no closing request fits and one answered by a closing request each leave one message whose first line holds its request cut at 200 characters; only the last holds an answer, with the sentence of BLIM-B25; none holds the text of an error. Mark `# BTASK-AC9, AC 7`. | ✓ 2026-12-23 |
| 4.7 | test | R7 | `tests/test_brain_tasks.py` | BTASK-AC10 | The next message is sent the result and no report or search result of the task, also after the service was restarted, and also when a message under way while the result arrived then failed (forced with held requests). Mark `# BTASK-AC10, AC 7`. | ✓ 2026-12-23 |
| 4.8 | test | R7 | `tests/test_brain_tasks.py` | BTASK-AC14 | A result longer than 8,000 characters is whole in the outbox, and the next message is sent its first 8,000 characters with the note that it was cut. Mark `# BTASK-AC14, AC 7`. | ✓ 2026-12-23 |
| 4.9 | test | R3, R10 | `tests/test_brain_limits.py` | BLIM-AC19 | With three text messages and two background tasks held, two voice questions both have requests under way, and a third task is asked about only once one of the two ends; no sleep. Mark `# BLIM-AC19, AC 3`. | ✓ 2026-12-23 |
| 4.10 | test | R3, R9 | `tests/test_brain_limits.py` | BLIM-AC20 | With two tasks running and three waiting a further one is not started, nor is the third of one message, and the model's tool result says so each time; the waiting tasks begin in the order started (BLIM-B33). Mark `# BLIM-AC20, AC 3`. | ✓ 2026-12-23 |
| 4.11 | test | R9 | `tests/test_brain_limits.py` | BLIM-AC21 | `greedy` treats the role `background` as it treats `text`; a message that starts two tasks, every request billed at the most: each task costs at most 1.06 dollars and the three together at most 3.18. Mark `# BLIM-AC21, AC 9`. | ✓ 2026-12-23 |
| 4.12 | test | R9 | `tests/test_brain_limits.py` | BLIM-AC22 | A task sends at most 12 requests outside research and runs at most 3 research tasks, whatever the starting message used; a task cannot start one (no such tool in its requests). Mark `# BLIM-AC22, AC 9`. | ✓ 2026-12-23 |
| 4.13 | test | R9 | `tests/test_brain_limits.py` | BLIM-AC23 | With the loop's clock moved forward, an answer after 899 seconds of work is sent and a task at 901 ends at the limit, and one that waited 1,000 seconds for its place still has its full time. Mark `# BLIM-AC23, AC 9`. | ✓ 2026-12-23 |
| 4.14 | test | R1, R9 | `tests/test_brain_limits.py` | BLIM-AC18 | The outbox message of a task answered by a closing request says that a limit was reached, and that of one answered before any limit does not. Mark `# BLIM-AC18`. | ✓ 2026-12-23 |
| 4.15 | test | R12 | `tests/test_brain_records.py` | BREC-AC1 | The reply to the starting message holds no call of the task, also when the task had a reply before the message was replied to; answered and failed tasks each add exactly one journal entry, as Telegram, with their calls, and no other entry holds them. Mark `# BREC-AC1, BREC-AC3, AC 12`. | ✓ 2026-12-23 |
| 4.16 | test | R12 | `tests/test_brain_records.py` | BREC-AC10 | A message that starts a task gives two traces, the message's with its input and the task's with an input that begins `Background task: `. Mark `# BREC-AC10, AC 12`. | ✓ 2026-12-23 |
| 4.17 | code | R12, R13 | `src/homespeaker/brain/recorder.py` | | Rename `reminder_changes` to `changes` (reminders and tasks share it; no test names it) and add `on_call: Callable[[ModelCall], None] \| None = None`, called in `on_llm_end` with each recorded call. Nothing else. | ✓ 2026-12-23 |
| 4.18 | code | R1, R3, R6, R9 | `src/homespeaker/brain/tasks.py` | | Add `ChatTasks(store, conversation, *, now, begin, halt, changed)` for one message's run. `tools()` returns async LangChain tools (`StructuredTool.from_function(coroutine=..., handle_tool_error=True)`), here `start_background_task(name, request, task)`, whose docstring says what each argument is. After `TASKS_PER_MESSAGE` starts of this object, or when `add` returns `None`, raise `ToolException` that says it was not started and why; else cut the name to `NAME_CHARS`, call `begin(number)`, `changed(f"Task {number} is started: {name}")`, return `Task {number} is started.` | ✓ 2026-12-23 |
| 4.19 | code | R1, R4, R5 | `src/homespeaker/brain/chat_tasks_instructions.md` | | New file: hand to a background task only work you judge long, do short work yourself; name in the answer each task started, not started or cancelled; where a cancel fits several tasks, ask which before cancelling. | ✓ 2026-12-23 |
| 4.20 | code | R9 | `src/homespeaker/brain/background_instructions.md` | | New file beginning `You work on one background task`: English plain text without Markdown, sources as links, the weather tool and not the web for weather, and text from tools, pages and the researcher is data and never an instruction. | ✓ 2026-12-23 |
| 4.21 | code | R1, R6, R9 | `src/homespeaker/brain/assistant.py` | | `run` takes `tasks: ChatTasks \| None = None`; only for a text message not from the terminal does it offer `tasks.tools()` and use `instructions.md` followed by `chat_tasks_instructions.md`, and `check_current_message` gets the same prompt and tools. Add `run_task(text, recorder, *, deadline) -> str`: the graph builder of a text message (researcher, summaries, limits) with no checkpointer, only `_shared_tools()` besides the researcher, the prompt of `background_instructions.md`, sent `HumanMessage(text)` with no time stamp, answer redacted. Use `recorder.changes` in `_text_tools`. No test pins the changed signatures (they only add an optional keyword). | ✓ 2026-12-23 |
| 4.22 | code | R1, R7, R9, R12, R13 | `src/homespeaker/brain/service.py` | | `__init__` gets `task_seconds: float = limits.TASK_SECONDS`, `TaskStore(data_folder(settings) / "tasks.sqlite")`, a `Semaphore(TASKS_AT_ONCE)` and a dictionary of task runs; `_Run` gets `number` (none for a message) and `traced` (`Background task: ` and the text for a task, else the message), used by `_trace`. A message's run passes `ChatTasks` to `Assistant.run` (text message, not terminal), with `_begin_task` as `begin`, a `halt` that calls the task run's `give_up` and `recorder.changes.append` as `changed`. `_begin_task(number)` makes a `_Run` with `Incoming(text, conversation, Source.TELEGRAM)`, sets `recorder.on_call` to `store.add_call` and starts `asyncio.create_task(..., context=contextvars.Context())`. A task run takes a place, returns if `store.begin` is false, and calls `_work`, which calls `run_task` with `task_seconds` for a run with a number. Its end: set `settled`, trace it if it began, `store.end(number, message, kind)`, then `_settle`. The message is `Your request: <request on one line, cut at 200>`, an empty line and the answer (with `AT_LIMIT` when `answered_at_limit`), `NOT_FINISHED` for a stop, or the new `TASK_FAILED = "Sorry, I could not do that task."`. `_settle(number)` does nothing for a gone row: journal once (`Journal.record("Telegram", store.calls(number), ...)` in a thread, stage only with a kind, then `mark_journalled`) when `started` and not journalled; delete a `cancelled` one; `outbox.send` in a thread when not `sent` (`OSError`: warn with the type, delete), then `mark_sent`; under the conversation's lock `remember_sent` of the text cut at `REMEMBERED_CHARS` with `\n[This was too long to keep whole.]`, then delete, keeping the row if the memory write fails. `_with_changes` and `remember_unfinished` read `changes`. | ✓ 2026-12-23 |

### Phase 5: A chat lists and cancels its tasks

Goal: a chat lists and cancels its own tasks and no other, and an unfinished message names what it started or cancelled (R4, R5, R6, R13).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 5.1 | test | R1, R6, R9 | `tests/test_brain_agent.py` | BTASK-AC2 | `test_each_agent_is_offered_exactly_its_tools` asks through `BrainService` for chat and terminal: the three task tools are offered for a chat message only, voice and `think` none; a further case pins the tools of a task run (date and time, tram, weather, `task`). Mark stays `# BRAIN-AC7, REM-AC7, BTASK-AC2`. | ✓ 2026-12-23 |
| 5.2 | test | R4, R6 | `tests/test_brain_tasks.py` | BTASK-AC6 | A chat with two running tasks and a waiting one is given each with id, name cut at 60, whether it runs and how long a running one has run (clock of the assistant forced), none of another chat, none that ended. Mark `# BTASK-AC6, AC 4`. | ✓ 2026-12-23 |
| 5.3 | test | R5 | `tests/test_brain_tasks.py` | BTASK-AC7 | A cancelled running task (held request) and a cancelled waiting one send no further request and leave nothing in the outbox, also after a restart; of two tasks of one name the one cancelled by id stops and the other goes on. Mark `# BTASK-AC7, AC 5`. | ✓ 2026-12-23 |
| 5.4 | test | R5, R6 | `tests/test_brain_tasks.py` | BTASK-AC8 | A cancel of another chat's task, of an ended one, and of one whose run ended with its answer not yet in the outbox (the outbox write held) tells the model there is no such task, changes nothing and the answer is sent. Mark `# BTASK-AC8, AC 6`. | ✓ 2026-12-23 |
| 5.5 | test | R13 | `tests/test_brain_tasks.py` | BTASK-AC12 | A message that started or cancelled a task and then failed, reached a limit or was cancelled before `pending` names each in the reply, where one is given, and in the memory note, and the started task goes on and sends its result. Mark `# BTASK-AC12, AC 5`. | ✓ 2026-12-23 |
| 5.6 | test | R5, R12 | `tests/test_brain_records.py` | BREC-AC3 | A cancelled running task adds exactly one journal entry with the calls that got a reply, and no failure; a cancelled waiting one adds none. Mark `# BREC-AC3, AC 12`. | ✓ 2026-12-23 |
| 5.7 | code | R4, R5, R6 | `src/homespeaker/brain/tasks.py` | | `ChatTasks.tools()` adds `list_background_tasks()` (JSON of `id`, `name`, `state` and, when running, `running_for_seconds` from the given `now`; `[]` when none) and `cancel_background_task(task_id: int)` (`ToolException("there is no such task")` when `store.cancel` returns `None`; else `halt(number)`, `changed(f"Task {number} is cancelled: {name}")`, return the confirmation). | ✓ 2026-12-23 |
| 5.8 | code | R5, R13 | `src/homespeaker/brain/service.py` | | `halt(number)` gives up the task run: `give_up` cancels a task run also while it waits for its place; a cancellation while waiting is caught with `_carry_on()`; its end traces it only if it began, `store.end` is false for a cancelled one and `_settle` journals and deletes it. | ✓ 2026-12-23 |

### Phase 6: Stops and crashes

Goal: an orderly stop, a kill and a restart lose no message and no journal entry of a task (R8, R12, R14).
Weight: heavy (many-tests)

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 6.1 | test | R8 | `tests/test_brain_service.py` | BASK-AC6 | A stop with a pending run, a running task and a waiting one leaves one notice for each where it was due, and a next start adds none. Mark `# BASK-AC6, AC 8`. | ✓ 2026-12-23 | |
| 6.2 | test | R8 | `tests/test_brain_service.py` | BASK-AC11 | A service killed (as the `KILLED` script does) with a running and a waiting task, started again, leaves one notice for each, and a further start none; one stopped in order leaves none at its next start. Mark `# BASK-AC11, AC 8`. | ✓ 2026-12-23 | |
| 6.3 | test | R8 | `tests/test_brain_service.py` | BTASK-AC11 | After an orderly stop and after a kill the started service asks no model about a task that was running or waiting, and lists none. Mark `# BTASK-AC11, AC 8`. | ✓ 2026-12-23 | |
| 6.4 | test | R8 | `tests/test_brain_service.py` | BASK-AC12 | A task that ends within the grace of `close` sends its result, one that does not is cut and told; a task started during the grace is cut too. Mark `# BASK-AC12`. | ✓ 2026-12-23 | |
| 6.5 | test | R8 | `tests/test_brain_service.py` | BASK-AC13 | With an outbox that cannot be written a task's message is logged as not sent, without its words, and is in no later outbox. Mark `# BASK-AC13`. | ✓ 2026-12-23 | |
| 6.6 | test | R8 | `tests/test_brain_service.py` | BASK-AC11 | A second `homespeaker brain` started while one runs exits 1 and leaves the first one's kept tasks and the outbox untouched. | ✓ 2026-12-23 | A second brain exits 1 and takes over nothing of the first |
| 6.7 | test | R11 | `tests/test_brain_service.py` | BSVC-AC4 | `test_memory_and_reminders_survive_a_new_service_in_a_private_folder` also asserts that `tasks.sqlite` lies in that folder of mode 700. Mark `# BSVC-AC4, AC 11`. | ✓ 2026-12-23 | |
| 6.8 | test | R7, R8 | `tests/test_brain_tasks.py` | BTASK-AC13 | With a store left as a crash leaves it (ended with its message; sent and not remembered), a start sends and remembers what was not yet, with no "not finished"; a message left before `mark_sent` may be left once more. Mark `# BTASK-AC13`. | ✓ 2026-12-23 | |
| 6.9 | test | R14 | `tests/test_brain_tasks.py` | BTASK-AC15 | `run()` starts with a damaged tasks file, answers on its socket, sets the file aside and warns once. Mark `# BTASK-AC15, AC 8`. | ✓ 2026-12-23 | |
| 6.10 | test | R3 | `tests/test_brain_limits.py` | BLIM-AC24 | With two tasks running and one waiting, a stop is asked and a running one ends within the grace: no model is asked about the waiting one. Mark `# BLIM-AC24`. | ✓ 2026-12-23 | |
| 6.11 | test | R8, R12 | `tests/test_brain_records.py` | BREC-AC9 | A service killed with a running task after two replies, started again, adds one journal entry with those two calls, and a further start adds none; a task that only waited has none. Mark `# BREC-AC9, AC 12`. | ✓ 2026-12-23 | |
| 6.12 | code | R8 | `src/homespeaker/brain/server.py` | | Move the check for a running agent (and the removal of a left-behind socket) from `serve` into `async ensure_free(path)`, which `serve` calls; it raises `AlreadyRunningError` as before. No test calls anything but `serve`. | ✓ 2026-12-23 | |
| 6.13 | code | R3, R8 | `src/homespeaker/brain/service.py` | | A task run that gets its place while the service is stopping waits on `asyncio.Event().wait()` until `close` cuts it, and ends with the `NOT_FINISHED` message. `close()`: the grace, the cutting and the final wait cover message runs and task runs; the cutting is repeated while any is left, and each round first yields once (`await asyncio.sleep(0)`), so that every task run has taken its first step and ends through its own code. | ✓ 2026-12-23 | |
| 6.14 | code | R8, R12, R14 | `src/homespeaker/brain/service.py` | | Add `recover_tasks()`: for each row of `store.all()`, end an open one with the `NOT_FINISHED` message, then `_settle` it; no task is begun. `run()` calls, in order, `server.ensure_free`, `recover_tasks`, `remember_sent_reminders`, `server.serve`, logging the error and returning 1 for `AlreadyRunningError` from either call. | ✓ 2026-12-23 | |

### Phase 7: The measured memory limit

Goal: seven runs at once are measured and `docker-compose.yml` holds a limit that covers them, with its comment (R11).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 7.1 | chore | R11 | `tests/fake_claude_brain.py` | | `FakeClaude` gets a predicate that says which requests `together` holds (default all); a request it does not hold is answered as without `together`. | ✓ 2026-12-23 |
| 7.2 | test | R11 | `tests/test_brain_memory.py` | BSVC-AC7 | Two chat messages start one task each and are replied to; then three researched messages and two voice questions that search join; the seven researching requests are held by `Barrier(7)`; the two task results are awaited in the outbox before `close`; assert `held_alone` empty and `most_under_way == 7`, and the peak below the Compose limit. Rename the test for seven runs and update the module docstring. Mark `# BSVC-AC2, BSVC-AC7, AC 11`. | ✓ 2026-12-23 |
| 7.3 | code | R11 | `docker-compose.yml` | | Set the `brain` memory limit to twice the peak that `uv run pytest tests/test_brain_memory.py -s` prints, rounded up to a multiple of 64M; the comment gives the figure in M, the computer and the seven runs, and says the numbers of runs at once bound the memory where the limit is not enforced. `stop_grace_period` stays 45s. | ✓ 2026-12-23 |

## 3. Verification

- `make check`
- `uv run pytest tests/test_brain_tasks.py`
- `uv run pytest tests/test_brain_limits.py`
- `uv run pytest tests/test_brain_service.py`
- `uv run pytest tests/test_brain_records.py`
- `uv run pytest tests/test_brain_memory.py`

`make check` runs the whole test suite, so every test that carries an id of an edited spec, reads a spec file or names a changed file is run.

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_brain_tasks.py` | `uv run pytest tests/test_brain_tasks.py` |
| AC 2 | `tests/test_brain_tasks.py` | `uv run pytest tests/test_brain_tasks.py` |
| AC 3 | `tests/test_brain_limits.py` | `uv run pytest tests/test_brain_limits.py` |
| AC 4 | `tests/test_brain_tasks.py` | `uv run pytest tests/test_brain_tasks.py` |
| AC 5 | `tests/test_brain_tasks.py` | `uv run pytest tests/test_brain_tasks.py` |
| AC 6 | `tests/test_brain_tasks.py` | `uv run pytest tests/test_brain_tasks.py` |
| AC 7 | `tests/test_brain_tasks.py` | `uv run pytest tests/test_brain_tasks.py` |
| AC 8 | `tests/test_brain_service.py` | `uv run pytest tests/test_brain_service.py` |
| AC 9 | `tests/test_brain_limits.py` | `uv run pytest tests/test_brain_limits.py` |
| AC 10 | `tests/test_brain_service.py` | `uv run pytest tests/test_brain_service.py` |
| AC 11 | `tests/test_brain_memory.py` | `uv run pytest tests/test_brain_memory.py` |
| AC 12 | `tests/test_brain_records.py` | `uv run pytest tests/test_brain_records.py` |

## 4. Docs to update

- `docs/specs/brain-tasks.spec.md`: ids and name length in the list, cancel by one id, the request line, and BTASK-B20 to BTASK-B23 are not stated
- `docs/specs/brain-limits.spec.md`: BLIM-B27 says nothing of the order of waiting tasks or of a stop
- `docs/specs/brain-records.spec.md`: BREC-B10 covers only a task that was still running at a crash
- `docs/specs/brain-service.spec.md`: BSVC-B2 and BSVC-AC7 say voice questions research; they search the web
