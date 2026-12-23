---
task: background-tasks
complexity: complex
status: planned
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
| R12 | AC 12 | Each task that ran adds one journal entry, also after a crash, none of its calls is in the starting message's reply or entry, and it is a trace of its own that begins `Background task: ` | BREC-B1, BREC-B4, BREC-B9, BREC-B10, BREC-AC1, BREC-AC3, BREC-AC8, BREC-AC9 |
| R13 | AC 1, AC 5 | A message that started or cancelled a task and then did not finish names it in the reply and in the memory note, and the task goes on | BTASK-B20, BTASK-AC12 |
| R14 | AC 8 | A damaged or unreadable store of tasks is set aside and the service starts | BTASK-B23, BTASK-AC15 |

## 2. Phases

### Phase 1: The specs say what was decided

Goal: the specs state every behaviour of section 0 that they do not state yet (spec texts under **Spec changes**), before any code.
Weight: light

### Phase 2: Two voice questions at a time

Goal: two voice questions run at once beside three text messages and a third is turned away (R10, R2), with the tests that stop being true rewritten.
Weight: light

### Phase 3: The store of tasks

Goal: `brain/tasks.py` keeps tasks and their calls, changes a task's state in one step, refuses a sixth open one and sets an unreadable file aside (R3, R14).
Weight: light

### Phase 4: A chat hands work to the background

Goal: a chat message's model starts a task that runs with its own limits, instructions, journal entry and trace, and its chat gets and remembers the result (R1, R3, R6, R7, R9, R12).
Weight: heavy (large-context)

### Phase 5: A chat lists and cancels its tasks

Goal: a chat lists and cancels its own tasks and no other, and an unfinished message names what it started or cancelled (R4, R5, R6, R13).
Weight: light

### Phase 6: Stops and crashes

Goal: an orderly stop, a kill and a restart lose no message and no journal entry of a task (R8, R12, R14).
Weight: heavy (many-tests)

### Phase 7: The measured memory limit

Goal: seven runs at once are measured and `docker-compose.yml` holds a limit that covers them, with its comment (R11).
Weight: light

## 3. Verification

- `make check`

## 4. Docs to update

- `docs/specs/brain-tasks.spec.md`: ids and name length in the list, cancel by one id, the request line, and BTASK-B20 to BTASK-B23 are not stated
- `docs/specs/brain-limits.spec.md`: BLIM-B27 says nothing of the order of waiting tasks or of a stop
- `docs/specs/brain-records.spec.md`: BREC-B10 covers only a task that was still running at a crash
- `docs/specs/brain-service.spec.md`: BSVC-B2 and BSVC-AC7 say voice questions research; they search the web
