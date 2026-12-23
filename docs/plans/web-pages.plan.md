---
task: web-pages
complexity: complex
status: planned
specs: [docs/specs/brain.spec.md, docs/specs/brain-limits.spec.md, docs/specs/brain-tasks.spec.md, docs/specs/brain-records.spec.md, docs/specs/brain-client.spec.md, docs/specs/voice-hand-over.spec.md, docs/specs/question-journal.spec.md]
---

# Plan: web pages are really read, and two faults at a full disk and at a stop

## 0. Hand-off

- Triage note: `docs/tasks/web-pages.triage.md`; discovery hand-off: `docs/tasks/web-pages.handoff.md`
- Specs read: `docs/specs/brain.spec.md`, `docs/specs/brain-limits.spec.md`, `docs/specs/brain-tasks.spec.md`, `docs/specs/brain-records.spec.md`, `docs/specs/brain-client.spec.md`, `docs/specs/voice-hand-over.spec.md`, `docs/specs/question-journal.spec.md` (lines 80-183)
- Why this design: the page limit is one constant and the money check already holds the bounds at it. A running service keeps the end of a background task in memory and treats the task store as a copy for a restart, so a failing disk holds back neither the place, the message nor the journal entry. A spoken question cut by a stop gets the reply that the gateway already handles for a brain that went away, so `gateway/` is not touched.
- Complexity is measured as `complex`: more than 12 task rows, more than 6 test rows, more than 10 files, more than 200,000 bytes of files and specs, and one heavy phase.
- Files opened beyond the reading list: `src/homespeaker/agent_evaluation.py` (held prices, for the money figures), `tests/test_journal.py`, `tests/test_brain_tasks.py`, `tests/test_gateway_hand_over.py` and `tests/test_outbox.py` (what pins the changed code and where the new tests go), `README.md` and `docs/setup-guide.md` (searched for documents made false), `tempergraph.commands.json`.

### Design, phase 1

- `src/homespeaker/brain/instructions.md` (after line 7) and `background_instructions.md` (after line 6) each get the line: `- When you know the address of an official page that should hold the answer, give it to the researcher in full, beginning with https://. It can open an address that your task gives, and searches when the page is not there.` The voice and researcher instructions stay.
- `src/homespeaker/brain/limits.py`: `TEXT_PAGE_TOKENS = 25_000`. Nothing else: the money check prices a research request from this constant, and `web_tools` already asks for direct calls. The role and content of R2 hold today; only a test is added.
- Tests that pin the old limit: `tests/test_brain_agent.py` line 214 and `tests/test_brain_limits.py` line 219 (`5_000` to `25_000`).
- Money figures that move (held prices: Sonnet 2/10, cache write 2.50; Haiku 0.10/0.50, write 0.125, over 100,000 input tokens 0.50/2.50, write 0.625), in `tests/test_brain_limits.py`: line 459, the research closing cost, 0.3225 to 0.4725 (the ADR's 0.32 is no longer it); lines 467-477, BLIM-AC26, recalibrate `billed` so each case still discriminates (by these prices about 300,000 for the first, sent, and 360,000 for the third, closed, which would be sent if the answering closing request were priced at Haiku's; the second stays); lines 592-593, the comment holds for the `voice` case of BLIM-AC28 only, as a research request is now estimated over 100,000 tokens. Lines 436-445 and 509-533 pass `page_tokens` themselves and do not move. If another money figure fails, recalibrate its usage and keep what it discriminates.
- BLIM-AC30 test (U9): answering model `claude-sonnet-5-6` and `claude-haiku-5-5`, researcher `claude-haiku-5-5`, first reply billed 50,000 input (cache write) and 8,000 output tokens with a `task` call; the research request is not closing. Add the case with three tasks handed out after a summary (the highest spending, about 0.93 dollars), and the second scenario of BLIM-B40 (50 seconds left, closing).
- BLIM-AC21 now also says "answered": the test at `tests/test_brain_limits.py` lines 1117-1143 also asserts that each task's outbox message holds the closing request's words.
- R6 (AC 4) has no test of its own: the criterion says that the operator checks it with the real models. If the proof table needs a row for AC 4, name the test of R1 or R3 with `AC 4` and say in the code report that it proves only what the check rests on and that the check is still open.

### Design, phase 2 (`src/homespeaker/brain/service.py`)

- `handle` no longer raises `CancelledError` for `run.stopped`; it returns the reply. A request that arrives after the stop was asked is still refused, as now.
- `_finish`: `journalled = run.pending or run.lost or run.terminal`; `run.stopped` leaves the condition.
- `_reply`: where `answer is None`, `run.stopped`, `not kind` and the source is `VOICE`, the reply is `NOT_REACHED` (from `brain/messages.py`) as `text` and `spoken`, `Failure("connection", "CancelledError")` and the run's calls. A text message or `think` already gets the right reply from the branch for an empty kind. `not kind` keeps a run that failed on its own at its own reply (R15).
- A pending run still gets `NOT_FINISHED` through the outbox, and the trace of a stopped voice run still says stage `brain` (BREC-B9 asks only for a stage and a kind).
- The reply reaches the socket before the process ends: `run()` already awaits `listening.wait_closed()` after `close()`. `server.py`, `client.py` and `cli.py` do not change.
- A caller that goes away after the brain left the entry to it and before reading the reply leaves no entry, as today.
- Tests: BASK-AC14 and BASK-AC15 (`tests/test_brain_service.py`; the test plays the text caller, as no shipped program but `think` waits for a text reply); BREC-AC3, no brain entry for a waiting caller and one for `think` (`tests/test_brain_records.py`); HAND-AC11 with the ruling's test through the gateway's own code (`tests/test_gateway_hand_over.py`): a real `BrainService` served with `server.serve`, its request held, then `close(grace=0)`; the text agent's answer is spoken and the journal holds one entry with both agents' calls and no failure.
- Follow-up for the code report, not a row: the comment in `src/homespeaker/gateway/hand_over.py` (lines 48-50) that the brain's service never names the stage `connection` becomes untrue.

### Design, phase 3 (`src/homespeaker/journal.py`)

- `Journal.record` returns `bool`: `True` when there is nothing left to try (written, or the month's file is full, U7), `False` when the write failed. It still never raises and warns once, with today's text for both (`tests/test_journal.py` line 140 pins it). `gateway/`, `telegram/` and `unanswered/` ignore the value and need no change.
- `_append` returns `False` for a full month and raises `OSError` when `os.write` takes fewer bytes than the line.
- Before writing, a file that does not end in a newline (a torn line) gets one in front of the new line, in the same single write (`os.O_RDWR`, `os.fstat`, `os.pread`), so the later try can be read. An empty line is already skipped by `read`.
- A late entry is dated when it is written and may fall into a later month; no behaviour asks for the task's date.
- Tests in `tests/test_journal.py`, under BREC-AC24: the three results of `record`, a short write as a failure, and a readable entry after a torn line.

### Design, phase 4 (`service.py` and `tasks.py` of `src/homespeaker/brain/`)

The record in memory. A dataclass `_Ending` beside `_Run`, held in `BrainService._endings` by task number until everything is done: `number`, `conversation`, `message` (`None` for a cancelled task), `failed`, `calls`, the flags `kept` (the store has the end), `journalled` (written, or none due), `sent`, `remembered`, an `asyncio.Lock`, and which steps have already warned.

The run.
- `_carry_task` catches `sqlite3.Error` of `store.begin` and ends the task as failed, with the error's type name as its kind (U11: stage `brain`, kind such as `OperationalError`, in the journal and in warnings).
- `_end_task` returns the `_Ending`, or `None` for a task cancelled before it began. It marks the number as over in the store, takes `calls` from `run.recorder.model_calls`, takes a journal entry as due where `run.began or kind`, traces on the same condition, and writes the end to the store at once, catching its errors.
- `_halt_task` sets a new flag `_Run.cancelled` before `give_up()`, so that a cancelled task is told from a stopped one without reading the store.
- `recorder.on_call` becomes a service method that catches `sqlite3.Error` of `add_call` and warns, so the run goes on and the call stays in memory (R12). Nothing then depends on what LangChain does with an error of a callback.
- `_begin_task` no longer reads the new row: `ChatTasks` passes it number, conversation, request and task text (type of `begin`: `Callable[[int, str, str, str], None]`; no test constructs `ChatTasks`). So no waiting row is left without a run.

The store (`TaskStore`). A set in memory of numbers whose run is over, filled by `run_over(number)` and emptied by `delete`. `add` (its count of open tasks), `open_of` and `cancel` leave these numbers out (`number NOT IN (SELECT value FROM json_each(?))`); `end` and `all` do not. The tables and `_VERSION` stay, so tasks kept by the old code are read as before.

Settling (`_settle(ending)`, under the ending's lock, returning at once if the ending is gone). It reads nothing from the store. Each step is skipped once done:
1. Write to the store what is done (`end` if not `kept`, then `mark_journalled`, `mark_sent`), in one helper that catches `sqlite3.Error`. No mark is written before the end is. Repeat the helper after steps 2 and 3.
2. Journal entry: `journalled = journal.record(...)` in a thread. Failure does not stop the next steps (BTASK-B26).
3. Message: `outbox.send`; on `OSError` warn and return, keeping the ending. It is no longer deleted.
4. Memory: `remember_sent` under the conversation's lock, cut as now; on an exception warn and return.
5. Where the entry, the message and the memory are done, `store.delete` (catching `sqlite3.Error`), then drop the ending.

A step warns once for each task, by the error's type only, so that a retry every few seconds does not fill the log. No line holds words of the message.

Trying again (U8, U5). A constant `TASK_CHECK_SECONDS = 5.0`, read at each turn of the loop so that a test can shorten it. `watch_tasks()` sleeps and calls `settle_ended_tasks()`, which starts with `_keep` a `_settle` for every ending whose lock is free, so one that waits for a busy chat delays no other. `run()` starts it beside `watch_reminders` and cancels it before `close()`. The tries have no limit in number.

Stop (BTASK-B27). In `close()`, after the runs have ended and the background work is done, await `_settle` once for each ending left, then drain the background work again. It ends whatever those tries give.

Start. `recover_tasks` builds an `_Ending` from each kept row and settles it, one path with the running service: an open row gets `NOT_FINISHED` and `kept=False`; a cancelled row no message; an entry is due where `not journalled and (started is not None or failed is not None)`, which adds that of a task whose run could not begin. A failing write at start is caught; a store that cannot be opened or read still ends the start, and Compose restarts the service. A kept message is sent as it is, with no further word that the task was not finished (BTASK-B21).

Accepted limits, for the code report (ruling U6, no second store): a store that takes no write until after a restart can leave a second message of a task, or `not finished` after its answer; an entry written whose mark the store never took is added once more at that start; a task whose run could not begin and whose end the store never took is then a task that only waited. A failed `outbox.send` can leave its `.tmp` file, as a reminder's retry does today: a follow-up, not part of this task.

Tests of phase 4. Force each failure, never by timing: the store by wrapping `TaskStore._connect` (raise `sqlite3.OperationalError`, or `PRAGMA query_only = ON` to fail writes only); the journal and the outbox by a file where their folder belongs; the memory by replacing `Assistant.remember_sent`. One test through `service_on_socket()` proves that `run()` starts the loop.
- `tests/test_brain_tasks.py`: BTASK-AC16 (begin, run and end; a waiting task begins, a further one is not refused, list and cancel do not know it), BTASK-AC17, BTASK-AC18, BTASK-AC10 (memory takes no write, also after a restart), BTASK-AC13 (stop with an outbox that takes nothing, then start).
- `tests/test_brain_records.py`: BREC-AC24 (journal back while running; a full month gets nothing), BREC-AC25, BREC-AC9 (stop with a journal that takes nothing, then start; a further start adds none; a run that could not begin).
- `tests/test_brain_service.py`: BASK-AC11 (stopped before the store took the end). Lines 1184-1211, BASK-AC13, pin the old dropping of a task's message: keep the dropping for the pending run only (one warning, never sent) and move the task's part to BTASK-AC17.

### What discovery left, not covered above

- An address that the answering model writes counts as given to the researcher (the ADR's risk on page addresses); no behaviour, no change. A PDF is not cut to the page limit, as BLIM-AC9 and BLIM-AC21 already leave out.
- U10 is settled under Docs to update.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | The instructions of a chat message's model and of a background task's model say to give the researcher the complete address, beginning with `https://`, of an official page that should hold the answer, where the model knows it | BRAIN-B33, BRAIN-AC25 |
| R2 | AC 1 | The first message of the researcher's first request is a user message holding exactly the words that the model wrote for the task | BRAIN-B10, BRAIN-AC26 |
| R3 | AC 2 | A research task reads at most 25,000 tokens of a page and a spoken question 2,500, and web search and page reading are called directly only | BLIM-B18, BLIM-B19, BLIM-B39, BLIM-AC12, BLIM-AC29 |
| R4 | AC 3 | Billed at the most, with the researcher on any model with a held price and no PDF read, a text message and a background task each cost at most 1.06 dollars and are still answered | BLIM-B12, BLIM-B30, BLIM-AC9, BLIM-AC21 |
| R5 | AC 3 | With Haiku 5.5 as the researcher, where the first reply of a message's or task's run hands a task over with 60 seconds or more left, that first research request is not a closing request | BLIM-B40, BLIM-AC30 |
| R6 | AC 4 | The shipped instructions and page limit, on which the operator's check with the real models rests, are those of R1 and R3 | BRAIN-B33, BLIM-B18 |
| R7 | AC 5 | A background task whose run has ended counts neither as running nor waiting and is neither listed nor cancellable, also where the kept tasks failed as its run began, ran or ended | BTASK-B24, BTASK-AC16, BTASK-B14 |
| R8 | AC 6 | The chat of a task gets one message, the answer or that the task could not be done, while the service runs and as soon as the outbox takes files, whatever the kept tasks or the journal do; a message's own late result is still dropped | BTASK-B15, BTASK-B25, BTASK-B26, BTASK-AC17, BASK-B16, BASK-AC13 |
| R9 | AC 6 | What was sent about a task is remembered by a later try where the memory took no write, else at the next start | BTASK-B17, BTASK-AC10 |
| R10 | AC 6 | A stop tries once more what is left of an ended task and ends also where the disk takes nothing; a start sends what the kept tasks hold, or that the task was not finished | BTASK-B27, BTASK-B21, BASK-B14, BTASK-AC18, BTASK-AC13, BASK-AC11 |
| R11 | AC 7 | The journal entry of a background task is tried until written, once, except into a full month's file; a start adds a missing one | BREC-B31, BREC-B10, BREC-AC24, BREC-AC9 |
| R12 | AC 7 | A task's entry added while its service runs holds every model call of the task that got a reply, also one the kept tasks did not take | BREC-B32, BREC-AC25 |
| R13 | AC 8 | A `voice` question cut short by a stop while its caller waits is replied to as unreachable, stage `connection`, with the run's calls; the brain adds no entry and the gateway adds one, with the text agent's answer | BASK-B17, BREC-B4, HAND-B15, BASK-AC14, HAND-AC11, BREC-AC3 |
| R14 | AC 8 | A text message or `think` question cut short by a stop while its caller waits is replied to as unfinished, stage `brain`, with its changes and calls; the brain adds an entry for `think` only | BASK-B18, BREC-B4, BASK-AC15 |
| R15 | AC 9 | A crashed, cancelled, pending or lost run, and one that had failed on its own before the stop reached it, is replied to and journalled as before | BREC-B4, BREC-AC3 |

## 2. Phases

### Phase 1: Pages are really read

Goal: both answering models are told to give complete addresses, the researcher reads 25,000 tokens a page, and the spending bounds and the first research request hold at that limit (R1 to R6).
Weight: light

### Phase 2: A stop answers the caller who waits

Goal: a run cut short by a stop replies to its waiting caller, so that each such question has one journal entry (R13 to R15).
Weight: light

### Phase 3: The journal says whether an entry is done

Goal: a writer of the journal can tell an entry that must be tried again from one that is done, and a torn line spoils no later entry (R11).
Weight: light

### Phase 4: The end of a background task is kept until it is done

Goal: a failing store, journal, outbox or memory frees the task's place at once and delays, but never loses, its message and its journal entry while the service runs (R7 to R12).
Weight: heavy (refactor)

## 3. Verification

- `uv run pytest`
- `make check`

## 4. Docs to update

- `docs/adr/smart-agent-on-a-narrowed-deep-agents-harness.adr.md`: its figures count 5,000 tokens a page for a research task. An accepted record takes one pointer line only: under `## Consequences`, before the table, say that the figures count 5,000 tokens a page for a research task, that the limit in force is that of BLIM-B18, and that the bounds are held by BLIM-B12 and BLIM-B30, not by these figures
