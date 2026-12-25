---
task: background-judges
complexity: complex
status: in-progress
specs: [docs/specs/answer-judging.spec.md, docs/specs/feedback-recording.spec.md, docs/specs/marked-answers.spec.md, docs/specs/answer-findings.spec.md, docs/specs/agent-traces.spec.md, docs/specs/brain-records.spec.md, docs/specs/brain-client.spec.md, docs/specs/brain-privacy.spec.md, docs/specs/brain-service.spec.md, docs/specs/brain-tasks.spec.md, docs/specs/conversation-reading.spec.md, docs/specs/model-judge.spec.md, docs/specs/outbox.spec.md, docs/specs/owner-alerts.spec.md, docs/specs/question-journal.spec.md, docs/specs/settings.spec.md]
---

# Plan: judge real answers in the background and record all feedback

## 0. Hand-off

- Triage note: `docs/tasks/background-judges.triage.md`; hand-off: `docs/tasks/background-judges.handoff.md`; task: `docs/tasks/background-judges.task.md`.
- Specs read: the files in `specs` above (the two new ones in full, the others at the behaviours the hand-off names), with `docs/research/phoenix-reading-traces-and-annotations.rsrch.md` and `docs/adr/judge-asks-the-model-with-our-own-calls.adr.md` (its calls of our own and its untraced judge calls stay).
- Why this design: the brain judges and records in two plain daemon threads of its own, apart from the event loop, so that no reply or stop can wait for them. The programs share only small files in the data folder, as they already do for cases and kept answers. `evaluation/judge.py` and the rubrics are used as they are.
- Opened beyond the hand-off's reading list, for what it does not answer (where to hook the design in and which tests pin changed types): `brain/{service,messages,client,reply_parts,assistant,tasks}.py`, `unanswered/{notes,cases,store}.py`, `gateway/{turn,service}.py`, `reading/held.py`, `outbox.py`, `journal.py`, `costs.py`, `telegram/{watch,buttons}.py`, `cli.py`, `hand_over_tool.py`, `marked/text.py`, `docker-compose.yml`, `Makefile`, `README.md`, `tempergraph.commands.json`, `tests/conftest.py` and the tests that a search for the changed types named.
- `make check` runs every test, so no test is left out of the verification.
- Trip back from the code step: the reply now holds `trace_id` (BASK-B26, row 1.14) where a run without a key holds null, so `brain-records.spec.md` BREC-B22 and BREC-AC16 ("the reply ... that they get with no key") are false word for word. The plan had not named that spec. Opened for this: `docs/specs/brain-records.spec.md` (lines 276-281, 323; 329 lines and 29,631 bytes, so 1,089 bytes of the 30,720 are left), `docs/specs/brain-client.spec.md` (BASK-B26), `docs/specs/agent-traces.spec.md` (lines 72-77, 197; 20,255 bytes) and `tests/test_brain_records.py` (lines 681-684, 1384-1416, whose `seen` leaves `trace_id` out, so no test pins the spec's wording). The same defect is in TRACE-B5 and TRACE-AC5 of `agent-traces.spec.md`, whose second scenario and criterion say the reply of a run whose trace cannot be built is the one it gets with no key; the report did not list it. The reply cannot be null in these cases: the id is drawn at the start of the run and the trace is sent after the reply (BREC-B23), so the specs change, not the code. Phase 7 and R18 do this.
- Marks, on this trip back: the plan check refused the mark of every row whose file a later commit of the run changed (the file is touched again by a row of a later phase, or by the tests that such a row broke). Those rows are unchanged in kind, requirement, file, proof and change, and their Completed cells are now empty, so the code step builds them again: 1.6, 1.7, 1.14, 1.16, 1.17, 2.1 to 2.4, 2.6, 2.13, 3.1 to 3.5, 3.10, 3.11, 4.4 to 4.8, 4.12, 5.2 to 5.6, 6.1, 6.2 and 6.5 (the last four, 4.12, 6.1, 6.2 and 6.5, were refused by the check on the next trip back, because their files were changed by a later commit of the run). Every other row keeps its mark; the check named no other.
- The rulings of the owner are in the plan already, and nothing in them is open: U1 in phase 1 (`earlier_cut`, R4), U2 in rows 5.4 and 5.8 (R12), U3 in rows 5.3 and 5.8 (R12), U12 in row 3.9 (R7) and U17 in rows 2.7 and 2.12 (R16). The acceptance criteria of the task file are copied unchanged in the triage note and the proof table.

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

### Phase 7: the reply of a run whose trace is not delivered

- Tests, in `tests/test_brain_records.py`: the test that carries BREC-AC16 (`test_an_undelivered_trace_changes_no_reply_and_no_journal_entry`, its three Phoenix cases) and the one that carries TRACE-AC5 (`test_a_trace_that_cannot_be_built_changes_no_reply_and_no_journal_entry`) also assert that the reply holds a `trace_id` of 32 lowercase hex digits where the reply of the run without a key holds null, while `seen` and the journal entry stay as they are. Both fail at the base commit, where `Reply` has no `trace_id`.
- `docs/specs/brain-records.spec.md`: BREC-B22's sentence ends `save that the reply holds the id of the run's trace (BASK-B26)`; its two scenarios end `that they get with no key, save the trace id in the reply`; BREC-AC16 reads `... are those of a run without a key, save that the reply holds the run's trace id, and the reply arrives before the sending has ended`. No other line of the file changes, the added text is under 300 bytes, and `brain-client.spec.md` is already in its `Depends on`.
- `docs/specs/agent-traces.spec.md`: TRACE-B5's sentence gains `, save that the reply of a run holds the id of its trace`, its second scenario ends `that they get with no key, save the trace id in the reply`, and TRACE-AC5 ends `that it gives without a Phoenix key, save that the reply holds the run's trace id`. No id of another spec is added, so its `Depends on` stays.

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
| A reply of a run with an undeliverable trace holds `trace_id`, not null (BREC-B22, BREC-AC16, TRACE-B5, TRACE-AC5) | phase 7 (R18) |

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
| R18 | AC 5, AC 9 | A run whose trace cannot be built or delivered gives the reply and the journal entry of a run without a key, save that the reply holds the id of the run's trace, and the specs that state this say so | BREC-B22, BREC-B23, BREC-AC16, TRACE-B5, TRACE-AC5, BASK-B26, BASK-AC24 |

## 2. Phases

### Phase 1: What programs pass on about an answer

Goal: every sent answer's details name its trace and say whether the assistant had more earlier exchanges, and Telegram conversations have sessions.
Weight: heavy (large-context)

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 1.1 | test | R4, R5 | `tests/test_marked_answers.py` | MARK-AC29, MARK-AC30 | `details_of` takes `trace_id` and `earlier_cut`, a kept file holds and shows both, and a file without them reads as null and false | ✓ 2026-12-25 |
| 1.2 | test | R5 | `tests/test_brain_client.py` | BASK-AC24 | A reply's `trace_id` and `earlier_cut` arrive as given, and a reply line without them reads as null and false | ✓ 2026-12-25 |
| 1.3 | test | R4, R5 | `tests/test_brain_service.py` | BASK-AC24, MARK-AC30, BASK-AC23 | With the Phoenix key a reply and a late answer's details name the trace that was sent (the caller's for a handed-over question), without the key null; `earlier_cut` is true only for a written question whose chat memory held more questions than `earlier` carries, never for a spoken one | ✓ 2026-12-25 |
| 1.4 | test | R5 | `tests/test_brain_tasks.py` | BTASK-AC22 | A task's details name the trace of its run, also when the message is left after a restart of the service; a tasks file without the columns `tasks.trace_id` and `notes.began` is taken over and a kept note gives back `began` | ✓ 2026-12-25 |
| 1.5 | test | R5 | `tests/test_tracing.py` | FREC-AC1 | `send_run_trace` with `context` sends a trace with that trace id | ✓ 2026-12-25 |
| 1.6 | test | R13 | `tests/test_telegram_bot.py` | TRACE-AC21, TRACE-AC11, TRACE-AC12 | Messages of one chat arrive at the brain with one session name of 32 hex digits; two chats differ; after 30 quiet minutes (moved clock) or a restart a new one, also with `SPEAKER_CASE_DAYS=0`; a command, service or non-text message restarts a running quiet time but begins no conversation; no INFO log line holds a name | ✓ 2026-12-25 |
| 1.7 | test | R4, R5 | `tests/test_telegram_bot.py` | MARK-AC29, MARK-AC30 | The kept answer of a direct reply holds the reply's `trace_id` and `earlier_cut` | ✓ 2026-12-25 |
| 1.8 | test | R5 | `tests/test_gateway_reading.py` | MARK-AC29 | A spoken answer kept for a finding holds the trace id of its turn, the same one for a handed-over question, and null without the Phoenix key | ✓ 2026-12-25 |
| 1.9 | code | R4, R5 | `src/homespeaker/marked/answers.py` | | `Details` and `details_of` gain `trace_id: str \| None = None` and `earlier_cut: bool = False` | ✓ 2026-12-25 |
| 1.10 | code | R4, R5 | `src/homespeaker/brain/messages.py` | | `Reply` gains `trace_id: str \| None = None` and `earlier_cut: bool = False` | ✓ 2026-12-25 |
| 1.11 | code | R4 | `src/homespeaker/brain/reply_parts.py` | | Add `earlier_was_cut(messages, earlier)`: true where the memory before the run holds more `HumanMessage`s than 1 if `earlier` is set, else 0 | ✓ 2026-12-25 |
| 1.12 | code | R5 | `src/homespeaker/tracing.py` | | `send_run_trace` gains `context: TraceContext \| None = None` and hands it to `_build_spans`, so the defaults keep existing callers | ✓ 2026-12-25 |
| 1.13 | code | R5 | `src/homespeaker/brain/tasks.py` | | Add column `tasks.trace_id` (`TaskStore.begin(number, now, trace_id=None)`, read into `Task.trace_id: str \| None = None`) and column `notes.began` (`TaskNote.began: datetime \| None = None`), each added with `ALTER TABLE` to a file that lacks it; `_VERSION` stays 1. Existing tests call `begin` and `TaskNote` with the old arguments, which the defaults keep | ✓ 2026-12-25 |
| 1.14 | code | R4, R5 | `src/homespeaker/brain/service.py` | | With `PHOENIX_API_KEY` set, draw a trace context at the start of each run that has no usable caller context, and hand it to `send_run_trace`; `_Run` and `_Ending` hold `trace_id` (32 hex digits, null without a key) and `_Run` holds `earlier_cut` (from the memory before a text run; false for voice and tasks); `_finish` puts both in a reply that holds an answer, before `with_basis`; `_late_details` and `_task_details` put them in the details; `_carry_task` passes the id to `begin`, `recover_tasks` reads it back, and `_end_task` sets `TaskNote.began` | ✓ 2026-12-25 |
| 1.15 | code | R13 | `src/homespeaker/telegram/sessions.py` | | New `ChatSessions(clock=time.monotonic)` holding per chat, in memory, a name from `tracing.new_session_name` and the start of its quiet time: `message(chat)` returns the name, new where none or 30 minutes (given `CONVERSATION_QUIET_SECONDS`) have passed, and restarts the time; `heard(chat)` restarts it only if it has not run out; `joined(chat)` restarts it. Nothing of it is logged | ✓ 2026-12-25 |
| 1.16 | code | R4, R5, R13 | `src/homespeaker/telegram/bot.py` | | `Chat` holds a `ChatSessions`; `answer` calls `message` beside `readings.heard`, before the chat's lock, and passes `Incoming.session_name`; `greet`, `hint` and `refuse` call `heard`; `joined` is called where an exchange joins the reading (in `answer` and in `deliver`, which gets the object as a parameter through `_deliver_always`); a direct answer's details take `reply.trace_id` and `reply.earlier_cut` | ✓ 2026-12-25 |
| 1.17 | code | R5 | `src/homespeaker/gateway/turn.py` | | `settle` draws `trace_context` before `_join_conversation` if the Phoenix key is set and no hand-over drew one, and `_join_conversation` puts its trace id, as 32 hex digits, in the details | ✓ 2026-12-25 |

### Phase 2: Choosing answers and the waiting folder

Goal: the bot and the gateway leave each answer that is picked at random or whose question is a case in the waiting folder, and old files go.
Weight: heavy (large-context)

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 2.1 | test | R16 | `tests/test_answer_judging.py` | AJUD-AC11, AJUD-AC12, AJUD-AC13 | New file. A left answer is a file of its user only, keys masked, holding what a kept answer holds plus `id`, `answer`, `chosen_for`; `tidy` removes files, `.tmp` rests and marks older than 48 hours and keeps those of 47; with `SPEAKER_CASE_DAYS=0` nothing is left; a failed write logs one warning by type only; the bot's and gateway's tidying runs without the brain | ✓ 2026-12-25 |
| 2.2 | test | R2, R16 | `tests/test_answer_judging.py` | AJUD-AC2, AJUD-AC4, AJUD-AC11 | Bot: a sent direct answer with a forced pick waits as `random`, a case of its question leaves `bad_sign`, a random pick stays `random`, `NOT_DELIVERED` cases, failed and pending replies, reminders, notices and greetings leave nothing; `picked` draws 1 in 10 (`secrets.randbelow(10)`) | ✓ 2026-12-25 |
| 2.3 | test | R1, R2, R16 | `tests/test_answer_judging.py` | AJUD-AC1, AJUD-AC2, AJUD-AC4 | Gateway: a spoken answer waits only once sent to its end or up to a wake word, `spoken` holding the sentences sent whole; a failed, pending, unmeant or unsent turn leaves nothing; a connection-stage reply failure does not stop it | ✓ 2026-12-25 |
| 2.4 | test | R2, R16 | `tests/test_answer_judging.py` | AJUD-AC2, AJUD-AC11 | A late answer and a task's answer whose question the brain finds a case are left as `bad_sign` by the bot, whether the case mark or the sent mark comes first, also across a restart; a delivered one with a forced pick is `random` | ✓ 2026-12-25 |
| 2.5 | code | R16 | `src/homespeaker/judging/__init__.py` | | New package with a docstring only | ✓ 2026-12-25 |
| 2.6 | code | R2, R16 | `src/homespeaker/marked/store.py` | | Make `_masked` public as `masked`, and add `AnswerStore.all()`, every kept answer that can be read | ✓ 2026-12-25 |
| 2.7 | code | R2, R16 | `src/homespeaker/judging/waiting.py` | | New module, importing no model library: the answer key (`asked_at` in UTC ISO joined to `way_in` by `\|`; name = first 32 hex of its SHA-256); `picked()` as `secrets.randbelow(10) == 0`; `Waiting(Details)` with `id` (`new_case_id`), `answer`, `chosen_for`; `leave(settings, details, answer, chosen_for)` (nothing with 0 case days or where the key's file exists; masked; written with `write_whole`; a failed write warns once with the type); the empty marks `judging/cases/<name>` and `judging/sent/<name>`; `take_cases(settings, store)` leaving `bad_sign` from the kept answer for each key with both marks and removing the case mark; `tidy` by modification time over 48 hours; the context manager `tidied(settings)` with an hourly thread | ✓ 2026-12-25 |
| 2.8 | chore | R2 | `tests/conftest.py` | | Autouse fixture that makes `waiting.picked` return false unless a test requests a pick, so that no test depends on chance | ✓ 2026-12-25 |
| 2.9 | code | R2 | `src/homespeaker/unanswered/notes.py` | | `Question` gains `on_case: Callable[[], None] \| None = None` (`repr=False`, `compare=False`); `Notes` runs it in a thread after it has kept a case by rule or by the check, except `NOT_DELIVERED`; `note_late_result` takes and passes it. Existing tests build `Question` without it | ✓ 2026-12-25 |
| 2.10 | code | R2, R16 | `src/homespeaker/telegram/bot.py` | | After Telegram took a direct answer, `picked()` and `leave` as `random` in a thread, before noting; the `Question` gets an `on_case` that leaves `bad_sign`, neither for a failed or pending reply. `deliver`, once Telegram took a message with details and `case_days` is above 0, picks and leaves `random` and writes the sent mark; `_deliver_always` calls `take_cases` after each round; `run` holds `waiting.tidied` | ✓ 2026-12-25 |
| 2.11 | code | R1, R2, R16 | `src/homespeaker/gateway/turn.py` | | In `settle`, before `_note`: for a real answer (meant, no `self.failure`, no pending reply, no reply failure but stage `connection`, an answer from `hand_over.given`, `answer_sent` or `_remembered` with a wake word) build details with `spoken` as the answer, or the sentences sent whole after a wake word, pick and leave `random` in a thread, and give the `Question` an `on_case` that leaves `bad_sign` | ✓ 2026-12-25 |
| 2.12 | code | R16 | `src/homespeaker/gateway/service.py` | | `run` holds `waiting.tidied(settings)` beside `tidied` and `findings_tidied` | ✓ 2026-12-25 |
| 2.13 | code | R2 | `src/homespeaker/brain/service.py` | | `_finish` computes the late details before `_note_run` and passes them; `_note_run`, where there are details, and `_note_held`, where `note.began` is set, give `note_late_result` an `on_case` that writes the case mark of that key (way in Telegram and `began` for a task) | ✓ 2026-12-25 |

### Phase 3: Recording thumbs and findings

Goal: thumbs and findings reach the history and, with a key, their traces, through retries and removals.
Weight: heavy (many-tests)

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 3.1 | chore | R6, R7, R8 | `tests/fake_phoenix.py` | | Add a fake of the annotations: `POST /v1/trace_annotations?sync=true` (overwrite by trace, name and identifier; 404 for a trace not yet arrived) and `DELETE /v1/projects/homespeaker/trace_annotations`, with faults and recorded requests, standing in for `send_once` of `feedback.annotations`; the existing dataset fake is unchanged | ✓ 2026-12-25 |
| 3.2 | test | R10 | `tests/test_feedback_recording.py` | FREC-AC10, FREC-AC11, FREC-AC12 | New file. A history line holds the listed fields and no word, account number or trace id; `prune` drops a line of 366 days and keeps one of 364; a failed write warns once by type | ✓ 2026-12-25 |
| 3.3 | test | R8, R9, R15 | `tests/test_feedback_recording.py` | FREC-AC6, FREC-AC7, FREC-AC8, FREC-AC9 | Pending annotations: without key or trace id nothing is written or sent; the newest wish replaces an older one; key in the `Authorization` header only, no redirect followed, 5-second timeout; an outage pauses all (10 s doubling to 1 h) with one warning, again after a second outage; a 404 pauses that item only; a restart retries; an item over 37 days is dropped; a file changed while being sent is kept; no chat or account number in a body | ✓ 2026-12-25 |
| 3.4 | test | R6, R7, R10 | `tests/test_feedback_recording.py` | FREC-AC4, FREC-AC5, FREC-AC10, FREC-AC16 | `pass_once`: what was there at the first pass is left out; a new or changed mark records `thumb` with verdict and reasons and adds a line; a mark taken back or deleted removes `thumb` only; a finding records `reaction` with verdict, kind and redacted sentence; the owner's `findings delete` (id and `--all`) removes it, ageing out and a start with 0 days do not; lines stay; an unreadable file changes nothing | ✓ 2026-12-25 |
| 3.5 | test | R1, R8 | `tests/test_feedback_recording.py` | FREC-AC17, FREC-AC6 | With a request held open by an event, the brain still answers and `recording` exits without waiting for it, leaving the item pending; recording also runs with `SPEAKER_CASE_DAYS=0` | ✓ 2026-12-25 |
| 3.6 | code | R10 | `src/homespeaker/feedback/__init__.py` | | New package with a docstring only | ✓ 2026-12-25 |
| 3.7 | code | R10, R15 | `src/homespeaker/feedback/history.py` | | New: `Line` (`asked_at`, `way_in`, `name`, `verdict` or null, `reasons`, `kind`, `chosen_for`, `judge_model`, `prompt_version`, `prompts`, `models`, `fewer_earlier`); append and `prune` (older than 365 days by `asked_at`) on `feedback/history.jsonl` under `flock`, mode 0600; reading the lines; a failed write warns once with the type | ✓ 2026-12-25 |
| 3.8 | code | R6, R7, R8, R9, R15 | `src/homespeaker/feedback/annotations.py` | | New: `record` and `remove` write one pending file per (name, identifier), nothing without key or trace id; bodies for `thumb` (`<trace id>:thumb`, `HUMAN`, `good` 1 or `bad` 0, `metadata.reasons`), `reaction` (`<trace id>:reaction`, `LLM`, redacted sentence, `metadata.kind` and `reasons`) and a result (`<trace id>:<model>:<prompt version>`, `LLM`, `judge.score_of`, redacted explanation, `metadata` of `model`, `prompt_version`, `error`, `chosen_for`, `fewer_earlier_exchanges`); sending with `phoenix_http.send_once` (POST `?sync=true`, DELETE with `name`, `identifier`, `delete_all=true`); delete the pending file only if unchanged, under `feedback/lock`; outage pauses, `feedback/outage`, `failure_reason` warning and the 37-day drop as the hand-off says | ✓ 2026-12-25 |
| 3.9 | code | R7 | `src/homespeaker/marked/store.py` | | `delete_finding` writes the empty `feedback/deleted-findings/<answer id>` before it deletes; tidying by age writes none | ✓ 2026-12-25 |
| 3.10 | code | R1, R6, R7, R8, R10 | `src/homespeaker/feedback/recorder.py` | | New: `pass_once` comparing `AnswerStore.all()` with `feedback/seen.json` (ids, key, trace id, prompts, models, verdict, reasons, finding's verdict, kind and `read_at`, no words), first run only writing the state; `chosen_for` of a line from a lookup by key that `pass_once` and `recording` take as a parameter (null where it has none); prune deletion marks over 40 days; `recording(settings)` as a daemon thread that prunes the history at start and hourly, runs the pass and the sending every 5 s, logs errors by type only and on exit sets its stop event and joins for at most 0.1 s | ✓ 2026-12-25 |
| 3.11 | code | R1, R6, R7 | `src/homespeaker/brain/service.py` | | `_serve` runs `recorder.recording(settings)` around its wait, whatever `SPEAKER_CASE_DAYS` is | ✓ 2026-12-25 |

### Phase 4: Judging in the brain

Goal: the brain judges chosen answers within the limits and records and journals each result.
Weight: heavy (many-tests)

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 4.1 | test | R14 | `tests/test_journal.py` | JRN-AC24 | `record(..., judge=True)` writes one entry marked `judge` with time, way in, model and billing and no words; without it the line has no `judge` key | ✓ 2026-12-25 |
| 4.2 | test | R14 | `tests/test_telegram_watch.py` | TGB-AC8, TGB-AC9 | A judge entry is not counted among yesterday's questions and its cost counts towards the spending amounts | ✓ 2026-12-25 |
| 4.3 | test | R3 | `tests/test_brain_compose.py` | BSVC-AC10 | The brain service passes `SPEAKER_JUDGE_MODEL` and `SPEAKER_TIMEZONE` | ✓ 2026-12-25 |
| 4.4 | test | R4 | `tests/test_answer_judging.py` | AJUD-AC8, AJUD-AC9 | The calls about a real answer hold question, earlier exchanges (an empty list where none), time, spoken, answer and tool calls (null where unknown, cut result not known), nothing of a mark, finding, case or `chosen_for`; a read-aloud answer is judged by the words read, or whole where none were | ✓ 2026-12-25 |
| 4.5 | test | R3 | `tests/test_answer_judging.py` | AJUD-AC5, AJUD-AC6, AJUD-AC7, AJUD-AC14 | 10 answers a day and 7.50 dollars a month across restarts, counted left-out lines at INFO, no later judging of a left-out one without a new sign; an unpriced model judges nothing and one warning names it; a full journal loses no cost; an unreadable ledger entry means nothing is judged | ✓ 2026-12-25 |
| 4.6 | test | R2, R16 | `tests/test_answer_judging.py` | AJUD-AC2, AJUD-AC3, AJUD-AC10, AJUD-AC11, AJUD-AC13, AJUD-AC15 | Bad signs choose kept and waiting answers, bad first; one judged answer is not judged again; a cut-short judging asks only the missing qualities; marks held at the first start are left out; the waiting file is deleted once judged or left out; with 0 case days the folder and marks are emptied and nothing judged; a verdict changes no answer and sends nothing | ✓ 2026-12-25 |
| 4.7 | test | R1, R15 | `tests/test_answer_judging.py` | AJUD-AC1, BPRV-AC4 | With a judge call held open by an event a question is answered and the brain's judging exits without waiting; a failing pass logs the type only and no line above DEBUG holds a word of the answer | ✓ 2026-12-25 |
| 4.8 | test | R4, R5 | `tests/test_feedback_recording.py` | FREC-AC1, FREC-AC2, FREC-AC3 | Each quality's result reaches the trace and the history with verdict, explanation, model, prompt version and `chosen_for`; a failed call is `error` without score; another judge's results stay; `fewer_earlier` follows `earlier_cut` | ✓ 2026-12-25 |
| 4.9 | code | R14 | `src/homespeaker/journal.py` | | `Entry` and `record` gain `judge` (None, so left out of the line, when false) | ✓ 2026-12-25 |
| 4.10 | code | R14 | `src/homespeaker/telegram/watch.py` | | `summary` leaves out entries marked `judge` | ✓ 2026-12-25 |
| 4.11 | code | R2, R3 | `src/homespeaker/judging/ledger.py` | | New: one entry per answer key in `judging/answers/<name>.json` (`asked_at`, `way_in`, `trace_id`, `chosen_for`, `brain_started_at`, `done`, `results`, `left_out`, `seen`), no words, found by key or trace id; day count by `brain_started_at`, month cost from results; `judging/baseline.json`; the `flock` of `judging/lock`; removal once all times are over 40 days and no kept answer has the key; an unreadable entry means nothing is judged, one warning | ✓ 2026-12-25 |
| 4.12 | code | R2, R4, R5, R10, R14, R15 | `src/homespeaker/judging/answer.py` | | New: `to_judge(details, answer)` as the hand-off says (`spoken or answer` where `details.spoken` is not None); `judge_one(...)` writes the ledger entry before the first call (none if it cannot), calls `judge.ask` for each asked quality, then writes result and `costs.calls_cost`, `Journal.record(way_in, calls, judge=True)` where a reply came, the history line (`error` without verdict) and `annotations.record`, with `fewer_earlier` as given | ✓ 2026-12-25 |
| 4.13 | code | R1, R2, R3, R16 | `src/homespeaker/judging/brain.py` | | New: `pass_once` collecting unfinished entries, kept answers with a new `bad` mark or finding not in `seen` or the baseline, and waiting files (file's `chosen_for` wins), bad signs before random, oldest first; under the lock apply 10 a day then 7.50 dollars a month, record left out, delete the waiting file and log at INFO; `judging(settings, client)`: with 0 case days delete waiting files and both marks and start no thread, with an unpriced model warn once and judge nothing, else a daemon thread that writes the baseline at first start, loads prompts, passes every 5 s, prunes and tidies hourly, logs errors by type, and joins for at most 0.1 s | ✓ 2026-12-25 |
| 4.14 | code | R6, R10 | `src/homespeaker/feedback/recorder.py` | | The `chosen_for` lookup of the history lines reads the ledger by key | ✓ 2026-12-25 |
| 4.15 | code | R1, R2 | `src/homespeaker/brain/service.py` | | `_serve` runs `judging.brain.judging(settings, agent.make_client(settings))` around its wait, apart from `BrainService._background` | ✓ 2026-12-25 |
| 4.16 | code | R3 | `docker-compose.yml` | | The brain's environment gains `SPEAKER_JUDGE_MODEL=${SPEAKER_JUDGE_MODEL:-}` | ✓ 2026-12-25 |

### Phase 5: The commands

Goal: `homespeaker rejudge` judges held traces again and `homespeaker feedback` prints the history.
Weight: heavy (many-tests)

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 5.1 | chore | R12 | `tests/fake_phoenix.py` | | Add a fake of `GET /v1/projects/homespeaker/spans` (time range, `parent_id=null`, `trace_id` lists, `limit` and `cursor` paging, ids in `context` or on the span, flat dotted attributes), standing in for `send_once` of `judging.traces` | ✓ 2026-12-25 |
| 5.2 | test | R12 | `tests/test_answer_judging.py` | AJUD-AC16, AJUD-AC13, AJUD-AC14 | `rejudge` chooses the real answers of the time's traces (no `ask`, failed or deleted ones), prints number and most cost before any call, judges nothing on no or no input, `--yes` goes on; missing keys, 0 case days, unpriced model, unreadable Phoenix or no answers make no call | ✓ 2026-12-25 |
| 5.3 | test | R12 | `tests/test_answer_judging.py` | AJUD-AC17, AJUD-AC20, AJUD-AC21, AJUD-AC3 | Keeps the earlier `chosen_for`, else `rejudged`; no earlier exchanges; tool calls of a whole trace, unknown without the brain's run; spoken true, false or unknown as the trace shows; `Background task: ` stripped; a quality with a verdict of the present judge is not asked again, an `error` is | ✓ 2026-12-25 |
| 5.4 | test | R12 | `tests/test_answer_judging.py` | AJUD-AC18 | Its cost counts towards the month, it stops at 7.50 dollars and says so with the number left, and its answers count towards no day | ✓ 2026-12-25 |
| 5.5 | test | R4, R12 | `tests/test_feedback_recording.py` | FREC-AC3, FREC-AC1 | A rejudged result says fewer earlier exchanges except for a background task, and lands on the trace it was read from | ✓ 2026-12-25 |
| 5.6 | test | R11 | `tests/test_feedback_recording.py` | FREC-AC13, FREC-AC14 | `homespeaker feedback` prints per prompt version the share of passes of `random` answers with count and fewer-earlier count, `not enough yet` under 20, `unknown` and `error` apart, the latest thumb per answer and the findings, for the chosen days of `SPEAKER_TIMEZONE` | ✓ 2026-12-25 |
| 5.7 | code | R12, R15 | `src/homespeaker/judging/traces.py` | | New: `answers(settings, start, end)` reads root spans then all spans of those traces (50 ids a request, paged) with `phoenix_http.send_once`, key in the header; builds each real answer (source `voice` or `telegram`, handed-over answer from the second `turn` span, spoken, tool calls, time, prompts, models, trace id) as the hand-off says | ✓ 2026-12-25 |
| 5.8 | code | R3, R4, R12 | `src/homespeaker/judging/rejudge.py` | | New: the command: checks keys, case days, price; reads traces (`failure_reason`, non-zero exit); drops done qualities; prints model, number of answers and calls and the most cost (bytes of prompt, data and schema plus 1,000 input tokens and `judge.MAX_TOKENS` output at held prices); asks `Go on? [y/N]` unless `--yes` (`EOFError` is no); judges oldest first under the lock with `brain_started_at` unset, stops at 7.50 dollars; `fewer_earlier` false for a background task only; history `asked_at` from the entry or kept answer with that trace id, else the trace; sends pending annotations once, prints cost and failed calls, exits as `homespeaker judge` does | ✓ 2026-12-25 |
| 5.9 | code | R11 | `src/homespeaker/feedback/report.py` | | New: `lines(history lines, first, last)` as the hand-off says | ✓ 2026-12-25 |
| 5.10 | code | R11, R12 | `src/homespeaker/cli.py` | | Add `rejudge --since YYYY-MM-DD [--until] [--yes]` and `feedback [--since] [--until]` (days of `SPEAKER_TIMEZONE`, both included; `--until` today, `feedback`'s `--since` 29 days before), with imports inside the handlers and `redacted_logs` | ✓ 2026-12-25 |

### Phase 6: The documents

Goal: the setup guide and `.env.example` say what is judged, recorded and limited, and how to turn it off.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 6.1 | test | R17 | `tests/test_answer_judging.py` | AJUD-AC19 | The setup guide names the answers that go to the model of `SPEAKER_JUDGE_MODEL` (random, bad sign, `rejudge`), tool results and guests' words, and both limits | ✓ 2026-12-25 |
| 6.2 | test | R17 | `tests/test_feedback_recording.py` | FREC-AC15 | The setup guide says what is recorded on traces and in the history and that annotations go with the trace and lines after a year | ✓ 2026-12-25 |
| 6.3 | test | R17 | `tests/test_outbox.py` | OUT-AC21 | The setup guide says to build and start the brain and the bot together, because until both are updated answers from the outbox can arrive without buttons | ✓ 2026-12-25 |
| 6.4 | test | R17 | `tests/test_settings.py` | CFG-AC17, CFG-AC16 | `.env.example` and the setup guide say that `SPEAKER_CASE_DAYS=0` turns the judging of real answers off, and the judge's comment and table row name saved and real answers | ✓ 2026-12-25 |
| 6.5 | docs | R17 | `docs/setup-guide.md` | | A section on judging real answers (which answers, tool results and guests' words, 10 a day and 7.50 dollars a month, what is recorded where and for how long, both commands as `docker compose --profile brain exec brain homespeaker …`, `SPEAKER_CASE_DAYS=0`); the `SPEAKER_JUDGE_MODEL` row stays one row and names saved and real answers; both sentences on what the spending alerts count (under the bot and under the smart agent) name judge calls; updating says to build and start brain, bot and gateway together (older bot sends outbox answers without buttons, older gateway or `marked` cannot read newly kept answers) | ✓ 2026-12-25 |
| 6.6 | docs | R17 | `.env.example` | | The judge's comment names saved and real answers; `SPEAKER_CASE_DAYS`'s says that 0 turns the judging of real answers off | ✓ 2026-12-25 |

### Phase 7: The reply of a run whose trace is not delivered

Goal: the specs that say the reply of a run with an undeliverable trace is the one of a run without a key name the trace id, and their tests pin it.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 7.1 | test | R18 | `tests/test_brain_records.py` | BREC-AC16 | In `test_an_undelivered_trace_changes_no_reply_and_no_journal_entry` (its three Phoenix cases) also assert that `undelivered.trace_id` is 32 lowercase hex digits and `without.trace_id` is null, while `seen(undelivered) == seen(without)` and the journal comparison stay as they are; `seen` is not changed | ✓ 2026-12-25 |
| 7.2 | test | R18 | `tests/test_brain_records.py` | TRACE-AC5 | In `test_a_trace_that_cannot_be_built_changes_no_reply_and_no_journal_entry` also assert that `broken.trace_id` is 32 lowercase hex digits and `without.trace_id` is null, while `seen(broken) == seen(without)` and the journal comparison stay as they are; the `ask` test in `tests/test_tracing.py` prints text only and is not changed | ✓ 2026-12-25 |
| 7.3 | docs | R18 | `docs/specs/brain-records.spec.md` | | BREC-B22's sentence ends `save that the reply holds the id of the run's trace (BASK-B26)`; its two scenarios end `that they get with no key, save the trace id in the reply`; BREC-AC16 reads `... are those of a run without a key, save that the reply holds the run's trace id, and the reply arrives before the sending has ended`. No other line changes and the added text is under 300 bytes | ✓ 2026-12-25 |
| 7.4 | docs | R18 | `docs/specs/agent-traces.spec.md` | | TRACE-B5's sentence gains `, save that the reply of a run holds the id of its trace`, its second scenario ends `that they get with no key, save the trace id in the reply`, and TRACE-AC5 ends `that it gives without a Phoenix key, save that the reply holds the run's trace id`. No other line changes | ✓ 2026-12-25 |

## 3. Verification

- `make check`
- `uv run pytest`

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_answer_judging.py` | `uv run pytest` |
| AC 2 | `tests/test_answer_judging.py` | `uv run pytest` |
| AC 3 | `tests/test_answer_judging.py` | `uv run pytest` |
| AC 4 | `tests/test_answer_judging.py` | `uv run pytest` |
| AC 5 | `tests/test_feedback_recording.py` | `uv run pytest` |
| AC 6 | `tests/test_feedback_recording.py` | `uv run pytest` |
| AC 7 | `tests/test_feedback_recording.py` | `uv run pytest` |
| AC 8 | `tests/test_feedback_recording.py` | `uv run pytest` |
| AC 9 | `tests/test_feedback_recording.py` | `uv run pytest` |
| AC 10 | `tests/test_feedback_recording.py` | `uv run pytest` |
| AC 11 | `tests/test_feedback_recording.py` | `uv run pytest` |
| AC 12 | `tests/test_answer_judging.py` | `uv run pytest` |
| AC 13 | `tests/test_telegram_bot.py` | `uv run pytest` |
| AC 14 | `tests/test_journal.py` | `uv run pytest` |
| AC 15 | `tests/test_answer_judging.py` | `uv run pytest` |
| AC 16 | `tests/test_answer_judging.py` | `uv run pytest` |
| AC 17 | `tests/test_answer_judging.py` | `uv run pytest` |

## 4. Docs to update

- `docs/setup-guide.md`: it says the judge scores saved answers only and does not say that judge calls on real answers count in the spending alerts, what is recorded or how to update the programs together
- `.env.example`: the comments on `SPEAKER_JUDGE_MODEL` and `SPEAKER_CASE_DAYS` leave out the judging of real answers
- `docs/specs/brain-records.spec.md`: BREC-B22 and BREC-AC16 say that the reply of a run whose trace is not delivered is the one of a run with no key, and it now holds the run's trace id where that one holds null
- `docs/specs/agent-traces.spec.md`: TRACE-B5 and TRACE-AC5 say the same of a run whose trace cannot be built
