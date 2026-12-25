---
task: background-judges
complexity: complex
status: planned
specs: [docs/specs/answer-judging.spec.md, docs/specs/feedback-recording.spec.md, docs/specs/marked-answers.spec.md, docs/specs/answer-findings.spec.md, docs/specs/agent-traces.spec.md, docs/specs/brain-client.spec.md, docs/specs/brain-privacy.spec.md, docs/specs/brain-service.spec.md, docs/specs/brain-tasks.spec.md, docs/specs/conversation-reading.spec.md, docs/specs/model-judge.spec.md, docs/specs/outbox.spec.md, docs/specs/owner-alerts.spec.md, docs/specs/question-journal.spec.md, docs/specs/settings.spec.md]
---

# Plan: judge real answers in the background and record all feedback

## 0. Hand-off

- Triage note: `docs/tasks/background-judges.triage.md`; hand-off: `docs/tasks/background-judges.handoff.md`; task: `docs/tasks/background-judges.task.md`.
- Specs read: the files in `specs` above (the two new ones in full, the others at the behaviours the hand-off names), with `docs/research/phoenix-reading-traces-and-annotations.rsrch.md` and `docs/adr/judge-asks-the-model-with-our-own-calls.adr.md` (its calls of our own and its untraced judge calls stay).
- Why this design: the brain judges and records in two plain daemon threads of its own, apart from the event loop, so that no reply or stop can wait for them. The programs share only small files in the data folder, as they already do for cases and kept answers. `evaluation/judge.py` and the rubrics are used as they are.
- Opened beyond the hand-off's reading list, for what it does not answer (where to hook the design in and which tests pin changed types): `brain/{service,messages,client,reply_parts,assistant,tasks}.py`, `unanswered/{notes,cases,store}.py`, `gateway/{turn,service}.py`, `reading/held.py`, `outbox.py`, `journal.py`, `costs.py`, `telegram/{watch,buttons}.py`, `cli.py`, `hand_over_tool.py`, `marked/text.py`, `docker-compose.yml`, `Makefile`, `README.md`, `tempergraph.commands.json`, `tests/conftest.py` and the tests that a search for the changed types named.
- `make check` runs every test, so no test is left out of the verification.

The design below is what the rows build. All paths are under `src/homespeaker/`.

### Modules

| Module | New or changed | Holds |
|---|---|---|
| `judging/waiting.py` | new | the answer key, the waiting files, case marks, sent marks, the random pick, the 48-hour tidying |
| `judging/ledger.py` | new | what was judged and left out, the counts and the month's cost, the lock |
| `judging/answer.py` | new | a `ToJudge` from details; judging one answer: calls, journal, ledger, history, annotation |
| `judging/brain.py` | new | choosing, limits and the brain's judging thread |
| `judging/traces.py` | new | reading answers from Phoenix |
| `judging/rejudge.py` | new | the rejudging command |
| `feedback/annotations.py` | new | annotations, the pending queue and its sending |
| `feedback/history.py` | new | the history lines, appending and pruning |
| `feedback/recorder.py` | new | the brain's recording thread for marks and findings |
| `feedback/report.py` | new | what the history command prints |
| `telegram/sessions.py` | new | the session names of chats |

`judging/` and `feedback/` each get an `__init__.py` with a docstring only. `waiting.py` imports no model library: the bot and the gateway use it.

### Data folder

- `waiting/<name>.json`: the waiting folder.
- `judging/answers/<name>.json`, `judging/baseline.json`, `judging/lock`, `judging/cases/<name>`, `judging/sent/<name>`.
- `feedback/history.jsonl`, `feedback/pending/<name>.json`, `feedback/seen.json`, `feedback/deleted-findings/<answer id>`, `feedback/outage`, `feedback/lock`.

The *answer key* is `asked_at` in UTC, ISO form, joined to `way_in` by `|`; `<name>` is the first 32 hex digits of its SHA-256. It is the same for the kept answer, the waiting file, the ledger entry and the history lines (`asked_at`, `way_in`), so no new id is needed. Every whole file is written with `unanswered.store.write_whole` (atomic, mode 0600). Appends and rewrites of the history hold an `flock`, as the journal does.

### Phase 1: what programs pass on

- `marked.answers.Details` and `details_of` gain `trace_id: str | None = None` and `earlier_cut: bool = False`, both written to kept files; old files read with the defaults.
- `brain.messages.Reply` gains `trace_id: str | None = None` and `earlier_cut: bool = False`. An older service's reply reads with the defaults.
- `reply_parts.earlier_was_cut(messages, earlier)`: true where the chat's memory before the run holds more `HumanMessage`s than 1 if `earlier` is set, else 0. A voice question and a background task are never cut: all that their model got is in `earlier`.
- `tracing.send_run_trace` gains `context: TraceContext | None`, handed to `_build_spans`. The brain draws the context at the start of each run that has no usable caller context, when `PHOENIX_API_KEY` is set; `trace_id` is that of the caller's context or its own, 32 hex digits, and null without a key. `_Run` and `_Ending` hold it; `_finish` puts `trace_id` and `earlier_cut` in a reply that holds an answer; `_late_details` and `_task_details` put them in the details.
- `brain/tasks.py`: column `tasks.trace_id` (given to `TaskStore.begin(number, now, trace_id=None)`, read into `Task`) and column `notes.began` (`TaskNote.began: datetime | None = None`), each added with `ALTER TABLE` to a file that lacks it; `_VERSION` stays 1. So an answer sent after a restart keeps its trace id, and its note its key.
- Bot: a direct answer's details take `reply.trace_id` and `reply.earlier_cut`. Gateway: `settle` draws `trace_context` if the key is set and no hand-over drew one, and puts its trace id in the details of the turn.
- `telegram/sessions.py`, `ChatSessions(clock=time.monotonic)`, holds per chat a name (`tracing.new_session_name`) and the start of its quiet time, in memory. `message(chat)` returns the name, a new one where there is none or 30 minutes (`CONVERSATION_QUIET_SECONDS`) have passed, and restarts the quiet time; `heard(chat)` restarts it only if it has not run out; `joined(chat)` restarts it. It works also with `SPEAKER_CASE_DAYS=0`.
- The bot calls `message` where a text arrives (beside `readings.heard`, before the chat's lock) and passes the name as `Incoming.session_name`; `heard` for a command, a service message and a non-text message; `joined` where an exchange joins the reading (`answer` and `deliver`, which gets the object as a parameter).

### Phase 2: choosing and waiting

- `waiting.picked()` is `secrets.randbelow(10) == 0`. `tests/conftest.py` gets an autouse fixture that makes it false unless a test asks for a pick, so that no test depends on chance.
- A waiting file is `Waiting(Details)` with `id` (`new_case_id`), `answer` and `chosen_for` (`random` or `bad_sign`). `waiting.leave(settings, details, answer, chosen_for)` does nothing with `case_days` 0 or where the file of that key exists (a random pick stays `random`); it masks as the store does (`marked/store.py` makes `_masked` public as `masked`). A write that fails logs one warning with the error's type only.
- `unanswered.notes.Question` gains `on_case: Callable[[], None] | None = None` (repr off). `Notes` runs it in a thread after it has kept a case, by rule or by the check, except `NOT_DELIVERED`. `note_late_result` passes it through.
- Bot, direct answer: after Telegram took it, pick and leave `random`; then note the question with `on_case` leaving `bad_sign`. A failed or pending reply gets neither.
- Gateway, `settle`: a real answer is one of a meant turn with no `self.failure`, no pending reply, no reply failure other than stage `connection`, whose answer `hand_over.given` returns and which was sent to its end (`answer_sent`) or up to a wake word (`_remembered` set). Its details hold as `spoken` the answer, or the sentences sent whole after a wake word. Pick and leave `random` before `_note`, and give the `Question` an `on_case` that leaves `bad_sign`.
- Late and task answers: the brain keeps the case but the bot sends the answer, so they meet by the key. The brain's `on_case` (in `_note_run`, which gets the run's details, and in `_note_held`, by `note.began`) writes the empty file `judging/cases/<name>`. `deliver`, once Telegram has taken a message with details and `case_days` is above 0, picks and leaves `random` and writes `judging/sent/<name>`. After each delivery round `waiting.take_cases(settings, store)` leaves `bad_sign`, from the bot's kept answer, for each case mark that has a sent mark, and removes the case mark. Either may come first, also across a restart.
- `waiting.tidy` deletes waiting files (with their `.tmp` rests) and both kinds of mark older than 48 hours by the file's modification time. `waiting.tidied(settings)`, a context manager with an hourly thread like `unanswered.store.tidied`, runs in the bot's and the gateway's `run`; the brain's judging thread calls `tidy` too.

### Phase 3: recording

- `history.Line`: `asked_at`, `way_in`, `name`, `verdict` (a verdict, `good`, `bad`, `error` or null), `reasons`, `kind`, `chosen_for`, `judge_model`, `prompt_version`, `prompts`, `models`, `fewer_earlier`. A line's age is that of `asked_at`; `prune` drops lines older than 365 days, and the recording thread calls it at its start and hourly. A write that fails logs one warning with the type only.
- Annotations, identifier and body: a result has the identifier `<trace id>:<model>:<prompt version>`, kind `LLM`, `result` from `judge.score_of` and `metadata` with `model`, `prompt_version`, `error`, `chosen_for`, `fewer_earlier_exchanges`; `thumb` has `<trace id>:thumb`, kind `HUMAN`, label `good` or `bad`, score 1 or 0, `metadata.reasons`; `reaction` has `<trace id>:reaction`, kind `LLM`, label, score, the sentence as `explanation`, `metadata.kind` and `metadata.reasons`. Explanation and sentence pass `redact`.
- `annotations.record` and `annotations.remove` only write a pending file named for (`name`, identifier), so the newest wish replaces an older one, and do nothing without the key or a trace id.
- Sending: `POST /v1/trace_annotations?sync=true` with `{"data": [annotation]}`; removal is `DELETE /v1/projects/homespeaker/trace_annotations` with `name`, `identifier` and `delete_all=true`. Both go through `phoenix_http.send_once` with a 5-second timeout, the key in `Authorization: Bearer` only. A pending file is deleted after success only if it still holds what was sent, under `feedback/lock`.
- Retries: an outage is a failure with no HTTP answer, or HTTP 401, 403, 429 or 5xx. It stops the round, pauses all sending (10 s, doubling to 1 h) and logs one warning with `failure_reason`, remembered in `feedback/outage` until Phoenix next answers. Any other HTTP error (404 for a trace that has not arrived) is no outage: that item alone pauses, 10 s doubling to 1 h. A start of the thread forgets all pauses. An item whose `asked_at` is more than 37 days old (30 days and a weekly deletion) is dropped.
- `recorder.pass_once` reads every kept answer (`AnswerStore.all()`, new) and compares it with `feedback/seen.json`, which holds per answer id the key, trace id, prompts, models, the mark's verdict and reasons and the finding's verdict, kind and `read_at`, no words. With no `seen.json` it writes the present state and records nothing (what was there before is left out). A new or changed mark records `thumb` and adds a line; a mark that is gone, the file too, removes `thumb` and adds a line with a null verdict. A new finding records `reaction` and adds a line. A file that is there but cannot be read changes nothing. `chosen_for` of a line comes from the ledger (phase 4) where it has the key.
- A finding that is gone removes `reaction` only where `feedback/deleted-findings/<answer id>` exists; `AnswerStore.delete_finding`, which only the owner's command calls, writes that mark before it deletes. Tidying by age writes none. No history line is removed or added for it. Marks of deletion older than 40 days are pruned.
- `recorder.recording(settings)`: a daemon thread that runs the pass and the sending every 5 s. On exit it sets its stop event and joins for at most 0.1 s: a request under way stays pending for the next start. `brain.service._serve` runs it around its wait, whatever `SPEAKER_CASE_DAYS` is. Any error in the thread is logged by its type only, never raised.

### Phase 4: judging

- Ledger entry, one per answer key: `asked_at`, `way_in`, `trace_id`, `chosen_for`, `brain_started_at`, `done`, `results` (quality, model, prompt version, verdict or null, cost, time), `left_out` (limit, time) and `seen` (sign markers `thumb:<marked_at>`, `finding:<read_at>`). No words. It is found by key or trace id. A day's count is the entries whose `brain_started_at` is today; a month's cost is the sum of the results' costs of this month, so a full journal loses none. An entry goes once all its times are over 40 days old and no kept answer has its key. An entry that cannot be read means nothing is judged, with one warning.
- `answer.to_judge(details, answer)`: `question`, `earlier` as `Exchange`s (an empty list, not None), `asked_at`, `tool_calls` as `evaluation.interface.ToolCall` (result None where `result_cut`) or None, no notes. Where `details.spoken` is not None the judged answer is `spoken or answer` and `spoken` is true; else it is `answer`, written.
- `answer.judge_one(...)`, used by the brain and the command: for each asked quality call `judge.ask`; then write the result and its cost (`costs.calls_cost`) into the ledger, call `Journal.record(way_in, calls, judge=True)` (no call where no reply came), add the history line (`error` where no verdict) and `annotations.record`, with `fewer_earlier` as given. The ledger entry is written before the first call: if it cannot be written, no call is made.
- `journal.Entry` and `record` gain `judge` (left out of the line when false); `telegram.watch.summary` leaves those entries out. The cost alerts add them already.
- `brain.pass_once`: collect (a) entries that the brain started and did not finish, with words from the waiting file or the kept answer of the key, asking only qualities with no result, and marking `done` where neither is left; (b) kept answers with a `bad` mark or a `bad` finding whose marker is in no entry's `seen` and not in `baseline.json`; (c) waiting files. An answer with results is deleted from waiting and not judged. A waiting file's `chosen_for` wins over `bad_sign` of the store. Signs count as they are when the pass reads them, so a mark taken back before that is no bad sign. Bad signs go before random picks, each oldest first.
- For each candidate, under the `flock` of `judging/lock` and after reading the entry again: at 10 answers of today, or else at 7.50 dollars of this month, record it as left out (with `seen`), delete the waiting file and log at INFO the limit and the number of records of that limit today or this month. A new sign makes it a candidate again. Else judge it and delete the waiting file once each quality has its result. An answer whose calls all failed counts towards the 10.
- `judging/baseline.json` is written at the first start of judging with the markers of the marks and findings held then.
- `brain.judging(settings, client)`: with `case_days` 0 it deletes every file of the waiting folder and both kinds of mark and starts no thread; with a model that has no price in `PRICES` it logs one warning that names the model and judges nothing; else a daemon thread loads the prompts and runs a pass every 5 s, pruning and tidying hourly. Its exit is that of `recording` (0.1 s join), so a stop waits for no call. It is no task of `BrainService._background`. `_serve` runs it with `agent.make_client(settings)`. Errors are logged by type only.
- `docker-compose.yml`: the brain's environment gains `SPEAKER_JUDGE_MODEL=${SPEAKER_JUDGE_MODEL:-}` (`SPEAKER_TIMEZONE` is there).

### Phase 5: the commands

- Names: `homespeaker rejudge --since YYYY-MM-DD [--until YYYY-MM-DD] [--yes]` and `homespeaker feedback [--since YYYY-MM-DD] [--until YYYY-MM-DD]`. Days are those of `SPEAKER_TIMEZONE`, both included; `--until` is today by default, and `feedback`'s `--since` 29 days before `--until`. Both run in the brain's container, which has the data folder and the keys.
- `rejudge` needs `ANTHROPIC_API_KEY` and `PHOENIX_API_KEY` (else it names the missing one). With `case_days` 0, a model without a price, a Phoenix that cannot be read (`failure_reason`, exit code other than 0) or no answer to judge, it says so and makes no call.
- `traces.answers(settings, start, end)`: `GET /v1/projects/homespeaker/spans` with `start_time`, `end_time`, `parent_id=null`, `limit=1000`, following `cursor`; then every span of those traces by `trace_id`, 50 ids a request, paged the same way. Trace and span id are read from the span's `context` object, or from the span where it has none. Attributes are flat dotted keys; a JSON value may come as a text.
- A trace is a real answer when its root is `turn` with `metadata.source` `voice` or `telegram`. A handed-over question has a second `turn` span below its `ask_smart_agent` entry: where it is there, the answer is that span's `output.value`, else the root's; an empty or missing one skips the trace. A question that starts `Background task: ` loses the prefix.
- Spoken: true for `voice` with no `ask_smart_agent` call, false for `telegram`, else None. Tool calls: every `TOOL` span of both parts in the order of their start (name, `input.value` read as JSON, `output.value`), with the run's answer as the result of `ask_smart_agent`; None where `ask_smart_agent` was called and no run lies below it. Time of asking: the root's start. Prompts are the `metadata.prompts` of both parts, models the `llm.model_name`s, each once. `earlier` is None.
- `rejudge` drops the qualities that already have a verdict from the present model and prompt version in the ledger (an `error` is asked again) and answers with none left. It prints the model, the number of answers and calls and the most they can cost: for each call, as input tokens the bytes of the prompt, the data and the reply's schema plus 1,000, and `judge.MAX_TOKENS` as output, at the held prices. Without `--yes` it asks `Go on? [y/N]`; any answer but `y` or `yes`, and no input (`EOFError`), judges nothing.
- It then judges oldest first, each answer under `judging/lock`; at 7.50 dollars of this month it says that the limit is reached and how many answers are left, and stops. `chosen_for` is that of the entry that has results, else `rejudged`; `brain_started_at` is not set, so it counts towards no day. `fewer_earlier` is false for a background task only. A history line takes `asked_at` from the entry or the kept answer with that trace id, else the trace. At the end it sends the pending annotations once (the brain retries the rest), prints the cost and the failed calls and exits as `homespeaker judge` does after failed calls.
- `report.lines(history lines, first, last)`: the latest result per answer key, quality, judge model and prompt version; per answer prompt (`name@version`, or `unknown prompt`), quality and judge, for `random` only: the percentage of `pass` among `pass` and `fail` with their number and how many had `fewer_earlier`, `not enough yet` under 20, and the numbers of `unknown` and `error`. Per prompt version: `good` and `bad` thumbs, counting the latest `thumb` line of each answer and none for a null one, and `good` and `bad` findings, one per answer.

### Phase 6: the documents

- `docs/setup-guide.md` gets a section on judging real answers: which answers go to the model of `SPEAKER_JUDGE_MODEL` (picked at random, with a bad sign, and those of `rejudge`), tool results and guests' words included; 10 answers a day and 7.50 dollars a month; what is recorded on traces (gone with the trace) and in the history (a year); both commands as `docker compose --profile brain exec brain homespeaker …`; `SPEAKER_CASE_DAYS=0`. The table row of `SPEAKER_JUDGE_MODEL` stays one row and names saved and real answers. The spending alerts' sentence names judge calls. The part on updating says to build and start the brain, the bot and the gateway together: an older bot sends answers from the outbox without buttons, and an older gateway or `marked` command cannot read newly kept answers.
- `.env.example`: the judge's comment names saved and real answers; that of `SPEAKER_CASE_DAYS` says that 0 turns the judging of real answers off.

### Tests

New test files: `tests/test_answer_judging.py`, `tests/test_feedback_recording.py`, and fakes for the spans and annotations of Phoenix in `tests/fake_phoenix.py`. Changed types keep their defaults, so no existing test that builds `Details`, `Reply`, `TaskNote` or a journal entry breaks. Threads are tested through `pass_once` and, for the stop, with an event that holds a call open; no test waits on chance or a timer.

### Lines left to the plan, and where each is settled

| Line | Settled in |
|---|---|
| U19 names of commands, files, options | Data folder, phase 5 (R11, R12, R16) |
| U20 all calls failed; `error` asked again | phases 4 and 5 (R3, R12) |
| U21 what ends an outage; a trace not arrived | phase 3, retries (R8) |
| U22 when to give up | phase 3, 37 days (R8) |
| U24 how fewer earlier exchanges are passed on | phase 1 (R4) |
| U25 what ties an answer's lines | the answer key (R10) |
| U26 deleted or aged-out finding | phase 3, deletion marks (R7) |
| Joining a late or task answer to its case | phase 2, case and sent marks (R2, R16) |
| Order near the day's limit; a mark gone before judging | phase 4, the pass (R2) |
| Journal at its cap; two processes on one limit | phase 4, ledger and lock (R3) |
| Where the commands run; rejudge without key, Phoenix or answers | phase 5 (R11, R12) |
| Older gateway and `marked` command | phase 6 (R17) |
| Details that do not fit (OUT-B17) | no row: such an answer has no details, so it is neither judged nor recorded, as OUT-B17 has it |
| A data folder that takes no file | phases 2 to 4: one warning by type, and no paid call without a ledger entry (R10, R16) |
| How often the store is read | every 5 s, phases 3 and 4 (R6) |
| `close` waits for background tasks; a stop during a recording | phases 3 and 4, daemon threads (R1, R8) |
| Root spans miss the brain's part; empty result of `ask_smart_agent` | phase 5, the reading of traces (R12) |

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | An answer is judged only after it was sent; judging and recording run beside everything else, and a stop of the brain waits for no judge call | AJUD-B1, AJUD-B3, AJUD-B4, FREC-B31, AJUD-AC1, FREC-AC17 |
| R2 | AC 2 | Real answers with a bad sign and 1 in 10 of the others are chosen, once, with their `chosen_for`; nothing else is judged; a judging cut short is finished; what was there before judging began is left out; a verdict changes nothing | AJUD-B2, AJUD-B5 to AJUD-B12, AJUD-B29, AJUD-AC2 to AJUD-AC4, AJUD-AC7, AJUD-AC10, AJUD-AC15 |
| R3 | AC 3 | At most 10 answers a day and 7.50 dollars a month, across restarts and both programs that judge, with what is left out counted and nothing judged without a held price; the brain gets the judge's model and the time zone | AJUD-B23 to AJUD-B28, BSVC-B12, AJUD-AC5, AJUD-AC6, AJUD-AC14, BSVC-AC10 |
| R4 | AC 4 | The judge gets what a kept answer holds, the words read aloud where the answer was read aloud, a cut result as not known and nothing of the person's reaction; where the assistant had more earlier exchanges, each result says so | AJUD-B19 to AJUD-B22, MARK-B46, FREC-B4, AJUD-AC8, AJUD-AC9, MARK-AC30, FREC-AC3 |
| R5 | AC 5 | Each quality's result is recorded on the answer's trace, `error` for a failed call; replies, kept answers and outbox details carry the trace id | FREC-B1 to FREC-B3, FREC-B17, MARK-B45, BASK-B25, BASK-B26, BTASK-B32, OUT-B16, FREC-AC1, FREC-AC2, FREC-AC9, MARK-AC29, BASK-AC23, BASK-AC24, BTASK-AC22, OUT-AC18 |
| R6 | AC 6 | A thumb is an annotation `thumb` that follows the mark and goes with it | FREC-B6 to FREC-B8, FREC-AC4 |
| R7 | AC 7 | A finding is an annotation `reaction` that goes when the owner deletes the finding and stays when it ages out | FREC-B9 to FREC-B11, READ-B27, FIND-B2, FREC-AC5, READ-AC14, FIND-AC3 |
| R8 | AC 8 | Recording and removing are retried with growing pauses, across restarts, until done or the trace is gone by age, with one warning for each outage | FREC-B12 to FREC-B14, FREC-AC6 |
| R9 | AC 9 | Without `PHOENIX_API_KEY` nothing goes to Phoenix, and judging and the history are unchanged | FREC-B15, FREC-AC7 |
| R10 | AC 10 | The history has one line for each result, thumb and finding, without words, numbers or trace ids, kept for a year | FREC-B18 to FREC-B23, FREC-AC10 to FREC-AC12 |
| R11 | AC 11 | `homespeaker feedback` prints for a chosen time and each prompt version the share of random passes, thumbs and findings | FREC-B24 to FREC-B28, FREC-AC13, FREC-AC14 |
| R12 | AC 12 | `homespeaker rejudge` judges the answers of the traces that Phoenix holds, after it said the number and the most they cost and was confirmed | AJUD-B30 to AJUD-B35, AJUD-B38 to AJUD-B40, FREC-B5, AJUD-AC16 to AJUD-AC18, AJUD-AC20, AJUD-AC21 |
| R13 | AC 13 | A Telegram conversation's messages share a random session name, new after 30 quiet minutes, never made from a number and never logged | TRACE-B11 to TRACE-B13, TRACE-B20, TRACE-B21, TRACE-AC10 to TRACE-AC12, TRACE-AC21 |
| R14 | AC 14 | Each judge call on a real answer adds a journal entry marked as a judge's and no trace; it counts in the cost alerts and not among the questions | JRN-B21, JUDGE-B25, TGB-B9, TGB-B10, JRN-AC24, JUDGE-AC18, TGB-AC8, TGB-AC9 |
| R15 | AC 15 | No word of a judged or recorded answer is in a log line above DEBUG, an issue or the daily message; the key travels in the header only, with no redirect | BPRV-B4, FREC-B16, BPRV-AC4, FREC-AC8 |
| R16 | AC 16 | A chosen answer waits in the waiting folder, readable by its user only, until judged or left out and at most 48 hours; with 0 case days nothing is chosen or judged and a start of the brain empties the folder | AJUD-B13 to AJUD-B18, AJUD-AC11 to AJUD-AC13 |
| R17 | AC 17 | The setup guide and `.env.example` say which real answers reach the judge's model, what is recorded where and for how long, the limits, how to turn it off and that the programs are updated together | AJUD-B36, AJUD-B37, FREC-B29, OUT-B19, CFG-B17, CFG-B18, AJUD-AC19, FREC-AC15, OUT-AC21, CFG-AC16, CFG-AC17 |

## 2. Phases

### Phase 1: What programs pass on about an answer

Goal: every sent answer's details name its trace and say whether the assistant had more earlier exchanges, and Telegram conversations have sessions.
Weight: heavy (large-context)

### Phase 2: Choosing answers and the waiting folder

Goal: the bot and the gateway leave each answer that is picked at random or whose question is a case in the waiting folder, and old files go.
Weight: heavy (large-context)

### Phase 3: Recording thumbs and findings

Goal: thumbs and findings reach the history and, with a key, their traces, through retries and removals.
Weight: heavy (many-tests)

### Phase 4: Judging in the brain

Goal: the brain judges chosen answers within the limits and records and journals each result.
Weight: heavy (many-tests)

### Phase 5: The commands

Goal: `homespeaker rejudge` judges held traces again and `homespeaker feedback` prints the history.
Weight: heavy (many-tests)

### Phase 6: The documents

Goal: the setup guide and `.env.example` say what is judged, recorded and limited, and how to turn it off.
Weight: light

## 3. Verification

- `make check`
- `uv run pytest`

## 4. Docs to update

- `docs/setup-guide.md`: it says the judge scores saved answers only and does not say that judge calls on real answers count in the spending alerts, what is recorded or how to update the programs together
- `.env.example`: the comments on `SPEAKER_JUDGE_MODEL` and `SPEAKER_CASE_DAYS` leave out the judging of real answers
