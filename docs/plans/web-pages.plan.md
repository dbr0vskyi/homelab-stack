---
task: web-pages
complexity: complex
status: completed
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

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 1.1 | test | R1, R6 | `tests/test_brain_agent.py` | BRAIN-AC25 | A new test, marked `# BRAIN-AC25, AC 1, AC 4`: the system text of a text message's request and of a background task's request each hold the whole line of the design on complete addresses beginning with `https://`. It proves only what the operator's check of AC 4 rests on | ✓ 2026-12-23 | |
| 1.2 | test | R2 | `tests/test_brain_agent.py` | BRAIN-AC26 | A new test, marked `# BRAIN-AC26, AC 1`: with a `task` call whose description has several lines and an address, the first message of the researcher's first request has the role `user` and exactly those words as its content | ✓ 2026-12-23 | The researcher is given the model's words for the task unchanged, as a user message |
| 1.3 | test | R3, R6 | `tests/test_brain_agent.py` | BLIM-AC12 | In `test_the_researcher_is_asked_the_way_the_answering_model_is`, `max_content_tokens` of `web_fetch` goes from `5_000` to `25_000`; add `BLIM-AC12` to its comment | ✓ 2026-12-23 | |
| 1.4 | test | R3, R6 | `tests/test_brain_limits.py` | BLIM-AC12 | In `test_the_sixth_request_of_a_research_task_closes_and_its_words_are_the_report`, `max_content_tokens` goes from `5_000` to `25_000`; add `AC 2, AC 4` to its comment (for AC 4 it proves only the limit that the operator's check rests on) | ✓ 2026-12-23 | |
| 1.5 | test | R3 | `tests/test_brain_limits.py` | BLIM-AC29 | Assert `allowed_callers == ["direct"]` for `web_search` and `web_fetch`, in the research test of row 1.4 and in the voice test that reads `max_content_tokens == 2_500`; mark both `BLIM-AC29` | ✓ 2026-12-23 | Web search and page reading of a research task and of a voice question allow direct calls only |
| 1.6 | test | R4 | `tests/test_brain_limits.py` | BLIM-AC9 | In `test_the_cost_kept_for_the_closing_requests_is_that_of_the_decision_record`, the research closing cost goes from 0.3225 to 0.4725; rename it to `test_the_cost_kept_for_the_closing_requests_follows_the_page_limit`, as the record's figure counts 5,000 tokens, and mark it `# BLIM-AC9, AC 3`. The voice and answering figures stay, and so does `test_the_most_cost_is_that_of_the_decision_record`, which passes `page_tokens` itself | ✓ 2026-12-23 | |
| 1.7 | test | R4 | `tests/test_brain_limits.py` | BLIM-AC26 | Recalibrate `billed` of `test_each_request_is_priced_at_the_model_it_goes_to`: about 300,000 for the first case (sent) and 360,000 for the third (closed, and sent if the answering model's closing request were priced at Haiku's); the second stays; correct the dollar figures in the case comments. In `test_a_web_request_that_the_sum_may_count_as_long_is_not_sent_at_the_edge`, the comment says that the estimate below 100,000 tokens holds for the `voice` case only, as a research request is now estimated over it. If another money figure of the file fails, recalibrate its usage and keep what it discriminates | ✓ 2026-12-23 | Each request is priced at the prices of the model it goes to |
| 1.8 | test | R4 | `tests/test_brain_limits.py` | BLIM-AC21 | In `test_billed_at_the_most_a_message_and_its_two_tasks_stay_within_their_spending`, also assert that each of the two tasks' outbox messages holds the closing request's words (`Words.`); add `AC 3` to its comment | ✓ 2026-12-23 | A background task billed at the most is still answered by a closing request |
| 1.9 | test | R5 | `tests/test_brain_limits.py` | BLIM-AC30 | A new test, marked `# BLIM-AC30, AC 3`, with `claude-sonnet-5-6` and `claude-haiku-5-5` answering and `claude-haiku-5-5` researching: a first reply billed 50,000 input tokens (cache write) and 8,000 output tokens holds a `task` call, and the first research request is not closing. Cases: one task; three tasks handed out after a summary (the highest spending, about 0.93 dollars); 50 seconds left, where it is closing (second scenario of BLIM-B40) | ✓ 2026-12-23 | A first research request with 60 seconds or more left is sent as an ordinary request |
| 1.10 | code | R1, R6 | `src/homespeaker/brain/instructions.md` | | After line 7 add: `- When you know the address of an official page that should hold the answer, give it to the researcher in full, beginning with https://. It can open an address that your task gives, and searches when the page is not there.` | ✓ 2026-12-23 | |
| 1.11 | code | R1, R6 | `src/homespeaker/brain/background_instructions.md` | | After line 6 add the same line as row 1.10 | ✓ 2026-12-23 | |
| 1.12 | code | R3, R4, R5, R6 | `src/homespeaker/brain/limits.py` | | Set `TEXT_PAGE_TOKENS = 25_000`; `VOICE_PAGE_TOKENS` and everything else stay | ✓ 2026-12-23 | |
| 1.13 | docs | R3, R4 | `docs/adr/smart-agent-on-a-narrowed-deep-agents-harness.adr.md` | | Under `## Consequences`, before the table, add one pointer line: the figures count 5,000 tokens a page for a research task, the limit in force is that of BLIM-B18, and the bounds are held by BLIM-B12 and BLIM-B30, not by these figures | ✓ 2026-12-23 | |
| 1.14 | test | R4 | `tests/test_brain_limits.py` | BLIM-AC26 | A new case of `test_each_request_is_priced_at_the_model_it_goes_to` in which a research request no longer fits because of what it can read again of pages of 25,000 tokens; the third case's `billed` goes to 350,000, so that it still discriminates; the research request of the record's test takes `read_again=0.11` and costs 0.4925; the highest case of BLIM-AC30 comes to about 0.96 dollars | ✓ 2026-12-23 | |
| 1.15 | chore | R4 | `tests/fake_claude_brain.py` | | A research request billed at the most reads 1,100,000 tokens again, 0.11 dollars | ✓ 2026-12-23 | |
| 1.16 | code | R4, R5 | `src/homespeaker/brain/limits.py` | | Set `RESEARCH_READ_AGAIN = 0.11`: by the method of the decision record, worked out for pages of 25,000 tokens (row 1.12's "everything else stays" gives way to this) | ✓ 2026-12-23 | |
| 1.17 | docs | R4 | `docs/adr/smart-agent-on-a-narrowed-deep-agents-harness.adr.md` | | The research request's amount read again goes from 0.08 to 0.11, with the sums that hold it (0.49, 0.81 and 1.47), and the line above the table says that this amount counts 25,000 tokens a page | ✓ 2026-12-23 | |

### Phase 2: A stop answers the caller who waits

Goal: a run cut short by a stop replies to its waiting caller, so that each such question has one journal entry (R13 to R15).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 2.1 | test | R13 | `tests/test_brain_service.py` | BASK-AC14 | A new test, marked `# BASK-AC14, AC 8`: `close(grace=0)` while a `voice` caller waits and the run's second request is held. `handle` returns `NOT_REACHED` as `text` and `spoken`, `Failure("connection", "CancelledError")`, the run's one model call and no text of an error | ✓ 2026-12-23 | |
| 2.2 | test | R14 | `tests/test_brain_service.py` | BASK-AC15 | A new test, marked `# BASK-AC15, AC 8`, for a text message and a `think` request (`terminal=True`; the test plays the text caller): after a stop `handle` returns the sentence that it could not finish with each reminder and task that the run changed, `Failure("brain", "CancelledError")`, the run's model calls and no text of an error | ✓ 2026-12-23 | |
| 2.3 | test | R13, R14 | `tests/test_brain_records.py` | BREC-AC3 | A new test, marked `# BREC-AC3, AC 8`: a stop that cuts short a spoken question and a chat message whose callers wait adds no journal entry of the brain; one that cuts short a waiting `think` question adds one with its calls | ✓ 2026-12-23 | |
| 2.4 | test | R15 | `tests/test_brain_records.py` | BREC-AC3 | A new test, marked `# BREC-AC3, AC 9`: a chat message's run that failed on its own, held in `remember_unfinished` while `close(grace=0)` is asked, returns its own failed reply (its kind, not `CancelledError`) to the waiting caller, and the brain adds no entry | ✓ 2026-12-23 | |
| 2.5 | test | R15 | `tests/test_brain_records.py` | BREC-AC3 | Add `AC 9` to the comment of `test_work_that_no_caller_records_is_journalled_once`, which already pins the single entry of a `think`, a pending, a cancelled (its caller gone) and a stopped pending run; a crash is pinned by `test_a_killed_service_leaves_nothing_about_its_run` in `tests/test_brain_service.py` | ✓ 2026-12-23 | A pending, cancelled or lost run and one of `think` are journalled once, as before |
| 2.6 | test | R13 | `tests/test_gateway_hand_over.py` | HAND-AC11 | A new test, marked `# HAND-AC11, BASK-AC14, AC 8`, through the gateway's own code: a real `BrainService` served with `server.serve`, its request held after one reply, then `close(grace=0)`. The text agent's answer is spoken, and the journal holds one entry with both agents' calls and no failure | ✓ 2026-12-23 | |
| 2.7 | code | R13, R14, R15 | `src/homespeaker/brain/service.py` | | `handle` no longer raises `CancelledError` for `run.stopped` and returns the reply (a request arriving after the stop was asked is still refused). `_finish` takes `journalled = run.pending or run.lost or run.terminal`. `_reply`, where `answer is None`, `run.stopped`, `not kind` and the source is `VOICE`, returns `NOT_REACHED` (imported from `brain/messages.py`) as `text` and `spoken` with `Failure("connection", "CancelledError")` and the run's calls; other cases stay. A pending run still gets `NOT_FINISHED` through the outbox, and the trace of a stopped voice run keeps stage `brain` | ✓ 2026-12-23 | |

### Phase 3: The journal says whether an entry is done

Goal: a writer of the journal can tell an entry that must be tried again from one that is done, and a torn line spoils no later entry (R11).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 3.1 | test | R11 | `tests/test_journal.py` | BREC-AC24 | A new test, marked `# BREC-AC24, AC 7`: `record` returns `True` for a written entry, `True` for a month's file that is full (nothing added) and `False` where a file stands in place of the journal's folder, and raises in none | ✓ 2026-12-23 |
| 3.2 | test | R11 | `tests/test_journal.py` | BREC-AC24 | A new test, marked `# BREC-AC24, AC 7`: with `os.write` replaced to write only part of the line, `record` returns `False`; with it restored, the next `record` returns `True` and `read` gives that entry | ✓ 2026-12-23 |
| 3.3 | test | R11 | `tests/test_journal.py` | BREC-AC24 | A new test, marked `# BREC-AC24, AC 7`: after a torn line with no newline at the end of the month's file, the next entry is read back whole | ✓ 2026-12-23 |
| 3.4 | code | R11 | `src/homespeaker/journal.py` | | `record` returns `bool`: `True` when nothing is left to try (written, or the month's file is full), `False` when the write failed; it still never raises and warns once, with today's text for both (`The journal cannot be written: OSError` for a full month). `_append` returns `False` for a full month, which `record` turns into `True`, and raises `OSError` when `os.write` takes fewer bytes than the line. The callers in `gateway/`, `telegram/` and `unanswered/` ignore the value and do not change; no test pins the `None` return | ✓ 2026-12-23 |
| 3.5 | code | R11 | `src/homespeaker/journal.py` | | `_append` opens with `os.O_RDWR \| os.O_CREAT \| os.O_APPEND`, and where the file (`os.fstat`, `os.pread` of its last byte) is not empty and does not end in a newline, puts one in front of the new line, in the same single `os.write` | ✓ 2026-12-23 |
| 3.6 | test | R11 | `tests/test_journal.py` | JRN-AC20 | A new test, marked `# JRN-AC20`: an entry given `task_began` is written once, also where it is added again in a later month than the one that holds it, and only such a line holds `task_began` | ✓ 2026-12-23 |
| 3.7 | code | R11 | `src/homespeaker/journal.py` | | Every entry is dated with the time it is written. `Entry` and `record` get the optional `task_began`, left out of the line where none is given; `record` adds nothing where an entry of the same source and `task_began` is in a kept month from that of `task_began` on. This takes the place of the phase 4 design's accepted limit of a second entry after a mark that was not kept | ✓ 2026-12-23 |
| 3.8 | docs | R11 | `docs/specs/question-journal.spec.md` | | JRN-B1 names the time of writing and `task_began`; add JRN-B18 (`task_began` tells whether a task's entry is there already) and JRN-AC20 | ✓ 2026-12-23 |

### Phase 4: The end of a background task is kept until it is done

Goal: a failing store, journal, outbox or memory frees the task's place at once and delays, but never loses, its message and its journal entry while the service runs (R7 to R12).
Weight: heavy (refactor)

Every failure in these tests is forced, never timed: the store by wrapping `TaskStore._connect` (raise `sqlite3.OperationalError`, or `PRAGMA query_only = ON` to fail writes only), the journal and the outbox by a file where their folder belongs, the memory by replacing `Assistant.remember_sent`. A test that waits for a later try shortens `TASK_CHECK_SECONDS`.

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 4.1 | test | R7 | `tests/test_brain_tasks.py` | BTASK-AC16 | A new test, marked `# BTASK-AC16, AC 5`, with the store failing as a run begins, while it runs and as it ends: once the run is over a waiting task is begun, a further one is not refused, and neither the list nor a cancel of its chat knows the task | ✓ 2026-12-23 | |
| 4.2 | test | R8 | `tests/test_brain_tasks.py` | BTASK-AC17 | A new test, marked `# BTASK-AC17, AC 6`, with the store, the journal or the outbox failing as a task ends: once the outbox takes files the chat gets one message while the service runs (`settle_ended_tasks()`), the answer where the run had one, else `TASK_FAILED`; a second call adds none; no log line above DEBUG holds its words, and each failing step warns once. This takes over the task part of the old BASK-AC13 test | ✓ 2026-12-23 | |
| 4.3 | test | R8 | `tests/test_brain_tasks.py` | BTASK-AC17 | A new test, marked `# BTASK-AC17, AC 6`, through `service_on_socket()`: the outbox takes nothing as a task ends and takes files afterwards, and the message arrives with no restart and no direct call, which proves that `run()` starts the loop | ✓ 2026-12-23 | |
| 4.4 | test | R9 | `tests/test_brain_tasks.py` | BTASK-AC10 | A new test, marked `# BTASK-AC10, AC 6`: the memory takes no write as the result is left; a later try of the running service remembers it, and in a second case the next start does; the next message is sent that result | ✓ 2026-12-23 | |
| 4.5 | test | R10 | `tests/test_brain_tasks.py` | BTASK-AC18 | A new test, marked `# BTASK-AC18, AC 6`: a stop with something of an ended task still unwritten writes what the disk takes then, and `close()` returns also where the disk takes nothing | ✓ 2026-12-23 | |
| 4.6 | test | R10 | `tests/test_brain_tasks.py` | BTASK-AC13 | A new test, marked `# BTASK-AC13, AC 6`: a stop with an outbox that takes nothing, then a start with one that takes files, sends and remembers the answer with no word that the task was not finished | ✓ 2026-12-23 | |
| 4.7 | test | R11 | `tests/test_brain_records.py` | BREC-AC24 | A new test, marked `# BREC-AC24, AC 7`: with a journal that takes nothing as a task ends, exactly one entry of the task is there once it can be written, while the service runs; a full month gets none, also at a later try | ✓ 2026-12-23 | |
| 4.8 | test | R12 | `tests/test_brain_records.py` | BREC-AC25 | A new test, marked `# BREC-AC25, AC 7`: with a store that takes no model call (`add_call` fails), the run goes on and the task's entry, added while the service runs, holds every call that got a reply | ✓ 2026-12-23 | |
| 4.9 | test | R11 | `tests/test_brain_records.py` | BREC-AC9 | A new test, marked `# BREC-AC9, AC 7`: a stop with a journal that takes nothing, then a start, adds one entry with the task's kept calls; a further start adds none. A second case: a task whose run could not begin (`store.begin` fails) and whose entry was not yet written gets it at the start | ✓ 2026-12-23 | |
| 4.10 | test | R10 | `tests/test_brain_service.py` | BASK-AC11 | A new test, marked `# BASK-AC11, AC 6`: a service stopped before the store took the end of a task tells at its next start that it was not finished | ✓ 2026-12-23 | A start tells the chat that a task with no kept end was not finished |
| 4.11 | test | R8 | `tests/test_brain_service.py` | BASK-AC13 | Rewrite `test_what_cannot_be_put_in_the_outbox_is_dropped_with_a_warning` to the pending run only: drop `start:boats`, expect one warning without the run's words, and nothing in any later outbox; mark it `# BASK-AC13, AC 6` | ✓ 2026-12-23 | The late result of a message that the outbox cannot take is dropped |
| 4.12 | code | R7 | `src/homespeaker/brain/tasks.py` | | `TaskStore` holds in memory a set of numbers whose run is over, filled by a new `run_over(number)` and emptied by `delete`. `add` (its count of open tasks), `open_of` and `cancel` leave them out (`number NOT IN (SELECT value FROM json_each(?))`); `end` and `all` do not. Tables and `_VERSION` stay; the store tests in `tests/test_brain_tasks.py` call no changed signature | ✓ 2026-12-23 | |
| 4.13 | code | R7 | `src/homespeaker/brain/tasks.py` | | `ChatTasks.begin` becomes `Callable[[int, str, str, str], None]`, and `start_background_task` passes number, conversation, request and task text; no test constructs `ChatTasks` | ✓ 2026-12-23 | |
| 4.14 | code | R7, R12 | `src/homespeaker/brain/service.py` | | `_begin_task` takes those four values and reads no row. `recorder.on_call` becomes a service method that catches `sqlite3.Error` of `add_call` and warns by the type, so the run goes on. `_carry_task` catches `sqlite3.Error` of `store.begin` and ends the task as failed with the error's type name as its kind (stage `brain`). `_Run` gets a flag `cancelled`, set by `_halt_task` before `give_up()` | ✓ 2026-12-23 | |
| 4.15 | code | R7, R8, R12 | `src/homespeaker/brain/service.py` | | Add a dataclass `_Ending` beside `_Run` (`number`, `conversation`, `message: str \| None`, `None` for a cancelled task, `failed`, `calls`, flags `kept`, `journalled` true when written or none due, `sent`, `remembered`, an `asyncio.Lock`, the steps already warned) and `BrainService._endings` by number. `_end_task` returns the `_Ending`, or `None` for a task cancelled before it began: it calls `store.run_over`, takes `calls` from `run.recorder.model_calls`, takes an entry as due and traces where `run.began or kind`, and writes the end to the store at once, catching its errors | ✓ 2026-12-23 | |
| 4.16 | code | R8, R9, R11 | `src/homespeaker/brain/service.py` | | `_settle(ending)` runs under the ending's lock, returns if the ending is gone, reads nothing from the store and skips each step done: one helper writes `end` if not `kept`, then `mark_journalled` and `mark_sent`, catching `sqlite3.Error` (no mark before the end), and is repeated after the next two steps; `journalled = journal.record(...)` in a thread, whose failure stops nothing; `outbox.send`, which on `OSError` warns and returns, keeping the ending; `remember_sent` under the conversation's lock, cut as now, which on an exception warns and returns; then `store.delete` (catching `sqlite3.Error`) and drop the ending. A step warns once for each task, by the error's type only | ✓ 2026-12-23 | |
| 4.17 | code | R8, R9, R11 | `src/homespeaker/brain/service.py` | | Add `TASK_CHECK_SECONDS = 5.0`, read at each turn of the loop; `settle_ended_tasks()`, which starts with `_keep` a `_settle` for every ending whose lock is free; `watch_tasks()`, which sleeps and calls it with no limit of tries. `run()` starts it beside `watch_reminders` and cancels it before `close()` | ✓ 2026-12-23 | |
| 4.18 | code | R10 | `src/homespeaker/brain/service.py` | | In `close()`, after the runs have ended and the background work is done, await `_settle` once for each ending left, then drain the background work again; it ends whatever those tries give | ✓ 2026-12-23 | |
| 4.19 | code | R10, R11 | `src/homespeaker/brain/service.py` | | `recover_tasks` builds an `_Ending` from each kept row (with `store.calls`) and settles it: an open row gets `NOT_FINISHED` and `kept=False`, a cancelled row no message, an entry is due where `not journalled and (started is not None or failed is not None)`, a kept message is sent as it is. A failing write at start is caught; a store that cannot be opened or read still ends the start | ✓ 2026-12-23 | |
| 4.20 | test | R11 | `tests/test_brain_records.py` | BREC-AC24, BREC-AC9 | A failed task whose entry is written after the next morning's 9:00 check is told the morning after; a task begun before midnight at the end of a month, its entry written after it, counts in the new month, and a start there adds no second entry. These take the place of the test that dated an entry by the task's start | ✓ 2026-12-23 | |
| 4.21 | code | R11 | `src/homespeaker/brain/service.py` | | `_settle` gives the journal the task's start as `task_began`, not as the time of the entry | ✓ 2026-12-23 | |

## 3. Verification

- `uv run pytest`
- `make check`

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_brain_agent.py` | `uv run pytest` |
| AC 2 | `tests/test_brain_limits.py` | `uv run pytest` |
| AC 3 | `tests/test_brain_limits.py` | `uv run pytest` |
| AC 4 | `tests/test_brain_agent.py` | `uv run pytest` |
| AC 5 | `tests/test_brain_tasks.py` | `uv run pytest` |
| AC 6 | `tests/test_brain_tasks.py` | `uv run pytest` |
| AC 7 | `tests/test_brain_records.py` | `uv run pytest` |
| AC 8 | `tests/test_brain_service.py` | `uv run pytest` |
| AC 9 | `tests/test_brain_records.py` | `uv run pytest` |

## 4. Docs to update

- `docs/adr/smart-agent-on-a-narrowed-deep-agents-harness.adr.md`: its figures count 5,000 tokens a page for a research task. An accepted record takes one pointer line only: under `## Consequences`, before the table, say that the figures count 5,000 tokens a page for a research task, that the limit in force is that of BLIM-B18, and that the bounds are held by BLIM-B12 and BLIM-B30, not by these figures
